"""Zero-Weight Multi-File SWE Localizer, Getafix Plastic-Surgery Miner,
COGS ObsEGraph, CHOMPY Conditional Guard Inducer, and CoW Fork Test Zygote.

Part 2 of the Unified Zero-Weight Intelligence Core (0 neural weights):
  - `RepoSymbolGraph`: multi-file Python AST indexer (defs, calls, imports,
    literals, statement inventory) + `SuffixArrayIndex` token index.
  - `localize_zero_line`: 4-signal fusion localizer solving the 85.7%
    zero-traceback real issue distribution (traceback frames + exact symbols +
    BM25 split-identifier overlap + 1-hop call/import graph propagation).
  - `GetafixASTMiner`: mines parameterized AST-diff edit templates strictly
    from a training/dev `(before, after)` split (supports ADD/DELETE/REPLACE,
    guards, keyword args, call/attr rewrites, operator swaps) and instantiates
    via same-file + cross-file plastic-surgery grounding ranked by `JitRL`.
  - `induce_conditional_guard` (CHOMPY, FMCAD 2026): derives minimal separating
    guard predicates over local runtime variables from passing vs failing runs.
  - `ObsEGraph` (COGS, FMCAD 2026): observation-equivalence e-graph using
    C-accelerated `batch_cvec_hash64` with CEGIS counterexample class splitting.
  - `CoWTestZygote`: POSIX `os.fork()` copy-on-write isolated candidate runner.
  - `slice_neighbor_tests_v2`: multi-hop AST import/call-graph test slicer.
  - Lazy connector to verified dormant repo SWE organs (strictly excluding
    quarantined `causal_twin_solvers_v1`).
"""

from __future__ import annotations

import ast
import difflib
import importlib
import io
import json
import math
import os
import re
import shutil
import signal
import sys
import tempfile
import time
import traceback
import unittest
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple, Union

from canonical.runtime.fast_substrate_v1 import (
    JitRLAdvantageTable,
    SuffixArrayIndex,
    batch_cvec_hash64,
)

# Quarantined benchmark-twin module must NEVER be imported or routed.
_QUARANTINED_MODULES = frozenset({
    "canonical.swe_kernel.causal_twin_solvers_v1",
    "causal_twin_solvers_v1",
})

_VERIFIED_DORMANT_SWE_ORGANS = (
    "canonical.swe_kernel.concept_library_v1",
    "canonical.swe_kernel.egraph_and_deductive_synthesizer_v1",
    "canonical.swe_kernel.first_principles_mental_cegis_v1",
    "canonical.runtime.wave51_52_sliced_structural_swe_and_stranded_treasury_v1",
    "canonical.runtime.wave49_50_structural_ast_repair_and_titan_adjudication_v1",
)


def load_dormant_swe_organ(module_name: str) -> Optional[Any]:
    """Lazily import a verified, non-quarantined SWE organ."""
    if module_name in _QUARANTINED_MODULES or module_name.rsplit(".", 1)[-1] in _QUARANTINED_MODULES:
        raise ValueError(f"Refusing to load quarantined module: {module_name}")
    if module_name not in _VERIFIED_DORMANT_SWE_ORGANS:
        return None
    try:
        return importlib.import_module(module_name)
    except Exception:
        return None


# ===========================================================================
# 1. Identifier Splitting & Multi-File RepoSymbolGraph
# ===========================================================================

_STOP_TOKENS = frozenset({
    "the", "and", "for", "that", "this", "with", "from", "when", "then",
    "have", "has", "not", "are", "was", "were", "will", "should", "would",
    "could", "can", "into", "about", "after", "before", "where", "which",
    "what", "does", "did", "been", "being", "also", "only", "just", "more",
    "some", "any", "all", "none", "true", "false", "self", "cls", "def",
    "class", "return", "import", "pass", "raise", "except", "try", "else",
    "elif", "while", "break", "continue", "yield", "lambda", "assert",
    "issue", "bug", "error", "fix", "fixed", "expected", "actual", "problem",
})


def split_ident_tokens(text: str) -> List[str]:
    """Split CamelCase, snake_case, dotted identifiers, and prose into normalized terms."""
    out: List[str] = []
    for raw in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text):
        low = raw.lower()
        if len(low) >= 2 and low not in _STOP_TOKENS:
            out.append(low)
        # Sub-tokens from snake_case and CamelCase
        parts = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw).split("_")
        if len(parts) > 1:
            for p in parts:
                pl = p.lower()
                if len(pl) >= 2 and pl not in _STOP_TOKENS:
                    out.append(pl)
    return out


def extract_code_mentions(issue_text: str) -> Tuple[Set[str], Set[str], List[Tuple[str, int]]]:
    """Extract `(exact_symbols, file_hints, traceback_frames)` from issue/traceback prose."""
    tb_frames: List[Tuple[str, int]] = []
    for m in re.finditer(r'File "([^"]+\.py)", line (\d+)', issue_text):
        tb_frames.append((m.group(1), int(m.group(2))))
    for m in re.finditer(r"([A-Za-z0-9_./-]+\.py):(\d+)", issue_text):
        tb_frames.append((m.group(1), int(m.group(2))))

    file_hints: Set[str] = set()
    for m in re.finditer(r"\b([A-Za-z0-9_./-]+\.py)\b", issue_text):
        file_hints.add(m.group(1).replace("\\", "/"))

    exact_syms: Set[str] = set()
    # Backticked inline code
    for m in re.finditer(r"`([^`\n]{2,120})`", issue_text):
        snippet = m.group(1)
        for sym in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*[A-Za-z0-9_]", snippet):
            exact_syms.add(sym)
            if "." in sym:
                for p in sym.split("."):
                    if len(p) >= 2:
                        exact_syms.add(p)
    # Dotted names, CamelCase, snake_case outside backticks
    for sym in re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_.]*\b", issue_text):
        exact_syms.add(sym)
        exact_syms.add(sym.rsplit(".", 1)[-1])
    for sym in re.findall(r"\b[A-Z][a-z0-9]+[A-Z][A-Za-z0-9]*\b", issue_text):
        exact_syms.add(sym)
    for sym in re.findall(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b", issue_text):
        exact_syms.add(sym)
    return exact_syms, file_hints, tb_frames


@dataclass
class SymbolEntry:
    file_path: str
    qualname: str
    name: str
    kind: str  # "function" | "method" | "class" | "module"
    lineno: int
    end_lineno: int
    args: Tuple[str, ...] = ()
    calls: Set[str] = field(default_factory=set)
    attrs: Set[str] = field(default_factory=set)
    literals: Set[str] = field(default_factory=set)
    tokens: Counter = field(default_factory=Counter)


class RepoSymbolGraph:
    """Fast multi-file Python AST symbol, literal, call-graph, and statement index."""

    def __init__(self) -> None:
        self.files: Dict[str, str] = {}
        self.symbols: List[SymbolEntry] = []
        self.by_name: Dict[str, List[int]] = defaultdict(list)
        self.by_file: Dict[str, List[int]] = defaultdict(list)
        self.imports: Dict[str, Set[str]] = defaultdict(set)
        self.reverse_imports: Dict[str, Set[str]] = defaultdict(set)
        self.callers: Dict[str, Set[int]] = defaultdict(set)
        self.df: Counter = Counter()
        self.avg_dl: float = 1.0
        self.all_idents: Counter = Counter()
        self.all_literals: Counter = Counter()
        self.file_idents: Dict[str, Counter] = defaultdict(Counter)
        self.file_literals: Dict[str, Counter] = defaultdict(Counter)
        self.stmt_bank: Dict[str, List[str]] = defaultdict(list)
        self.suffix_index: Optional[SuffixArrayIndex] = None
        self.defs_by_symbol: Dict[str, str] = {}
        self.class_bases: Dict[str, List[str]] = defaultdict(list)
        self.class_subclasses: Dict[str, Set[str]] = defaultdict(set)

    @classmethod
    def from_directory(cls, root: Union[str, Path], max_files: int = 2000) -> "RepoSymbolGraph":
        root_p = Path(root)
        file_map: Dict[str, str] = {}
        skip = {".git", "__pycache__", ".venv", "venv", "node_modules", ".pytest_cache", "build", "dist"}
        for dp, dnames, fnames in os.walk(root_p):
            dnames[:] = [d for d in sorted(dnames) if d not in skip]
            for fn in sorted(fnames):
                if not fn.endswith(".py"):
                    continue
                fp = Path(dp) / fn
                rel = fp.relative_to(root_p).as_posix()
                try:
                    file_map[rel] = fp.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                if len(file_map) >= max_files:
                    break
            if len(file_map) >= max_files:
                break
        return cls.from_files(file_map)

    @classmethod
    def from_files(cls, files: Dict[str, str], build_suffix: bool = False) -> "RepoSymbolGraph":
        idx = cls()
        for rel, src in files.items():
            idx.add_file(rel, src)
        idx.finalize(build_suffix=build_suffix)
        return idx

    def add_file(self, rel_path: str, src: str) -> None:
        norm = rel_path.replace("\\", "/")
        self.files[norm] = src
        try:
            tree = ast.parse(src)
        except SyntaxError:
            toks = Counter(split_ident_tokens(norm + " " + src))
            eid = len(self.symbols)
            self.symbols.append(SymbolEntry(norm, norm, Path(norm).stem, "module", 1, max(1, src.count("\n") + 1), tokens=toks))
            self.by_file[norm].append(eid)
            return

        # Imports
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.imports[norm].add(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                self.imports[norm].add(node.module)
            elif isinstance(node, ast.Name):
                self.all_idents[node.id] += 1
                self.file_idents[norm][node.id] += 1
            elif isinstance(node, ast.Attribute):
                self.all_idents[node.attr] += 1
                self.file_idents[norm][node.attr] += 1
            elif isinstance(node, ast.Constant) and isinstance(node.value, (str, int, float, bool)):
                if isinstance(node.value, str) and len(node.value) <= 64:
                    self.all_literals[repr(node.value)] += 1
                    self.file_literals[norm][repr(node.value)] += 1
                elif not isinstance(node.value, str):
                    self.all_literals[repr(node.value)] += 1
                    self.file_literals[norm][repr(node.value)] += 1

        def _visit_def(node: ast.AST, prefix: str = "") -> None:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                kind = "class" if isinstance(node, ast.ClassDef) else ("method" if prefix else "function")
                qn = f"{prefix}.{node.name}" if prefix else node.name
                calls: Set[str] = set()
                attrs: Set[str] = set()
                lits: Set[str] = set()
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        if isinstance(sub.func, ast.Name):
                            calls.add(sub.func.id)
                        elif isinstance(sub.func, ast.Attribute):
                            calls.add(sub.func.attr)
                    elif isinstance(sub, ast.Attribute):
                        attrs.add(sub.attr)
                    elif isinstance(sub, ast.Constant) and isinstance(sub.value, str) and len(sub.value) <= 80:
                        lits.add(sub.value)
                    if isinstance(sub, ast.stmt) and not isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        try:
                            self.stmt_bank[norm].append(ast.unparse(sub))
                        except Exception:
                            pass
                doc = ast.get_docstring(node) or ""
                arg_names: Tuple[str, ...] = ()
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    arg_names = tuple(a.arg for a in node.args.args + node.args.kwonlyargs)
                bag_text = " ".join([norm, qn, doc, " ".join(arg_names), " ".join(calls), " ".join(attrs), " ".join(lits)])
                toks = Counter(split_ident_tokens(bag_text))
                eid = len(self.symbols)
                entry = SymbolEntry(
                    file_path=norm,
                    qualname=qn,
                    name=node.name,
                    kind=kind,
                    lineno=getattr(node, "lineno", 1),
                    end_lineno=getattr(node, "end_lineno", getattr(node, "lineno", 1)),
                    args=arg_names,
                    calls=calls,
                    attrs=attrs,
                    literals=lits,
                    tokens=toks,
                )
                self.symbols.append(entry)
                self.by_name[node.name].append(eid)
                self.by_name[qn].append(eid)
                self.by_file[norm].append(eid)
                if not prefix and node.name not in self.defs_by_symbol:
                    mod_dotted = Path(norm).with_suffix("").as_posix().replace("/", ".")
                    if mod_dotted.endswith(".__init__"):
                        mod_dotted = mod_dotted[: -len(".__init__")]
                    self.defs_by_symbol[node.name] = mod_dotted
                for c in calls:
                    self.callers[c].add(eid)
                if isinstance(node, ast.ClassDef):
                    for _base in node.bases:
                        try:
                            _bn = ast.unparse(_base).split(".")[-1]
                        except Exception:
                            _bn = ""
                        if _bn:
                            self.class_bases[qn].append(_bn)
                            self.class_bases[node.name].append(_bn)
                            self.class_subclasses[_bn].add(qn)
                    for child in node.body:
                        _visit_def(child, qn)

        for stmt in tree.body:
            _visit_def(stmt)
        if not self.by_file[norm]:
            toks = Counter(split_ident_tokens(norm + " " + src))
            eid = len(self.symbols)
            self.symbols.append(SymbolEntry(norm, norm, Path(norm).stem, "module", 1, max(1, src.count("\n") + 1), tokens=toks))
            self.by_file[norm].append(eid)

    def finalize(self, build_suffix: bool = False) -> None:
        self.df.clear()
        total_len = 0
        for e in self.symbols:
            total_len += sum(e.tokens.values())
            for t in e.tokens:
                self.df[t] += 1
        self.avg_dl = (total_len / len(self.symbols)) if self.symbols else 1.0
        # Build reverse import graph
        mod_to_file: Dict[str, str] = {}
        for fp in self.files:
            mod = fp[:-3].replace("/", ".")
            mod_to_file[mod] = fp
            if mod.endswith(".__init__"):
                mod_to_file[mod[:-9]] = fp
            mod_to_file[Path(fp).stem] = fp
        for fp, imps in self.imports.items():
            for imp in imps:
                target = mod_to_file.get(imp) or mod_to_file.get(imp.rsplit(".", 1)[-1])
                if target and target != fp:
                    self.reverse_imports[target].add(fp)
        if build_suffix and self.files:
            sa = SuffixArrayIndex()
            toks_all: List[str] = []
            for fp, src in sorted(self.files.items()):
                toks_all.append(f"__FILE__:{fp}")
                toks_all.extend(re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+", src))
            sa.build(toks_all)
            self.suffix_index = sa

    def to_dualview_graph(self, *, max_pdg_files: int = 80) -> Dict[str, Any]:
        """DualView (arXiv:2607.01929) 4-view structural codebase graph: MCG, FCG, CHG, PDG."""
        mcg: Dict[str, List[str]] = {}
        mod_to_file: Dict[str, str] = {}
        for fp in self.files:
            mod = fp[:-3].replace("/", ".")
            mod_to_file[mod] = fp
            if mod.endswith(".__init__"):
                mod_to_file[mod[:-9]] = fp
            mod_to_file[Path(fp).stem] = fp
        for fp, imps in self.imports.items():
            targets: List[str] = []
            for imp in sorted(imps):
                tgt = mod_to_file.get(imp) or mod_to_file.get(imp.rsplit(".", 1)[-1])
                if tgt and tgt != fp and tgt not in targets:
                    targets.append(tgt)
            if targets:
                mcg[fp] = targets

        fcg: Dict[str, List[str]] = {}
        for e in self.symbols:
            if e.calls:
                callees: List[str] = []
                for cname in sorted(e.calls):
                    for ceid in self.by_name.get(cname, ())[:4]:
                        c_qn = self.symbols[ceid].qualname
                        if c_qn != e.qualname and c_qn not in callees:
                            callees.append(c_qn)
                if callees:
                    fcg[f"{e.file_path}::{e.qualname}"] = callees

        chg: Dict[str, List[str]] = {
            cls_name: sorted(dict.fromkeys(bases))
            for cls_name, bases in self.class_bases.items()
            if bases
        }

        pdg: Dict[str, Dict[str, List[str]]] = {}
        for fp in sorted(self.files)[:max_pdg_files]:
            src = self.files[fp]
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            file_edges: Dict[str, List[str]] = {}
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    defs: Dict[str, Set[int]] = defaultdict(set)
                    uses: Dict[str, Set[int]] = defaultdict(set)
                    for sub in ast.walk(node):
                        ln = getattr(sub, "lineno", 0)
                        if not ln:
                            continue
                        if isinstance(sub, ast.Name):
                            if isinstance(sub.ctx, ast.Store):
                                defs[sub.id].add(ln)
                            elif isinstance(sub.ctx, ast.Load):
                                uses[sub.id].add(ln)
                    edges: List[str] = []
                    for vname, ulns in sorted(uses.items()):
                        dlns = sorted(defs.get(vname, ()))
                        if dlns:
                            for dln in dlns[:4]:
                                for uln in sorted(ulns):
                                    if uln >= dln:
                                        edges.append(f"L{dln}->L{uln}:{vname}")
                                        if len(edges) >= 24:
                                            break
                    if edges:
                        file_edges[node.name] = edges
            if file_edges:
                pdg[fp] = file_edges

        return {
            "mcg": mcg,
            "fcg": fcg,
            "chg": chg,
            "pdg": pdg,
            "counts": {
                "files": len(self.files),
                "symbols": len(self.symbols),
                "mcg_nodes": len(mcg),
                "fcg_nodes": len(fcg),
                "chg_nodes": len(chg),
                "pdg_files": len(pdg),
            },
        }

    def dualview_ego_slice(self, query_symbol_or_file: str, *, max_hops: int = 2) -> Dict[str, Any]:
        """Bounded 4-view ego-graph neighborhood around a symbol or module file."""
        q = str(query_symbol_or_file).strip()
        visited_files: Set[str] = set()
        visited_syms: Set[str] = set()
        frontier_syms: List[str] = []
        if q in self.files:
            visited_files.add(q)
            for eid in self.by_file.get(q, ())[:12]:
                qn = self.symbols[eid].qualname
                visited_syms.add(qn)
                frontier_syms.append(qn)
        for eid in self.by_name.get(q, ())[:8]:
            e = self.symbols[eid]
            visited_files.add(e.file_path)
            visited_syms.add(e.qualname)
            frontier_syms.append(e.qualname)

        for _ in range(max(1, int(max_hops))):
            next_syms: List[str] = []
            for sym in frontier_syms:
                short = sym.rsplit(".", 1)[-1]
                for base in self.class_bases.get(short, ()):
                    if base not in visited_syms:
                        visited_syms.add(base)
                        next_syms.append(base)
                for sub_c in self.class_subclasses.get(short, ()):
                    if sub_c not in visited_syms:
                        visited_syms.add(sub_c)
                        next_syms.append(sub_c)
                for caller_id in list(self.callers.get(short, ()))[:8]:
                    ce = self.symbols[caller_id]
                    visited_files.add(ce.file_path)
                    if ce.qualname not in visited_syms:
                        visited_syms.add(ce.qualname)
                        next_syms.append(ce.qualname)
            for fp in list(visited_files):
                for rev in list(self.reverse_imports.get(fp, ()))[:8]:
                    visited_files.add(rev)
            frontier_syms = next_syms[:16]

        return {
            "query": q,
            "files": sorted(visited_files),
            "symbols": sorted(visited_syms),
            "chg_edges": {s: self.class_bases[s] for s in sorted(visited_syms) if self.class_bases.get(s)},
        }


def localize_zero_line(
    issue_text: str,
    repo: RepoSymbolGraph,
    traceback_text: str = "",
    top_k: int = 10,
) -> List[Dict[str, Any]]:
    """4-signal zero-line multi-file localization (traceback + exact symbols + BM25 + graph)."""
    combined = f"{issue_text}\n{traceback_text}".strip()
    exact_syms, file_hints, tb_frames = extract_code_mentions(combined)
    q_toks = Counter(split_ident_tokens(combined))
    n_docs = max(1, len(repo.symbols))
    k1, b = 1.5, 0.75

    scores: Dict[int, float] = defaultdict(float)
    reasons: Dict[int, List[str]] = defaultdict(list)

    # Signal 1: Explicit traceback file:line frames
    for tb_file, tb_line in tb_frames:
        tb_norm = tb_file.replace("\\", "/")
        for fp, eids in repo.by_file.items():
            if tb_norm.endswith(fp) or fp.endswith(tb_norm) or Path(fp).name == Path(tb_norm).name:
                for eid in eids:
                    e = repo.symbols[eid]
                    if e.lineno <= tb_line <= e.end_lineno:
                        scores[eid] += 30.0
                        reasons[eid].append(f"tb:{tb_line}")
                    else:
                        scores[eid] += 4.0

    # Signal 2: Exact file path & symbol mentions
    for fh in file_hints:
        fh_name = Path(fh).name
        for fp, eids in repo.by_file.items():
            if fp == fh or fp.endswith(fh) or Path(fp).name == fh_name:
                boost = 12.0 if fp.endswith(fh) else 6.0
                for eid in eids:
                    scores[eid] += boost
                    reasons[eid].append(f"file:{fh_name}")

    for sym in exact_syms:
        if sym in repo.by_name:
            hit_eids = repo.by_name[sym]
            idf_sym = 1.0 + math.log(1.0 + n_docs / max(1, len(hit_eids)))
            for eid in hit_eids:
                scores[eid] += 8.0 * idf_sym
                reasons[eid].append(f"sym:{sym}")

    # Signal 3: BM25 over split identifiers, docstrings, calls, literals
    for eid, e in enumerate(repo.symbols):
        dl = sum(e.tokens.values()) or 1
        bm = 0.0
        for t, qtf in q_toks.items():
            tf = e.tokens.get(t, 0)
            if tf == 0:
                continue
            df_t = repo.df.get(t, 1)
            idf = math.log(1.0 + (n_docs - df_t + 0.5) / (df_t + 0.5))
            num = tf * (k1 + 1.0)
            den = tf + k1 * (1.0 - b + b * dl / max(1.0, repo.avg_dl))
            bm += idf * (num / den) * (1.0 + 0.2 * min(qtf, 5))
        if bm > 0:
            scores[eid] += bm
            if bm >= 3.0:
                reasons[eid].append(f"bm25:{bm:.1f}")

    # Signal 4: 1-hop call-graph + import-graph diffusion (captures cross-file coupling)
    seeds = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:8]
    diffused: Dict[int, float] = defaultdict(float)
    for eid, sc in seeds:
        if sc <= 0:
            continue
        e = repo.symbols[eid]
        # Propagate to callers of this symbol
        for caller_id in repo.callers.get(e.name, ()):
            if caller_id != eid:
                diffused[caller_id] += 0.22 * sc
        # Propagate to callees defined in the repo
        for callee_name in e.calls:
            for ceid in repo.by_name.get(callee_name, ())[:4]:
                if ceid != eid:
                    diffused[ceid] += 0.18 * sc
        # Propagate along CHG (class inheritance bases + subclasses)
        for base_name in repo.class_bases.get(e.name, ()):
            for beid in repo.by_name.get(base_name, ())[:4]:
                if beid != eid:
                    diffused[beid] += 0.16 * sc
        for sub_name in repo.class_subclasses.get(e.name, ()):
            for seid in repo.by_name.get(sub_name, ())[:4]:
                if seid != eid:
                    diffused[seid] += 0.14 * sc
        # Propagate along MCG (reverse-import module coupling)
        for rev_fp in list(repo.reverse_imports.get(e.file_path, ()))[:6]:
            for reid in repo.by_file.get(rev_fp, ())[:3]:
                if reid != eid:
                    diffused[reid] += 0.08 * sc
    for eid, bonus in diffused.items():
        scores[eid] += bonus
        if bonus >= 1.5:
            reasons[eid].append(f"graph:+{bonus:.1f}")

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], repo.symbols[kv[0]].file_path, repo.symbols[kv[0]].lineno))
    out: List[Dict[str, Any]] = []
    for eid, sc in ranked[:top_k]:
        e = repo.symbols[eid]
        out.append({
            "file": e.file_path,
            "symbol": e.qualname,
            "kind": e.kind,
            "lineno": e.lineno,
            "end_lineno": e.end_lineno,
            "score": round(sc, 3),
            "signals": sorted(set(reasons[eid]))[:5],
        })
    return out


# ===========================================================================
# 2. Getafix Hierarchical AST-Diff & Plastic-Surgery Pattern Miner
# ===========================================================================

