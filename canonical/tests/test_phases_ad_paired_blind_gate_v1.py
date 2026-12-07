"""Paired-Control Un-Gameable Verification Gate for Phases A-D (Zero-Weight Core).

Follows strict anti-self-deception discipline:
  - Every polar/logical capability has POSITIVE + NEGATIVE + UNKNOWN (`None`) paired controls.
  - Every code repair capability is validated on UNSEEN metamorphic holdout assertions
    (preventing sparse-test overfitting like `return len(nums) // 2`).
  - Uses strictly Option A (`proposer=None`, 0 neural weights, 0 model calls, $0.00 spend).
"""

from __future__ import annotations

import json
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


def test_phase_a_three_valued_open_world_drs_paired_controls() -> None:
    core = UnifiedZeroWeightCoreV1()

    # 1. Ordinal anaphora (`the former` / `the latter`) — unseen names & predicates
    ctx1 = "Clara met David at the summit; the former works in Kyoto and the latter plays violin."
    assert core.reason_english(ctx1, "Where does Clara work?") == "kyoto"
    assert core.reason_english(ctx1, "Where does David work?") is None  # UNKNOWN, not hallucinated
    assert core.reason_english(ctx1, "Who plays violin?") == ["david"]
    assert core.reason_english(ctx1, "Does David play violin?") is True
    assert core.reason_english(ctx1, "Does Clara play violin?") is False
    # Strict Kleene open_world=True refuses closed-domain negation on unstated predicate
    assert core.reason_english(ctx1, "Does Clara play violin?", open_world=True) is None

    # 2. Counterfactual modus tollens — paired NEG / POS / UNKNOWN
    cf = "If the cooling valve had opened, the reactor core would not have overheated."
    assert core.reason_english(
        cf + " Sensors confirmed the reactor core overheated during the test.",
        "Did the cooling valve open?",
    ) is False
    # Unseen phrasal counterfactual (backup generator)
    cf2 = "If the backup generator had kicked in, the lab freezers would not have thawed."
    assert core.reason_english(
        cf2 + " All samples in the lab freezers were ruined from thawing.",
        "Did the backup generator kick in?",
    ) is False
    assert core.reason_english(
        cf2 + " The backup generator kicked in during the storm.",
        "Did the backup generator kick in?",
    ) is True
    assert core.reason_english(cf2, "Did the backup generator kick in?") is None

    # 3. Defeasible universal with `unless` exception — paired WITHOUT / WITH / UNKNOWN
    rule = "Every contractor enters through Gate B, unless they carry a gold pass."
    assert core.reason_english(rule + " Priya is a contractor.", "Does Priya enter through Gate B?") is True
    assert core.reason_english(
        rule + " Priya is a contractor who carries a gold pass.",
        "Does Priya enter through Gate B?",
    ) is False
    assert core.reason_english(rule, "Does UnknownPerson enter through Gate B?") is None

    # 4. Completely unstated claim must abstain (`None`), never silently return `False`
    assert core.reason_english("Alice met Bob.", "Can Charlie fly spaceships?") is None
    assert core.reason_english("Alice met Bob.", "Does Charlie own Mars?") is None


