#!/usr/bin/env python3
"""Read-only reachability & complexity-gravity audit for `canonical/`.

Computes:
1. Transitive AST import closure from live entry points + dynamic `fast_verify_v1` test suites.
2. Modules referenced in `BRAIN_UNIFIED_MODEL_V1.json` (`source_index`, `capabilities`, `engines`).
Reports both static-unreachable and truly-unreferenced Python files without mutating anything.
"""
from __future__ import annotations

import ast
import json
import pathlib
from collections import Counter, deque
from typing import Iterable

ROOT = pathlib.Path(__file__).resolve().parents[2]

LIVE_ENTRY_POINTS = [
    "canonical/eval/frontier_scorecard_v1.py",
    "canonical/eval/harbor/semantic_proposer_adapter_v1.py",
    "canonical/eval/harbor/swebench_pro_v2_agent.py",
    "canonical/runtime/compile_brain_unified_model_v1.py",
    "canonical/runtime/verify_brain_unified_model_v1.py",
    "canonical/runtime/unified_zero_weight_core_v1.py",
    "canonical/swe_kernel/unified_fast_spine_v1.py",
    "canonical/tools/fast_verify_v1.py",
    "canonical/tools/real_dist_gate_v1.py",
    "canonical/tests/test_polyglot_proposer_e2e_v1.py",
    "canonical/tests/test_unified_zero_weight_core_v1.py",
    "execution_guard/swe_capability_matrix_v1.py",
]


def _resolve_module_to_path(mod: str) -> pathlib.Path | None:
    if not mod:
        return None
    parts = mod.split(".")
    cand_py = ROOT.joinpath(*parts).with_suffix(".py")
    if cand_py.is_file():
        return cand_py
    cand_init = ROOT.joinpath(*parts, "__init__.py")
    if cand_init.is_file():
        return cand_init
    return None


def _extract_local_imports(py_path: pathlib.Path) -> list[pathlib.Path]:
    try:
        src = py_path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src, filename=str(py_path))
    except Exception:
        return []
    rel_pkg = py_path.relative_to(ROOT).parts[:-1]
    out: list[pathlib.Path] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                p = _resolve_module_to_path(al.name)
                if p is not None:
                    out.append(p)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level > 0:
                base_parts = list(rel_pkg[: max(0, len(rel_pkg) - (node.level - 1))])
                full_mod = ".".join(base_parts + ([mod] if mod else []))
            else:
                full_mod = mod
            p = _resolve_module_to_path(full_mod)
            if p is not None:
                out.append(p)
            for al in node.names:
                sub = f"{full_mod}.{al.name}" if full_mod else al.name
                sp = _resolve_module_to_path(sub)
                if sp is not None:
                    out.append(sp)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value
            if val.startswith(("canonical.", "execution_guard.")):
                p = _resolve_module_to_path(val)
                if p is not None:
                    out.append(p)
            elif val.endswith(".py") and "/" in val and not pathlib.Path(val).is_absolute():
                fp = (ROOT / val)
                try:
                    if fp.is_file():
                        out.append(fp)
                except OSError:
                    pass
    return out


