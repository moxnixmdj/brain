#!/usr/bin/env python3
"""Coverage probe: can a $0 router find the right module for a real issue, and does that
module expose a contract the router can read?

WHY THIS MEASURES THE RIGHT THING
---------------------------------
The five-factor gate says a plan can only move `E[pass]` through three quantities: coverage
(`P(x in G)`), reachability (`P(found | x in G)`) and soundness (`P(sound | found)`).
On the 2026-11-27 SWE-bench Pro run those were measured separately and came out
0.059 / 1.0 / 0.0. Supply is not binding (see `tree_supply_v1`), so the search is for a
mechanism that raises coverage without needing parameters.

The decisive question is therefore narrow and testable offline:

    given a real issue description, does a retrieval router put the *right module* in its top
    few candidates, and does that module's code let a program decide, from the issue text
    alone, which capability it exposes?

If the answer is no, no amount of adapter writing matters and the coding axis stays forfeit.
If yes, the router is a $0 substitute for the one thing a frontier model is actually needed
for on this axis -- localisation -- and the gap is a grammar problem, not a model problem.

WHAT IT DOES NOT CLAIM
----------------------
It does not run SWE-bench. There is no container here, so there is no resolve rate here. The
number it reports is *localisation coverage*, which is an upper bound on resolve rate and
never a substitute for it. Reporting it as a benchmark score would be the stale-receipt
mistake in a new coat.
"""
from __future__ import annotations

import json
import sys
import pathlib
import re
import zipfile

SCHEMA = "BRAIN_COVERAGE_PROBE_V1"
ROOT = pathlib.Path(__file__).resolve().parents[2]
SUBSTRATE_DIR = pathlib.Path(__file__).resolve().parent / "substrate_v1"

_STOP = set("""a an the and or but if then else when while for to of in on at by with from into
this that these those is are was were be been being it its as not no do does did done can could
should would will shall may might must have has had i we you they he she them us our your their
what which who whom whose how why where all any both each few more most other some such only own
same so than too very just also there here about after before again against between during
through under above below up down out off over once if""".split())