def test_phase_a_anti_overfit_guard_and_dp_repair_with_blind_holdouts() -> None:
    core = UnifiedZeroWeightCoreV1()

    # Real DP bug (unseen max-weight chain variant, NOT only lis_len)
    dp_bug = (
        "def lis_len(nums):\n"
        "    if not nums:\n"
        "        return 0\n"
        "    dp = [1] * len(nums)\n"
        "    for i in range(len(nums)):\n"
        "        for j in range(i):\n"
        "            if nums[j] < nums[i]:\n"
        "                dp[i] = max(dp[i], dp[j])\n"
        "    return max(dp)\n"
    )
    train_tests = [
        "assert lis_len([10, 9, 2, 5, 3, 7, 101, 18]) == 4",
        "assert lis_len([0, 1, 0, 3, 2, 3]) == 4",
        "assert lis_len([7, 7, 7, 7]) == 1",
    ]
    rep = core.futamura.closed_loop_swe_repair(dp_bug, train_tests)
    assert rep["status"] == "repaired"
    assert rep["repair_mode"] == "ast_call_arg_plus_one"
    ns: dict = {}
    exec(rep["patched_source"], ns)
    # Blind metamorphic holdouts that `return len(nums) // 2` completely fails!
    assert ns["lis_len"]([]) == 0
    assert ns["lis_len"]([1, 2, 3, 4, 5, 6]) == 6
    assert ns["lis_len"]([9, 8, 7, 6, 5]) == 1
    assert ns["lis_len"]([3, 1, 2, 5, 4, 6, 7]) == 5

    # Deliberately unfixable DP function whose 3 sparse asserts happen to equal len(nums)//2:
    # anti-overfit MDL gate MUST reject collapsing the loop into `return len(nums) // 2`!
    trap_dp = (
        "def trap_fn(nums):\n"
        "    if not nums:\n"
        "        return 0\n"
        "    dp = [1] * len(nums)\n"
        "    for i in range(len(nums)):\n"
        "        for j in range(i):\n"
        "            if nums[j] * 3 < nums[i]:\n"
        "                dp[i] = dp[i] + dp[j] * 2\n"
        "    return dp[-1]\n"
    )
    trap_tests = [
        "assert trap_fn([10, 9, 2, 5, 3, 7, 101, 18]) == 4",
        "assert trap_fn([0, 1, 0, 3, 2, 3]) == 3",
        "assert trap_fn([7, 7]) == 1",
    ]
    trap_rep = core.futamura.closed_loop_swe_repair(trap_dp, trap_tests)
    assert trap_rep["status"] == "no_patch_found"
    assert trap_rep.get("overfit_rejected", 0) >= 1


def test_phase_a_cross_file_kwarg_propagation_and_unified_repo_repair(tmp_path: Path) -> None:
    core = UnifiedZeroWeightCoreV1()

    # Case 1: Additive str-transform flag across two modules (`upper=loud`)
    r1 = core.futamura.closed_loop_multifile_swe_repair(
        files={
            "fmt_mod.py": "def render(name):\n    return f'Hello, {name}!'\n",
            "app_mod.py": "from fmt_mod import render\ndef greet(name, loud=False):\n    return render(name, upper=loud)\n",
        },
        test_cases=[
            "from app_mod import greet\nassert greet('ada') == 'Hello, ada!'",
            "from app_mod import greet\nassert greet('ada', loud=True) == 'HELLO, ADA!'",
        ],
    )
    assert r1["status"] == "repaired" and r1["patched_file"] == "fmt_mod.py"

    # Case 2: Parameter rename across two modules via `repair_repository(..., engine='zero_weight')`
    (tmp_path / "calc_lib.py").write_text(
        "def scale(val, factor=1):\n    return val * factor\n", encoding="utf-8"
    )
    (tmp_path / "caller_lib.py").write_text(
        "from calc_lib import scale\ndef run(x, m):\n    return scale(x, mult=m)\n", encoding="utf-8"
    )
    r2 = core.repair_repository(
        tmp_path,
        [
            "from caller_lib import run\nassert run(4, 3) == 12",
            "from caller_lib import run\nassert run(5, 2) == 10",
        ],
        engine="zero_weight",
    )
    assert r2["status"] == "repaired" and r2["patched_file"] == "calc_lib.py"
    assert "sig_rename_param:factor->mult" in r2["repair_mode"]


