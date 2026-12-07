"""Phases F-I Honest Paired Blind Gate V1 (0 neural weights, $0.00).

Validates every newly engineered compositional primitive using PAIRED (POS / NEG / UNKNOWN)
and UNSEEN inputs to enforce strict fail-closed calibration and prevent circular validation:
  1. Silent-wrong regression delete (`MinStack`, `LRUCache`, `TokenBucket` abstain; `Westphalia` -> `None`)
  2. General passive + temporal partial-order DRT (`Before`/`After`, transitivity, POS/NEG/UNKNOWN)
  3. Quantifier negation (`Not all ...`) & restrictive `only` (contrapositive FALSE, modus ponens TRUE, bare cond UNKNOWN)
  4. Declarative equation-graph solver (forward + bisection inversion + scaling) + 3x3 real eigenvalues + non-hom ODEs w/ resonance
  5. Data-driven multi-stage DevOps / POSIX pipeline compiler (arbitrary `sqlite3|jq|zstd|s3`, `pg_dump|gzip|sha256`, garbage abstain)
  6. Bounded non-monotone 2-site simultaneous AST repair (stateful sliding-window `RateLimiter` + unseen 2-bug `RingQuota` class)
  7. Structured regex AST literal mutator + live `AngelicCEGIS` guard abduction + `CDCLNogoodTable` pruning
  8. `SoftMatcha 2` C99 2-stage 65,536-bucket bigram directory parity + dynamic corpus-pruned `soft_search`
  9. 4-loop instant learning: `DBSPZSetMemory` (+1/-1 retraction) + `MemRLUtilityMemory` Q-rerank + `HippoRAG 2` multi-hop PPR + `wave47_48` skill compile
 10. `L#` `PartialApartnessLearner` (3-state hidden counter Mealy machine) + latent-state hidden-key grid world solve
"""

from __future__ import annotations

import math
import tempfile
from pathlib import Path

from canonical.runtime._zw_accel import CompactFMIndex
from canonical.runtime._zw_world_kb import StructuredWorldKB
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


def test_fi_1_fail_closed_silent_wrong_deletions() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Greenfield stateful / multi-method classes MUST NOT trigger scalar `min(x, y)` / `max(x, y)` hallucination!
    for prompt in (
        "Write a MinStack class supporting push(x), pop(), top(), and get_min() all in O(1) time.",
        "Implement a thread-safe LRUCache class with get(key) and put(key, value) and max capacity.",
        "Build a MaxHeap class supporting insert(v), peek_max(), and pop_max() methods.",
        "Design a TokenBucket rate limiter class with allow(ts) and refill(ts).",
    ):
        res = core.jit_hypothesis_probe(prompt)
        assert res.get("mode") != "property_prose_synthesis", f"Hallucinated scalar body on {prompt!r}: {res}"
        assert res.get("weights") == 0

    # Valid binary scalar request MUST STILL synthesize exact `min` / `max`
    ok_min = core.jit_hypothesis_probe("Return the minimum of two numbers x and y.")
    assert ok_min.get("mode") == "property_prose_synthesis"
    assert "min" in str(ok_min.get("result")) or "<" in str(ok_min.get("result"))

    # Empty-context un-stored historical Wh-questions MUST return None (not [])!
    assert core.reason_english("", "What year was the Treaty of Westphalia signed?") is None
    assert core.reason_english("", "Who painted the Battle of San Romano?") is None
    assert core.reason_english("", "What does the Xyzzy protocol encode?") is None


def test_fi_2_passive_temporal_partial_order_paired() -> None:
    core = UnifiedZeroWeightCoreV1()
    ctx = (
        "Before the contract was signed by Director, the draft was reviewed by Counsel. "
        "After the contract was signed by Director, the deposit was wired by Treasury."
    )
    # Direct + 2-hop transitive temporal precedence
    assert core.reason_english(ctx, "Was the draft reviewed before the contract was signed?") is True
    assert core.reason_english(ctx, "Was the contract signed before the draft was reviewed?") is False
    assert core.reason_english(ctx, "Was the deposit wired after the contract was signed?") is True
    assert core.reason_english(ctx, "Was the draft reviewed before the deposit was wired?") is True
    assert core.reason_english(ctx, "Was the deposit wired before the draft was reviewed?") is False
    # Passive agent recovery
    assert core.reason_english(ctx, "Was the draft reviewed by Counsel?") is True
    assert core.reason_english(ctx, "Was the draft reviewed by Treasury?", open_world=True) is None


