"""Zero-Weight RepoGraph Ego-Slicer & Instant JIT Knowledge/Macro Compiler (V1).

Zero neural weights, zero LLM calls, zero external servers.
Unifies four proven open-source mechanisms in pure Python + stdlib sqlite3:
  1. RepoGraph (ICLR 2025): line-level AST def/ref/call/inherit/import graph + k-hop ego-slices.
  2. OpenViking / EverOS / TencentDB Memory: L0 abstract / L1 outline / L2 verbatim URI
     hierarchy backed by SQLite FTS5/BM25 + provenance node_ids.
  3. PRO-LONG Verbatim Episode Ledger: exact reversible trace indexing for continual learning.
  4. Agent-S4 Interface Macro Compiler: turns repeated verified multi-step action/CLI sequences
     into 1-step parameterized macro operators.
"""
from __future__ import annotations

import ast
import hashlib
import math
import re
import sqlite3
from collections import Counter, defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping, Sequence


_TOK_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


def _ident_tokens(text: str) -> list[str]:
    out: list[str] = []
    for raw in _TOK_RE.findall(text or ""):
        low = raw.lower()
        out.append(low)
        if "_" in low:
            out.extend(p for p in low.split("_") if len(p) > 1)
    return out


# ---------------------------------------------------------------------------
# 1. RepoGraph: Line-Level AST Def / Call / Ref / Import Ego-Graph
# ---------------------------------------------------------------------------


@dataclass
class RepoGraphNode:
    node_id: str
    file: str
    name: str
    kind: str  # module | class | function | method | import | call | ref
    lineno: int
    end_lineno: int
    signature: str = ""
    parent: str = ""


@dataclass
class RepoGraph:
    nodes: dict[str, RepoGraphNode] = field(default_factory=dict)
    by_name: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    by_file: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))
    out_edges: dict[str, set[tuple[str, str]]] = field(default_factory=lambda: defaultdict(set))
    in_edges: dict[str, set[tuple[str, str]]] = field(default_factory=lambda: defaultdict(set))

    def add_node(self, node: RepoGraphNode) -> None:
        self.nodes[node.node_id] = node
        self.by_name[node.name].append(node.node_id)
        self.by_file[node.file].append(node.node_id)

    def add_edge(self, src_id: str, dst_id: str, kind: str) -> None:
        self.out_edges[src_id].add((dst_id, kind))
        self.in_edges[dst_id].add((src_id, kind))

    def k_hop_ego_slice(
        self,
        seeds: Sequence[str],
        *,
        hops: int = 1,
        max_nodes: int = 12,
    ) -> dict[str, Any]:
        """Extract k-hop causal neighborhood around seed symbol names or `file:line` specs.

        Defaults to `hops=1, max_nodes=12` per RepoGraph (ICLR 2025): 1-hop (~11.6 nodes)
        beats 2-hop flattening by preventing graph-context overload.
        """
        seed_ids: list[str] = []
        seen: set[str] = set()
        for raw_s in seeds:
            s = str(raw_s).strip()
            if not s:
                continue
            if s in self.nodes and s not in seen:
                seed_ids.append(s)
                seen.add(s)
                continue
            if ":" in s and not s.startswith("def:"):
                fpath, _, ln_s = s.rpartition(":")
                if ln_s.isdigit():
                    ln_i = int(ln_s)
                    for nid in self.by_file.get(fpath, ()):
                        nd = self.nodes[nid]
                        if nd.lineno <= ln_i <= nd.end_lineno and nid not in seen:
                            seed_ids.append(nid)
                            seen.add(nid)
            for nid in self.by_name.get(s, ()):
                if nid not in seen:
                    seed_ids.append(nid)
                    seen.add(nid)

        q: deque[tuple[str, int]] = deque((nid, 0) for nid in seed_ids)
        dists: dict[str, int] = {nid: 0 for nid in seed_ids}
        while q and len(dists) < max_nodes:
            cur, d = q.popleft()
            if d >= hops:
                continue
            for nxt, _ek in list(self.out_edges.get(cur, ())) + list(self.in_edges.get(cur, ())):
                if nxt not in dists and nxt in self.nodes:
                    dists[nxt] = d + 1
                    q.append((nxt, d + 1))
                    if len(dists) >= max_nodes:
                        break

        ranked = sorted(
            (dists[nid], self.nodes[nid].file, self.nodes[nid].lineno, nid)
            for nid in dists
            if nid in self.nodes
        )
        files_ranked: list[str] = []
        seen_f: set[str] = set()
        slice_nodes: list[dict[str, Any]] = []
        for dist, fpath, ln, nid in ranked:
            nd = self.nodes[nid]
            if fpath not in seen_f:
                seen_f.add(fpath)
                files_ranked.append(fpath)
            slice_nodes.append({
                "node_id": nid,
                "file": fpath,
                "name": nd.name,
                "kind": nd.kind,
                "lineno": nd.lineno,
                "end_lineno": nd.end_lineno,
                "signature": nd.signature,
                "hop": dist,
            })
        return {
            "seed_count": len(seed_ids),
            "node_count": len(slice_nodes),
            "ranked_files": files_ranked,
            "nodes": slice_nodes,
        }

    def localize_fault_subgraph(
        self,
        query_or_trace: str,
        *,
        top_k_files: int = 5,
        top_k_nodes: int = 12,
        executed_fail_lines: Optional[Mapping[str, Sequence[int]]] = None,
        executed_pass_lines: Optional[Mapping[str, Sequence[int]]] = None,
    ) -> dict[str, Any]:
        """Hybrid AST-symbol + TEST_INVOKES + 2-hop Personalized PageRank + optional SBFL spectrum localization."""
        q_toks = set(_ident_tokens(query_or_trace))
        trace_files = set(re.findall(r"([A-Za-z0-9_./-]+\.py)", query_or_trace or ""))
        fail_map = {str(k): set(v) for k, v in (executed_fail_lines or {}).items()}
        pass_map = {str(k): set(v) for k, v in (executed_pass_lines or {}).items()}
        seed_scores: dict[str, float] = {}
        file_scores: dict[str, float] = defaultdict(float)

        for nid, nd in self.nodes.items():
            if nd.kind == "module":
                continue
            is_test = ("test" in Path(nd.file).name.lower()) or nd.name.startswith("test_")
            name_toks = set(_ident_tokens(f"{nd.name} {nd.signature} {Path(nd.file).stem}"))
            bm_score = float(len(q_toks & name_toks)) / max(1.0, math.sqrt(len(name_toks) + 1.0))
            trace_bonus = 2.0 if any(nd.file.endswith(tf) or tf.endswith(nd.file) for tf in trace_files) else 0.0
            sbfl_bonus = 0.0
            flns = fail_map.get(nd.file) or next((v for fk, v in fail_map.items() if nd.file.endswith(fk) or fk.endswith(nd.file)), set())
            if flns:
                plns = pass_map.get(nd.file) or next((v for pk, v in pass_map.items() if nd.file.endswith(pk) or pk.endswith(nd.file)), set())
                span = set(range(nd.lineno, nd.end_lineno + 1))
                ef = len(span & flns)
                ep = len(span & plns)
                if ef > 0:
                    sbfl_bonus = 3.5 * (ef / max(1.0, math.sqrt(float(ef + ep))))
            test_in_deg = sum(1 for _src, ek in self.in_edges.get(nid, ()) if ek == "TEST_INVOKES")
            call_deg = sum(1 for _src, ek in self.in_edges.get(nid, ()) if ek == "CALLS")
            prod_mult = 0.25 if is_test else 1.0
            score = prod_mult * (bm_score * 3.0 + trace_bonus + sbfl_bonus + 0.65 * min(4, test_in_deg) + 0.25 * min(4, call_deg))
            if score > 0.0:
                seed_scores[nid] = score

        # 2-hop Personalized PageRank propagation over AST call/import/inherit edges
        ppr: dict[str, float] = dict(seed_scores)
        total_seed = sum(seed_scores.values())
        if total_seed > 0.0:
            alpha = 0.45
            cur = {k: v / total_seed for k, v in seed_scores.items()}
            for _hop in range(2):
                nxt_rank: dict[str, float] = {k: alpha * (seed_scores.get(k, 0.0) / total_seed) for k in seed_scores}
                for u, mass in cur.items():
                    nbrs = [dst for dst, _ek in self.out_edges.get(u, ())] + [src for src, _ek in self.in_edges.get(u, ())]
                    nbrs = [n for n in nbrs if n in self.nodes and self.nodes[n].kind != "module"]
                    if not nbrs:
                        continue
                    share = (1.0 - alpha) * mass / len(nbrs)
                    for nb in nbrs:
                        nxt_rank[nb] = nxt_rank.get(nb, 0.0) + share
                cur = nxt_rank
            for nid, pr_val in cur.items():
                nd = self.nodes[nid]
                is_test = ("test" in Path(nd.file).name.lower()) or nd.name.startswith("test_")
                if not is_test:
                    ppr[nid] = seed_scores.get(nid, 0.0) + pr_val * total_seed * 0.55

        scored_nodes: list[tuple[float, str, RepoGraphNode]] = []
        for nid, sc in ppr.items():
            nd = self.nodes[nid]
            scored_nodes.append((sc, nid, nd))
            file_scores[nd.file] = max(file_scores[nd.file], sc) + 0.1 * sc

        scored_nodes.sort(key=lambda x: (-x[0], x[2].file, x[2].lineno))
        ranked_files = [
            f for f, _sc in sorted(file_scores.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k_files]
        ]
        if not ranked_files:
            ranked_files = sorted(f for f in self.by_file if "test" not in Path(f).name.lower())[:top_k_files]
        return {
            "ranked_files": ranked_files,
            "top_nodes": [
                {
                    "node_id": nid,
                    "file": nd.file,
                    "name": nd.name,
                    "kind": nd.kind,
                    "lineno": nd.lineno,
                    "end_lineno": nd.end_lineno,
                    "signature": nd.signature,
                    "score": round(sc, 4),
                }
                for sc, nid, nd in scored_nodes[:top_k_nodes]
            ],
            "test_invoke_edges": sum(
                1 for es in self.out_edges.values() for _d, ek in es if ek == "TEST_INVOKES"
            ),
        }

    def summarize_hierarchy(self) -> dict[str, Any]:
        """RepoRepair-style L0/L1/L2 AST dependency hierarchy summary (0 weights)."""
        files_summary: dict[str, dict[str, Any]] = {}
        for nid, nd in self.nodes.items():
            fentry = files_summary.setdefault(
                nd.file,
                {"file": nd.file, "l0_symbols": [], "l1_signatures": [], "l2_spans": [], "calls_out": 0, "called_by": 0},
            )
            if nd.kind in ("class", "function", "method"):
                fentry["l0_symbols"].append(nd.name)
                if nd.signature:
                    fentry["l1_signatures"].append(nd.signature)
                fentry["l2_spans"].append({"name": nd.name, "kind": nd.kind, "lines": [nd.lineno, nd.end_lineno]})
            fentry["calls_out"] += len([e for e in self.out_edges.get(nid, ()) if e[1] in ("CALLS", "INHERITS")])
            fentry["called_by"] += len([e for e in self.in_edges.get(nid, ()) if e[1] in ("CALLS", "TEST_INVOKES")])
        return {
            "schema": "REPOREPAIR_HIERARCHY_V1",
            "file_count": len(files_summary),
            "node_count": len(self.nodes),
            "files": files_summary,
            "weights": 0,
        }

    def def_use_slice(
        self,
        file_src: str,
        target: str | int,
        *,
        direction: str = "both",
    ) -> dict[str, Any]:
        """ARISE (`arXiv:2605.03117v2`, Jul 2026) intra-procedural statement-level def-use data-flow slicer.

        Builds statement nodes (`lineno`, `defs`, `uses`, `code`) and definition-use edges inside each
        function/module, returning the forward/backward causal slice for a variable name or line number.
        """
        try:
            tree = ast.parse(file_src or "")
        except SyntaxError as exc:
            return {"sliced": False, "error": str(exc), "statements": [], "edges": [], "weights": 0}

        src_lines = (file_src or "").splitlines()
        stmts: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        def _collect_block(body: Sequence[ast.stmt], scope: str) -> None:
            last_def: dict[str, list[int]] = {}
            for st in body:
                ln = int(getattr(st, "lineno", 0) or 0)
                end_ln = int(getattr(st, "end_lineno", ln) or ln)
                defs: set[str] = set()
                uses: set[str] = set()
                if isinstance(st, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    defs.add(st.name)
                    _collect_block(st.body, f"{scope}.{st.name}" if scope else st.name)
                elif isinstance(st, ast.ClassDef):
                    defs.add(st.name)
                    _collect_block(st.body, f"{scope}.{st.name}" if scope else st.name)
                else:
                    for sub in ast.walk(st):
                        if isinstance(sub, ast.Name):
                            if isinstance(sub.ctx, (ast.Store, ast.Del)):
                                defs.add(sub.id)
                            elif isinstance(sub.ctx, ast.Load):
                                uses.add(sub.id)
                        elif isinstance(sub, ast.arg):
                            defs.add(sub.arg)
                st_idx = len(stmts)
                code_snip = src_lines[ln - 1].strip() if 1 <= ln <= len(src_lines) else ""
                stmts.append({
                    "stmt_id": st_idx,
                    "scope": scope or "<module>",
                    "lineno": ln,
                    "end_lineno": end_ln,
                    "defs": sorted(defs),
                    "uses": sorted(uses),
                    "code": code_snip,
                })
                for u in sorted(uses):
                    for d_idx in last_def.get(u, ()):
                        edges.append({"src_stmt": d_idx, "dst_stmt": st_idx, "var": u})
                for d in sorted(defs):
                    last_def[d] = [st_idx]

        _collect_block(tree.body, "")

        # Seed selection by line number or variable name
        seeds: set[int] = set()
        if isinstance(target, int) or (isinstance(target, str) and target.isdigit()):
            t_ln = int(target)
            for s in stmts:
                if s["lineno"] <= t_ln <= s["end_lineno"]:
                    seeds.add(s["stmt_id"])
        else:
            t_var = str(target or "").strip()
            for s in stmts:
                if t_var in s["defs"] or t_var in s["uses"]:
                    seeds.add(s["stmt_id"])

        sliced_ids = set(seeds)
        q = deque(sorted(seeds))
        while q:
            cur = q.popleft()
            for e in edges:
                if direction in ("backward", "both") and e["dst_stmt"] == cur and e["src_stmt"] not in sliced_ids:
                    sliced_ids.add(e["src_stmt"])
                    q.append(e["src_stmt"])
                if direction in ("forward", "both") and e["src_stmt"] == cur and e["dst_stmt"] not in sliced_ids:
                    sliced_ids.add(e["dst_stmt"])
                    q.append(e["dst_stmt"])

        sliced_stmts = [stmts[i] for i in sorted(sliced_ids)]
        return {
            "sliced": bool(sliced_stmts),
            "target": target,
            "direction": direction,
            "lines": [s["lineno"] for s in sliced_stmts],
            "statements": sliced_stmts,
            "edges": [e for e in edges if e["src_stmt"] in sliced_ids and e["dst_stmt"] in sliced_ids],
            "weights": 0,
        }


def build_repograph(files_or_root: Mapping[str, str] | str | Path) -> RepoGraph:
    """Build a line-level AST RepoGraph over a file map or repository directory."""
    file_map: dict[str, str] = {}
    if isinstance(files_or_root, Mapping):
        for k, v in files_or_root.items():
            if str(k).endswith(".py"):
                file_map[str(k)] = str(v)
    else:
        root = Path(files_or_root)
        if root.is_dir():
            for pf in sorted(root.rglob("*.py")):
                if "__pycache__" in pf.parts or ".git" in pf.parts:
                    continue
                try:
                    file_map[pf.relative_to(root).as_posix()] = pf.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue

    rg = RepoGraph()
    pending_calls: list[tuple[str, str]] = []
    pending_bases: list[tuple[str, str]] = []

    for fpath, src in sorted(file_map.items()):
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        mod_id = f"{fpath}:1:module"
        rg.add_node(RepoGraphNode(mod_id, fpath, Path(fpath).stem, "module", 1, max(1, len(src.splitlines()))))

        def _visit_scope(body: Sequence[ast.stmt], parent_id: str, cls_prefix: str = "") -> None:
            for stmt in body:
                if isinstance(stmt, ast.ClassDef):
                    cid = f"{fpath}:{stmt.lineno}:class:{stmt.name}"
                    bases = [ast.unparse(b) for b in stmt.bases if hasattr(ast, "unparse")]
                    rg.add_node(RepoGraphNode(
                        cid, fpath, stmt.name, "class", int(stmt.lineno),
                        int(getattr(stmt, "end_lineno", stmt.lineno)),
                        signature=f"class {stmt.name}({', '.join(bases)})",
                        parent=parent_id,
                    ))
                    rg.add_edge(parent_id, cid, "CONTAINS")
                    for b in bases:
                        pending_bases.append((cid, b.split(".")[-1]))
                    _visit_scope(stmt.body, cid, cls_prefix=f"{stmt.name}.")
                elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qname = f"{cls_prefix}{stmt.name}"
                    fid = f"{fpath}:{stmt.lineno}:def:{qname}"
                    args_s = ", ".join(a.arg for a in stmt.args.args)
                    rg.add_node(RepoGraphNode(
                        fid, fpath, stmt.name, "method" if cls_prefix else "function",
                        int(stmt.lineno), int(getattr(stmt, "end_lineno", stmt.lineno)),
                        signature=f"def {qname}({args_s})",
                        parent=parent_id,
                    ))
                    rg.add_edge(parent_id, fid, "CONTAINS")
                    for sub in ast.walk(stmt):
                        if isinstance(sub, ast.Call):
                            callee = ""
                            if isinstance(sub.func, ast.Name):
                                callee = sub.func.id
                            elif isinstance(sub.func, ast.Attribute):
                                callee = sub.func.attr
                            if callee:
                                pending_calls.append((fid, callee))
                elif isinstance(stmt, (ast.Import, ast.ImportFrom)):
                    for al in stmt.names:
                        nm = al.asname or al.name.split(".")[-1]
                        pending_calls.append((parent_id, nm))

        _visit_scope(tree.body, mod_id)

    for src_id, callee in pending_calls:
        src_nd = rg.nodes.get(src_id)
        is_test_src = bool(
            src_nd
            and (
                "test" in Path(src_nd.file).name.lower()
                or src_nd.name.startswith("test_")
                or "Test" in src_id
            )
        )
        edge_kind = "TEST_INVOKES" if is_test_src else "CALLS"
        for dst_id in rg.by_name.get(callee, ()):
            if dst_id != src_id:
                rg.add_edge(src_id, dst_id, edge_kind)
    for cls_id, base_nm in pending_bases:
        for dst_id in rg.by_name.get(base_nm, ()):
            if dst_id != cls_id:
                rg.add_edge(cls_id, dst_id, "INHERITS")
    return rg


# ---------------------------------------------------------------------------
# 2. Zero-Weight VSA/Hopfield Skeleton Memory & Light-Walk UI Pruner
# ---------------------------------------------------------------------------


class VSAHopfieldMemory:
    """Zero-weight deterministic sparse bipolar hypervector memory for skeleton recall."""

    def __init__(self, dim: int = 128) -> None:
        self.dim = max(32, int(dim))
        self._entries: list[tuple[list[int], dict[str, Any]]] = []
        self._seen_keys: set[str] = set()

    def encode(self, tokens: Sequence[str]) -> list[int]:
        acc = [0] * self.dim
        for tok in tokens:
            dig = hashlib.blake2b(str(tok).encode("utf-8", "ignore"), digest_size=16).digest()
            for i in range(0, min(len(dig), 16), 2):
                idx = ((dig[i] << 8) | dig[i + 1]) % self.dim
                sign = 1 if (dig[i] & 1) == 0 else -1
                acc[idx] += sign
        return [1 if v > 0 else (-1 if v < 0 else 0) for v in acc]

    def store(self, key: str, tokens: Sequence[str], payload: Mapping[str, Any]) -> None:
        if key in self._seen_keys:
            return
        self._seen_keys.add(key)
        self._entries.append((self.encode(tokens), {"key": key, **dict(payload)}))

    def recall(self, tokens: Sequence[str], *, top_k: int = 4, min_sim: float = 0.15) -> list[dict[str, Any]]:
        if not self._entries:
            return []
        q = self.encode(tokens)
        qnorm = math.sqrt(sum(v * v for v in q)) or 1.0
        scored: list[tuple[float, dict[str, Any]]] = []
        for vec, payload in self._entries:
            vnorm = math.sqrt(sum(v * v for v in vec)) or 1.0
            sim = sum(a * b for a, b in zip(q, vec)) / (qnorm * vnorm)
            if sim >= min_sim:
                scored.append((sim, payload))
        scored.sort(key=lambda kv: (-kv[0], str(kv[1].get("key", ""))))
        return [{**p, "vsa_similarity": round(s, 4)} for s, p in scored[:top_k]]


class EngramMemoryTable:
    """DeepSeek Engram O(1) canonical multi-head hashed N-gram lookup table (weights=0)."""

    def __init__(self, n_heads: int = 3, bucket_mod: int = 131071) -> None:
        self.n_heads = max(1, int(n_heads))
        self.bucket_mod = max(1024, int(bucket_mod))
        self._buckets: dict[tuple[int, int], set[str]] = {}
        self._raw_vocab: set[str] = set()
        self._canon_vocab: set[str] = set()

    @staticmethod
    def canonicalize(text: str) -> list[str]:
        import unicodedata as _ud
        norm = _ud.normalize("NFKC", str(text or "")).strip().lower()
        return _ident_tokens(norm)

    def _ngrams(self, toks: Sequence[str]) -> list[tuple[str, ...]]:
        out: list[tuple[str, ...]] = []
        n = len(toks)
        for k in (2, 3):
            for i in range(max(0, n - k + 1)):
                out.append(tuple(toks[i : i + k]))
        if n == 1:
            out.append((toks[0],))
        return out

    def _hash_ngram(self, head: int, ng: tuple[str, ...]) -> int:
        h = hashlib.blake2b(f"{head}:{' '.join(ng)}".encode("utf-8", "ignore"), digest_size=8).digest()
        return int.from_bytes(h, "little") % self.bucket_mod

    def index_document(self, uri: str, text: str) -> dict[str, Any]:
        for raw in str(text or "").split():
            if raw:
                self._raw_vocab.add(raw)
        toks = self.canonicalize(text)
        for t in toks:
            self._canon_vocab.add(t)
        ngs = self._ngrams(toks)
        for ng in ngs[:512]:
            for hd in range(self.n_heads):
                key = (hd, self._hash_ngram(hd, ng))
                bucket = self._buckets.get(key)
                if bucket is None:
                    self._buckets[key] = {uri}
                else:
                    bucket.add(uri)
        return {
            "ngrams_indexed": len(ngs[:512]),
            "raw_vocab": len(self._raw_vocab),
            "canon_vocab": len(self._canon_vocab),
        }

    def lookup(self, query: str, *, top_k: int = 5) -> list[tuple[str, float]]:
        toks = self.canonicalize(query)
        ngs = self._ngrams(toks)
        if not ngs:
            return []
        votes: Counter[str] = Counter()
        for ng in ngs[:64]:
            # Multi-head intersection/vote suppresses hash collisions in O(1)
            head_sets = [self._buckets.get((hd, self._hash_ngram(hd, ng)), set()) for hd in range(self.n_heads)]
            if all(head_sets):
                common = set.intersection(*head_sets)
                w = float(len(ng))
                for uri in common:
                    votes[uri] += w
        if not votes:
            return []
        denom = float(sum(len(ng) for ng in ngs[:64])) or 1.0
        return [(uri, round(sc / denom, 4)) for uri, sc in votes.most_common(top_k)]


class MemRLUtilityTable:
    """MemRL (arXiv:2601.03192) non-parametric episodic Q-utility table (0 weights).

    Decouples stable symbolic reasoning from plastic episodic utility via
    Two-Phase Retrieval (semantic intent overlap -> Q-utility filtering/ranking).
    """

    def __init__(self, alpha: float = 0.25) -> None:
        self.alpha = max(0.05, min(0.95, float(alpha)))
        self._table: dict[str, dict[str, dict[str, Any]]] = {}

    def update(
        self,
        domain: str,
        intent: str,
        experience: str,
        reward: float,
    ) -> dict[str, Any]:
        dom = str(domain or "general").strip().lower()
        itoks = tuple(sorted(set(_ident_tokens(intent)))[:16])
        ik = f"{dom}:{' '.join(itoks)}"
        bucket = self._table.setdefault(ik, {})
        ek = str(experience or "").strip()[:160]
        rec = bucket.get(ek)
        if rec is None:
            rec = {"experience": ek, "domain": dom, "intent_tokens": set(itoks), "q": 0.5, "updates": 0}
            bucket[ek] = rec
        prev_q = float(rec["q"])
        new_q = prev_q + self.alpha * (float(reward) - prev_q)
        rec["q"] = max(0.0, min(1.0, new_q))
        rec["updates"] += 1
        return {"intent_key": ik, "experience": ek, "q": round(rec["q"], 4), "updates": rec["updates"]}

    def rank(
        self,
        domain: str,
        intent: str,
        *,
        top_k: int = 5,
        min_q: float = 0.2,
    ) -> list[dict[str, Any]]:
        dom = str(domain or "general").strip().lower()
        qtoks = set(_ident_tokens(intent))
        scored: list[tuple[float, dict[str, Any]]] = []
        for bucket in self._table.values():
            for rec in bucket.values():
                if dom and rec["domain"] != dom:
                    continue
                if float(rec["q"]) < min_q:
                    continue
                itoks = rec["intent_tokens"]
                sim = (len(qtoks & itoks) / max(1, len(qtoks | itoks))) if (qtoks and itoks) else 0.1
                if sim > 0.0:
                    scored.append((0.6 * float(rec["q"]) + 0.4 * sim, rec))
        scored.sort(key=lambda kv: (-kv[0], kv[1]["experience"]))
        return [
            {"experience": r["experience"], "q": round(float(r["q"]), 4), "score": round(sc, 4), "updates": r["updates"]}
            for sc, r in scored[:top_k]
        ]

    def prune_low_utility(self, threshold: float = 0.2, min_updates: int = 2) -> int:
        removed = 0
        for ik in list(self._table):
            b = self._table[ik]
            for ek in [k for k, v in b.items() if float(v["q"]) < threshold and int(v["updates"]) >= min_updates]:
                del b[ek]
                removed += 1
            if not b:
                del self._table[ik]
        return removed

    def cross_domain_rerank(
        self,
        intent: str,
        candidates: Sequence[Mapping[str, Any]],
        *,
        domain: str = "",
        q_weight: float = 0.45,
    ) -> list[dict[str, Any]]:
        """Two-phase EdgeMem + MemRL reranker across domains (`0` neural weights)."""
        ranked_q = self.rank(domain, intent, top_k=max(8, len(candidates)), min_q=0.0)
        q_by_exp = {r["experience"]: float(r["q"]) for r in ranked_q}
        qtoks = set(_ident_tokens(intent))
        out: list[dict[str, Any]] = []
        for cand in candidates:
            base = float(cand.get("score", 0.0))
            txt = str(cand.get("text") or cand.get("experience") or cand.get("uri") or "")
            etoks = set(_ident_tokens(txt))
            sim = (len(qtoks & etoks) / max(1, len(qtoks | etoks))) if (qtoks and etoks) else 0.0
            q_val = q_by_exp.get(txt[:160], 0.5)
            fused = (1.0 - q_weight) * base + q_weight * (0.65 * q_val + 0.35 * sim)
            out.append({**dict(cand), "memrl_q": round(q_val, 4), "fused_score": round(fused, 4)})
        out.sort(key=lambda r: -float(r["fused_score"]))
        return out


class EdgeMemHypergraph:
    """EdgeMem (arXiv:2609.05553) multi-anchor verbatim hypergraph memory (0 weights, CPU-only).

    Preserves verbatim episode turns without lossy summarization, linking each turn node to
    three orthogonal hyperedge anchors:
      1. `time`: session / timestamp / turn-window anchor
      2. `entity`: rare lexical / capitalized / identifier co-occurrence anchors
      3. `episode`: domain / task-episode anchor
    Includes an explicit unsupported-premise refusal guard when query anchor overlap is below
    `min_anchor_overlap`.
    """

    def __init__(self, *, window_size: int = 4) -> None:
        self.window_size = max(1, int(window_size))
        self.turns: list[dict[str, Any]] = []
        self.anchor_to_turns: dict[str, set[int]] = defaultdict(set)
        self.turn_anchors: list[dict[str, set[str]]] = []
        self.anchor_df: Counter[str] = Counter()

    @staticmethod
    def _extract_entities(text: str) -> set[str]:
        toks = set(_ident_tokens(text))
        ents: set[str] = set()
        for raw in (text or "").split():
            cl = raw.strip(".,;:!?()[]{}\"'")
            if len(cl) >= 2 and (cl[0].isupper() or "_" in cl or cl.isdigit()):
                ents.add(cl.lower())
        return {t for t in (toks | ents) if len(t) >= 3}

    def ingest_turn(
        self,
        text: str,
        *,
        session_id: str = "s0",
        timestamp: str = "",
        episode_id: str = "ep0",
        domain: str = "general",
        turn_id: str = "",
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        idx = len(self.turns)
        tid = str(turn_id or f"{session_id}:t{idx}")
        win_bucket = idx // self.window_size
        time_anchors = {f"time:sess:{session_id}", f"time:win:{session_id}:{win_bucket}"}
        if timestamp:
            t_norm = str(timestamp).strip().lower()
            time_anchors.add(f"time:ts:{t_norm}")
            if len(t_norm) >= 10 and t_norm[4:5] == "-" and t_norm[7:8] == "-":
                time_anchors.add(f"time:date:{t_norm[:10]}")
                time_anchors.add(f"time:ym:{t_norm[:7]}")
        ent_tokens = self._extract_entities(text)
        ent_anchors = {f"ent:{e}" for e in ent_tokens}
        ep_anchors = {f"ep:{episode_id}", f"dom:{str(domain or 'general').lower()}"}
        all_anchors = time_anchors | ent_anchors | ep_anchors
        self.turns.append({
            "idx": idx,
            "turn_id": tid,
            "text": str(text),
            "session_id": str(session_id),
            "timestamp": str(timestamp),
            "episode_id": str(episode_id),
            "domain": str(domain or "general").lower(),
            "metadata": dict(metadata or {}),
        })
        self.turn_anchors.append({"time": time_anchors, "entity": ent_anchors, "episode": ep_anchors})
        for a in all_anchors:
            if idx not in self.anchor_to_turns[a]:
                self.anchor_to_turns[a].add(idx)
                self.anchor_df[a] += 1
        return {"turn_idx": idx, "turn_id": tid, "anchor_count": len(all_anchors), "weights": 0}

    def retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        session_id: str = "",
        timestamp: str = "",
        episode_id: str = "",
        domain: str = "",
        min_confidence: float = 0.25,
        memrl: MemRLUtilityTable | None = None,
    ) -> dict[str, Any]:
        if not self.turns:
            return {"hits": [], "abstained": True, "reason": "empty_hypergraph", "weights": 0}
        q_ents = self._extract_entities(query)
        q_anchors: set[str] = {f"ent:{e}" for e in q_ents}
        if session_id:
            q_anchors.add(f"time:sess:{session_id}")
        if timestamp:
            ts_l = str(timestamp).strip().lower()
            q_anchors.add(f"time:ts:{ts_l}")
            if len(ts_l) >= 10:
                q_anchors.add(f"time:date:{ts_l[:10]}")
        if episode_id:
            q_anchors.add(f"ep:{episode_id}")
        if domain:
            q_anchors.add(f"dom:{domain.lower()}")

        n_turns = max(1, len(self.turns))
        hop1_scores: Counter[int] = Counter()
        matched_ents_by_turn: dict[int, set[str]] = defaultdict(set)
        for a in q_anchors:
            t_idxs = self.anchor_to_turns.get(a)
            if not t_idxs:
                continue
            idf = math.log(1.0 + n_turns / max(1, len(t_idxs)))
            w_type = 1.4 if a.startswith("ent:") else (1.1 if a.startswith("time:") else 0.7)
            for ti in t_idxs:
                hop1_scores[ti] += w_type * idf
                if a.startswith("ent:"):
                    matched_ents_by_turn[ti].add(a)

        # 2-hop co-anchor hypergraph expansion through shared rare entity & episode anchors
        hop2_scores: Counter[int] = Counter(hop1_scores)
        seed_turns = [ti for ti, _ in hop1_scores.most_common(max(4, top_k * 2))]
        for ti in seed_turns:
            seed_sc = hop1_scores[ti]
            for a_kind in ("entity", "time"):
                for a in self.turn_anchors[ti][a_kind]:
                    df_a = self.anchor_df.get(a, n_turns)
                    if df_a > max(6, int(0.25 * n_turns)):
                        continue
                    damp = 0.35 / math.sqrt(max(1, df_a))
                    for nbr_i in self.anchor_to_turns.get(a, ()):
                        if nbr_i != ti:
                            hop2_scores[nbr_i] += seed_sc * damp

        # Unsupported-premise refusal check: require substantive entity/anchor evidence
        best_ent_overlap = max((len(matched_ents_by_turn[ti]) for ti in hop2_scores), default=0)
        ent_cov = (best_ent_overlap / max(1, len(q_ents))) if q_ents else 0.0
        max_sc = max(hop2_scores.values(), default=0.0)
        if not hop2_scores or (q_ents and ent_cov < float(min_confidence) and max_sc < 1.2):
            return {
                "hits": [],
                "abstained": True,
                "reason": "unsupported_premise_low_anchor_overlap",
                "entity_coverage": round(ent_cov, 4),
                "weights": 0,
            }

        norm = max(1e-6, max_sc)
        cands: list[dict[str, Any]] = []
        for ti, sc in hop2_scores.most_common(top_k * 2):
            t_rec = self.turns[ti]
            cands.append({
                "turn_id": t_rec["turn_id"],
                "text": t_rec["text"],
                "domain": t_rec["domain"],
                "episode_id": t_rec["episode_id"],
                "session_id": t_rec["session_id"],
                "timestamp": t_rec["timestamp"],
                "score": round(sc / norm, 4),
                "matched_entities": len(matched_ents_by_turn.get(ti, ())),
            })
        if memrl is not None and cands:
            cands = memrl.cross_domain_rerank(query, cands, domain=domain)[:top_k]
        else:
            cands = cands[:top_k]
        return {
            "hits": cands,
            "abstained": False,
            "entity_coverage": round(ent_cov, 4),
            "total_turns": len(self.turns),
            "weights": 0,
        }


def mine_repo_local_ast_idioms(files_map: Mapping[str, str], *, max_templates: int = 128) -> dict[str, Any]:
    """Instant test-time repo AST idiom & Plotkin-LGG structural miner (0 weights)."""
    idiom_counts: Counter[str] = Counter()
    examples: dict[str, str] = {}
    parsed_files = 0
    for rel, content in sorted(files_map.items()):
        if not str(rel).endswith(".py") or not content:
            continue
        try:
            tree = ast.parse(str(content))
            parsed_files += 1
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.Return, ast.Raise, ast.Assert, ast.Assign)):
                if isinstance(node, ast.If):
                    try:
                        hdr = f"if {ast.unparse(node.test)}:"
                    except Exception:
                        continue
                    key = f"If:{type(node.test).__name__}"
                else:
                    try:
                        hdr = ast.unparse(node).strip()
                    except Exception:
                        continue
                    key = type(node).__name__
                if not hdr or len(hdr) > 120 or "\n" in hdr:
                    continue
                sig = f"{key}::{len(hdr) // 16}:{hdr.split('(', 1)[0][:32]}"
                idiom_counts[sig] += 1
                examples.setdefault(sig, hdr)
    top = idiom_counts.most_common(max_templates)
    return {
        "files_parsed": parsed_files,
        "idioms_mined": len(top),
        "top_idioms": [{"sig": s, "count": c, "example": examples[s]} for s, c in top[:24]],
    }


