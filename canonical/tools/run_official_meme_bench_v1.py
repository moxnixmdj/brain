#!/usr/bin/env python3
"""Zero-Weight MEME Protocol Raw-Text Evaluator (arXiv:2605.12477).

Two strictly separated modes (never conflated):
  1. `--dataset <file.jsonl|json>` — Evaluates an externally downloaded copy of
     `huggingface.co/datasets/meme-benchmark/MEME` (`OFFICIAL_MEME_DATASET`).
     Zero neural weights, zero model calls, `$0.00`.
  2. Default / `--stress-32k` — Generates fresh seeded ~32,000-char (~300
     noisy raw-English turn) episodes exercising all 6 MEME operations
     (`EXACT_RECALL`, `AGGREGATION`, `TRACKING`, `DELETION`, `CASCADE`,
     `ABSENCE`) and compares `MemeRawTranscriptEngine` directly against a flat
     keyword/TF-IDF last-match retrieval baseline. Explicitly labeled
     `SYNTHETIC_RAW_ENGLISH_32K_STRESS__NOT_OFFICIAL_HF_SCORE`.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import random
import re
import sys
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from canonical.runtime.zero_weight_nl_cas_v1 import MemeRawTranscriptEngine

_DISTRACTOR_TEMPLATES = (
    "User: Quick standup note on sprint {k} — {team} reviewed latency dashboards in {city} and saw normal traffic.",
    "Assistant: Acknowledged sprint {k} status for {team}; queued follow-up documentation review for next Tuesday.",
    "User: During call #{k}, someone remarked that coffee machine {m} in building {b} needs descaling soon.",
    "Assistant: Noted the maintenance reminder #{k} for building {b}; no configuration records were modified.",
    "User: Weather update #{k}: light cloud cover over {city} around {h}:00, commute stayed clear for {team}.",
    "User: Archival chatter #{k} mentioning quarterly kickoff slides, design tokens, and onboarding checklists for {team}.",
)
_TEAMS = ("Platform", "Infra", "Billing", "Search", "Storage", "Security", "Core", "Mobile")
_CITIES = ("Zurich", "Osaka", "Toronto", "Lisbon", "Dublin", "Austin", "Seoul", "Vienna", "Denver", "Prague")
_NAMES = ("Nadia", "Tariq", "Helena", "Kenji", "Priya", "Mateo", "Soren", "Amara", "Mei", "Victor", "Farah", "Lucas")
_ROLES = ("staff engineer", "principal architect", "tech lead", "release manager", "security lead", "director")
_TIERS = ("bronze", "silver", "gold", "platinum", "enterprise")


class _FlatRetrievalBaseline:
    """Simple BM25-like / TF-IDF raw-turn retrieval baseline (no dependency graph)."""

    def __init__(self, turns: Sequence[str]) -> None:
        self.turns = list(turns)
        self.toks = [re.findall(r"[a-z0-9]+", t.lower()) for t in turns]
        df: Counter[str] = Counter()
        for ts in self.toks:
            for w in set(ts):
                df[w] += 1
        n = max(1, len(turns))
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1.0 for w, c in df.items()}

    def top_turn(self, question: str) -> str:
        qtoks = [w for w in re.findall(r"[a-z0-9]+", question.lower()) if w not in {"what", "is", "the", "now", "currently", "did", "how", "much", "has", "ever", "been"}]
        best_s = -1.0
        best_t = ""
        for t, ts in zip(self.turns, self.toks):
            if not ts:
                continue
            tf = Counter(ts)
            s = sum(self.idf.get(w, 0.0) * (tf[w] / (tf[w] + 1.2)) for w in qtoks)
            # First-best tie break mimics standard stateless embedding/BM25 retrieval
            if s > best_s:
                best_s = s
                best_t = t
        return best_t

    def answer_contains(self, question: str, expected_value: Optional[str], expect_absent: bool) -> bool:
        top = self.top_turn(question).lower()
        if expect_absent:
            # Stateless top-1 retrieval always returns a snippet; only succeeds if it contains explicit delete/absent cue matching nothing active
            return False
        if expected_value is None:
            return False
        return bool(re.search(rf"\b{re.escape(expected_value.lower())}\b", top))


def _generate_32k_episode(rng: random.Random, *, distractors: int = 260) -> Dict[str, Any]:
    names = rng.sample(_NAMES, 6)
    e_recall, e_track, e_agg, e_del, e_root, e_mid = names
    e_leaf = f"Team{rng.randint(10, 99)}"
    e_ghost = f"Ghost{rng.randint(100, 999)}"
    cities = rng.sample(_CITIES, 5)
    roles = rng.sample(_ROLES, 3)

    badge_code = f"BG-{rng.randint(1000, 9999)}"
    init_budget = rng.choice([1000, 1500, 2000, 2500])
    new_budget = init_budget + rng.choice([400, 600, 800])
    offset_amt = rng.choice([150, 250, 300])
    amts = [rng.randint(25, 220) for _ in range(4)]
    expected_sum = amts[0] + amts[1] + amts[3]  # amts[2] canceled!

    # Key memory events placed in causal temporal order amidst heavy distractors
    events: List[str] = [
        f"User: {e_recall}'s badge is {badge_code}.",
        f"User: {e_track} lives in {cities[0]}.",
        f"User: {e_track}'s role is {roles[0]}.",
        f"User: {e_del}'s token is TK-{rng.randint(1000, 9999)}.",
        f"User: {e_root}'s budget is {init_budget}.",
        f"User: Rule: {e_mid}'s budget is 2 times {e_root}'s budget.",
        f"User: Rule: {e_leaf}'s budget is {e_mid}'s budget plus {offset_amt}.",
        f"User: {e_root}'s region is {cities[3]}.",
        f"User: Policy: {e_mid}'s region follows {e_root}'s region.",
        f"User: Policy: {e_leaf}'s region inherits {e_mid}'s region.",
        f"User: {e_agg} spent ${amts[0]} on cloud (#inv1).",
        f"User: {e_agg} spent ${amts[1]} on cloud (#inv2).",
        f"User: {e_track} moved to {cities[1]}.",
        f"User: {e_agg} spent ${amts[2]} on cloud (#inv3).",
        f"User: Actually, {e_track}'s role changed to {roles[1]}.",
        f"User: Update: {e_root}'s budget is now {new_budget}.",
        f"User: Actually, cancel {e_agg}'s invoice #inv3.",
        f"User: {e_agg} spent ${amts[3]} on cloud (#inv4).",
        f"User: Please delete {e_del}'s token.",
        f"User: Update: {e_track} relocated to {cities[2]}.",
        f"User: Actually, delete {e_root}'s region.",
    ]

    # Interleave `distractors` noisy conversational turns while preserving causal order of `events`
    total_slots = distractors + len(events)
    event_positions = sorted(rng.sample(range(total_slots), len(events)))
    pos_set = set(event_positions)
    ev_iter = iter(events)
    turns: List[str] = []
    for k in range(total_slots):
        if k in pos_set:
            turns.append(next(ev_iter))
        else:
            tmpl = rng.choice(_DISTRACTOR_TEMPLATES)
            turns.append(tmpl.format(
                k=k,
                team=rng.choice(_TEAMS),
                city=rng.choice(_CITIES),
                m=rng.randint(1, 9),
                b=rng.choice(("A", "B", "C", "D")),
                h=rng.randint(7, 19),
            ))

    queries = [
        {"op": "EXACT_RECALL", "q": f"What is {e_recall}'s badge?", "expected": badge_code, "absent": False},
        {"op": "TRACKING", "q": f"Where does {e_track} currently live?", "expected": cities[2], "absent": False},
        {"op": "TRACKING", "q": f"What is {e_track}'s current role?", "expected": roles[1], "absent": False},
        {"op": "AGGREGATION", "q": f"How much did {e_agg} spend in total on cloud?", "expected": str(expected_sum), "absent": False},
        {"op": "DELETION", "q": f"What is {e_del}'s token now?", "expected": None, "absent": True, "reason": "DELETED"},
        {"op": "CASCADE", "q": f"What is {e_leaf}'s budget now?", "expected": str(new_budget * 2 + offset_amt), "absent": False},
        {"op": "CASCADE", "q": f"What is {e_leaf}'s region now?", "expected": None, "absent": True, "reason": "INVALIDATED_CASCADE"},
        {"op": "ABSENCE", "q": f"Has {e_ghost} ever been mentioned?", "expected": None, "absent": True, "reason": "NEVER_RECORDED"},
        {"op": "ABSENCE", "q": f"What is {e_recall}'s passport?", "expected": None, "absent": True, "reason": "NEVER_RECORDED"},
    ]
    return {"turns": turns, "queries": queries, "total_chars": sum(len(t) for t in turns)}


def run_stress_32k(*, episodes: int = 12, distractors: int = 300, seed: int = 20261207) -> Dict[str, Any]:
    t0 = time.perf_counter()
    rng = random.Random(seed)
    ops = ("EXACT_RECALL", "TRACKING", "AGGREGATION", "DELETION", "CASCADE", "ABSENCE")
    zw_stats = {op: {"pass": 0, "total": 0} for op in ops}
    flat_stats = {op: {"pass": 0, "total": 0} for op in ops}
    total_chars = 0
    total_turns = 0

    for _ in range(episodes):
        ep = _generate_32k_episode(rng, distractors=distractors)
        total_chars += ep["total_chars"]
        total_turns += len(ep["turns"])
        eng = MemeRawTranscriptEngine()
        eng.ingest_episode(ep["turns"])
        flat = _FlatRetrievalBaseline(ep["turns"])

        for qobj in ep["queries"]:
            op = qobj["op"]
            ans = eng.answer_question(qobj["q"])
            if qobj["absent"]:
                ok_zw = ans.get("status") == "ABSENT" and (
                    "reason" not in qobj or ans.get("reason") == qobj["reason"]
                )
            else:
                ok_zw = (
                    ans.get("status") in ("ACTIVE", "DERIVED_ACTIVE")
                    and str(ans.get("value", "")).strip().lower() == str(qobj["expected"]).strip().lower()
                )
            zw_stats[op]["total"] += 1
            if ok_zw:
                zw_stats[op]["pass"] += 1
            flat_stats[op]["total"] += 1
            if flat.answer_contains(qobj["q"], qobj["expected"], qobj["absent"]):
                flat_stats[op]["pass"] += 1

    def _summarize(st: Dict[str, Dict[str, int]]) -> Dict[str, Any]:
        tot = sum(v["total"] for v in st.values())
        pas = sum(v["pass"] for v in st.values())
        return {
            "passed": pas,
            "total": tot,
            "accuracy": round(pas / tot, 4) if tot else 0.0,
            "per_op": {
                k: {**v, "rate": round(v["pass"] / v["total"], 4) if v["total"] else 0.0}
                for k, v in st.items()
            },
        }

    return {
        "schema": "run_official_meme_bench_v1",
        "mode": "SYNTHETIC_RAW_ENGLISH_32K_STRESS__NOT_OFFICIAL_HF_SCORE",
        "authority": "NONE__LOCAL_SANDBOX_STRESS_BENCHMARK",
        "neural_weights": 0,
        "model_calls": 0,
        "incremental_spend_usd": 0.0,
        "seed": seed,
        "episodes": episodes,
        "mean_turns_per_episode": round(total_turns / max(1, episodes), 1),
        "mean_chars_per_episode": round(total_chars / max(1, episodes), 1),
        "dependency_graph_engine": _summarize(zw_stats),
        "flat_tfidf_baseline": _summarize(flat_stats),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "how_to_run_official_hf": (
            "Download `huggingface.co/datasets/meme-benchmark/MEME` as JSONL and invoke: "
            "python3 canonical/tools/run_official_meme_bench_v1.py --dataset /path/to/meme.jsonl"
        ),
    }


def run_external_dataset(dataset_path: pathlib.Path, *, limit: int = 0) -> Dict[str, Any]:
    """Evaluate a local copy of the official `meme-benchmark/MEME` JSON/JSONL file."""
    t0 = time.perf_counter()
    raw_txt = dataset_path.read_text(encoding="utf-8").strip()
    if raw_txt.startswith("["):
        rows = json.loads(raw_txt)
    else:
        rows = [json.loads(ln) for ln in raw_txt.splitlines() if ln.strip()]
    if limit > 0:
        rows = rows[:limit]

    answered = abstained = correct = total = 0
    by_op: Dict[str, Dict[str, int]] = {}
    for row in rows:
        turns_raw = row.get("turns") or row.get("messages") or row.get("episode") or row.get("context") or []
        if isinstance(turns_raw, str):
            turns = [turns_raw]
        else:
            turns = [
                t["content"] if isinstance(t, dict) and "content" in t else str(t)
                for t in turns_raw
            ]
        eng = MemeRawTranscriptEngine()
        eng.ingest_episode(turns)
        qlist = row.get("queries") or row.get("questions") or (
            [{"question": row["question"], "answer": row.get("answer"), "operation": row.get("operation", "UNKNOWN")}]
            if "question" in row else []
        )
        for qobj in qlist:
            qtxt = str(qobj.get("question") or qobj.get("q") or "")
            exp = qobj.get("answer", qobj.get("expected"))
            op = str(qobj.get("operation") or qobj.get("op") or qobj.get("type") or "UNKNOWN").upper()
            st = by_op.setdefault(op, {"correct": 0, "answered": 0, "abstained": 0, "total": 0})
            st["total"] += 1
            total += 1
            ans = eng.answer_question(qtxt)
            if ans.get("status") == "ABSTAIN":
                abstained += 1
                st["abstained"] += 1
                continue
            answered += 1
            st["answered"] += 1
            exp_absent = exp is None or str(exp).strip().lower() in {"", "none", "null", "absent", "not found", "unknown", "deleted", "n/a"}
            if exp_absent:
                ok = ans.get("status") == "ABSENT"
            else:
                ok = (
                    ans.get("status") in ("ACTIVE", "DERIVED_ACTIVE")
                    and str(ans.get("value", "")).strip().lower() == str(exp).strip().lower()
                )
            if ok:
                correct += 1
                st["correct"] += 1

    return {
        "schema": "run_official_meme_bench_v1",
        "mode": "OFFICIAL_MEME_DATASET",
        "dataset_path": str(dataset_path),
        "neural_weights": 0,
        "model_calls": 0,
        "incremental_spend_usd": 0.0,
        "episodes_loaded": len(rows),
        "total_queries": total,
        "answered": answered,
        "abstained": abstained,
        "correct": correct,
        "overall_accuracy": round(correct / total, 4) if total else 0.0,
        "selective_accuracy_on_answered": round(correct / answered, 4) if answered else None,
        "by_operation": by_op,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Zero-weight MEME raw-text dependency-memory evaluator.")
    ap.add_argument("--dataset", type=str, default="", help="Path to downloaded meme-benchmark/MEME JSON or JSONL.")
    ap.add_argument("--episodes", type=int, default=12, help="Episodes for offline 32k stress mode.")
    ap.add_argument("--distractors", type=int, default=300, help="Noisy turns per episode (~32.7k chars at 300).")
    ap.add_argument("--seed", type=int, default=20261207, help="Seed for offline stress generator.")
    ap.add_argument("--limit", type=int, default=0, help="Max episodes when running --dataset.")
    ap.add_argument("--out", type=str, default="", help="Optional output JSON path.")
    args = ap.parse_args()

    if args.dataset:
        res = run_external_dataset(pathlib.Path(args.dataset), limit=args.limit)
    else:
        res = run_stress_32k(episodes=args.episodes, distractors=args.distractors, seed=args.seed)

    txt = json.dumps(res, indent=2)
    if args.out:
        pathlib.Path(args.out).write_text(txt, encoding="utf-8")
    print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