def test_fi_3_quantifier_negation_and_only_fol_paired() -> None:
    core = UnifiedZeroWeightCoreV1()
    # "Not all C can VP" => bare member of C is UNKNOWN (None), NOT True or False!
    ctx_nf = "Not all senior operators can reboot clusters. Nadia is a senior operator."
    assert core.reason_english(ctx_nf, "Can Nadia reboot clusters?") is None

    # "Only C who Cond can VP" => contrapositive (~Cond -> ~VP) is FALSE,
    # modus ponens (VP -> Cond) is TRUE, bare Cond without `all`/`iff` is UNKNOWN (None)!
    ctx_only = (
        "Only analysts who passed screening can read ledgers. "
        "Omar is an analyst. Omar has not passed screening. "
        "Priya is an analyst. Priya passed screening. "
        "Quinn can read ledgers."
    )
    assert core.reason_english(ctx_only, "Can Omar read ledgers?") is False
    assert core.reason_english(ctx_only, "Can Priya read ledgers?") is None
    assert core.reason_english(ctx_only, "Did Quinn pass screening?") is True


def test_fi_4_declarative_equation_graph_3x3_eigen_and_nonhom_ode() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Declarative equation graph: forward, bisection inverse, and scaling across unseen physics/chem/info laws
    ph = core.solve_math("Using the Henderson-Hasselbalch equation, find pH with pKa = 3.75, [A-] = 0.4, [HA] = 0.1.")
    assert isinstance(ph, (int, float)) and abs(ph - (3.75 + math.log10(4.0))) < 1e-4

    base_inv = core.solve_math("Henderson-Hasselbalch buffer: pH = 4.75, pKa = 3.75, [HA] = 0.05. Find [A-].")
    assert isinstance(base_inv, (int, float)) and abs(base_inv - 0.5) < 1e-3

    cap = core.solve_math("Shannon-Hartley channel capacity with B = 10 and snr = 7.")
    assert cap == 30

    pend_scale = core.solve_math("If a simple pendulum length quadruples, by what factor does period change?")
    assert pend_scale == 2

    # Unseen 3x3 real symmetric matrix: diag(4, [[5, 2], [2, 2]]) -> eigenvalues 1, 4, 6
    eigs = core.solve_math("Find eigenvalues of [[4, 0, 0], [0, 5, 2], [0, 2, 2]]")
    assert eigs == [1, 4, 6], f"Unexpected 3x3 eigenvalues: {eigs}"

    # Non-homogeneous ODEs: regular exponential, resonant exponential, sinusoidal
    ode1 = str(core.solve_math("Solve y'' - 4y = e^(3x)"))
    assert "e^(-2x)" in ode1 and "e^(2x)" in ode1 and "(1/5)*e^(3x)" in ode1, ode1
    ode2 = str(core.solve_math("Solve y'' - y = e^x"))
    assert "(1/2)*x*e^x" in ode2, ode2
    ode3 = str(core.solve_math("Solve y'' + 9y = cos(x)"))
    assert "cos(3x)" in ode3 and "(1/8)*cos(x)" in ode3, ode3

    # External TSV + synonym shard contracts (zero regex)
    with tempfile.TemporaryDirectory() as td:
        tsv_p = Path(td) / "wiki.tsv"
        tsv_p.write_text("westphalia_treaty\tyear\t1648\nargon\tboiling_point_k\t87.3\n", encoding="utf-8")
        syn_p = Path(td) / "syns.tsv"
        syn_p.write_text("rapid\tquick,fast,swift\n", encoding="utf-8")
        kb = StructuredWorldKB()
        assert kb.ingest_tsv_shard(tsv_p) == 2
        assert kb.lookup("westphalia_treaty", "year") == 1648
        syns = kb.ingest_synonym_shard(syn_p)
        assert "quick" in syns["rapid"]


def test_fi_5_data_driven_devops_pipeline_compiler_paired() -> None:
    core = UnifiedZeroWeightCoreV1()
    p1 = core.compile_devops_goal(
        "Export table orders from /srv/shop.db using sqlite3, filter JSON with jq, "
        "compress with zstd to /tmp/orders.zst, and upload to s3://backups/orders.zst."
    )
    assert p1["status"] == "planned" and p1["safe"] is True and p1["partial_order_valid"] is True
    ops1 = [s["op"] for s in p1["steps"]]
    assert ops1 == ["sqlite_export", "jq_transform", "zstd_compress", "s3_upload"], ops1
    assert p1["steps"][0]["tool"] == "sqlite3" and "/srv/shop.db" in p1["steps"][0]["command"]
    assert "s3://backups/orders.zst" in p1["steps"][-1]["command"]

    # Second distinct pipeline shape: pg_dump -> gzip -> sha256sum
    p2 = core.compile_devops_goal(
        "Dump postgres database /var/pg, archive with gzip to /tmp/db.tar.gz, and compute sha256 checksum."
    )
    assert p2["status"] == "planned" and [s["op"] for s in p2["steps"]] == [
        "postgres_dump", "gzip_compress", "sha256_verify"
    ]

    # Live CLI discovery fallback for arbitrary user-supplied tool name
    p3 = core.compile_devops_goal("Convert /tmp/raw.csv using duckdb.", installed_tools=["duckdb"])
    assert p3["status"] == "planned" and p3["steps"][0]["tool"] == "duckdb"
    assert p3["steps"][0]["source"] == "live_cli_discovery"

    # Negative / non-DevOps prose MUST abstain honestly!
    p_bad = core.compile_devops_goal("Explain why autumn leaves turn gold in October.")
    assert p_bad["status"] == "abstained" and p_bad["steps"] == []