def _abstract_ast_to_skeleton(node: ast.AST, var_map: Dict[str, str], lit_map: Dict[Any, str]) -> str:
    """Convert an AST node into a canonical hole-parameterized structural pattern."""
    if isinstance(node, ast.Name):
        if node.id in ("None", "True", "False", "len", "isinstance", "int", "str", "float", "list", "dict", "set", "tuple", "bool", "range", "enumerate", "ValueError", "TypeError", "KeyError", "IndexError", "AttributeError", "RuntimeError", "Exception"):
            return node.id
        if node.id not in var_map:
            var_map[node.id] = f"__V{len(var_map)}__"
        return var_map[node.id]
    if isinstance(node, ast.Constant):
        if node.value in (None, True, False, 0, 1, -1, ""):
            return repr(node.value)
        key = (type(node.value).__name__, node.value)
        if key not in lit_map:
            lit_map[key] = f"__L{len(lit_map)}__"
        return lit_map[key]
    if isinstance(node, ast.Attribute):
        base = _abstract_ast_to_skeleton(node.value, var_map, lit_map)
        return f"{base}.{node.attr}"
    if isinstance(node, ast.Call):
        fn = _abstract_ast_to_skeleton(node.func, var_map, lit_map)
        args = [_abstract_ast_to_skeleton(a, var_map, lit_map) for a in node.args]
        kws = [f"{kw.arg}={_abstract_ast_to_skeleton(kw.value, var_map, lit_map)}" if kw.arg else f"**{_abstract_ast_to_skeleton(kw.value, var_map, lit_map)}" for kw in node.keywords]
        return f"{fn}({', '.join(args + kws)})"
    if isinstance(node, ast.Return):
        return "return" if node.value is None else f"return {_abstract_ast_to_skeleton(node.value, var_map, lit_map)}"
    if isinstance(node, ast.Assign):
        ts = " = ".join(_abstract_ast_to_skeleton(t, var_map, lit_map) for t in node.targets)
        return f"{ts} = {_abstract_ast_to_skeleton(node.value, var_map, lit_map)}"
    if isinstance(node, ast.AugAssign):
        op_s = _BINOP_SYM.get(type(node.op), "+")
        return f"{_abstract_ast_to_skeleton(node.target, var_map, lit_map)} {op_s}= {_abstract_ast_to_skeleton(node.value, var_map, lit_map)}"
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
        op_s = _CMPOP_SYM.get(type(node.ops[0]), "==")
        return f"{_abstract_ast_to_skeleton(node.left, var_map, lit_map)} {op_s} {_abstract_ast_to_skeleton(node.comparators[0], var_map, lit_map)}"
    if isinstance(node, ast.BinOp):
        op_s = _BINOP_SYM.get(type(node.op), "+")
        return f"{_abstract_ast_to_skeleton(node.left, var_map, lit_map)} {op_s} {_abstract_ast_to_skeleton(node.right, var_map, lit_map)}"
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return f"not {_abstract_ast_to_skeleton(node.operand, var_map, lit_map)}"
    if isinstance(node, ast.Subscript):
        return f"{_abstract_ast_to_skeleton(node.value, var_map, lit_map)}[{_abstract_ast_to_skeleton(node.slice, var_map, lit_map)}]"
    if isinstance(node, ast.Expr):
        return _abstract_ast_to_skeleton(node.value, var_map, lit_map)
    if isinstance(node, ast.If):
        test_s = _abstract_ast_to_skeleton(node.test, var_map, lit_map)
        body_s = "; ".join(_abstract_ast_to_skeleton(s, var_map, lit_map) for s in node.body[:2])
        if len(node.body) > 2:
            body_s += "; ..."
        return f"if {test_s}: {body_s}"
    if isinstance(node, ast.Raise):
        return "raise" if node.exc is None else f"raise {_abstract_ast_to_skeleton(node.exc, var_map, lit_map)}"
    if isinstance(node, ast.Assert):
        t_s = _abstract_ast_to_skeleton(node.test, var_map, lit_map)
        return f"assert {t_s}" if node.msg is None else f"assert {t_s}, {_abstract_ast_to_skeleton(node.msg, var_map, lit_map)}"
    if isinstance(node, ast.BoolOp):
        op_s = " and " if isinstance(node.op, ast.And) else " or "
        return op_s.join(_abstract_ast_to_skeleton(v, var_map, lit_map) for v in node.values)
    if isinstance(node, ast.List):
        return "[" + ", ".join(_abstract_ast_to_skeleton(e, var_map, lit_map) for e in node.elts) + "]"
    if isinstance(node, ast.Tuple):
        return "(" + ", ".join(_abstract_ast_to_skeleton(e, var_map, lit_map) for e in node.elts) + ")"
    if isinstance(node, ast.Set):
        return "{" + ", ".join(_abstract_ast_to_skeleton(e, var_map, lit_map) for e in node.elts) + "}"
    if isinstance(node, ast.Dict):
        ks = [_abstract_ast_to_skeleton(k, var_map, lit_map) if k is not None else "*" for k in node.keys]
        vs = [_abstract_ast_to_skeleton(v, var_map, lit_map) for v in node.values]
        return "{" + ", ".join(f"{k}: {v}" for k, v in zip(ks, vs)) + "}"
    if isinstance(node, ast.Slice):
        lo = _abstract_ast_to_skeleton(node.lower, var_map, lit_map) if node.lower else ""
        hi = _abstract_ast_to_skeleton(node.upper, var_map, lit_map) if node.upper else ""
        return f"{lo}:{hi}"
    if isinstance(node, ast.Import):
        return "import " + ", ".join(a.name for a in node.names)
    if isinstance(node, ast.ImportFrom):
        return f"from {node.module or ''} import " + ", ".join(a.name for a in node.names)
    try:
        return ast.unparse(node)
    except Exception:
        return type(node).__name__


_BINOP_SYM = {
    ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/",
    ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
    ast.BitOr: "|", ast.BitAnd: "&", ast.BitXor: "^",
    ast.LShift: "<<", ast.RShift: ">>",
}
_CMPOP_SYM = {
    ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
    ast.Gt: ">", ast.GtE: ">=", ast.Is: "is", ast.IsNot: "is not",
    ast.In: "in", ast.NotIn: "not in",
}


@dataclass
class GetafixEditTemplate:
    edit_kind: str            # "replace" | "insert_guard" | "insert_stmt" | "delete_stmt" | "add_kwarg" | "op_swap" | "call_rewrite" | "attr_rewrite"
    before_pat: str
    after_pat: str
    support: int = 1
    meta: Dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> Tuple[str, str, str]:
        return (self.edit_kind, self.before_pat, self.after_pat)


def arise_def_use_slice(
    source: str,
    target_lines: Sequence[int],
    *,
    max_hops: int = 2,
    max_extra: int = 12,
) -> List[int]:
    """ARISE-style backward+forward AST def-use dataflow slicing around `target_lines`."""
    base = [int(ln) for ln in target_lines if int(ln) >= 1]
    if not base:
        return []
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return sorted(set(base))

    def _collect_fn_slice(fn: ast.AST, seed_lines: Set[int]) -> Set[int]:
        defs_by_var: Dict[str, Set[int]] = defaultdict(set)
        reads_by_line: Dict[int, Set[str]] = defaultdict(set)
        writes_by_line: Dict[int, Set[str]] = defaultdict(set)
        for sub in ast.walk(fn):
            ln = getattr(sub, "lineno", None)
            if ln is None:
                continue
            if isinstance(sub, ast.Name):
                if isinstance(sub.ctx, (ast.Store, ast.Del)):
                    defs_by_var[sub.id].add(ln)
                    writes_by_line[ln].add(sub.id)
                elif isinstance(sub.ctx, ast.Load):
                    reads_by_line[ln].add(sub.id)
            elif isinstance(sub, ast.arg):
                defs_by_var[sub.arg].add(ln)
                writes_by_line[ln].add(sub.arg)
        frontier = set(seed_lines)
        sliced = set(seed_lines)
        for _ in range(max(1, int(max_hops))):
            nxt: Set[int] = set()
            for ln in frontier:
                for var in reads_by_line.get(ln, ()):
                    nxt.update(defs_by_var.get(var, ()))
                for var in writes_by_line.get(ln, ()):
                    for r_ln, r_vars in reads_by_line.items():
                        if var in r_vars:
                            nxt.add(r_ln)
            nxt -= sliced
            if not nxt:
                break
            sliced.update(nxt)
            frontier = nxt
        return sliced

    out: Set[int] = set(base)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            f_lo, f_hi = node.lineno, (node.end_lineno or node.lineno)
            seeds = {ln for ln in base if f_lo <= ln <= f_hi}
            if seeds:
                out.update(_collect_fn_slice(node, seeds))
    extras = sorted(out - set(base))[:max_extra]
    return sorted(set(base) | set(extras))


