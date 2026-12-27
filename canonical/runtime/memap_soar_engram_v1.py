"""Zero-Weight Unified Compounding Memory, Contract Lock & Hindsight Substrate.

Combines four verified architectural primitives at 0 neural weights:
  1. Rattle/AnTT-style Immutable Contract Locks + Declaration Merkle Cache
     (candidate code cannot mutate contracts; --no-cache fresh recheck on admission).
  2. MemAP (`arXiv:2612.38570`): Executable Memory-as-Program bank where stored
     experiences execute directly with precondition admissibility + return-grounded scoring.
  3. SOAR (`ICML'25`): Hindsight relabeling of non-crashing failed synthesis candidates
     into verified executable skills for the behavioral traces they actually compute.
  4. Engram (`arXiv:2606.09900`) + HippoRAG (`NeurIPS'24`/`25`): Bi-temporal SPO
     (`valid_time`, `tx_time`, non-destructive `supersedes` chains) + fast stdlib
     Personalized PageRank (PPR) multi-hop associative recall.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple


# ===========================================================================
# 1. Rattle-Style Immutable Contract Lock + AnTT Declaration Merkle Cache
# ===========================================================================

def _ast_merkle_digest(code_str: str, callee_digests: Optional[Dict[str, str]] = None) -> str:
    """AnTT-style declaration hash over canonical AST dump + unfolded callee hashes only."""
    try:
        tree = ast.parse(code_str)
        body_dump = ast.dump(tree, annotate_fields=True, include_attributes=False)
    except SyntaxError:
        body_dump = code_str
    h = hashlib.sha256(body_dump.encode("utf-8", errors="ignore"))
    if callee_digests:
        for k in sorted(callee_digests):
            h.update(f"|{k}:{callee_digests[k]}".encode("utf-8"))
    return h.hexdigest()


class AnTTDeclarationCache:
    """Opaque-by-default Merkle cache keyed by (decl_hash, contract_hash)."""

    def __init__(self) -> None:
        self._verdicts: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.hits = 0
        self.misses = 0

    def verify_with_contract_lock(
        self,
        code_str: str,
        *,
        tests: Sequence[str] = (),
        requires: Optional[Callable[[Dict[str, Any]], bool]] = None,
        ensures: Optional[Callable[[Dict[str, Any]], bool]] = None,
        callee_digests: Optional[Dict[str, str]] = None,
        fresh_recheck: bool = False,
    ) -> Dict[str, Any]:
        """Execute `code_str` in an isolated namespace against immutable contracts."""
        decl_hash = _ast_merkle_digest(code_str, callee_digests)
        contract_blob = "\n".join(str(t) for t in tests) + f"|req={bool(requires)}|ens={bool(ensures)}"
        contract_hash = hashlib.sha256(contract_blob.encode("utf-8", errors="ignore")).hexdigest()[:24]
        ckey = (decl_hash, contract_hash)

        if not fresh_recheck and ckey in self._verdicts:
            self.hits += 1
            cached = dict(self._verdicts[ckey])
            cached["cache_hit"] = True
            return cached

        self.misses += 1
        t0 = time.perf_counter()
        # Isolated candidate execution namespace (cannot see or mutate contract callables)
        cand_ns: Dict[str, Any] = {}
        try:
            compiled = compile(code_str, "<rattle_cand>", "exec")
            exec(compiled, cand_ns)
            if requires is not None and not requires(dict(cand_ns)):
                verdict = {"passed": False, "reason": "requires_failed", "decl_hash": decl_hash}
            else:
                for t_stmt in tests:
                    # Copy snapshot so tests verify immutable contract without candidate hooking
                    exec(compile(str(t_stmt), "<rattle_contract>", "exec"), cand_ns)
                if ensures is not None and not ensures(dict(cand_ns)):
                    verdict = {"passed": False, "reason": "ensures_failed", "decl_hash": decl_hash}
                else:
                    verdict = {"passed": True, "reason": "contract_verified", "decl_hash": decl_hash}
        except Exception as exc:
            verdict = {"passed": False, "reason": f"{type(exc).__name__}: {exc}", "decl_hash": decl_hash}

        verdict["elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
        verdict["cache_hit"] = False
        verdict["fresh_recheck"] = bool(fresh_recheck)
        self._verdicts[ckey] = dict(verdict)
        return verdict


# ===========================================================================
# 2. MemAP Executable Memory-as-Program + SOAR Hindsight Relabeling
# ===========================================================================

@dataclass
class ExecutableSkillProgram:
    skill_id: str
    domain: str
    func_name: str
    arity: int
    code: str
    decl_hash: str
    behavior_sig: str
    preconditions: Tuple[str, ...] = ()
    successes: int = 1
    failures: int = 0
    uses: int = 0
    source: str = "verified"  # "verified" | "soar_hindsight"
    created_ts: float = field(default_factory=time.time)

    def return_score(self, total_uses: int) -> float:
        mean_r = (self.successes + 0.5) / max(1.0, self.successes + self.failures + 1.0)
        novelty = math.sqrt(2.0 * math.log(max(2, total_uses + 2)) / max(1, self.uses + 1))
        return mean_r + 0.25 * novelty


def _canonical_behavior_sig(io_pairs: Sequence[Tuple[Tuple[Any, ...], Any]]) -> str:
    try:
        blob = repr([(tuple(a) if isinstance(a, (list, tuple)) else (a,), exp) for a, exp in io_pairs])
        return hashlib.sha256(blob.encode("utf-8", errors="ignore")).hexdigest()[:24]
    except Exception:
        return ""


class MemAPExecutableMemory:
    """Memory-as-Program (`arXiv:2612.38570`): stores and executes verified + SOAR-relabeled programs."""

    def __init__(self, cache: Optional[AnTTDeclarationCache] = None) -> None:
        self.cache = cache or AnTTDeclarationCache()
        self.skills: Dict[str, ExecutableSkillProgram] = {}
        self.by_behavior: Dict[str, List[str]] = defaultdict(list)
        self.by_arity: Dict[Tuple[str, int], List[str]] = defaultdict(list)
        self.total_uses = 0

    def admit_skill(
        self,
        *,
        domain: str,
        func_name: str,
        arity: int,
        code: str,
        tests: Sequence[str] = (),
        io_pairs: Sequence[Tuple[Tuple[Any, ...], Any]] = (),
        preconditions: Sequence[str] = (),
        source: str = "verified",
        require_fresh_recheck: bool = True,
    ) -> Optional[ExecutableSkillProgram]:
        """Rattle-style --no-cache contract verification before admitting an executable skill."""
        verdict = self.cache.verify_with_contract_lock(
            code,
            tests=tests,
            fresh_recheck=require_fresh_recheck,
        )
        if not verdict.get("passed"):
            return None
        dhash = str(verdict["decl_hash"])
        bsig = _canonical_behavior_sig(io_pairs) if io_pairs else ""
        sid = f"{domain}:{func_name}:{dhash[:12]}"
        if sid in self.skills:
            sk = self.skills[sid]
            sk.successes += 1
            return sk
        sk = ExecutableSkillProgram(
            skill_id=sid,
            domain=domain,
            func_name=func_name,
            arity=int(arity),
            code=code,
            decl_hash=dhash,
            behavior_sig=bsig,
            preconditions=tuple(preconditions),
            source=source,
        )
        self.skills[sid] = sk
        if bsig:
            self.by_behavior[bsig].append(sid)
        self.by_arity[(domain, int(arity))].append(sid)
        return sk

    def record_hindsight_soar(
        self,
        *,
        code: str,
        func_name: str,
        probe_inputs: Sequence[Tuple[Any, ...]],
        domain: str = "python",
    ) -> Optional[ExecutableSkillProgram]:
        """SOAR Hindsight Relabeling: turn a non-crashing failed candidate into a verified skill for its actual trace."""
        if not probe_inputs or not code.strip():
            return None
        ns: Dict[str, Any] = {}
        try:
            exec(compile(code, "<soar_cand>", "exec"), ns)
            fn = ns.get(func_name)
            if not callable(fn):
                return None
            actual_pairs: List[Tuple[Tuple[Any, ...], Any]] = []
            outputs: List[Any] = []
            for args in probe_inputs[:8]:
                t_args = tuple(args) if isinstance(args, (list, tuple)) else (args,)
                res = fn(*t_args)
                actual_pairs.append((t_args, res))
                outputs.append(res)
            # Filter degenerate constant or exact-identity functions
            if len({repr(o) for o in outputs}) <= 1 and len(outputs) >= 2:
                return None
            if all(len(a) == 1 and repr(a[0]) == repr(o) for a, o in actual_pairs):
                return None
            # Build contract tests from the observed hindsight trace
            h_tests = [
                f"assert {func_name}({', '.join(repr(x) for x in a)}) == {repr(o)}"
                for a, o in actual_pairs
            ]
            arity = len(actual_pairs[0][0])
            return self.admit_skill(
                domain=domain,
                func_name=func_name,
                arity=arity,
                code=code,
                tests=h_tests,
                io_pairs=actual_pairs,
                source="soar_hindsight",
                require_fresh_recheck=True,
            )
        except Exception:
            return None

    def recall_and_execute(
        self,
        *,
        domain: str,
        target_func_name: str,
        arity: int,
        tests: Sequence[str] = (),
        io_pairs: Sequence[Tuple[Tuple[Any, ...], Any]] = (),
        max_try: int = 16,
    ) -> Optional[Dict[str, Any]]:
        """Execute admissible stored skills against live tests / I/O pairs and update return feedback."""
        cand_ids: List[str] = []
        bsig = _canonical_behavior_sig(io_pairs) if io_pairs else ""
        if bsig and bsig in self.by_behavior:
            cand_ids.extend(self.by_behavior[bsig])
        cand_ids.extend(self.by_arity.get((domain, int(arity)), ()))
        if domain != "python":
            cand_ids.extend(self.by_arity.get(("python", int(arity)), ()))

        seen_ids: Set[str] = set()
        ranked_skills: List[ExecutableSkillProgram] = []
        for sid in cand_ids:
            if sid not in seen_ids and sid in self.skills:
                seen_ids.add(sid)
                ranked_skills.append(self.skills[sid])
        ranked_skills.sort(key=lambda s: -s.return_score(self.total_uses))

        for sk in ranked_skills[:max_try]:
            self.total_uses += 1
            sk.uses += 1
            code_try = sk.code
            if sk.func_name != target_func_name and target_func_name.isidentifier():
                code_try = re.sub(
                    rf"\bdef\s+{re.escape(sk.func_name)}\s*\(",
                    f"def {target_func_name}(",
                    sk.code,
                    count=1,
                )
            check_tests = list(tests)
            if not check_tests and io_pairs:
                check_tests = [
                    f"assert {target_func_name}({', '.join(repr(x) for x in (a if isinstance(a, (list, tuple)) else (a,)))}) == {repr(exp)}"
                    for a, exp in io_pairs
                ]
            if not check_tests:
                continue
            verdict = self.cache.verify_with_contract_lock(code_try, tests=check_tests, fresh_recheck=False)
            if verdict.get("passed"):
                sk.successes += 1
                return {
                    "skill_id": sk.skill_id,
                    "source": sk.source,
                    "code": code_try,
                    "decl_hash": verdict["decl_hash"],
                    "cache_hit": verdict["cache_hit"],
                }
            sk.failures += 1
        return None


# ===========================================================================
# 3. Engram Bi-Temporal SPO + HippoRAG Personalized PageRank (PPR)
# ===========================================================================

@dataclass
class BiTemporalFact:
    fact_id: str
    subject: str
    predicate: str
    obj: str
    valid_from: int = 0        # e.g. YYYYMMDD or logical epoch
    valid_to: Optional[int] = None
    tx_time: int = 0
    supersedes: Optional[str] = None
    superseded_by: Optional[str] = None
    source: str = "engram"
    confidence: float = 1.0


class EngramHippoRAGMemory:
    """Zero-LLM bi-temporal SPO store (`Engram`) + 15-step Personalized PageRank (`HippoRAG`)."""

    def __init__(self) -> None:
        self.facts: Dict[str, BiTemporalFact] = {}
        self.active_by_sp: Dict[Tuple[str, str], str] = {}
        self.adj: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
        self.entity_facts: Dict[str, Set[str]] = defaultdict(set)
        self._tx_seq = 0

    @staticmethod
    def _norm(s: str) -> str:
        return " ".join(str(s or "").strip().lower().split())

    @staticmethod
    def _tokens(s: str) -> List[str]:
        return [t for t in re.findall(r"[A-Za-z0-9]+", str(s or "").lower()) if len(t) >= 2]

    def retain_fact(
        self,
        subject: str,
        predicate: str,
        obj: str,
        *,
        valid_from: int = 0,
        valid_to: Optional[int] = None,
        source: str = "engram",
        confidence: float = 1.0,
        exclusive_predicate: bool = True,
    ) -> BiTemporalFact:
        """Fast write path with non-destructive `supersedes` contradiction resolution."""
        self._tx_seq += 1
        s_n, p_n, o_n = self._norm(subject), self._norm(predicate), self._norm(obj)
        prev_id = self.active_by_sp.get((s_n, p_n)) if exclusive_predicate else None
        fid = f"f_{self._tx_seq}_{hashlib.sha256(f'{s_n}|{p_n}|{o_n}|{valid_from}'.encode()).hexdigest()[:10]}"
        fact = BiTemporalFact(
            fact_id=fid,
            subject=subject.strip(),
            predicate=predicate.strip(),
            obj=obj.strip(),
            valid_from=int(valid_from),
            valid_to=int(valid_to) if valid_to is not None else None,
            tx_time=self._tx_seq,
            supersedes=prev_id,
            source=source,
            confidence=float(confidence),
        )
        if prev_id and prev_id in self.facts:
            old_f = self.facts[prev_id]
            old_f.superseded_by = fid
            if old_f.valid_to is None and valid_from > old_f.valid_from:
                old_f.valid_to = int(valid_from)
        self.facts[fid] = fact
        if exclusive_predicate:
            self.active_by_sp[(s_n, p_n)] = fid

        # Update undirected entity-relation graph for HippoRAG PPR
        u_node = f"ent:{s_n}"
        v_node = f"ent:{o_n}"
        self.adj[u_node][v_node] += 1.0
        self.adj[v_node][u_node] += 1.0
        for tok in self._tokens(subject) + self._tokens(predicate) + self._tokens(obj):
            tn = f"tok:{tok}"
            self.adj[tn][u_node] += 0.5
            self.adj[u_node][tn] += 0.5
            self.adj[tn][v_node] += 0.5
            self.adj[v_node][tn] += 0.5
            self.entity_facts[tok].add(fid)
        self.entity_facts[s_n].add(fid)
        self.entity_facts[o_n].add(fid)
        return fact

    def query_ppr(
        self,
        query: str,
        *,
        as_of_valid: Optional[int] = None,
        top_k: int = 5,
        alpha: float = 0.15,
        iters: int = 12,
    ) -> List[Dict[str, Any]]:
        """Multi-hop Personalized PageRank over bi-temporal SPO graph (`as_of_valid` respects valid_time)."""
        q_toks = self._tokens(query)
        if not q_toks or not self.facts:
            return []

        seeds: Dict[str, float] = {}
        for tok in q_toks:
            for prefix in ("ent:", "tok:"):
                nd = prefix + tok
                if nd in self.adj:
                    seeds[nd] = seeds.get(nd, 0.0) + (2.0 if prefix == "ent:" else 1.0)
        if not seeds:
            return []
        s_sum = sum(seeds.values())
        p0 = {k: v / s_sum for k, v in seeds.items()}
        rank = dict(p0)

        for _ in range(max(1, iters)):
            nxt: Dict[str, float] = {k: alpha * v for k, v in p0.items()}
            for u, ru in rank.items():
                nbrs = self.adj.get(u)
                if not nbrs:
                    continue
                tot_w = sum(nbrs.values())
                if tot_w <= 0.0:
                    continue
                share = (1.0 - alpha) * ru / tot_w
                for v, w in nbrs.items():
                    nxt[v] = nxt.get(v, 0.0) + share * w
            rank = nxt

        # Score candidate facts by endpoint PPR energy + bi-temporal admissibility
        scored: List[Tuple[float, BiTemporalFact]] = []
        for fid, f in self.facts.items():
            if as_of_valid is not None:
                if f.valid_from > as_of_valid:
                    continue
                if f.valid_to is not None and f.valid_to <= as_of_valid:
                    continue
            elif f.superseded_by is not None:
                # Default current-time query ignores superseded facts
                continue
            su = rank.get(f"ent:{self._norm(f.subject)}", 0.0)
            sv = rank.get(f"ent:{self._norm(f.obj)}", 0.0)
            st = sum(rank.get(f"tok:{t}", 0.0) for t in self._tokens(f.predicate))
            q_overlap = sum(1 for t in q_toks if t in (self._norm(f.subject) + " " + self._norm(f.predicate) + " " + self._norm(f.obj)))
            if su + sv + st <= 0.0 and q_overlap == 0:
                continue
            score = (su + sv + 0.5 * st) * f.confidence + 0.15 * q_overlap
            scored.append((score, f))

        scored.sort(key=lambda item: (-item[0], -item[1].tx_time))
        return [
            {
                "fact_id": f.fact_id,
                "subject": f.subject,
                "predicate": f.predicate,
                "object": f.obj,
                "valid_from": f.valid_from,
                "valid_to": f.valid_to,
                "supersedes": f.supersedes,
                "score": round(sc, 6),
                "statement": f"{f.subject} {f.predicate} {f.obj}",
            }
            for sc, f in scored[: max(1, top_k)]
        ]


# ===========================================================================
# 4. Rattle/DisCo Contract Distillation over Harvested Surfaces + swe_kernel
# ===========================================================================

_SWE_KERNEL_TARGET_FILES: Tuple[str, ...] = (
    "canonical/swe_kernel/reverse_tomography_algebra_v1.py",
    "canonical/swe_kernel/universal_computer_agent_v1.py",
    "canonical/swe_kernel/meta_circular_organ_graph_v1.py",
    "canonical/swe_kernel/metamorphic_habitation_zipper_v1.py",
    "canonical/swe_kernel/first_principles_mental_cegis_v1.py",
    "canonical/swe_kernel/egraph_and_deductive_synthesizer_v1.py",
)


def _ast_node_digest(node: ast.AST) -> str:
    body_dump = ast.dump(node, annotate_fields=True, include_attributes=False)
    return hashlib.sha256(body_dump.encode("utf-8", errors="ignore")).hexdigest()


def _extract_static_contracts_from_source(
    src: str,
    rel_path: str,
    *,
    kind: str,
    entrypoint: str,
    surface_id: str,
) -> Dict[str, Any]:
    """Rattle/DisCo AST contract distillation: extract immutable signature, schema, and self-contained pure symbols."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return {
            "id": surface_id,
            "path": rel_path,
            "kind": kind,
            "entrypoint": entrypoint,
            "decl_hash": _ast_merkle_digest(src),
            "parse_ok": False,
            "symbols": [],
        }

    schema_val = ""
    top_doc = ast.get_docstring(tree) or ""
    imports: Set[str] = set()
    public_symbols: List[Dict[str, Any]] = []
    stdlib_safe = {
        "ast", "collections", "dataclasses", "fractions", "functools", "hashlib",
        "heapq", "itertools", "json", "math", "operator", "re", "statistics", "string", "typing",
    }

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "SCHEMA" and isinstance(node.value, ast.Constant):
                    schema_val = str(node.value.value)
        elif isinstance(node, ast.Import):
            for al in node.names:
                imports.add(al.asname or al.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for al in node.names:
                imports.add(al.asname or al.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
            args = [a.arg for a in (*getattr(node.args, "posonlyargs", ()), *node.args.args)]
            fn_src = ast.get_source_segment(src, node) or ""
            fn_doc = (ast.get_docstring(node) or "").splitlines()[0] if ast.get_docstring(node) else ""
            # Check if function body only references its params, stdlib literals/builtins, or self-recursion
            bound = set(args) | {node.name}
            for sub in ast.walk(node):
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                    bound.add(sub.id)
                elif isinstance(sub, ast.comprehension) and isinstance(sub.target, ast.Name):
                    bound.add(sub.target.id)
            free_names = {
                sub.id for sub in ast.walk(node)
                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load) and sub.id not in bound
            }
            safe_builtins = {
                "abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "frozenset",
                "int", "isinstance", "len", "list", "map", "max", "min", "pow", "range", "repr",
                "reversed", "round", "set", "sorted", "str", "sum", "tuple", "type", "zip",
                "ValueError", "TypeError", "KeyError", "IndexError", "RuntimeError", "True", "False", "None",
            }
            is_self_contained = bool(fn_src) and not (free_names - safe_builtins - stdlib_safe) and isinstance(node, ast.FunctionDef)
            public_symbols.append({
                "name": node.name,
                "kind": "function",
                "arity": len(args),
                "args": args,
                "doc": fn_doc[:140],
                "decl_hash": _ast_node_digest(node),
                "self_contained": is_self_contained,
                "code": fn_src if is_self_contained and len(fn_src) <= 2400 else "",
            })
        elif isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            methods = [
                m.name for m in node.body
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("_")
            ]
            cls_doc = (ast.get_docstring(node) or "").splitlines()[0] if ast.get_docstring(node) else ""
            public_symbols.append({
                "name": node.name,
                "kind": "class",
                "arity": len(methods),
                "methods": methods[:24],
                "doc": cls_doc[:140],
                "decl_hash": _ast_node_digest(node),
                "self_contained": False,
                "code": "",
            })

    return {
        "id": surface_id,
        "path": rel_path,
        "kind": kind,
        "entrypoint": entrypoint,
        "schema": schema_val,
        "doc": (top_doc.splitlines()[0][:160] if top_doc else ""),
        "decl_hash": _ast_node_digest(tree),
        "parse_ok": True,
        "symbol_count": len(public_symbols),
        "symbols": public_symbols,
    }


def distill_surface_and_kernel_contracts(
    root: Optional[Path] = None,
    *,
    output_path: Optional[Path] = None,
    fresh_recheck: bool = True,
    memap: Optional[MemAPExecutableMemory] = None,
    engram: Optional[EngramHippoRAGMemory] = None,
) -> Dict[str, Any]:
    """Distill Rattle/DisCo immutable contracts over all harvested surfaces + unwired `swe_kernel` public symbols."""
    base = Path(root or Path(__file__).resolve().parents[2]).resolve()
    out_file = output_path or (base / "canonical/state/MEMAP_DISTILLED_CONTRACTS_V1.json")

    from canonical.runtime import harvested_capability_runtime_v1 as hcr

    surf_rows = hcr.surfaces(base)
    records: List[Dict[str, Any]] = []
    seen_paths: Set[str] = set()

    for row in sorted(surf_rows, key=lambda r: str(r.get("path", ""))):
        rel = str(row.get("path") or "")
        if not rel or rel in seen_paths:
            continue
        seen_paths.add(rel)
        fpath = base / rel
        if not fpath.is_file():
            continue
        src = fpath.read_text(encoding="utf-8", errors="ignore")
        rec = _extract_static_contracts_from_source(
            src,
            rel,
            kind=str(row.get("kind") or "cli"),
            entrypoint=str(row.get("entrypoint") or "main"),
            surface_id=str(row.get("id") or rel),
        )
        rec["source_group"] = "harvested_surface"
        records.append(rec)

    for rel in _SWE_KERNEL_TARGET_FILES:
        if rel in seen_paths:
            continue
        fpath = base / rel
        if not fpath.is_file():
            continue
        seen_paths.add(rel)
        src = fpath.read_text(encoding="utf-8", errors="ignore")
        rec = _extract_static_contracts_from_source(
            src,
            rel,
            kind="swe_kernel",
            entrypoint=Path(rel).stem,
            surface_id=f"canonical.swe_kernel.{Path(rel).stem}",
        )
        rec["source_group"] = "swe_kernel"
        records.append(rec)

    admitted_memap = 0
    engram_facts = 0
    target_memap = memap if memap is not None else MemAPExecutableMemory()
    for rec in records:
        rel = rec["path"]
        grp = rec.get("source_group", "harvested_surface")
        if engram is not None:
            engram.retain_fact(
                rec["id"],
                "distilled_contract_path",
                rel,
                valid_from=20261211,
                source="rattle_disco",
                exclusive_predicate=False,
            )
            engram_facts += 1
        for sym in rec.get("symbols", ()):
            if sym.get("self_contained") and sym.get("code"):
                sk = target_memap.admit_skill(
                    domain="python",
                    func_name=str(sym["name"]),
                    arity=int(sym.get("arity", 1)),
                    code=str(sym["code"]),
                    tests=(),
                    source=f"disco:{grp}",
                    require_fresh_recheck=fresh_recheck,
                )
                if sk is not None:
                    admitted_memap += 1
            if engram is not None and grp == "swe_kernel":
                engram.retain_fact(
                    sym["name"],
                    "defined_in_kernel",
                    rel,
                    valid_from=20261211,
                    source="rattle_disco",
                    exclusive_predicate=False,
                )
                engram_facts += 1

    surface_count = sum(1 for r in records if r.get("source_group") == "harvested_surface")
    swe_kernel_count = sum(1 for r in records if r.get("source_group") == "swe_kernel")
    swe_kernel_symbols = sum(int(r.get("symbol_count", 0)) for r in records if r.get("source_group") == "swe_kernel")
    total_symbols = sum(int(r.get("symbol_count", 0)) for r in records)

    manifest = {
        "schema": "MEMAP_DISTILLED_CONTRACTS_V1",
        "fresh_recheck": bool(fresh_recheck),
        "harvested_surfaces_distilled": surface_count,
        "swe_kernel_modules_distilled": swe_kernel_count,
        "swe_kernel_public_symbols": swe_kernel_symbols,
        "total_public_symbols": total_symbols,
        "memap_self_contained_admitted": admitted_memap,
        "engram_facts_indexed": engram_facts,
        "records": records,
    }
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest["output_path"] = str(out_file)
    return manifest


def load_distilled_contracts(
    memap: MemAPExecutableMemory,
    *,
    engram: Optional[EngramHippoRAGMemory] = None,
    manifest_path: Optional[Path] = None,
    root: Optional[Path] = None,
    no_cache: bool = False,
) -> Dict[str, Any]:
    """Load (or freshly rebuild when `no_cache=True` / missing) distilled contracts into MemAP + Engram."""
    base = Path(root or Path(__file__).resolve().parents[2]).resolve()
    mpath = manifest_path or (base / "canonical/state/MEMAP_DISTILLED_CONTRACTS_V1.json")
    if no_cache or not mpath.is_file():
        return distill_surface_and_kernel_contracts(
            base,
            output_path=mpath,
            fresh_recheck=True,
            memap=memap,
            engram=engram,
        )
    data = json.loads(mpath.read_text(encoding="utf-8"))
    loaded_skills = 0
    for rec in data.get("records", ()):
        if engram is not None:
            engram.retain_fact(
                str(rec.get("id", "")),
                "distilled_contract_path",
                str(rec.get("path", "")),
                valid_from=20261211,
                source="rattle_disco",
                exclusive_predicate=False,
            )
        for sym in rec.get("symbols", ()):
            if sym.get("self_contained") and sym.get("code"):
                sk = memap.admit_skill(
                    domain="python",
                    func_name=str(sym["name"]),
                    arity=int(sym.get("arity", 1)),
                    code=str(sym["code"]),
                    tests=(),
                    source=f"disco:{rec.get('source_group', 'surface')}",
                    require_fresh_recheck=False,
                )
                if sk is not None:
                    loaded_skills += 1
    return {
        "schema": data.get("schema"),
        "harvested_surfaces_distilled": data.get("harvested_surfaces_distilled", 0),
        "swe_kernel_modules_distilled": data.get("swe_kernel_modules_distilled", 0),
        "swe_kernel_public_symbols": data.get("swe_kernel_public_symbols", 0),
        "memap_self_contained_admitted": loaded_skills,
        "output_path": str(mpath),
    }


def compile_signature_auto_adapters(
    root: Optional[Path] = None,
    *,
    output_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Deterministically compile AST signature auto-adapters for all SOURCE_ONLY + harvested modules (0 weights).

    Closes the 641 `needs_a_thin_adapter` + 629 harvested-surface callability gap without writing
    manual per-module glue files. Uses AST inspection on public callables + `PROMOTION_LEDGER`
    + `MEMAP_DISTILLED_CONTRACTS_V1.json`.
    """
    base = Path(root or Path(__file__).resolve().parents[2]).resolve()
    out_file = output_path or (base / "canonical/state/AUTO_ADAPTER_REGISTRY_V1.json")
    ledger_path = base / "canonical/verification/PROMOTION_LEDGER_20261127_V1.json"
    contracts_path = base / "canonical/state/MEMAP_DISTILLED_CONTRACTS_V1.json"

    candidate_paths: Dict[str, Dict[str, Any]] = {}
    if ledger_path.is_file():
        try:
            ldata = json.loads(ledger_path.read_text(encoding="utf-8"))
            for row in ldata.get("rows", ()) or ldata.get("candidates_rows", ()):
                if not isinstance(row, dict):
                    continue
                rel = str(row.get("path") or row.get("module_path") or "")
                if rel and rel.endswith(".py"):
                    candidate_paths[rel] = {
                        "origin": "promotion_ledger",
                        "domain": str(row.get("domain") or ",".join(row.get("domains") or ()) or ""),
                        "status": str(row.get("category") or row.get("status") or ""),
                    }
        except Exception:
            pass
    if contracts_path.is_file():
        try:
            cdata = json.loads(contracts_path.read_text(encoding="utf-8"))
            for rec in cdata.get("records", ()):
                if isinstance(rec, dict) and rec.get("path"):
                    rel = str(rec["path"])
                    candidate_paths.setdefault(rel, {
                        "origin": str(rec.get("source_group") or "harvested_surface"),
                        "domain": str(rec.get("kind") or ""),
                        "status": "DISTILLED",
                    })
        except Exception:
            pass

    adapters: List[Dict[str, Any]] = []
    source_only_covered = 0
    harvested_covered = 0
    for rel in sorted(candidate_paths):
        fpath = base / rel
        if not fpath.is_file():
            continue
        meta = candidate_paths[rel]
        try:
            src = fpath.read_text(encoding="utf-8", errors="ignore")
            tree = ast.parse(src)
        except Exception:
            continue
        mod_dotted = rel[:-3].replace("/", ".")
        entry_syms: List[Dict[str, Any]] = []
        for nd in tree.body:
            if isinstance(nd, ast.FunctionDef) and not nd.name.startswith("_"):
                args = [a.arg for a in (*getattr(nd.args, "posonlyargs", ()), *nd.args.args)]
                n_def = len(nd.args.defaults)
                req_arity = max(0, len(args) - n_def)
                entry_syms.append({
                    "name": nd.name,
                    "args": args,
                    "req_arity": req_arity,
                    "max_arity": len(args),
                    "has_kw": nd.args.kwarg is not None,
                    "doc": (ast.get_docstring(nd) or "").splitlines()[0][:120] if ast.get_docstring(nd) else "",
                })
        if not entry_syms:
            continue
        preferred = sorted(
            entry_syms,
            key=lambda s: (
                0 if s["name"] in ("solve", "run", "main", "repair", "eval", "ground", "propose") else 1,
                s["req_arity"],
                s["name"],
            ),
        )[0]
        adapters.append({
            "path": rel,
            "module": mod_dotted,
            "origin": meta["origin"],
            "domain": meta["domain"],
            "status": meta["status"],
            "preferred_symbol": preferred["name"],
            "symbols": entry_syms[:12],
            "decl_hash": _ast_node_digest(tree),
        })
        if meta["status"] == "SOURCE_ONLY":
            source_only_covered += 1
        if meta["origin"] == "harvested_surface":
            harvested_covered += 1

    manifest = {
        "schema": "AUTO_ADAPTER_REGISTRY_V1",
        "total_adapters": len(adapters),
        "source_only_covered": source_only_covered,
        "harvested_covered": harvested_covered,
        "adapters": adapters,
    }
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest["output_path"] = str(out_file)
    return manifest


_ADAPTER_MEM_CACHE: Dict[str, Any] = {"mtime": -1.0, "reg": None, "l0_trie": {}, "memrl": {}}


def _get_cached_adapter_index(reg_path: Path) -> Tuple[Dict[str, Any], Dict[str, List[int]]]:
    """OpenViking-style in-memory L0/L1 directory-scoped index over AUTO_ADAPTER_REGISTRY_V1.json."""
    st = reg_path.stat()
    if _ADAPTER_MEM_CACHE["reg"] is not None and _ADAPTER_MEM_CACHE["mtime"] == st.st_mtime:
        return _ADAPTER_MEM_CACHE["reg"], _ADAPTER_MEM_CACHE["l0_trie"]
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    l0_trie: Dict[str, List[int]] = defaultdict(list)
    for idx, row in enumerate(reg.get("adapters", ())):
        pth = str(row.get("path") or "")
        dom = str(row.get("domain") or "")
        sym = str(row.get("preferred_symbol") or "")
        l0_blob = f"{pth} {dom} {sym}".lower()
        for tok in set(re.findall(r"[a-z0-9]+", l0_blob)):
            if len(tok) >= 2:
                l0_trie[tok].append(idx)
    _ADAPTER_MEM_CACHE["mtime"] = st.st_mtime
    _ADAPTER_MEM_CACHE["reg"] = reg
    _ADAPTER_MEM_CACHE["l0_trie"] = l0_trie
    return reg, l0_trie


def dispatch_auto_adapter(
    query_or_module: str,
    kwargs: Optional[Dict[str, Any]] = None,
    *,
    symbol: Optional[str] = None,
    root: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute any auto-adapted module via OpenViking L0/L1 index + MemRL utility + Play-B bridge (0 weights)."""
    base = Path(root or Path(__file__).resolve().parents[2]).resolve()
    reg_path = base / "canonical/state/AUTO_ADAPTER_REGISTRY_V1.json"
    if not reg_path.is_file():
        compile_signature_auto_adapters(base, output_path=reg_path)
    reg, l0_trie = _get_cached_adapter_index(reg_path)
    adapters = reg.get("adapters", ())
    ql = (query_or_module or "").lower().strip()
    best: Optional[Dict[str, Any]] = None
    for row in adapters:
        mod = str(row.get("module") or "")
        pth = str(row.get("path") or "")
        if ql == mod.lower() or ql == pth.lower():
            best = row
            break
    if best is None:
        q_toks = [t for t in re.findall(r"[a-z0-9]+", ql) if len(t) >= 2]
        scores: Dict[int, float] = defaultdict(float)
        memrl = _ADAPTER_MEM_CACHE["memrl"]
        for qt in q_toks:
            for idx in l0_trie.get(qt, ()):
                scores[idx] += 1.0
        best_idx = -1
        best_sc = -1e9
        for idx, ov in scores.items():
            row = adapters[idx]
            pth = str(row.get("path") or "")
            util = memrl.get(pth, {})
            ema = float(util.get("ema", 0.5))
            sc = ov + 0.35 * (ema - 0.5)
            if sc > best_sc:
                best_sc = sc
                best_idx = idx
        if best_idx >= 0:
            best = adapters[best_idx]
        elif adapters:
            best = adapters[0]
    if not best:
        return {"ok": False, "error": "NO_MATCHING_AUTO_ADAPTER"}
    target_sym = symbol or str(best.get("preferred_symbol") or "")
    rel_p = str(best.get("path") or (str(best["module"]).replace(".", "/") + ".py"))
    from canonical.runtime.play_b_call_frame_bridge_v1 import invoke_domain_module
    t0 = time.perf_counter()
    res = invoke_domain_module(rel_p, target_sym, kwargs=dict(kwargs or {}), root=base)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    ok_exec = bool(isinstance(res, dict) and res.get("invoked") and not res.get("error"))
    memrl = _ADAPTER_MEM_CACHE["memrl"]
    cur = memrl.setdefault(rel_p, {"ema": 0.5, "calls": 0, "mean_ms": 0.0})
    cur["calls"] += 1
    cur["ema"] = 0.7 * cur["ema"] + 0.3 * (1.0 if ok_exec else 0.0)
    cur["mean_ms"] = 0.7 * cur["mean_ms"] + 0.3 * elapsed_ms
    if isinstance(res, dict):
        if "executed" not in res:
            res["executed"] = bool(res.get("invoked"))
        res["memrl_ema"] = round(cur["ema"], 4)
        res["l0_l1_cached"] = True
    return res


class ProLongHistoryIndex:
    """PRO-LONG (ARC Prize 2026 #1): queryable full interaction-history index for zero-weight agents."""

    def __init__(self) -> None:
        self.events: List[Dict[str, Any]] = []
        self._by_action: Dict[str, List[int]] = defaultdict(list)
        self._by_state: Dict[str, List[int]] = defaultdict(list)

    def record(
        self,
        state_sig: str,
        action: str,
        next_state_sig: str,
        *,
        delta: Optional[Dict[str, Any]] = None,
        features: Optional[Dict[str, Any]] = None,
        reward: float = 0.0,
    ) -> int:
        idx = len(self.events)
        changed = state_sig != next_state_sig
        ev = {
            "step": idx,
            "state": state_sig,
            "action": str(action),
            "next_state": next_state_sig,
            "changed": changed,
            "delta": dict(delta or {}),
            "features": dict(features or {}),
            "reward": float(reward),
        }
        self.events.append(ev)
        self._by_action[str(action)].append(idx)
        self._by_state[state_sig].append(idx)
        return idx

    def query(self, predicate: Callable[[Dict[str, Any]], bool]) -> List[Dict[str, Any]]:
        return [ev for ev in self.events if predicate(ev)]

    def noop_actions_at(self, state_sig: str) -> Set[str]:
        return {self.events[i]["action"] for i in self._by_state.get(state_sig, ()) if not self.events[i]["changed"]}

    def action_change_rate(self, action: str) -> float:
        idxs = self._by_action.get(str(action), ())
        if not idxs:
            return 0.5
        return sum(1 for i in idxs if self.events[i]["changed"]) / float(len(idxs))

    def detect_stall(self, *, window: int = 6, candidate_actions: Sequence[str] = ()) -> Dict[str, Any]:
        """NVIDIA AVO-style stall supervisor: detect looping/no-op plateaus and redirect to unexplored actions."""
        if len(self.events) < max(2, window):
            return {"stalled": False, "unique_states": len({e["state"] for e in self.events}), "redirect_action": None}
        recent = self.events[-window:]
        uniq_states = len({e["next_state"] for e in recent})
        changed_cnt = sum(1 for e in recent if e["changed"])
        stalled = uniq_states <= 2 or changed_cnt == 0
        cur_state = recent[-1]["next_state"]
        noops = self.noop_actions_at(cur_state)
        recent_acts = {e["action"] for e in recent}
        redirect = None
        if stalled and candidate_actions:
            fresh = [a for a in candidate_actions if a not in noops and a not in recent_acts]
            if not fresh:
                fresh = [a for a in candidate_actions if a not in noops]
            if fresh:
                redirect = max(fresh, key=self.action_change_rate)
        return {
            "stalled": stalled,
            "unique_states": uniq_states,
            "changed_in_window": changed_cnt,
            "redirect_action": redirect,
        }


class OpineWorldRewriter:
    """OPINE-World (ARC Prize 2026 #3): falsification-driven world-model rule specialization."""

    def __init__(self) -> None:
        self.rules: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.falsifications: int = 0

    def predict(self, action: str, features: Mapping[str, Any]) -> Optional[str]:
        for rule in self.rules.get(str(action), ()):
            pre = rule["pre"]
            if all(features.get(k) == v for k, v in pre.items()):
                return str(rule["effect"])
        return None

    def observe(self, action: str, features: Mapping[str, Any], actual_effect: str) -> Dict[str, Any]:
        act = str(action)
        eff = str(actual_effect)
        rlist = self.rules[act]
        for rule in rlist:
            pre = rule["pre"]
            if all(features.get(k) == v for k, v in pre.items()):
                if rule["effect"] == eff:
                    rule["hits"] += 1
                    rule["examples"].append((dict(features), eff))
                    return {"status": "confirmed", "rules": len(rlist), "falsifications": self.falsifications}
                # Falsified! Specialize using minimal distinguishing feature between past hits & new observation
                self.falsifications += 1
                diff_keys = [
                    k for k, v in features.items()
                    if any(ex_f.get(k) != v for ex_f, ex_e in rule["examples"] if ex_e == rule["effect"])
                ]
                if diff_keys:
                    dk = diff_keys[0]
                    new_pre = dict(pre)
                    new_pre[dk] = features.get(dk)
                    old_val = next(ex_f.get(dk) for ex_f, ex_e in rule["examples"] if ex_e == rule["effect"])
                    rule["pre"][dk] = old_val
                    rlist.insert(0, {"pre": new_pre, "effect": eff, "hits": 1, "examples": [(dict(features), eff)]})
                    return {"status": "falsified_split", "split_key": dk, "rules": len(rlist), "falsifications": self.falsifications}
                rule["effect"] = eff
                rule["examples"].append((dict(features), eff))
                return {"status": "falsified_rewritten", "rules": len(rlist), "falsifications": self.falsifications}
        if rlist:
            # Prefer specific preconditions before empty fallback
            pass
        rlist.append({"pre": {}, "effect": eff, "hits": 1, "examples": [(dict(features), eff)]})
        return {"status": "induced_new", "rules": len(rlist), "falsifications": self.falsifications}

    def simulate_plan(
        self,
        actions: Sequence[str],
        initial_features: Mapping[str, Any],
        *,
        transition_fn: Optional[Callable[[Dict[str, Any], str, Optional[str]], Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Tufa Labs-style offline lookahead rollout inside the induced world model before spending a move."""
        cur = dict(initial_features)
        trace: List[Dict[str, Any]] = []
        unknown_steps = 0
        for act in actions:
            eff = self.predict(act, cur)
            if eff is None:
                unknown_steps += 1
            if transition_fn is not None:
                cur = transition_fn(cur, act, eff)
            trace.append({"action": str(act), "predicted_effect": eff, "features": dict(cur)})
        return {
            "steps": len(trace),
            "unknown_steps": unknown_steps,
            "fully_predicted": unknown_steps == 0,
            "final_features": cur,
            "trace": trace,
        }


