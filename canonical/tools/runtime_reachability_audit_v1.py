#!/usr/bin/env python3
"""Deterministic Entrypoint Reachability Audit across `canonical/runtime` and `canonical/swe_kernel`."""
from __future__ import annotations

import ast
import json
import re
import sys
from collections import deque
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PROD_ROOTS: Tuple[str, ...] = (
    "canonical/runtime/unified_zero_weight_core_v1.py",
    "canonical/runtime/brain_unified_model_v1.py",
    "canonical/runtime/harvested_capability_runtime_v1.py",
    "canonical/tools/compile_brain_unified_model_v1.py",
    "canonical/tools/verify_brain_unified_model_v1.py",
    "canonical/tools/real_dist_gate_v1.py",
)


def _mod_to_rel(mod: str, known_mods: Dict[str, str]) -> str | None:
    if mod in known_mods:
        return known_mods[mod]
    return None


def _extract_imports(src: str, pkg_parts: Tuple[str, ...], known_mods: Dict[str, str]) -> Set[str]:
    out: Set[str] = set()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                rel = _mod_to_rel(al.name, known_mods)
                if rel:
                    out.add(rel)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level > 0:
                base_parts = pkg_parts[: max(0, len(pkg_parts) - node.level)]
                full = ".".join((*base_parts, mod)) if mod else ".".join(base_parts)
            else:
                full = mod
            rel = _mod_to_rel(full, known_mods)
            if rel:
                out.add(rel)
            for al in node.names:
                sub = f"{full}.{al.name}" if full else al.name
                rel2 = _mod_to_rel(sub, known_mods)
                if rel2:
                    out.add(rel2)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            s = node.value.strip()
            if s.startswith("canonical.") and s in known_mods:
                out.add(known_mods[s])
    for m in re.findall(r"\bcanonical\.[A-Za-z0-9_.]+\b", src):
        if m in known_mods:
            out.add(known_mods[m])
    return out


def _bfs_reachable(seeds: Iterable[str], adj: Dict[str, Set[str]]) -> Set[str]:
    seen: Set[str] = set()
    q: deque[str] = deque()
    for s in seeds:
        if s not in seen:
            seen.add(s)
            q.append(s)
    while q:
        cur = q.popleft()
        for nxt in adj.get(cur, ()):
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return seen


def run_audit(root: Path = ROOT) -> Dict[str, Any]:
    all_py: List[Path] = sorted((root / "canonical").rglob("*.py"))
    known_mods: Dict[str, str] = {}
    for p in all_py:
        rel = p.relative_to(root).as_posix()
        parts = rel[:-3].split("/")
        if parts[-1] == "__init__":
            mod = ".".join(parts[:-1])
        else:
            mod = ".".join(parts)
        known_mods[mod] = rel

    adj: Dict[str, Set[str]] = {}
    inbound: Dict[str, int] = {p.relative_to(root).as_posix(): 0 for p in all_py}
    for p in all_py:
        rel = p.relative_to(root).as_posix()
        parts = tuple(rel[:-3].split("/")[:-1])
        src = p.read_text(encoding="utf-8", errors="ignore")
        deps = _extract_imports(src, parts, known_mods)
        deps.discard(rel)
        adj[rel] = deps
        for d in deps:
            inbound[d] = inbound.get(d, 0) + 1

    test_roots = [
        p.relative_to(root).as_posix()
        for p in all_py
        if "/tests/" in p.relative_to(root).as_posix() or p.name.startswith("test_")
    ]
    prod_reach = _bfs_reachable([r for r in PROD_ROOTS if (root / r).is_file()], adj)
    test_reach = _bfs_reachable(test_roots, adj)

    from canonical.runtime import harvested_capability_runtime_v1 as hcr
    harvested_paths = {str(r.get("path")) for r in hcr.surfaces(root) if r.get("path")}

    # Also collect paths/dotted-modules referenced in BRAIN_UNIFIED_MODEL_V1.json or canonical/registry/*.json
    model_paths: Set[str] = set()
    for cfg_path in [root / "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json", *(root / "canonical/registry").glob("*.json")]:
        if not cfg_path.is_file():
            continue
        mtxt = cfg_path.read_text(encoding="utf-8", errors="ignore")
        for m in re.findall(r"canonical/[A-Za-z0-9_./-]+\.py", mtxt):
            model_paths.add(m)
        for dm in re.findall(r"canonical\.[A-Za-z0-9_.]+", mtxt):
            if dm in known_mods:
                model_paths.add(known_mods[dm])

    runtime_files = [
        p.relative_to(root).as_posix()
        for p in all_py
        if p.relative_to(root).as_posix().startswith(("canonical/runtime/", "canonical/swe_kernel/"))
        and not p.name.startswith("__init__")
    ]

    classified: Dict[str, List[str]] = {
        "prod_reachable": [],
        "test_only": [],
        "harvested_or_model_only": [],
        "completely_unreachable": [],
    }
    unreachable_ZeroInbound_ZeroModel: List[str] = []
    for rel in runtime_files:
        if rel in prod_reach:
            classified["prod_reachable"].append(rel)
        elif rel in test_reach:
            classified["test_only"].append(rel)
        elif rel in harvested_paths or rel in model_paths:
            classified["harvested_or_model_only"].append(rel)
        else:
            classified["completely_unreachable"].append(rel)
            if inbound.get(rel, 0) == 0:
                unreachable_ZeroInbound_ZeroModel.append(rel)

    report = {
        "schema": "RUNTIME_REACHABILITY_AUDIT_V1",
        "total_runtime_and_kernel_py": len(runtime_files),
        "counts": {k: len(v) for k, v in classified.items()},
        "zero_inbound_unreachable_count": len(unreachable_ZeroInbound_ZeroModel),
        "swe_kernel_status": {
            rel: (
                "prod_reachable"
                if rel in prod_reach
                else ("test_only" if rel in test_reach else ("harvested_or_model_only" if (rel in harvested_paths or rel in model_paths) else "unreachable"))
            )
            for rel in runtime_files
            if rel.startswith("canonical/swe_kernel/")
        },
        "completely_unreachable_sample": classified["completely_unreachable"][:60],
        "zero_inbound_unreachable": unreachable_ZeroInbound_ZeroModel,
    }
    out_p = root / "canonical/state/RUNTIME_REACHABILITY_AUDIT_V1.json"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_audit()
    print(json.dumps({
        "total_runtime_and_kernel_py": rep["total_runtime_and_kernel_py"],
        "counts": rep["counts"],
        "zero_inbound_unreachable_count": rep["zero_inbound_unreachable_count"],
        "swe_kernel_status": rep["swe_kernel_status"],
        "zero_inbound_unreachable_first_25": rep["zero_inbound_unreachable"][:25],
    }, indent=2))