def test_fi_6_non_monotone_two_site_simultaneous_swe_repair() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Two coupled boundary bugs in a single stateful class; one test verifies BOTH at once!
    src = (
        "class SlidingQuota:\n"
        "    def __init__(self, cap, span):\n"
        "        self.cap = cap\n"
        "        self.span = span\n"
        "        self.events = []\n"
        "    def admit(self, ts):\n"
        "        self.events = [t for t in self.events if ts - t <= self.span]\n"
        "        if len(self.events) > self.cap:\n"
        "            return False\n"
        "        self.events.append(ts)\n"
        "        return True\n"
    )
    tests = [
        "q = SlidingQuota(2, 5)\n"
        "assert q.admit(1) is True\n"
        "assert q.admit(3) is True\n"
        "assert q.admit(5) is False\n"
        "assert q.admit(6) is True\n"
        "assert q.admit(6) is False\n"
    ]
    res = core.futamura.closed_loop_swe_repair(src, tests)
    assert res["status"] == "repaired", res
    assert res["repair_mode"].startswith("simultaneous_2site:"), res["repair_mode"]
    # Verify on unseen holdout parameters!
    ns: dict = {}
    exec(compile(res["patched_source"], "<holdout>", "exec"), ns, ns)
    hq = ns["SlidingQuota"](1, 10)
    assert hq.admit(0) is True
    assert hq.admit(9) is False
    assert hq.admit(10) is True
    assert hq.admit(19) is False


def test_fi_7_regex_ast_mutator_and_live_angelic_cegis_guard() -> None:
    core = UnifiedZeroWeightCoreV1()
    # 1. Real unescaped-dot regex repair (closed loop)
    re_src = (
        "import re\n"
        "SEMVER_RE = re.compile(r'^[0-9]+.[0-9]+.[0-9]+$')\n"
        "def is_semver(s):\n"
        "    return bool(SEMVER_RE.match(s))\n"
    )
    re_tests = [
        "assert is_semver('1.2.3') is True",
        "assert is_semver('10.20.30') is True",
        "assert is_semver('1a2b3') is False",
        "assert is_semver('1x2.3') is False",
    ]
    r_re = core.futamura.closed_loop_swe_repair(re_src, re_tests)
    assert r_re["status"] == "repaired" and r_re["repair_mode"] == "regex_escape_dots", r_re

    # 2. Live AngelicCEGIS guard abduction on looping function (non-trivial body)
    ag_src = (
        "def scaled_quotient(a, b):\n"
        "    acc = a * 13 + 7\n"
        "    for step in range(3):\n"
        "        acc += step\n"
        "    return acc // b\n"
    )
    ag_tests = [
        "assert scaled_quotient(2, 2) == 18",
        "assert scaled_quotient(3, 7) == 7",
        "assert scaled_quotient(5, 0) == -9",
        "assert scaled_quotient(11, 0) == -9",
    ]
    r_ag = core.futamura.closed_loop_swe_repair(ag_src, ag_tests)
    assert r_ag["status"] == "repaired" and r_ag["repair_mode"] == "angelic_cegis_guard", r_ag