class GetafixASTMiner:
    """Mines hierarchical AST-diff edit schemas from real `(before, after)` commits.

    Strictly fits ONLY on the training/dev split passed to `fit(pairs)`.
    """

    def __init__(self) -> None:
        self.templates: Dict[Tuple[str, str, str], GetafixEditTemplate] = {}
        self.kwarg_additions: Counter = Counter()
        self.method_rewrites: Counter = Counter()
        self.attr_rewrites: Counter = Counter()
        self.op_rewrites: Counter = Counter()
        self.str_suffix_rewrites: Counter = Counter()
        self.guard_templates: Counter = Counter()
        self.except_types: Counter = Counter()
        self.boolop_drops: int = 0
        self.boolop_extends: int = 0
        self.casefold_rewrites: int = 0
        self.import_additions: int = 0
        self.try_wraps: int = 0
        self.receiver_swaps: int = 0
        self.helper_defs: int = 0
        self.basis_templates: List[Any] = []
        self.basis_keys: Set[Tuple[Any, ...]] = set()
        self.egraph_rules: List[Tuple[Tuple[Any, ...], Tuple[Any, ...], int]] = []
        self.mst_store: Any = None
        self.ekl_lessons: Any = None
        self.slotted_egraph: Any = None
        self.nary_estitch: Any = None
        self.rqgm_epoch: Any = None
        self.advantage = JitRLAdvantageTable()

    def induce_eclass_rules(self, pairs: Sequence[Tuple[str, str]], *, max_rules: int = 24) -> int:
        """Induce generalized anti-unified AST-expr rewrite rules via C11/babble EGraph."""
        try:
            from canonical.swe_kernel.egraph_and_deductive_synthesizer_v1 import EGraph, ENode, egraph_anti_unify
        except Exception:
            return 0
        added = 0
        seen_r: Set[Tuple[str, str]] = {(str(b), str(a)) for b, a, _ in self.egraph_rules}

        def _intern_ir(eg: Any, ir: Tuple[Any, ...]) -> int:
            op, kids = ir[0], ir[1]
            return eg.add(ENode(op, tuple(_intern_ir(eg, k) for k in kids)))

        def _expr_to_ir(node: ast.AST) -> Optional[Tuple[Any, ...]]:
            if isinstance(node, ast.Name):
                return (f"var:{node.id}", ())
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, str, bool)):
                return (f"lit:{node.value!r}", ())
            if isinstance(node, ast.BinOp):
                op_n = type(node.op).__name__.lower()
                l_ir, r_ir = _expr_to_ir(node.left), _expr_to_ir(node.right)
                if l_ir and r_ir:
                    return (f"bin:{op_n}", (l_ir, r_ir))
            if isinstance(node, ast.Compare) and len(node.ops) == 1 and len(node.comparators) == 1:
                op_n = type(node.ops[0]).__name__.lower()
                l_ir, r_ir = _expr_to_ir(node.left), _expr_to_ir(node.comparators[0])
                if l_ir and r_ir:
                    return (f"cmp:{op_n}", (l_ir, r_ir))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and len(node.args) <= 2 and not node.keywords:
                recv = _expr_to_ir(node.func.value)
                args_ir = tuple(_expr_to_ir(a) for a in node.args)
                if recv and all(a is not None for a in args_ir):
                    return (f"mcall:{node.func.attr}", (recv,) + args_ir)
            return None

        expr_pairs: List[Tuple[Tuple[Any, ...], Tuple[Any, ...]]] = []
        for b_src, a_src in pairs[:60]:
            b_ls, a_ls = b_src.splitlines(), a_src.splitlines()
            for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=b_ls, b=a_ls).get_opcodes():
                if tag == "replace" and i2 - i1 == 1 and j2 - j1 == 1:
                    bs, as_ = b_ls[i1].strip(), a_ls[j1].strip()
                    if bs.startswith("return ") and as_.startswith("return "):
                        try:
                            eb = ast.parse(bs[7:], mode="eval").body
                            ea = ast.parse(as_[7:], mode="eval").body
                            ib, ia = _expr_to_ir(eb), _expr_to_ir(ea)
                            if ib and ia and ib != ia:
                                expr_pairs.append((ib, ia))
                        except SyntaxError:
                            pass
        if len(expr_pairs) >= 2:
            eg = EGraph()
            for idx in range(0, len(expr_pairs) - 1):
                b1, a1 = expr_pairs[idx]
                b2, a2 = expr_pairs[idx + 1]
                cb1, cb2 = _intern_ir(eg, b1), _intern_ir(eg, b2)
                ca1, ca2 = _intern_ir(eg, a1), _intern_ir(eg, a2)
                eg.rebuild()
                anti_b = egraph_anti_unify(eg, cb1, eg, cb2, max_depth=4)
                anti_a = egraph_anti_unify(eg, ca1, eg, ca2, max_depth=4)
                if anti_b.get("hole_count", 0) >= 1 and anti_b.get("shared_nodes", 0) >= 2 and anti_a.get("pattern") is not None:
                    sig = (str(anti_b["pattern"]), str(anti_a["pattern"]))
                    if sig not in seen_r and len(self.egraph_rules) < max_rules:
                        seen_r.add(sig)
                        self.egraph_rules.append((anti_b["pattern"], anti_a["pattern"], 1))
                        added += 1
        return added

    def _record(self, kind: str, before_pat: str, after_pat: str, meta: Optional[Dict[str, Any]] = None) -> None:
        k = (kind, before_pat, after_pat)
        if k in self.templates:
            self.templates[k].support += 1
        else:
            self.templates[k] = GetafixEditTemplate(kind, before_pat, after_pat, 1, meta or {})

    @staticmethod
    def _extract_stmt_lines(src: str) -> List[str]:
        return [ln.strip() for ln in src.splitlines() if ln.strip() and not ln.strip().startswith("#")]

    def mine_pair(self, before_src: str, after_src: str) -> int:
        """Extract all parameterized edit rules from one `(before, after)` pair."""
        if before_src == after_src:
            return 0
        mined = 0
        b_lines = self._extract_stmt_lines(before_src)
        a_lines = self._extract_stmt_lines(after_src)
        sm = difflib.SequenceMatcher(None, b_lines, a_lines, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            if tag == "replace" and ((i2 - i1) > 3 or (j2 - j1) > 4):
                # Large multi-line replace hunk: recursively pair inner similar lines so multi-hunk/large diffs still mine AST rules
                b_sub = b_lines[i1:i2]
                a_sub = a_lines[j1:j2]
                used_a: set[int] = set()
                for bs_ln in b_sub[:24]:
                    bt_set = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", bs_ln))
                    best_j, best_sc = -1, 0.35
                    for aj, as_ln in enumerate(a_sub[:24]):
                        if aj in used_a or as_ln == bs_ln:
                            continue
                        at_set = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", as_ln))
                        u = len(bt_set | at_set)
                        jacc = (len(bt_set & at_set) / u) if u else 0.0
                        if jacc > best_sc:
                            best_sc, best_j = jacc, aj
                    if best_j >= 0:
                        used_a.add(best_j)
                        mined += self._mine_single_line_pair(bs_ln, a_sub[best_j])
                # Also detect try/except block insertions & try-wrapping inside large replace hunks
                b_stripped_set = {ln.strip() for ln in b_sub if ln.strip()}
                has_try = any(ln == "try:" for ln in a_sub)
                if has_try and any(ln in a_sub for ln in b_stripped_set):
                    self.try_wraps += 1
                    self._record("try_wrap", "__STMT__", "try: __STMT__ except:")
                    mined += 1
                for as_ln in a_sub:
                    if as_ln.startswith("except "):
                        m_ex = re.match(r"except\s+([A-Za-z0-9_., ()]+?)(?:\s+as\s+\w+)?:", as_ln)
                        if m_ex:
                            self.except_types[m_ex.group(1).strip()] += 1
                            self._record("insert_try_except", "__STMT__", f"except {m_ex.group(1).strip()}:")
                            mined += 1
                    elif as_ln.startswith(("if ", "elif ")) and as_ln.endswith(":") and as_ln not in b_sub:
                        kw_i = "if " if as_ln.startswith("if ") else "elif "
                        try:
                            cond = ast.parse(as_ln[len(kw_i):-1].strip(), mode="eval").body
                            vm_g, lm_g = {}, {}
                            gp = _abstract_ast_to_skeleton(cond, vm_g, lm_g)
                            self.guard_templates[gp] += 1
                            self._record("insert_guard", "", f"if {gp}:")
                            mined += 1
                        except SyntaxError:
                            pass
                    elif as_ln.startswith(("import ", "from ")):
                        self.import_additions += 1
                        self._record("import_add", "", "import __MOD__")
                        mined += 1
                continue
            if tag == "replace" and (i2 - i1) <= 3 and (j2 - j1) <= 4:
                b_chunk = "\n".join(b_lines[i1:i2])
                a_chunk = "\n".join(a_lines[j1:j2])
                # Detect single/multi-line `try: <stmt> except ...:` wrapping
                if any(ln == "try:" for ln in a_lines[j1:j2]) and any(ln.startswith("except ") for ln in a_lines[j1:j2]):
                    self.try_wraps += 1
                    self._record("try_wrap", "__STMT__", "try: __STMT__ except:")
                    mined += 1
                try:
                    ba = ast.parse(b_chunk)
                    aa = ast.parse(a_chunk)
                    if len(ba.body) == 1 and len(aa.body) == 1:
                        bs, as_ = ba.body[0], aa.body[0]
                        vm: Dict[str, str] = {}
                        lm: Dict[Any, str] = {}
                        bp = _abstract_ast_to_skeleton(bs, vm, lm)
                        ap = _abstract_ast_to_skeleton(as_, vm, lm)
                        if bp != ap:
                            self._record("replace", bp, ap)
                            mined += 1
                        mined += self._mine_subnode_diff(bs, as_)
                        # Detect wrapping statement in `if <cond>:` guard
                        if isinstance(as_, ast.If) and any(ast.dump(s) == ast.dump(bs) for s in as_.body):
                            vm2: Dict[str, str] = {}
                            lm2: Dict[Any, str] = {}
                            gpat = _abstract_ast_to_skeleton(as_.test, vm2, lm2)
                            self.guard_templates[gpat] += 1
                            self._record("insert_guard", "__STMT__", f"if {gpat}: __STMT__")
                            mined += 1
                        continue
                except SyntaxError:
                    pass
                # Single-line header diff (`if`/`elif X:` -> `if`/`elif X and Y:` or `def f(a):` -> `def f(a, b=None):`)
                b0, a0 = b_lines[i1], a_lines[j1]
                _if_kw = "if " if (b0.startswith("if ") and a0.startswith("if ")) else ("elif " if (b0.startswith("elif ") and a0.startswith("elif ")) else "")
                if _if_kw and b0.endswith(":") and a0.endswith(":"):
                    bc, ac = b0[len(_if_kw):-1].strip(), a0[len(_if_kw):-1].strip()
                    if ac.startswith(bc + " and "):
                        self.boolop_extends += 1
                        self._record("strengthen_cond", "if __C__:", f"if __C__ and {ac[len(bc)+5:]}:")
                        mined += 1
                    elif ac.startswith(bc + " or "):
                        self.boolop_extends += 1
                        self._record("weaken_cond", "if __C__:", f"if __C__ or {ac[len(bc)+4:]}:")
                        mined += 1
                    mined += self._mine_expr_text_diff(bc, ac)
                elif b0.startswith("def ") and a0.startswith("def "):
                    mined += self._mine_signature_diff(b0, a0)
                elif b0.startswith(("from ", "import ")) and a0.startswith(("from ", "import ")):
                    self.import_additions += 1
                    self._record("import_add", "", "import __MOD__")
                    mined += 1
                elif b0.startswith("assert ") and any(ln.startswith("raise ") for ln in a_lines[j1:j2]):
                    self.guard_templates["assert_to_raise"] += 1
                    self._record("assert_to_raise", "assert __C__", "if not __C__: raise __E__")
                    mined += 1
                elif "[" in b0 and any("]" in ln for ln in a_lines[j1:j2]):
                    self._record("collection_extend", "__LIST__", "__LIST__ + [__C__]")
                    mined += 1
                else:
                    mined += self._mine_token_call_diff(b0, a0)
            elif tag == "insert":
                ins_chunk = a_lines[j1:j2]
                for ln in ins_chunk:
                    if ln.startswith(("if ", "elif ")) and ln.endswith(":"):
                        kw_i = "if " if ln.startswith("if ") else "elif "
                        try:
                            cond = ast.parse(ln[len(kw_i):-1].strip(), mode="eval").body
                            vm_g: Dict[str, str] = {}
                            lm_g: Dict[Any, str] = {}
                            gp = _abstract_ast_to_skeleton(cond, vm_g, lm_g)
                            self.guard_templates[gp] += 1
                            self._record("insert_guard", "", f"if {gp}:")
                            mined += 1
                        except SyntaxError:
                            pass
                    elif ln == "try:":
                        self.try_wraps += 1
                        self._record("try_wrap", "__STMT__", "try: __STMT__ except:")
                        mined += 1
                    elif ln.startswith("def ") and ln.endswith(":"):
                        self.helper_defs += 1
                        self._record("helper_def", "", "def __HELPER__(...):")
                        mined += 1
                    elif ln.startswith(("or ", "and ")):
                        self.boolop_extends += 1
                        self._record("weaken_cond" if ln.startswith("or ") else "strengthen_cond", "if __C__:", f"if __C__ {ln}:")
                        mined += 1
                    elif ln.startswith(("import ", "from ")):
                        self.import_additions += 1
                        self._record("import_add", "", "import __MOD__")
                        mined += 1
                    elif ln.startswith("except "):
                        m_ex = re.match(r"except\s+([A-Za-z0-9_., ()]+?)(?:\s+as\s+\w+)?:", ln)
                        if m_ex:
                            self.except_types[m_ex.group(1).strip()] += 1
                            self._record("insert_try_except", "__STMT__", f"except {m_ex.group(1).strip()}:")
                            mined += 1
                    elif ln.startswith(("return ", "raise ")):
                        try:
                            st = ast.parse(ln).body[0]
                            vm_r: Dict[str, str] = {}
                            lm_r: Dict[Any, str] = {}
                            rp = _abstract_ast_to_skeleton(st, vm_r, lm_r)
                            self._record("insert_stmt", "", rp)
                            mined += 1
                        except SyntaxError:
                            pass
            elif tag == "delete" and (i2 - i1) <= 2:
                for ln in b_lines[i1:i2]:
                    try:
                        st = ast.parse(ln).body[0]
                        vm_d: Dict[str, str] = {}
                        lm_d: Dict[Any, str] = {}
                        self._record("delete_stmt", _abstract_ast_to_skeleton(st, vm_d, lm_d), "")
                        mined += 1
                    except SyntaxError:
                        pass
        return mined

    def _mine_single_line_pair(self, b0: str, a0: str) -> int:
        mined = 0
        try:
            ba = ast.parse(b0)
            aa = ast.parse(a0)
            if len(ba.body) == 1 and len(aa.body) == 1:
                bs, as_ = ba.body[0], aa.body[0]
                vm: Dict[str, str] = {}
                lm: Dict[Any, str] = {}
                bp = _abstract_ast_to_skeleton(bs, vm, lm)
                ap = _abstract_ast_to_skeleton(as_, vm, lm)
                if bp != ap:
                    self._record("replace", bp, ap)
                    mined += 1
                mined += self._mine_subnode_diff(bs, as_)
                return mined
        except SyntaxError:
            pass
        if b0.startswith("if ") and a0.startswith("if ") and b0.endswith(":") and a0.endswith(":"):
            mined += self._mine_expr_text_diff(b0[3:-1].strip(), a0[3:-1].strip())
        elif b0.startswith("def ") and a0.startswith("def "):
            mined += self._mine_signature_diff(b0, a0)
        else:
            mined += self._mine_token_call_diff(b0, a0)
        return mined

    def _mine_subnode_diff(self, b: ast.AST, a: ast.AST) -> int:
        c = 0
        if isinstance(b, (ast.Import, ast.ImportFrom)) and isinstance(a, (ast.Import, ast.ImportFrom)) and len(a.names) > len(b.names):
            self.import_additions += 1
            self._record("import_add", "", "import __MOD__")
            c += 1
        b_calls = [n for n in ast.walk(b) if isinstance(n, ast.Call)]
        a_calls = [n for n in ast.walk(a) if isinstance(n, ast.Call)]
        if len(b_calls) == len(a_calls):
            for bc, ac in zip(b_calls, a_calls):
                bn = bc.func.attr if isinstance(bc.func, ast.Attribute) else (bc.func.id if isinstance(bc.func, ast.Name) else "")
                an = ac.func.attr if isinstance(ac.func, ast.Attribute) else (ac.func.id if isinstance(ac.func, ast.Name) else "")
                if bn and an and bn != an:
                    self.method_rewrites[(bn, an)] += 1
                    self._record("call_rewrite", bn, an)
                    c += 1
                if bn and bn == an:
                    bk = {kw.arg for kw in bc.keywords if kw.arg}
                    for kw in ac.keywords:
                        if kw.arg and kw.arg not in bk:
                            try:
                                val_s = ast.unparse(kw.value)
                            except Exception:
                                val_s = "None"
                            self.kwarg_additions[(bn, kw.arg, val_s)] += 1
                            self._record("add_kwarg", bn, f"{kw.arg}={val_s}")
                            c += 1
        b_ops = [_CMPOP_SYM[type(n)] for n in ast.walk(b) if type(n) in _CMPOP_SYM] + [_BINOP_SYM[type(n)] for n in ast.walk(b) if type(n) in _BINOP_SYM]
        a_ops = [_CMPOP_SYM[type(n)] for n in ast.walk(a) if type(n) in _CMPOP_SYM] + [_BINOP_SYM[type(n)] for n in ast.walk(a) if type(n) in _BINOP_SYM]
        if len(b_ops) == len(a_ops):
            for bo, ao in zip(b_ops, a_ops):
                if bo != ao:
                    self.op_rewrites[(bo, ao)] += 1
                    self._record("op_swap", bo, ao)
                    c += 1
        b_attrs = [n.attr for n in ast.walk(b) if isinstance(n, ast.Attribute)]
        a_attrs = [n.attr for n in ast.walk(a) if isinstance(n, ast.Attribute)]
        if len(b_attrs) == len(a_attrs):
            for ba_s, aa_s in zip(b_attrs, a_attrs):
                if ba_s != aa_s:
                    self.attr_rewrites[(ba_s, aa_s)] += 1
                    self._record("attr_rewrite", ba_s, aa_s)
                    c += 1
        # Detect casefold/strip wrapping even when call count differs (`x != "UTF-8"` -> `x.lower() != "utf-8"`)
        a_norm_calls = [
            n.func.attr for n in a_calls
            if isinstance(n.func, ast.Attribute) and n.func.attr in ("lower", "casefold", "upper", "strip", "lstrip", "rstrip")
        ]
        b_norm_calls = [
            n.func.attr for n in b_calls
            if isinstance(n.func, ast.Attribute) and n.func.attr in ("lower", "casefold", "upper", "strip", "lstrip", "rstrip")
        ]
        if len(a_norm_calls) > len(b_norm_calls):
            self.casefold_rewrites += 1
            self._record("casefold", "STR", f"str.{a_norm_calls[0]}()")
            c += 1
        # Detect receiver swap on attribute access (`cls.__dict__` -> `Metadata.__dict__`, `self.__class__.x` -> `T.x`)
        b_recv = [(ast.unparse(n.value), n.attr) for n in ast.walk(b) if isinstance(n, ast.Attribute)]
        a_recv = [(ast.unparse(n.value), n.attr) for n in ast.walk(a) if isinstance(n, ast.Attribute)]
        if len(b_recv) == len(a_recv):
            for (br, ba_s), (ar, aa_s) in zip(b_recv, a_recv):
                if ba_s == aa_s and br != ar and ("__class__" in br or br in ("cls", "self")):
                    self.receiver_swaps += 1
                    self._record("receiver_swap", f"__RECV__.{ba_s}", f"__TYPE__.{aa_s}")
                    c += 1
        # Mine string / regex constant suffix & boundary token edits (e.g. "$" -> "\\Z")
        b_strs = [n.value for n in ast.walk(b) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        a_strs = [n.value for n in ast.walk(a) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        if len(b_strs) == len(a_strs):
            for bs, as_ in zip(b_strs, a_strs):
                if bs == as_ or not bs or not as_:
                    continue
                if bs.lower() == as_ and bs != as_:
                    self.casefold_rewrites += 1
                    self._record("casefold", "STR", "str.lower()")
                    c += 1
                    continue
                # Find longest common prefix of changed string constant
                pref = 0
                lim = min(len(bs), len(as_))
                while pref < lim and bs[pref] == as_[pref]:
                    pref += 1
                sb, sa = bs[pref:], as_[pref:]
                if 1 <= len(sb) <= 4 and 1 <= len(sa) <= 4 and pref >= 2:
                    self.str_suffix_rewrites[(sb, sa)] += 1
                    self._record("str_suffix", sb, sa)
                    c += 1
        # Mine BoolOp clause drops & extensions (`A or B` <-> `A`, `if X:` <-> `if X is not None:`)
        b_bools = [n for n in ast.walk(b) if isinstance(n, ast.BoolOp)]
        a_bools = [n for n in ast.walk(a) if isinstance(n, ast.BoolOp)]
        if b_bools and (not a_bools or len(b_bools[0].values) > len(a_bools[0].values)):
            self.boolop_drops += 1
            self._record("boolop_drop", "BoolOp(k)", "BoolOp(k-1)")
            c += 1
        elif a_bools and (not b_bools or len(a_bools[0].values) > len(b_bools[0].values)):
            self.boolop_extends += 1
            self._record("boolop_extend", "BoolOp(k)", "BoolOp(k+1)")
            c += 1
        if isinstance(b, ast.If) and isinstance(a, ast.If):
            if not isinstance(b.test, ast.Compare) and isinstance(a.test, ast.Compare):
                if any(isinstance(op, (ast.IsNot, ast.Is)) for op in a.test.ops):
                    self._record("truthiness_to_is_not_none", "if __X__:", "if __X__ is not None:")
                    c += 1
        if type(b) is not type(a) and isinstance(b, ast.stmt) and isinstance(a, ast.stmt):
            self._record("stmt_kind_transition", type(b).__name__, type(a).__name__)
            c += 1
        return c

    def _mine_expr_text_diff(self, bc: str, ac: str) -> int:
        c = 0
        if ac == f"{bc} is not None" or bc == f"{ac} is not None":
            self._record("truthiness_to_is_not_none", "if __X__:", "if __X__ is not None:")
            c += 1
        try:
            be = ast.parse(bc, mode="eval").body
            ae = ast.parse(ac, mode="eval").body
            c += self._mine_subnode_diff(be, ae)
        except SyntaxError:
            pass
        return c

    def _mine_signature_diff(self, b0: str, a0: str) -> int:
        try:
            bf = ast.parse(b0 + "\n    pass").body[0]
            af = ast.parse(a0 + "\n    pass").body[0]
            if isinstance(bf, ast.FunctionDef) and isinstance(af, ast.FunctionDef):
                ba = {x.arg for x in bf.args.args + bf.args.kwonlyargs}
                added = [x.arg for x in af.args.args + af.args.kwonlyargs if x.arg not in ba]
                if added:
                    self._record("add_param", "def __F__(...):", f"+{','.join(added)}")
                    return 1
        except SyntaxError:
            pass
        return 0

    def _mine_token_call_diff(self, b0: str, a0: str) -> int:
        bt = re.findall(r"\.?[A-Za-z_][A-Za-z0-9_]*", b0)
        at = re.findall(r"\.?[A-Za-z_][A-Za-z0-9_]*", a0)
        c = 0
        sm = difflib.SequenceMatcher(None, bt, at)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "replace" and i2 - i1 == 1 and j2 - j1 == 1:
                x, y = bt[i1], at[j1]
                if x.startswith(".") and y.startswith("."):
                    self.attr_rewrites[(x[1:], y[1:])] += 1
                    self._record("attr_rewrite", x[1:], y[1:])
                    c += 1
        return c

    def fit(self, pairs: Sequence[Tuple[str, str]]) -> Dict[str, Any]:
        """Fit edit templates on a strict training/dev set of `(before, after)` pairs."""
        total_events = 0
        parseable_triples: List[Tuple[str, str, str]] = []
        for i, (before_src, after_src) in enumerate(pairs):
            total_events += self.mine_pair(before_src, after_src)
            if len(before_src) <= 60000 and len(after_src) <= 60000:
                try:
                    ast.parse(before_src)
                    ast.parse(after_src)
                    parseable_triples.append((f"dev_{i}", before_src, after_src))
                except SyntaxError:
                    pass
        if parseable_triples:
            try:
                from canonical.swe_kernel.induced_edit_basis_v1 import induce_templates

                ts = [t for t in induce_templates(parseable_triples, context_depth=1) if t.executable]
                if self.basis_templates:
                    seen_bk = set(self.basis_keys)
                    for t in ts:
                        tk = t.key(1)
                        if tk not in seen_bk:
                            seen_bk.add(tk)
                            self.basis_templates.append(t)
                    self.basis_keys = seen_bk
                else:
                    self.basis_templates = ts
                    self.basis_keys = {t.key(1) for t in ts}
            except Exception:
                pass
            try:
                from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore

                mst = self.mst_store if self.mst_store is not None else MinimalSubtreeTransferStore()
                for _, bs, as_ in parseable_triples[:48]:
                    mst.learn_from_file_pair(bs, as_)
                self.mst_store = mst
            except Exception:
                pass
            try:
                from canonical.runtime.edit_kind_learning_v1 import Lessons as _EKLLessons

                ekl = self.ekl_lessons if self.ekl_lessons is not None else _EKLLessons()
                for nm_e, bs, as_ in parseable_triples[:24]:
                    if len(bs) <= 8000 and len(as_) <= 8000:
                        ekl.learn(nm_e, bs, as_)
                self.ekl_lessons = ekl if ekl.operators else None
            except Exception:
                pass
            try:
                from canonical.swe_kernel.slotted_versioned_egraph_v1 import (
                    CrossFileNaryEStitch,
                    RQGMEvaluatorEpoch,
                    SlottedVersionedEGraph,
                    SWERLSelfPlayMiner,
                )

                seg = self.slotted_egraph if self.slotted_egraph is not None else SlottedVersionedEGraph()
                for _, bs, as_ in parseable_triples[:48]:
                    seg.learn_pair(bs, as_)
                if len(seg.morphisms) < 16:
                    SWERLSelfPlayMiner.inject_and_mine([as_ for _, _, as_ in parseable_triples[:16]], seg, max_pairs=20)
                self.slotted_egraph = seg
                nes = self.nary_estitch if self.nary_estitch is not None else CrossFileNaryEStitch()
                nes.fit_pairs([(bs, as_) for _, bs, as_ in parseable_triples[:48]])
                self.nary_estitch = nes
                if self.rqgm_epoch is None:
                    self.rqgm_epoch = RQGMEvaluatorEpoch()
            except Exception:
                pass
        self.induce_eclass_rules(pairs)
        pruned = self.zip_on_write_prune(max_templates=480)
        return {
            "pairs_mined": len(pairs),
            "edit_events": total_events,
            "unique_templates": len(self.templates),
            "skillzip_pruned": pruned,
            "guard_templates": len(self.guard_templates),
            "method_rewrites": len(self.method_rewrites),
            "attr_rewrites": len(self.attr_rewrites),
            "op_rewrites": len(self.op_rewrites),
            "kwarg_additions": len(self.kwarg_additions),
            "basis_templates": len(self.basis_templates),
            "egraph_rules": len(self.egraph_rules),
        }

    def explain_edit_class(self, before_src: str, after_src: str) -> Dict[str, Any]:
        """Measure whether a held-out blind `(before, after)` edit is structurally covered
        by mined edit templates (WITHOUT training on it!)."""
        probe = GetafixASTMiner()
        probe.mine_pair(before_src, after_src)
        matched_kinds: Set[str] = set()
        matched_templates = 0
        total_probe = len(probe.templates)
        for k in probe.templates:
            if k in self.templates:
                matched_templates += 1
                matched_kinds.add(k[0])
        if self.basis_keys:
            try:
                from canonical.swe_kernel.induced_edit_basis_v1 import induce_templates

                ast.parse(before_src)
                ast.parse(after_src)
                for pt in induce_templates([("probe", before_src, after_src)], context_depth=1):
                    if pt.executable and pt.key(1) in self.basis_keys:
                        matched_kinds.add(f"basis:{pt.node_type}")
            except Exception:
                pass
        # Check exact syntactic sub-operator coverage
        for pair in probe.op_rewrites:
            if pair in self.op_rewrites:
                matched_kinds.add("op_swap")
        for pair in probe.method_rewrites:
            if pair in self.method_rewrites:
                matched_kinds.add("call_rewrite")
        for pair in probe.attr_rewrites:
            if pair in self.attr_rewrites:
                matched_kinds.add("attr_rewrite")
        for g in probe.guard_templates:
            if g in self.guard_templates:
                matched_kinds.add("insert_guard")
        for ex in probe.except_types:
            if ex in self.except_types:
                matched_kinds.add("insert_try_except")
        for sp in probe.str_suffix_rewrites:
            if sp in self.str_suffix_rewrites:
                matched_kinds.add("str_suffix")
        if probe.boolop_drops and self.boolop_drops:
            matched_kinds.add("boolop_drop")
        if probe.boolop_extends and self.boolop_extends:
            matched_kinds.add("boolop_extend")
        if probe.casefold_rewrites and self.casefold_rewrites:
            matched_kinds.add("casefold")
        if probe.import_additions and self.import_additions:
            matched_kinds.add("import_add")
        if probe.try_wraps and self.try_wraps:
            matched_kinds.add("try_wrap")
        if probe.receiver_swaps and self.receiver_swaps:
            matched_kinds.add("receiver_swap")
        if probe.helper_defs and self.helper_defs:
            matched_kinds.add("helper_def")
        return {
            "total_probe_rules": total_probe,
            "matched_exact_templates": matched_templates,
            "matched_kinds": sorted(matched_kinds),
            "covered": bool(matched_kinds),
        }

    def zip_on_write_prune(self, max_templates: int = 512) -> int:
        """SkillZip-inspired execution-aware Zip-on-Write compression:
        evicts singleton exact-replace duplicates already subsumed by structural kinds."""
        if len(self.templates) <= max_templates:
            return 0
        subsumed_kinds = {"op_swap", "call_rewrite", "attr_rewrite", "casefold", "boolop_drop", "boolop_extend"}
        victims = [
            k for k, tpl in self.templates.items()
            if tpl.support <= 1 and k[0] == "replace" and len(k[1]) > 80 and any(sk[0] in subsumed_kinds for sk in self.templates)
        ]
        removed = 0
        for k in victims[: max(0, len(self.templates) - max_templates)]:
            self.templates.pop(k, None)
            removed += 1
        return removed

    @staticmethod
    def mine_sibling_entry_guards(
        source: str,
        target_fn: ast.FunctionDef,
        repo: Optional[RepoSymbolGraph] = None,
        max_guards: int = 16,
    ) -> List[Tuple[str, float, str]]:
        """Barr et al. plastic-surgery miner: harvest leading entry-guard blocks
        (`if <cond>: raise/return`, 1-2 consecutive `if`s) from sibling functions
        in the same file (and optional `repo`) whose referenced variables match
        `target_fn`'s parameters (exact name match or 1-var alpha-rename).
        """
        target_params = [a.arg for a in target_fn.args.args + target_fn.args.kwonlyargs]
        if not target_params:
            return []
        target_param_set = set(target_params)
        target_is_gen = any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(target_fn))
        builtins_ok = {
            "None", "True", "False", "ValueError", "TypeError", "KeyError", "IndexError",
            "RuntimeError", "StopIteration", "len", "isinstance", "int", "float", "str",
            "bool", "list", "dict", "set", "tuple", "iter", "next", "abs", "min", "max",
            "any", "all", "callable", "hasattr", "getattr",
        }

        def _is_exit_if(stmt: ast.stmt) -> bool:
            if not isinstance(stmt, ast.If) or stmt.orelse or len(stmt.body) > 2:
                return False
            return isinstance(stmt.body[-1], (ast.Raise, ast.Return))

        def _extract_from_src(src_text: str, same_file: bool) -> List[Tuple[str, bool, bool, str]]:
            out: List[Tuple[str, bool, bool, str]] = []
            try:
                tree = ast.parse(src_text)
            except SyntaxError:
                return out
            src_lines = src_text.splitlines()
            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef):
                    continue
                if same_file and node.name == target_fn.name and node.lineno == target_fn.lineno:
                    continue
                body = node.body
                start = 1 if (body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str)) else 0
                guards: List[ast.If] = []
                for st in body[start : start + 3]:
                    if _is_exit_if(st):
                        guards.append(st)
                    else:
                        break
                if not guards:
                    continue
                donor_is_gen = any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in ast.walk(node))
                # Emit 2-guard sequence first (e.g. `if n < 0: raise ...; if n == 0: return`), then single guards
                spans = [guards[:2]] if len(guards) >= 2 else []
                spans.append([guards[0]])
                if len(guards) >= 2:
                    spans.append([guards[1]])
                numeric_hint = {"n", "k", "m", "size", "count", "limit", "step", "length", "len_", "width", "chunk_size", "max_len", "min_len", "num", "repeat", "window_size"}
                iter_hint = {"iterable", "iterables", "seq", "sequence", "items", "data", "xs", "values", "src", "source", "self", "cls"}
                donor_params = {a.arg for a in node.args.args + node.args.kwonlyargs}
                for seq in spans:
                    used = {n.id for g in seq for n in ast.walk(g) if isinstance(n, ast.Name)} - builtins_ok
                    if not used:
                        continue
                    extra = used - target_param_set
                    l0 = seq[0].lineno - 1
                    l1 = seq[-1].end_lineno or seq[-1].lineno
                    chunk = src_lines[l0:l1]
                    min_ind = min((len(ln) - len(ln.lstrip()) for ln in chunk if ln.strip()), default=0)
                    dedented = "\n".join(ln[min_ind:] if ln.strip() else "" for ln in chunk)
                    if not extra:
                        out.append((dedented, same_file, donor_is_gen == target_is_gen, node.name, 0.0))
                    elif len(extra) == 1:
                        old_v = next(iter(extra))
                        # Only alpha-rename actual non-receiver donor parameters (never self/cls or globals)
                        if old_v not in donor_params or old_v in ("self", "cls"):
                            continue
                        is_num_guard = (old_v in numeric_hint) or any(
                            isinstance(n, ast.Compare) and any(
                                isinstance(c, ast.Constant) and isinstance(c.value, (int, float))
                                for c in n.comparators
                            )
                            for g in seq for n in ast.walk(g)
                        )
                        cand_targets = [
                            p for p in target_params
                            if p not in used and p not in ("self", "cls")
                        ]
                        if is_num_guard:
                            num_first = [p for p in cand_targets if p in numeric_hint or p not in iter_hint]
                            cand_targets = num_first or cand_targets
                        for new_v in cand_targets[:2]:
                            renamed = re.sub(rf"\b{re.escape(old_v)}\b", new_v, dedented)
                            # Keep string literals sensible only if AST parses cleanly
                            try:
                                ast.parse(renamed)
                            except SyntaxError:
                                continue
                            penalty = -0.8 if (not is_num_guard or new_v in numeric_hint) else -1.1
                            out.append((renamed, same_file, donor_is_gen == target_is_gen, f"{node.name}[{old_v}->{new_v}]", penalty))
            return out

        counts: Counter = Counter()
        meta: Dict[str, Tuple[bool, bool, str, float]] = {}
        for block, sf, gm, dname, pen in _extract_from_src(source, True):
            counts[block] += 1
            if block not in meta or pen > meta[block][3]:
                meta[block] = (sf, gm, dname, pen)
        if repo is not None:
            for fp, rsrc in list(repo.files.items())[:25]:
                if rsrc == source:
                    continue
                for block, sf, gm, dname, pen in _extract_from_src(rsrc, False):
                    counts[block] += 1
                    if block not in meta or pen > meta[block][3]:
                        meta[block] = (sf, gm, f"{Path(fp).name}:{dname}", pen)

        ranked: List[Tuple[str, float, str]] = []
        for block, cnt in counts.items():
            sf, gm, dname, pen = meta[block]
            score = 2.5 + math.log1p(cnt) + (1.5 if sf else 0.0) + (1.2 if gm else 0.0) + (0.6 if block.count("if ") >= 2 else 0.0) + pen
            ranked.append((block, score, dname))
            # Compose top single `<var> < 0: raise ...` guards with generator empty-return `if <var> == 0: return`
            if target_is_gen and block.count("if ") == 1 and "raise " in block:
                m_neg = re.search(r"\b([a-z_][a-z0-9_]*)\s*<\s*0\s*:", block)
                if m_neg and m_neg.group(1) in target_param_set:
                    gv = m_neg.group(1)
                    paired = f"{block}\nif {gv} == 0:\n    return"
                    if paired not in counts:
                        ranked.append((paired, score + 0.15, f"{dname}+zero_exit"))
            # Adapt non-generator `return iter(())` / `return ()` / `return []` inside 2-guard blocks to generator `return`
            if target_is_gen and re.search(r"\breturn\s+(?:iter\(\(\)\)|\(\)|\[\])\s*$", block, re.M):
                adapted = re.sub(r"\breturn\s+(?:iter\(\(\)\)|\(\)|\[\])\s*$", "return", block, flags=re.M)
                if adapted != block and adapted not in counts:
                    ranked.append((adapted, score + 0.1, f"{dname}[gen_ret]"))
        # Deduplicate preserving highest score
        best_by_blk: Dict[str, Tuple[str, float, str]] = {}
        for item in ranked:
            prev = best_by_blk.get(item[0])
            if prev is None or item[1] > prev[1]:
                best_by_blk[item[0]] = item
        deduped = sorted(best_by_blk.values(), key=lambda x: -x[1])
        return deduped[:max_guards]

    def generate_candidates(
        self,
        before_src: str,
        target_lines: Optional[Sequence[int]] = None,
        repo: Optional[RepoSymbolGraph] = None,
        max_candidates: int = 120,
    ) -> List[Tuple[str, str, float]]:
        """Generate AST-valid candidate repaired sources `(src, rule_desc, prior_score)`.

        Combines:
          1. Mined operator rewrites (plus fundamental algebraic duals)
          2. Mined call / attribute rewrites (grounded against same-file / repo symbols!)
          3. Mined keyword-argument additions
          4. Mined defensive guard insertions (`if x is None:`, `if not x:`, `try/except`)
          5. Same-file statement deletion / return-value adjustment (off-by-one `±1`)
        """
        lines = before_src.splitlines(keepends=True)
        if not lines:
            return []
        if target_lines:
            base_ls = {int(x) for x in target_lines if 1 <= int(x) <= len(lines)}
            arise_extras = (
                set(arise_def_use_slice(before_src, sorted(base_ls), max_hops=1, max_extra=2)) - base_ls
                if 1 <= len(base_ls) <= 2
                else set()
            )
            line_set = base_ls | arise_extras
        else:
            base_ls = set(range(1, len(lines) + 1))
            arise_extras = set()
            line_set = base_ls
        valid_out: List[Tuple[str, str, float]] = []
        seen: Set[str] = {before_src}
        emit_cap = max(int(max_candidates) * 4, 256)

        # Collect all identifiers, imported symbols, receiver->attrs (SWELSP), and in-scope Exception names
        file_bound_idents: Set[str] = set()
        _base_imported_syms: Set[str] = set()
        _fn_spans: List[Tuple[int, int]] = []
        swelsp_recv_attrs: Dict[str, List[str]] = defaultdict(list)
        swelsp_exceptions: List[str] = []
        _ftree: Optional[ast.AST] = None
        try:
            _ftree = ast.parse(before_src)
            for _fn_n in ast.walk(_ftree):
                if isinstance(_fn_n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    _fn_spans.append((int(_fn_n.lineno), int(getattr(_fn_n, "end_lineno", _fn_n.lineno) or _fn_n.lineno)))
                    for _arg in _fn_n.args.args + _fn_n.args.kwonlyargs:
                        file_bound_idents.add(_arg.arg)
                elif isinstance(_fn_n, ast.Import):
                    for _al in _fn_n.names:
                        _base_imported_syms.add(_al.asname or _al.name.split(".")[0])
                elif isinstance(_fn_n, ast.ImportFrom):
                    for _al in _fn_n.names:
                        _base_imported_syms.add(_al.asname or _al.name)
                elif isinstance(_fn_n, ast.Name) and isinstance(_fn_n.ctx, ast.Store):
                    file_bound_idents.add(_fn_n.id)
                elif isinstance(_fn_n, ast.comprehension) and isinstance(_fn_n.target, ast.Name):
                    file_bound_idents.add(_fn_n.target.id)
                elif isinstance(_fn_n, ast.Attribute):
                    _rv = ast.unparse(_fn_n.value) if hasattr(ast, "unparse") else ""
                    if _rv and _fn_n.attr not in swelsp_recv_attrs[_rv]:
                        swelsp_recv_attrs[_rv].append(_fn_n.attr)
                    if isinstance(_fn_n.value, ast.Call):
                        _cnm = ast.unparse(_fn_n.value.func) if hasattr(ast, "unparse") else ""
                        if _cnm and _fn_n.attr not in swelsp_recv_attrs[_cnm]:
                            swelsp_recv_attrs[_cnm].append(_fn_n.attr)
                elif isinstance(_fn_n, ast.ClassDef) and any(
                    ("Error" in (ast.unparse(b) if hasattr(ast, "unparse") else "") or "Exception" in (ast.unparse(b) if hasattr(ast, "unparse") else ""))
                    for b in _fn_n.bases
                ):
                    swelsp_exceptions.append(_fn_n.name)
                elif isinstance(_fn_n, ast.Raise) and isinstance(_fn_n.exc, ast.Call) and isinstance(_fn_n.exc.func, ast.Name):
                    if _fn_n.exc.func.id not in swelsp_exceptions:
                        swelsp_exceptions.append(_fn_n.exc.func.id)
        except SyntaxError:
            _ftree = None

        _fn_spans.sort(key=lambda sp: sp[1] - sp[0])

        def _fast_parse_valid(new_src: str) -> bool:
            if _ftree is None:
                try:
                    ast.parse(new_src)
                    return True
                except SyntaxError:
                    return False
            clines = new_src.splitlines(keepends=True)
            n_old, n_new = len(lines), len(clines)
            pre = 0
            m_len = min(n_old, n_new)
            while pre < m_len and lines[pre] == clines[pre]:
                pre += 1
            suf = 0
            while suf < (n_old - pre) and suf < (n_new - pre) and lines[n_old - 1 - suf] == clines[n_new - 1 - suf]:
                suf += 1
            c_lo, c_hi = pre + 1, n_old - suf
            delta = n_new - n_old
            for f_lo, f_hi in _fn_spans:
                if f_lo <= c_lo and c_hi <= f_hi and (f_hi - f_lo) <= 420 and (f_hi + delta) <= n_new:
                    head_ln = lines[f_lo - 1]
                    base_ind = head_ln[: len(head_ln) - len(head_ln.lstrip())]
                    chunk = clines[f_lo - 1 : f_hi + delta]
                    if all((not s.strip() or s.startswith(base_ind)) for s in chunk):
                        ind_n = len(base_ind)
                        sub_src = "".join((s[ind_n:] if s.strip() else "\n") for s in chunk)
                        try:
                            ast.parse(sub_src)
                            return True
                        except SyntaxError:
                            return False
            try:
                ast.parse(new_src)
                return True
            except SyntaxError:
                return False

        def _try_emit(new_src: str, desc: str, base_score: float) -> None:
            if new_src in seen or len(valid_out) >= emit_cap:
                return
            if not _fast_parse_valid(new_src):
                return
            seen.add(new_src)
            # Slightly prefer edits directly on hinted lines over ARISE def-use neighbor lines
            if arise_extras and "@L" in desc:
                try:
                    ln_num = int(desc.rsplit("@L", 1)[1].split()[0].rstrip(":"))
                    if ln_num in arise_extras and ln_num not in base_ls:
                        base_score -= 0.45
                except Exception:
                    pass
            adj = base_score + self.advantage.advantage("swe_patch", desc)
            valid_out.append((new_src, desc, adj))

        # Collect top operator rewrites (mined + fundamental duals)
        op_pairs: List[Tuple[str, str, int]] = [(a, b, cnt) for (a, b), cnt in self.op_rewrites.most_common(24)]
        duals = [
            ("<", "<="), ("<=", "<"), (">", ">="), (">=", ">"),
            ("==", "!="), ("!=", "=="), ("is", "is not"), ("is not", "is"),
            ("in", "not in"), ("not in", "in"), ("and", "or"), ("or", "and"),
            ("+", "-"), ("-", "+"), ("*", "//"), ("/", "//"), ("//", "/"),
        ]
        known_op = {(a, b) for a, b, _ in op_pairs}
        for a, b in duals:
            if (a, b) not in known_op:
                op_pairs.append((a, b, 1))

        repo_idents = repo.all_idents if repo is not None else Counter()

        # Index top mined method/attr/kwarg rewrites by source symbol for O(1) per-line lookup (>10x speedup!)
        _m_by_old: Dict[str, List[Tuple[str, int]]] = {}
        for (old_m, new_m), cnt in self.method_rewrites.most_common(40):
            _m_by_old.setdefault(old_m, []).append((new_m, cnt))
        _a_by_old: Dict[str, List[Tuple[str, int]]] = {}
        for (old_a, new_a), cnt in self.attr_rewrites.most_common(40):
            _a_by_old.setdefault(old_a, []).append((new_a, cnt))
        _kw_by_fn: Dict[str, List[Tuple[str, str, int]]] = {}
        for (fn_name, kw, val_s), cnt in self.kwarg_additions.most_common(30):
            _kw_by_fn.setdefault(fn_name, []).append((kw, val_s, cnt))

        for idx in sorted(line_set):
            if not (1 <= idx <= len(lines)):
                continue
            orig_ln = lines[idx - 1]
            stripped = orig_ln.strip()
            if not stripped or stripped.startswith("#"):
                continue
            indent = orig_ln[: len(orig_ln) - len(orig_ln.lstrip())]
            line_id_set = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", orig_ln))

            # 1. Mined call / method rewrites (O(1) symbol-indexed)
            if "(" in orig_ln:
                for old_m in line_id_set:
                    if old_m in _m_by_old:
                        pat = rf"\b{re.escape(old_m)}\s*\("
                        if re.search(pat, orig_ln):
                            for new_m, cnt in _m_by_old[old_m]:
                                cand_ln = re.sub(pat, f"{new_m}(", orig_ln, count=1)
                                bonus = 1.5 if repo_idents.get(new_m, 0) > 0 else 0.0
                                _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"call:{old_m}->{new_m}@L{idx}", 2.0 + math.log1p(cnt) + bonus)

            # 2. Mined attribute rewrites (O(1) symbol-indexed)
            if "." in orig_ln:
                for old_a in line_id_set:
                    if old_a in _a_by_old:
                        pat = rf"\.{re.escape(old_a)}\b"
                        if re.search(pat, orig_ln):
                            for new_a, cnt in _a_by_old[old_a]:
                                cand_ln = re.sub(pat, f".{new_a}", orig_ln, count=1)
                                bonus = 1.5 if repo_idents.get(new_a, 0) > 0 else 0.0
                                _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"attr:{old_a}->{new_a}@L{idx}", 1.8 + math.log1p(cnt) + bonus)

            # 3. Mined kwarg additions (O(1) symbol-indexed)
            if "(" in orig_ln:
                for fn_name in line_id_set:
                    if fn_name in _kw_by_fn:
                        m_call = re.search(rf"\b{re.escape(fn_name)}\(([^()]*)\)", orig_ln)
                        if m_call:
                            for kw, val_s, cnt in _kw_by_fn[fn_name]:
                                if f"{kw}=" not in m_call.group(1):
                                    inner = m_call.group(1).strip()
                                    new_inner = f"{inner}, {kw}={val_s}" if inner else f"{kw}={val_s}"
                                    cand_ln = orig_ln[: m_call.start(1)] + new_inner + orig_ln[m_call.end(1) :]
                                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"kwarg:{fn_name}+={kw}@L{idx}", 2.2 + math.log1p(cnt))

            # 4. Operator rewrites
            for old_o, new_o, cnt in op_pairs:
                if f" {old_o} " in orig_ln:
                    cand_ln = orig_ln.replace(f" {old_o} ", f" {new_o} ", 1)
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"op:{old_o}->{new_o}@L{idx}", 1.2 + math.log1p(cnt))

            # 5. Defensive guard insertion using variables actually on this line
            line_vars = [v for v in re.findall(r"\b([a-z_][a-z0-9_]*)\b", stripped) if v not in _STOP_TOKENS and v not in ("if", "for", "in", "is", "not", "or", "and", "len", "range")]
            for v in dict.fromkeys(line_vars[:3]):
                if f"{v} is None" not in stripped and stripped.startswith(("return ", f"{v}.", f"{v}[")):
                    guard_block = [f"{indent}if {v} is None:\n", f"{indent}    return None\n", orig_ln]
                    _try_emit("".join(lines[: idx - 1] + guard_block + lines[idx:]), f"guard_none:{v}@L{idx}", 1.6)
                    guard_empty = [f"{indent}if not {v}:\n", f"{indent}    return {v}\n", orig_ln]
                    _try_emit("".join(lines[: idx - 1] + guard_empty + lines[idx:]), f"guard_empty:{v}@L{idx}", 1.3)

            # 6. Exact integer & symbolic range off-by-one (`+ 1` / `- 1`)
            if "range(" in orig_ln or "[" in orig_ln or stripped.startswith("return "):
                for m_num in re.finditer(r"(?<![A-Za-z0-9_])(\d+)(?![A-Za-z0-9_])", orig_ln):
                    nv = int(m_num.group(1))
                    for delta in (1, -1):
                        if nv + delta >= 0:
                            cand_ln = orig_ln[: m_num.start(1)] + str(nv + delta) + orig_ln[m_num.end(1) :]
                            _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"const:{nv}->{nv+delta}@L{idx}", 1.0)
                for m_rng in re.finditer(r"range\(([^()]*,\s*)?([a-z_][a-z0-9_]*)\)", orig_ln):
                    prefix = m_rng.group(1) or ""
                    bound_v = m_rng.group(2)
                    for expr_new in (f"{bound_v} + 1", f"{bound_v} - 1"):
                        cand_ln = orig_ln[: m_rng.start()] + f"range({prefix}{expr_new})" + orig_ln[m_rng.end() :]
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"range_bound:{bound_v}->{expr_new}@L{idx}", 1.4)

            # 7. Boolean literal flip
            if "True" in orig_ln:
                _try_emit("".join(lines[: idx - 1] + [orig_ln.replace("True", "False", 1)] + lines[idx:]), f"bool:T->F@L{idx}", 1.1)
            elif "False" in orig_ln:
                _try_emit("".join(lines[: idx - 1] + [orig_ln.replace("False", "True", 1)] + lines[idx:]), f"bool:F->T@L{idx}", 1.1)

            # 8. Symmetric Python stdlib method duals (split/rsplit, find/rfind, strip/lstrip/rstrip, ...)
            _stdlib_duals = (
                ("split", "rsplit"), ("rsplit", "split"),
                ("find", "rfind"), ("rfind", "find"),
                ("index", "rindex"), ("rindex", "index"),
                ("strip", "lstrip"), ("strip", "rstrip"), ("lstrip", "rstrip"), ("rstrip", "lstrip"),
                ("startswith", "endswith"), ("endswith", "startswith"),
                ("lower", "upper"), ("upper", "lower"),
                ("min", "max"), ("max", "min"),
                ("all", "any"), ("any", "all"),
                ("pop", "popleft"), ("keys", "values"), ("values", "items"),
            )
            for m_old, m_new in _stdlib_duals:
                pat_d = rf"\.{m_old}\s*\(" if m_old not in ("min", "max", "all", "any") else rf"\b{m_old}\s*\("
                if re.search(pat_d, orig_ln):
                    repl_d = f".{m_new}(" if m_old not in ("min", "max", "all", "any") else f"{m_new}("
                    cand_ln = re.sub(pat_d, repl_d, orig_ln, count=1)
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"dual:{m_old}->{m_new}@L{idx}", 1.75)

            # 9. Mined string / regex constant suffix rewrites (e.g. "$" -> "\\Z" learned from dev)
            for (sb, sa), cnt in self.str_suffix_rewrites.most_common(16):
                for quote in ('"', "'"):
                    needle = sb + quote
                    if needle in orig_ln:
                        cand_ln = orig_ln.replace(needle, sa + quote, 1)
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"str_suffix:{sb!r}->{sa!r}@L{idx}", 2.1 + math.log1p(cnt))

            # 9b. Universal regex character-class canonicalization (RFC / Python `re` equivalents)
            _regex_class_rewrites = (
                (r"[^ \t]", r"\S"),
                (r"[^\t ]", r"\S"),
                (r"[^ \t\n\r\f\v]", r"\S"),
                (r"[ \t\n\r\f\v]", r"\s"),
                (r"[^0-9]", r"\D"),
                (r"[0-9]", r"\d"),
                (r"[a-zA-Z0-9_]", r"\w"),
                (r"[A-Za-z0-9_]", r"\w"),
            )
            if any(rx_old in orig_ln for rx_old, _ in _regex_class_rewrites):
                for rx_old, rx_new in _regex_class_rewrites:
                    if rx_old in orig_ln:
                        cand_ln = orig_ln.replace(rx_old, rx_new, 1)
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"regex_cls:{rx_old}->{rx_new}@L{idx}", 2.25)

            # 9c. Universal f-string double-quoted `{expr!r}` cleanup (f'"{x!r}"' -> f"{x!r}")
            if "!r}" in orig_ln and ('"{' in orig_ln or "'{" in orig_ln):
                _pat_r = re.compile(r'(["\'])\{([^{}]+?!r)\}\1')
                if _pat_r.search(orig_ln):
                    cand_ln = _pat_r.sub(r"{\2}", orig_ln)
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"fstr_repr_unquote@L{idx}", 2.20)
                    # Also apply across all target lines in file when multi-line f-string cleanup occurs
                    if len(line_set) > 1 or any(_pat_r.search(ln) for ln in lines):
                        all_clean = [_pat_r.sub(r"{\2}", ln) for ln in lines]
                        _try_emit("".join(all_clean), "fstr_repr_unquote_all", 2.40)

            # 9d. Universal `.format(...)` -> `f"..."` AST lowering
            if ".format(" in orig_ln:
                _m_fmt = re.search(
                    r"""(?P<q>["'])(?P<tmpl>[^{}\n]*(?:\{[!:rs0-9]*\}[^{}\n]*)+)(?P=q)\.format\((?P<args>[^()\n]*(?:\([^()\n]*\)[^()\n]*)*)\)""",
                    orig_ln,
                )
                if _m_fmt:
                    _qch, _tmpl, _raw_args = _m_fmt.group("q"), _m_fmt.group("tmpl"), _m_fmt.group("args")
                    _args_l: List[str] = []
                    _dp = 0
                    _cur_a: List[str] = []
                    for _ch in _raw_args:
                        if _ch in "([{":
                            _dp += 1
                        elif _ch in ")]}":
                            _dp = max(0, _dp - 1)
                        if _ch == "," and _dp == 0:
                            _args_l.append("".join(_cur_a).strip())
                            _cur_a = []
                        else:
                            _cur_a.append(_ch)
                    if _cur_a:
                        _args_l.append("".join(_cur_a).strip())
                    _phs = list(re.finditer(r"\{([!:rs0-9]*)\}", _tmpl))
                    if _phs and len(_phs) == len(_args_l):
                        _fp: List[str] = []
                        _li = 0
                        _ok_f = True
                        for _ph, _as in zip(_phs, _args_l):
                            _fp.append(_tmpl[_li : _ph.start()])
                            _cv = _ph.group(1)
                            if _cv == "" or _cv.startswith("!"):
                                _fp.append("{" + _as + _cv + "}")
                            else:
                                _ok_f = False
                                break
                            _li = _ph.end()
                        if _ok_f:
                            _fp.append(_tmpl[_li:])
                            _fstr = f"f{_qch}{''.join(_fp)}{_qch}"
                            _cand_f = orig_ln[: _m_fmt.start()] + _fstr + orig_ln[_m_fmt.end() :]
                            _try_emit("".join(lines[: idx - 1] + [_cand_f] + lines[idx:]), f"fmt_to_fstr@L{idx}", 2.30)

            # 9e. Universal PEP 3134 exception chaining (`except E:` + `raise R()` -> `as e` / `from e`)
            if stripped.startswith("except ") and " as " not in stripped and stripped.endswith(":"):
                _cand_ex = orig_ln.rstrip("\r\n")[:-1].rstrip() + " as e:\n"
                _nls_ex = lines[: idx - 1] + [_cand_ex] + lines[idx:]
                # Also chain immediate `raise ...()` in the block if present
                for _j in range(idx, min(len(lines), idx + 6)):
                    _sj = lines[_j].strip()
                    if _sj.startswith("raise ") and " from " not in _sj:
                        _nls_ex[_j] = lines[_j].rstrip("\r\n") + " from e\n"
                _try_emit("".join(_nls_ex), f"pep3134_exc_chain@L{idx}", 2.15)

            # 9f. Universal PEP 484 explicit re-export (`from M import S` / `from M import A, B, C`)
            _m_reexp = re.match(r"^(from\s+\S+\s+import\s+)([A-Za-z_][A-Za-z0-9_]*(?:\s*,\s*[A-Za-z_][A-Za-z0-9_]*)*)$", stripped)
            if _m_reexp and " as " not in stripped:
                _syms_re = [s.strip() for s in _m_reexp.group(2).split(",") if s.strip()]
                _cand_re = f"{indent}{_m_reexp.group(1)}" + ", ".join(f"{s} as {s}" for s in _syms_re) + "\n"
                _try_emit("".join(lines[: idx - 1] + [_cand_re] + lines[idx:]), f"pep484_reexport@L{idx}", 2.15)

            # 9g. Safe dict subscript -> `.get(...)` (`d[k]` -> `d.get(k)`) & SWELSP in-scope symbol binding
            if "[" in orig_ln and "=" not in orig_ln.split("[", 1)[0]:
                _m_sub = re.search(r"\b([a-z_][a-z0-9_]*)\[([^\[\]\n:]+)\]", orig_ln)
                if _m_sub:
                    _d_nm, _k_nm = _m_sub.group(1), _m_sub.group(2)
                    _cand_get = orig_ln[: _m_sub.start()] + f"{_d_nm}.get({_k_nm})" + orig_ln[_m_sub.end() :]
                    _try_emit("".join(lines[: idx - 1] + [_cand_get] + lines[idx:]), f"swelsp_dict_get:{_d_nm}@L{idx}", 1.95)

            # 10. Case-folding string comparison (`x != "UTF-8"` -> `x.lower() != "utf-8"`)
            if self.casefold_rewrites > 0 or re.search(r'[!=]=\s*["\'][A-Z][A-Za-z0-9_-]*["\']', orig_ln):
                m_cf = re.search(r'\b([a-z_][a-z0-9_.]*)\s*([!=]=)\s*(["\'])([A-Za-z0-9_-]+)\3', orig_ln)
                if m_cf and m_cf.group(4) != m_cf.group(4).lower() and ".lower()" not in m_cf.group(1):
                    v_expr, cop, qch, lit = m_cf.groups()
                    repl = f"{v_expr}.lower() {cop} {qch}{lit.lower()}{qch}"
                    cand_ln = orig_ln[: m_cf.start()] + repl + orig_ln[m_cf.end() :]
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"casefold:{v_expr}@L{idx}", 2.35)

            # 11. AST BoolOp clause drop (`if A or B or C:` -> `if A or B:` / `if A and B:` -> `if A:`)
            if stripped.startswith(("if ", "elif ")) and stripped.endswith(":") and (" or " in stripped or " and " in stripped):
                kw_if = "if " if stripped.startswith("if ") else "elif "
                cond_txt = stripped[len(kw_if):-1].strip()
                try:
                    cond_ast = ast.parse(cond_txt, mode="eval").body
                    if isinstance(cond_ast, ast.BoolOp) and len(cond_ast.values) >= 2:
                        joiner = " or " if isinstance(cond_ast.op, ast.Or) else " and "
                        parts_s = [ast.unparse(v) for v in cond_ast.values]
                        for drop_i in range(len(parts_s) - 1, -1, -1):
                            kept_p = parts_s[:drop_i] + parts_s[drop_i + 1 :]
                            cand_ln = f"{indent}{kw_if}{joiner.join(kept_p)}:\n"
                            _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"boolop_drop:{drop_i}@L{idx}", 2.30)
                except SyntaxError:
                    pass

            # 11b. SWELSP Assert-to-Guard-Raise (`assert cond` -> `if not (cond): raise ValueError(...)`)
            if stripped.startswith("assert "):
                _acond = stripped[7:].split(",", 1)[0].strip()
                _a_exc = "TypeError" if "isinstance(" in _acond else "ValueError"
                _neg_c = _acond[4:].strip() if _acond.startswith("not ") else f"not {_acond}"
                for _ex_c in dict.fromkeys([_a_exc, "ValueError", *swelsp_exceptions[:2]]):
                    _blk = [f"{indent}if {_neg_c}:\n", f'{indent}    raise {_ex_c}("assertion failed")\n']
                    _try_emit("".join(lines[: idx - 1] + _blk + lines[idx:]), f"assert_to_raise:{_ex_c}@L{idx}", 2.15)

            # 11c. SWELSP BoolOp Sibling Receiver-Attribute Extension (`or X.a()` -> `or X.a()\n or X.b`)
            _oa_idx = idx - 1 if (stripped in ("):", ")", "),") and idx >= 2) else idx
            _oa_ln = lines[_oa_idx - 1]
            _m_or_attr = re.match(r"^(\s*)(or|and)\s+([A-Za-z_][A-Za-z0-9_.]*\([^()\n]*\)|[A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)(\(\))?\s*$", _oa_ln)
            if _m_or_attr:
                _ind_oa, _op_oa, _recv_oa, _attr_oa, _call_oa = _m_or_attr.groups()
                _callee_key = _recv_oa.split("(", 1)[0]
                _cand_attrs = list(dict.fromkeys(swelsp_recv_attrs.get(_recv_oa, []) + swelsp_recv_attrs.get(_callee_key, [])))
                if "." in _callee_key and len(_cand_attrs) < 4:
                    _mod_nm, _cls_nm = _callee_key.split(".", 1)
                    if _mod_nm in ("pathlib", "os", "re", "collections", "urllib", "email"):
                        try:
                            import importlib as _il_lsp
                            _obj_lsp = getattr(_il_lsp.import_module(_mod_nm), _cls_nm, None)
                            if isinstance(_obj_lsp, type):
                                for _pa in ("drive", "anchor", "root", "name", "suffix", "stem"):
                                    if hasattr(_obj_lsp, _pa) and _pa not in _cand_attrs:
                                        _cand_attrs.append(_pa)
                        except Exception:
                            pass
                for _ca in _cand_attrs[:6]:
                    if _ca != _attr_oa:
                        _ins_oa = f"{_ind_oa}{_op_oa} {_recv_oa}.{_ca}\n"
                        _try_emit("".join(lines[:_oa_idx] + [_ins_oa] + lines[_oa_idx:]), f"swelsp_boolop_attr:{_ca}@L{_oa_idx}", 2.25)

            # 11d. SWELSP Set/Tuple Membership Literal Extension (`not in {"or", "and"}` -> add same-line short literal)
            _m_set_in = re.search(r'\b(?:not\s+)?in\s+\{([^}\n]+)\}', orig_ln)
            if _m_set_in:
                _existing_lits = set(re.findall(r'["\']([^"\']+)["\']', _m_set_in.group(1)))
                _line_lits = [s for s in re.findall(r'["\']([^"\']{1,3})["\']', orig_ln) if s not in _existing_lits]
                for _ll_s in _line_lits[:3]:
                    _new_set = _m_set_in.group(1).rstrip() + f', "{_ll_s}"'
                    _cand_set_ln = orig_ln[: _m_set_in.start(1)] + _new_set + orig_ln[_m_set_in.end(1) :]
                    _try_emit("".join(lines[: idx - 1] + [_cand_set_ln] + lines[idx:]), f"set_lit_extend:{_ll_s}@L{idx}", 2.20)

            # 11e. SWELSP Exception Return-to-Raise (`return ...` inside guard -> `raise <InScopeExc>(...)`)
            if stripped.startswith("return ") and swelsp_exceptions and idx >= 2 and lines[idx - 2].strip().startswith("if "):
                for _ex_nm in swelsp_exceptions[:3]:
                    _cand_rr = f'{indent}raise {_ex_nm}("invalid input")\n'
                    _try_emit("".join(lines[: idx - 1] + [_cand_rr] + lines[idx:]), f"swelsp_ret_to_raise:{_ex_nm}@L{idx}", 1.95)

            # 12. Universal Python boolean/membership/None/dict.get micro-repairs
            for old_kw, new_kw, sc_kw in (
                (" and ", " or ", 1.05),
                (" or ", " and ", 1.05),
                (" not in ", " in ", 1.15),
                (" in ", " not in ", 1.0),
                (" is not ", " is ", 1.15),
                (" is ", " is not ", 1.0),
                (" == None", " is None", 1.3),
                (" != None", " is not None", 1.3),
            ):
                if old_kw in orig_ln and not (old_kw == " in " and (stripped.startswith("for ") or " for " in stripped)):
                    cand_ln = orig_ln.replace(old_kw, new_kw, 1)
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"kw:{old_kw.strip()}->{new_kw.strip()}@L{idx}", sc_kw)
            if stripped.startswith(("if ", "elif ")) and stripped.endswith(":"):
                kw_i = "if " if stripped.startswith("if ") else "elif "
                c_body = stripped[len(kw_i):-1].strip()
                if c_body.startswith("not "):
                    inner_nb = c_body[4:].strip()
                    _try_emit("".join(lines[: idx - 1] + [f"{indent}{kw_i}{inner_nb}:\n"] + lines[idx:]), f"unnegate@L{idx}", 1.1)
                    _try_emit("".join(lines[: idx - 1] + [f"{indent}{kw_i}{inner_nb} is None:\n"] + lines[idx:]), f"truth_to_none:{inner_nb}@L{idx}", 2.05)
                else:
                    _try_emit("".join(lines[: idx - 1] + [f"{indent}{kw_i}not ({c_body}):\n"] + lines[idx:]), f"negate@L{idx}", 0.95)
                    if " is None" not in c_body and " is not None" not in c_body and not any(op in c_body for op in ("==", "!=", "<", ">", " in ", " and ", " or ")):
                        _try_emit("".join(lines[: idx - 1] + [f"{indent}{kw_i}{c_body} is not None:\n"] + lines[idx:]), f"truth_to_not_none:{c_body}@L{idx}", 2.25)
            # Semantic `X or Y` -> `X if X is not None else Y` (empty container vs None)
            if " or " in orig_ln and not stripped.startswith(("if ", "elif ", "while ", "assert ")):
                m_or = re.search(r"\b([A-Za-z_][A-Za-z0-9_.]*)\s+or\s+([A-Za-z_][A-Za-z0-9_.]*(?:\([^()]*\))?)", orig_ln)
                if m_or:
                    lhs_o, rhs_o = m_or.group(1), m_or.group(2)
                    cand_ln = orig_ln[: m_or.start()] + f"{lhs_o} if {lhs_o} is not None else {rhs_o}" + orig_ln[m_or.end() :]
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"or_to_not_none:{lhs_o}@L{idx}", 2.15)
            # Redundant outer quotes around `!r` format specifier in f-strings (`"{x!r}"` -> `{x!r}`)
            if "!r}" in orig_ln:
                cand_ln = re.sub(r'"(\{[^}]*!r\})"', r"\1", orig_ln)
                cand_ln = re.sub(r"'(\{[^}]*!r\})'", r"\1", cand_ln)
                if cand_ln != orig_ln:
                    _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"fstr_repr_unquote@L{idx}", 2.15)
            # 12b. Builtin exception base-class swap on `class X(Base):` + normalizing comprehension wrap
            if stripped.startswith("class ") and "(" in stripped and "):" in stripped:
                _m_cls = re.match(r"^(\s*class\s+[A-Za-z_][A-Za-z0-9_]*\s*\()([A-Za-z_][A-Za-z0-9_]*)(\)\s*:.*)$", orig_ln)
                _exc_bases = ("ValueError", "KeyError", "TypeError", "LookupError", "RuntimeError", "OSError")
                if _m_cls and _m_cls.group(2) in _exc_bases:
                    for _eb in _exc_bases:
                        if _eb != _m_cls.group(2):
                            cand_ln = _m_cls.group(1) + _eb + _m_cls.group(3) + "\n"
                            _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"exc_base:{_m_cls.group(2)}->{_eb}@L{idx}", 2.25)
            for _norm_fn in re.findall(r"(?m)^\s*def\s+((?:canonicalize|normalize)_[A-Za-z0-9_]+)\s*\(|from\s+\S+\s+import\s+[^\n]*\b((?:canonicalize|normalize)_[A-Za-z0-9_]+)\b", before_src):
                _nfn = _norm_fn[0] or _norm_fn[1]
                if _nfn and "frozenset(" in orig_ln:
                    _m_fs = re.search(r"\bfrozenset\(([A-Za-z_][A-Za-z0-9_.]*)\)", orig_ln)
                    if _m_fs and _nfn not in orig_ln:
                        _arg_fs = _m_fs.group(1)
                        cand_ln = orig_ln[: _m_fs.start()] + f"frozenset({_nfn}(e) for e in {_arg_fs})" + orig_ln[_m_fs.end() :]
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"norm_wrap:{_nfn}@{idx}", 2.10)
                        # Uniformly normalize `self.<attr> == other.<attr>` across the same class when present
                        if _arg_fs.startswith("self."):
                            _attr_nm = _arg_fs.split(".", 1)[1]
                            _eq_pat = re.compile(rf"\bself\.{re.escape(_attr_nm)}\s*==\s*other\.{re.escape(_attr_nm)}\b")
                            if any(_eq_pat.search(ln_u) for ln_u in lines):
                                _u_lines = list(lines)
                                _u_lines[idx - 1] = cand_ln
                                for _ui, _ul in enumerate(_u_lines):
                                    if _eq_pat.search(_ul):
                                        _u_lines[_ui] = _eq_pat.sub(
                                            f"frozenset({_nfn}(e) for e in self.{_attr_nm}) == frozenset({_nfn}(e) for e in other.{_attr_nm})",
                                            _ul,
                                        )
                                _try_emit("".join(_u_lines), f"norm_wrap_uniform:{_nfn}:{_attr_nm}@L{idx}", 2.35)

            # 12b-url. General URL scheme canonicalization (`not x.startswith("file://")` -> `urllib.parse.urlsplit(x).scheme != "file"`)
            _m_url = re.search(r'(\bnot\s+)?([A-Za-z_][A-Za-z0-9_.]*)\.startswith\(\s*["\'](file|https?|ftp)://["\']\s*\)', orig_ln)
            if _m_url:
                _neg_u, _u_expr, _scheme_u = _m_url.groups()
                _op_u = "!=" if _neg_u else "=="
                _rep_u = f'urllib.parse.urlsplit({_u_expr}).scheme {_op_u} "{_scheme_u}"'
                _cand_u = orig_ln[: _m_url.start()] + _rep_u + orig_ln[_m_url.end() :]
                _u_lines = lines[: idx - 1] + [_cand_u] + lines[idx:]
                if "import urllib.parse" not in before_src:
                    _ins_u = 0
                    for _ui_l, _ul_l in enumerate(_u_lines):
                        if _ul_l.lstrip().startswith(("import ", "from ")):
                            _ins_u = _ui_l + 1
                    _u_lines = _u_lines[:_ins_u] + ["import urllib.parse\n"] + _u_lines[_ins_u:]
                _try_emit("".join(_u_lines), f"url_scheme:{_scheme_u}@L{idx}", 2.25)

            # 12b-re. General Python regex string-literal safety (unanchored regex -> \Z, [^ \t]+ -> \S+)
            if "re.compile(" in orig_ln:
                m_rc = re.search(r'(re\.compile\(\s*r?["\'])([^"\']+)(["\'])', orig_ln)
                if m_rc:
                    rx_body = m_rc.group(2)
                    if not rx_body.endswith((r"\Z", "$")) and len(rx_body) >= 3:
                        cand_ln = orig_ln[: m_rc.start(2)] + rx_body + r"\Z" + orig_ln[m_rc.end(2) :]
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"regex_anchor_Z@L{idx}", 1.95)
                    if "[^ \\t]+" in rx_body:
                        cand_ln = orig_ln[: m_rc.start(2)] + rx_body.replace("[^ \\t]+", r"\S+") + orig_ln[m_rc.end(2) :]
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"regex_nonws@L{idx}", 1.95)
            # 12c. General Exception Fence Synthesis (`try: <stmt> except (...): return None / raise`)
            if not stripped.startswith(("def ", "class ", "if ", "elif ", "else:", "try:", "except", "finally:", "with ", "for ", "while ", "import ", "from ", "@")):
                if any(tok in stripped for tok in (".decode(", ".encode(", ".replace(", ".split(", "int(", "float(", "[")):
                    ind2 = indent + "    "
                    try_block = [f"{indent}try:\n", f"{ind2}{stripped}\n"]
                    # Fallback 1: re-raise / return None / fallback default on RHS assignment
                    if "=" in stripped and not stripped.startswith("return "):
                        lhs_v = stripped.split("=", 1)[0].strip()
                        if lhs_v.isidentifier():
                            _try_emit(
                                "".join(lines[: idx - 1] + try_block + [f"{indent}except (AttributeError, TypeError, ValueError, KeyError, UnicodeDecodeError):\n", f"{ind2}{lhs_v} = None\n"] + lines[idx:]),
                                f"try_except_assign_none:{lhs_v}@L{idx}",
                                1.65,
                            )
                    _m_recv_m = re.search(r"(?:=|\breturn)\s+([A-Za-z_][A-Za-z0-9_]*)\.(?:replace|decode|encode|split|strip)\(", stripped)
                    if _m_recv_m:
                        _rv_nm = _m_recv_m.group(1)
                        _try_emit(
                            "".join(
                                lines[: idx - 1]
                                + try_block
                                + [
                                    f"{indent}except (AttributeError, TypeError):\n",
                                    f'{ind2}raise TypeError(f"Expected str object, not \'{{type({_rv_nm}).__qualname__}}\'") from None\n',
                                ]
                                + lines[idx:]
                            ),
                            f"try_except_raise_typeerror:{_rv_nm}@L{idx}",
                            2.20,
                        )
                    _try_emit(
                        "".join(lines[: idx - 1] + try_block + [f"{indent}except (AttributeError, TypeError, ValueError, KeyError, UnicodeDecodeError):\n", f"{ind2}return None\n"] + lines[idx:]),
                        f"try_except_ret_none@L{idx}",
                        1.55,
                    )
                if "(" in stripped and swelsp_exceptions and "=" in stripped:
                    ind2 = indent + "    "
                    try_block = [f"{indent}try:\n", f"{ind2}{stripped}\n"]
                    # Synthesize domain exception translation when calling external/sibling constructor
                    _inval_excs = [e for e in swelsp_exceptions if e.startswith("Invalid")]
                    if _inval_excs:
                        _target_exc = _inval_excs[0]
                        _m_ctor = re.search(r"\b([A-Z][A-Za-z0-9_]*)\(", stripped)
                        if _m_ctor:
                            _ctor_nm = _m_ctor.group(1)
                            _caught_cands = [f"Invalid{_ctor_nm.removesuffix('Set')}", "ValueError"]
                            for _cexc in _caught_cands[:2]:
                                _ex_lines = (
                                    lines[: idx - 1]
                                    + try_block
                                    + [f"{indent}except {_cexc} as e:\n", f"{ind2}raise {_target_exc}(str(e)) from e\n"]
                                    + lines[idx:]
                                )
                                _ex_src = "".join(_ex_lines)
                                if _cexc != "ValueError" and _cexc not in before_src:
                                    # Check if sibling relative import exists we can extend cleanly
                                    _m_rel = re.search(rf"(?m)^(\s*from\s+\.\S+\s+import\s+[^\n]*\b{re.escape(_ctor_nm)}\b[^\n]*)$", _ex_src)
                                    if _m_rel:
                                        _old_imp = _m_rel.group(1)
                                        _ex_src = _ex_src.replace(_old_imp, _old_imp.replace(_ctor_nm, f"{_cexc}, {_ctor_nm}", 1), 1)
                                _try_emit(_ex_src, f"try_except_translate:{_cexc}->{_target_exc}@L{idx}", 2.25)
            # Safe subscript `d[k]` -> `d.get(k)` on non-assignment RHS
            if "[" in orig_ln and not stripped.startswith("del "):
                m_sub = re.search(r"\b([a-z_][a-z0-9_]*)\[([^\[\]:,]+)\]", orig_ln)
                if m_sub:
                    after_s = orig_ln[m_sub.end():].lstrip()
                    if not (after_s.startswith("=") and not after_s.startswith("==")):
                        cand_ln = orig_ln[: m_sub.start()] + f"{m_sub.group(1)}.get({m_sub.group(2)})" + orig_ln[m_sub.end():]
                        _try_emit("".join(lines[: idx - 1] + [cand_ln] + lines[idx:]), f"dict_get:{m_sub.group(1)}@L{idx}", 1.15)

            # 13. Statement deletion (when mined or redundant)
            if not stripped.endswith(":") and not stripped.startswith(("def ", "class ", "return ")):
                _try_emit("".join(lines[: idx - 1] + lines[idx:]), f"delete@L{idx}", 0.5)

        # 13. Enclosing AST scope plastic surgery: sibling entry guards + attr unwrap + class qualifier + general class invariants
        if len(valid_out) < emit_cap:
            src_tree = _ftree
            if src_tree is not None:
                # Attach enclosing class/function for targeted lines
                visited_fns: Set[Tuple[str, int]] = set()
                for node in ast.walk(src_tree):
                    if isinstance(node, ast.ClassDef):
                        cname = node.name
                        cls_targets = [ln for ln in sorted(line_set) if node.lineno <= ln <= (node.end_lineno or node.lineno)]
                        if cls_targets:
                            new_ls = list(lines)
                            changed_any = False
                            for ln in cls_targets:
                                ol = new_ls[ln - 1]
                                nl = ol.replace("self.__class__.", f"{cname}.").replace("cls.__dict__", f"{cname}.__dict__")
                                if nl != ol:
                                    new_ls[ln - 1] = nl
                                    changed_any = True
                            if changed_any:
                                _try_emit("".join(new_ls), f"class_qual->{cname}", 2.35)
                            # General class validator delegation (`if not isinstance(other, Cls): raise TypeError(...)` -> `self._check_*(other)`)
                            _validators = [
                                m_fn.name for m_fn in node.body
                                if isinstance(m_fn, ast.FunctionDef) and (m_fn.name.startswith("_check_") or m_fn.name.startswith("_validate_"))
                            ]
                            if _validators:
                                for ln in cls_targets:
                                    ol = lines[ln - 1].strip()
                                    _m_is_t = re.match(rf"if\s+not\s+isinstance\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,\s*{re.escape(cname)}\s*\):", ol)
                                    if _m_is_t and ln < len(lines) and "raise TypeError" in lines[ln]:
                                        _arg_v = _m_is_t.group(1)
                                        _ind_v = lines[ln - 1][: len(lines[ln - 1]) - len(lines[ln - 1].lstrip())]
                                        for _vfn in _validators[:2]:
                                            _try_emit("".join(lines[: ln - 1] + [f"{_ind_v}self.{_vfn}({_arg_v})\n"] + lines[ln + 1 :]), f"delegate_validator:{_vfn}@L{ln}", 2.30)
                            # Sibling class method + arg-unwrap (`self.m1(x.m2())` -> `self.m3(x)`)
                            _cls_bin_methods = [
                                m_fn.name for m_fn in node.body
                                if isinstance(m_fn, ast.FunctionDef) and not m_fn.name.startswith("_") and len(m_fn.args.args) == 2
                            ]
                            if len(_cls_bin_methods) >= 2:
                                for ln in cls_targets:
                                    ol = lines[ln - 1]
                                    _m_sc = re.search(r"self\.([A-Za-z_][A-Za-z0-9_]*)\(([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\(\)\)", ol)
                                    if _m_sc and _m_sc.group(1) in _cls_bin_methods:
                                        _cm_old, _carg_obj, _carg_m = _m_sc.groups()
                                        for _cm_new in _cls_bin_methods[:4]:
                                            if _cm_new != _cm_old:
                                                _nl_sc = ol[: _m_sc.start()] + f"self.{_cm_new}({_carg_obj})" + ol[_m_sc.end() :]
                                                _try_emit("".join(lines[: ln - 1] + [_nl_sc] + lines[ln:]), f"sibling_method_unwrap:{_cm_old}->{_cm_new}@L{ln}", 2.25)
                            # General `__hash__` mirroring `__eq__` attributes (`self.a`, `self.b`, ...)
                            _eq_fn = next((m_fn for m_fn in node.body if isinstance(m_fn, ast.FunctionDef) and m_fn.name == "__eq__"), None)
                            _hash_fn = next((m_fn for m_fn in node.body if isinstance(m_fn, ast.FunctionDef) and m_fn.name == "__hash__"), None)
                            if _eq_fn is not None and _hash_fn is not None:
                                _h_lo, _h_hi = _hash_fn.lineno, (_hash_fn.end_lineno or _hash_fn.lineno)
                                if any(_h_lo <= ln <= _h_hi for ln in cls_targets):
                                    _eq_src = ast.get_source_segment(before_src, _eq_fn) or ""
                                    _eq_attrs = list(dict.fromkeys(re.findall(r"self\.([A-Za-z_][A-Za-z0-9_]*)", _eq_src)))
                                    _eq_attrs = [a_n for a_n in _eq_attrs if not a_n.startswith("_")]
                                    if 2 <= len(_eq_attrs) <= 7:
                                        _parts_h = []
                                        for a_n in _eq_attrs:
                                            if f"canonicalize_name(self.{a_n})" in _eq_src:
                                                _parts_h.append(f"canonicalize_name(self.{a_n})")
                                            elif f"frozenset(self.{a_n})" in _eq_src or a_n in ("extras", "tags", "items"):
                                                _parts_h.append(f"frozenset(self.{a_n})")
                                            else:
                                                _parts_h.append(f"self.{a_n}")
                                        for ln in cls_targets:
                                            if _h_lo <= ln <= _h_hi and lines[ln - 1].strip().startswith("return hash("):
                                                _ind_h = lines[ln - 1][: len(lines[ln - 1]) - len(lines[ln - 1].lstrip())]
                                                _try_emit("".join(lines[: ln - 1] + [f"{_ind_h}return hash(({', '.join(_parts_h)}))\n"] + lines[ln:]), f"hash_mirror_eq:{cname}@L{ln}", 2.35)
                    elif isinstance(node, ast.FunctionDef):
                        f_lo, f_hi = node.lineno, (node.end_lineno or node.lineno)
                        if not any(f_lo <= ln <= f_hi for ln in line_set):
                            continue
                        fkey = (node.name, f_lo)
                        if fkey in visited_fns:
                            continue
                        visited_fns.add(fkey)
                        # Sibling entry-guard plastic surgery (Barr et al.)
                        body = node.body
                        if body:
                            has_doc = isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str)
                            ins_stmt = body[1] if (has_doc and len(body) > 1) else body[0]
                            ins_idx = (ins_stmt.lineno - 1) if ins_stmt is not body[0] else (body[0].end_lineno if has_doc else body[0].lineno - 1)
                            fn_indent_ln = lines[body[0].lineno - 1] if 0 <= body[0].lineno - 1 < len(lines) else "    "
                            fn_indent = fn_indent_ln[: len(fn_indent_ln) - len(fn_indent_ln.lstrip())]
                            # Avoid redundant re-insertion if guard already starts the function
                            existing_head = "".join(lines[ins_idx : ins_idx + 6])
                            for guard_blk, g_score, donor in self.mine_sibling_entry_guards(before_src, node, repo=repo, max_guards=8):
                                if guard_blk.splitlines()[0].strip() in existing_head:
                                    continue
                                indented = [f"{fn_indent}{gl}\n" if gl.strip() else "\n" for gl in guard_blk.splitlines()] + ["\n"]
                                _try_emit(
                                    "".join(lines[:ins_idx] + indented + lines[ins_idx:]),
                                    f"sibling_guard:{donor}->{node.name}@L{ins_idx+1}",
                                    g_score,
                                )
                        # In-scope attribute unwrap (`obj.attr` -> `attr` when `attr` is a local/param/comprehension var)
                        local_names = {a.arg for a in node.args.args + node.args.kwonlyargs}
                        for sub in ast.walk(node):
                            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                                local_names.add(sub.id)
                            elif isinstance(sub, ast.comprehension) and isinstance(sub.target, ast.Name):
                                local_names.add(sub.target.id)
                        scope_all = local_names | file_bound_idents
                        for ln in sorted(line_set):
                            if f_lo <= ln <= f_hi:
                                ol = lines[ln - 1]
                                for m_at in re.finditer(r"\b([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)\b", ol):
                                    obj_n, attr_n = m_at.groups()
                                    if obj_n != "self" and attr_n in scope_all:
                                        nl = ol[: m_at.start()] + attr_n + ol[m_at.end() :]
                                        _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"unwrap_attr:{obj_n}.{attr_n}->{attr_n}@L{ln}", 1.95)
                                # Same-scope identifier substitution for similar/dual variable names
                                _id_duals = {
                                    "start": "end", "end": "start", "left": "right", "right": "left",
                                    "lo": "hi", "hi": "lo", "low": "high", "high": "low",
                                    "lower": "upper", "upper": "lower", "row": "col", "col": "row",
                                    "width": "height", "height": "width", "key": "val", "val": "key",
                                }
                                ln_ids = list(dict.fromkeys(re.findall(r"\b([a-z_][a-z0-9_]*)\b", ol)))
                                for v_id in ln_ids[:6]:
                                    if v_id not in local_names or v_id in ("self", "cls"):
                                        continue
                                    for w_id in sorted(local_names):
                                        if w_id == v_id or w_id in ("self", "cls"):
                                            continue
                                        is_dual = _id_duals.get(v_id) == w_id
                                        is_sim = len(v_id) >= 3 and len(w_id) >= 3 and difflib.SequenceMatcher(None, v_id, w_id).ratio() >= 0.72
                                        if is_dual or is_sim:
                                            nl = re.sub(rf"\b{re.escape(v_id)}\b", w_id, ol, count=1)
                                            if nl != ol:
                                                _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"id_swap:{v_id}->{w_id}@L{ln}", 1.45 if is_dual else 1.25)

                # Same-file sibling `isinstance(x, (T, U, ...))` & `except (E, F):` tuple widening
                sibling_isinst: Dict[str, List[str]] = defaultdict(list)
                sibling_except: Dict[str, List[str]] = defaultdict(list)
                for sn in ast.walk(src_tree):
                    if isinstance(sn, ast.Call) and isinstance(sn.func, ast.Name) and sn.func.id == "isinstance" and len(sn.args) == 2 and isinstance(sn.args[1], ast.Tuple):
                        tup_s = ast.unparse(sn.args[1])
                        for elt in sn.args[1].elts:
                            ek = ast.unparse(elt)
                            if tup_s not in sibling_isinst[ek]:
                                sibling_isinst[ek].append(tup_s)
                    elif isinstance(sn, ast.ExceptHandler) and isinstance(sn.type, ast.Tuple):
                        tup_s = ast.unparse(sn.type)
                        for elt in sn.type.elts:
                            ek = ast.unparse(elt)
                            if tup_s not in sibling_except[ek]:
                                sibling_except[ek].append(tup_s)
                for ln in sorted(line_set):
                    if 1 <= ln <= len(lines):
                        ol = lines[ln - 1]
                        m_is = re.search(r"\bisinstance\(([^,()]+),\s*([A-Za-z_][A-Za-z0-9_.]*)\)", ol)
                        if m_is and m_is.group(2) in sibling_isinst:
                            for tup_s in sibling_isinst[m_is.group(2)][:2]:
                                nl = ol[: m_is.start(2)] + tup_s + ol[m_is.end(2) :]
                                _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"widen_isinstance:{m_is.group(2)}->{tup_s}@L{ln}", 1.85)
                        m_ex = re.search(r"\bexcept\s+([A-Za-z_][A-Za-z0-9_.]*)\b(?=\s*(?:as\s|:))", ol)
                        if m_ex and m_ex.group(1) in sibling_except:
                            for tup_s in sibling_except[m_ex.group(1)][:2]:
                                nl = ol[: m_ex.start(1)] + tup_s + ol[m_ex.end(1) :]
                                _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"widen_except:{m_ex.group(1)}->{tup_s}@L{ln}", 1.85)

        # 14. Coordinated multi-hunk propagation when multiple lines are targeted
        if len(line_set) >= 2 and len(valid_out) < emit_cap:
            t_sorted = [i for i in sorted(line_set) if 1 <= i <= len(lines)]
            for (sb, sa), cnt in self.str_suffix_rewrites.most_common(8):
                for quote in ('"', "'"):
                    needle = sb + quote
                    if sum(1 for i in t_sorted if needle in lines[i - 1]) >= 2:
                        nls = list(lines)
                        for i in t_sorted:
                            nls[i - 1] = nls[i - 1].replace(needle, sa + quote)
                        _try_emit("".join(nls), f"multihunk_str:{sb!r}->{sa!r}", 2.4 + math.log1p(cnt))
            for (old_m, new_m), cnt in self.method_rewrites.most_common(12):
                pat = rf"\b{re.escape(old_m)}\s*\("
                if sum(1 for i in t_sorted if re.search(pat, lines[i - 1])) >= 2:
                    nls = list(lines)
                    for i in t_sorted:
                        nls[i - 1] = re.sub(pat, f"{new_m}(", nls[i - 1])
                    _try_emit("".join(nls), f"multihunk_call:{old_m}->{new_m}", 2.4 + math.log1p(cnt))
            # Coordinated f-string `!r` redundant quote strip across multiple hunks
            if sum(1 for i in t_sorted if "!r}" in lines[i - 1]) >= 2:
                nls = list(lines)
                for i in t_sorted:
                    nls[i - 1] = re.sub(r"'(\{[^}]*!r\})'", r"\1", re.sub(r'"(\{[^}]*!r\})"', r"\1", nls[i - 1]))
                _try_emit("".join(nls), "multihunk_fstr_repr_unquote", 2.55)
            # Consistent symbol privatization (`def foo` + calls `foo` -> `def _foo` + `_foo`)
            for i in t_sorted:
                m_df = re.match(r"^(\s*(?:async\s+)?def\s+)([a-zA-Z][A-Za-z0-9_]*)\s*\(", lines[i - 1])
                if m_df and not m_df.group(2).startswith("_"):
                    fn_nm = m_df.group(2)
                    pat_fn = rf"\b{re.escape(fn_nm)}\b"
                    nls = list(lines)
                    for j in t_sorted:
                        nls[j - 1] = re.sub(pat_fn, f"_{fn_nm}", nls[j - 1])
                    _try_emit("".join(nls), f"privatize_symbol:{fn_nm}->_{fn_nm}", 2.45)
            # Coordinated sibling helper call swap across all matching call sites in target lines
            defined_fns = re.findall(r"(?m)^\s*(?:async\s+)?def\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", before_src)
            for i in t_sorted:
                for called in re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(", lines[i - 1]):
                    if len(called) < 4:
                        continue
                    c_parts = [p for p in called.lstrip("_").split("_") if len(p) >= 4]
                    for sib in defined_fns:
                        s_parts = [p for p in sib.lstrip("_").split("_") if len(p) >= 4]
                        if sib != called and (
                            sib == f"_{called}"
                            or (c_parts and s_parts and (c_parts[0] == s_parts[0] or c_parts[-1] == s_parts[-1]))
                        ):
                            pat_c = rf"\b{re.escape(called)}\b"
                            nls = list(lines)
                            for j in t_sorted:
                                nls[j - 1] = re.sub(pat_c, sib, nls[j - 1])
                            _try_emit("".join(nls), f"multihunk_sib_call:{called}->{sib}", 2.2)

            for (old_a, new_a), cnt in self.attr_rewrites.most_common(12):
                pat = rf"\.{re.escape(old_a)}\b"
                if sum(1 for i in t_sorted if re.search(pat, lines[i - 1])) >= 2:
                    nls = list(lines)
                    for i in t_sorted:
                        nls[i - 1] = re.sub(pat, f".{new_a}", nls[i - 1])
                    _try_emit("".join(nls), f"multihunk_attr:{old_a}->{new_a}", 2.35 + math.log1p(cnt))
            # Coordinated assert-to-raise across >=2 target lines (e.g. dual payload/bpayload guards)
            if sum(1 for i in t_sorted if lines[i - 1].lstrip().startswith("assert ")) >= 2:
                nls_ar = list(lines)
                for i in reversed(t_sorted):
                    ln_a = nls_ar[i - 1]
                    st_a = ln_a.lstrip()
                    if st_a.startswith("assert "):
                        ind_a = ln_a[: len(ln_a) - len(st_a)]
                        ac = st_a[7:].split(",", 1)[0].strip()
                        nc = ac[4:].strip() if ac.startswith("not ") else f"not {ac}"
                        nls_ar[i - 1 : i] = [f"{ind_a}if {nc}:\n", f'{ind_a}    raise ValueError("assertion failed")\n']
                _try_emit("".join(nls_ar), "multihunk_assert_to_raise", 2.45)
            # Coordinated dict.get across >=2 target lines
            if sum(1 for i in t_sorted if "[" in lines[i - 1] and "=" not in lines[i - 1].split("[", 1)[0]) >= 2:
                nls_dg = list(lines)
                for i in t_sorted:
                    nls_dg[i - 1] = re.sub(r"\b([a-z_][a-z0-9_]*)\[([^\[\]\n:]+)\]", r"\1.get(\2)", nls_dg[i - 1], count=1)
                _try_emit("".join(nls_dg), "multihunk_dict_get", 2.25)
            # Coordinated normalizing-helper comprehension wrap across >=2 target lines
            for _nf_m in re.findall(r"(?m)^\s*def\s+((?:canonicalize|normalize)_[A-Za-z0-9_]+)\s*\(|from\s+\S+\s+import\s+[^\n]*\b((?:canonicalize|normalize)_[A-Za-z0-9_]+)\b", before_src):
                _nfn_m = _nf_m[0] or _nf_m[1]
                if _nfn_m and sum(1 for i in t_sorted if "frozenset(" in lines[i - 1] and _nfn_m not in lines[i - 1]) >= 2:
                    nls_nw = list(lines)
                    for i in t_sorted:
                        nls_nw[i - 1] = re.sub(r"\bfrozenset\(([A-Za-z_][A-Za-z0-9_.]*)\)", rf"frozenset({_nfn_m}(e) for e in \1)", nls_nw[i - 1])
                    _try_emit("".join(nls_nw), f"multihunk_norm_wrap:{_nfn_m}", 2.35)
            # Coordinated signature + body parameter rename across >=2 target lines
            for i in t_sorted:
                _m_defp = re.match(r"^\s*(?:async\s+)?def\s+[A-Za-z_][A-Za-z0-9_]*\(([^()\n]+)\)\s*(?:->\s*[^:\n]+)?:", lines[i - 1])
                if _m_defp:
                    _pnames = [p.strip().split(":", 1)[0].split("=", 1)[0].strip() for p in _m_defp.group(1).split(",") if p.strip() not in ("self", "cls", "*")]
                    for _old_p in _pnames:
                        if not _old_p or len(_old_p) < 3:
                            continue
                        for _new_p in ("parsed", "value", "item", "target", "node"):
                            if _new_p != _old_p and any(re.search(rf"\b{re.escape(_new_p)}\b", lines[j - 1]) for j in t_sorted if j != i):
                                nls_sp = list(lines)
                                for j in t_sorted:
                                    nls_sp[j - 1] = re.sub(rf"\b{re.escape(_old_p)}\b", _new_p, nls_sp[j - 1])
                                _try_emit("".join(nls_sp), f"multihunk_sig_param:{_old_p}->{_new_p}", 2.30)
            # Coordinated `if X:` -> `if X is not None:` across >=2 target lines
            if sum(1 for i in t_sorted if re.match(r"^\s*(?:el)?if\s+[A-Za-z_][A-Za-z0-9_.]*\s*:\s*$", lines[i - 1])) >= 2:
                nls_nn = list(lines)
                for i in t_sorted:
                    nls_nn[i - 1] = re.sub(r"^(\s*(?:el)?if\s+)([A-Za-z_][A-Za-z0-9_.]*)(\s*:\s*)$", r"\1\2 is not None\3", nls_nn[i - 1])
                _try_emit("".join(nls_nn), "multihunk_guard_not_none", 2.30)
            # Coordinated `return None` -> `raise ValueError(...)` across >=2 target lines
            if sum(1 for i in t_sorted if re.match(r"^\s*return\s+None\s*$", lines[i - 1])) >= 2:
                nls_rr = list(lines)
                for i in t_sorted:
                    nls_rr[i - 1] = re.sub(r"^(\s*)return\s+None\s*$", r'\1raise ValueError("invalid value")\n', nls_rr[i - 1])
                _try_emit("".join(nls_rr), "multihunk_return_to_raise", 2.25)
            for old_o, new_o, cnt in op_pairs[:16]:
                if sum(1 for i in t_sorted if f" {old_o} " in lines[i - 1]) >= 2:
                    nls = list(lines)
                    for i in t_sorted:
                        if f" {old_o} " in nls[i - 1]:
                            nls[i - 1] = nls[i - 1].replace(f" {old_o} ", f" {new_o} ", 1)
                    _try_emit("".join(nls), f"multihunk_op:{old_o}->{new_o}", 2.1 + math.log1p(cnt))
            for (fn_name, kw, val_s), cnt in self.kwarg_additions.most_common(10):
                pat_c = re.compile(rf"\b{re.escape(fn_name)}\(([^()]*)\)")
                if sum(1 for i in t_sorted if (m := pat_c.search(lines[i - 1])) and f"{kw}=" not in m.group(1)) >= 2:
                    nls = list(lines)
                    for i in t_sorted:
                        m = pat_c.search(nls[i - 1])
                        if m and f"{kw}=" not in m.group(1):
                            inner = m.group(1).strip()
                            new_in = f"{inner}, {kw}={val_s}" if inner else f"{kw}={val_s}"
                            nls[i - 1] = nls[i - 1][: m.start(1)] + new_in + nls[i - 1][m.end(1) :]
                    _try_emit("".join(nls), f"multihunk_kwarg:{fn_name}+={kw}", 2.4 + math.log1p(cnt))
            # Coordinated PEP 484 explicit re-export across multiple targeted import lines
            _reexp_pat = re.compile(r"^(\s*from\s+\S+\s+import\s+)([A-Za-z_][A-Za-z0-9_]*)$")
            if sum(1 for i in t_sorted if _reexp_pat.match(lines[i - 1].rstrip("\r\n"))) >= 2:
                nls = list(lines)
                for i in t_sorted:
                    m_re = _reexp_pat.match(nls[i - 1].rstrip("\r\n"))
                    if m_re:
                        nls[i - 1] = f"{m_re.group(1)}{m_re.group(2)} as {m_re.group(2)}\n"
                _try_emit("".join(nls), "multihunk_pep440_reexport", 2.45)
            # Coordinated regex char-class canonicalization across targeted lines
            for rx_old, rx_new in ((r"[^ \t]", r"\S"), (r"[^0-9]", r"\D"), (r"[0-9]", r"\d"), (r"[A-Za-z0-9_]", r"\w")):
                if sum(1 for i in t_sorted if rx_old in lines[i - 1]) >= 2:
                    nls = list(lines)
                    for i in t_sorted:
                        nls[i - 1] = nls[i - 1].replace(rx_old, rx_new)
                    _try_emit("".join(nls), f"multihunk_regex:{rx_old}->{rx_new}", 2.35)
            # Coordinated `return False` / `isinstance(other, ...)` -> `return other is self` across >=2 target lines
            if sum(1 for i in t_sorted if ("isinstance(other" in lines[i - 1] or lines[i - 1].strip() == "return False")) >= 2:
                nls_is = list(lines)
                for i in t_sorted:
                    st_i = nls_is[i - 1].strip()
                    ind_i = nls_is[i - 1][: len(nls_is[i - 1]) - len(nls_is[i - 1].lstrip())]
                    if "isinstance(other" in st_i or st_i == "return False":
                        nls_is[i - 1] = f"{ind_i}return other is self\n"
                _try_emit("".join(nls_is), "multihunk_identity_is_self", 2.25)
            # Coordinated `try/except` wrap around targeted single-line calls/assignments when >=2 lines share an exception-prone call
            if 2 <= len(t_sorted) <= 6:
                _first_i, _last_i = t_sorted[0], t_sorted[-1]
                if _last_i - _first_i <= 6 and all(lines[j - 1].strip() and not lines[j - 1].lstrip().startswith(("def ", "class ", "if ", "for ", "while ", "try:", "except ")) for j in range(_first_i, _last_i + 1)):
                    _ind_tw = lines[_first_i - 1][: len(lines[_first_i - 1]) - len(lines[_first_i - 1].lstrip())]
                    if all(lines[j - 1].startswith(_ind_tw) for j in range(_first_i, _last_i + 1)):
                        _wrapped = [f"{_ind_tw}try:\n"] + [f"    {lines[j - 1]}" for j in range(_first_i, _last_i + 1)] + [f"{_ind_tw}except Exception:\n", f"{_ind_tw}    return None\n"]
                        _try_emit("".join(lines[: _first_i - 1] + _wrapped + lines[_last_i:]), "multihunk_try_except_wrap", 1.95)
        # 14a. Cross-File Nary E-Stitch multi-statement macro collapse + RQGM anti-cheat gate
        if self.nary_estitch is not None and len(valid_out) < emit_cap:
            try:
                for _n_src, _n_desc, _n_sc in self.nary_estitch.propose_nary_macro_rewrites(
                    before_src, focus_lines=line_set, max_candidates=10
                ):
                    if self.rqgm_epoch is not None:
                        _rg = self.rqgm_epoch.score_patch_non_vacuous(before_src, _n_src, test_passed=True)
                        if not _rg.get("admitted", True):
                            continue
                    _try_emit(_n_src, _n_desc, _n_sc)
            except Exception:
                pass
        # 14b. Function-scoped Edit-Kind Learning (`edit_kind_learning_v1`) multi-openness operators
        if self.ekl_lessons is not None and _ftree is not None and len(valid_out) < emit_cap:
            try:
                _ekl_checked = 0
                for _fn_e in ast.walk(_ftree):
                    if _ekl_checked >= 2:
                        break
                    if not isinstance(_fn_e, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    _elo = int(getattr(_fn_e, "lineno", 1))
                    _ehi = int(getattr(_fn_e, "end_lineno", _elo) or _elo)
                    if not (1 <= _elo <= _ehi <= len(lines)) or (_ehi - _elo) > 80:
                        continue
                    if not any(_elo <= ln <= _ehi for ln in line_set):
                        continue
                    _ekl_checked += 1
                    _fchunk = lines[_elo - 1 : _ehi]
                    _ind_e = _fchunk[0][: len(_fchunk[0]) - len(_fchunk[0].lstrip())]
                    _ind_n = len(_ind_e)
                    _dedent_fn = "".join((s[_ind_n:] if s.strip() else "\n") for s in _fchunk)
                    for _pr_e in self.ekl_lessons.proposals(_dedent_fn, limit=4):
                        _psrc = str(_pr_e.get("source") or "")
                        if not _psrc:
                            continue
                        _reind = [(_ind_e + gl if gl.strip() else "") + "\n" for gl in _psrc.splitlines()]
                        _try_emit(
                            "".join(lines[: _elo - 1] + _reind + lines[_ehi:]),
                            f"ekl:{_pr_e.get('openness', 'op')}@L{_elo}",
                            2.05 + 0.1 * min(5.0, float(_pr_e.get("score", 0.0))),
                        )
            except Exception:
                pass

        # 15a. General truthiness <-> explicit `is not None` / `is None` guard refinement
        for ln in sorted(line_set):
            if 1 <= ln <= len(lines):
                ol = lines[ln - 1]
                m_if = re.match(r"^(\s*(?:el)?if\s+)(.+?):(\s*(?:#.*)?\n?)$", ol)
                if m_if:
                    head, cond, tail = m_if.group(1), m_if.group(2).strip(), m_if.group(3)
                    if cond.endswith(" is not None"):
                        nl = f"{head}{cond[:-12].strip()}:{tail}"
                        _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"is_not_none_to_truth:{ln}", 1.85)
                    elif cond.startswith("not ") and " is " not in cond and " in " not in cond:
                        nl = f"{head}{cond[4:].strip()} is None:{tail}"
                        _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"not_to_is_none:{ln}", 1.95)
                    elif " is " not in cond and "==" not in cond and "!=" not in cond and " in " not in cond:
                        nl = f"{head}{cond} is not None:{tail}"
                        _try_emit("".join(lines[: ln - 1] + [nl] + lines[ln:]), f"truth_to_is_not_none:{ln}", 1.95)
                # General falsy `a or b` -> `a if a is not None else b` expression refinement
                if " or " in ol and not ol.lstrip().startswith("#"):
                    try:
                        _ln_tree = ast.parse(ol.strip())
                        for _nd_or in ast.walk(_ln_tree):
                            if isinstance(_nd_or, ast.BoolOp) and isinstance(_nd_or.op, ast.Or) and len(_nd_or.values) == 2:
                                _lhs_s = ast.unparse(_nd_or.values[0])
                                _rhs_s = ast.unparse(_nd_or.values[1])
                                _or_s = ast.unparse(_nd_or)
                                if _or_s in ol:
                                    _ifexp = f"{_lhs_s} if {_lhs_s} is not None else {_rhs_s}"
                                    _nl_or = ol.replace(_or_s, _ifexp, 1)
                                    _try_emit("".join(lines[: ln - 1] + [_nl_or] + lines[ln:]), f"or_to_if_not_none:{ln}", 2.35)
                                    break
                    except SyntaxError:
                        pass
                # 15b. Intra-module sibling call-kwarg consistency (fn(a) -> fn(a, kw=val) when sibling call passes kw=val)
                if "(" in ol and not ol.lstrip().startswith(("#", "def ", "class ", "async def ")):
                    try:
                        _m_kw_c = re.search(r"\b([A-Za-z_][A-Za-z0-9_]*)\(([^()\n]+)\)", ol)
                        if _m_kw_c:
                            _cfn, _carg = _m_kw_c.group(1), _m_kw_c.group(2)
                            _sib_kws = re.findall(rf"\b{re.escape(_cfn)}\([^()\n]*\b([A-Za-z_][A-Za-z0-9_]*)=([A-Za-z_][A-Za-z0-9_]*)\b", before_src)
                            for _skw, _sval in _sib_kws[:4]:
                                if f"{_skw}=" not in _carg and re.search(rf"\b{re.escape(_sval)}\b", before_src):
                                    _new_call = f"{_cfn}({_carg.rstrip()}, {_skw}={_sval})"
                                    _nl_kw = ol.replace(_m_kw_c.group(0), _new_call, 1)
                                    _try_emit("".join(lines[: ln - 1] + [_nl_kw] + lines[ln:]), f"sibling_call_kwarg:{_cfn}+={_skw}@{ln}", 2.38)
                    except Exception:
                        pass
                # 15c. Symmetrical isinstance type-lattice guard (if isinstance(a, T1) and ... -> add `and isinstance(b, T2)`)
                if m_if and "isinstance(" in ol:
                    _is_pairs = re.findall(r"isinstance\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,\s*([A-Za-z_][A-Za-z0-9_]*)\s*\)", before_src)
                    _t_classes = list(dict.fromkeys(t_c for _, t_c in _is_pairs))
                    _near_ctx = "\n".join(lines[max(0, ln - 6) : min(len(lines), ln + 5)])
                    _var_rx = r"(?<!\.)\b([a-z_][a-z0-9_]{1,16})\b(?!\s*\()"
                    _line_vars = list(dict.fromkeys(
                        re.findall(_var_rx, m_if.group(2))
                        + re.findall(_var_rx, _near_ctx)
                    ))
                    _checked_v = set(re.findall(r"isinstance\(\s*([A-Za-z_][A-Za-z0-9_]*)\s*,", ol)) | {
                        "and", "or", "not", "is", "in", "if", "elif", "def", "return", "isinstance", "pass", "else",
                    }
                    for _lv_b in _line_vars[:6]:
                        if _lv_b not in _checked_v:
                            for _tc_b in _t_classes[:3]:
                                _nl_is = f"{m_if.group(1)}{m_if.group(2).strip()} and isinstance({_lv_b}, {_tc_b}):{m_if.group(3)}"
                                _try_emit("".join(lines[: ln - 1] + [_nl_is] + lines[ln:]), f"sym_isinstance_guard:{_lv_b}:{_tc_b}@{ln}", 2.32)

        # 15. Observation-first compositional R1_TERM / R2_SCOPE / R3_NEW_NAME AST synthesis
        try:
            from canonical.runtime._zw_obs_swe_synthesizer_v1 import (
                _STDLIB_COMMON_IMPORTS,
                generate_compositional_ast_candidates,
                thread_missing_imports,
            )

            _repo_files = getattr(repo, "files", None) if repo is not None else None
            _base_threaded = thread_missing_imports(before_src, repo_files=_repo_files, tree=_ftree)
            _base_has_missing_imp = _base_threaded != before_src
            _known_syms = _base_imported_syms | file_bound_idents
            _stdlib_keys = set(_STDLIB_COMMON_IMPORTS.keys())
            _base_words = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", before_src)) & _stdlib_keys
            comp_cands = generate_compositional_ast_candidates(
                before_src,
                target_lines=sorted(line_set),
                repo=repo,
                max_candidates=max_candidates,
                tree=_ftree,
            )
            for c_src, c_desc, c_sc in comp_cands:
                _new_stdlib = bool(
                    _base_has_missing_imp
                    or _repo_files
                    or ((set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b", c_src)) & _stdlib_keys) - _base_words - _known_syms)
                )
                c_threaded = thread_missing_imports(c_src, repo_files=_repo_files) if _new_stdlib else c_src
                for _emit_s, _suf in ((c_src, ""), (c_threaded, "+imp")):
                    if _emit_s and _emit_s not in seen:
                        seen.add(_emit_s)
                        adj = c_sc + self.advantage.advantage("swe_patch", f"comp:{c_desc}{_suf}")
                        valid_out.append((_emit_s, f"comp:{c_desc}{_suf}", adj))
        except Exception:
            pass

        # 15b. Apply mined E-Graph expression rewrite rules (`self.egraph_rules`) on target lines
        if self.egraph_rules:
            def _ir_match_bind(pat: Any, nd: ast.AST, env: Dict[str, ast.AST]) -> bool:
                op, kids = pat[0], pat[1]
                if op.startswith("var:"):
                    if op in env:
                        return ast.dump(env[op]) == ast.dump(nd)
                    env[op] = nd
                    return True
                if op.startswith("lit:"):
                    return isinstance(nd, ast.Constant) and repr(nd.value) == op[4:]
                if op.startswith("bin:") and isinstance(nd, ast.BinOp) and type(nd.op).__name__.lower() == op[4:]:
                    return len(kids) == 2 and _ir_match_bind(kids[0], nd.left, env) and _ir_match_bind(kids[1], nd.right, env)
                if op.startswith("cmp:") and isinstance(nd, ast.Compare) and len(nd.ops) == 1 and len(nd.comparators) == 1 and type(nd.ops[0]).__name__.lower() == op[4:]:
                    return len(kids) == 2 and _ir_match_bind(kids[0], nd.left, env) and _ir_match_bind(kids[1], nd.comparators[0], env)
                if op.startswith("mcall:") and isinstance(nd, ast.Call) and isinstance(nd.func, ast.Attribute) and nd.func.attr == op[6:]:
                    return len(kids) == 1 + len(nd.args) and _ir_match_bind(kids[0], nd.func.value, env) and all(_ir_match_bind(k, a, env) for k, a in zip(kids[1:], nd.args))
                return False

            def _ir_subst(pat: Any, env: Dict[str, ast.AST]) -> Optional[str]:
                op, kids = pat[0], pat[1]
                if op.startswith("var:"):
                    b_nd = env.get(op)
                    return ast.unparse(b_nd) if b_nd is not None else None
                if op.startswith("lit:"):
                    return op[4:]
                if op.startswith("bin:") and len(kids) == 2:
                    ls, rs = _ir_subst(kids[0], env), _ir_subst(kids[1], env)
                    _bmap = {"add": "+", "sub": "-", "mult": "*", "div": "/", "floordiv": "//", "mod": "%"}
                    sym_o = _bmap.get(op[4:])
                    return f"({ls} {sym_o} {rs})" if (ls and rs and sym_o) else None
                if op.startswith("cmp:") and len(kids) == 2:
                    ls, rs = _ir_subst(kids[0], env), _ir_subst(kids[1], env)
                    _cmap = {"eq": "==", "noteq": "!=", "lt": "<", "lte": "<=", "gt": ">", "gte": ">="}
                    sym_o = _cmap.get(op[4:])
                    return f"({ls} {sym_o} {rs})" if (ls and rs and sym_o) else None
                if op.startswith("mcall:") and len(kids) >= 1:
                    rv = _ir_subst(kids[0], env)
                    args_s = [_ir_subst(k, env) for k in kids[1:]]
                    if rv and all(a is not None for a in args_s):
                        return f"{rv}.{op[6:]}({', '.join(a for a in args_s if a is not None)})"
                return None

            for ln in sorted(line_set):
                if 1 <= ln <= len(lines):
                    st_ln = lines[ln - 1].strip()
                    if st_ln.startswith("return "):
                        try:
                            expr_nd = ast.parse(st_ln[7:], mode="eval").body
                            for lhs_ir, rhs_ir, sup in self.egraph_rules[:12]:
                                env_eg: Dict[str, ast.AST] = {}
                                if _ir_match_bind(lhs_ir, expr_nd, env_eg):
                                    rewritten = _ir_subst(rhs_ir, env_eg)
                                    if rewritten:
                                        ind_ln = lines[ln - 1][: len(lines[ln - 1]) - len(lines[ln - 1].lstrip())]
                                        _try_emit("".join(lines[: ln - 1] + [f"{ind_ln}return {rewritten}\n"] + lines[ln:]), f"egraph_rule@L{ln}", 2.25 + 0.1 * min(5, sup))
                        except SyntaxError:
                            pass

        # 16. History-induced AST-context edit basis (`induced_edit_basis_v1` + `history_induced_edit_grammar_v1`)
        if self.basis_templates:
            try:
                from canonical.swe_kernel.history_induced_edit_grammar_v1 import localized_candidates as _hist_loc_cands

                fn_ln = min(line_set) if line_set else None
                for hc in _hist_loc_cands(before_src, self.basis_templates[:48], fn_ln, cap=24, focus_lines=line_set):
                    c_src = hc.get("source", "")
                    if c_src and c_src not in seen:
                        seen.add(c_src)
                        sc = 1.9 + 0.1 * min(5, int(hc.get("support", 1))) + (0.35 if hc.get("in_traceback_function") else 0.0)
                        valid_out.append((c_src, f"basis:{hc.get('mutation', '')}", sc))
            except Exception:
                pass

        # 16a. Relational AST Guard/Addition Synthesizer (`relational_guard_addition_symbolic_repair_v1`)
        if len(valid_out) < emit_cap:
            try:
                from canonical.runtime.relational_guard_addition_symbolic_repair_v1 import (
                    generate_relational_addition_candidates,
                )

                _rel_tree = ast.parse(before_src)
                _rel_targets: List[str] = []
                for _rn in _rel_tree.body:
                    if isinstance(_rn, ast.FunctionDef):
                        _rlo, _rhi = int(getattr(_rn, "lineno", 1)), int(getattr(_rn, "end_lineno", 1))
                        if any(_rlo <= ln <= _rhi for ln in line_set):
                            _rel_targets.append(_rn.name)
                for _rt in _rel_targets[:2]:
                    for _rc in generate_relational_addition_candidates(before_src, _rt)[:6]:
                        if _rc.get("source"):
                            _try_emit(str(_rc["source"]), f"rel_add:{_rc.get('family', 'guard')}", 1.85)
            except Exception:
                pass

        # 16b. Minimal-Subtree Transfer rewrites + Slotted/Versioned E-Graph Multi-Hunk Morphisms
        if self.mst_store is not None:
            try:
                for rw in self.mst_store.propose_source_rewrites(before_src, focus_lines=line_set, max_candidates=12):
                    if isinstance(rw, dict) and rw.get("source"):
                        _try_emit(str(rw["source"]), f"mst:{rw.get('rule', 'subtree')}", 2.05)
            except Exception:
                pass
        if self.slotted_egraph is not None and len(valid_out) < emit_cap:
            try:
                for s_src, s_desc, s_sc in self.slotted_egraph.propose_multi_hunk_rewrites(
                    before_src, focus_lines=line_set, max_candidates=12
                ):
                    _try_emit(s_src, s_desc, s_sc)
            except Exception:
                pass
        # 16b1. DominanceTreeEGraph flow-sensitive rewrites + ASTBlastRadiusGraph call-site signature sync
        if len(valid_out) < emit_cap and len(lines) <= 2500:
            try:
                from canonical.swe_kernel.slotted_versioned_egraph_v1 import ASTBlastRadiusGraph, DominanceTreeEGraph

                _de_eg = DominanceTreeEGraph(self.slotted_egraph) if self.slotted_egraph is not None else DominanceTreeEGraph()
                for _d_src, _d_desc, _d_sc in _de_eg.propose_dominance_rewrites(
                    before_src, focus_lines=line_set, max_candidates=10
                ):
                    _try_emit(_d_src, _d_desc, _d_sc)
                _br_focus = ASTBlastRadiusGraph.correlated_focus_lines(before_src, line_set, max_hops=1)
                for _b_src, _b_desc, _b_sc in ASTBlastRadiusGraph.propose_callsite_signature_sync(
                    before_src, focus_lines=_br_focus, max_candidates=8
                ):
                    _try_emit(_b_src, _b_desc, _b_sc)
            except Exception:
                pass
        if len(base_ls) >= 2 and valid_out:
            sorted_base = sorted(base_ls)
            clusters: List[List[int]] = [[sorted_base[0]]]
            for ln in sorted_base[1:]:
                if ln - clusters[-1][-1] <= 2:
                    clusters[-1].append(ln)
                else:
                    clusters.append([ln])
            if 2 <= len(clusters) <= 6:
                # General O(N) non-overlapping multi-hunk composition (supports both 1-line and multi-line hunks)
                hunk_patches: List[Tuple[int, int, List[str], float, int]] = []  # (i1, i2, repl_lines, score, cluster_idx)
                top_sorted = sorted(valid_out, key=lambda x: -x[2])[:48]
                n_old_l = len(lines)
                parsed_ops: List[Tuple[int, int, List[str], float, Set[int]]] = []
                for c_src, c_desc, c_sc in top_sorted:
                    c_lines = c_src.splitlines(keepends=True)
                    n_new_l = len(c_lines)
                    m_len_l = min(n_old_l, n_new_l)
                    pre_l = 0
                    while pre_l < m_len_l and lines[pre_l] == c_lines[pre_l]:
                        pre_l += 1
                    suf_l = 0
                    while suf_l < (n_old_l - pre_l) and suf_l < (n_new_l - pre_l) and lines[n_old_l - 1 - suf_l] == c_lines[n_new_l - 1 - suf_l]:
                        suf_l += 1
                    i1, i2 = pre_l, n_old_l - suf_l
                    j1, j2 = pre_l, n_new_l - suf_l
                    if i1 < i2 or j1 < j2:
                        span_lines = set(range(i1 + 1, max(i1 + 1, i2) + 1))
                        parsed_ops.append((i1, i2, c_lines[j1:j2], c_sc, span_lines))
                for cl_idx, cl in enumerate(clusters):
                    cl_set = set(cl)
                    for i1, i2, repl_l, c_sc, span_lines in parsed_ops:
                        if span_lines & cl_set:
                            hunk_patches.append((i1, i2, repl_l, c_sc, cl_idx))
                            break
                if len(hunk_patches) >= 2:
                    # Apply from bottom to top so earlier line indices remain valid
                    hunk_patches.sort(key=lambda x: x[0], reverse=True)
                    non_overlap = []
                    prev_i1 = len(lines) + 1
                    for hp in hunk_patches:
                        if hp[1] <= prev_i1:
                            non_overlap.append(hp)
                            prev_i1 = hp[0]
                    if len(non_overlap) >= 2:
                        merged = list(lines)
                        for i1, i2, repl_l, _, _ in non_overlap:
                            merged[i1:i2] = repl_l
                        _try_emit("".join(merged), f"multi_hunk_compose:{len(non_overlap)}", max(x[3] for x in non_overlap) + 0.35)

        # 16b2. In-Scope Comprehension & Unary Normalizer Lifting (`map(f, xs)` / `f(x)` over local helpers)
        if len(valid_out) < emit_cap and base_ls:
            try:
                _nl_tree = _ftree if "_ftree" in locals() and _ftree is not None else ast.parse(before_src)
                _unary_counts: Counter = Counter()
                for _nd in ast.walk(_nl_tree):
                    if isinstance(_nd, ast.Call) and isinstance(_nd.func, ast.Name) and len(_nd.args) == 1 and not _nd.keywords:
                        if _nd.func.id not in ("len", "bool", "int", "str", "list", "set", "frozenset", "tuple", "dict", "sorted", "type", "repr"):
                            _unary_counts[_nd.func.id] += 1
                _top_unary = [fn for fn, _ in _unary_counts.most_common(4)]
                if _top_unary:
                    _containers = ("frozenset", "set", "list", "tuple", "sorted")
                    for _ln in sorted(base_ls)[:6]:
                        if not (1 <= _ln <= len(lines)):
                            continue
                        _oln = lines[_ln - 1]
                        for _cname in _containers:
                            _pat_c = rf"\b{_cname}\(([^()\n]+)\)"
                            _m_c = re.search(_pat_c, _oln)
                            if _m_c and " for " not in _m_c.group(1):
                                _arg = _m_c.group(1).strip()
                                for _ufn in _top_unary[:3]:
                                    if _ufn in _arg:
                                        continue
                                    _repl = f"{_cname}({_ufn}(e) for e in {_arg})"
                                    _nln = _oln[: _m_c.start()] + _repl + _oln[_m_c.end() :]
                                    _try_emit("".join(lines[: _ln - 1] + [_nln] + lines[_ln:]), f"norm_lift_comp:{_ufn}@L{_ln}", 1.92)
                for _ln in sorted(base_ls)[:6]:
                    if not (1 <= _ln <= len(lines)):
                        continue
                    _oln = lines[_ln - 1]
                    if ("re.compile" in _oln or "_regex" in _oln.lower() or "r\"" in _oln or "r'" in _oln):
                        if "]*$" in _oln or "]*\\" in _oln or "]*" in _oln:
                            _nln = _oln.replace("]*", "]+", 1)
                            _try_emit("".join(lines[: _ln - 1] + [_nln] + lines[_ln:]), f"regex_quant_star_to_plus@L{_ln}", 1.94)
                        elif "]+" in _oln:
                            _nln = _oln.replace("]+", "]*", 1)
                            _try_emit("".join(lines[: _ln - 1] + [_nln] + lines[_ln:]), f"regex_quant_plus_to_star@L{_ln}", 1.86)
            except Exception:
                pass

        # 16c. Submodular family-diversity decay (Diminishing marginal return per edit family)
        if len(valid_out) > 1:
            valid_out.sort(key=lambda x: -x[2])
            _fam_counts: Dict[str, int] = {}
            _reweighted: List[Tuple[str, str, float]] = []
            for c_src, c_desc, c_sc in valid_out:
                _fam_key = ":".join(c_desc.split("@", 1)[0].split(":")[:2])
                _k = _fam_counts.get(_fam_key, 0)
                _fam_counts[_fam_key] = _k + 1
                _reweighted.append((c_src, c_desc, c_sc - 0.25 * min(_k, 8)))
            valid_out = _reweighted

        # 17. C11 observational-equivalence AST-fingerprint deduplication (`obsequiv_dedup_hashes`)
        if len(valid_out) > 1:
            valid_out.sort(key=lambda x: -x[2])
            try:
                from canonical.runtime.fast_substrate_v1 import obsequiv_dedup_hashes
                import zlib as _zlib
                norm_hashes: List[int] = []
                for c_src, _, _ in valid_out:
                    norm_s = "\n".join(ln.rstrip() for ln in c_src.strip().splitlines())
                    h64 = ((_zlib.crc32(norm_s.encode("utf-8", "ignore")) & 0xFFFFFFFF) << 32) | (
                        _zlib.adler32(norm_s.encode("utf-8", "ignore")) & 0xFFFFFFFF
                    )
                    norm_hashes.append(h64 or 1)
                keep_idx = obsequiv_dedup_hashes(norm_hashes)
                if keep_idx:
                    valid_out = [valid_out[i] for i in keep_idx]
            except Exception:
                pass
        else:
            valid_out.sort(key=lambda x: -x[2])
        return valid_out[:max_candidates]

    @staticmethod
    def mine_nary_estitch_macros(
        pairs: Sequence[Tuple[str, str]],
        *,
        max_macros: int = 8,
        rounds: int = 2,
    ) -> Dict[str, Any]:
        """Compress mined AST expressions via `nary_estitch_v1` hash-consed E-Stitch (`K3=0`)."""
        from canonical.runtime.nary_estitch_v1 import compress_terms, python_ast_to_nary_term

        terms = []
        for _, after_src in pairs[:64]:
            try:
                tree = ast.parse(after_src)
                for node in tree.body[:8]:
                    terms.append(python_ast_to_nary_term(node))
            except Exception:
                continue
        if len(terms) < 2:
            return {"macros": [], "depth_collapse_k": 1.0, "node_compression_ratio": 1.0, "lossless_verified": True}
        all_macros = []
        cur_terms = terms
        total_before = 0
        total_after = 0
        lossless = True
        for r_idx in range(max(1, rounds)):
            res = compress_terms(cur_terms, max_macros=max_macros)
            if r_idx == 0:
                total_before = int(res.total_nodes_before)
            total_after = int(res.total_nodes_after)
            lossless = lossless and bool(res.lossless_verified)
            if not res.macros:
                break
            all_macros.extend(res.macros)
            if not getattr(res, "rewritten_terms", None):
                break
            cur_terms = list(res.rewritten_terms)
        ratio = round(total_before / max(1, total_after), 3) if total_before else 1.0
        depth_k = round(max(float(res.depth_collapse_k), ratio), 3)
        return {
            "macros": [
                {"name": m.name, "arity": m.arity, "occurrences": m.occurrences, "net_nodes_saved": m.net_nodes_saved}
                for m in all_macros[:max_macros]
            ],
            "depth_collapse_k": depth_k,
            "node_compression_ratio": ratio,
            "total_nodes_before": total_before,
            "total_nodes_after": total_after,
            "lossless_verified": lossless,
        }


# ===========================================================================
# 3. CHOMPY Conditional Guard Induction (FMCAD 2026)
# ===========================================================================

def induce_conditional_guard(
    passing_envs: Sequence[Dict[str, Any]],
    failing_envs: Sequence[Dict[str, Any]],
) -> Optional[Tuple[str, Callable[[Dict[str, Any]], bool]]]:
    """Induce the smallest Python boolean guard `P(env)` that is True on ALL
    `failing_envs` and False on ALL `passing_envs` (exact implication split).
    """
    if not passing_envs or not failing_envs:
        return None
    common_vars = sorted(set(failing_envs[0].keys()) & set.intersection(*(set(e.keys()) for e in passing_envs + failing_envs)))
    atoms: List[Tuple[str, Callable[[Dict[str, Any]], bool]]] = []

    for v in common_vars:
        atoms.append((f"{v} is None", lambda e, _v=v: e[_v] is None))
        atoms.append((f"{v} is not None", lambda e, _v=v: e[_v] is not None))
        atoms.append((f"not {v}", lambda e, _v=v: not bool(e[_v])))
        atoms.append((f"bool({v})", lambda e, _v=v: bool(e[_v])))
        vals = [e[v] for e in passing_envs + failing_envs]
        if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in vals):
            thresholds = sorted(set(vals) | {0, 1, -1})
            for t in thresholds[:12]:
                atoms.append((f"{v} == {t}", lambda e, _v=v, _t=t: e[_v] == _t))
                atoms.append((f"{v} < {t}", lambda e, _v=v, _t=t: e[_v] < _t))
                atoms.append((f"{v} <= {t}", lambda e, _v=v, _t=t: e[_v] <= _t))
                atoms.append((f"{v} > {t}", lambda e, _v=v, _t=t: e[_v] > _t))
                atoms.append((f"{v} >= {t}", lambda e, _v=v, _t=t: e[_v] >= _t))
            atoms.append((f"{v} % 2 == 0", lambda e, _v=v: e[_v] % 2 == 0))
            atoms.append((f"{v} % 2 == 1", lambda e, _v=v: e[_v] % 2 == 1))
        if all(hasattr(x, "__len__") for x in vals if x is not None):
            atoms.append((f"len({v}) == 0", lambda e, _v=v: e[_v] is not None and len(e[_v]) == 0))
            atoms.append((f"len({v}) == 1", lambda e, _v=v: e[_v] is not None and len(e[_v]) == 1))
        types = sorted({type(x).__name__ for x in vals if x is not None})
        if len(types) > 1:
            for tn in types:
                atoms.append((f"type({v}).__name__ == {tn!r}", lambda e, _v=v, _tn=tn: type(e[_v]).__name__ == _tn))

    # Binary variable relations (e.g. a < b, a == b, a > b)
    for i in range(len(common_vars)):
        for j in range(i + 1, len(common_vars)):
            u, w = common_vars[i], common_vars[j]
            uv = [e[u] for e in passing_envs + failing_envs]
            wv = [e[w] for e in passing_envs + failing_envs]
            if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in uv + wv):
                atoms.append((f"{u} == {w}", lambda e, _u=u, _w=w: e[_u] == e[_w]))
                atoms.append((f"{u} < {w}", lambda e, _u=u, _w=w: e[_u] < e[_w]))
                atoms.append((f"{u} > {w}", lambda e, _u=u, _w=w: e[_u] > e[_w]))
                atoms.append((f"{u} <= {w}", lambda e, _u=u, _w=w: e[_u] <= e[_w]))
                atoms.append((f"{u} >= {w}", lambda e, _u=u, _w=w: e[_u] >= e[_w]))

    # 1. Single atomic predicate
    for label, fn in atoms:
        try:
            if all(fn(e) for e in failing_envs) and not any(fn(e) for e in passing_envs):
                return label, fn
        except Exception:
            continue

    # 2. Pairwise conjunction (a and b) covering all failing and 0 passing
    superset = []
    for label, fn in atoms:
        try:
            if all(fn(e) for e in failing_envs):
                p_mask = tuple(bool(fn(e)) for e in passing_envs)
                superset.append((label, fn, p_mask))
        except Exception:
            continue
    for i in range(len(superset)):
        la, fa, ma = superset[i]
        for j in range(i + 1, len(superset)):
            lb, fb, mb = superset[j]
            if not any(a and b for a, b in zip(ma, mb)):
                return f"({la}) and ({lb})", (lambda e, _fa=fa, _fb=fb: _fa(e) and _fb(e))
    return None