def _manifest_referenced_paths() -> set[pathlib.Path]:
    m_path = ROOT / "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json"
    if not m_path.is_file():
        return set()
    try:
        m = json.loads(m_path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    refs: set[pathlib.Path] = set()

    def _walk(obj: object) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and (v.startswith("canonical.") or (v.startswith("canonical/") and v.endswith(".py"))):
                    p = (ROOT / v) if v.endswith(".py") else _resolve_module_to_path(v)
                    if p is not None and p.is_file():
                        refs.add(p.resolve())
                else:
                    _walk(v)
        elif isinstance(obj, list):
            for item in obj:
                _walk(item)

    for key in ("capabilities", "engines", "source_index"):
        if key in m:
            _walk(m[key])
    return refs


def _workflow_referenced_paths() -> set[pathlib.Path]:
    import re as _re_wf
    wf_dir = ROOT / ".github" / "workflows"
    if not wf_dir.is_dir():
        return set()
    refs: set[pathlib.Path] = set()
    for yml in wf_dir.glob("*.y*ml"):
        try:
            txt = yml.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in _re_wf.finditer(r"(canonical/[A-Za-z0-9_./-]+\.py)", txt):
            p = (ROOT / m.group(1)).resolve()
            if p.is_file():
                refs.add(p)
        for m in _re_wf.finditer(r"\b((?:canonical|execution_guard)\.[A-Za-z0-9_.]+)", txt):
            p = _resolve_module_to_path(m.group(1))
            if p is not None and p.is_file():
                refs.add(p.resolve())
    return refs


def run_audit(entry_points: Union[str, pathlib.Path, Iterable[str]] = LIVE_ENTRY_POINTS) -> dict:
    if isinstance(entry_points, (str, pathlib.Path)):
        ep_path = pathlib.Path(entry_points)
        if ep_path.is_dir():
            eps_list: List[str] = list(LIVE_ENTRY_POINTS)
        else:
            eps_list = [str(ep_path)]
    else:
        eps_list = list(entry_points)
    all_py = sorted(
        p for p in (ROOT / "canonical").rglob("*.py")
        if "__pycache__" not in p.parts
    )
    dynamic_suites = [
        str(p.relative_to(ROOT))
        for p in sorted((ROOT / "canonical/tests").glob("test_wave*.py"))
        + sorted((ROOT / "canonical/tests").glob("test_zero_weight_*.py"))
    ]
    visited: set[pathlib.Path] = set()
    q: deque[pathlib.Path] = deque()
    for ep in eps_list + dynamic_suites:
        p = (ROOT / ep).resolve()
        if p.is_file() and p not in visited:
            visited.add(p)
            q.append(p)
    for wf_p in sorted(_workflow_referenced_paths()):
        if wf_p not in visited:
            visited.add(wf_p)
            q.append(wf_p)
    while q:
        cur = q.popleft()
        for nxt in _extract_local_imports(cur):
            nxt_r = nxt.resolve()
            if nxt_r not in visited and nxt_r.is_relative_to(ROOT):
                visited.add(nxt_r)
                q.append(nxt_r)

    all_set = {p.resolve() for p in all_py}
    reachable_canon = visited & all_set
    manifest_refs = _manifest_referenced_paths() & all_set
    truly_dead = sorted(all_set - reachable_canon - manifest_refs)

    by_bucket: Counter[str] = Counter()
    bytes_dead = 0
    non_test_dead = 0
    bytes_non_test_dead = 0
    for p in truly_dead:
        rel = p.relative_to(ROOT / "canonical")
        bucket = rel.parts[0] if rel.parts else "."
        by_bucket[bucket] += 1
        try:
            sz = p.stat().st_size
        except OSError:
            sz = 0
        bytes_dead += sz
        if bucket != "tests" and p.name != "__init__.py":
            non_test_dead += 1
            bytes_non_test_dead += sz

    return {
        "schema": "prune_dead_surface_audit_v1",
        "canonical_total_py": len(all_set),
        "canonical_reachable_py": len(reachable_canon),
        "manifest_referenced_extra_py": len(manifest_refs - reachable_canon),
        "truly_unreferenced_py": len(truly_dead),
        "non_test_unreferenced_py": non_test_dead,
        "non_test_unreferenced_mb": round(bytes_non_test_dead / (1024 * 1024), 2),
        "unreferenced_pct": round(100.0 * len(truly_dead) / max(1, len(all_set)), 2),
        "unreferenced_mb": round(bytes_dead / (1024 * 1024), 2),
        "unreferenced_by_subdir": dict(by_bucket.most_common(12)),
    }


if __name__ == "__main__":
    print(json.dumps(run_audit(), indent=2))
