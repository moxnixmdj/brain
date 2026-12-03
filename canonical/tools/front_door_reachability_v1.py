#!/usr/bin/env python3
"""Front-door reachability census — v1.

Elon's second step is Delete, and deleting needs a number, not an opinion: how
much of this repository can the front door actually reach?

The census walks static imports from the declared entry points and reports what
is reachable, what is orphaned, and — separately — whether each reachable module
can even be imported on this machine.  A module that cannot be imported is not
a capability; it is a file.

Model calls: 0.  Parameters stored: 0.  Network at run time: 0.
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "BRAIN_FRONT_DOOR_REACHABILITY_V1"

#: The doors a caller is meant to use.  Everything else is only reachable if one
#: of these imports it.
ENTRY_POINTS = (
    "canonical/runtime/brain_unified_model_v1.py",
    "canonical/runtime/unified_hidden_capability_federation_v1.py",
    "canonical/runtime/perfect_algorithm_v1.py",
    "canonical/runtime/universal_epistemic_kernel_v1.py",
)

#: Trees that are library code rather than organs of the runtime.
LIBRARY_TREES = ("canonical/capabilities/internalized",)


def module_name(rel: str) -> str:
    return rel[:-3].replace("/", ".")


def iter_sources(root: Path) -> Iterable[Path]:
    for path in root.rglob("*.py"):
        rel = path.relative_to(root).as_posix()
        if "__pycache__" in rel or rel.startswith(".benchmarks"):
            continue
        yield path


def local_imports(path: Path, root: Path, index: dict[str, str]) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name in index:
                    found.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = path.relative_to(root).parent.as_posix().replace("/", ".")
                target = f"{base}.{node.module}" if node.module else base
                if target in index:
                    found.add(target)
                for alias in node.names:
                    cand = f"{target}.{alias.name}"
                    if cand in index:
                        found.add(cand)
            elif node.module:
                if node.module in index:
                    found.add(node.module)
                for alias in node.names:
                    cand = f"{node.module}.{alias.name}"
                    if cand in index:
                        found.add(cand)
    return found


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--receipt", default="")
    ap.add_argument("--import-check", action="store_true",
                    help="also try to import each reachable module")
    args = ap.parse_args(argv)

    root = ROOT
    sources = list(iter_sources(root))
    index: dict[str, str] = {}
    for path in sources:
        rel = path.relative_to(root).as_posix()
        index[module_name(rel)] = rel

    adjacency: dict[str, set[str]] = {}
    for path in sources:
        rel = path.relative_to(root).as_posix()
        adjacency[rel] = {index[m] for m in local_imports(path, root, index)}

    # The federation loads its engines by path at run time, so static imports
    # alone undercount what the front door can reach.  Seed the walk with every
    # source path the engine catalogue declares.
    dynamic_seeds: list[str] = []
    try:
        sys.path.insert(0, str(root))
        from canonical.runtime import unified_hidden_capability_federation_v1 as fed
        for engine in fed.catalog_federated_engines()["engines"]:
            rel = engine.get("source_path") or ""
            if rel in index.values():
                dynamic_seeds.append(rel)
    except Exception:
        pass

    seen: set[str] = set()
    stack = [e for e in ENTRY_POINTS if e in index.values()] + dynamic_seeds
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(adjacency.get(cur, ()))

    runtime = [p.relative_to(root).as_posix() for p in sources
               if p.relative_to(root).as_posix().startswith("canonical/runtime/")]
    kernel = [p.relative_to(root).as_posix() for p in sources
              if p.relative_to(root).as_posix().startswith("canonical/swe_kernel/")]
    tools = [p.relative_to(root).as_posix() for p in sources
             if p.relative_to(root).as_posix().startswith("canonical/tools/")]
    library = [p for p in (p.relative_to(root).as_posix() for p in sources)
               if p.startswith(LIBRARY_TREES)]

    def reach(paths: Sequence[str]) -> dict[str, Any]:
        hit = [p for p in paths if p in seen]
        return {"total": len(paths), "reachable": len(hit),
                "rate": round(len(hit) / len(paths), 4) if paths else None}

    payload: dict[str, Any] = {
        "schema": SCHEMA,
        "authority": "NONE__SANDBOX_MEASUREMENT",
        "entry_points": list(ENTRY_POINTS),
        "python_files": len(sources),
        "dynamic_engine_sources": len(set(dynamic_seeds)),
        "reachable_from_front_door": len(seen),
        "canonical_runtime": reach(runtime),
        "canonical_swe_kernel": reach(kernel),
        "canonical_tools": reach(tools),
        "vendored_library_code": reach(library),
        "note": "Reachability is static import reachability. A reachable module "
                "is not a working capability; the import check below is the "
                "separate question.",
        "cost": {"model_calls": 0, "parameters_stored": 0, "network_calls_at_run_time": 0},
    }

    if args.import_check:
        ok = bad = 0
        failures: list[dict[str, str]] = []
        sys.path.insert(0, str(root))
        for rel in sorted(seen):
            if rel.startswith(LIBRARY_TREES):
                continue
            try:
                __import__(module_name(rel))
                ok += 1
            except Exception as exc:  # noqa: BLE001 - a failure is the measurement
                bad += 1
                if len(failures) < 40:
                    failures.append({"module": rel, "error": f"{type(exc).__name__}: {exc}"[:200]})
        payload["import_check"] = {"attempted": ok + bad, "imported": ok, "failed": bad,
                                   "sample_failures": failures}

    print(json.dumps({k: v for k, v in payload.items() if k != "import_check"}, indent=1))
    if "import_check" in payload:
        print(json.dumps(payload["import_check"], indent=1)[:2000])
    if args.receipt:
        Path(args.receipt).parent.mkdir(parents=True, exist_ok=True)
        Path(args.receipt).write_text(json.dumps(payload, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
