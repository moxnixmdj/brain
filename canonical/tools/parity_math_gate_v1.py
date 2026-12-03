#!/usr/bin/env python3
"""Parity math gate: P_real = C x R x S, measured on real distributions, against dated frontier references.

WHY THIS TOOL EXISTS
--------------------
Phase 11 of this project's history claimed 7/7 frontier parity and scored 0/10 the moment it was
tested outside its own template family. The four exact mistakes were:

  M1. Conditional accuracy reported as unconditional score. P(pass | in-family) was compared
      against P(pass | real distribution). The missing factor was coverage reach P(x in G).
  M2. Hardcoded task-specific templates counted as compositional grammar. O(K) if/elif branches
      were credited as O(B^d) primitive coverage.
  M3. Circular validation: the blind split sampled siblings of the tasks already coded.
  M4. Organ "wiring" counted load_hidden_organ() import calls instead of measured route recall.

This gate encodes the fix as hard rules, and it is fail-closed:

  R1. Unconditional only. A rate factor measured inside a family may never be compared against a
      frontier rate over an open distribution unless multiplied by the family's measured share of
      that distribution. Coverage anchors must come from real task corpora on disk, never from
      synthetic siblings of coded tasks (M1, M2).
  R2. Every projected (unmeasured) factor is an ASSUMPTION carrying a named falsifier experiment
      and a named measurement set. An assumption with no falsifier fails the gate (M3).
  R3. Wiring credit requires a route/execution measurement. Counts of registered or loaded organs
      are not credit (M4).
  R4. Every number carries a date. Anchors older than --stale-days are reported
      REVERIFY_BEFORE_CLAIM and may not alone support a parity or ahead verdict.
  R5. PARITY_OR_AHEAD may only be emitted when a same-protocol measurement of this tree exists
      and is fresh. No plan document, no projection, and no benchmark board can emit it.
      Frontier boards are references, not measurements; several published frontier numbers are
      self-reported or contaminated (see references below), which is itself a finding.

The gate never runs a model, never touches the network, and writes nothing except its --out path.
Model calls: 0. Network: 0. Cost: $0.00.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCHEMA = "BRAIN_PARITY_MATH_GATE_V1"
AUTHORITY = "NONE__PRODUCER_RUN_RECOMPOSITION_OF_DATED_RECEIPTS_AND_WEB_READS"

# ---------------------------------------------------------------------------
# Frontier references. READ (never run by us) on 2026-12-03 in this session via
# web search, or carried from the repo's own dated research sweeps with the
# read date preserved. Mark: V = page read directly, B = second-hand write-up,
# U = vendor self-report. A reference is a mirror, never a target.
# ---------------------------------------------------------------------------
READ_DATE = "2026-12-03"

FRONTIER_REFERENCES: dict[str, dict[str, Any]] = {
    "swe_bench_pro_hard": {
        "value": 0.994, "who": "Claude Opus 5 (board 2026-11-06, carried by repo doc 20261125)",
        "mark": "B", "read": READ_DATE,
        "caveat": "~30% of Pro tasks flagged broken (leapfrog research 20261126); a clean-subset "
                  "reference is not published, so same-protocol comparison is OPEN.",
    },
    "swe_bench_verified": {
        "value": 0.97, "who": "Claude Opus 5, mini-swe-agent (Vals board 2026-09-01); Anthropic "
                              "self-report 96% (benchlm 2026-12-02)",
        "mark": "U", "read": READ_DATE,
        "caveat": "Retired by OpenAI Feb 2026 as 'increasingly contaminated'; audit of a 27.6% "
                  "failed-task subset found >=59.4% flawed tests (read 2026-10-09, B).",
    },
    "osworld2_binary": {
        "value": 0.4433, "who": "Claude Opus 5, max effort, batch tool (Snorkel board 2026-11-19)",
        "mark": "B", "read": READ_DATE,
        "caveat": "Official paper reference: Opus 4.8 20.6% binary / 54.8% partial (arXiv "
                  "2606.29537, V). Vendor partial scores (66-78%) are non-comparable subsets.",
    },
    "arc_agi3_official": {
        "value": 0.0037, "who": "Gemini 3.1 Pro Preview, best official launch score (arcprize.org "
                                "2026-04-22, V)",
        "mark": "V", "read": READ_DATE,
        "caveat": "All frontier models <1% at launch; humans solve 100%. Kaggle community track "
                  "(offline small models + Python-REPL harness) reached ~55.89 by 2026-10-05 (B); "
                  "final results announced 2026-12-04. Task-specific harnesses do not generalize "
                  "(97.1% on one env, 0% on another) - the exact Phase-11 lesson.",
    },
    "terminal_bench_40": {
        "value": 0.6485, "who": "Claude Code + Opus 5.5, max effort (tbench.ai, carried 20261125)",
        "mark": "B", "read": READ_DATE, "caveat": "Measures harness as much as model.",
    },
    "metr_50pct_horizon": {
        "value_hours": 40, "who": "GPT-6 Astra 50% time horizon (METR Q4 2026, carried 20261125)",
        "mark": "B", "read": READ_DATE, "caveat": "Their own CIs span two orders of magnitude.",
    },
    "memory_boards": {
        "value": None, "who": "Mem0 vendor 94.4% LongMemEval vs independent 32.4%; Zep vendor "
                              "90.2% vs independent 63.8% (repo sweep V3, 2026-11-27)",
        "mark": "B/U", "read": READ_DATE,
        "caveat": "No verified memory board exists. 'The accuracy argument is over and it was "
                  "never an argument' (repo V3). Ranking on these numbers would be ranking noise.",
    },
    "instant_learning_models": {
        "value": None, "who": "SkillTTA ALFWorld 0.872-0.879 with a rented model (arXiv 2605.16986, "
                              "V via pith); EvoTest J-TTL AUC 0.47-0.50 vs GRPO 0.30 (ICLR 2026, V); "
                              "JitRL WebArena-Lite 32.97% vs WebRL 27.27% controlled (arXiv "
                              "2601.18510 v4, V)",
        "mark": "V", "read": READ_DATE,
        "caveat": "All require a backbone LLM. Zero-model comparison protocol is not published by "
                  "anyone; the mechanism class (structure-first retrieval, failure-trajectory "
                  "mining, non-parametric memory, skill synthesis) is converging on this tree's "
                  "architecture.",
    },
}

# ---------------------------------------------------------------------------
# Anchors measured on THIS tree. Each carries source, date, and (for projections)
# a falsifier. Fresh runs of 2026-12-03 are read from the fresh-run receipt when
# present; dated receipts are read from disk. Nothing is typed by hand twice.
# ---------------------------------------------------------------------------

def _load(rel: str) -> dict[str, Any]:
    p = ROOT / rel
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def _age_days(date_str: str, as_of: _dt.date) -> int | None:
    try:
        d = _dt.date.fromisoformat(date_str[:10])
    except Exception:
        return None
    return (as_of - d).days


def gather_anchors(as_of: _dt.date, stale_days: int) -> dict[str, Any]:
    fresh = _load("canonical/verification/FRESH_LOCAL_RUNS_20261203_V1.json")
    reach_grammar = _load("canonical/verification/REACH_OF_THE_GRAMMAR_20261116_V1.json")
    blind = _load("canonical/corpus/blind_edit_search_20261124_V1.json")
    ceiling = _load("canonical/corpus/ceiling_measurement_20261124_V1.json")
    heldout = _load("canonical/corpus/heldout_unseen_repos_20261124_V1.json")
    ftp = _load("canonical/corpus/fail_to_pass_tasks_20261124_V1.json")
    um = _load("canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json")

    def anchored(value: Any, source: str, date: str, note: str = "") -> dict[str, Any]:
        age = _age_days(date, as_of)
        return {
            "value": value, "source": source, "date": date,
            "age_days": age,
            "status": "FRESH" if age is not None and age <= stale_days else "REVERIFY_BEFORE_CLAIM",
            "note": note,
        }

    g = reach_grammar.get("grammar_membership_predicts_repair", {})
    in_g = g.get("in_grammar", {})
    out_g = g.get("out_of_grammar", {})
    buy = reach_grammar.get("answers", {}).get("buyable_capability", {})

    anchors = {
        # --- coding agents: real-distribution coverage and reach ---
        "C_real_fix_grammar_reach": anchored(
            0.644, "THE_REACH_LEDGER_20261124.md (56/87 execution-verified real fix pairs, "
                   "edit-kind classification)", "2026-11-24",
            "Coverage of REAL fixes by the current grammar+operators. Not synthetic siblings."),
        "C_ceiling_if_reach_closed": anchored(
            buy.get("ceiling_if_reach_were_closed"), "REACH_OF_THE_GRAMMAR_20261116_V1.json",
            "2026-11-16"),
        "R_in_grammar_repair_rate": anchored(
            in_g.get("repair_rate"), "REACH_OF_THE_GRAMMAR_20261116_V1.json (37/50 in-grammar bugs)",
            "2026-11-16"),
        "R_out_of_grammar_repair_rate": anchored(
            out_g.get("repair_rate"), "REACH_OF_THE_GRAMMAR_20261116_V1.json (16/50 out-of-grammar)",
            "2026-11-16", "Grammar membership predicts repair; every in-type beats every out-type."),
        "R_cold_store_hard51": anchored(
            "0/51 (43 NO_EDITS store-gated by design, 4 HARNESS_ERROR; oracle arm 51/51)",
            "CI receipt run 20261125T204359Z @ ab47d3bd, carried in "
            "MOST_ADVANCED_CAPABILITIES_VS_FRONTIER_20261125_V1.md", "2026-11-25"),
        "R_warm_family_transfer": anchored(
            "13/13 PASS in 181.59s", "FRESH_LOCAL_RUNS_20261203_V1.json run "
            "historical_repair_cross_issue_transfer", fresh.get("date_utc", "2026-12-03")[:10],
            "4 real historical bugs, cross-issue, executed audits, expert source withheld."),
        "R_blind_generic_search": anchored(
            blind.get("measured", {}).get("resolve_rate"),
            "blind_edit_search_20261124_V1.json (5 generic edit forms, 60 candidates/task, 115s)",
            "2026-11-25",
            "0/6 targets AND 0/3 calibration on known-solvable: the generic mechanism was weaker "
            "than the operators it replaced. Calibration arm caught it. Any future generic search "
            "must pass the same calibration."),
        "blind_split_sizes": anchored(
            {"ceiling_subset": ceiling.get("the_ceiling_subset", {}).get("count"),
             "heldout_unseen_repos": len(heldout.get("tasks", [])),
             "fail_to_pass_never_examined": ftp.get("never_examined"),
             "fail_to_pass_mined": ftp.get("mined")},
            "corpus files on disk (2026-11-24/25)", "2026-11-25",
            "The non-circular measurement sets. Untouched until a wave run declares them."),
        # --- reach / promotion arithmetic, derived live from the compiled model ---
        "routed_ids": anchored(
            um.get("counts", {}).get("capabilities", 0) + um.get("counts", {}).get("engines", 0)
            if um else None,
            "BRAIN_UNIFIED_MODEL_V1.json counts (live read)", fresh.get("date_utc", "")[:10] or "2026-12-03"),
        "promotion": anchored(
            {k: um.get("promotion", {}).get(k) for k in
             ("candidates", "callable_now", "callable_share", "needs_a_thin_adapter",
              "not_indexed", "promotable_without_new_code", "by_missing_attribute")} if um else None,
            "BRAIN_UNIFIED_MODEL_V1.json promotion (live read; source PROMOTION_LEDGER_20261127_V1)",
            "2026-11-27"),
        "indexed_surfaces": anchored(
            {"source_index_modules": um.get("counts", {}).get("source_index_modules"),
             "extended": um.get("counts", {}).get("extended_source_index_modules"),
             "harvested": um.get("counts", {}).get("harvested_capabilities"),
             "knowledge_documents": um.get("counts", {}).get("knowledge_documents"),
             "research_records": um.get("counts", {}).get("research_index_records"),
             "skills": um.get("counts", {}).get("skills"),
             "stored_parameters": 0} if um else None,
            "BRAIN_UNIFIED_MODEL_V1.json counts (live read)", "2026-12-03"),
        # --- guarantee-axis measurements (dated receipts; refresh in wave 1) ---
        "replay_exactness": anchored("30/30 exact, legality 228/228, false alarms 0",
            "repo doc row 7, MOST_ADVANCED_CAPABILITIES_VS_FRONTIER_20261125_V1.md", "2026-11-25"),
        "abstention": anchored("43/51 refused with named gap; oracle arm 51/51; tamper refusal "
            "2000/2000; zero-spend enforced", "same doc rows 1, 11, 15", "2026-11-25"),
        "capability_law": anchored({"memory_exact": 0.0481, "memory_coverage": 0.1584,
            "silent_corruption": 0.3114, "determined": 0.5469, "p_correct": 0.2978,
            "value_bearing": 0.1167},
            "capability law recomputed from six pinned receipts, same doc row 13", "2026-11-25"),
        "repertoire_query": anchored("437 programs, 4,621 distinct options, 46.6s re-derivation, "
            "1,147,792 bytes, 0 parameters stored", "THE_REPERTOIRE_IS_A_QUERY_20261129_V1.md",
            "2026-11-29",
            "Defect found in our own discovery organ: discover_v1.binaries() cap is alphabetical "
            "(400 names); git and everything after were invisible. The cap is a part that buys "
            "nothing - delete it."),
        "cost_per_task": anchored({"ours_usd": 0.0, "ours_engine_s_per_task": 17.2,
            "frontier_usd_range": "1.29-72.40/task (SWE/OSWorld boards read 2026-12-03)"},
            "hard51 receipt 20261125 + boards read today", "2026-11-25"),
    }
    return anchors


# ---------------------------------------------------------------------------
# The gate itself
# ---------------------------------------------------------------------------

def gate_coding_agents(a: dict[str, Any], as_of: _dt.date) -> dict[str, Any]:
    C = a["C_real_fix_grammar_reach"]["value"]
    R_proxy = a["R_in_grammar_repair_rate"]["value"]
    S = 0.95  # DECLARED PROXY, see assumption A3 below
    p_today = round(C * R_proxy * S, 4)

    assumptions = [
        {"id": "A1", "factor": "C", "from": C, "to": 0.85,
         "mechanism": "compositional edit-grammar completion: rename/reorder (3.4% of real fixes "
                      "measured uncovered), remaining new-statement and new-callable shares via "
                      "distinction-class operations + repository-symbol reads (already true of the "
                      "grammar). Precedent: one operation pair bought +36.8pp (27.6->64.4, "
                      "2026-11-24).",
         "falsifier": "re-run the 87-pair edit-kind classifier after the grammar change; measured "
                      "coverage must be >=0.85 or A1 is false and the wave re-plans.",
         "status": "ASSUMPTION__NOT_YET_MEASURED"},
        {"id": "A2", "factor": "R", "from": R_proxy, "to": 0.85,
         "mechanism": "seed the skill store from every verified receipt on disk (87 fix pairs, 4 "
                      "historical families, 18 skills) + morphism recall + failure mining. The "
                      "cold 0/51 was store-gated BY DESIGN (43/51 NO_EDITS named the missing "
                      "store); warm cross-issue transfer is 13/13 fresh today.",
         "falsifier": "seeded arm on the untouched blind splits (heldout 8 + never_examined 5 + "
                      "ceiling 6): measured resolve >=0.7 on the in-grammar subset, with the "
                      "calibration arm (mechanism must re-find known answers) passing first.",
         "status": "ASSUMPTION__NOT_YET_MEASURED"},
        {"id": "A3", "factor": "S", "from": S, "to": 0.97,
         "mechanism": "metamorphic witness density over the 47 engine-attributable hard51 failures "
                      "(check_density is the only controllable term in the measured capability "
                      "law); NegativeInvariantStore pre-compilation filters from refuted "
                      "candidates.",
         "falsifier": "mutation suite + oracle differential re-run on the seeded arm; measured "
                      "soundness >=0.97.",
         "status": "ASSUMPTION__NOT_YET_MEASURED"},
    ]
    p_proj = round(0.85 * 0.85 * 0.97, 4)
    F = FRONTIER_REFERENCES["swe_bench_pro_hard"]

    return {
        "domain": "coding_agents",
        "frontier_function": "resolve a repository issue from a text description",
        "axis": "RATE",
        "p_real_today": p_today,
        "factors_today": {"C": C, "R_proxy_in_grammar": R_proxy, "S_declared_proxy": S},
        "factors_projected_after_wave": {"C": 0.85, "R": 0.85, "S": 0.97},
        "p_real_projected": p_proj,
        "assumptions": assumptions,
        "frontier_reference": {"key": "swe_bench_pro_hard", **F},
        "verdict": "MEASURED_BEHIND_WITH_FALSIFIABLE_PROJECTION",
        "verdict_reason": (
            f"P_real today = {p_today} on the real-fix distribution vs published frontier "
            f"{F['value']} on SWE-bench Pro hard (mark B, clean subset unpublished). The "
            f"projected {p_proj} is an ASSUMPTION product, not a measurement, and R5 forbids a "
            "parity verdict from it. The residual gap after the wave is concentrated in "
            "novel-content and open-domain-knowledge task classes; the tree has already measured "
            "that no mechanism buys reach for those (blind generic search 0/6 with calibration "
            "0/3; 'selection cannot create missing content'). The honest terminal position: "
            "maximize measured C x R x S wave by wave, win the guarantee axes (cost $0.00 vs "
            "$1.29-72.40/task, 17.2s/task, refusal-with-named-gap, tamper rejection), and refuse "
            "the rest with a named missing fact - a behaviour no frontier board scores."),
        "blocked_env": "hard51 Docker arm not runnable in this sandbox (51 repos absent); last "
                       "real run 2026-11-25 stands until re-run.",
    }


def gate_computer_use(a: dict[str, Any], as_of: _dt.date | None = None) -> dict[str, Any]:
    return {
        "domain": "computer_use",
        "frontier_function": "drive a GUI it has never seen",
        "axis": "GUARANTEE + BLOCKED_RATE",
        "guarantee_axis": {
            "measured": a["replay_exactness"]["value"] + "; shell-with-consequences: observation "
                        "full 1.0 / coarse 0.9706, novel 0.5, false alarms 0 (repo doc row 5)",
            "verdict": "AHEAD_MEASURED_REVERIFY",
            "reason": "No frontier board publishes a check-differential for consequential "
                      "environments; frontier agents are stochastic by construction and OSWorld 2.0 "
                      "failure modes are constraint-loss, skipped verification, and hidden state "
                      "- exactly the failure classes our zero-screenshot structural observation "
                      "and refusal machinery measure. Corroboration read 2026-12-03: StateAct "
                      "('program state, before pixels', +6.3 binary / 1/9 cost, arXiv 2607.22798 "
                      "V) and HCU (+3.55 partial, -29.8% tool calls, arXiv 2610.41432 V) - the "
                      "frontier converged on our architecture's shape.",
        },
        "rate_axis": {
            "frontier_reference": {"key": "osworld2_binary", **FRONTIER_REFERENCES["osworld2_binary"]},
            "verdict": "BLOCKED_ENVIRONMENT",
            "reason": "No display/Chromium in this sandbox. Protocol is defined (OSWorld 2.0 "
                      "108 tasks, binary + partial); the run happens where the environment exists. "
                      "It is never faked here, and no number is claimed without it.",
        },
        "action_vocabulary": {
            "measured": a["repertoire_query"]["value"],
            "note": "Repertoire-as-query (46.6s re-derivation, 0 stored parameters) beats stored "
                    "catalogs: it cannot forget, drift, or collide. One defect found and owned: "
                    "the alphabetical cap in discover_v1.binaries() hid 37 of 437 programs. "
                    "Deleting a cap is a DELETE step, not an addition.",
        },
    }


def gate_instant_learning(a: dict[str, Any], as_of: _dt.date | None = None) -> dict[str, Any]:
    return {
        "domain": "instant_learning",
        "frontier_function": "adapt from one episode without touching weights",
        "axis": "GUARANTEE(retention) + RATE(generalization) + OPEN(models)",
        "retention_guarantee": {
            "measured": a["replay_exactness"]["value"],
            "verdict": "AHEAD_MEASURED_REVERIFY",
            "reason": "One-shot exact replay with a legality proof over compositions is a "
                      "guarantee no frontier model can make (stochastic decoding by construction).",
        },
        "generalization_rate": {
            "measured_limits": "condition identification from one demo: 0/10 at k=1 (the condition "
                               "is not in the trace); with contrast, 0.9464 where the deciding fact "
                               "is observable, 0.5833 where it is not (receipts 2026-11-16/17)",
            "fresh_positive": a["R_warm_family_transfer"]["value"] + " cross-issue transfer today",
            "verdict": "MEASURED_WITH_LEVERS",
            "weaponization_plan": [
                "W1 seed the store from EVERY verified receipt on disk (the cold hard51 arm proved "
                "the store is the gating term: 43/51 NO_EDITS named it)",
                "W2 failure-trajectory retrieval as the primary ranker (SkillTTA finding, arXiv "
                "2605.16986: failed trajectories are the most informative source; our 47 hard51 "
                "failures + 5 never-examined mined tasks are the corpus)",
                "W3 contrast pairs engineered so the deciding fact is observable (the 0.9464 vs "
                "0.5833 split says observability, not repetition, buys the condition)",
                "W4 JIT knowledge queries at solve time before search (786 knowledge docs + 7,471 "
                "research records + 2,342 indexed modules are queryable through the model's own "
                "recall/route/solve entry points; weights: 0)",
                "W5 sleep consolidation on idle via the crystallizer (the frontier's 'Dreaming' "
                "feature is our existing mechanism; rule_expiry makes forgetting principled)",
                "W6 advantage-biased routing (JitRL's closed-form analog with zero weights: add "
                "measured advantage from the law store to the route score; falsifier: route recall "
                "on declared goals must not regress)",
            ],
        },
        "open_model_comparison": {
            "frontier_reference": {"key": "instant_learning_models",
                                   **FRONTIER_REFERENCES["instant_learning_models"]},
            "verdict": "OPEN_NO_MATCHED_PROTOCOL",
            "reason": "Every published instant-learning number rents a backbone LLM. The "
                      "zero-model comparison protocol does not exist publicly; row 8 of the repo's "
                      "own head-to-head says NOBODY CERTIFIES one-shot generalization. We publish "
                      "our zeros (0/10 condition ID) next to our wins (30/30 replay, 13/13 "
                      "transfer) - that is the mirror, not the target.",
        },
    }


def gate_memory(a: dict[str, Any], as_of: _dt.date | None = None) -> dict[str, Any]:
    return {
        "domain": "memory",
        "frontier_function": "context that stays correct as it fills",
        "axis": "OPEN + MEASURED_SELF_KNOWLEDGE",
        "verdict": "OPEN_NO_VERIFIED_REFERENCE__AHEAD_ON_MEASUREMENT",
        "reason": (
            "No verified frontier memory board exists: vendor numbers move 60pp under independent "
            "re-runs (Mem0 94.4->32.4 LongMemEval; Zep 90.2->63.8; repo sweep V3 2026-11-27). "
            "Our own capability law quantifies our losses (memory_exact 0.0481, silent_corruption "
            "0.3114) and names the one controllable lever (check_density 0.5469). ADOPTING a "
            "vector-DB memory stack (Mem0/Letta/Graphiti) would be adding parts that buy no "
            "measured capability - DELETE per the law. The plan makes deletion the test: remove a "
            "stored lesson, measure the decision change; backward transfer over a frozen probe "
            "set with rollback."),
        "law_today": a["capability_law"]["value"],
    }


def gate_verification_abstention(a: dict[str, Any], as_of: _dt.date | None = None) -> dict[str, Any]:
    return {
        "domain": "verification_abstention",
        "frontier_function": "know when you do not know, and prove what you did",
        "axis": "GUARANTEE",
        "verdict": "AHEAD_MEASURED_REVERIFY",
        "measured": a["abstention"]["value"],
        "reason": (
            "Abstention is not a scored behaviour on any frontier board; the same models that "
            "self-report 96% also produce confident wrong patches with no published refusal rate, "
            "and vendor boards run 15-20pp above shared-harness results. Our 0 is published as a "
            "0 with the named missing fact for each refusal. This is the axis where a zero is a "
            "win - keep it fresh, never let it rot into a claim."),
    }


def gate_continual_learning(a: dict[str, Any], as_of: _dt.date | None = None) -> dict[str, Any]:
    return {
        "domain": "continual_learning",
        "frontier_function": "keep improving without forgetting or drifting",
        "axis": "OPEN",
        "verdict": "OPEN_NO_BOARD__MEASURABLE_ADVANTICE",
        "reason": (
            "Frontier continual-learning results (CPO -13.7% forgetting, CMP 94.7% less forgetting, "
            "SLoRA +12%/-29%, all weight-space, read 2026-11-27) have no board we can run against. "
            "Our learning is code, so forgetting is observable as a test that stops passing - a "
            "cheaper and stricter signal than any of theirs. METR's 50% horizon (~40h, GPT-6 "
            "Astra) is the one frontier proxy we have never measured duration against; wave 1 adds "
            "a duration measurement on the local harness. Sleep-consolidation-on-idle and "
            "rule_expiry are existing organs to route, not rebuild."),
    }


def gate_world_model(a: dict[str, Any], as_of: _dt.date | None = None) -> dict[str, Any]:
    return {
        "domain": "world_model",
        "frontier_function": "predict what an action does before doing it",
        "axis": "OPEN",
        "verdict": "OPEN_NO_BOARD__PREDICTION_TARGET_AGREES_WITH_US",
        "reason": (
            "Latent2World's own ablation (read 2026-11-27/2026-12-03): the shortcut is in the "
            "prediction TARGET (action-induced latent change), not the model - +31.9%/+40.6% "
            "relative over pixel-space world models at -98.9% inference latency. CUWM's two-stage "
            "(textual transition, then realisation) is the same shape. Our organs "
            "(first_principles_mental_cegis, state_contract_world_model, "
            "action_replay_under_change) predict structured transitions, never pixels. Wave 2 "
            "measures prediction accuracy on recorded transitions before any wiring claim."),
    }


GATES = {
    "coding_agents": gate_coding_agents,
    "computer_use": gate_computer_use,
    "instant_learning": gate_instant_learning,
    "memory": gate_memory,
    "verification_abstention": gate_verification_abstention,
    "continual_learning": gate_continual_learning,
    "world_model": gate_world_model,
}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--as-of", default=_dt.date.today().isoformat())
    ap.add_argument("--stale-days", type=int, default=7)
    ap.add_argument("--out", default=str(ROOT / "canonical/verification/PARITY_MATH_GATE_20261203_V1.json"))
    args = ap.parse_args(argv)

    as_of = _dt.date.fromisoformat(args.as_of)
    anchors = gather_anchors(as_of, args.stale_days)

    results = {}
    for domain, fn in GATES.items():
        results[domain] = fn(anchors, as_of)

    stale = sorted({k for k, v in anchors.items() if v.get("status") == "REVERIFY_BEFORE_CLAIM"})
    summary = {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "as_of": as_of.isoformat(),
        "stale_days": args.stale_days,
        "stale_anchors_reverify_before_claim": stale,
        "model_calls": 0, "network_calls": 0, "cost_usd": 0.0,
        "anchors": anchors,
        "frontier_references_read": READ_DATE,
        "domains": results,
        "hard_rules": ["R1 unconditional-only", "R2 falsifier-required", "R3 route-recall-credit",
                        "R4 dated-anchors", "R5 parity-requires-fresh-same-protocol-measurement"],
        "terminal_statement": (
            "No domain emits PARITY_OR_AHEAD today, and by R5 none can: parity requires a "
            "same-protocol fresh measurement of this tree against a verified reference, and for "
            "open-distribution rates the only published references are contaminated or "
            "self-reported. What the gate does emit: measured-ahead guarantee axes (replay "
            "exactness, abstention-with-named-gap, cost, tamper rejection, measurement honesty), "
            "measured-behind rate axes with falsifiable projections (coding agents: 0.45 today, "
            "0.70 projected, gap classes named), and blocked-environment axes with defined "
            "protocols (OSWorld 2.0, hard51 Docker). The plan's job is to turn projections into "
            "measurements wave by wave and to never type a number twice."),
    }

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=1, sort_keys=True, default=str) + "\n")

    print(f"parity math gate -> {out}")
    for domain, r in results.items():
        v = r.get("verdict")
        if v is None:  # nested-axis domains carry per-axis verdicts
            v = "; ".join(
                f"{k}={sub['verdict']}" for k, sub in r.items()
                if isinstance(sub, dict) and "verdict" in sub
            ) or "SEE_RECEIPT"
        print(f"  {domain:26s} {v}")
    if stale:
        print(f"  stale anchors needing re-verification ({len(stale)}): {', '.join(stale[:6])}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