def test_fi_8_softmatcha2_staged_bigram_dir_and_pruned_soft_search() -> None:
    blob = (
        b"zero weight symbolic compiler builds fast exact index. "
        b"the quick emerald lizard dashes over warm desert stone. "
        b"the nimble amber lizard rests beside cold mountain rock."
    )
    fm_plain = CompactFMIndex().build(blob, staged_dir=False)
    fm_staged = CompactFMIndex().build(blob, staged_dir=True)
    assert fm_staged.backend == "c99_fm" and fm_staged._dir_lo is not None

    for q in ("z", "ze", "zero", "lizard", "exact index", "stone.", "NOT_IN_CORPUS", "qx"):
        assert fm_staged.count(q) == fm_plain.count(q), f"Mismatch on {q!r}"

    # Soft search with corpus-aware branch pruning (0 neural weights!)
    ss = fm_staged.soft_search(
        ["the", "speedy", "emerald", "lizard"],
        synonyms={"speedy": ["quick", "fast", "supersonic", "warp", "hyper"]},
        max_edits=1,
    )
    assert ss["staged_dir"] is True
    assert ss["pruned_branches"] >= 4
    phrases = [h["phrase"] for h in ss["hits"]]
    assert "the quick emerald lizard" in phrases, ss


def test_fi_9_four_loop_instant_learning_dbsp_memrl_ppr_futamura() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Loop 2: DBSP incremental Z-set (+1 insert / -1 retract)
    core.dbsp_apply_delta([("fact_k", {"text": "helios reactor cooled by sodium"}, +1)])
    assert len(core.dbsp_query("helios sodium")) >= 1
    core.dbsp_apply_delta([("fact_k", {"text": "helios reactor cooled by sodium"}, -1)])
    assert len(core.dbsp_query("helios sodium")) == 0

    # Loop 3: MemRL two-phase Q-utility reranking & JitRL baseline-centered advantage
    core.memrl.record_experience(
        "repair regex wildcard dot bug", "escape_dot_rule",
        reward=0.95, entities=["regex", "escape_dot"], ep_id="high_q",
    )
    core.memrl.record_experience(
        "repair regex wildcard dot bug", "strip_anchor_rule",
        reward=0.05, entities=["regex", "strip_anchor"], ep_id="low_q",
    )
    core.memrl.record_experience(
        "escape_dot fixes ipv4 hostname validator", "ipv4_case",
        reward=0.9, entities=["escape_dot", "ipv4"], ep_id="hop2_ipv4",
    )
    ranked = core.memrl.retrieve("repair regex wildcard dot bug", top_k=2)
    assert ranked[0]["id"] == "high_q" and ranked[0]["advantage"] > 0.0
    assert ranked[1]["id"] == "low_q" and ranked[1]["advantage"] < 0.0

    # Multi-hop HippoRAG 2-style bipartite PPR reaches `hop2_ipv4` from `"regex"` via `escape_dot`!
    ppr_hits = [r["id"] for r in core.memrl.ppr_retrieve("regex", top_k=4)]
    assert "hop2_ipv4" in ppr_hits, ppr_hits

    # Loop 4: wave47_48 Futamura trace-to-skill compilation (0 model calls)
    sk = core.compile_trace_to_skill(
        "export_and_compress",
        [{"op": "sqlite_export", "dst": "/tmp/a.json"}, {"op": "zstd_compress", "src": "/tmp/a.json"}],
        {"compressed": True},
    )
    assert sk.get("k3_model_calls") == 0 and sk.get("cached_skill_count") == 1


def test_fi_10_lsharp_apartness_and_latent_state_grid_world() -> None:
    core = UnifiedZeroWeightCoreV1()
    # 1. Exact L# active identification of an unseen 3-state hidden mod-3 counter Mealy machine
    def mod3_exec(trace):
        st = 0
        outs = []
        for a in trace:
            if a == "inc":
                st = (st + 1) % 3
                outs.append("tick")
            elif a == "read":
                outs.append(f"M{st}")
        return outs

    lres = core.learn_mealy_apartness(["inc", "read"], mod3_exec)
    assert lres.get("state_count") == 3 and lres.get("model_calls") == 0, lres

    # 2. Black-box 1D grid world with an INVISIBLE switch at col 0 unlocking an INVISIBLE lock at col 2->3
    state = {"pos": 1, "unlocked": False}

    def env_step(act: str):
        p = state["pos"]
        if act == "L":
            p = max(0, p - 1)
        elif act == "R":
            if p == 2 and not state["unlocked"]:
                pass
            else:
                p = min(3, p + 1)
        elif act == "USE":
            if p == 0:
                state["unlocked"] = True
        state["pos"] = p
        row = ["." for _ in range(4)]
        row[p] = "E"
        return [row], (p == 3), {}

    gw = core.solve_grid_world_autonomous(env_step, [[".", "E", ".", "."]], ["L", "R", "USE"], max_steps=60)
    assert gw["solved"] is True, gw
    assert gw["latent_aliasing_events"] >= 1, gw

    # 3. Wired organ count check (all 22 live & passing!)
    inv = core.organ_inventory()
    assert len(inv) >= 22 and all(v.get("wired") for v in inv.values()), inv
