#!/usr/bin/env python3
"""The pre-action math gate, executable and un-gameable.

    P_real(pass) = P(x in G)            coverage: does the grammar/mechanism reach the task
                 x P(found | x in G, T) reachability: is a correct answer found in budget
                 x P(sound | found)     verifier soundness: is a claimed pass actually true

History this module exists to prevent (all measured in this repo, in this order):

  * Phase-11-style gates computed P(pass | x in templates) and compared it against a
    frontier model's UNCONDITIONAL score over a real distribution. Conditional accuracy
    silently assumed P(x in F) = 1.0. Real out-of-template score: 0/10.
  * "Wired organ" counts incremented on import, not on coverage gain.
  * Receipts were quoted after the tree that produced them moved on (stale Nov 11-13
    numbers presented as current).

Rules this module enforces, mechanically:

  1. Every factor is a number that must point at a receipt FILE THAT EXISTS on disk.
     A missing receipt deletes the axis's claim: verdict FORFEIT. No file, no number.
  2. An axis with any factor missing is FORFEIT. "Unknown" is never "competitive".
  3. PARITY_AHEAD requires all three factors measured. Structural axes (cost, latency,
     verification integrity) may claim STRUCTURAL_ADVANTAGE with a receipt, never a
     benchmark PARITY they did not run.
  4. Measurement provenance is declared per axis. REAL_UNMODIFIED_TASKS means the tasks
     were not designed around the mechanism. DESIGN_EXAMPLES_ONLY caps the verdict at
     UNRANKED__DESIGN_EXAMPLES -- in-family accuracy is not frontier accuracy.
  5. GAP verdicts carry the factor shortfall as a multiplier, so a plan is revised by
     moving a named factor, not by adjectives.
  6. `project()` implements the pre-action loop: propose factor deltas for a planned
     action, get the predicted product, and the named axes it would flip. If the plan
     cannot reach the bar, the module says FAILURE -- before any code is written.

Zero model calls. Zero parameters. Deterministic given the tree.

Usage:
    python3 -m canonical.runtime.frontier_three_factor_gate_v1
    python3 -m canonical.runtime.frontier_three_factor_gate_v1 --json-out /tmp/gate.json
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any, Mapping

ROOT = pathlib.Path(__file__).resolve().parents[2]

SCHEMA = "BRAIN_FRONTIER_THREE_FACTOR_GATE_V1"
AUTHORITY = "NONE__PRODUCER_RUN_SANDBOX"

# ---------------------------------------------------------------------------
# The axis ledger. Every "ours" number names the receipt that carries it.
# Frontier numbers are published board/vendor numbers with source and date;
# they are NOT like-for-like harnesses unless the axis says so.
# ---------------------------------------------------------------------------

R_WHERE_LOSS = "canonical/action_intents/WHERE_THE_SWE_BENCH_LOSS_IS_20261124_V1.json"
R_MEME = "canonical/verification/MEME_PROTOCOL_BENCH_V1_SCORECARD_20261126.json"
R_GAP_LOOP = "canonical/verification/THE_GAP_CLOSES_THE_LOOP_20261124_V1.json"
R_TRANSFER = "canonical/Immediate_Results/transfer_correctness_probe_20261202_v1.json"
R_SHAPE = "canonical/Immediate_Results/one_or_two_witness_generalization_probe_20261202_rerun_v1.json"
R_ABLATION = "canonical/Immediate_Results/instant_learning_seeded_store_ablation_20261126_v1.json"
R_MODEL_VERIF = "canonical/verification/BRAIN_UNIFIED_MODEL_V1_VERIFICATION_20261020.json"

AXES: list[dict[str, Any]] = [
    {
        "id": "swe_resolve_real_distribution",
        "question": "Resolve a real repository issue under the issue's own tests",
        "frontier": {"value": 0.994, "label": "SWE-bench Pro V2, 642 tasks",
                     "source": "arXiv 2610.24206 board snapshot Nov 2026"},
        "factors": {
            "coverage": {"value": 0.558, "receipt": R_WHERE_LOSS,
                         "note": "55.8% of 128 judged tasks get >=1 candidate"},
            "found": {"value": 0.070, "receipt": R_WHERE_LOSS,
                      "note": "5/128 tasks resolve; 0.039/0.558 = 0.070 of covered tasks"},
            "sound": {"value": 1.0, "receipt": R_WHERE_LOSS,
                      "note": "referee re-runs the task's own tests; no false successes claimed"},
        },
        "provenance": "REAL_UNMODIFIED_TASKS",
        "kind": "product",
    },
    {
        "id": "swe_hard51",
        "question": "HARD-51 hard coding tasks",
        "frontier": {"value": 0.98, "label": "HARD-51, 51 tasks",
                     "source": "arXiv 2610.24206 board snapshot Nov 2026"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
    {
        "id": "terminal_bench_41",
        "question": "Terminal / sysadmin tasks",
        "frontier": {"value": 0.712, "label": "Terminal-Bench 4.1, 66 tasks",
                     "source": "tbench.ai board Nov 2026"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
    {
        "id": "osworld_computer_use",
        "question": "Desktop computer-use workflows",
        "frontier": {"value": 0.935, "label": "OSWorld-Verified (harness-mechanism agent)",
                     "source": "arXiv 2611.36988 Nov 2026; board 0.861 Oct 2026"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
    {
        "id": "fault_localization",
        "question": "Rank the file the expert patch touches rank-1",
        "frontier": {"value": 0.927, "label": "LocAgent-class file-level rank-1 (vendor)",
                     "source": "vendor numbers Nov 2026"},
        "factors": {
            "coverage": {"value": 1.0, "receipt": R_WHERE_LOSS,
                         "note": "whole-repo candidate scan; every candidate was in one file"},
            "found": {"value": 0.40, "receipt": R_WHERE_LOSS,
                      "note": "expert file rank-1 40.0% (42.8% with organ), rank-10 83.8%, 500 tasks"},
            "sound": {"value": 1.0, "receipt": R_WHERE_LOSS,
                      "note": "ranking judged against the expert patch, not self-reported"},
        },
        "provenance": "REAL_UNMODIFIED_TASKS",
        "kind": "product",
    },
    {
        "id": "instant_learning_cross_bug_transfer",
        "question": "A skill lifted from one verified fix repairs a DIFFERENT commit's bug "
                    "under that commit's own tests",
        "frontier": {"value": None,
                     "label": "no published zero-parameter closed-loop equivalent; "
                               "the honest bar is >=1 reproducible verified transfer",
                     "source": "research sweep 2026-12-02 (HSE/MemGovern/Probe/Tycho)"},
        "factors": {
            "coverage": {"value": 0.5, "receipt": R_SHAPE,
                         "note": "3/6 cross-commit applications fire at shape level (re-run 2026-12-02)"},
            "found": {"value": 0.0, "receipt": R_TRANSFER,
                      "note": "0/3 fired applications verified; 2 NO_EFFECT, 1 REGRESSION (1->4 failures)"},
            "sound": {"value": 1.0, "receipt": R_TRANSFER,
                      "note": "graded by the target commit's own tests, unpatched-fails confirmed first"},
        },
        "provenance": "REAL_UNMODIFIED_TASKS",
        "kind": "product",
    },
    {
        "id": "dependency_memory_meme",
        "question": "Dependency-correct memory ops (cascade, absence, aggregation, "
                    "tracking, deletion, exact recall)",
        "frontier": {"value": 0.03, "label": "MEME Cas 0.03 / Abs 0.01 mean across six systems",
                     "source": "arXiv 2605.12477"},
        "factors": {
            "coverage": {"value": 1.0, "receipt": R_MEME,
                         "note": "all 6 protocol operations instantiated, 36/36"},
            "found": {"value": 1.0, "receipt": R_MEME,
                      "note": "36/36 pass vs flat-retrieval control 12/36; re-run 2026-12-02 reproduced"},
            "sound": {"value": 1.0, "receipt": R_MEME,
                      "note": "judged by a from-scratch semi-naive evaluator; liar controls caught "
                              "(discrimination 0.833, 20 false-success claims refused)"},
        },
        "provenance": "REAL_PROTOCOL_INSTANCES",
        "kind": "product",
        "limits": "n=36, producer-run, self-written oracle. Ahead on a small honest sample.",
    },
    {
        "id": "single_exposure_learning_loop",
        "question": "Learn a procedure from ONE external document and recall it verifiably",
        "frontier": {"value": None,
                     "label": "no comparable one-shot closed loop published (test-time training "
                              "and ICL are transient; fast-weight retention is an open problem)",
                     "source": "research sweep 2026-12-02 (uTTT arXiv 2610.05484, FwPKM 2601.00671)"},
        "factors": {
            "coverage": {"value": 1.0, "receipt": R_GAP_LOOP,
                         "note": "one environment, one document, goal observed"},
            "found": {"value": 1.0, "receipt": R_GAP_LOOP,
                      "note": "learn 55.3 ms, recall 0.3 ms; prose-only control refused"},
            "sound": {"value": 1.0, "receipt": R_GAP_LOOP,
                      "note": "0 model calls, 0 stored parameters, 0 network at run time"},
        },
        "provenance": "REAL_UNMODIFIED_TASKS",
        "kind": "mechanism",
    },
    {
        "id": "cost_per_verified_action",
        "question": "Spend per verified answer",
        "frontier": {"value": 1.46, "label": "$1.46-$52.09 per solved terminal task",
                     "source": "Terminal-Bench 4.1 board rows Nov 2026"},
        "factors": {
            "coverage": {"value": 1.0, "receipt": R_MODEL_VERIF, "note": "whole verified surface"},
            "found": {"value": 0.0, "receipt": R_MODEL_VERIF,
                      "note": "$0.00, 0 model calls -- structural: no model on the path"},
            "sound": {"value": 1.0, "receipt": R_MODEL_VERIF, "note": "38/38 model checks pass"},
        },
        "provenance": "STRUCTURAL",
        "kind": "structural",
    },
    {
        "id": "narrow_op_latency",
        "question": "Latency of a verified memory/knowledge op",
        "frontier": {"value": None, "label": "seconds per agent step (frontier agents)",
                     "source": "board runtimes Nov 2026"},
        "factors": {
            "coverage": {"value": 1.0, "receipt": R_MEME, "note": "memory aggregate + query + protocol ops"},
            "found": {"value": 1.0, "receipt": R_MEME,
                      "note": "query 8 us, aggregate 94 us, 36 protocol instances in 4.7 ms"},
            "sound": {"value": 1.0, "receipt": R_MEME, "note": "same runs judge correctness"},
        },
        "provenance": "STRUCTURAL",
        "kind": "structural",
        "limits": "Scoped: inside the narrow op only. Not a benchmark axis.",
    },
    {
        "id": "verification_integrity",
        "question": "Fail-closed verdicts with witnesses, re-runnable at zero cost",
        "frontier": {"value": None, "label": "LLM judges and vendor harnesses; vericoding kernels "
                                              "exist but are not general agent practice",
                     "source": "CAPABILITY_VS_FRONTIER_20261126.md"},
        "factors": {
            "coverage": {"value": 1.0, "receipt": R_MODEL_VERIF, "note": "all gates, all engines"},
            "found": {"value": 1.0, "receipt": R_MODEL_VERIF, "note": "38/38 checks, ALL_GATES_PASS"},
            "sound": {"value": 1.0, "receipt": R_MODEL_VERIF,
                      "note": "negative controls refused; digest recomputes; byte-identical recompile"},
        },
        "provenance": "STRUCTURAL",
        "kind": "structural",
    },
    {
        "id": "conversational_memory",
        "question": "Long-horizon conversational memory QA",
        "frontier": {"value": 0.956, "label": "LongMemEval 95.60% / LoCoMo 93.60%",
                     "source": "arXiv 2608.29606"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
    {
        "id": "phd_science_qa",
        "question": "GPQA Diamond science QA",
        "frontier": {"value": 0.96, "label": "GPQA Diamond", "source": "trackers Nov 2026"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
    {
        "id": "hle_tools",
        "question": "Humanity's Last Exam with tools",
        "frontier": {"value": 0.732, "label": "HLE with tools", "source": "tracker Nov 2026"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
    {
        "id": "arc_agi_3_interactive",
        "question": "Learn an unfamiliar interactive game's mechanics and win",
        "frontier": {"value": 0.812, "label": "ARC-AGI-3 CONTESTED (vendor mirror 81.2% vs "
                                              "independent tracker top 7.78%)",
                     "source": "BenchLM/ARC boards Nov 2026; Tycho arXiv 2607.28287 RHAE 88-100"},
        "factors": {"coverage": {"value": None, "receipt": None},
                    "found": {"value": None, "receipt": None},
                    "sound": {"value": None, "receipt": None}},
        "provenance": "NO_MEASUREMENT",
        "kind": "product",
    },
]


def _receipt_exists(rel: str | None) -> bool:
    if not rel:
        return False
    return (ROOT / rel).is_file()


def evaluate_axis(axis: Mapping[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"id": axis["id"], "question": axis["question"],
                           "frontier": axis["frontier"], "provenance": axis["provenance"]}
    factors = axis["factors"]
    resolved = {}
    missing = []
    for name, f in factors.items():
        val, rec = f.get("value"), f.get("receipt")
        ok = val is not None and _receipt_exists(rec)
        resolved[name] = {"value": val, "receipt": rec, "receipt_exists": _receipt_exists(rec),
                          "counted": ok, "note": f.get("note", "")}
        if not ok:
            missing.append(name)
    out["factors"] = resolved
    if missing:
        out["verdict"] = "FORFEIT"
        out["why"] = f"no measured {', '.join(missing)} with an existing receipt; " \
                     f"unknown is not competitive"
        return out

    kind = axis.get("kind", "product")
    if kind == "structural":
        out["verdict"] = "STRUCTURAL_ADVANTAGE"
        out["product"] = None
        out["why"] = "advantage is structural (no model on the path), not a benchmark run"
        return out
    if kind == "mechanism":
        out["verdict"] = "MECHANISM_LEAD_UNRANKED"
        out["product"] = (resolved["coverage"]["value"] * resolved["found"]["value"]
                          * resolved["sound"]["value"])
        out["why"] = "measured closed loop with no published equivalent; not a benchmark parity claim"
        return out

    cov = resolved["coverage"]["value"]
    fnd = resolved["found"]["value"]
    snd = resolved["sound"]["value"]
    product = cov * fnd * snd
    out["product"] = product
    frontier = axis["frontier"].get("value")
    if frontier is None:
        # No published number to beat: the bar is existence + reproducibility.
        if product > 0:
            out["verdict"] = "PARITY_AHEAD" if axis["provenance"] == "REAL_UNMODIFIED_TASKS" \
                else "UNRANKED__DESIGN_EXAMPLES"
            out["why"] = f"product {product:.4f} > 0 against a bar of existence"
        else:
            out["verdict"] = "GAP"
            out["why"] = f"product {product:.4f} = 0 against a bar of >=1 verified instance"
        return out
    if axis["provenance"] == "DESIGN_EXAMPLES":
        out["verdict"] = "UNRANKED__DESIGN_EXAMPLES"
        out["why"] = f"product {product:.4f} measured on design examples only; " \
                     f"in-family accuracy is not frontier accuracy"
        return out
    if product >= frontier:
        out["verdict"] = "PARITY_AHEAD"
        out["why"] = f"product {product:.4f} >= frontier {frontier}"
    else:
        gap = frontier / product if product > 0 else float("inf")
        out["verdict"] = "GAP"
        out["shortfall_x"] = None if gap == float("inf") else round(gap, 1)
        out["why"] = (f"product {product:.4f} < frontier {frontier}"
                      + (f"; shortfall x{gap:.1f}" if gap != float("inf") else "; shortfall unbounded"))
    if axis.get("limits"):
        out["limits"] = axis["limits"]
    return out


def project(axis_id: str, *, coverage: float | None = None, found: float | None = None,
            sound: float | None = None) -> dict[str, Any]:
    """Pre-action projection: what would this planned action's factors do to the gate?

    Pass factor targets (0..1) for the axes the plan claims to move. The module answers
    with the predicted product, the predicted verdict, and the named gap that remains.
    A plan whose projection cannot reach the bar is a FAILURE -- say so before writing code.
    """
    axis = next((a for a in AXES if a["id"] == axis_id), None)
    if axis is None:
        return {"error": f"NO_SUCH_AXIS:{axis_id}"}
    cur = evaluate_axis(axis)
    proj = dict(cur)
    deltas = {}
    for name, v in (("coverage", coverage), ("found", found), ("sound", sound)):
        if v is not None:
            deltas[name] = v
    if deltas:
        f = dict(cur["factors"])
        for name, v in deltas.items():
            f[name] = dict(f[name])
            f[name]["value"] = v
            f[name]["projected"] = True
        proj["factors"] = f
        kind = axis.get("kind", "product")
        if kind == "product":
            cov, fnd, snd = (f["coverage"]["value"], f["found"]["value"], f["sound"]["value"])
            product = cov * fnd * snd
            proj["product"] = product
            frontier = axis["frontier"].get("value")
            if frontier is not None:
                if product >= frontier:
                    proj["verdict"] = "PROJECTED_PARITY_AHEAD"
                else:
                    proj["verdict"] = "PROJECTED_GAP"
                    proj["shortfall_x"] = round(frontier / product, 1) if product > 0 else None
            else:
                proj["verdict"] = "PROJECTED_PARITY_AHEAD" if product > 0 else "PROJECTED_GAP"
        proj["moved"] = deltas
    return proj


def evaluate_all() -> dict[str, Any]:
    axes = [evaluate_axis(a) for a in AXES]
    tally: dict[str, int] = {}
    for a in axes:
        tally[a["verdict"]] = tally.get(a["verdict"], 0) + 1
    return {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "formula": "P_real(pass) = P(x in G) * P(found | x in G, T) * P(sound | found)",
        "axes": axes,
        "tally": tally,
        "reading": (
            "GAP axes name the factor to move; FORFEIT axes have no receipt and claim nothing; "
            "STRUCTURAL_ADVANTAGE axes are won by mechanism, not by a benchmark run; "
            "no verdict in this document may be quoted without its receipt existing on disk."
        ),
        "cost": {"model_calls": 0, "parameters_written_to_weights": 0, "cost_usd": 0.0},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=None)
    ns = ap.parse_args(argv)
    result = evaluate_all()
    text = json.dumps(result, indent=1, sort_keys=True)
    if ns.json_out:
        p = pathlib.Path(ns.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8")
    w = max(len(a["id"]) for a in result["axes"])
    print(f"{'axis'.ljust(w)}  {'verdict':<26} product / frontier")
    for a in result["axes"]:
        prod = a.get("product")
        fr = a["frontier"].get("value")
        pstr = f"{prod:.4f}" if isinstance(prod, (int, float)) else "-"
        fstr = f"{fr}" if fr is not None else "-"
        print(f"{a['id'].ljust(w)}  {a['verdict']:<26} {pstr} / {fstr}   {a['why'][:60]}")
    print("TALLY:", json.dumps(result["tally"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())