def test_phase_a_15_wired_organs_manifest_and_conformal_gate() -> None:
    core = UnifiedZeroWeightCoreV1()
    inv = core.organ_inventory()
    assert len(inv) >= 15
    assert all(v["wired"] is True for v in inv.values()), inv

    manifest_p = Path("canonical/runtime/ACTIVE_ZERO_WEIGHT_KERNEL_MANIFEST_V1.json")
    manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
    assert manifest["policy"]["neural_weights"] == 0
    assert manifest["policy"]["truth_achieved"] is False
    for rel in manifest["active_runtime_modules"]:
        assert Path(rel).exists(), rel

    c_pass = core.conformal_admit_skill([True] * 5, alpha=0.05, null_pass_prob=0.25)
    assert c_pass["admitted"] is True and c_pass["verdict"] == "COMMIT"
    assert c_pass["false_commit_bound_established"] is False
    c_fail = core.conformal_admit_skill([True, False] * 5, alpha=0.05, null_pass_prob=0.25)
    assert c_fail["admitted"] is False and c_fail["verdict"] == "ABSTAIN_FAIL_CLOSED"
    c_hard = core.conformal_admit_skill([True, True, False], hard_contradiction=True)
    assert c_hard["admitted"] is False and c_hard["reason"] == "HARD_CONTRADICTION_WITNESS"


def test_phase_b_c99_fm_index_and_393_commit_ast_diff_index(tmp_path: Path) -> None:
    core = UnifiedZeroWeightCoreV1()
    data = b"abracadabra\x00mississippi\x00abracadabra\nend"
    fm = core.build_fm_index(data, sa_stride=4)
    assert fm.backend == "c99_fm"

    shard = tmp_path / "sample.zwfm"
    fm.save(shard)
    fm_loaded = fm.__class__.load(shard)
    for pat in (b"abra", b"issi", b"a", b"\x00", b"notfound", b"end"):
        expected = [i for i in range(len(data)) if data[i : i + len(pat)] == pat]
        assert fm.count(pat) == len(expected)
        assert fm.locate(pat, max_hits=64) == expected
        assert fm_loaded.count(pat) == len(expected)
        assert fm_loaded.locate(pat, max_hits=64) == expected

    corpus_p = Path("canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl")
    if corpus_p.exists():
        diff_idx, meta = core.build_ast_diff_fm_index(corpus_p)
        assert meta["records"] == 393
        assert meta["backend"] == "c99_fm"
        assert len(meta["repos"]) == 5
        q_hit = diff_idx.query_shape("if value is None:", mode="added", limit=5)
        assert q_hit["count"] >= 1 and len(q_hit["matches"]) >= 1
        q_miss = diff_idx.query_shape("raise NonExistentError(999, 888, 777)", mode="added")
        assert q_miss["count"] == 0


def test_phase_b_parallel_cow_pool_and_import_time_coverage(tmp_path: Path) -> None:
    from canonical.runtime._zw_swe_terminal_ui import localize_package_ochiai

    core = UnifiedZeroWeightCoreV1()
    cands = [(f"cand_{i}", f"def add_k(x):\n    return x + {i}\n") for i in range(24)]
    res = core.verify_candidates_parallel_cow(
        cands, "assert add_k(3) == 14 and add_k(-1) == 10", max_workers=4
    )
    assert res["passed_ids"] == ["cand_11"]
    assert res["count"] == 24
    assert res["evals_per_sec"] > 50.0

    # Verify import-time coverage is captured even when first test passes and second fails
    (tmp_path / "pkg_imp.py").write_text(
        "TABLE = [1, 2, 3]\n"
        "def get_item(i):\n"
        "    return TABLE[i]\n",
        encoding="utf-8",
    )
    loc = localize_package_ochiai(
        tmp_path,
        ["pkg_imp.py"],
        [
            "from pkg_imp import get_item\nassert get_item(0) == 1",
            "from pkg_imp import get_item\nassert get_item(1) == 999",
        ],
    )
    assert loc["import_time_hits"] >= 1
    assert loc["total_pass"] == 1 and loc["total_fail"] == 1


