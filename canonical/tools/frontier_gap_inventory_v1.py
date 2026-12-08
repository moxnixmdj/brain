"""Frontier-gap inventory: what capability exists, where it lives, and whether the live loop can reach it.

Zero weights, zero model calls, zero `re.*` in the runtime kernel (this tool may use `re`; it is not
a kernel module). Answers, by measurement rather than by assertion:

  1. How big is the repo, and how much of it is version sprawl?          (module census)
  2. How much of it is reachable from the live entry points?             (static import closure)
  3. Which capability class does each module claim, and is any member
     of that class reachable from the live loop?                          (class ledger)
  4. Does the abstraction organ actually compress real code?             (MDL probe on a fixture)

Usage:
    PYTHONPATH=. python3 canonical/tools/frontier_gap_inventory_v1.py
    PYTHONPATH=. python3 canonical/tools/frontier_gap_inventory_v1.py --json-out /tmp/inv.json
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

ROOT = Path(__file__).resolve().parents[2]

# The two live entry points of the unified runtime. Everything a user can actually do
# today enters through one of these (or through the CLI `main()` they expose).
ENTRY_POINTS = (
    "canonical/runtime/brain_unified_model_v1.py",
    "canonical/runtime/unified_zero_weight_core_v1.py",
)

# Capability classes = the functions a frontier model performs for an agent. Each class
# is matched by name/docstring signatures. A class is "live" if ANY member is reachable.
CAPABILITY_CLASSES: Dict[str, Tuple[str, ...]] = {
    "localize": ("localiz", "ochiai", "fault_local", "blame", "spectrum", "suspect", "bisect"),
    "patch_prior": ("infini", "n_gram", "ngram", "prior", "semcache", "discr_tree", "fm_index", "suffix"),
    "synthesize": ("synth", "cegis", "enumerat", "version_space", "sketch", "angelic", "sygus", "induct"),
    "rewrite_egraph": ("egraph", "egraph_", "equality_saturation", "rewrite", "obsegraph", "eqsat"),
    "library_learning": ("estitch", "mdl", "compression", "abstraction", "macro", "anti_unif", "lgg", "library"),
    "verify": ("verif", "soundness", "witness", "proof", "falsif", "oracle", "conformal", "admission"),
    "memory": ("memory", "agm", "dbsp", "zset", "belief", "episod", "skill_store", "knowledge_store", "jtms"),
    "planning": ("plan", "strips", "search", "heuristic", "astar", "a_star", "schedule", "goal_compil"),
    "nl_understanding": ("ccg", "drs", "parse", "semantic_ir", "frame", "grammar", "nl_", "prose"),
    "gui_grounding": ("gui", "a11y", "aria", "ground", "canvas", "click", "screen", "hcu", "miniwob"),
    "shell_agent": ("shell", "terminal", "cli", "bash", "devops", "container", "docker"),
    "world_model": ("world", "mdp", "mealy", "model_based", "dynamics", "opine", "tycho", "simulat"),
    "math_cas": ("math", "cas", "symbolic", "groebner", "poly", "algebra", "crt", "linalg"),
    "arc_grid": ("arc", "grid", "gestalt", "pixel", "rgb"),
    "learning_flywheel": ("flywheel", "continual", "consolidat", "sleep", "self_play", "curriculum", "retain"),
}

STOP = {"__init__", "main", "run", "test", "utils", "util", "common", "base", "core"}


def _modules() -> List[str]:
    out: List[str] = []
    for dirpath, _dirs, files in os.walk(ROOT / "canonical"):
        for fn in files:
            if fn.endswith(".py"):
                out.append(str(Path(dirpath, fn).relative_to(ROOT)))
    return sorted(out)


def _module_name(path: str) -> str:
    return path[:-3].replace("/", ".")


def _imports(path: str) -> Iterable[str]:
    try:
        tree = ast.parse((ROOT / path).read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return ()
    found: List[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append(node.module)
            found.extend(f"{node.module}.{a.name}" for a in node.names)
    return found


def _closure(index: Dict[str, str]) -> Set[str]:
    """Static import closure of the live entry points (dynamic imports are NOT counted)."""
    seen: Set[str] = set()
    stack: List[str] = [_module_name(p) for p in ENTRY_POINTS]
    while stack:
        mod = stack.pop()
        if mod in seen or mod not in index:
            continue
        seen.add(mod)
        stack.extend(dep for dep in _imports(index[mod]) if dep in index)
    return seen


def _head(path: str) -> str:
    try:
        text = (ROOT / path).read_text(encoding="utf-8", errors="ignore")[:4000]
    except Exception:
        return ""
    try:
        doc = ast.get_docstring(ast.parse(text)) or ""
    except Exception:
        doc = ""
    return (path + " " + doc[:600]).lower()


def _family(path: str) -> str:
    base = Path(path).stem
    base = re.sub(r"_v\d+$", "", base)
    base = re.sub(r"_v\d+_", "_", base)
    base = re.sub(r"_20\d{6}.*$", "", base)
    base = re.sub(r"^wave\d+(_\d+)?_", "", base)
    return base


def _loc(path: str) -> int:
    try:
        return sum(1 for _ in (ROOT / path).open("r", encoding="utf-8", errors="ignore"))
    except Exception:
        return 0


def census(modules: List[str]) -> Dict[str, Any]:
    fams = Counter(_family(m) for m in modules)
    vers = [m for m in modules if re.search(r"_v\d+\.py$", m)]
    multi = {k: v for k, v in fams.items() if v >= 3}
    return {
        "modules": len(modules),
        "name_families": len(fams),
        "versioned_modules": len(vers),
        "versioned_share": round(len(vers) / len(modules), 4),
        "families_with_3plus": len(multi),
        "modules_in_those_families": sum(multi.values()),
        "top_families": fams.most_common(10),
        "total_loc": 0,
    }


def class_ledger(modules: List[str], live: Set[str]) -> Dict[str, Any]:
    ledger: Dict[str, Any] = {}
    runtime_modules = [m for m in modules if "/tests/" not in m and "/fixtures/" not in m]
    for klass, sigs in CAPABILITY_CLASSES.items():
        members = []
        for m in runtime_modules:
            head = _head(m)
            if any(s in head for s in sigs):
                members.append(m)
        live_members = [m for m in members if _module_name(m) in live]
        biggest_dormant = max(members, key=_loc) if members else None
        if live_members:
            biggest_dormant = max(
                (m for m in members if _module_name(m) not in live), key=_loc, default=None
            )
        ledger[klass] = {
            "members": len(members),
            "live_members": len(live_members),
            "live_share": round(len(live_members) / len(members), 3) if members else 0.0,
            "largest_dormant": biggest_dormant,
            "largest_dormant_loc": _loc(biggest_dormant) if biggest_dormant else 0,
        }
    return ledger


def mdl_probe() -> Dict[str, Any]:
    """Does the abstraction organ compress *raw AST* on real code (or only its own encoding)?"""
    try:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
    except Exception as exc:  # pragma: no cover
        return {"error": str(exc)[:200]}
    fixture = ROOT / "canonical/tests/fixtures/historical_repair_projects_v1/chunked_even_zero/after.py"
    if not fixture.exists():
        return {"error": "fixture missing"}
    rep = core.compress_python_files([str(fixture)], max_macros=48)
    fields = vars(rep)
    return {
        "fixture": str(fixture.relative_to(ROOT)),
        "corpus_size": fields.get("corpus_size"),
        "term_mdl_ratio": fields.get("mdl_compression_ratio"),
        "term_depth_k": fields.get("depth_collapse_k"),
        "raw_ast_mdl_ratio": fields.get("raw_ast_node_compression_ratio"),
        "raw_ast_depth_k": fields.get("raw_ast_depth_collapse_k"),
        "library_definition_nodes": fields.get("library_definition_nodes"),
        "elapsed_ms": fields.get("elapsed_ms"),
    }


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default="")
    ap.add_argument("--skip-probe", action="store_true")
    args = ap.parse_args(argv)

    modules = _modules()
    index = {_module_name(m): m for m in modules}
    live = _closure(index)
    cen = census(modules)
    cen["total_loc"] = sum(_loc(m) for m in modules)
    ledger = class_ledger(modules, live)

    report: Dict[str, Any] = {
        "schema": "FRONTIER_GAP_INVENTORY_V1",
        "entry_points": list(ENTRY_POINTS),
        "census": cen,
        "live_closure_modules": len(live),
        "live_closure_share": round(len(live) / len(modules), 4),
        "class_ledger": ledger,
        "mdl_probe": {} if args.skip_probe else mdl_probe(),
    }

    print(f"modules={cen['modules']}  loc={cen['total_loc']:,}  families={cen['name_families']}")
    print(
        f"versioned={cen['versioned_modules']} ({cen['versioned_share']:.1%})  "
        f"live-closure={len(live)} ({report['live_closure_share']:.1%})"
    )
    print()
    print(f"{'capability class':22s} {'mods':>6s} {'live':>6s} {'live%':>7s}  largest dormant")
    for klass, row in sorted(ledger.items(), key=lambda kv: -kv[1]["members"]):
        print(
            f"{klass:22s} {row['members']:6d} {row['live_members']:6d} "
            f"{row['live_share']:7.1%}  {row['largest_dormant'] or '-'}"
        )
    if report["mdl_probe"]:
        p = report["mdl_probe"]
        print()
        print(
            "MDL probe: term_ratio={} raw_ast_ratio={} raw_depth_k={} (library nodes={})".format(
                p.get("term_mdl_ratio"), p.get("raw_ast_mdl_ratio"), p.get("raw_ast_depth_k"),
                p.get("library_definition_nodes"),
            )
        )
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