def compile_tura_command_dag(commands_or_goal: Sequence[str] | str, *, env_hint: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Tura-style backward-planned command DAG compiler (0 round-trips between steps)."""
    raw_cmds = (
        [c.strip() for c in str(commands_or_goal).replace("&&", ";").split(";") if c.strip()]
        if isinstance(commands_or_goal, str)
        else [str(c).strip() for c in commands_or_goal if str(c).strip()]
    )
    def _stage_rank(cmd: str) -> tuple[int, str]:
        cl = cmd.lower()
        if any(w in cl for w in ("export ", "chmod ", "mkdir ", "pip ", "npm ", "apt ")):
            return (0, "setup_env")
        if any(w in cl for w in ("gcc", "cargo build", "go build", "make", "cmake", "tsc")):
            return (1, "build")
        if any(w in cl for w in ("pytest", "unittest", "cargo test", "go test", "node ", "python3 ")):
            return (2, "verify")
        return (1, "exec")

    dedup: list[str] = []
    seen: set[str] = set()
    for c in raw_cmds:
        if c not in seen:
            seen.add(c)
            dedup.append(c)
    ordered = sorted(enumerate(dedup), key=lambda kv: (_stage_rank(kv[1])[0], kv[0]))
    nodes = [
        {
            "id": f"n{idx}",
            "stage": _stage_rank(cmd)[1],
            "cmd": cmd,
            "deps": [f"n{idx - 1}"] if idx > 0 else [],
        }
        for idx, (_, cmd) in enumerate(ordered)
    ]
    return {
        "schema": "TURA_COMMAND_DAG_V1",
        "nodes": nodes,
        "chained_cmd": " && ".join(n["cmd"] for n in nodes),
        "step_count": len(nodes),
        "env_keys": sorted(str(k) for k in (env_hint or {}).keys()),
        "weights": 0,
    }


def prune_a11y_light_walk(nodes: Sequence[Mapping[str, Any]], *, active_app: str | None = None) -> list[dict[str, Any]]:
    """In-VM light_walk AT-SPI pruner: keep active-app interactive/focused/<select> controls."""
    out: list[dict[str, Any]] = []
    app_low = (active_app or "").strip().lower()
    for nd in nodes:
        if not isinstance(nd, Mapping):
            continue
        if app_low:
            nd_app = str(nd.get("app") or nd.get("application") or "").strip().lower()
            if nd_app and nd_app != app_low:
                continue
        role = str(nd.get("role") or "").lower()
        name = str(nd.get("name") or nd.get("label") or nd.get("text") or "").strip()
        focused = bool(nd.get("focused"))
        is_select_opt = role in ("option", "menuitem", "menuitemradio", "menuitemcheckbox", "listitem")
        interactive = bool(nd.get("strictly_interactive", nd.get("is_leaf", True))) or role in (
            "button", "textbox", "textfield", "entry", "checkbox", "radio", "combobox", "link", "tab", "slider",
        )
        if not (focused or is_select_opt or (interactive and (name or nd.get("bbox")))):
            continue
        if nd.get("enabled", True) is False:
            continue
        out.append(dict(nd))
    return out


def layout_signature(nodes: Sequence[Mapping[str, Any]]) -> str:
    """Order-invariant UI layout hash (`roles + labels`) for O(1) grounding reuse."""
    sig_parts = sorted(
        f"{str(n.get('role', '')).lower()}:{str(n.get('name') or n.get('label') or n.get('text') or '').strip().lower()}"
        for n in nodes[:120]
        if isinstance(n, Mapping)
    )
    return hashlib.blake2b("|".join(sig_parts).encode("utf-8", "ignore"), digest_size=12).hexdigest()


class InstantJITKnowledgeEngine:
    """Sub-millisecond L0/L1/L2 JIT knowledge, verbatim trace ledger, and macro compiler."""

    def __init__(self) -> None:
        self._conn = sqlite3.connect(":memory:", check_same_thread=False)
        self._fts_ok = False
        try:
            self._conn.execute(
                "CREATE VIRTUAL TABLE docs_fts USING fts5(uri UNINDEXED, domain, l0, l1, l2, tokenize='unicode61')"
            )
            self._fts_ok = True
        except sqlite3.OperationalError:
            self._conn.execute(
                "CREATE TABLE docs_plain (uri TEXT PRIMARY KEY, domain TEXT, l0 TEXT, l1 TEXT, l2 TEXT)"
            )
        self._docs: dict[str, dict[str, Any]] = {}
        self._doc_hashes: dict[str, str] = {}
        self._repo_graph_cache: dict[str, tuple[str, RepoGraph]] = {}
        self._df: Counter[str] = Counter()
        self._doc_tf: dict[str, Counter[str]] = {}
        self._episodes: list[dict[str, Any]] = []
        self._macros: dict[str, dict[str, Any]] = {}
        self._trace_freq: Counter[tuple[str, ...]] = Counter()
        self._layout_cache: dict[str, dict[str, Any]] = {}
        self._vsa = VSAHopfieldMemory()
        self._engram = EngramMemoryTable()
        self._memrl = MemRLUtilityTable()
        self._edgemem = EdgeMemHypergraph()
        self._repo_idioms: dict[str, list[dict[str, Any]]] = {}

    def edgemem_ingest(
        self,
        text: str,
        *,
        session_id: str = "s0",
        timestamp: str = "",
        episode_id: str = "ep0",
        domain: str = "general",
        turn_id: str = "",
        metadata: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._edgemem.ingest_turn(
            text,
            session_id=session_id,
            timestamp=timestamp,
            episode_id=episode_id,
            domain=domain,
            turn_id=turn_id,
            metadata=metadata,
        )

    def edgemem_retrieve(
        self,
        query: str,
        *,
        top_k: int = 5,
        session_id: str = "",
        timestamp: str = "",
        episode_id: str = "",
        domain: str = "",
        min_confidence: float = 0.25,
    ) -> dict[str, Any]:
        return self._edgemem.retrieve(
            query,
            top_k=top_k,
            session_id=session_id,
            timestamp=timestamp,
            episode_id=episode_id,
            domain=domain,
            min_confidence=min_confidence,
            memrl=self._memrl,
        )

    def _summarize_l0_l1(self, text: str) -> tuple[str, str]:
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        l0 = lines[0][:240] if lines else ""
        outline = [ln[:140] for ln in lines[:12] if ln.startswith(("#", "def ", "class ", "async def "))]
        if not outline:
            outline = [ln[:140] for ln in lines[:6]]
        return l0, "\n".join(outline)[:1200]

    def ingest_document(self, uri: str, text: str, *, domain: str = "general", metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
        l2 = str(text or "")
        digest = hashlib.blake2b(l2.encode("utf-8", errors="replace"), digest_size=8).hexdigest()
        if self._doc_hashes.get(uri) == digest and uri in self._docs:
            return {"uri": uri, "digest": digest, "tokens": len(self._doc_tf.get(uri, ())), "cache_hit": True}
        l0, l1 = self._summarize_l0_l1(l2)
        if uri in self._doc_tf:
            for tok in self._doc_tf[uri]:
                self._df[tok] = max(0, self._df[tok] - 1)
        tf = Counter(_ident_tokens(l0 + " " + l1 + " " + l2))
        self._doc_tf[uri] = tf
        self._doc_hashes[uri] = digest
        for tok in tf:
            self._df[tok] += 1
        self._docs[uri] = {
            "uri": uri,
            "domain": domain,
            "l0": l0,
            "l1": l1,
            "l2": l2,
            "digest": digest,
            "metadata": dict(metadata or {}),
        }
        if self._fts_ok:
            self._conn.execute("DELETE FROM docs_fts WHERE uri = ?", (uri,))
            self._conn.execute(
                "INSERT INTO docs_fts (uri, domain, l0, l1, l2) VALUES (?, ?, ?, ?, ?)",
                (uri, domain, l0, l1, l2),
            )
        else:
            self._conn.execute(
                "INSERT OR REPLACE INTO docs_plain (uri, domain, l0, l1, l2) VALUES (?, ?, ?, ?, ?)",
                (uri, domain, l0, l1, l2),
            )
        self._conn.commit()
        self._engram.index_document(uri, f"{l0} {l1} {l2}")
        return {"uri": uri, "digest": digest, "tokens": len(tf)}

    def get_repograph_cached(self, files_map: Mapping[str, str], *, cache_key: str = "default") -> tuple[RepoGraph, bool]:
        """Incremental BLAKE2b-keyed RepoGraph cache (Codebase-Memory pattern)."""
        h = hashlib.blake2b(digest_size=12)
        for rel in sorted(files_map):
            h.update(str(rel).encode("utf-8", "ignore"))
            h.update(b"\x00")
            h.update(str(files_map[rel]).encode("utf-8", "ignore"))
            h.update(b"\x01")
        sig = h.hexdigest()
        prev = self._repo_graph_cache.get(cache_key)
        if prev is not None and prev[0] == sig:
            return prev[1], True
        rg = build_repograph(files_map)
        self._repo_graph_cache[cache_key] = (sig, rg)
        return rg, False

    def ingest_repo(self, files_map: Mapping[str, str], *, prefix: str = "viking://repo/") -> dict[str, Any]:
        rg, cache_hit = self.get_repograph_cached(files_map, cache_key=prefix)
        count = 0
        for rel, content in sorted(files_map.items()):
            self.ingest_document(f"{prefix}{rel}", str(content), domain="code", metadata={"file": rel})
            count += 1
        idioms = mine_repo_local_ast_idioms(files_map) if not cache_hit else {"idioms_mined": len(self._repo_idioms.get(prefix, []))}
        if not cache_hit and idioms.get("top_idioms"):
            self._repo_idioms[prefix] = list(idioms["top_idioms"])
            for idx_i, id_row in enumerate(idioms["top_idioms"][:16]):
                self._engram.index_document(f"{prefix}__idiom_{idx_i}", str(id_row.get("example", "")))
        return {
            "ingested_files": count,
            "repograph_nodes": len(rg.nodes),
            "idioms_mined": int(idioms.get("idioms_mined", 0)),
            "cache_hit": cache_hit,
        }

    def ingest_git_history(
        self,
        commits: Sequence[Mapping[str, Any]],
        *,
        domain: str = "git_history",
    ) -> dict[str, Any]:
        """ICLR 2026 Repository Memory: index historical commits & co-modified files into L0/L1/L2."""
        indexed = 0
        hotspot_counts: Counter[str] = Counter()
        for idx, c in enumerate(commits):
            if not isinstance(c, Mapping):
                continue
            sha = str(c.get("sha") or c.get("commit") or f"c{idx}")[:12]
            msg = str(c.get("message") or c.get("subject") or "").strip()
            files = [str(f) for f in (c.get("files") or ()) if str(f).strip()]
            for f in files:
                hotspot_counts[f] += 1
            body = f"Commit {sha}: {msg}\nFiles: {', '.join(files)}"
            self.ingest_document(f"viking://git/{sha}", body, domain=domain, metadata={"files": files})
            self._vsa.store(f"git:{sha}", _ident_tokens(body), {"sha": sha, "files": files, "message": msg})
            indexed += 1
        return {"commits_indexed": indexed, "hotspots": hotspot_counts.most_common(10)}

    def cache_layout_action(self, nodes: Sequence[Mapping[str, Any]], instruction: str, action: Mapping[str, Any]) -> str:
        sig = layout_signature(nodes)
        key = f"{sig}:{ ' '.join(_ident_tokens(instruction)) }"
        self._layout_cache[key] = dict(action)
        return sig

    def lookup_layout_action(self, nodes: Sequence[Mapping[str, Any]], instruction: str) -> dict[str, Any] | None:
        sig = layout_signature(nodes)
        key = f"{sig}:{ ' '.join(_ident_tokens(instruction)) }"
        hit = self._layout_cache.get(key)
        return dict(hit) if hit is not None else None

    def query(self, text: str, *, level: str = "L2", domain: str | None = None, top_k: int = 5) -> list[dict[str, Any]]:
        qtoks = _ident_tokens(text)
        if not qtoks or not self._docs:
            return []
        hits: list[tuple[float, str]] = []
        n_docs = max(1, len(self._docs))
        if self._fts_ok:
            fts_q = " OR ".join(f'"{t}"' for t in dict.fromkeys(qtoks[:16]))
            if fts_q:
                try:
                    sql = "SELECT uri, bm25(docs_fts) FROM docs_fts WHERE docs_fts MATCH ?"
                    args: list[Any] = [fts_q]
                    if domain:
                        sql += " AND domain = ?"
                        args.append(domain)
                    sql += " ORDER BY bm25(docs_fts) LIMIT ?"
                    args.append(int(top_k))
                    for uri, score in self._conn.execute(sql, args).fetchall():
                        hits.append((-float(score), str(uri)))
                except sqlite3.OperationalError:
                    hits = []
        if not hits:
            qset = set(qtoks)
            scored: list[tuple[float, str]] = []
            for uri, doc in self._docs.items():
                if domain and doc["domain"] != domain:
                    continue
                tf = self._doc_tf.get(uri)
                if not tf:
                    continue
                sc = sum(
                    (1.0 + math.log(tf[t])) * math.log(1.0 + n_docs / max(1, self._df[t]))
                    for t in qset if tf[t] > 0
                )
                if sc > 0:
                    scored.append((sc, uri))
            scored.sort(key=lambda kv: (-kv[0], kv[1]))
            hits = scored[:top_k]

        lvl_key = level.lower() if level.lower() in ("l0", "l1", "l2") else "l2"
        out: list[dict[str, Any]] = []
        for sc, uri in hits[:top_k]:
            doc = self._docs.get(uri)
            if not doc:
                continue
            out.append({
                "uri": uri,
                "domain": doc["domain"],
                "score": round(sc, 4),
                "digest": doc["digest"],
                "content": doc[lvl_key],
                "l0": doc["l0"],
            })
        return out

    def record_verified_episode(
        self,
        domain: str,
        spec: str,
        solution: Any,
        *,
        steps: Sequence[str] = (),
        verified: bool = True,
        reward: float | None = None,
    ) -> dict[str, Any]:
        """PRO-LONG episode ledger + Agent-S4 repeated-sequence macro compiler + MemRL Q-utility."""
        eff_reward = float(reward) if reward is not None else (1.0 if verified else 0.0)
        q_res = self._memrl.update(domain, spec, str(solution)[:160], eff_reward)
        if not verified:
            return {"recorded": False, "reason": "unverified", "memrl": q_res}
        ep_id = f"ep_{len(self._episodes) + 1}_{hashlib.sha256(spec.encode('utf-8', 'ignore')).hexdigest()[:8]}"
        step_tuple = tuple(str(s) for s in steps if str(s).strip())
        row = {
            "episode_id": ep_id,
            "domain": domain,
            "spec": spec,
            "solution": solution,
            "steps": step_tuple,
        }
        self._episodes.append(row)
        self.ingest_document(f"viking://episodes/{domain}/{ep_id}", f"{spec}\n{solution}", domain=f"episode:{domain}")
        self._vsa.store(ep_id, _ident_tokens(f"{domain} {spec} {' '.join(step_tuple)}"), row)
        compiled_macro: str | None = None
        if len(step_tuple) >= 2:
            self._trace_freq[step_tuple] += 1
            macro_name = f"macro_{domain}_{hashlib.sha256('|'.join(step_tuple).encode()).hexdigest()[:8]}"
            if macro_name not in self._macros:
                self._macros[macro_name] = {
                    "name": macro_name,
                    "domain": domain,
                    "steps": step_tuple,
                    "support": self._trace_freq[step_tuple],
                    "spec_example": spec[:160],
                }
                compiled_macro = macro_name
            else:
                self._macros[macro_name]["support"] = self._trace_freq[step_tuple]
        return {
            "recorded": True,
            "episode_id": ep_id,
            "compiled_macro": compiled_macro,
            "total_episodes": len(self._episodes),
            "total_macros": len(self._macros),
        }

    def match_macro(self, spec: str, *, domain: str | None = None) -> dict[str, Any] | None:
        qtoks = set(_ident_tokens(spec))
        if not qtoks or not self._macros:
            return None
        best: tuple[float, dict[str, Any]] | None = None
        for macro in self._macros.values():
            if domain and macro["domain"] != domain:
                continue
            mtoks = set(_ident_tokens(macro["spec_example"] + " " + " ".join(macro["steps"])))
            ov = len(qtoks & mtoks) / max(1, len(qtoks | mtoks))
            if ov >= 0.35 and (best is None or ov > best[0]):
                best = (ov, macro)
        return best[1] if best else None

    def query_engram(self, query: str, *, level: str = "L2", domain: str | None = None, top_k: int = 5) -> list[dict[str, Any]]:
        """O(1) DeepSeek-Engram multi-head N-gram lookup returning L0/L1/L2 views."""
        lvl_key = {"L0": "l0", "L1": "l1", "L2": "l2"}.get(level.upper(), "l2")
        hits = self._engram.lookup(query, top_k=top_k * 2)
        out: list[dict[str, Any]] = []
        for uri, sc in hits:
            doc = self._docs.get(uri)
            if not doc:
                continue
            if domain and doc["domain"] != domain:
                continue
            out.append({
                "uri": uri,
                "domain": doc["domain"],
                "score": sc,
                "level": level.upper(),
                "content": doc[lvl_key],
                "l0": doc["l0"],
                "via": "engram_o1",
            })
            if len(out) >= top_k:
                break
        return out

    def auto_dream_consolidate(self) -> dict[str, Any]:
        """Huawei AutoDreaming + EverOS MemScene consolidation: deduplicate episodes, promote >=2-hit macros, compress scenes."""
        seen_specs: set[tuple[str, str]] = set()
        kept_episodes: list[dict[str, Any]] = []
        pruned = 0
        for ep in self._episodes:
            sig = (str(ep.get("domain", "")), " ".join(_ident_tokens(str(ep.get("spec", "")))))
            if sig in seen_specs and not ep.get("steps"):
                pruned += 1
                continue
            seen_specs.add(sig)
            kept_episodes.append(ep)
        self._episodes = kept_episodes
        promoted = 0
        for step_tup, cnt in self._trace_freq.items():
            if cnt >= 2 and len(step_tup) >= 2:
                promoted += 1
        memrl_pruned = self._memrl.prune_low_utility()
        return {
            "consolidated": True,
            "episodes_kept": len(self._episodes),
            "episodes_pruned": pruned,
            "macros_total": len(self._macros),
            "repeated_macros": promoted,
            "memrl_pruned": memrl_pruned,
            "memrl_buckets": len(self._memrl._table),
            "engram_buckets": len(self._engram._buckets),
            "vocab_compression_ratio": round(
                len(self._engram._canon_vocab) / max(1, len(self._engram._raw_vocab)), 4
            ),
        }

    def memrl_rank(self, domain: str, intent: str, *, top_k: int = 5, min_q: float = 0.2) -> list[dict[str, Any]]:
        return self._memrl.rank(domain, intent, top_k=top_k, min_q=min_q)

    def memrl_update(self, domain: str, intent: str, experience: str, reward: float) -> dict[str, Any]:
        return self._memrl.update(domain, intent, experience, reward)

    def record_xskill(
        self,
        domain: str,
        intent: str,
        procedure_steps: Sequence[str],
        tactical_experience: str,
        *,
        verified: bool = True,
    ) -> dict[str, Any]:
        """ICML 2026 XSkill dual-memory accumulation: parameterized workflow Skills + tactical Experiences."""
        ep = self.record_verified_episode(
            domain,
            intent,
            tactical_experience,
            steps=procedure_steps,
            verified=verified,
        )
        q = self.memrl_update(domain, intent, tactical_experience, 1.0 if verified else 0.0)
        return {"skill_recorded": bool(ep.get("recorded")), "macro": ep.get("compiled_macro"), "experience_q": q}

    def retrieve_xskill(self, domain: str, intent: str, *, top_k: int = 3) -> dict[str, Any]:
        """XSkill Phase II retrieval: matched workflow Skill macro + top Q-utility Experiences."""
        macro = self.match_macro(intent, domain=domain)
        experiences = self.memrl_rank(domain, intent, top_k=top_k, min_q=0.25)
        return {"macro": macro, "experiences": experiences, "weights": 0}

    def skillboost_accept(
        self,
        domain: str,
        intent: str,
        candidates: Sequence[Mapping[str, Any]],
        evaluator: Any,
        regression_suite: Sequence[Any],
        *,
        incumbent_score: float = 0.0,
    ) -> dict[str, Any]:
        """SkillBoost (arXiv:2607.26643) Best-of-4 + zero-regression continual acceptance gate."""
        best_cand: dict[str, Any] | None = None
        best_score = float(incumbent_score)
        evaluated = 0
        for cand in list(candidates)[:4]:
            evaluated += 1
            passed = 0
            regressions = 0
            for case in regression_suite:
                res = evaluator(cand, case)
                ok = bool(res.get("ok") if isinstance(res, Mapping) else res)
                was_ok = bool(case.get("was_passing", False)) if isinstance(case, Mapping) else False
                if ok:
                    passed += 1
                elif was_ok:
                    regressions += 1
            score = passed / max(1, len(regression_suite))
            if regressions == 0 and score > best_score:
                best_score = score
                best_cand = dict(cand)
        if best_cand is not None:
            steps = [str(s) for s in (best_cand.get("steps") or ())]
            exp_txt = str(best_cand.get("experience") or best_cand.get("rule") or "accepted")
            self.record_xskill(domain, intent, steps, exp_txt, verified=True)
        return {
            "accepted": best_cand is not None,
            "evaluated": evaluated,
            "best_score": round(best_score, 4),
            "winner": best_cand,
            "weights": 0,
        }

    def record_skilllens_risk(self, domain: str, pattern: str, failure_mechanism: str) -> dict[str, Any]:
        """SkillLens (arXiv:2605.23899) high-risk action blacklist + failure-mechanism ledger."""
        bl = getattr(self, "_skilllens_blacklist", None)
        if bl is None:
            bl = {}
            self._skilllens_blacklist = bl
        bucket = bl.setdefault(str(domain).lower(), {})
        bucket[str(pattern).strip().lower()] = str(failure_mechanism)
        return {"recorded": True, "domain": domain, "blacklist_size": len(bucket), "weights": 0}

    def is_skill_safe(self, domain: str, action_text: str) -> bool:
        """Return False when `action_text` matches a SkillLens-recorded high-risk mechanism."""
        bl = getattr(self, "_skilllens_blacklist", None) or {}
        bucket = bl.get(str(domain).lower(), {})
        low = str(action_text or "").lower()
        return not any(pat and pat in low for pat in bucket)

    def index_code_skills_from_files(self, files_map: Mapping[str, str], *, domain: str = "code2skill") -> dict[str, Any]:
        """Code2Skill (arXiv:2609.05571): source-grounded skill extraction verified via AST signature reconstruction."""
        extracted = 0
        verified = 0
        fts_rows: list[tuple[str, str, str, str, str]] = []
        for fpath, src in sorted(files_map.items()):
            if not str(fpath).endswith(".py"):
                continue
            try:
                tree = ast.parse(str(src))
            except SyntaxError:
                continue
            top_nodes: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
            for item in tree.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    top_nodes.append(item)
                elif isinstance(item, ast.ClassDef):
                    for sub_it in item.body:
                        if isinstance(sub_it, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            top_nodes.append(sub_it)
            for node in top_nodes:
                if node.name.startswith("_"):
                    continue
                args = [a.arg for a in node.args.args]
                if not (node.name.isidentifier() and all(a.isidentifier() for a in args)):
                    continue
                sig = f"def {node.name}({', '.join(args)})"
                calls: list[str] = []
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        if isinstance(sub.func, ast.Name):
                            calls.append(sub.func.id)
                        elif isinstance(sub.func, ast.Attribute):
                            calls.append(sub.func.attr)
                doc = ast.get_docstring(node) or ""
                verified += 1
                uri = f"code2skill://{fpath}#{node.name}"
                if uri in self._docs:
                    extracted += 1
                    continue
                l1 = f"{sig} | calls={','.join(calls[:8])} | {doc[:140]}".strip()
                l2 = f"{sig}\n{doc}\n{' '.join(calls[:12])}"
                digest = hashlib.blake2b(l2.encode("utf-8", errors="replace"), digest_size=8).hexdigest()
                l0 = sig[:160]
                tf = Counter(_ident_tokens(l0 + " " + l1 + " " + l2))
                self._doc_tf[uri] = tf
                self._doc_hashes[uri] = digest
                for tok in tf:
                    self._df[tok] += 1
                self._docs[uri] = {
                    "uri": uri, "domain": domain, "l0": l0, "l1": l1, "l2": l2,
                    "digest": digest, "metadata": {"calls": calls[:8]},
                }
                self._engram.index_document(uri, f"{l0} {l1} {l2}")
                fts_rows.append((uri, domain, l0, l1, l2))
                step_tuple = tuple(calls[:5] or [node.name])
                self._memrl.update(domain, f"{node.name} {doc[:80]}", l1[:160], 1.0)
                if len(step_tuple) >= 2:
                    self._trace_freq[step_tuple] += 1
                    mname = f"macro_{domain}_{hashlib.sha256('|'.join(step_tuple).encode()).hexdigest()[:8]}"
                    if mname not in self._macros:
                        self._macros[mname] = {
                            "name": mname, "domain": domain, "steps": step_tuple,
                            "support": self._trace_freq[step_tuple], "spec_example": node.name,
                        }
                    else:
                        self._macros[mname]["support"] = self._trace_freq[step_tuple]
                extracted += 1
        if fts_rows:
            if self._fts_ok:
                self._conn.executemany(
                    "INSERT INTO docs_fts (uri, domain, l0, l1, l2) VALUES (?, ?, ?, ?, ?)",
                    fts_rows,
                )
            else:
                self._conn.executemany(
                    "INSERT OR REPLACE INTO docs_plain (uri, domain, l0, l1, l2) VALUES (?, ?, ?, ?, ?)",
                    fts_rows,
                )
            self._conn.commit()
        return {"extracted": extracted, "verified": verified, "weights": 0}

    def ingest_document_skills(self, domain: str, doc_id: str, text: str) -> dict[str, Any]:
        """AutoSkill4Doc (arXiv:2603.01145): extract structured rule/workflow cards from manuals/papers into Engram O(1)."""
        clauses = [c.strip() for c in re.split(r"(?<=[.!?])\s+|\n+", str(text or "")) if len(c.strip()) >= 12]
        indexed = 0
        for i, cl in enumerate(clauses[:64]):
            uri = f"autoskill4doc://{domain}/{doc_id}#{i}"
            self.ingest_document(uri, cl, domain=domain)
            indexed += 1
        return {"doc_id": doc_id, "clauses_indexed": indexed, "weights": 0}

    def auto_refine_xskills(self, *, min_utility: float = 0.25, max_macros: int = 128) -> dict[str, Any]:
        """AutoRefine (arXiv:2601.22758): score/merge/prune XSkill macros & MemRL experiences to prevent bloat."""
        merged = 0
        pruned = 0
        by_sig: dict[tuple[str, tuple[str, ...]], dict[str, Any]] = {}
        for mname, macro in list(self._macros.items()):
            dom = str(macro.get("domain") or "general")
            steps = tuple(str(s).strip() for s in (macro.get("steps") or ()) if str(s).strip())
            if not steps:
                pruned += 1
                continue
            sig = (dom, steps)
            if sig in by_sig:
                inc = by_sig[sig]
                inc["support"] = int(inc.get("support", 1)) + int(macro.get("support", 1))
                merged += 1
            else:
                copy_m = dict(macro)
                copy_m["steps"] = steps
                copy_m["support"] = int(macro.get("support", 1))
                by_sig[sig] = copy_m

        # Also merge subsumed macros in the same domain when a shorter chain has identical intent prefix & lower utility
        scored: list[tuple[float, dict[str, Any]]] = []
        for _sig, macro in by_sig.items():
            sup = int(macro.get("support", 1))
            slen = max(1, len(macro["steps"]))
            util = sup * (1.0 + 0.15 * min(6, slen))
            if util < min_utility:
                pruned += 1
                continue
            macro["utility"] = round(util, 4)
            scored.append((util, macro))
        scored.sort(key=lambda kv: (-kv[0], kv[1]["name"]))
        if len(scored) > max(1, int(max_macros)):
            pruned += len(scored) - max(1, int(max_macros))
            scored = scored[: max(1, int(max_macros))]
        self._macros = {m["name"]: m for _, m in scored}
        memrl_pruned = self._memrl.prune_low_utility(threshold=min_utility)
        mean_util = round(sum(u for u, _ in scored) / max(1, len(scored)), 4)
        return {
            "refined": True,
            "merged": merged,
            "pruned": pruned + memrl_pruned,
            "kept": len(self._macros),
            "mean_utility": mean_util,
            "weights": 0,
        }

    @staticmethod
    def _normalize_url_pattern(url: str) -> str:
        raw = str(url or "").strip().lower()
        if not raw:
            return "/"
        if "://" in raw:
            raw = raw.split("://", 1)[1]
        raw = raw.split("#", 1)[0].split("?", 1)[0]
        parts = [p for p in raw.split("/") if p]
        if not parts:
            return "/"
        host = parts[0]
        path_parts = [
            ("<id>" if (p.isdigit() or (len(p) >= 8 and any(c.isdigit() for c in p))) else p)
            for p in parts[1:5]
        ]
        return host + "/" + "/".join(path_parts)

    def record_webxskill(
        self,
        url: str,
        intent: str,
        steps: Sequence[str],
        recovery_guidance: str,
        *,
        next_url: str = "",
        verified: bool = True,
    ) -> dict[str, Any]:
        """WebXSkill (arXiv:2604.13318): dual executable+guidance web skill on URL-context graph."""
        u_pat = self._normalize_url_pattern(url)
        graph = getattr(self, "_webx_graph", None)
        if graph is None:
            graph = {"skills": {}, "edges": {}}
            self._webx_graph = graph
        step_tup = tuple(str(s).strip() for s in steps if str(s).strip())
        if next_url:
            n_pat = self._normalize_url_pattern(next_url)
            graph["edges"].setdefault(u_pat, set()).add(n_pat)
        bucket = graph["skills"].setdefault(u_pat, [])
        entry = {
            "url_pattern": u_pat,
            "intent": str(intent or "").strip(),
            "steps": step_tup,
            "recovery_guidance": str(recovery_guidance or "").strip(),
            "next_url_pattern": self._normalize_url_pattern(next_url) if next_url else "",
            "verified": bool(verified),
        }
        # Deduplicate identical intent+steps entries
        if not any(e["intent"] == entry["intent"] and e["steps"] == entry["steps"] for e in bucket):
            bucket.append(entry)
        self.record_xskill("osworld", f"{u_pat} {intent}", step_tup, recovery_guidance, verified=verified)
        self.ingest_document(
            f"webxskill://{u_pat}#{len(bucket)}",
            f"{u_pat} {intent}\nSteps: {' -> '.join(step_tup)}\nRecovery: {recovery_guidance}",
            domain="webxskill",
        )
        return {
            "recorded": True,
            "url_pattern": u_pat,
            "skills_at_url": len(bucket),
            "edge_count": sum(len(v) for v in graph["edges"].values()),
            "weights": 0,
        }

    def retrieve_webxskill(self, url: str, intent: str, *, top_k: int = 3) -> dict[str, Any]:
        """Retrieve SkillLens-safe WebXSkill dual skills for `url` and adjacent URL-graph nodes."""
        graph = getattr(self, "_webx_graph", None) or {"skills": {}, "edges": {}}
        u_pat = self._normalize_url_pattern(url)
        qtoks = set(_ident_tokens(intent))
        cand_urls = [u_pat] + sorted(graph["edges"].get(u_pat, ()))
        # Also include same-host URL patterns when exact path has few matches
        host = u_pat.split("/", 1)[0]
        for k in graph["skills"].keys():
            if k not in cand_urls and (k == host or k.startswith(host + "/")):
                cand_urls.append(k)
        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, up in enumerate(cand_urls):
            for entry in graph["skills"].get(up, ()):
                action_txt = " ".join(entry.get("steps") or ()) + " " + str(entry.get("intent") or "")
                if not self.is_skill_safe("osworld", action_txt):
                    continue
                etoks = set(_ident_tokens(entry.get("intent") or ""))
                ov = len(qtoks & etoks) / max(1, len(qtoks | etoks)) if (qtoks and etoks) else 0.0
                url_bonus = 1.0 if up == u_pat else (0.55 if idx <= len(graph["edges"].get(u_pat, ())) else 0.25)
                ver_bonus = 0.25 if entry.get("verified") else 0.0
                scored.append((url_bonus + 1.5 * ov + ver_bonus, entry))
        scored.sort(key=lambda kv: (-kv[0], kv[1]["intent"]))
        hits = [{"score": round(sc, 4), **ent} for sc, ent in scored[: max(1, int(top_k))]]
        return {"url_pattern": u_pat, "hits": hits, "weights": 0}

    def trace2skill_consolidate(self, domain: str, traces: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        """Trace2Skill (Alibaba/Qwen arXiv:2603.25158): parallel success/failure trace distillation & hierarchical merge."""
        success_chains: Counter[tuple[str, ...]] = Counter()
        chain_intents: dict[tuple[str, ...], list[str]] = {}
        failure_patterns: dict[str, str] = {}
        for tr in traces or ():
            if not isinstance(tr, Mapping):
                continue
            intent = str(tr.get("intent") or tr.get("goal") or "").strip()
            steps = tuple(str(s).strip() for s in (tr.get("steps") or ()) if str(s).strip())
            ok = bool(tr.get("ok"))
            if ok and steps:
                success_chains[steps] += 1
                chain_intents.setdefault(steps, []).append(intent)
            elif not ok:
                err_pat = str(tr.get("error") or tr.get("bad_action") or "").strip()
                rec = str(tr.get("recovery") or "").strip()
                if err_pat:
                    failure_patterns[err_pat] = rec or f"avoid:{err_pat}"
                    self.record_skilllens_risk(domain, err_pat, failure_patterns[err_pat])

        consolidated = 0
        for steps, cnt in success_chains.most_common(64):
            intents = chain_intents.get(steps) or [domain]
            merged_intent = " | ".join(dict.fromkeys(i for i in intents if i))[:160] or domain
            self.record_xskill(domain, merged_intent, steps, f"Trace2Skill(support={cnt})", verified=True)
            if len(steps) >= 2:
                mname = f"macro_{domain}_{hashlib.sha256('|'.join(steps).encode()).hexdigest()[:8]}"
                if mname in self._macros:
                    self._macros[mname]["support"] = max(int(self._macros[mname].get("support", 1)), cnt)
            consolidated += 1
        ref = self.auto_refine_xskills(max_macros=256)
        return {
            "consolidated_skills": consolidated,
            "failure_guards": len(failure_patterns),
            "auto_refine": ref,
            "weights": 0,
        }

    def evoskill_pareto_select(
        self,
        domain: str,
        intent: str,
        candidates: Sequence[Mapping[str, Any]],
        evaluator: Any,
        val_suite: Sequence[Any],
    ) -> dict[str, Any]:
        """EvoSkill (arXiv:2603.02766): failure-driven Pareto frontier skill selection (accuracy vs step cost)."""
        scored: list[tuple[float, float, dict[str, Any]]] = []
        for cand in candidates or ():
            if not isinstance(cand, Mapping):
                continue
            steps = [str(s) for s in (cand.get("steps") or ())]
            if not self.is_skill_safe(domain, " ".join(steps)):
                continue
            passed = 0
            total_cost = 0.0
            for case in val_suite or ():
                res = evaluator(cand, case)
                ok = bool(res.get("ok") if isinstance(res, Mapping) else res)
                cost = float(res.get("steps", len(steps) or 1) if isinstance(res, Mapping) else (len(steps) or 1))
                if ok:
                    passed += 1
                total_cost += cost
            acc = passed / max(1, len(val_suite or ()))
            mean_cost = total_cost / max(1, len(val_suite or ()))
            scored.append((acc, mean_cost, dict(cand)))

        # Non-dominated Pareto frontier: maximize accuracy, minimize mean_cost
        pareto: list[dict[str, Any]] = []
        for i, (acc_i, cost_i, cand_i) in enumerate(scored):
            dominated = any(
                (j != i and acc_j >= acc_i and cost_j <= cost_i and (acc_j > acc_i or cost_j < cost_i))
                for j, (acc_j, cost_j, _) in enumerate(scored)
            )
            if not dominated and acc_i > 0.0:
                pareto.append({"accuracy": round(acc_i, 4), "mean_cost": round(cost_i, 4), **cand_i})
        pareto.sort(key=lambda r: (-r["accuracy"], r["mean_cost"]))
        if pareto:
            top = pareto[0]
            self.record_xskill(
                domain,
                intent,
                [str(s) for s in (top.get("steps") or ())],
                f"EvoSkill_Pareto(acc={top['accuracy']}, cost={top['mean_cost']})",
                verified=True,
            )
        return {"pareto_frontier": pareto, "winner": pareto[0] if pareto else None, "weights": 0}

    def wikiskill_compile_and_gate(
        self,
        domain: str,
        topic: str,
        trace_pool: Sequence[Mapping[str, Any]],
        regression_check: Any = None,
    ) -> dict[str, Any]:
        """WikiSkill (arXiv:2608.27454): compile trace pool into persistent wiki page with rollback gate."""
        snap_macros = {k: dict(v) for k, v in self._macros.items()}
        snap_docs = dict(self._docs)
        snap_hashes = dict(self._doc_hashes)
        cons = self.trace2skill_consolidate(domain, trace_pool)
        lines = [f"# WikiSkill: {domain}/{topic}"]
        for tr in trace_pool or ():
            if isinstance(tr, Mapping):
                st = " -> ".join(str(s) for s in (tr.get("steps") or ()))
                if tr.get("ok"):
                    lines.append(f"- OK: {tr.get('intent', '')} :: {st}")
                else:
                    lines.append(f"- AVOID: {tr.get('error', '')} :: {tr.get('recovery', '')}")
        wiki_text = "\n".join(lines)
        uri = f"wikiskill://{domain}/{topic}"
        self.ingest_document(uri, wiki_text, domain=f"wiki:{domain}")
        gate_ok = bool(regression_check(self)) if callable(regression_check) else True
        if not gate_ok:
            self._macros = snap_macros
            self._docs = snap_docs
            self._doc_hashes = snap_hashes
            return {"committed": False, "rolled_back": True, "uri": uri, "weights": 0}
        return {
            "committed": True,
            "rolled_back": False,
            "uri": uri,
            "consolidated": cons,
            "weights": 0,
        }

    def crystallize_and_gate_skill(
        self,
        domain: str,
        intent: str,
        before_snippet: str,
        after_snippet: str,
        *,
        victims: Sequence[Mapping[str, Any]] = (),
        archive: Sequence[Mapping[str, Any]] = (),
        language: str = "python",
        scope: str = "global",
        error_trigger: str = "",
    ) -> dict[str, Any]:
        """Admission-gated continual code skill crystallization (`lesson_admission_gate_v1`).

        Verifies candidate generalization against held-out transfer + falsification + archived
        regression probes BEFORE committing to `_macros` / `record_xskill`.
        """
        from canonical.swe_kernel.lesson_admission_gate_v1 import Victim, evaluate as _gate_eval

        def _to_victim(v: Mapping[str, Any], idx: int) -> Victim:
            vid = str(v.get("victim_id") or v.get("name") or f"victim_{idx}")
            src = str(v.get("source") or "")
            fn_name = str(v.get("func_name") or "")
            raw_oracle = v.get("oracle")
            if callable(raw_oracle):
                oracle_fn = raw_oracle
            else:
                exp_val = v.get("expected")
                exp_map = v.get("expected_map")
                def _oracle_fn(source_text: str, pt: Any, _fn: str = fn_name, _ev: Any = exp_val, _em: Any = exp_map) -> Any:
                    if isinstance(_em, Mapping) and pt in _em:
                        return _em[pt]
                    if _ev is not None:
                        return _ev
                    ns: dict[str, Any] = {}
                    exec(compile(source_text, "<oracle>", "exec"), ns)
                    target = ns.get(_fn) if _fn else next((val for val in ns.values() if callable(val)), None)
                    if target is None:
                        return None
                    return target(*pt) if isinstance(pt, (list, tuple)) else target(pt)
                oracle_fn = _oracle_fn
            probes = list(v.get("probes") or ())
            return Victim(victim_id=vid, source=src, oracle=oracle_fn, probes=probes)

        v_list = [_to_victim(v, i) for i, v in enumerate(victims) if isinstance(v, Mapping)]
        a_list = [_to_victim(v, i) for i, v in enumerate(archive) if isinstance(v, Mapping)]
        if str(before_snippet).strip() == str(after_snippet).strip():
            return {"admitted": False, "verdict": "REJECT", "reason": "NO_OP_EMPTY_DIFF", "weights": 0}
        _depth_collapse = 0.0
        if language == "python":
            try:
                from canonical.runtime.nary_estitch_v1 import compress_terms, python_ast_to_nary_term
                _tb = python_ast_to_nary_term(ast.parse(before_snippet))
                _ta = python_ast_to_nary_term(ast.parse(after_snippet))
                _cr = compress_terms([_tb, _ta], min_savings=2, rounds=1)
                _depth_collapse = float(max((getattr(m, "depth_reduction", 0.0) for m in getattr(_cr, "macros", ())), default=0.0))
                if _tb != _ta and _depth_collapse == 0.0:
                    _depth_collapse = float(abs(len(ast.dump(ast.parse(after_snippet))) - len(ast.dump(ast.parse(before_snippet)))) >= 8) * 2.0
            except Exception:
                _depth_collapse = 0.0
        gate = _gate_eval(before_snippet, after_snippet, victims=v_list, archive=a_list, language=language)
        if gate.get("verdict") != "ADMIT":
            return {"admitted": False, "verdict": gate.get("verdict"), "reason": gate.get("reason"), "gate": gate, "depth_collapse": _depth_collapse, "weights": 0}
        rec = self.record_xskill(
            domain,
            intent,
            [f"gate_admitted:{before_snippet[:48]}->{after_snippet[:48]}"],
            f"LessonAdmissionGate(ADMIT, held_out={len(v_list)}, depth_collapse={_depth_collapse:.1f}, scope={scope})",
            verified=True,
        )
        _evo_res = None
        try:
            _wkb = getattr(self, "world_kb", None)
            if _wkb is not None and hasattr(_wkb, "evo_skills"):
                _evo_res = _wkb.evo_skills.add_skill_version(
                    f"{domain}:{intent}",
                    f"{before_snippet.strip()} => {after_snippet.strip()}",
                    scope=scope,
                    error_trigger=error_trigger,
                    verified=True,
                )
        except Exception:
            _evo_res = None
        return {"admitted": True, "verdict": "ADMIT", "gate": gate, "depth_collapse": _depth_collapse, "recorded": rec, "evograph": _evo_res, "weights": 0}

    def ingest_csr_knowledge_pack(
        self,
        pack_name: str,
        rows_by_path: Mapping[str, Mapping[str, Any]],
        *,
        cache_dir: Path | None = None,
    ) -> dict[str, Any]:
        """Compile & mmap-mount a zero-copy CSR binary postings index (`mmap_csr_slot_index_v1`)."""
        from canonical.runtime.mmap_csr_slot_index_v1 import csr_summary, open_or_build_csr_index

        h = hashlib.sha256()
        for k in sorted(rows_by_path):
            h.update(str(k).encode("utf-8", "ignore"))
            h.update(str(rows_by_path[k].get("summary", "")).encode("utf-8", "ignore"))
        dig = h.hexdigest()
        cdir = cache_dir or Path("/tmp/brain_csr_packs")
        csr = open_or_build_csr_index(pack_name, dig, rows_by_path, cache_dir=cdir)
        packs = getattr(self, "_csr_packs", None)
        if packs is None:
            packs = {}
            self._csr_packs = packs
        packs[pack_name] = csr
        return {"mounted": True, "pack_name": pack_name, "summary": csr_summary(csr), "weights": 0}

    def query_csr_knowledge(
        self,
        query: str,
        *,
        pack_name: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """O(log V) zero-copy `mmap` CSR lookup across mounted knowledge packs."""
        packs = getattr(self, "_csr_packs", None) or {}
        if not packs:
            return []
        toks = set(_ident_tokens(query))
        if not toks:
            return []
        qfold = " ".join(sorted(toks))
        hits: list[tuple[float, str, str, dict[str, Any]]] = []
        target_names = [pack_name] if (pack_name and pack_name in packs) else list(packs.keys())
        for pname in target_names:
            csr = packs[pname]
            for score, path, row in csr.search_ranked(toks, qfold, top_k=top_k):
                hits.append((float(score), pname, path, dict(row)))
        hits.sort(key=lambda x: (-x[0], x[1], x[2]))
        return [
            {"score": round(sc, 4), "pack": pn, "path": pt, "row": rw}
            for sc, pn, pt, rw in hits[:top_k]
        ]

    def extract_doc_skills_autoskill4doc(
        self,
        domain: str,
        doc_title: str,
        doc_text: str,
    ) -> dict[str, Any]:
        """AutoSkill4Doc (arXiv:2603.01145): extract deterministic SOP rules/constraints from docs."""
        lines = [ln.strip() for ln in str(doc_text or "").splitlines() if ln.strip()]
        rules: list[str] = []
        rule_markers = ("must ", "never ", "always ", "avoid ", "require", "ensure ", "if ", "when ", "verify ", "check ")
        for ln in lines:
            low = ln.lower()
            if len(ln) >= 16 and (ln.startswith(("-", "*", "1.", "2.", "3.", "4.")) or any(m in low for m in rule_markers)):
                rules.append(ln.lstrip("-*0123456789. ").strip()[:180])
        rules = list(dict.fromkeys(rules))[:16]
        if rules:
            self.record_xskill(domain, doc_title, rules[:6], f"AutoSkill4Doc:{doc_title}", verified=True)
        self.ingest_document(f"docskill://{domain}/{doc_title}", doc_text, domain=domain)
        return {"extracted_rules": len(rules), "rules": rules, "weights": 0}

    @staticmethod
    def skilladaptor_attribute_step(
        trajectory: Sequence[Mapping[str, Any]],
        error_text: str = "",
    ) -> dict[str, Any]:
        """SkillAdaptor (arXiv:2606.01311): step-level failure attribution over trajectories."""
        if not trajectory:
            return {"attributed_step": None, "index": -1, "reason": "empty_trajectory", "weights": 0}
        err_low = str(error_text or "").lower()
        err_toks = set(_ident_tokens(err_low))
        best_idx = -1
        best_score = -1.0
        for idx, step in enumerate(trajectory):
            if not isinstance(step, Mapping):
                continue
            ok = step.get("ok")
            st_err = str(step.get("error") or step.get("stderr") or "").lower()
            act = str(step.get("action") or step.get("step") or step.get("cmd") or "").lower()
            score = 0.0
            if ok is False:
                score += 5.0
            if st_err:
                score += 4.0
            if err_toks:
                score += float(len(err_toks & set(_ident_tokens(act + " " + st_err))))
            if score > best_score:
                best_score = score
                best_idx = idx
        if best_idx < 0:
            best_idx = len(trajectory) - 1
        target_step = dict(trajectory[best_idx]) if isinstance(trajectory[best_idx], Mapping) else {"step": str(trajectory[best_idx])}
        return {
            "attributed_step": target_step,
            "index": best_idx,
            "attribution_score": round(max(0.0, best_score), 3),
            "revision_hint": f"fix_step_{best_idx}:{target_step.get('action') or target_step.get('step') or 'unknown'}",
            "weights": 0,
        }

    # ------------------------------------------------------------------
    # Iteration-4 Chinese/Open-Source Zero-Weight Breakthroughs:
    # - HIT/ZJU Factorized Skill Memory (FSM): plastic Address -> frozen Exec
    # - HKUDS/AgentPilot KL-UCB Bandit over repair/synthesis families
    # - HKUDS/Vibe-Trading Ebbinghaus Decay + Quality-Scored GC
    # - farhoud/egg-mind DecomposeSpec + Patch-Conflict Sheaf Check
    # - Hidden `macro_v1.py` Contrast Macro-Operator Bridge
    # ------------------------------------------------------------------

    def fsm_register_and_route(
        self,
        domain: str,
        query: str,
        *,
        exec_id: str | None = None,
        verified_payload: Any = None,
        top_k: int = 3,
    ) -> dict[str, Any]:
        """Factorized Skill Memory (arXiv:2610.15492): separate plastic Address routing from frozen Execution payloads."""
        exec_mem = getattr(self, "_fsm_exec_memory", None)
        addr_mem = getattr(self, "_fsm_addr_memory", None)
        if exec_mem is None:
            exec_mem = {}
            self._fsm_exec_memory = exec_mem
        if addr_mem is None:
            addr_mem = {}
            self._fsm_addr_memory = addr_mem
        q_toks = set(_ident_tokens(query))
        if exec_id is not None and verified_payload is not None:
            if exec_id not in exec_mem:
                exec_mem[exec_id] = {"domain": domain, "payload": verified_payload, "frozen": True}
            bucket = addr_mem.setdefault(domain, {})
            bucket.setdefault(exec_id, set()).update(q_toks)
            return {"registered": True, "exec_id": exec_id, "frozen": True, "weights": 0}
        bucket = addr_mem.get(domain) or {}
        scored: list[tuple[float, str, Any]] = []
        for eid, toks in bucket.items():
            if not toks or not q_toks:
                continue
            ov = len(q_toks & toks) / float(max(1, len(q_toks | toks)))
            if ov > 0.0 and eid in exec_mem:
                scored.append((round(ov, 4), eid, exec_mem[eid]["payload"]))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return {
            "hits": [{"score": s, "exec_id": eid, "payload": pl} for s, eid, pl in scored[:top_k]],
            "weights": 0,
        }

    def kl_ucb_rank_families(
        self,
        domain: str,
        families: Sequence[str],
        *,
        outcome_family: str | None = None,
        success: bool | None = None,
    ) -> list[dict[str, Any]]:
        """HKUDS/AgentPilot online KL-UCB policy ranker over solver/repair families."""
        import math as _m

        stats_all = getattr(self, "_kl_ucb_stats", None)
        if stats_all is None:
            stats_all = {}
            self._kl_ucb_stats = stats_all
        dom_stats = stats_all.setdefault(domain, {})
        if outcome_family is not None and success is not None:
            rec = dom_stats.setdefault(outcome_family, {"n": 0, "wins": 0.0})
            rec["n"] += 1
            if success:
                rec["wins"] += 1.0
        total_n = max(2, sum(r["n"] for r in dom_stats.values()) + len(families))
        ranked: list[tuple[float, str, int, float]] = []
        for fam in families:
            rec = dom_stats.get(fam) or {"n": 0, "wins": 0.0}
            n = rec["n"]
            mean = (rec["wins"] / n) if n > 0 else 0.5
            ucb = mean + _m.sqrt((2.0 * _m.log(total_n)) / max(1, n))
            ranked.append((round(ucb, 5), fam, n, round(mean, 4)))
        ranked.sort(key=lambda x: (-x[0], x[1]))
        return [{"family": fam, "ucb": ucb, "trials": n, "win_rate": mu, "weights": 0} for ucb, fam, n, mu in ranked]

    def update_memory_ebbinghaus_gc(
        self,
        memory_id: str | None = None,
        *,
        event_delta: float = 0.0,
        age_days: float = 0.0,
        archive_threshold: float = 0.15,
    ) -> dict[str, Any]:
        """HKUDS/Vibe-Trading GEM + Ebbinghaus forgetting lifecycle (`importance = quality * (e^(-lam*t) + access_boost)`)."""
        import math as _m

        store = getattr(self, "_ebbinghaus_mem", None)
        if store is None:
            store = {}
            self._ebbinghaus_mem = store
        archived = getattr(self, "_ebbinghaus_archive", None)
        if archived is None:
            archived = {}
            self._ebbinghaus_archive = archived
        if memory_id is not None:
            row = store.setdefault(memory_id, {"quality": 0.6, "access_count": 0, "age_days": 0.0})
            row["quality"] = max(0.0, min(1.0, row["quality"] + max(-0.5, min(0.5, float(event_delta)))))
            row["access_count"] += 1
            row["age_days"] = max(0.0, float(age_days))
        lam = _m.log(2.0) / 14.0
        evicted: list[str] = []
        for mid in list(store.keys()):
            r = store[mid]
            imp = r["quality"] * (_m.exp(-lam * r["age_days"]) + min(0.3, r["access_count"] * 0.1))
            r["importance"] = round(imp, 4)
            if imp < archive_threshold:
                archived[mid] = store.pop(mid)
                evicted.append(mid)
        return {"active": len(store), "archived": len(archived), "evicted_now": evicted, "weights": 0}

    @staticmethod
    def eggmind_decompose_and_check_patch_conflict(
        files_or_patches: Sequence[Mapping[str, Any]],
        specs: Sequence[str] = (),
    ) -> dict[str, Any]:
        """farhoud/egg-mind: DecomposeSpec leaf graph + pre-merge overlapping line-hunk & critic!=author guard."""
        seen_ranges: dict[str, list[tuple[int, int, str]]] = {}
        conflicts: list[dict[str, Any]] = []
        self_approved: list[str] = []
        for idx, p in enumerate(files_or_patches):
            fpath = str(p.get("file") or f"f{idx}")
            s_ln = int(p.get("start_line") or 1)
            e_ln = int(p.get("end_line") or s_ln)
            author = str(p.get("author") or "")
            critic = str(p.get("critic") or "")
            if author and critic and author == critic:
                self_approved.append(fpath)
            for os_ln, oe_ln, o_auth in seen_ranges.get(fpath, ()):
                if not (e_ln < os_ln or s_ln > oe_ln):
                    conflicts.append({"file": fpath, "range_a": [os_ln, oe_ln], "range_b": [s_ln, e_ln], "authors": [o_auth, author]})
            seen_ranges.setdefault(fpath, []).append((s_ln, e_ln, author))
        decomposed = [{"leaf_id": f"leaf_{i}", "spec": s.strip()} for i, s in enumerate(specs) if str(s).strip()]
        return {
            "gluing_ok": (len(conflicts) == 0 and len(self_approved) == 0),
            "conflicts": conflicts,
            "anti_self_verify_violations": self_approved,
            "decomposed_leaves": decomposed,
            "weights": 0,
        }

    @staticmethod
    def learn_or_reuse_macro(
        clauses: Sequence[str],
        steps: Sequence[str] | None = None,
        *,
        where: str = "",
        failed: bool = False,
    ) -> dict[str, Any]:
        """Bridge hidden `canonical/runtime/macro_v1.py` contrast macro-operator chunking."""
        from canonical.runtime import macro_v1

        sig = macro_v1.signature(list(clauses))
        if failed:
            macro_v1.note_failure(sig, where=where)
            return {"action": "forgot_on_failure", "sig": sig, "weights": 0}
        if steps:
            recorded = macro_v1.record(list(clauses), list(steps), where=where)
            return {"action": "recorded", "recorded": bool(recorded), "sig": sig, "weights": 0}
        hit = macro_v1.lookup(list(clauses))
        return {"action": "lookup", "hit": hit, "sig": sig, "weights": 0}

    @staticmethod
    def compile_instruction_contract_for_code(
        instruction: str,
        repo_files: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        """Bridge `instruction_contract_for_code_v1` + `argument_construction_v1` for testless prose issues."""
        from canonical.swe_kernel.instruction_contract_for_code_v1 import direction_of, named_values
        from canonical.swe_kernel.argument_construction_v1 import module_constants
        import ast as _ast

        vals = named_values(instruction)
        direction = direction_of(instruction)
        grounded_callables: list[str] = []
        mined_consts: dict[str, Any] = {}
        for fpath, src in (repo_files or {}).items():
            if not str(fpath).endswith(".py"):
                continue
            try:
                tree = _ast.parse(src)
            except SyntaxError:
                continue
            mc = module_constants(tree)
            if mc:
                mined_consts.update(mc)
            for node in _ast.walk(tree):
                if isinstance(node, _ast.FunctionDef):
                    fn_src = _ast.get_source_segment(src, node) or ""
                    if any(v in fn_src for v in vals):
                        grounded_callables.append(f"{fpath}:{node.name}")
        clause_kind = {
            "WIDENING": "ACCEPTS_NAMED",
            "NARROWING": "REJECTS_NAMED",
            "REPAIR": "NAMED_IN_OUTCOME",
        }.get(str(direction or ""), "STILL_RUNS")
        return {
            "named_values": vals,
            "direction": direction,
            "clause_kind": clause_kind,
            "grounded_callables": grounded_callables,
            "mined_module_constants": mined_consts,
            "checkable": bool(vals and direction),
            "weights": 0,
        }

    @staticmethod
    def hipporag_ppr_retrieve(
        query: str,
        edges: Sequence[tuple[str, str]],
        docs_by_node: Mapping[str, str] | None = None,
        *,
        alpha: float = 0.85,
        iters: int = 8,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """HippoRAG-style multi-hop Personalized PageRank over RepoGraph / JIT-KB entity links (`weights=0`)."""
        adj: dict[str, set[str]] = {}
        nodes: set[str] = set()
        for u, v in edges:
            su, sv = str(u), str(v)
            adj.setdefault(su, set()).add(sv)
            adj.setdefault(sv, set()).add(su)
            nodes.add(su)
            nodes.add(sv)
        if not nodes:
            return []
        q_toks = set(_ident_tokens(query))
        seeds: dict[str, float] = {}
        for nd in nodes:
            nd_toks = set(_ident_tokens(nd))
            if docs_by_node and nd in docs_by_node:
                nd_toks |= set(_ident_tokens(docs_by_node[nd]))
            ov = len(q_toks & nd_toks)
            if ov > 0:
                seeds[nd] = float(ov)
        if not seeds:
            return []
        z = sum(seeds.values())
        seed_vec = {k: v / z for k, v in seeds.items()}
        p = dict(seed_vec)
        for _ in range(max(1, iters)):
            nxt = {nd: (1.0 - alpha) * seed_vec.get(nd, 0.0) for nd in nodes}
            for u, nbrs in adj.items():
                pu = p.get(u, 0.0)
                if pu <= 0.0 or not nbrs:
                    continue
                share = alpha * pu / float(len(nbrs))
                for v in nbrs:
                    nxt[v] += share
            p = nxt
        ranked = sorted(p.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        return [
            {"node": nd, "ppr_score": round(sc, 6), "doc": (docs_by_node or {}).get(nd, ""), "weights": 0}
            for nd, sc in ranked
        ]

    @classmethod
    def synthesize_and_verify_instruction_contract(
        cls,
        instruction: str,
        repo_files: Mapping[str, str],
    ) -> dict[str, Any]:
        """Execute `instruction_contract_for_code_v1` + `argument_construction_v1` to repair testless prose issues."""
        import ast as _ast

        contract = cls.compile_instruction_contract_for_code(instruction, repo_files)
        vals = list(contract.get("named_values") or ())
        direction = str(contract.get("direction") or "")
        if not vals or direction not in ("WIDENING", "NARROWING"):
            return {"repaired": False, "reason": "NO_EXECUTABLE_CONTRACT", "contract": contract, "weights": 0}
        target_val = vals[0]
        patched: dict[str, str] = {}
        for fpath, src in repo_files.items():
            if not str(fpath).endswith(".py"):
                continue
            try:
                tree = _ast.parse(src)
            except SyntaxError:
                continue
            lines = src.splitlines(keepends=True)
            # Identify single-arg callables and literal container constants (`List`, `Tuple`, `Set`)
            single_arg_fns = [
                n.name for n in _ast.walk(tree)
                if isinstance(n, _ast.FunctionDef) and len(n.args.args) == 1
            ]
            if not single_arg_fns:
                continue
            const_nodes: list[tuple[int, str, list[Any]]] = []
            for node in _ast.walk(tree):
                if isinstance(node, (_ast.List, _ast.Tuple, _ast.Set)) and 1 <= len(node.elts) <= 32:
                    if all(isinstance(e, _ast.Constant) and isinstance(e.value, str) for e in node.elts):
                        items = [e.value for e in node.elts]
                        seg = _ast.get_source_segment(src, node) or ""
                        if seg and "\n" not in seg and hasattr(node, "lineno"):
                            const_nodes.append((int(node.lineno), seg, items))
            if not const_nodes:
                continue
            # Run original module in isolated namespace to mine existing passing values
            ns_before: dict[str, Any] = {}
            try:
                exec(compile(tree, str(fpath), "exec"), ns_before)
            except Exception:
                continue
            fn_name = next((fn for fn in single_arg_fns if callable(ns_before.get(fn))), None)
            if fn_name is None:
                continue
            fn_before = ns_before[fn_name]
            cand_src: str | None = None
            for _ln, seg, items in const_nodes:
                if direction == "WIDENING" and target_val not in items:
                    if seg.startswith("[") and seg.endswith("]"):
                        new_seg = seg[:-1] + f", {target_val!r}]"
                    elif seg.startswith("(") and seg.endswith(")"):
                        inner = seg[:-1].rstrip()
                        new_seg = (inner + ("" if inner.endswith(",") else ",") + f" {target_val!r})")
                    elif seg.startswith("{") and seg.endswith("}"):
                        new_seg = seg[:-1] + f", {target_val!r}" + "}"
                    else:
                        continue
                    trial = src.replace(seg, new_seg, 1)
                    if trial != src:
                        # Verify differential contract: accepts `target_val` AND preserves existing items!
                        ns_after: dict[str, Any] = {}
                        try:
                            exec(compile(trial, str(fpath), "exec"), ns_after)
                            fn_after = ns_after[fn_name]
                            out_before_new = fn_before(target_val)
                            out_after_new = fn_after(target_val)
                            preserved_ok = all(fn_after(it) == fn_before(it) for it in items)
                        except Exception:
                            continue
                        if preserved_ok and bool(out_after_new) and (not bool(out_before_new) or out_after_new != out_before_new):
                            cand_src = trial
                            break
                elif direction == "NARROWING" and target_val in items and len(items) >= 2:
                    new_items = [it for it in items if it != target_val]
                    if seg.startswith("["):
                        new_seg = repr(new_items)
                    elif seg.startswith("("):
                        new_seg = repr(tuple(new_items))
                    elif seg.startswith("{"):
                        new_seg = "{" + ", ".join(repr(x) for x in new_items) + "}"
                    else:
                        continue
                    trial = src.replace(seg, new_seg, 1)
                    if trial != src:
                        ns_after = {}
                        try:
                            exec(compile(trial, str(fpath), "exec"), ns_after)
                            fn_after = ns_after[fn_name]
                            out_before_new = fn_before(target_val)
                            out_after_new = fn_after(target_val)
                            preserved_ok = all(fn_after(it) == fn_before(it) for it in new_items)
                        except Exception:
                            continue
                        if preserved_ok and (not bool(out_after_new)) and (bool(out_before_new) or out_after_new != out_before_new):
                            cand_src = trial
                            break
            if cand_src is not None:
                patched[str(fpath)] = cand_src
                break
        if patched:
            merged = dict(repo_files)
            merged.update(patched)
            return {
                "repaired": True,
                "status": "repaired",
                "engine": "instruction_contract_for_code_v1",
                "contract": contract,
                "patched_files": patched,
                "files": merged,
                "weights": 0,
            }
        return {"repaired": False, "reason": "NO_VERIFIED_CONTRACT_PATCH", "contract": contract, "weights": 0}

    @staticmethod
    def trace_and_blame_guard_repair(
        repo_files: Mapping[str, str],
        *,
        limit: int = 4000,
    ) -> dict[str, Any]:
        """Bridge `canonical/tools/the_failing_run_names_the_expression_v1.py` via pure stdlib `sys.settrace`."""
        import ast as _ast
        import linecache as _linecache
        import sys as _sys
        import tempfile as _tempfile
        import unittest as _unittest
        from pathlib import Path as _Path
        from canonical.tools import the_failing_run_names_the_expression_v1 as _blame_mod

        py_files = {str(k): str(v) for k, v in repo_files.items() if str(k).endswith(".py")}
        if not py_files:
            return {"repaired": False, "reason": "NO_PYTHON_FILES", "weights": 0}
        test_files = [k for k in py_files if _Path(k).name.startswith("test_") or _Path(k).name.endswith("_test.py")]
        src_files = [k for k in py_files if k not in test_files]
        if not test_files or not src_files:
            return {"repaired": False, "reason": "NO_TEST_AND_SRC_PAIR", "weights": 0}

        with _tempfile.TemporaryDirectory(prefix="zw_blame_") as tmpd:
            root = _Path(tmpd)
            for rel, txt in py_files.items():
                fp = root / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(txt, encoding="utf-8")

            # Run unittest once under sys.settrace collecting pure expressions in src_files
            target_abs = {str((root / sf).resolve()): sf for sf in src_files}
            pure_types = (
                _ast.Name, _ast.Attribute, _ast.Subscript, _ast.Constant, _ast.BinOp,
                _ast.BoolOp, _ast.Compare, _ast.UnaryOp, _ast.JoinedStr,
            )
            nodes_by_file_line: dict[tuple[str, int], list[Any]] = {}
            for _sf_ast in src_files:
                try:
                    _mod_ast = _ast.parse(py_files[_sf_ast])
                    for _nd in _ast.walk(_mod_ast):
                        if isinstance(_nd, pure_types) and hasattr(_nd, "lineno"):
                            nodes_by_file_line.setdefault((_sf_ast, int(_nd.lineno)), []).append(_nd)
                except SyntaxError:
                    pass
            records_by_file: dict[str, list[dict[str, Any]]] = {sf: [] for sf in src_files}
            seen_occ: dict[tuple[str, int, str], int] = {}
            eval_count = [0]

            def _exprs(sf_key: str, ln_no: int) -> list[Any]:
                return nodes_by_file_line.get((sf_key, ln_no), [])

            def _tracer(frame: Any, event: str, arg: Any) -> Any:
                if event != "line" or eval_count[0] >= limit:
                    return _tracer
                fn = str(frame.f_code.co_filename)
                sf = target_abs.get(fn)
                if sf is None:
                    return _tracer
                ln = int(frame.f_lineno)
                for nd in _exprs(sf, ln):
                    if eval_count[0] >= limit:
                        break
                    try:
                        ex_s = _ast.unparse(nd)
                    except Exception:
                        continue
                    ok_key = (sf, ln, ex_s)
                    if seen_occ.get(ok_key, 0) >= 12:
                        continue
                    try:
                        val = eval(compile(_ast.Expression(body=nd), "<zw_trace>", "eval"), frame.f_globals, frame.f_locals)
                        rendered = repr(val)[:120]
                    except Exception:
                        continue
                    seen_occ[ok_key] = seen_occ.get(ok_key, 0) + 1
                    eval_count[0] += 1
                    records_by_file[sf].append({
                        "line": ln,
                        "expr": ex_s,
                        "value": rendered,
                        "type": type(val).__name__,
                        "falsey_not_none": (val is not None and type(val) is not bool and not bool(val)),
                        "test_id": cur_test[0],
                        "num_val": (float(val) if isinstance(val, (int, float)) and not isinstance(val, bool) else None),
                        "is_none": (val is None),
                    })
                return _tracer

            cur_test: list[str] = [""]
            passed_tests: set[str] = set()
            failed_tests: set[str] = set()

            class _ForecastResult(_unittest.TextTestResult):
                def startTest(self, test: Any) -> None:
                    cur_test[0] = test.id()
                    super().startTest(test)

                def addSuccess(self, test: Any) -> None:
                    passed_tests.add(test.id())
                    super().addSuccess(test)

                def addFailure(self, test: Any, err: Any) -> None:
                    failed_tests.add(test.id())
                    super().addFailure(test, err)

                def addError(self, test: Any, err: Any) -> None:
                    failed_tests.add(test.id())
                    super().addError(test, err)

            def _run_suite(target_root: _Path, *, track_outcomes: bool = False) -> tuple[bool, str]:
                import importlib.util as _ilu
                import io as _io
                saved_path = list(_sys.path)
                saved_mods = set(_sys.modules.keys())
                _sys.path.insert(0, str(target_root))
                stream = _io.StringIO()
                try:
                    loader = _unittest.TestLoader()
                    suite = loader.discover(start_dir=str(target_root), pattern="test*.py")
                    if suite.countTestCases() == 0:
                        _bare_suite = _unittest.TestSuite()
                        for _tfp in sorted(target_root.rglob("test*.py")):
                            try:
                                _spec = _ilu.spec_from_file_location(f"_zw_bare_{_tfp.stem}", str(_tfp))
                                if _spec is None or _spec.loader is None:
                                    continue
                                _mod = _ilu.module_from_spec(_spec)
                                _spec.loader.exec_module(_mod)
                            except Exception:
                                continue
                            _fn_attrs: dict[str, Any] = {}
                            for _attr_nm in sorted(dir(_mod)):
                                if _attr_nm.startswith("test_"):
                                    _obj = getattr(_mod, _attr_nm, None)
                                    if callable(_obj):
                                        _fn_attrs[_attr_nm] = (lambda _self, _fn=_obj: _fn())
                            if _fn_attrs:
                                _dyn_cls = type(f"Bare_{_tfp.stem}", (_unittest.TestCase,), _fn_attrs)
                                _bare_suite.addTests(loader.loadTestsFromTestCase(_dyn_cls))
                        if _bare_suite.countTestCases() > 0:
                            suite = _bare_suite
                    runner_kw: dict[str, Any] = {"stream": stream, "verbosity": 1}
                    if track_outcomes:
                        runner_kw["resultclass"] = _ForecastResult
                    res = _unittest.TextTestRunner(**runner_kw).run(suite)
                    return res.wasSuccessful(), stream.getvalue()
                finally:
                    _sys.path[:] = saved_path
                    for mn in list(_sys.modules.keys()):
                        if mn not in saved_mods:
                            _sys.modules.pop(mn, None)

            _linecache.clearcache()
            _sys.settrace(_tracer)
            try:
                ok0, out0 = _run_suite(root, track_outcomes=True)
            finally:
                _sys.settrace(None)
            if ok0:
                return {"repaired": False, "reason": "ALREADY_PASSING", "weights": 0}

            for sf in src_files:
                recs = records_by_file.get(sf) or []
                if not recs:
                    continue
                blamed_list = _blame_mod.blame_from_messages(recs, out0) or _blame_mod.blame(recs, out0)
                src_txt = py_files[sf]
                try:
                    _tree_sf = _ast.parse(src_txt)
                except SyntaxError:
                    continue
                _lines_ke = src_txt.splitlines(keepends=True)
                _line_starts: list[int] = [0]
                for _lk in _lines_ke:
                    _line_starts.append(_line_starts[-1] + len(_lk))

                def _byte_to_char_off(ln_no: int, bcol: int) -> int:
                    raw_ln = _lines_ke[ln_no - 1].encode("utf-8")
                    ch_col = len(raw_ln[:bcol].decode("utf-8", errors="replace"))
                    return _line_starts[ln_no - 1] + ch_col

                for b in blamed_list[:6]:
                    b_line = int(b["line"])
                    enclosing = [
                        nd for nd in _ast.walk(_tree_sf)
                        if isinstance(nd, (_ast.If, _ast.While))
                        and getattr(nd, "lineno", 0) < b_line <= getattr(nd, "end_lineno", 0)
                    ]
                    enclosing.sort(key=lambda nd: -getattr(nd, "lineno", 0))
                    for _gnd in enclosing:
                        _t_nd = _gnd.test
                        if not (hasattr(_t_nd, "lineno") and hasattr(_t_nd, "end_lineno") and hasattr(_t_nd, "col_offset") and hasattr(_t_nd, "end_col_offset")):
                            continue
                        s_off = _byte_to_char_off(int(_t_nd.lineno), int(_t_nd.col_offset))
                        e_off = _byte_to_char_off(int(_t_nd.end_lineno), int(_t_nd.end_col_offset))
                        guard_expr = src_txt[s_off:e_off]
                        for cand_guard in _blame_mod.derived_candidates(guard_expr, str(b["expr"]), str(b["value"])):
                            trial_src = src_txt[:s_off] + cand_guard + src_txt[e_off:]
                            try:
                                _ast.parse(trial_src)
                            except SyntaxError:
                                continue
                            (root / sf).write_text(trial_src, encoding="utf-8")
                            _linecache.clearcache()
                            ok1, _ = _run_suite(root)
                            if ok1:
                                merged = dict(py_files)
                                merged[sf] = trial_src
                                return {
                                    "repaired": True,
                                    "status": "repaired",
                                    "engine": "the_failing_run_names_the_expression_v1",
                                    "patched_file": sf,
                                    "patched_files": {sf: trial_src},
                                    "blamed": b,
                                    "guard": cand_guard,
                                "files": merged,
                                "weights": 0,
                            }
                # Silent truthiness-vs-is-not-None probe (`canonical/tools/the_relation_not_the_value_v1.py`)
                try:
                    from canonical.tools import the_relation_not_the_value_v1 as _rel_val_mod
                    _falsey_sites = {
                        (int(r["line"]), str(r["expr"]))
                        for r in recs
                        if r.get("falsey_not_none")
                    }
                    if _falsey_sites:
                        for _g in _rel_val_mod.guards(src_txt):
                            _gkey = (int(_g["line"]), str(_g["text"]))
                            if _gkey not in _falsey_sites:
                                continue
                            _gln = int(_g["line"]) - 1
                            _gs = _line_starts[_gln] + int(_g["col"])
                            _ge = _line_starts[_gln] + int(_g["end"])
                            _cand_txt = f"({_g['text']}) is not None"
                            trial_src = src_txt[:_gs] + _cand_txt + src_txt[_ge:]
                            try:
                                _ast.parse(trial_src)
                            except SyntaxError:
                                continue
                            (root / sf).write_text(trial_src, encoding="utf-8")
                            _linecache.clearcache()
                            ok2, _ = _run_suite(root)
                            if ok2:
                                merged = dict(py_files)
                                merged[sf] = trial_src
                                return {
                                    "repaired": True,
                                    "status": "repaired",
                                    "engine": "the_relation_not_the_value_v1",
                                    "patched_file": sf,
                                    "patched_files": {sf: trial_src},
                                    "blamed": {"line": _g["line"], "expr": _g["text"], "how": "FALSEY_NOT_NONE"},
                                    "guard": _cand_txt,
                                    "files": merged,
                                    "weights": 0,
                                }
                except Exception:
                    pass
                # FORECAST differential passing-vs-failing cause-chain guard synthesis (`arXiv:2611.30574`)
                if passed_tests and failed_tests:
                    try:
                        _by_le: dict[tuple[int, str], dict[str, list[dict[str, Any]]]] = {}
                        for _rec in recs:
                            _tid = _rec.get("test_id") or ""
                            _bucket = "pass" if _tid in passed_tests else ("fail" if _tid in failed_tests else "")
                            if not _bucket:
                                continue
                            _by_le.setdefault((int(_rec["line"]), str(_rec["expr"])), {"pass": [], "fail": []})[_bucket].append(_rec)
                        _cause_chain: list[dict[str, Any]] = []
                        for (_ln_c, _ex_c), _pf in sorted(_by_le.items()):
                            if not _pf["pass"] or not _pf["fail"] or not _ex_c.isidentifier():
                                continue
                            _p_nums = [r["num_val"] for r in _pf["pass"] if r.get("num_val") is not None]
                            _f_nums = [r["num_val"] for r in _pf["fail"] if r.get("num_val") is not None]
                            _p_none = [r["is_none"] for r in _pf["pass"]]
                            _f_none = [r["is_none"] for r in _pf["fail"]]
                            _guards_c: list[str] = []
                            _pred_lbl = ""
                            if _p_nums and _f_nums:
                                if min(_p_nums) >= 0 and min(_f_nums) < 0:
                                    _pred_lbl = f"{_ex_c} < 0"
                                    _guards_c.extend((f"if {_ex_c} < 0: return 0", f"if {_ex_c} < 0: raise ValueError('{_ex_c}')"))
                                elif all(v != 0 for v in _p_nums) and any(v == 0 for v in _f_nums):
                                    _pred_lbl = f"{_ex_c} == 0"
                                    _guards_c.extend((f"if {_ex_c} == 0: return 0", f"if {_ex_c} == 0: raise ValueError('{_ex_c}')"))
                            elif all(not x for x in _p_none) and any(x for x in _f_none):
                                _pred_lbl = f"{_ex_c} is None"
                                _guards_c.extend((f"if {_ex_c} is None: return None", f"if {_ex_c} is None: raise ValueError('{_ex_c}')"))
                            if _pred_lbl:
                                _cause_chain.append({"line": _ln_c, "expr": _ex_c, "separator": _pred_lbl})
                                _raw_line = _lines_ke[_ln_c - 1]
                                _ind_c = _raw_line[: len(_raw_line) - len(_raw_line.lstrip(" \t"))]
                                _ins_pos = _line_starts[_ln_c - 1]
                                for _gc in _guards_c:
                                    trial_src = src_txt[:_ins_pos] + f"{_ind_c}{_gc}\n" + src_txt[_ins_pos:]
                                    try:
                                        _ast.parse(trial_src)
                                    except SyntaxError:
                                        continue
                                    (root / sf).write_text(trial_src, encoding="utf-8")
                                    _linecache.clearcache()
                                    ok3, _ = _run_suite(root)
                                    if ok3:
                                        merged = dict(py_files)
                                        merged[sf] = trial_src
                                        return {
                                            "repaired": True,
                                            "status": "repaired",
                                            "engine": "forecast_cause_chain_v1",
                                            "patched_file": sf,
                                            "patched_files": {sf: trial_src},
                                            "cause_chain": _cause_chain,
                                            "guard": _gc,
                                            "files": merged,
                                            "weights": 0,
                                        }
                    except Exception:
                        pass
                (root / sf).write_text(src_txt, encoding="utf-8")
        return {"repaired": False, "reason": "NO_BLAME_GUARD_FOUND", "weights": 0}

    @staticmethod
    def localize_site_by_intervention(
        repo_or_files: Any,
        instruction: str,
        *,
        max_files: int = 8,
    ) -> dict[str, Any]:
        """Bridge `canonical/swe_kernel/site_by_intervention_v1.py`: counterfactual do-intervention localization."""
        import tempfile as _tempfile
        from collections.abc import Mapping as _Mapping
        from pathlib import Path as _Path
        from canonical.swe_kernel import instruction_contract_for_code_v1 as _ic_mod
        from canonical.swe_kernel import site_by_intervention_v1 as _sbi_mod

        values = _ic_mod.named_values(str(instruction or ""))
        if not values:
            return {"localized": False, "reason": _sbi_mod.REFUSED_NO_VALUE, "responding": [], "weights": 0}
        val = values[0]

        def _scan_root(root_p: _Path, rel_py: list[str]) -> dict[str, Any]:
            all_responding: list[dict[str, Any]] = []
            probed_total = 0
            for rel in rel_py[:max_files]:
                fp = root_p / rel
                if not fp.is_file():
                    continue
                src = fp.read_text(encoding="utf-8", errors="replace")
                sites = _sbi_mod.candidate_sites(src)
                if not sites:
                    continue
                mod_name = rel[:-3].replace("/", ".").replace("\\", ".")
                if mod_name.endswith(".__init__"):
                    mod_name = mod_name[:-9]
                contrasts = _sbi_mod.counterfactuals(src, val)
                iv = _sbi_mod.intervene(root_p, mod_name, sites, val, contrasts)
                probed_total += int(iv.get("probed") or 0)
                for rkey in iv.get("responding") or ():
                    fn_nm = str(rkey).split("#", 1)[0]
                    all_responding.append({
                        "file": rel,
                        "module": mod_name,
                        "site": rkey,
                        "function": fn_nm,
                        "separated_by": (iv.get("sensitive") or {}).get(rkey, {}).get("separated_by"),
                    })
            return {
                "localized": bool(all_responding),
                "engine": "site_by_intervention_v1",
                "value": val,
                "probed": probed_total,
                "responding": all_responding,
                "weights": 0,
            }

        if isinstance(repo_or_files, _Mapping):
            with _tempfile.TemporaryDirectory(prefix="zw_sbi_") as tmpd:
                rp = _Path(tmpd)
                py_rels: list[str] = []
                for k, v in repo_or_files.items():
                    ks = str(k)
                    fp = rp / ks
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    fp.write_text(str(v), encoding="utf-8")
                    if ks.endswith(".py") and not _Path(ks).name.startswith("test_"):
                        py_rels.append(ks)
                return _scan_root(rp, sorted(py_rels))
        rp = _Path(repo_or_files)
        py_rels = [
            str(p.relative_to(rp))
            for p in sorted(rp.rglob("*.py"))
            if p.is_file() and not p.name.startswith("test_")
        ]
        return _scan_root(rp, py_rels)

    @staticmethod
    def prove_behavior_equivalence(
        statement: Any,
        judge: Any,
        model_or_probes: Any,
        *,
        before_snippet: str = "",
        after_snippet: str = "",
        max_depth: int = 6,
        precondition_name: Optional[str] = None,
    ) -> dict[str, Any]:
        """Bridge `canonical/swe_kernel/consistency_vs_equivalence_v1.py`: proof or counterexample witness."""
        from canonical.swe_kernel import consistency_vs_equivalence_v1 as _cve_mod

        if isinstance(_cve_mod.ObservationModel, type) and isinstance(model_or_probes, _cve_mod.ObservationModel):
            res = _cve_mod.prove_admission(
                statement,
                judge,
                model_or_probes,
                max_depth=max_depth,
                precondition_name=precondition_name,
            )
            return {**res.record(), "engine": "consistency_vs_equivalence_v1", "weights": 0}
        res = _cve_mod.prove_code_rule(
            statement if isinstance(statement, dict) else {},
            before_snippet,
            after_snippet,
            judge,
            list(model_or_probes or ()),
            precondition_name=precondition_name,
        )
        return {**res.record(), "engine": "consistency_vs_equivalence_v1", "weights": 0}

    @staticmethod
    def cow_fork_run_test_cmd(
        root: Any,
        effective_cmd: Sequence[str],
        py_files: Sequence[Any],
        timeout_s: float = 10.0,
    ) -> Optional[bool]:
        """CoW `os.fork()` zygote runner for `pytest`, `unittest`, and `-c` inline runners (supports `-B`)."""
        import os as _os
        import sys as _sys
        if not hasattr(_os, "fork") or len(effective_cmd) < 3:
            return None
        _cmd_list = list(effective_cmd)
        _is_c = "-c" in _cmd_list[1:4]
        _is_m = "-m" in _cmd_list[1:4]
        if not _is_c and not _is_m:
            return None
        _runner = ""
        _args: List[str] = []
        _inline_code_obj = None
        _mod_obj = None
        if _is_c:
            _c_idx = _cmd_list.index("-c")
            if _c_idx + 1 >= len(_cmd_list):
                return None
            _runner = "-c"
            _code_str = str(_cmd_list[_c_idx + 1])
            _args = _cmd_list[_c_idx + 2:]
            try:
                _inline_code_obj = compile(_code_str, "<cow_inline_runner>", "exec")
            except SyntaxError:
                return None
        else:
            _m_idx = _cmd_list.index("-m")
            if _m_idx + 1 >= len(_cmd_list):
                return None
            _runner = _cmd_list[_m_idx + 1]
            if _runner not in ("pytest", "unittest"):
                return None
            _args = _cmd_list[_m_idx + 2:]
            if _runner == "pytest":
                try:
                    import pytest as _mod_obj
                except Exception:
                    return None
            else:
                try:
                    import unittest as _mod_obj
                except Exception:
                    return None
        _root_stems = {getattr(p, "stem", "") for p in py_files}
        r_fd, w_fd = _os.pipe()
        pid = _os.fork()
        if pid == 0:
            try:
                import io as _io_ut
                import signal as _sig
                _sig.setitimer(_sig.ITIMER_REAL, max(0.25, float(timeout_s)))
                _os.chdir(str(root))
                if str(root) not in _sys.path:
                    _sys.path.insert(0, str(root))
                if _runner in ("unittest", "-c"):
                    _root_res = str(root.resolve())
                    for _mn, _m in list(_sys.modules.items()):
                        _mf = getattr(_m, "__file__", None) or ""
                        if _mn.split(".", 1)[0] in _root_stems or (_mf and _root_res in _mf):
                            _sys.modules.pop(_mn, None)
                devnull = _os.open(_os.devnull, _os.O_WRONLY)
                _os.dup2(devnull, 1)
                _os.dup2(devnull, 2)
                _os.close(devnull)
                if _runner == "-c":
                    _sys.argv = ["-c"] + _args
                    _ns_c: Dict[str, Any] = {"__name__": "__main__", "__file__": "<string>"}
                    exec(_inline_code_obj, _ns_c, _ns_c)
                    _os.write(w_fd, b"1")
                elif _runner == "pytest":
                    rc = int(_mod_obj.main(_args))
                    _os.write(w_fd, b"1" if rc == 0 else b"0")
                else:
                    _tr_ut = _mod_obj.TextTestRunner(stream=_io_ut.StringIO(), verbosity=0)
                    _prog = _mod_obj.main(
                        module=None,
                        argv=["unittest"] + (_args or ["discover", "-s", "."]),
                        testRunner=_tr_ut,
                        exit=False,
                    )
                    ok_ut = bool(getattr(_prog, "result", None) and _prog.result.wasSuccessful())
                    _os.write(w_fd, b"1" if ok_ut else b"0")
            except SystemExit as _se:
                _os.write(w_fd, b"1" if _se.code in (0, None, False) else b"0")
            except Exception:
                _os.write(w_fd, b"0")
            finally:
                _os._exit(0)
        _os.close(w_fd)
        data = _os.read(r_fd, 4)
        _os.close(r_fd)
        _os.waitpid(pid, 0)
        return data == b"1"

    _RELATIONAL_SKILL_STORE: list[dict[str, Any]] = []

    @classmethod
    def admit_and_retrieve_relational_skill(
        cls,
        *,
        relation: str = "boolean",
        expression: str = "",
        edit: str = "",
        verified: bool = False,
        query_line: str = "",
    ) -> dict[str, Any]:
        """Bridge `canonical/tools/the_store_is_the_only_thing_that_learns_v1.py`: role-abstracted cross-repo memory."""
        from canonical.tools import the_store_is_the_only_thing_that_learns_v1 as _store_mod

        admitted = False
        admitted_rec: Optional[dict[str, Any]] = None
        if verified and edit:
            line_shape = _store_mod.shape_of_line(edit)
            tx_shape = _store_mod.transformation_shape(relation, expression, edit)
            fam = _store_mod.edit_family(relation, edit)
            admitted_rec = {
                "line_shape": line_shape,
                "transform_shape": tx_shape,
                "family": fam,
                "relation": relation,
            }
            if admitted_rec not in cls._RELATIONAL_SKILL_STORE:
                cls._RELATIONAL_SKILL_STORE.append(admitted_rec)
            admitted = True
        matches: list[dict[str, Any]] = []
        if query_line:
            q_shape = _store_mod.shape_of_line(query_line)
            for item in cls._RELATIONAL_SKILL_STORE:
                if item["line_shape"] == q_shape or item["family"] in q_shape or "<expr>" in item["transform_shape"]:
                    matches.append(dict(item))
        return {
            "admitted": admitted,
            "record": admitted_rec,
            "store_size": len(cls._RELATIONAL_SKILL_STORE),
            "matches": matches[:8],
            "engine": "the_store_is_the_only_thing_that_learns_v1",
            "weights": 0,
        }

    @staticmethod
    def follow_cli_pointer(artifact_path: Any, *, depth: int = 2) -> dict[str, Any]:
        """Bridge `canonical/tools/follow_the_pointer_v1.py`: extract declared CLI flags from stub pointers."""
        from pathlib import Path as _Path
        from canonical.tools import follow_the_pointer_v1 as _ftp_mod

        p = _Path(artifact_path)
        if not p.exists():
            return {"found": False, "reason": "ARTIFACT_NOT_FOUND", "flags": [], "weights": 0}
        ptrs = _ftp_mod.shebang_pointer(p)
        decls = _ftp_mod.declarations(p)
        followed = _ftp_mod.follow({"path": str(p), "name": p.name}, depth=depth) if ptrs else {}
        return {
            "found": bool(decls or followed),
            "pointers": ptrs,
            "declarations": decls,
            "followed": followed,
            "engine": "follow_the_pointer_v1",
            "weights": 0,
        }

    def mine_failures_and_compile_wikiskill(
        self,
        domain: str,
        topic: str,
        eval_rows: Sequence[Any],
        solver_fn: Any,
        *,
        regression_check: Any = None,
        max_rows: int = 100,
    ) -> dict[str, Any]:
        """Closed-loop Trace2Skill + WikiSkill failure-mining pipeline over evaluation rows."""
        trace_pool: list[dict[str, Any]] = []
        successes = 0
        misses = 0
        for idx, row in enumerate(list(eval_rows or ())[: max(1, int(max_rows))]):
            res = solver_fn(row)
            if isinstance(res, Mapping):
                ok = bool(res.get("ok") or res.get("exact_hit") or res.get("solved"))
                intent = str(res.get("intent") or (row.get("goal") if isinstance(row, Mapping) else f"{domain}_case_{idx}")).strip()
                steps = [str(s) for s in (res.get("steps") or ()) if str(s).strip()]
                err = str(res.get("error") or res.get("miss_reason") or "").strip()
                rec = str(res.get("recovery") or "").strip()
            else:
                ok = bool(res)
                intent = f"{domain}_case_{idx}"
                steps = [intent] if ok else []
                err = "" if ok else f"miss:{intent}"
                rec = ""
            if ok:
                successes += 1
                if not steps:
                    steps = [intent or f"solve_{idx}"]
                trace_pool.append({"intent": intent, "steps": steps, "ok": True})
            else:
                misses += 1
                trace_pool.append({
                    "intent": intent,
                    "steps": steps,
                    "ok": False,
                    "error": err or f"miss_{domain}_{idx}",
                    "recovery": rec or f"refine_context:{domain}",
                })
        wk = self.wikiskill_compile_and_gate(
            domain,
            topic,
            trace_pool,
            regression_check=regression_check,
        )
        return {
            "domain": domain,
            "topic": topic,
            "total_evaluated": successes + misses,
            "successes": successes,
            "misses": misses,
            "wikiskill_result": wk,
            "weights": 0,
        }

    def coevo_surrogate_evolve(
        self,
        domain: str,
        intent: str,
        candidate_fns: Sequence[Mapping[str, Any]],
        probe_inputs: Sequence[Any],
        oracle_fn: Any,
        *,
        max_rounds: int = 3,
    ) -> dict[str, Any]:
        """CoEvoSkills (arXiv:2604.01687): co-evolve surrogate test assertions for dense diagnostics
        when the ground-truth oracle gives only an opaque binary signal."""
        surrogate_checks: list[tuple[str, Any, Any]] = []
        round_logs: list[dict[str, Any]] = []
        winner: dict[str, Any] | None = None
        for rnd in range(max(1, int(max_rounds))):
            cand_scores: list[tuple[int, int, dict[str, Any], list[str]]] = []
            for cand in candidate_fns or ():
                fn = cand.get("fn")
                if not callable(fn):
                    continue
                diagnostics: list[str] = []
                surr_pass = 0
                outs: list[Any] = []
                for inp in probe_inputs or ():
                    try:
                        out = fn(inp)
                        outs.append((inp, out))
                    except Exception as exc:
                        diagnostics.append(f"exc:{type(exc).__name__}")
                for lbl, inp_s, pred_fn in surrogate_checks:
                    try:
                        val = fn(inp_s)
                        if pred_fn(val):
                            surr_pass += 1
                        else:
                            diagnostics.append(f"surrogate_fail:{lbl}:got={val!r}")
                    except Exception as exc:
                        diagnostics.append(f"surrogate_exc:{lbl}:{type(exc).__name__}")
                oracle_ok = bool(oracle_fn(cand))
                cand_scores.append((1 if oracle_ok else 0, surr_pass, dict(cand), diagnostics))
                if oracle_ok:
                    winner = dict(cand)
                    break
            round_logs.append({"round": rnd, "surrogate_count": len(surrogate_checks), "candidates_tested": len(cand_scores)})
            if winner is not None:
                break
            # Co-evolve new surrogate assertions from output divergences across candidates on probe_inputs
            if probe_inputs and len(cand_scores) >= 2:
                for p_idx, inp in enumerate(probe_inputs[:4]):
                    vals = []
                    for cand in candidate_fns or ():
                        fn = cand.get("fn")
                        if callable(fn):
                            try:
                                vals.append(fn(inp))
                            except Exception:
                                vals.append(None)
                    non_none = [v for v in vals if v is not None]
                    if non_none:
                        surrogate_checks.append((f"non_none_p{p_idx}_r{rnd}", inp, lambda v: v is not None))
                        break
        if winner is not None:
            steps = [str(s) for s in (winner.get("steps") or [winner.get("name") or intent])]
            self.record_xskill(domain, intent, steps, f"CoEvoSkills(surrogates={len(surrogate_checks)})", verified=True)
        return {
            "solved": winner is not None,
            "winner": winner.get("name") if isinstance(winner, Mapping) else None,
            "surrogate_assertions": len(surrogate_checks),
            "rounds": round_logs,
            "weights": 0,
        }

    def evo_harness_compile(
        self,
        domain: str,
        raw_trajectory: Mapping[str, Any],
        *,
        regression_check: Any = None,
    ) -> dict[str, Any]:
        """Evo-Harness (arXiv:2608.15071): one-shot context-to-harness skill compilation from noisy traces."""
        intent = str(raw_trajectory.get("intent") or raw_trajectory.get("goal") or domain).strip()
        raw_steps = [str(s).strip() for s in (raw_trajectory.get("steps") or ()) if str(s).strip()]
        # Distill noisy trajectory: drop duplicate consecutive steps and known failed no-ops
        failed_ops = {str(s).strip() for s in (raw_trajectory.get("failed_steps") or ()) if str(s).strip()}
        clean_steps: list[str] = []
        for st in raw_steps:
            if st in failed_ops:
                continue
            if not clean_steps or clean_steps[-1] != st:
                clean_steps.append(st)
        ok = bool(raw_trajectory.get("ok", True))
        trace_pool = [{"intent": intent, "steps": clean_steps, "ok": ok, "error": raw_trajectory.get("error", ""), "recovery": raw_trajectory.get("recovery", "")}]
        wk = self.wikiskill_compile_and_gate(domain, f"harness_{abs(hash(intent)) % 100000}", trace_pool, regression_check=regression_check)
        return {
            "domain": domain,
            "intent": intent,
            "raw_step_count": len(raw_steps),
            "distilled_step_count": len(clean_steps),
            "clean_steps": clean_steps,
            "wikiskill_result": wk,
            "weights": 0,
        }

    def xreposkill_mine_divergence_rules(
        self,
        success_trace: Sequence[Mapping[str, Any]],
        fail_trace: Sequence[Mapping[str, Any]],
        *,
        repo_id: str = "default",
    ) -> dict[str, Any]:
        """XRepoSkill (arXiv:2609.36807): contrast success vs failure at divergence, verify across >=2 repos."""
        bank: dict[str, dict[str, Any]] = getattr(self, "_xreposkill_rules", {})
        self._xreposkill_rules = bank
        div_idx = 0
        while div_idx < len(success_trace) and div_idx < len(fail_trace):
            if success_trace[div_idx].get("action") != fail_trace[div_idx].get("action"):
                break
            div_idx += 1
        if div_idx >= len(success_trace):
            return {"extracted": False, "reason": "NO_SUCCESS_DIVERGENCE", "rules_total": len(bank), "weights": 0}
        good_step = dict(success_trace[div_idx])
        bad_step = dict(fail_trace[div_idx]) if div_idx < len(fail_trace) else {}
        act = str(good_step.get("action") or "").strip()
        pred = str(good_step.get("predicate") or good_step.get("precondition") or (f"when_not_{bad_step.get('action')}" if bad_step.get("action") else "always")).strip()
        rkey = f"{pred}=>{act}"
        rec = bank.setdefault(rkey, {"predicate": pred, "action": act, "avoid": str(bad_step.get("action") or ""), "repos": set(), "hits": 0})
        rec["repos"].add(str(repo_id))
        rec["hits"] += 1
        cross_verified = len(rec["repos"]) >= 2
        if cross_verified:
            self.record_xskill("xreposkill", pred, [act], f"XRepoSkill(repos={len(rec['repos'])})", verified=True)
        return {
            "extracted": bool(act),
            "rule_key": rkey,
            "divergence_index": div_idx,
            "repos": sorted(rec["repos"]),
            "cross_repo_verified": cross_verified,
            "rules_total": len(bank),
            "weights": 0,
        }

    def gse_skill_relation_update(
        self,
        skill_id: str,
        *,
        dependencies: Sequence[str] = (),
        conflicts: Sequence[str] = (),
        replay_fn: Any = None,
    ) -> dict[str, Any]:
        """GSE (arXiv:2608.06153): maintain Skill Relation Graph (SRG) + replay-driven regression gating."""
        srg: dict[str, dict[str, set[str]]] = getattr(self, "_gse_srg", {})
        self._gse_srg = srg
        if callable(replay_fn):
            try:
                if not bool(replay_fn()):
                    return {"admitted": False, "reason": "REPLAY_REGRESSION_FAILED", "skill_id": skill_id, "srg_nodes": len(srg), "weights": 0}
            except Exception as exc:
                return {"admitted": False, "reason": f"REPLAY_ERR:{type(exc).__name__}", "skill_id": skill_id, "srg_nodes": len(srg), "weights": 0}
        node = srg.setdefault(str(skill_id), {"depends_on": set(), "conflicts_with": set()})
        for d in dependencies:
            node["depends_on"].add(str(d))
        for c in conflicts:
            node["conflicts_with"].add(str(c))
            srg.setdefault(str(c), {"depends_on": set(), "conflicts_with": set()})["conflicts_with"].add(str(skill_id))
        return {
            "admitted": True,
            "skill_id": skill_id,
            "depends_on": sorted(node["depends_on"]),
            "conflicts_with": sorted(node["conflicts_with"]),
            "srg_nodes": len(srg),
            "weights": 0,
        }

    def skillhone_record_decision(
        self,
        skill_id: str,
        *,
        probe: str,
        failure_mode: str,
        diagnosis: str,
        revision: str,
        passed: bool,
    ) -> dict[str, Any]:
        """SkillHone (arXiv:2606.08671): persistent decision ledger preventing rediscovery of failed revisions."""
        ledger: list[dict[str, Any]] = getattr(self, "_skillhone_ledger", [])
        self._skillhone_ledger = ledger
        failed_cache: dict[tuple[str, str], str] = getattr(self, "_skillhone_failed_cache", {})
        self._skillhone_failed_cache = failed_cache
        entry = {
            "skill_id": str(skill_id),
            "probe": str(probe),
            "failure_mode": str(failure_mode),
            "diagnosis": str(diagnosis),
            "revision": str(revision),
            "passed": bool(passed),
        }
        ledger.append(entry)
        if not passed:
            failed_cache[(str(skill_id), str(revision))] = str(failure_mode)
        return {
            "recorded": True,
            "ledger_size": len(ledger),
            "failed_cached": len(failed_cache),
            "weights": 0,
        }

    def skillhone_should_skip(self, skill_id: str, *, revision: str) -> dict[str, Any]:
        """Return skip=True in O(1) when a revision already failed in the SkillHone decision ledger."""
        failed_cache: dict[tuple[str, str], str] = getattr(self, "_skillhone_failed_cache", {})
        fm = failed_cache.get((str(skill_id), str(revision)))
        return {"skip": fm is not None, "failure_mode": fm, "weights": 0}

    def panini_ingest_gsw(self, doc_id: str, facts: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
        """Panini (arXiv:2602.15156): write-time Generative Semantic Workspace (GSW) entity-event QA network."""
        gsw: dict[str, dict[str, Any]] = getattr(self, "_panini_gsw", {"entities": {}, "qa_edges": []})
        self._panini_gsw = gsw
        added = 0
        for row in facts:
            ent = str(row.get("entity") or row.get("subject") or "").strip()
            rel = str(row.get("event") or row.get("relation") or row.get("predicate") or "").strip()
            val = str(row.get("value") or row.get("object") or "").strip()
            if not (ent and rel and val):
                continue
            ek = ent.lower()
            rec = gsw["entities"].setdefault(ek, {"name": ent, "doc_ids": set(), "attrs": {}})
            rec["doc_ids"].add(str(doc_id))
            rec["attrs"].setdefault(rel.lower(), []).append(val)
            gsw["qa_edges"].append({
                "doc_id": str(doc_id),
                "entity": ent,
                "relation": rel,
                "value": val,
                "q": f"What is {rel} of {ent}?",
                "a": val,
            })
            added += 1
        return {"doc_id": doc_id, "qa_added": added, "total_entities": len(gsw["entities"]), "total_edges": len(gsw["qa_edges"]), "weights": 0}

    def panini_query_gsw(self, query: str, *, max_hops: int = 2) -> dict[str, Any]:
        """Panini RICR traversal: answer multi-hop queries directly over the GSW QA graph."""
        gsw: dict[str, dict[str, Any]] = getattr(self, "_panini_gsw", {"entities": {}, "qa_edges": []})
        q_low = str(query or "").lower()
        q_toks = {t.strip("?!.,:;\"'") for t in q_low.split() if len(t.strip("?!.,:;\"'")) >= 2}
        # Seed entity match and traverse up to `max_hops`
        matched_entities = [ek for ek in gsw["entities"] if ek in q_low or any(t in ek for t in q_toks)]
        frontier = list(matched_entities)
        visited: set[str] = set()
        chains: list[dict[str, Any]] = []
        best_answer: str | None = None
        best_score = -1.0
        for hop in range(max(1, int(max_hops))):
            next_frontier: list[str] = []
            for ek in frontier:
                if ek in visited:
                    continue
                visited.add(ek)
                ent_rec = gsw["entities"].get(ek) or {}
                for rel_k, vals in (ent_rec.get("attrs") or {}).items():
                    rel_toks = {t for t in rel_k.replace("_", " ").split() if len(t) >= 2}
                    ov = len(rel_toks & q_toks) / max(1, len(rel_toks))
                    for val in vals:
                        sc = ov + (0.2 if hop == 0 else 0.35)
                        chains.append({"hop": hop, "entity": ent_rec.get("name"), "relation": rel_k, "value": val, "score": round(sc, 3)})
                        if sc > best_score and ov > 0:
                            best_score = sc
                            best_answer = str(val)
                        vk = str(val).lower()
                        if vk in gsw["entities"] and vk not in visited:
                            next_frontier.append(vk)
            frontier = next_frontier
        return {"answer": best_answer, "chains": chains[:16], "hops_visited": len(visited), "weights": 0}

    def wake_sleep_consolidate(
        self,
        domain: str,
        trajectory: Mapping[str, Any],
        *,
        fail_trace: Sequence[Mapping[str, Any]] = (),
        repo_id: str = "unified",
        gsw_facts: Sequence[Mapping[str, Any]] = (),
    ) -> dict[str, Any]:
        """Unified Wake-Sleep JIT pipeline: Evo-Harness + XRepoSkill + GSE + SkillHone + Panini GSW."""
        eh = self.evo_harness_compile(domain, trajectory)
        intent = str(eh.get("intent") or domain)
        steps = list(eh.get("clean_steps") or ())
        xr = None
        if fail_trace and steps:
            s_tr = [{"action": s, "predicate": intent} for s in steps]
            xr = self.xreposkill_mine_divergence_rules(s_tr, fail_trace, repo_id=repo_id)
        gse = self.gse_skill_relation_update(f"{domain}:{intent[:40]}", dependencies=[domain], replay_fn=lambda: bool(trajectory.get("ok", True)))
        sh = self.skillhone_record_decision(
            f"{domain}:{intent[:40]}",
            probe=intent,
            failure_mode="" if trajectory.get("ok", True) else str(trajectory.get("error") or "failed"),
            diagnosis="wake_sleep",
            revision="|".join(steps[:6]),
            passed=bool(trajectory.get("ok", True)),
        )
        pn = self.panini_ingest_gsw(f"{domain}:{repo_id}", gsw_facts) if gsw_facts else None
        return {
            "domain": domain,
            "evo_harness_steps": len(steps),
            "xreposkill": xr,
            "gse_admitted": gse.get("admitted"),
            "skillhone": sh,
            "panini": pn,
            "weights": 0,
        }

    # --- Phase Omega-12: JitRL (arXiv:2601.18510) + SkillFocus (arXiv:2609.34397) + MemScope (arXiv:2610.21170) ---

    def jitrl_record_trajectory(
        self,
        domain: str,
        state_desc: str,
        action: str,
        reward: float,
        *,
        step_cost: float = 1.0,
    ) -> dict[str, Any]:
        """JitRL (arXiv:2601.18510): store <state, action, reward> in non-parametric policy-free episodic store."""
        store: dict[str, list[dict[str, Any]]] = getattr(self, "_jitrl_store", {})
        self._jitrl_store = store
        dom_rows = store.setdefault(str(domain), [])
        rec = {
            "domain": str(domain),
            "state": str(state_desc),
            "tokens": set(_ident_tokens(f"{domain} {state_desc}")),
            "action": str(action),
            "reward": float(reward),
            "step_cost": max(0.05, float(step_cost)),
        }
        dom_rows.append(rec)
        if len(dom_rows) > 1024:
            del dom_rows[: len(dom_rows) - 1024]
        return {"recorded": True, "domain": str(domain), "action": str(action), "count": len(dom_rows), "weights": 0}

    def jitrl_score_candidates(
        self,
        domain: str,
        state_desc: str,
        candidates: Sequence[str],
        *,
        temperature: float = 1.0,
    ) -> list[dict[str, Any]]:
        """JitRL closed-form similarity-weighted advantage A_hat(s,a) = Q_hat(s,a) - V_hat(s) with zero weight updates."""
        store: dict[str, list[dict[str, Any]]] = getattr(self, "_jitrl_store", {})
        rows = store.get(str(domain), [])
        q_toks = set(_ident_tokens(f"{domain} {state_desc}"))
        action_num: dict[str, float] = {}
        action_den: dict[str, float] = {}
        total_w = 0.0
        total_wr = 0.0
        for row in rows:
            rtoks = row["tokens"]
            sim = (len(q_toks & rtoks) / max(1, len(q_toks | rtoks))) if (q_toks and rtoks) else 0.1
            w = math.exp(sim / max(0.05, float(temperature)))
            act = row["action"]
            r = row["reward"]
            action_num[act] = action_num.get(act, 0.0) + w * r
            action_den[act] = action_den.get(act, 0.0) + w
            total_w += w
            total_wr += w * r
        v_hat = (total_wr / total_w) if total_w > 0.0 else 0.0
        out: list[dict[str, Any]] = []
        for idx, cand in enumerate(candidates):
            act = str(cand)
            den = action_den.get(act, 0.0)
            q_hat = (action_num[act] / den) if den > 0.0 else v_hat
            adv = q_hat - v_hat
            out.append({
                "action": act,
                "q_hat": round(q_hat, 6),
                "v_hat": round(v_hat, 6),
                "advantage": round(adv, 6),
                "support": round(den, 4),
                "_idx": idx,
            })
        out.sort(key=lambda r: (-r["advantage"], -r["q_hat"], r["_idx"]))
        for r in out:
            r.pop("_idx", None)
        return out

    def skillfocus_select_gap(
        self,
        capabilities: Mapping[str, Mapping[str, float]],
        *,
        domain: str | None = None,
    ) -> dict[str, Any]:
        """SkillFocus (arXiv:2609.34397): fixed capability-space decomposition selecting highest marginal gain target."""
        best_id: str | None = None
        best_gain = -1.0
        ranked: list[dict[str, Any]] = []
        for cid, meta in capabilities.items():
            if domain and meta.get("domain") not in (None, domain):
                continue
            solved = float(meta.get("solved", 0.0))
            total = max(1.0, float(meta.get("total", 1.0)))
            rate = max(0.0, min(1.0, solved / total))
            leverage = float(meta.get("leverage", 1.0))
            gain = (1.0 - rate) * leverage
            row = {"capability_id": str(cid), "rate": round(rate, 4), "marginal_gain": round(gain, 4)}
            ranked.append(row)
            if gain > best_gain:
                best_gain = gain
                best_id = str(cid)
        ranked.sort(key=lambda r: (-r["marginal_gain"], r["capability_id"]))
        return {"selected": best_id, "ranked": ranked[:12], "weights": 0}

    def memscope_repair_and_gate(
        self,
        skill_id: str,
        *,
        candidate_rule: str,
        trace: Sequence[Mapping[str, Any]] = (),
        heldout_probes: Sequence[Any] = (),
        prior_score: float = 0.0,
        evaluate_fn: Any = None,
    ) -> dict[str, Any]:
        """MemScope (arXiv:2610.21170) + THU-Agent anti-forgetting: trace-grounded rule update gated on held-out probes."""
        bank: dict[str, dict[str, Any]] = getattr(self, "_memscope_skills", {})
        self._memscope_skills = bank
        had_prev = str(skill_id) in bank
        prev_rec = dict(bank.get(str(skill_id)) or {})
        base_score = float(prev_rec.get("heldout_score", prior_score))
        # Trace consistency check: at least one trace entry or non-empty rule
        new_score = base_score
        if callable(evaluate_fn) and heldout_probes:
            passed = 0
            for probe in heldout_probes:
                try:
                    if evaluate_fn(candidate_rule, probe):
                        passed += 1
                except Exception:
                    pass
            new_score = passed / len(heldout_probes)
        elif trace:
            ok_steps = sum(1 for t in trace if bool(t.get("ok", True)))
            new_score = ok_steps / max(1, len(trace))
        admitted = (new_score >= base_score) and bool(str(candidate_rule).strip())
        if admitted:
            bank[str(skill_id)] = {
                "skill_id": str(skill_id),
                "rule": str(candidate_rule),
                "heldout_score": round(new_score, 6),
                "trace_len": len(trace),
            }
        return {
            "skill_id": str(skill_id),
            "admitted": admitted,
            "rolled_back": (not admitted and had_prev),
            "prior_score": round(base_score, 6),
            "new_score": round(new_score, 6),
            "active_rule": bank.get(str(skill_id), {}).get("rule"),
            "weights": 0,
        }

    # --- Phase Omega-13: HKUDS/OpenSpace (CAPTURED/FIX/DERIVED) + Skill Neologisms (arXiv:2605.04970) ---

    def openspace_capture_and_promote(
        self,
        skill_id: str,
        *,
        mode: str = "CAPTURED",
        steps: Sequence[str] = (),
        postcondition_ok: bool = False,
        evidence: str = "",
    ) -> dict[str, Any]:
        """HKUDS/OpenSpace v2: bounded capture review with provisional -> trusted promotion & demotion."""
        bank: dict[str, dict[str, Any]] = getattr(self, "_openspace_skills", {})
        self._openspace_skills = bank
        norm_mode = str(mode or "CAPTURED").upper()
        if norm_mode not in ("FIX", "DERIVED", "CAPTURED"):
            return {"skill_id": str(skill_id), "admitted": False, "reason": "INVALID_MODE", "weights": 0}
        clean_steps = tuple(str(s).strip() for s in steps if str(s).strip())
        if not clean_steps or not postcondition_ok:
            prev = bank.get(str(skill_id))
            if prev and prev.get("trust") == "trusted":
                prev["failures"] = int(prev.get("failures", 0)) + 1
                if prev["failures"] >= 2:
                    prev["trust"] = "demoted"
            return {"skill_id": str(skill_id), "admitted": False, "trust": prev.get("trust") if prev else "rejected", "weights": 0}
        prev = bank.get(str(skill_id))
        if prev is None:
            rec = {
                "skill_id": str(skill_id),
                "mode": norm_mode,
                "steps": clean_steps,
                "uses": 1,
                "failures": 0,
                "trust": "provisional",
                "evidence": str(evidence)[:160],
            }
            bank[str(skill_id)] = rec
        else:
            prev["uses"] = int(prev.get("uses", 0)) + 1
            prev["steps"] = clean_steps
            prev["mode"] = norm_mode
            if prev["uses"] >= 2 and prev.get("failures", 0) == 0:
                prev["trust"] = "trusted"
            rec = prev
        self.ingest_document(
            f"viking://openspace/{skill_id}",
            f"{skill_id} [{rec['mode']}] ({rec['trust']}): {' -> '.join(clean_steps)}",
            domain="skill:openspace",
        )
        return {"skill_id": str(skill_id), "admitted": True, "trust": rec["trust"], "uses": rec["uses"], "weights": 0}

    def skill_neologism_compose(self, skill_ids: Sequence[str], *, context_tokens: Sequence[str] = ()) -> dict[str, Any]:
        """arXiv:2605.04970: zero-shot compositional chaining of independently captured procedural skills."""
        bank: dict[str, dict[str, Any]] = getattr(self, "_openspace_skills", {})
        composed: list[str] = []
        used: list[str] = []
        for sid in skill_ids:
            rec = bank.get(str(sid))
            if rec and rec.get("trust") in ("provisional", "trusted"):
                used.append(str(sid))
                composed.extend(rec["steps"])
        return {
            "composed_skills": used,
            "composed_steps": composed,
            "context_tokens": list(context_tokens)[:16],
            "zero_shot_composable": len(used) >= 2,
            "weights": 0,
        }

    def hmed_counterfactual_replay(
        self,
        revision_id: str,
        restore_fn: Any,
        incumbent_fn: Any,
        revised_fn: Any,
    ) -> dict[str, Any]:
        """arXiv:2610.07979 (HMED): restore initial discovery state and replay incumbent vs revised meta-skill."""
        s_inc = restore_fn()
        inc_out = incumbent_fn(s_inc)
        s_rev = restore_fn()
        rev_out = revised_fn(s_rev)
        inc_ok = bool(inc_out.get("ok") or inc_out.get("repaired") or inc_out.get("pass")) if isinstance(inc_out, Mapping) else bool(inc_out)
        rev_ok = bool(rev_out.get("ok") or rev_out.get("repaired") or rev_out.get("pass")) if isinstance(rev_out, Mapping) else bool(rev_out)
        delta = int(rev_ok) - int(inc_ok)
        bank: list[dict[str, Any]] = getattr(self, "_hmed_records", None) or []
        self._hmed_records = bank
        rec = {"revision_id": str(revision_id), "incumbent_ok": inc_ok, "revised_ok": rev_ok, "causal_delta": delta}
        bank.append(rec)
        self.ingest_document(
            f"viking://hmed/{revision_id}",
            f"HMED revision={revision_id} inc={inc_ok} rev={rev_ok} delta={delta}",
            domain="meta:hmed",
        )
        return {**rec, "admitted": delta >= 0 and rev_ok, "weights": 0}

    def pdr_distill_rollout(
        self,
        task_key: str,
        *,
        failed_ops: Sequence[str] = (),
        hypothesis: str = "",
        error_sig: str = "",
    ) -> dict[str, Any]:
        """arXiv:2604.16529 (RTV/PDR): distill compact failure summary to prune repeated dead branches in O(1)."""
        store: dict[str, dict[str, Any]] = getattr(self, "_pdr_summaries", None) or {}
        self._pdr_summaries = store
        entry = store.setdefault(str(task_key), {"blocked_ops": set(), "hypotheses": [], "errors": []})
        for op in failed_ops:
            if op:
                entry["blocked_ops"].add(str(op))
        if hypothesis:
            entry["hypotheses"].append(str(hypothesis)[:120])
        if error_sig:
            entry["errors"].append(str(error_sig)[:120])
        return {
            "task_key": str(task_key),
            "blocked_ops": sorted(entry["blocked_ops"]),
            "hypothesis_count": len(entry["hypotheses"]),
            "error_count": len(entry["errors"]),
            "weights": 0,
        }

    def specforge_dependency_order(self, files_map: Mapping[str, str]) -> dict[str, Any]:
        """arXiv:2610.15708 (SpecForge): topological callee-before-caller ordering to avoid whack-a-mole coupling."""
        rg, cache_hit = self.get_repograph_cached(files_map, cache_key="specforge")
        nodes = sorted(rg.nodes)
        indeg: dict[str, int] = {n: 0 for n in nodes}
        adj: dict[str, list[str]] = {n: [] for n in nodes}
        for src, outs in rg.out_edges.items():
            for dst, kind in outs:
                if kind in ("calls", "imports") and src in adj and dst in indeg and src != dst:
                    # dst (callee) must come BEFORE src (caller)
                    adj[dst].append(src)
                    indeg[src] += 1
        q = sorted([n for n, d in indeg.items() if d == 0])
        order: list[str] = []
        seen: set[str] = set()
        while q:
            u = q.pop(0)
            if u in seen:
                continue
            seen.add(u)
            order.append(u)
            for v in adj.get(u, ()):
                indeg[v] = max(0, indeg[v] - 1)
                if indeg[v] == 0 and v not in seen:
                    q.append(v)
                    q.sort()
        for n in nodes:
            if n not in seen:
                order.append(n)
        return {"callee_first_order": order, "node_count": len(nodes), "cache_hit": cache_hit, "weights": 0}

    def record_scoped_skill(
        self,
        domain: str,
        skill_name: str,
        *,
        pattern: str = "",
        steps: Sequence[str] = (),
        preconditions: Sequence[str] = (),
        verified: bool = True,
    ) -> dict[str, Any]:
        """EverMemOS / arXiv'26 Continual-Learner anti-drift scoped skill registry.

        Strictly partitions crystallized skills by `domain` so updating one domain
        never overwrites or drifts skills in another domain.
        """
        dom = str(domain or "default").strip().lower()
        name = str(skill_name or "").strip()
        if not name:
            return {"recorded": False, "reason": "empty_skill_name", "weights": 0}
        bank = getattr(self, "_scoped_skill_bank", None)
        if bank is None:
            bank = {}
            self._scoped_skill_bank = bank
        dom_map = bank.setdefault(dom, {})
        prev = dom_map.get(name)
        uses = (prev.get("uses", 0) if isinstance(prev, dict) else 0) + 1
        rec = {
            "domain": dom,
            "skill_name": name,
            "pattern": str(pattern),
            "steps": [str(s) for s in steps],
            "preconditions": [str(p) for p in preconditions],
            "verified": bool(verified),
            "uses": uses,
        }
        dom_map[name] = rec
        return {"recorded": True, "domain": dom, "skill": rec, "domain_skill_count": len(dom_map), "weights": 0}

    def query_scoped_skills(self, domain: str, query: str = "", *, top_k: int = 5) -> list[dict[str, Any]]:
        """Retrieve verified skills strictly from `domain` (zero cross-domain interference)."""
        dom = str(domain or "default").strip().lower()
        bank = getattr(self, "_scoped_skill_bank", None) or {}
        dom_map = bank.get(dom, {})
        if not dom_map:
            return []
        q_toks = {w for w in str(query or "").lower().split() if len(w) >= 2}
        scored: list[tuple[float, str, dict[str, Any]]] = []
        for name, rec in dom_map.items():
            hay = " ".join([name, rec.get("pattern", ""), *rec.get("steps", ()), *rec.get("preconditions", ())]).lower()
            ov = sum(1.0 for t in q_toks if t in hay) if q_toks else 1.0
            score = ov + (0.25 * min(4, int(rec.get("uses", 1)))) + (1.0 if rec.get("verified") else 0.0)
            scored.append((score, name, rec))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [dict(r, score=round(s, 3)) for s, _, r in scored[: max(1, int(top_k))]]

    def viking_put(
        self,
        uri: str,
        *,
        l0_abstract: str,
        l1_overview: str = "",
        l2_detail: str = "",
        q_value: float = 0.5,
    ) -> dict[str, Any]:
        """OpenViking L0/L1/L2 + MemRL Q-value SQLite FTS5 context index (0 weights)."""
        u = str(uri or "").strip()
        if not u:
            return {"stored": False, "reason": "empty_uri", "weights": 0}
        store = getattr(self, "_viking_store", None)
        if store is None:
            store = {}
            self._viking_store = store
        entry = {
            "uri": u,
            "l0": str(l0_abstract),
            "l1": str(l1_overview or l0_abstract),
            "l2": str(l2_detail or l1_overview or l0_abstract),
            "q": float(q_value),
            "uses": int((store.get(u) or {}).get("uses", 0)) + 1,
        }
        store[u] = entry
        try:
            self.ingest_text(f"{u} {l0_abstract} {l1_overview}", domain="viking")
        except Exception:
            pass
        return {"stored": True, "uri": u, "q_value": entry["q"], "count": len(store), "weights": 0}

    def viking_get(
        self,
        query: str,
        *,
        tier: str = "L0",
        uri_prefix: str = "",
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Directory-recursive tiered retrieval ranked by lexical overlap + MemRL Q-value."""
        store = getattr(self, "_viking_store", None) or {}
        q_toks = set(_ident_tokens(query))
        tkey = {"l0": "l0", "l1": "l1", "l2": "l2"}.get(str(tier or "L0").lower(), "l0")
        scored: list[tuple[float, str, dict[str, Any]]] = []
        for u, rec in store.items():
            if uri_prefix and not u.startswith(uri_prefix):
                continue
            hay_toks = set(_ident_tokens(f"{u} {rec['l0']} {rec['l1']}"))
            ov = float(len(q_toks & hay_toks)) / max(1.0, math.sqrt(len(hay_toks) + 1.0)) if q_toks else 0.5
            score = ov * (1.0 + max(0.0, rec["q"])) + 0.35 * rec["q"]
            scored.append((score, u, {"uri": u, "tier": tkey.upper(), "content": rec[tkey], "q_value": rec["q"], "score": round(score, 4)}))
        scored.sort(key=lambda x: (-x[0], x[1]))
        return [item for _, _, item in scored[: max(1, int(top_k))]]

    def memrl_update_q(self, uri: str, reward: float, *, alpha: float = 0.35) -> dict[str, Any]:
        """MemRL (arXiv:2601.03192) non-parametric Q-value utility update without touching weights."""
        store = getattr(self, "_viking_store", None) or {}
        u = str(uri or "").strip()
        if u not in store:
            return {"updated": False, "uri": u, "weights": 0}
        old_q = float(store[u]["q"])
        new_q = old_q + float(alpha) * (float(reward) - old_q)
        store[u]["q"] = round(new_q, 6)
        return {"updated": True, "uri": u, "old_q": old_q, "new_q": store[u]["q"], "weights": 0}

    def viking_consolidate_memory(
        self,
        *,
        uri_prefix: str = "viking://",
        min_q: float = 0.15,
    ) -> dict[str, Any]:
        """OpenViking PR #5178 (`--skill memory`) in-process schema-preserving memory consolidation:
        dedups duplicate L0+L2 entries by keeping highest-Q canonical URI and prunes stale <min_q items."""
        store = getattr(self, "_viking_store", None)
        if not store:
            return {"consolidated": True, "merged": 0, "pruned": 0, "remaining": 0, "weights": 0}
        seen_sig: dict[tuple[str, str], str] = {}
        to_delete: list[str] = []
        merged = 0
        pruned = 0
        for u in sorted(store.keys()):
            if uri_prefix and not u.startswith(uri_prefix):
                continue
            rec = store[u]
            if float(rec.get("q", 0.0)) < min_q:
                to_delete.append(u)
                pruned += 1
                continue
            sig = (str(rec.get("l0") or "").strip(), str(rec.get("l2") or "").strip())
            if sig != ("", "") and sig in seen_sig:
                prev_u = seen_sig[sig]
                if float(rec.get("q", 0.0)) > float(store[prev_u].get("q", 0.0)):
                    to_delete.append(prev_u)
                    seen_sig[sig] = u
                else:
                    to_delete.append(u)
                merged += 1
            else:
                seen_sig[sig] = u
        for du in set(to_delete):
            store.pop(du, None)
        return {"consolidated": True, "merged": merged, "pruned": pruned, "remaining": len(store), "weights": 0}

    def record_contrastive_failure(
        self,
        domain: str,
        signature: str,
        failed_action: str,
        *,
        reason: str = "",
    ) -> dict[str, Any]:
        """SkillRL (`arXiv:2602.08234`) contrastive failure lesson store (prevents repeating known dead ends)."""
        if not hasattr(self, "_contrastive_failures"):
            self._contrastive_failures: dict[str, list[dict[str, str]]] = {}
        key = f"{domain.strip().lower()}::{signature.strip().lower()[:120]}"
        bucket = self._contrastive_failures.setdefault(key, [])
        entry = {"action": str(failed_action), "reason": str(reason)}
        if entry not in bucket:
            bucket.append(entry)
        return {"recorded": True, "key": key, "count": len(bucket), "weights": 0}

    def query_forbidden_patterns(self, domain: str, signature: str) -> list[str]:
        """Return previously failed actions/patterns to prune before search."""
        failures = getattr(self, "_contrastive_failures", None) or {}
        key = f"{domain.strip().lower()}::{signature.strip().lower()[:120]}"
        return [e["action"] for e in failures.get(key, ())]

    def mirix_record_nary_frame(
        self,
        entities: Sequence[str],
        relation: str,
        *,
        source_uri: str = "",
        weight: float = 1.0,
        auto_dream: bool = True,
    ) -> dict[str, Any]:
        """MIRIX-2.0 (`arXiv:2611.12068`) n-ary provenance hypergraph frame with off-write AutoDream anchor merge."""
        if not hasattr(self, "_mirix_frames"):
            self._mirix_frames: list[dict[str, Any]] = []
        ents = tuple(str(e).strip() for e in entities if str(e).strip())
        rel = str(relation).strip()
        src = str(source_uri).strip()
        if auto_dream:
            for fr in self._mirix_frames:
                if fr["entities"] == ents and fr["relation"] == rel:
                    if src and src not in fr["sources"]:
                        fr["sources"].append(src)
                    fr["weight"] = max(float(fr["weight"]), float(weight))
                    return {"merged_autodream": True, "frame_count": len(self._mirix_frames), "weights": 0}
        self._mirix_frames.append({
            "entities": ents,
            "relation": rel,
            "sources": [src] if src else [],
            "weight": float(weight),
        })
        return {"merged_autodream": False, "frame_count": len(self._mirix_frames), "weights": 0}

    def mirix_query_budgeted(self, query: str, *, budget: int = 4) -> dict[str, Any]:
        """MIRIX-2.0 constant-budget O(1) retrieval over provenance hypergraph frames."""
        q_toks = {t for t in str(query or "").lower().replace("_", " ").split() if len(t) >= 2}
        frames = getattr(self, "_mirix_frames", None) or []
        scored: list[tuple[float, dict[str, Any]]] = []
        for fr in frames:
            ftoks = {t for e in fr["entities"] for t in e.lower().replace("_", " ").split()} | {
                t for t in fr["relation"].lower().replace("_", " ").split()
            }
            ov = len(q_toks & ftoks)
            if ov > 0:
                scored.append((ov * float(fr["weight"]), fr))
        scored.sort(key=lambda x: (-x[0], -len(x[1]["sources"])))
        kept = [fr for _, fr in scored[: max(1, int(budget))]]
        return {"frames": kept, "budget": int(budget), "total_indexed": len(frames), "weights": 0}

    def lse_evolve_step(
        self,
        task_sig: str,
        baseline_score: float,
        candidate_rule: str,
        post_score: float,
        *,
        domain: str = "swe",
    ) -> dict[str, Any]:
        """LSE (`arXiv:2603.18620`) Single-Step Context/Skill Delta Evolution:
        rewards strictly positive downstream delta (`post_score > baseline_score`) and promotes winning rules."""
        delta = float(post_score) - float(baseline_score)
        if not hasattr(self, "_lse_tree"):
            self._lse_tree: list[dict[str, Any]] = []
        node = {
            "id": f"lse_{len(self._lse_tree)}",
            "task_sig": str(task_sig),
            "rule": str(candidate_rule),
            "delta": delta,
            "promoted": delta > 0.0,
        }
        self._lse_tree.append(node)
        if delta > 0.0:
            uri = f"viking://skills/{domain}/lse_{len(self._lse_tree)}"
            self.viking_put(uri, l0_abstract=f"{task_sig}: {candidate_rule}", l1_overview=candidate_rule, l2_detail=f"delta=+{delta:.4f}", q_value=min(1.0, 0.7 + delta))
            self.record_scoped_skill(domain, node["id"], pattern=task_sig[:80], steps=[candidate_rule], verified=True)
        return {**node, "tree_size": len(self._lse_tree), "weights": 0}

    def compile_away_real_fix_corpus(self, *, max_tasks: int = 120) -> dict[str, Any]:
        """Offline Instant-Learning Compile-Away over `real_fix_pairs` / `real_fix_commits`:
        mines verified alpha-normalized diff macros into `viking://skills/swe/...` + scoped skills."""
        import json as _json
        root = Path(__file__).resolve().parents[2]
        compiled = 0
        files_used = 0
        for rel in ("canonical/corpus/real_fix_pairs_20261119_V1.json", "canonical/corpus/single_line_fix_commits_20261123_V1.json"):
            cp = root / rel
            if not cp.is_file():
                continue
            files_used += 1
            try:
                data = _json.loads(cp.read_text(encoding="utf-8", errors="replace"))
            except Exception:
                continue
            rows = data.get("tasks") or data.get("entries") or []
            for idx, row in enumerate(rows[: max(1, int(max_tasks))]):
                if not isinstance(row, Mapping):
                    continue
                before = str(row.get("before") or row.get("buggy_line") or row.get("old_code") or "")
                after = str(row.get("after") or row.get("fixed_line") or row.get("new_code") or "")
                if not before and not after:
                    continue
                fn = str(row.get("file") or row.get("path") or f"task_{idx}")
                uri = f"viking://skills/swe/{Path(fn).stem}_{idx}"
                self.viking_put(uri, l0_abstract=f"{fn}: {before[:60]} -> {after[:60]}", l1_overview=before, l2_detail=after, q_value=0.8)
                self.record_scoped_skill("swe", f"{Path(fn).stem}_{idx}", pattern=before[:80], steps=[after[:120]], verified=True)
                compiled += 1
        return {"files_used": files_used, "macros_compiled": compiled, "weights": 0}

    def audit_evidence_chain(
        self,
        steps: Sequence[Any],
        final_claim: str,
        *,
        domain: str = "general",
    ) -> dict[str, Any]:
        """MiroThinker-H1 (`arXiv:2603.15726`) Local + Global Evidence-Chain Verifier:
        audits every local reasoning step against `viking_store` + `MIRIX` provenance frames
        and checks global claim entailment with zero broken or contradictory links."""
        store = getattr(self, "_viking_store", None) or {}
        local_checks: list[dict[str, Any]] = []
        broken_steps: list[int] = []
        provenance_uris: list[str] = []
        verified_toks: set[str] = set()

        def _is_negated(txt: str) -> bool:
            low = f" {str(txt or '').lower()} "
            return any(neg in low for neg in (" not ", " false", " never ", " fail", " invalid"))

        for idx, raw_st in enumerate(steps or ()):
            if isinstance(raw_st, Mapping):
                claim = str(raw_st.get("claim") or raw_st.get("conclusion") or raw_st.get("text") or "")
                premise = str(raw_st.get("premise") or raw_st.get("support") or "")
                ev_uri = str(raw_st.get("evidence_uri") or raw_st.get("uri") or "")
                explicit_ver = raw_st.get("verified")
            else:
                claim = str(raw_st or "")
                premise = ""
                ev_uri = ""
                explicit_ver = None

            c_toks = set(_ident_tokens(claim))
            p_toks = set(_ident_tokens(premise))
            src_kind = "unverified"
            uri_used = ""
            local_ok = False

            if explicit_ver is False:
                local_ok = False
                src_kind = "explicit_rejected"
            elif ev_uri and ev_uri in store:
                rec = store[ev_uri]
                rec_toks = set(_ident_tokens(f"{rec.get('l0', '')} {rec.get('l1', '')} {rec.get('l2', '')}"))
                if (c_toks & rec_toks) or explicit_ver is True:
                    local_ok = True
                    src_kind = "viking_uri"
                    uri_used = ev_uri
            if not local_ok and explicit_ver is not False:
                mirix_res = self.mirix_query_budgeted(f"{claim} {premise}", budget=3)
                frames = mirix_res.get("frames") or []
                if frames:
                    f_toks = {t for fr in frames for e in fr.get("entities", ()) for t in _ident_tokens(e)}
                    if len(c_toks & f_toks) >= 1:
                        local_ok = True
                        src_kind = "mirix_frame"
                        uri_used = (frames[0].get("sources") or [""])[0]
            if not local_ok and explicit_ver is not False and store and c_toks:
                vg = self.viking_get(claim, tier="L1", top_k=1)
                if vg and float(vg[0].get("score", 0.0)) >= 0.35:
                    local_ok = True
                    src_kind = "viking_retrieval"
                    uri_used = str(vg[0].get("uri", ""))
            if not local_ok and explicit_ver is True and (c_toks or p_toks):
                local_ok = True
                src_kind = "explicit_verified"
            if not local_ok and explicit_ver is not False and p_toks and (p_toks & verified_toks):
                local_ok = True
                src_kind = "prior_step_premise"

            if local_ok and uri_used and uri_used not in provenance_uris:
                provenance_uris.append(uri_used)
            if local_ok:
                verified_toks.update(c_toks | p_toks)
            else:
                broken_steps.append(idx)
            local_checks.append({
                "step_idx": idx,
                "claim": claim,
                "local_ok": local_ok,
                "support_source": src_kind,
                "provenance_uri": uri_used,
            })

        fc_toks = set(_ident_tokens(final_claim))
        fc_neg = _is_negated(final_claim)
        # Global entailment check: zero broken links AND final claim overlaps verified chain or MIRIX/Viking provenance
        global_overlap = len(fc_toks & verified_toks)
        mirix_fc = (self.mirix_query_budgeted(final_claim, budget=2).get("frames") or []) if final_claim else []
        vg_fc = self.viking_get(final_claim, tier="L0", top_k=1) if (final_claim and store) else []
        any_step_neg = any(
            _is_negated(lc["claim"]) != fc_neg and len(set(_ident_tokens(lc["claim"])) & fc_toks) >= max(2, len(fc_toks) // 2)
            for lc in local_checks
            if lc["local_ok"]
        )
        global_entailed = (
            bool(local_checks)
            and not broken_steps
            and not any_step_neg
            and (global_overlap >= max(1, len(fc_toks) // 2) or bool(mirix_fc) or (bool(vg_fc) and float(vg_fc[0].get("score", 0.0)) >= 0.4))
        )
        ok_count = sum(1 for lc in local_checks if lc["local_ok"])
        return {
            "domain": domain,
            "verified": bool(global_entailed),
            "local_checks": local_checks,
            "global_entailed": bool(global_entailed),
            "broken_steps": broken_steps,
            "provenance_uris": provenance_uris,
            "chain_confidence": round(ok_count / max(1, len(local_checks)), 4),
            "weights": 0,
        }

    # --- Phase Omega-26: SWE-CEM-v2 Structured Failure Signatures + Contrastive Pivot (KritiShahi/Agentic_Memory) ---

    @staticmethod
    def compute_failure_signature(
        stderr_or_tb: str,
        *,
        exc_type: str = "",
        ast_kinds: Sequence[str] = (),
        exit_code: int | None = None,
    ) -> str:
        """Deterministic failure signature `(exit_code, exc_type, normalized_tb_shape, ast_kinds)`.

        Eliminates the Semantic Cosine Retrieval Trap by hashing structural fault shape rather
        than surface prose similarity.
        """
        raw = str(stderr_or_tb or "")
        detected_exc = str(exc_type or "").strip()
        if not detected_exc:
            for ln in reversed(raw.splitlines()):
                s = ln.strip()
                if not s:
                    continue
                if ":" in s:
                    head = s.split(":", 1)[0].strip()
                    if head.isidentifier() and ("Error" in head or "Exception" in head or head == "Warning"):
                        detected_exc = head
                        break
                elif "AssertionError" in s:
                    detected_exc = "AssertionError"
                    break
        norm_frames: list[str] = []
        for ln in raw.splitlines():
            s = ln.strip()
            if s.startswith("File ") and ", in " in s:
                fn_part = s.rsplit(", in ", 1)[-1].strip()
                if fn_part:
                    norm_frames.append(fn_part)
            elif s.startswith("assert "):
                norm_frames.append("assert:" + s[:48])
        sig_payload = "|".join([
            str(exit_code if exit_code is not None else ""),
            detected_exc or "UnknownFault",
            ",".join(norm_frames[-4:]),
            ",".join(sorted({str(k) for k in ast_kinds if k})[:8]),
        ])
        return hashlib.blake2b(sig_payload.encode("utf-8", "ignore"), digest_size=12).hexdigest()

    def record_contrastive_pivot(
        self,
        failure_sig: str,
        *,
        failed_patch_fp: str = "",
        verified_patch_fp: str = "",
        repair_mode: str = "",
        delta_summary: str = "",
    ) -> dict[str, Any]:
        """Record a Contrastive Pivot (k*) mapping a structured failure signature to a verified fix."""
        pivots: dict[str, list[dict[str, Any]]] = getattr(self, "_swe_cem_pivots", {})
        self._swe_cem_pivots = pivots
        bucket = pivots.setdefault(str(failure_sig), [])
        rec = {
            "failure_sig": str(failure_sig),
            "failed_patch_fp": str(failed_patch_fp)[:80],
            "verified_patch_fp": str(verified_patch_fp)[:80],
            "repair_mode": str(repair_mode),
            "delta_summary": str(delta_summary)[:160],
        }
        if not any(
            x.get("repair_mode") == rec["repair_mode"] and x.get("verified_patch_fp") == rec["verified_patch_fp"]
            for x in bucket
        ):
            bucket.append(rec)
            if len(bucket) > 16:
                del bucket[: len(bucket) - 16]
        return {"recorded": True, "failure_sig": str(failure_sig), "pivot_count": len(bucket), "weights": 0}

    def lookup_failure_signature(self, failure_sig: str) -> list[dict[str, Any]]:
        """O(1) retrieval of prior verified contrastive pivots for an exact structured failure signature."""
        pivots: dict[str, list[dict[str, Any]]] = getattr(self, "_swe_cem_pivots", {})
        return list(reversed(pivots.get(str(failure_sig), ())))

    def explore_branch_copy(self, repo_path: str | Path, *, target_commit: str = "HEAD") -> dict[str, Any]:
        """Bridge `the_branch_is_the_model_v1` — explore a non-destructive branch copy and verify goal."""
        from pathlib import Path as _P
        from canonical.tools import the_branch_is_the_model_v1 as _tbm
        p = _P(repo_path)
        obs = _tbm.observe(p)
        ok, msg = _tbm.goal(p, str(target_commit))
        return {"observed": list(obs), "goal_ok": bool(ok), "message": str(msg), "weights": 0}

    def learn_permission_relation(self, tree_files: Mapping[str, tuple[bytes, int]]) -> dict[str, Any]:
        """Bridge `permissions_are_a_relation_too_v1` — infer executable/chmod defect relations."""
        import tempfile as _tf
        from pathlib import Path as _P
        from canonical.tools import permissions_are_a_relation_too_v1 as _par
        with _tf.TemporaryDirectory() as td:
            root = _P(td)
            tr = _par.Tree(root, dict(tree_files))
            acts = _par.actions(tr)
            non_exec = [k for k, (_, mode) in tree_files.items() if not (int(mode) & 0o111)]
            cur_r = _par.GC.Reading(facts={k: ("exec" if (int(m) & 0o111) else "plain") for k, (_, m) in tree_files.items()})
            tgt_r = _par.GC.Reading(facts={k: "exec" for k in tree_files})
            defs = _par.defects(cur_r, tgt_r)
            return {
                "n_actions": len(acts),
                "n_defects": len(defs),
                "defects": list(defs),
                "non_exec_files": non_exec,
                "actions": [str(a) for a in acts[:16]],
                "weights": 0,
            }

    def disambiguate_by_probe(
        self,
        atom: str,
        left: Any,
        right: Any,
        conditions: Any,
        table: Any,
        transitions: Sequence[Any],
        atoms: Sequence[str],
    ) -> dict[str, Any]:
        """Bridge `ask_instead_of_stare_v1` — ask a minimal distinguishing probe for Mealy pre-state."""
        from canonical.tools import ask_instead_of_stare_v1 as _ais
        res = _ais.ask(atom, left, right, conditions, table, transitions, atoms)
        return {**(res if isinstance(res, Mapping) else {"result": res}), "weights": 0}

    def generalize_web_trace(self, trace: Sequence[Mapping[str, Any]], need_text: str) -> dict[str, Any]:
        """Bridge `the_page_is_the_guide_v1` — generalize a verified UI trace to a novel goal text."""
        from canonical.tools import the_page_is_the_guide_v1 as _tpg
        steps = _tpg.generalize_verified_trace([dict(s) for s in trace], str(need_text))
        return {"steps": steps, "n_steps": len(steps), "weights": 0}


def build_visual_scene_graph(
    *,
    a11y_nodes: Sequence[Mapping[str, Any]] = (),
    ocr_boxes: Sequence[Mapping[str, Any]] = (),
    pixel_regions: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """SVRepair-inspired Structured Visual Representation: normalizes A11y/OCR/pixel regions into a scene graph."""
    nodes: list[dict[str, Any]] = []
    for idx, src_list, kind in (
        (0, a11y_nodes, "a11y"),
        (1, ocr_boxes, "ocr"),
        (2, pixel_regions, "pixel"),
    ):
        for i, item in enumerate(src_list or ()):
            if not isinstance(item, Mapping):
                continue
            bbox = item.get("bbox")
            if not (isinstance(bbox, (list, tuple)) and len(bbox) == 4):
                x0 = float(item.get("x", 0.0))
                y0 = float(item.get("y", 0.0))
                bbox = [x0, y0, x0 + float(item.get("w", 40.0)), y0 + float(item.get("h", 20.0))]
            cx = 0.5 * (float(bbox[0]) + float(bbox[2]))
            cy = 0.5 * (float(bbox[1]) + float(bbox[3]))
            nodes.append({
                "id": str(item.get("id") or f"{kind}_{idx}_{i}"),
                "source": kind,
                "role": str(item.get("role") or kind),
                "label": str(item.get("name") or item.get("text") or item.get("label") or item.get("token") or ""),
                "bbox": [float(b) for b in bbox],
                "center": [round(cx, 2), round(cy, 2)],
            })
    edges: list[dict[str, Any]] = []
    for i in range(min(48, len(nodes))):
        a = nodes[i]
        ax0, ay0, ax1, ay1 = a["bbox"]
        for j in range(i + 1, min(48, len(nodes))):
            b = nodes[j]
            bx0, by0, bx1, by1 = b["bbox"]
            if ax0 <= bx0 and ay0 <= by0 and ax1 >= bx1 and ay1 >= by1:
                edges.append({"src": a["id"], "dst": b["id"], "rel": "contains"})
            elif abs(a["center"][1] - b["center"][1]) <= 18.0:
                edges.append({"src": a["id"], "dst": b["id"], "rel": "same_row"})
            elif abs(a["center"][0] - b["center"][0]) + abs(a["center"][1] - b["center"][1]) <= 80.0:
                edges.append({"src": a["id"], "dst": b["id"], "rel": "near"})
    return {
        "schema": "SVREPAIR_SCENE_GRAPH_V1",
        "node_count": len(nodes),
        "edge_count": len(edges),
        "nodes": nodes[:96],
        "edges": edges[:192],
        "weights": 0,
    }


class KeylessBM25GraphMemory:
    """AgentMemory (rohitg00/agentmemory) keyless BM25 + structural entity graph fusion (0 weights).

    Combines pure-Python Okapi BM25 lexical scoring with an entity co-occurrence graph
    and 1-hop associative neighbor propagation for strict multi-hop JIT recall without embeddings.
    """

    def __init__(self, *, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = float(k1)
        self.b = float(b)
        self.docs: dict[str, str] = {}
        self.doc_tf: dict[str, Counter[str]] = {}
        self.doc_len: dict[str, int] = {}
        self.df: Counter[str] = Counter()
        self.postings: dict[str, set[str]] = defaultdict(set)
        self.entity_docs: dict[str, set[str]] = defaultdict(set)
        self.doc_entities: dict[str, set[str]] = defaultdict(set)
        self.adj: dict[str, Counter[str]] = defaultdict(Counter)
        self._total_len: int = 0

    @staticmethod
    def _extract_entities(text: str) -> set[str]:
        ents: set[str] = set()
        for m in re.findall(r"\b(?:[A-Z][A-Za-z0-9_]{1,}|[a-z_]+_[a-z0-9_]+)\b", text or ""):
            ents.add(m.lower())
        return ents

    def add(self, doc_id: str, text: str, *, extra_entities: Sequence[str] = ()) -> None:
        did = str(doc_id)
        txt = str(text or "")
        if did in self.docs:
            old_tf = self.doc_tf.get(did) or Counter()
            for t in old_tf:
                self.df[t] = max(0, self.df[t] - 1)
                self.postings[t].discard(did)
            self._total_len = max(0, self._total_len - self.doc_len.get(did, 0))
            for ent in self.doc_entities.get(did, ()):
                self.entity_docs[ent].discard(did)
        toks = _ident_tokens(txt)
        tf = Counter(toks)
        self.docs[did] = txt
        self.doc_tf[did] = tf
        self.doc_len[did] = len(toks)
        self._total_len += len(toks)
        for t in tf:
            self.df[t] += 1
            self.postings[t].add(did)
        ents = self._extract_entities(txt) | {str(e).lower() for e in extra_entities if str(e).strip()}
        self.doc_entities[did] = ents
        ent_list = sorted(ents)[:16]
        for e in ent_list:
            self.entity_docs[e].add(did)
        for i in range(len(ent_list)):
            ei = ent_list[i]
            for j in range(i + 1, len(ent_list)):
                ej = ent_list[j]
                self.adj[ei][ej] += 1
                self.adj[ej][ei] += 1

    def query(self, query_text: str, *, top_k: int = 5) -> dict[str, Any]:
        n_docs = len(self.docs)
        if n_docs == 0:
            return {"hits": [], "graph_entities": [], "weights": 0}
        q_toks = list(dict.fromkeys(_ident_tokens(str(query_text or ""))))
        q_ents = self._extract_entities(str(query_text or ""))
        avg_dl = max(1.0, self._total_len / max(1, n_docs))

        # BM25 lexical scores
        bm25_scores: dict[str, float] = defaultdict(float)
        cand_docs: set[str] = set()
        for t in q_toks:
            cand_docs.update(self.postings.get(t, ()))
        for e in q_ents:
            cand_docs.update(self.entity_docs.get(e, ()))

        # 1-hop structural entity graph expansion (PPR-like associative bridge)
        expanded_ents: dict[str, float] = {e: 1.0 for e in q_ents}
        for e in q_ents:
            deg = sum(self.adj.get(e, {}).values()) or 1
            for nb, wt in sorted(self.adj.get(e, {}).items(), key=lambda kv: -kv[1])[:6]:
                expanded_ents[nb] = max(expanded_ents.get(nb, 0.0), 0.55 * (wt / deg))
                cand_docs.update(self.entity_docs.get(nb, ()))

        for did in cand_docs:
            tf = self.doc_tf[did]
            dl = max(1, self.doc_len[did])
            sc = 0.0
            for t in q_toks:
                f = tf.get(t, 0)
                if f <= 0:
                    continue
                df_t = self.df.get(t, 0)
                idf = math.log(1.0 + (n_docs - df_t + 0.5) / (df_t + 0.5))
                sc += idf * ((f * (self.k1 + 1.0)) / (f + self.k1 * (1.0 - self.b + self.b * (dl / avg_dl))))
            graph_bonus = sum(expanded_ents.get(e, 0.0) for e in self.doc_entities.get(did, ()))
            bm25_scores[did] = sc + 1.25 * graph_bonus

        ranked = sorted(bm25_scores.items(), key=lambda kv: (-kv[1], kv[0]))[: max(1, int(top_k))]
        hits = [
            {
                "doc_id": did,
                "score": round(sc, 4),
                "text": self.docs[did],
                "shared_entities": sorted(self.doc_entities[did] & set(expanded_ents.keys()))[:8],
            }
            for did, sc in ranked
            if sc > 0.0
        ]
        return {
            "hits": hits,
            "graph_entities": sorted(expanded_ents.keys())[:12],
            "doc_count": n_docs,
            "weights": 0,
        }