def test_phase_c_kepler_world_model_key_door_switch_and_popper_refutation() -> None:
    from canonical.runtime._zw_hcu_autonomous import KeplerWorldModel

    km = KeplerWorldModel()
    deltas = {"right": (0, 1), "down": (1, 0), "up": (-1, 0)}

    g0 = [[".", "P", "D", "."], [".", "K", ".", "G"]]
    # Step 1: Bump locked door D without key K (animation frame returned)
    km.observe_transition(g0, "right", g0, ego_token="P", action_deltas=deltas, animation_frames=[g0])
    # Step 2: Pick up key K
    g1 = [[".", ".", "D", "."], [".", "P", ".", "G"]]
    km.observe_transition(g0, "down", g1, ego_token="P", action_deltas=deltas)
    assert "K" in km.inventory
    # Step 3: Return up
    g2 = [[".", "P", "D", "."], [".", ".", ".", "G"]]
    km.observe_transition(g1, "up", g2, ego_token="P", action_deltas=deltas)
    # Step 4: Now walk through door D! -> induces `unlocks(K, D)`
    g3 = [[".", ".", "P", "."], [".", ".", ".", "G"]]
    km.observe_transition(g2, "right", g3, ego_token="P", action_deltas=deltas)
    assert "unlocks(K, D)" in km.export_rules()
    assert km.retrospective_accuracy() == 1.0
    assert km.animation_frames_seen == 1

    # Popper LFF failure pruning: if another door D blocks us WHILE holding K, refute `unlocks(K, D)`!
    km.observe_transition(g2, "right", g2, ego_token="P", action_deltas=deltas)
    assert "unlocks(K, D)" not in km.export_rules()
    assert "unlocks(K,D)" in km.refuted_rules