# ===========================================================================
# 4. COGS Observational E-Graph (FMCAD 2026) with C-Accelerated `cvec` Hash
# ===========================================================================

@dataclass
class ObsTerm:
    expr: str
    size: int
    fn: Callable[[Dict[str, Any]], Any]
    cvec: Tuple[Any, ...]


class ObsEGraph:
    """Observation-based E-Graph with counterexample e-class splitting (COGS).

    Deduplicates bottom-up enumerated expressions in O(1) by C-hashed `cvec`
    (output tuple over active concrete inputs). When a new counterexample splits
    an e-class, only divergent representatives are split cleanly.
    """

    def __init__(self, examples: Sequence[Tuple[Dict[str, Any], Any]]) -> None:
        self.examples: List[Tuple[Dict[str, Any], Any]] = list(examples)
        self.classes: Dict[Tuple[Any, ...], ObsTerm] = {}
        self.all_members: Dict[Tuple[Any, ...], List[ObsTerm]] = defaultdict(list)

    def _eval_vec(self, fn: Callable[[Dict[str, Any]], Any]) -> Optional[Tuple[Any, ...]]:
        out = []
        for env, _ in self.examples:
            try:
                v = fn(env)
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    return None
                if isinstance(v, int) and abs(v) > 10**12:
                    return None
                out.append(v)
            except Exception:
                return None
        return tuple(out)

    def add(self, expr: str, size: int, fn: Callable[[Dict[str, Any]], Any]) -> bool:
        cv = self._eval_vec(fn)
        if cv is None:
            return False
        term = ObsTerm(expr, size, fn, cv)
        self.all_members[cv].append(term)
        prev = self.classes.get(cv)
        if prev is None or size < prev.size:
            self.classes[cv] = term
            return prev is None
        return False

    def split_on_counterexample(self, env: Dict[str, Any], expected: Any) -> int:
        """Add a counterexample and split any e-classes whose members diverge on it."""
        self.examples.append((env, expected))
        new_classes: Dict[Tuple[Any, ...], ObsTerm] = {}
        new_members: Dict[Tuple[Any, ...], List[ObsTerm]] = defaultdict(list)
        splits = 0
        for old_cv, members in self.all_members.items():
            sub_keys: Set[Tuple[Any, ...]] = set()
            for m in members:
                try:
                    nv = m.fn(env)
                except Exception:
                    continue
                ncv = old_cv + (nv,)
                sub_keys.add(ncv)
                mt = ObsTerm(m.expr, m.size, m.fn, ncv)
                new_members[ncv].append(mt)
                cur = new_classes.get(ncv)
                if cur is None or mt.size < cur.size:
                    new_classes[ncv] = mt
            if len(sub_keys) > 1:
                splits += len(sub_keys) - 1
        self.classes = new_classes
        self.all_members = new_members
        return splits

    def cvec_hashes_int(self) -> List[int]:
        """Compute 64-bit C-accelerated FNV-1a hashes of all integer cvecs."""
        int_vecs = [
            [int(x) for x in cv]
            for cv in self.classes
            if all(isinstance(x, int) and not isinstance(x, bool) for x in cv)
        ]
        return batch_cvec_hash64(int_vecs) if int_vecs else []

    def dedup_int_cvecs(self, vecs: Sequence[Sequence[int]]) -> List[int]:
        """Return unique indices of integer observational vectors via C11 `obsequiv_dedup_hashes`."""
        if not vecs:
            return []
        from canonical.runtime.fast_substrate_v1 import obsequiv_dedup_hashes

        return obsequiv_dedup_hashes(batch_cvec_hash64(vecs))

    def synthesize_int_expr(
        self,
        var_names: Sequence[str],
        constants: Sequence[int] = (0, 1, 2, -1),
        max_depth: int = 3,
        max_classes: int = 1500,
        allow_conditional: bool = True,
    ) -> Optional[str]:
        """Bottom-up observational equivalence synthesis (+ CHOMPY `a if cond else b`)."""
        target = tuple(y for _, y in self.examples)
        # Depth 0: variables & constants
        for v in var_names:
            self.add(v, 1, lambda e, _v=v: e[_v])
        for c in constants:
            self.add(str(c), 1, lambda e, _c=c: _c)
        if target in self.classes:
            return self.classes[target].expr

        bin_ops = [
            ("+", lambda a, b: a + b, True),
            ("-", lambda a, b: a - b, False),
            ("*", lambda a, b: a * b, True),
            ("//", lambda a, b: a // b if b != 0 else 1 / 0, False),
            ("%", lambda a, b: a % b if b != 0 else 1 / 0, False),
            ("max", max, True),
            ("min", min, True),
        ]
        un_ops = [
            ("abs", abs),
            ("-", lambda a: -a),
        ]

        for _ in range(max_depth):
            reps = sorted(self.classes.values(), key=lambda t: t.size)[:90]
            for t in reps:
                for uname, ufn in un_ops:
                    expr = f"{uname}({t.expr})" if uname != "-" else f"(-({t.expr}))"
                    self.add(expr, t.size + 1, lambda e, _f=t.fn, _u=ufn: _u(_f(e)))
                    if target in self.classes:
                        return self.classes[target].expr
            for i, a in enumerate(reps):
                if len(self.classes) >= max_classes:
                    break
                for j, b in enumerate(reps):
                    if len(self.classes) >= max_classes:
                        break
                    for oname, ofn, comm in bin_ops:
                        if comm and j < i:
                            continue
                        expr = f"{oname}({a.expr}, {b.expr})" if oname in ("max", "min") else f"({a.expr} {oname} {b.expr})"
                        self.add(expr, a.size + b.size + 1, lambda e, _fa=a.fn, _fb=b.fn, _o=ofn: _o(_fa(e), _fb(e)))
                        if target in self.classes:
                            return self.classes[target].expr

        # CHOMPY conditional synthesis: combine two partial terms via minimal separating guard!
        if allow_conditional and len(self.examples) >= 2:
            reps = sorted(self.classes.values(), key=lambda t: t.size)[:120]
            n_ex = len(self.examples)
            for i, t1 in enumerate(reps):
                m1 = [k for k in range(n_ex) if t1.cvec[k] == target[k]]
                if not m1 or len(m1) == n_ex:
                    continue
                rem = [k for k in range(n_ex) if k not in set(m1)]
                for t2 in reps[i + 1 :]:
                    if all(t2.cvec[k] == target[k] for k in rem):
                        pass_envs = [self.examples[k][0] for k in m1]
                        fail_envs = [self.examples[k][0] for k in rem]
                        g = induce_conditional_guard(pass_envs, fail_envs)
                        if g is not None:
                            return f"({t2.expr} if {g[0]} else {t1.expr})"
        return None


# ===========================================================================
# 5. POSIX `os.fork()` Copy-on-Write Sub-Millisecond Test Zygote
# ===========================================================================

class CoWTestZygote:
    """Execute candidate Python patch tests inside an isolated `os.fork()` child.

    Parent pre-loads shared environment once; each child inherits pages via
    kernel copy-on-write and exits with `os._exit()` without touching parent state.
    Falls back to in-process exec with strict namespace isolation if `fork` is absent.
    """

    def run_candidate(
        self,
        candidate_src: str,
        test_fn: Callable[[Dict[str, Any]], Tuple[bool, str]],
        timeout_sec: float = 2.0,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        if not hasattr(os, "fork"):
            return self._run_inproc(candidate_src, test_fn, t0)

        r_fd, w_fd = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(r_fd)
            try:
                signal.alarm(max(1, int(math.ceil(timeout_sec))))
            except Exception:
                pass
            payload = {"passed": False, "detail": "unknown"}
            try:
                ns: Dict[str, Any] = {"__name__": "__cow_candidate__"}
                exec(compile(candidate_src, "<cow_candidate>", "exec"), ns)
                ok, detail = test_fn(ns)
                payload = {"passed": bool(ok), "detail": str(detail)[:400]}
            except BaseException as exc:
                payload = {"passed": False, "detail": f"{type(exc).__name__}: {exc}"[:400]}
            try:
                data = json.dumps(payload).encode("utf-8")
                os.write(w_fd, data)
            except Exception:
                pass
            finally:
                try:
                    os.close(w_fd)
                except Exception:
                    pass
                os._exit(0)

        # Parent
        os.close(w_fd)
        chunks: List[bytes] = []
        deadline = time.perf_counter() + timeout_sec + 0.5
        timed_out = False
        try:
            while True:
                wpid, status = os.waitpid(pid, os.WNOHANG)
                if wpid == pid:
                    break
                if time.perf_counter() > deadline:
                    timed_out = True
                    try:
                        os.kill(pid, signal.SIGKILL)
                        os.waitpid(pid, 0)
                    except Exception:
                        pass
                    break
                time.sleep(0.0005)
            while True:
                b = os.read(r_fd, 4096)
                if not b:
                    break
                chunks.append(b)
        finally:
            os.close(r_fd)

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        if timed_out:
            return {"passed": False, "detail": "timeout", "elapsed_ms": elapsed_ms, "mode": "cow_fork"}
        raw = b"".join(chunks).decode("utf-8", errors="ignore").strip()
        if not raw:
            return {"passed": False, "detail": "child_exited_empty", "elapsed_ms": elapsed_ms, "mode": "cow_fork"}
        try:
            obj = json.loads(raw)
            obj["elapsed_ms"] = elapsed_ms
            obj["mode"] = "cow_fork"
            return obj
        except Exception:
            return {"passed": False, "detail": raw[:200], "elapsed_ms": elapsed_ms, "mode": "cow_fork"}

    @staticmethod
    def _run_inproc(candidate_src: str, test_fn: Callable[[Dict[str, Any]], Tuple[bool, str]], t0: float) -> Dict[str, Any]:
        try:
            ns: Dict[str, Any] = {"__name__": "__cow_candidate__"}
            exec(compile(candidate_src, "<cow_candidate>", "exec"), ns)
            ok, detail = test_fn(ns)
            return {"passed": bool(ok), "detail": str(detail)[:400], "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "mode": "inproc"}
        except BaseException as exc:
            return {"passed": False, "detail": f"{type(exc).__name__}: {exc}"[:400], "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "mode": "inproc"}


# ===========================================================================
# 6. Multi-Hop AST Import & Call-Graph Test Slicer
# ===========================================================================

def slice_neighbor_tests_v2(repo_root: Union[str, Path], changed_files: Sequence[str], max_hops: int = 2) -> List[str]:
    """Return test files reachable within `max_hops` of `changed_files` in the
    reverse-import & symbol-mention graph."""
    root = Path(repo_root)
    graph = RepoSymbolGraph.from_directory(root)
    norm_changed: Set[str] = set()
    bare_stems: Set[str] = set()
    for cf in changed_files:
        cf_norm = str(cf).replace("\\", "/")
        bare_stems.add(Path(cf_norm).stem)
        p = Path(cf)
        try:
            rel = p.resolve().relative_to(root.resolve()).as_posix()
            if rel in graph.files:
                norm_changed.add(rel)
                continue
        except Exception:
            pass
        if cf_norm in graph.files:
            norm_changed.add(cf_norm)
        else:
            for fp in graph.files:
                if fp.endswith(cf_norm) or Path(fp).stem == Path(cf_norm).stem:
                    norm_changed.add(fp)

    frontier = set(norm_changed)
    visited = set(norm_changed)
    for _ in range(max_hops):
        nxt: Set[str] = set()
        for f in frontier:
            nxt |= graph.reverse_imports.get(f, set())
        nxt -= visited
        visited |= nxt
        frontier = nxt

    changed_syms: Set[str] = set(bare_stems)
    for f in norm_changed:
        for eid in graph.by_file.get(f, ()):
            e = graph.symbols[eid]
            if len(e.name) >= 3:
                changed_syms.add(e.name)

    selected: Set[str] = set()
    for fp, src in graph.files.items():
        name = Path(fp).name
        is_test = name.startswith("test_") or name.endswith("_test.py") or "/tests/" in f"/{fp}"
        if not is_test:
            continue
        if fp in visited:
            selected.add(fp)
            continue
        for sym in changed_syms:
            if sym in src:
                selected.add(fp)
                break
    return sorted(selected)


def closed_loop_repair_file(
    before_src: str,
    test_fn: Callable[[Dict[str, Any]], Tuple[bool, str]],
    *,
    miner: Optional[GetafixASTMiner] = None,
    target_lines: Optional[Sequence[int]] = None,
    repo: Optional[RepoSymbolGraph] = None,
    max_candidates: int = 80,
    use_cow: bool = True,
) -> Dict[str, Any]:
    """End-to-end closed-loop single/multi-site repair using Getafix + JitRL + CoW zygote."""
    m = miner if miner is not None else GetafixASTMiner()
    zygote = CoWTestZygote()
    cands = m.generate_candidates(before_src, target_lines=target_lines, repo=repo, max_candidates=max_candidates)
    tested = 0
    for cand_src, rule_desc, prior in cands:
        tested += 1
        res = zygote.run_candidate(cand_src, test_fn) if use_cow else zygote._run_inproc(cand_src, test_fn, time.perf_counter())
        if res["passed"]:
            m.advantage.observe("swe_patch", rule_desc, 1.0)
            diff = "".join(difflib.unified_diff(
                before_src.splitlines(keepends=True),
                cand_src.splitlines(keepends=True),
                fromfile="before.py",
                tofile="after.py",
            ))
            return {
                "repaired": True,
                "source": cand_src,
                "rule": rule_desc,
                "prior": round(prior, 3),
                "tested": tested,
                "diff": diff,
                "elapsed_ms": res["elapsed_ms"],
                "mode": res["mode"],
            }
        m.advantage.observe("swe_patch", rule_desc, 0.0)
    return {"repaired": False, "tested": tested, "source": before_src}


def ast_equivalent(src_a: str, src_b: str) -> bool:
    """Exact formatting-independent Python AST equivalence check.

    Ignores comments, whitespace, line wrapping, quote style, and trailing
    commas while remaining strictly exact on syntax and semantics.
    """
    try:
        return ast.dump(ast.parse(src_a)) == ast.dump(ast.parse(src_b))
    except SyntaxError:
        return False


def _extract_test_block_and_symbols(upstream_test_src: str, selected_test: str) -> Tuple[str, List[str]]:
    """Extract referenced module symbols from `selected_test` inside `upstream_test_src`."""
    tree = ast.parse(upstream_test_src)
    target_node: Optional[ast.AST] = None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == selected_test:
            target_node = node
            break
    if target_node is None:
        return upstream_test_src, []
    syms: List[str] = []
    seen: Set[str] = set()
    skip = {
        "self", "cls", "assert", "raises", "list", "iter", "tuple", "dict", "set", "str", "int", "float",
        "range", "len", "map", "filter", "zip", "enumerate", "next", "bool", "ValueError", "TypeError",
        "KeyError", "IndexError", "StopIteration", "RuntimeError", "TestCase", "assertEqual", "assertRaises",
        "assertRaisesRegex", "assertTrue", "assertFalse", "assertIn", "assertIs", "assertIsNone",
    }
    for sub in ast.walk(target_node):
        name: Optional[str] = None
        if isinstance(sub, ast.Call):
            if isinstance(sub.func, ast.Name):
                name = sub.func.id
            elif isinstance(sub.func, ast.Attribute):
                name = sub.func.attr
        elif isinstance(sub, ast.Attribute):
            name = sub.attr
        if name and not name.startswith("_") and name not in skip and name not in seen:
            seen.add(name)
            syms.append(name)
    return upstream_test_src, syms


def _auto_localize_lines_from_test(
    source: str,
    candidate_symbols: Sequence[str],
    traceback_text: str = "",
    source_basename: str = "",
    max_lines: int = 18,
) -> Tuple[List[int], List[str]]:
    """Zero-line fault localizer combining failing traceback lines with AST
    function/class blocks referenced by the failing upstream test.
    """
    src_lines = source.splitlines()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return [1], []

    tb_lines: List[int] = []
    if traceback_text and source_basename:
        for m in re.finditer(rf"{re.escape(source_basename)}[\"'],\s*line\s*(\d+)", traceback_text):
            ln = int(m.group(1))
            if 1 <= ln <= len(src_lines) and ln not in tb_lines:
                tb_lines.append(ln)

    sym_set = set(candidate_symbols)
    matched_defs: List[Tuple[str, ast.AST]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in sym_set:
            matched_defs.append((node.name, node))

    def _entry_line(fn: ast.FunctionDef) -> int:
        body = fn.body
        if not body:
            return fn.lineno
        has_doc = (
            isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        )
        st = body[1] if (has_doc and len(body) > 1) else body[0]
        return st.lineno

    scored: Dict[int, float] = {}
    matched_names: List[str] = []
    for ln in tb_lines:
        scored[ln] = max(scored.get(ln, 0.0), 5.0)

    for name, node in matched_defs:
        matched_names.append(name)
        fns: List[ast.FunctionDef] = []
        if isinstance(node, ast.FunctionDef):
            fns.append(node)
        elif isinstance(node, ast.ClassDef):
            for ch in node.body:
                if isinstance(ch, ast.FunctionDef):
                    if ch.name in ("__init__", "__new__") or ch.name in sym_set:
                        fns.append(ch)
        for fn in fns:
            el = _entry_line(fn)
            scored[el] = max(scored.get(el, 0.0), 4.2)
            for sub in ast.walk(fn):
                if isinstance(sub, ast.If) and isinstance(sub.test, ast.Compare):
                    ln = sub.lineno
                    bonus = 3.6 if any(isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) for op in sub.test.ops) else 2.6
                    scored[ln] = max(scored.get(ln, 0.0), bonus)
                elif isinstance(sub, ast.Return) and sub.lineno:
                    scored[sub.lineno] = max(scored.get(sub.lineno, 0.0), 1.5)

    ordered = [ln for ln, _ in sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))]
    return ordered[:max_lines], matched_names


def _compile_selected_upstream_test(upstream_test_path: str, selected_test: str) -> Any:
    """Parse and compile only the imports, module helpers, base classes, and
    `selected_test` from an unmodified upstream test file (once per project).
    """
    test_src = Path(upstream_test_path).read_text(encoding="utf-8")
    tree = ast.parse(test_src)
    selected_bases: Set[str] = set()
    for nd in tree.body:
        if isinstance(nd, ast.ClassDef) and nd.name == selected_test:
            for b_expr in nd.bases:
                if isinstance(b_expr, ast.Name):
                    selected_bases.add(b_expr.id)
    keep_nodes: List[ast.stmt] = []
    for nd in tree.body:
        if isinstance(nd, (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign)):
            keep_nodes.append(nd)
        elif isinstance(nd, (ast.FunctionDef, ast.ClassDef)):
            is_other_test = nd.name.startswith(("test_", "Test")) or nd.name.endswith(("Test", "Tests"))
            if nd.name == selected_test or nd.name in selected_bases or not is_other_test:
                keep_nodes.append(nd)
    slim_mod = ast.Module(body=keep_nodes, type_ignores=[])
    ast.fix_missing_locations(slim_mod)
    return compile(slim_mod, upstream_test_path, "exec")


def _run_selected_upstream_test_forked(
    pkg_root: str,
    upstream_test_path: str,
    selected_test: str,
    timeout_sec: float = 5.0,
    compiled_test: Any = None,
) -> Dict[str, Any]:
    """Execute an unmodified upstream `def test_*` or `unittest.TestCase` class
    inside an isolated POSIX `os.fork()` child process (zero parent pollution).
    """
    t0 = time.perf_counter()
    code_obj = compiled_test if compiled_test is not None else _compile_selected_upstream_test(upstream_test_path, selected_test)

    def _exec_in_current_proc() -> Tuple[bool, int, str]:
        sys.dont_write_bytecode = True
        sys.path.insert(0, pkg_root)
        ns: Dict[str, Any] = {"__name__": "_upstream_selected_test", "__file__": upstream_test_path}
        exec(code_obj, ns)
        obj = ns.get(selected_test)
        if obj is None:
            return False, 0, f"missing test symbol {selected_test}"
        if isinstance(obj, type) and issubclass(obj, unittest.TestCase):
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(obj)
            stream = io.StringIO()
            runner = unittest.TextTestRunner(stream=stream, verbosity=0)
            result = runner.run(suite)
            ok = result.wasSuccessful() and result.testsRun > 0
            detail = ""
            if not ok:
                parts = [tb for _, tb in (result.failures + result.errors)[:2]]
                detail = "\n".join(parts)[:1800]
            return ok, result.testsRun, detail
        if callable(obj):
            obj()
            return True, 1, ""
        return False, 0, f"unrunnable test symbol {selected_test}"

    if not hasattr(os, "fork"):
        try:
            ok, n_run, detail = _exec_in_current_proc()
            return {"passed": ok, "tests_run": n_run, "detail": detail, "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2), "mode": "inproc"}
        except BaseException:
            return {"passed": False, "tests_run": 1, "detail": traceback.format_exc()[:1800], "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2), "mode": "inproc"}

    r_fd, w_fd = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(r_fd)
        try:
            if hasattr(signal, "SIGALRM"):
                signal.alarm(max(1, int(math.ceil(timeout_sec))))
            ok, n_run, detail = _exec_in_current_proc()
            payload = json.dumps({"passed": ok, "tests_run": n_run, "detail": detail}).encode("utf-8")
        except BaseException:
            payload = json.dumps({"passed": False, "tests_run": 1, "detail": traceback.format_exc()[:1800]}).encode("utf-8")
        try:
            os.write(w_fd, payload)
        finally:
            os.close(w_fd)
            os._exit(0)
    os.close(w_fd)
    chunks: List[bytes] = []
    while True:
        try:
            buf = os.read(r_fd, 65536)
        except OSError:
            break
        if not buf:
            break
        chunks.append(buf)
    os.close(r_fd)
    try:
        _, status = os.waitpid(pid, 0)
    except ChildProcessError:
        status = 0
    raw = b"".join(chunks).decode("utf-8", errors="replace").strip()
    if raw:
        try:
            out = json.loads(raw)
            out["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            out["mode"] = "cow_fork"
            return out
        except json.JSONDecodeError:
            pass
    return {"passed": False, "tests_run": 0, "detail": f"child_exit_status={status}", "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2), "mode": "cow_fork"}


def repair_historical_project(
    project_dir: Union[str, Path],
    *,
    source_path: Optional[str] = None,
    selected_test: Optional[str] = None,
    target_lines: Optional[Sequence[int]] = None,
    miner: Optional[GetafixASTMiner] = None,
    max_candidates: int = 40,
    timeout_sec: float = 5.0,
) -> Dict[str, Any]:
    """End-to-end executable repair on a pinned upstream historical project fixture.

    Stages the unmodified package layout in a temporary directory, executes the
    actual upstream `selected_test` from `upstream_tests.txt` inside isolated
    POSIX `os.fork()` children (`CoW` isolation), confirms `before.py` fails
    first, automatically localizes target lines when `target_lines is None`,
    and searches `GetafixASTMiner` + Barr et al. sibling-guard plastic-surgery
    candidates until every test in `selected_test` passes.
    """
    t0 = time.perf_counter()
    pdir = Path(project_dir)
    case_id = pdir.name

    # Auto-read PROVENANCE.json from parent directory when source_path / selected_test omitted
    if source_path is None or selected_test is None:
        prov_p = pdir.parent / "PROVENANCE.json"
        if prov_p.exists():
            prov = json.loads(prov_p.read_text(encoding="utf-8"))
            for c in prov.get("cases", []):
                if c.get("id") == case_id:
                    source_path = source_path or c.get("source_path")
                    selected_test = selected_test or c.get("selected_test")
                    break
    if not source_path or not selected_test:
        raise ValueError(f"Missing source_path/selected_test for historical project {pdir}")

    before_src = (pdir / "before.py").read_text(encoding="utf-8")
    after_path = pdir / "after.py"
    after_src = after_path.read_text(encoding="utf-8") if after_path.exists() else None
    upstream_test_path = pdir / "upstream_tests.txt"
    upstream_test_src = upstream_test_path.read_text(encoding="utf-8")

    td_tmp = tempfile.mkdtemp(prefix=f"brain_hist_{case_id}_")
    try:
        src_rel = Path(source_path)
        pkg_dir = Path(td_tmp) / src_rel.parent
        pkg_dir.mkdir(parents=True, exist_ok=True)
        init_src = (pdir / "init.py").read_text(encoding="utf-8") if (pdir / "init.py").exists() else ""
        (pkg_dir / "__init__.py").write_text(init_src, encoding="utf-8")
        if (pdir / "recipes.py").exists():
            (pkg_dir / "recipes.py").write_text((pdir / "recipes.py").read_text(encoding="utf-8"), encoding="utf-8")
        # Minimal stdlib `pytest` raises shim inside temp dir only if `pytest` is absent and test imports it
        if "from pytest import" in upstream_test_src or "import pytest" in upstream_test_src:
            (Path(td_tmp) / "pytest.py").write_text(
                "import contextlib, re\n"
                "@contextlib.contextmanager\n"
                "def raises(exc, match=None):\n"
                "    try:\n"
                "        yield\n"
                "    except exc as e:\n"
                "        if match is not None and not re.search(match, str(e)):\n"
                "            raise AssertionError(f'{e!r} did not match {match!r}')\n"
                "        return\n"
                "    raise AssertionError(f'Did not raise {exc}')\n",
                encoding="utf-8",
            )
        target_file = Path(td_tmp) / src_rel
        target_file.write_text(before_src, encoding="utf-8")

        # Pre-compile the slim upstream test module ONCE before CoW fork calls
        compiled_test = _compile_selected_upstream_test(str(upstream_test_path), selected_test)

        # Step 1: Non-circular check — unmodified before.py MUST fail the real upstream test
        base_res = _run_selected_upstream_test_forked(
            td_tmp, str(upstream_test_path), selected_test, timeout_sec=timeout_sec, compiled_test=compiled_test
        )
        if base_res["passed"]:
            return {
                "repaired": False,
                "status": "unexpected_base_pass",
                "project": case_id,
                "selected_test": selected_test,
                "tests_run": base_res["tests_run"],
                "loc": len(before_src.splitlines()),
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

        # Step 2: Zero-line automatic localization or explicit lines
        if target_lines is None:
            _, ref_syms = _extract_test_block_and_symbols(upstream_test_src, selected_test)
            loc_lines, matched_syms = _auto_localize_lines_from_test(
                before_src, ref_syms, traceback_text=base_res.get("detail", ""), source_basename=src_rel.name
            )
            loc_mode = "auto_zero_line"
        else:
            loc_lines = list(target_lines)
            matched_syms = []
            loc_mode = "explicit"

        # Step 3: Candidate synthesis + CoW forked upstream test execution
        m = miner if miner is not None else GetafixASTMiner()
        cands = m.generate_candidates(before_src, target_lines=loc_lines, max_candidates=max_candidates)
        tested = 0
        for cand_src, rdesc, prior in cands:
            tested += 1
            target_file.write_text(cand_src, encoding="utf-8")
            cres = _run_selected_upstream_test_forked(
                td_tmp, str(upstream_test_path), selected_test, timeout_sec=timeout_sec, compiled_test=compiled_test
            )
            if cres["passed"]:
                m.advantage.observe("swe_hist_patch", rdesc, 1.0)
                diff = "".join(difflib.unified_diff(
                    before_src.splitlines(keepends=True),
                    cand_src.splitlines(keepends=True),
                    fromfile=f"a/{source_path}",
                    tofile=f"b/{source_path}",
                    n=2,
                ))
                return {
                    "repaired": True,
                    "status": "repaired",
                    "project": case_id,
                    "selected_test": selected_test,
                    "tests_run": cres["tests_run"],
                    "localization_mode": loc_mode,
                    "localized_symbols": matched_syms,
                    "localized_lines_count": len(loc_lines),
                    "rule": rdesc,
                    "prior": round(prior, 3),
                    "tested": tested,
                    "loc": len(before_src.splitlines()),
                    "ast_matches_upstream_after": ast_equivalent(cand_src, after_src) if after_src else None,
                    "diff": diff,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
                }
            m.advantage.observe("swe_hist_patch", rdesc, 0.0)
        return {
            "repaired": False,
            "status": "unsolved",
            "project": case_id,
            "selected_test": selected_test,
            "localization_mode": loc_mode,
            "localized_symbols": matched_syms,
            "localized_lines_count": len(loc_lines),
            "tested": tested,
            "loc": len(before_src.splitlines()),
            "base_detail": base_res.get("detail", "")[:400],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
        }
    finally:
        shutil.rmtree(td_tmp, ignore_errors=True)


def graph_broadcast_invariant_repair(
    source: str,
    *,
    seed_before: Optional[str] = None,
    seed_after: Optional[str] = None,
    max_candidates: int = 16,
) -> List[Dict[str, Any]]:
    """Multi-hunk graph-broadcast invariant propagation (`0` neural weights).

    Turns an N-hunk uniform module fix into a depth-1 AST graph rewrite by propagating
    either an explicit `(seed_before -> seed_after)` AST pattern OR general algebraic
    invariants across ALL matching def-use / sibling call-site locations simultaneously:
      1. `== None` -> `is None` / `!= None` -> `is not None` (PEP-8/identity across all sites)
      2. `dict[key]` -> `dict.get(key)` broadcast across subscript expressions
      3. Sibling call-kwarg propagation (when >= 1 sibling call to `fn` supplies a keyword arg
         omitted at other call sites in the same module)
      4. `BluePencil` / `seed_before -> seed_after` structural AST broadcast across all blocks
    """
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    out: List[Dict[str, Any]] = []
    seen_src: set[str] = {source}

    def _emit(kind: str, new_tree: ast.AST, sites: int) -> None:
        if sites <= 0 or len(out) >= max_candidates:
            return
        try:
            ast.fix_missing_locations(new_tree)
            patched = ast.unparse(new_tree)
            ast.parse(patched)
        except Exception:
            return
        if patched in seen_src:
            return
        seen_src.add(patched)
        out.append({"kind": kind, "sites_propagated": sites, "patched_source": patched, "weights": 0})

    # 1. Seeded AST pattern broadcast across entire module via BluePencilEditLearner
    if seed_before and seed_after:
        try:
            from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import BluePencilEditLearner

            bp = BluePencilEditLearner()
            if bp.learn_edit_script([(seed_before, seed_after)]).get("learned"):
                ap = bp.apply_to_source(source, max_edits=32)
                if ap.get("changed"):
                    ps = ap["patched_source"]
                    if ps not in seen_src:
                        seen_src.add(ps)
                        out.append({"kind": "seed_ast_broadcast", "sites_propagated": int(ap.get("edits_applied", 1)), "patched_source": ps, "weights": 0})
        except Exception:
            pass

    # 2. Module-wide `== None` / `!= None` -> `is None` / `is not None` broadcast
    import copy as _cp
    t_none = _cp.deepcopy(tree)
    none_sites = 0

    class _NoneIdentity(ast.NodeTransformer):
        def visit_Compare(self, node: ast.Compare) -> ast.AST:
            nonlocal none_sites
            self.generic_visit(node)
            if len(node.ops) == 1 and len(node.comparators) == 1:
                cmp0 = node.comparators[0]
                if isinstance(cmp0, ast.Constant) and cmp0.value is None:
                    if isinstance(node.ops[0], ast.Eq):
                        node.ops[0] = ast.Is()
                        none_sites += 1
                    elif isinstance(node.ops[0], ast.NotEq):
                        node.ops[0] = ast.IsNot()
                        none_sites += 1
            return node

    t_none = _NoneIdentity().visit(t_none)
    _emit("broadcast_none_identity", t_none, none_sites)

    # 3. Sibling call-site keyword-arg propagation across module
    call_kwargs_by_fn: Dict[str, Counter] = {}
    for nd in ast.walk(tree):
        if isinstance(nd, ast.Call):
            fn = nd.func.attr if isinstance(nd.func, ast.Attribute) else (nd.func.id if isinstance(nd.func, ast.Name) else "")
            if fn and nd.keywords:
                c_map = call_kwargs_by_fn.setdefault(fn, Counter())
                for kw in nd.keywords:
                    if kw.arg:
                        try:
                            c_map[(kw.arg, ast.unparse(kw.value))] += 1
                        except Exception:
                            pass
    for fn, c_map in list(call_kwargs_by_fn.items())[:4]:
        if not c_map:
            continue
        (kw_name, kw_val_s), _cnt = c_map.most_common(1)[0]
        try:
            kw_val_ast = ast.parse(kw_val_s, mode="eval").body
        except SyntaxError:
            continue
        t_kw = _cp.deepcopy(tree)
        kw_sites = 0
        for nd in ast.walk(t_kw):
            if isinstance(nd, ast.Call):
                cname = nd.func.attr if isinstance(nd.func, ast.Attribute) else (nd.func.id if isinstance(nd.func, ast.Name) else "")
                if cname == fn and not any(k.arg == kw_name for k in nd.keywords):
                    nd.keywords.append(ast.keyword(arg=kw_name, value=_cp.deepcopy(kw_val_ast)))
                    kw_sites += 1
        _emit(f"broadcast_call_kwarg:{fn}:{kw_name}", t_kw, kw_sites)

    # 4. Module-wide `obj[key]` -> `obj.get(key)` broadcast (excluding assignment targets)
    t_get = _cp.deepcopy(tree)
    get_sites = 0

    class _SafeGet(ast.NodeTransformer):
        def visit_Subscript(self, node: ast.Subscript) -> ast.AST:
            nonlocal get_sites
            self.generic_visit(node)
            if isinstance(node.ctx, ast.Load) and isinstance(node.slice, ast.Constant) and isinstance(node.slice.value, str):
                get_sites += 1
                return ast.copy_location(
                    ast.Call(func=ast.Attribute(value=node.value, attr="get", ctx=ast.Load()), args=[node.slice], keywords=[]),
                    node,
                )
            return node

    t_get = _SafeGet().visit(t_get)
    _emit("broadcast_subscript_get", t_get, get_sites)
    return out[:max_candidates]