_CAP_MARKERS = re.compile(r"^\s*(?:def|class)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M)


def _tokens(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", text or "")
    return {w.lower() for w in words if w.lower() not in _STOP}


def _package_modules() -> dict[str, str]:
    """package/module path -> source text, for every module in the pinned wheels."""
    out: dict[str, str] = {}
    if not SUBSTRATE_DIR.is_dir():
        return out
    for whl in sorted(SUBSTRATE_DIR.glob("*.whl")):
        try:
            with zipfile.ZipFile(whl) as z:
                for member in z.namelist():
                    if not member.endswith(".py") or ".dist-info/" in member:
                        continue
                    if member.count("/") != 1:
                        continue
                    out[member] = z.read(member).decode("utf-8", "replace")
        except (zipfile.BadZipFile, OSError):
            continue
    return out


CORPUS_CANDIDATES = (
    "canonical/eval/issue_corpus_v1.jsonl",
    "canonical/eval/results/swe-bench-pro-v2/issues.jsonl",
)

CORPUS_SCHEMA = {"problem_statement", "target"}


def _issue_cases() -> tuple[list[dict], str]:
    """Real issue text with the file the fix touched, if a corpus is present.

    Returns ``(cases, reason)``. This deliberately does NOT synthesise a statement from the
    fixture provenance. An earlier version of this probe did exactly that -- it built
    "``test_x`` fails in ``pkg/mod.py``" and then reported 0/4 localisation, which measured my
    own sentence rather than the router. A probe that manufactures its own inputs and then
    reports a score is the circular-validation bug in miniature, so the honest behaviour here
    is to refuse.

    On this machine there is no issue corpus: the SWE-bench Pro run left task ids, configs and
    verifier logs, but no ``problem_statement`` bodies (its residue is
    ``canonical/eval/results/swe-bench-pro-v2/diagnostics/``). So the axis is unmeasurable
    locally and the report says so.
    """
    for rel in CORPUS_CANDIDATES:
        path = ROOT / rel
        if not path.is_file():
            continue
        cases = []
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if CORPUS_SCHEMA <= set(row):
                cases.append({"id": row.get("id", f"case{len(cases)}"),
                              "target": row["target"],
                              "statement": row["problem_statement"]})
        if cases:
            return cases, f"real issue statements from {rel}"
    return [], ("no issue corpus on disk: the SWE-bench Pro residue holds task ids, configs "
                "and verifier logs but no problem_statement bodies, and synthesising one "
                "would measure the synthesised sentence rather than the router")


def rank(statement: str, modules: dict[str, str]) -> list[tuple[str, float]]:
    """Token overlap between the statement and each module. No model, no parameters."""
    want = _tokens(statement)
    if not want:
        return []
    scored = []
    for path, source in modules.items():
        have = _tokens(source)
        if not have:
            continue
        hit = len(want & have)
        # Jaccard keeps a huge module from winning on sheer size.
        scored.append((path, hit / (len(want | have) ** 0.5 or 1)))
    scored.sort(key=lambda kv: -kv[1])
    return scored


def declared_capabilities(source: str) -> set[str]:
    """Names the module defines at top level: the contract it exposes."""
    return {m.group(1) for m in _CAP_MARKERS.finditer(source)}


def _named_in(statement: str, names: set[str]) -> list[str]:
    toks = _tokens(statement)
    return [n for n in names if n.lower() in toks or n in statement]


def measure(*, top_k: int = 5) -> dict:
    modules = _package_modules()
    cases, reason = _issue_cases()
    if not cases:
        return {
            "schema": SCHEMA,
            "status": "UNMEASURABLE_LOCALLY",
            "reason": reason,
            "cases": 0,
            "localisation_coverage": None,
            "contract_coverage": None,
            "baseline_coverage_swe_pro_20261127": 0.0588,
            "only_real_coverage_number": (
                "3/51 = 0.0588, produced inside the official container on 2026-11-27 and "
                "recorded in swe-pro-v2-hard51-receipt.json. That remains the only coverage "
                "figure this repository is entitled to quote."),
            "claim_limit": ("nothing was measured. A null here is a forfeit, not a zero: "
                            "reporting 0.0 would be a claim that the router failed, and the "
                            "router was never asked."),
            "rows": [],
        }
    rows = []
    for case in cases:
        ranked = rank(case["statement"], modules)
        top = [p for p, _ in ranked[:top_k]]
        target_hit = case["target"] in top
        rank_of_target = (top.index(case["target"]) + 1) if target_hit else None
        # Contract reach: once the right module is in hand, can the statement name what it
        # exposes? This is the part a symbolic system must do without a model.
        contract_named = []
        if target_hit:
            caps = declared_capabilities(modules.get(case["target"], ""))
            contract_named = _named_in(case["statement"], caps)
        rows.append({
            "id": case["id"], "target": case["target"],
            "top_candidates": top, "target_in_top_k": target_hit,
            "target_rank": rank_of_target, "contract_names_found": contract_named[:5],
            "contract_reachable": bool(contract_named),
        })
    n = len(rows)
    in_top = sum(1 for r in rows if r["target_in_top_k"])
    reach = sum(1 for r in rows if r["contract_reachable"])
    return {
        "schema": SCHEMA,
        "cases": n,
        "top_k": top_k,
        "localisation_hit": in_top,
        "localisation_coverage": round(in_top / n, 4) if n else 0.0,
        "contract_reachable": reach,
        "contract_coverage": round(reach / n, 4) if n else 0.0,
        "baseline_coverage_swe_pro_20261127": 0.0588,
        "status": "MEASURED",
        "source": reason,
        "reading": (
            f"{in_top}/{n} real issue statements put the fixed module in the top {top_k} by "
            f"token overlap alone, with no model and no parameters; {reach}/{n} then expose a "
            f"contract name that appears in the statement. Coverage is an upper bound on "
            f"resolve rate, never a resolve rate."),
        "not_measurable_here": ("there is no SWE-bench container in this sandbox, so this is "
                                "not a resolve rate and must not be quoted as one"),
        "rows": rows,
    }


def _main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="canonical.unified_runtime.coverage_probe_v1")
    ap.add_argument("--top-k", type=int, default=5)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    rep = measure(top_k=a.top_k)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True))
    print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, indent=1))
    for r in rep["rows"]:
        print(f"  {'HIT' if r['target_in_top_k'] else 'MISS':5s} rank={r['target_rank']} "
              f"{r['id']:18s} contract={r['contract_names_found']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main(sys.argv[1:]))