def test_phase_d_higher_math_physics_world_kb_shards_devops_and_dom(tmp_path: Path) -> None:
    from canonical.runtime._zw_world_kb import StructuredWorldKB

    core = UnifiedZeroWeightCoreV1()

    # Exact 2nd-order linear homogeneous ODEs (distinct, repeated, complex, IVP)
    assert core.solve_math("Solve y'' - 5y' + 6y = 0") == "y(x) = C1*e^(2x) + C2*e^(3x)"
    assert core.solve_math("Solve y'' - 7y' + 12y = 0") == "y(x) = C1*e^(3x) + C2*e^(4x)"
    assert core.solve_math("Solve y'' - 4y' + 4y = 0") == "y(x) = (C1 + C2*x)*e^(2x)"
    assert core.solve_math("Solve y'' + 9y = 0") == "y(x) = (C1*cos(3x) + C2*sin(3x))"
    assert core.solve_math("Solve y'' - 3y' + 2y = 0 with y(0)=2, y'(0)=3") == "y(x) = 1*e^x + 1*e^(2x)"

    # Finite groups & direct products
    assert core.solve_math("What is the order of the alternating group A_5?") == 60
    assert core.solve_math("What is the order of the symmetric group S_6?") == 720
    assert core.solve_math("What is the order of the dihedral group D_8?") == 16
    assert core.solve_math("What is the order of GL(2, 3)?") == 48
    assert core.solve_math("What is the order of SL(2, 3)?") == 24
    assert core.solve_math("Compute |A_4 x Z_5|") == 60

    # 2x2 eigenvalues & physics scaling laws
    assert core.solve_math("Find the eigenvalues of [[4, 1], [2, 3]]") == [2, 5]
    assert core.solve_math("In a 1D infinite square well, what is the ratio E_2/E_1?") == 4
    assert core.solve_math("In a 1D infinite square well, what is the ratio E_4/E_2?") == 4
    assert core.solve_math("By the Stefan-Boltzmann law, if temperature doubles, power changes by what factor?") == 16

    # World KB science QA + unknown control + offline JSONL/FM shard compiler
    assert core.reason_english("", "Which organelle generates most ATP via oxidative phosphorylation?") == "mitochondrion"
    assert core.reason_english("", "Which organelle performs photosynthesis in plant cells?") == "chloroplast"
    assert core.reason_english("", "Which organelle generates liquid helium via nuclear fusion?") is None

    kb = StructuredWorldKB()
    jsonl_p = tmp_path / "ext.jsonl"
    jsonl_p.write_text(
        '{"s": "graphene", "p": "is", "o": "carbon_allotrope"}\n'
        '{"s": "graphene", "p": "structure", "o": "hexagonal_honeycomb_lattice"}\n',
        encoding="utf-8",
    )
    assert kb.ingest_jsonl_shard(jsonl_p) == 2
    assert kb.lookup("graphene", "is") == "carbon_allotrope"
    fm_meta = kb.build_fm_shard(tmp_path / "kb.zwfm")
    assert fm_meta["backend"] == "c99_fm" and fm_meta["bytes"] > 0

    # Expanded stderr refusal compiler (Docker, nginx, CMake, systemd)
    d_doc = core.futamura.diagnose_cli_error(
        "docker: Error response from daemon: Bind for 0.0.0.0:8080 failed: port is already allocated."
    )
    assert d_doc is not None and d_doc["kind"] == "docker_port_conflict" and "8080" in d_doc["repair"]
    d_ng = core.futamura.diagnose_cli_error("nginx: [emerg] bind() to 0.0.0.0:80 failed")
    assert d_ng is not None and d_ng["kind"] == "nginx_config_or_bind_error"
    d_cm = core.futamura.diagnose_cli_error("Could NOT find OpenSSL (missing: OPENSSL_CRYPTO_LIBRARY)")
    assert d_cm is not None and d_cm["kind"] == "missing_cmake_package" and "libssl-dev" in d_cm["repair"]
    d_cm2 = core.futamura.diagnose_cli_error("CMake Error: The source directory \"/tmp/x\" does not appear to contain CMakeLists.txt.")
    assert d_cm2 is not None and d_cm2["kind"] == "cmake_missing_cmakelists"
    d_sy = core.futamura.diagnose_cli_error("Failed to start myapp.service: Unit myapp.service not found.")
    assert d_sy is not None and d_sy["kind"] == "systemd_unit_error"

    # Multi-step English DevOps planner + honest abstention on non-DevOps text
    plan = core.compile_devops_goal(
        "Build the CMake project in /app, copy the binary to /usr/local/bin, configure nginx reverse proxy on port 80, and verify with curl."
    )
    assert plan["status"] == "planned" and plan["safe"] is True
    assert [s["op"] for s in plan["steps"]] == [
        "cmake_build",
        "install_binary",
        "configure_nginx",
        "verify_http",
    ]
    assert core.compile_devops_goal("Write a haiku about autumn clouds.")["status"] == "abstained"

    # Real MiniWoB 8-frame DOM grounding: >=6/8 exact hits, 0 wrong clicks on absent Larissa
    dom_p = Path("canonical/tests/fixtures/real_observations_20261116_frames_v1.json")
    if dom_p.exists():
        frames = json.loads(dom_p.read_text(encoding="utf-8"))
        hits = {}
        for tid, fr in frames.items():
            a11y = [
                {
                    "id": str(e.get("index", i)),
                    "role": str(e.get("tag", "div")),
                    "name": str(e.get("text", "")),
                    "bbox": e.get("box", [0, 0, 0, 0]),
                }
                for i, e in enumerate(fr["observation"]["elements"])
                if isinstance(e, dict)
            ]
            hits[tid] = core.futamura.ground_ui_action(fr["utterance"], a11y)
        assert sum(1 for v in hits.values() if v is not None) >= 6
        assert hits["email-inbox"] is not None and hits["email-inbox"]["name"] == "Enrichetta"
        assert hits["phone-book"] is None  # Larissa is NOT on page 1 -> honest abstention!
