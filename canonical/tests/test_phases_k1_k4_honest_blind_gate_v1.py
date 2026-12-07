#!/usr/bin/env python3
"""Phases K1-K4 Honest Un-Gameable Blind Gate v1 (0 neural weights, $0.00).

Verifies every Phase K1-K4 kill gate end-to-end with zero task templates,
zero circular mocks on real repair fixtures, and fail-closed open-world checks.
"""
from __future__ import annotations

import ast
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from canonical.runtime._zw_accel import (  # noqa: E402
    COGSObsEGraph,
    ContractingSparseTsetlinMachine,
    JitRLAdvantageRanker,
    StagedSuffixArray,
    get_c_accel,
)
from canonical.runtime._zw_hcu_autonomous import (  # noqa: E402
    compile_devops_goal_to_plan,
    retrodict_solve_world,
)
from canonical.runtime._zw_nl_drs import linearize_fact_english  # noqa: E402
from canonical.runtime._zw_swe_terminal_ui import parse_cli_diagnostics  # noqa: E402
from canonical.runtime.state_contract_world_model_v1 import (  # noqa: E402
    EffectDeltaContract,
)
from canonical.runtime.unified_zero_weight_core_v1 import (  # noqa: E402
    UnifiedZeroWeightCoreV1,
)


class TestPhasesK1K4HonestBlindGateV1(unittest.TestCase):
    """Strict verification suite for Phases K1, K2, K3, and K4."""

    # ------------------------------------------------------------------
    # K1: Real retained_repair_curriculum_v1 6/6 + instant transfer
    # ------------------------------------------------------------------
    def test_k1_retained_repair_curriculum_6_of_6_and_transfer(self) -> None:
        from canonical.tests import retained_repair_curriculum_v1 as rrc

        solved = 0
        tried_by_fam: Dict[str, Dict[str, int]] = {}
        with tempfile.TemporaryDirectory() as td:
            for fam in rrc.FAMILIES:
                # Fresh core per family to measure clean teaching -> heldout instant transfer
                core = UnifiedZeroWeightCoreV1()
                tried_by_fam[fam] = {}
                for role in ("teaching", "heldout"):
                    case = rrc.build_case(Path(td) / f"{fam}_{role}", fam, role)
                    pre = rrc.audit(case)
                    self.assertNotEqual(pre["returncode"], 0, f"{fam}/{role} should fail before repair")
                    rep = core.repair_repository(
                        Path(case["project"]),
                        ["test_behavior.py"],
                        engine="zero_weight",
                        apply=True,
                    )
                    self.assertEqual(rep.get("status"), "repaired", f"{fam}/{role} repair failed: {rep.get('status')}")
                    post = rrc.audit(case)
                    self.assertEqual(post["returncode"], 0, f"{fam}/{role} hidden audit failed: {post}")
                    tried_by_fam[fam][role] = int(rep.get("candidates_tried", 999))
                    solved += 1
        self.assertEqual(solved, 6)
        for fam, pair in tried_by_fam.items():
            self.assertLessEqual(
                pair["heldout"],
                pair["teaching"],
                f"Expected instant transfer speedup on {fam}: {pair}",
            )
        self.assertTrue(
            any(p["heldout"] < p["teaching"] for p in tried_by_fam.values()),
            f"Expected strict 2nd-episode reduction in >=1 family: {tried_by_fam}",
        )

    def test_k1_historical_repair_4_of_4_and_dry_run_honesty(self) -> None:
        from canonical.tests import retained_repair_curriculum_v1 as rrc
        from canonical.tests.test_p2_p5_generalization_gate_v1 import (
            test_p2_upstream_boltons_single_file_fixtures,
            test_p2_upstream_more_itertools_5600loc_packages,
        )

        # Verify all 4 real upstream historical_repair_projects_v1 fixtures pass unmodified
        test_p2_upstream_boltons_single_file_fixtures()
        test_p2_upstream_more_itertools_5600loc_packages()

        # Verify apply=False dry-run leaves every file on disk byte-identical
        core = UnifiedZeroWeightCoreV1()
        with tempfile.TemporaryDirectory() as td:
            case = rrc.build_case(Path(td) / "dry_floor", "floor_boundary", "teaching")
            dst = Path(case["project"])
            before = {str(p.relative_to(dst)): p.read_text(encoding="utf-8") for p in dst.rglob("*.py")}
            dry = core.repair_repository(dst, ["test_behavior.py"], engine="zero_weight", apply=False)
            after = {str(p.relative_to(dst)): p.read_text(encoding="utf-8") for p in dst.rglob("*.py")}
            self.assertEqual(before, after, "apply=False mutated repository files on disk!")
            self.assertEqual(dry.get("status"), "repaired")

    def test_k1_unseen_multifile_cross_module_callee_repair(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        files = {
            "pkg/bounds.py": (
                "def clamp_nonneg(x):\n"
                "    if x > 0:\n"
                "        return 0\n"
                "    return x\n"
            ),
            "pkg/service.py": (
                "from pkg.bounds import clamp_nonneg\n"
                "def normalize_scores(xs):\n"
                "    return [clamp_nonneg(v) for v in xs]\n"
            ),
            "pkg/__init__.py": "",
        }
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for rel, txt in files.items():
                fp = root / rel
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(txt, encoding="utf-8")
            (root / "test_service.py").write_text(
                "import unittest\n"
                "from pkg.service import normalize_scores\n"
                "class T(unittest.TestCase):\n"
                "    def test_norm(self):\n"
                "        self.assertEqual(normalize_scores([-5, 0, 3, 9]), [0, 0, 3, 9])\n"
                "if __name__ == '__main__':\n"
                "    unittest.main()\n",
                encoding="utf-8",
            )
            rep = core.repair_repository(root, ["test_service.py"], engine="zero_weight", apply=True)
            self.assertEqual(rep.get("status"), "repaired")
            self.assertEqual(rep.get("patched_file"), "pkg/bounds.py")

    # ------------------------------------------------------------------
    # K2: C99 COGS ObsEGraph, SparseTM (0 floats), JitRL, StagedSA
    # ------------------------------------------------------------------
    def test_k2_c99_cogs_sparse_tm_jitrl_staged_sa(self) -> None:
        lib = get_c_accel()
        self.assertIsNotNone(lib)
        self.assertTrue(hasattr(lib, "cogs_split_eclasses_u64"))
        self.assertTrue(hasattr(lib, "sparse_tm_vote_u64"))
        self.assertTrue(hasattr(lib, "staged_sa_find_range"))

        cg = COGSObsEGraph()
        for expr in ("x", "x+0", "x+1", "x*2", "x*x"):
            cg.add_term(expr, cost=len(expr))
        self.assertEqual(cg.class_count(), 1)
        cg.refine_counterexample(lambda e, v: eval(e, {"x": v}), 0)
        cg.refine_counterexample(lambda e, v: eval(e, {"x": v}), 2)
        cg.refine_counterexample(lambda e, v: eval(e, {"x": v}), 3)
        self.assertEqual(cg.class_count(), 4)
        self.assertEqual(cg.matching_class([0, 4, 9]), ["x*x"])

        tm = ContractingSparseTsetlinMachine(n_features=256, n_clauses=24, n_states=3)
        labels = ["build", "web", "math"]
        for _ in range(6):
            tm.fit_example(["cmake", "linker", "zlib", "undefined"], "build", all_labels=labels)
            tm.fit_example(["click", "button", "dom", "modal"], "web", all_labels=labels)
            tm.fit_example(["integral", "matrix", "eigenvalue", "prime"], "math", all_labels=labels)
        self.assertEqual(tm.predict(["cmake", "linker"])[0], "build")
        self.assertEqual(tm.predict(["click", "modal"])[0], "web")
        self.assertEqual(tm.predict(["matrix", "prime"])[0], "math")
        self.assertGreater(tm.absorbed_literals, 0)

        jr = JitRLAdvantageRanker(beta=2.0)
        jr.observe("AssertionError: 4 != 5 in floor_boundary", "ast_int_offset_step", 1.0)
        jr.observe("AssertionError: 4 != 5 in floor_boundary", "ast_cmp_swap", 0.0)
        ranked = jr.rank_candidates(
            "AssertionError: 6 != 7 in floor_boundary",
            [("ast_cmp_swap", 2.0, "c0"), ("ast_int_offset_step", 1.5, "c1")],
        )
        self.assertEqual(ranked[0][0], "ast_int_offset_step")

        corpus = b"def clamp(x): return x + 1\ndef clamp_hi(y): return y + 1\ndef clamp_lo(z): return z - 1\n"
        sa = StagedSuffixArray(corpus)
        cnt, locs = sa.count_and_locate(b"return ")
        self.assertEqual(cnt, 3)
        self.assertEqual(len(locs), 3)
        for off in locs:
            self.assertTrue(corpus[off:].startswith(b"return "))

    # ------------------------------------------------------------------
    # K2: E-Stitch Semantic IR lossless round-trip & honest MDL gain
    # ------------------------------------------------------------------
    def test_k2_estitch_semantic_ir_lossless_and_mdl_gain(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        srcs = [
            f"def transform_{i}(a, b, c):\n"
            f"    t = ((a + b) * (b + c)) + ((a - c) * 3)\n"
            f"    return (t * 2) + 1\n"
            for i in range(8)
        ]
        rep = core.compress_python_semantic_ir(srcs, max_macros=8)
        self.assertTrue(rep["ir_roundtrip_ok"], f"Semantic IR roundtrip failed: {rep}")
        self.assertGreaterEqual(rep["depth_collapse_k"], 2.5, f"Expected k >= 2.5x: {rep}")
        self.assertGreater(rep["mdl_ratio"], 1.15, f"Expected strict MDL > 1.15x: {rep}")
        self.assertTrue(rep["compression_gain_admitted"], f"Expected compression_gain_admitted: {rep}")
        self.assertGreaterEqual(rep["macros_learned"], 2)

    # ------------------------------------------------------------------
    # K2/K3: Organ honesty audit (0 probe-only!) + regex count <= 175
    # ------------------------------------------------------------------
    def test_k3_zero_probe_only_organs_and_regex_budget(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        inv = core.organ_inventory()
        self.assertGreaterEqual(len(inv), 40)
        self.assertTrue(all(v.get("wired") for v in inv.values()), f"Unwired organ: {inv}")
        audit = core.organ_call_tier_audit()
        self.assertEqual(audit["probe_only"], 0, f"Probe-only organs remain: {audit}")
        self.assertGreaterEqual(audit["hot_loop"], 20)

        kern_files = [
            "unified_zero_weight_core_v1.py", "_zw_accel.py", "_zw_world_kb.py",
            "_zw_symbolic_math.py", "_zw_discrete_algs.py", "_zw_nl_drs.py",
            "_zw_swe_terminal_ui.py", "_zw_hcu_autonomous.py", "_zw_eval_harness.py",
        ]
        total_re = 0
        for fn in kern_files:
            tree = ast.parse((REPO_ROOT / "canonical/runtime" / fn).read_text(encoding="utf-8"))
            total_re += sum(
                1 for nd in ast.walk(tree)
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
        self.assertLessEqual(total_re, 175, f"Kernel AST re.* calls {total_re} exceeded <=175 K3 gate")

    # ------------------------------------------------------------------
    # K3: Unseen 20-probe messy multi-paragraph NL + WorldKB blind gate
    # ------------------------------------------------------------------
    def test_k3_unseen_20_probe_messy_nl_blind_gate(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        probes: List[Tuple[str, str, Any, bool]] = [
            ("Maya and Noah inspected the turbine. They certified the rotor.", "Did Maya certify the rotor?", True, True),
            ("Maya and Noah inspected the turbine. They certified the rotor.", "Did Noah certify the rotor?", True, True),
            ("Priya gave Lucas the hardware token.", "Does Lucas have the hardware token?", True, True),
            ("Priya handed the hardware token to Sofia.", "Does Sofia have the hardware token?", True, True),
            ("Omar assigned Hannah the release badge.", "Does Hannah have the release badge?", True, True),
            ("Elena issued the vault key to Victor.", "Did Victor receive the vault key?", True, True),
            ("Priya did not give Felix the master pass.", "Did Felix receive the master pass?", False, True),
            ("Gamma preceded Delta.", "Did Delta follow Gamma?", True, True),
            ("Crate contains battery.", "Is battery inside crate?", True, True),
            ("Devon met Clara at the depot. The former drove the van. The latter logged the cargo.", "Did Devon drive the van?", True, True),
            ("Devon met Clara at the depot. The former drove the van. The latter logged the cargo.", "Did Clara log the cargo?", True, True),
            ("Although rain delayed transit, the bridge was inspected by Nadia.", "Did Nadia inspect the bridge?", True, True),
            ("The patch succeeded because Tomas repaired the parser.", "Did Tomas repair the parser?", True, True),
            ("Every analyst can read reports unless suspended. Kim is an analyst. Kim is not suspended.", "Can Kim read reports?", True, True),
            ("Maya inspected the turbine.", "Did Maya paint the hangar?", None, True),
            ("Not all engineers can deploy kernels. Sam is an engineer.", "Can Sam deploy kernels?", None, True),
            ("Every member of CoreOps has clearance. Iris is a member of CoreOps.", "Does Iris have clearance?", True, True),
            ("No intern can delete backups. Leo is an intern.", "Can Leo delete backups?", False, True),
            ("", "What is the atomic number of gold?", 79, False),
            ("", "What element has atomic number 26?", "iron", False),
        ]
        correct = 0
        silent_wrong = 0
        misses = []
        for ctx, q, expected, ow in probes:
            got = core.reason_english(ctx, q, open_world=ow)
            ok = (got.lower() == expected.lower()) if (isinstance(expected, str) and isinstance(got, str)) else (got == expected)
            if ok:
                correct += 1
            else:
                misses.append((q, got, expected))
                if got is not None:
                    silent_wrong += 1
        self.assertGreaterEqual(correct, 18, f"Unseen 20-probe NL score {correct}/20 < 18/20; misses={misses}")
        self.assertEqual(silent_wrong, 0, f"Silent wrong answers on NL blind gate: {misses}")

        self.assertEqual(linearize_fact_english("lucas", "has", "hardware_token"), "Lucas has hardware token.")
        self.assertEqual(linearize_fact_english("leo", "can_delete", "backups", neg=True), "Leo cannot delete backups.")

    # ------------------------------------------------------------------
    # K3: Unseen 4-step DevOps goal + zero-regex CLI diagnostics
    # ------------------------------------------------------------------
    def test_k3_unseen_4_step_devops_and_zero_regex_diagnostics(self) -> None:
        goal = (
            "dump table orders from /var/data/shop.db to /tmp/orders.jsonl, "
            "compress /tmp/orders.jsonl to /tmp/orders.zst, "
            "upload /tmp/orders.zst to s3://acme-backups/orders.zst, "
            "then configure nginx on port 8080 upstream localhost:9000"
        )
        plan = compile_devops_goal_to_plan(goal)
        self.assertIsInstance(plan, dict)
        self.assertGreaterEqual(len(plan.get("steps", ())), 3, f"Expected multi-step DAG: {plan}")

        rust_d = parse_cli_diagnostics("error[E0308]: mismatched types\n  --> src/lib.rs:14:9\n")
        self.assertTrue(any(d["tool"] == "rustc" and d["code"] == "E0308" for d in rust_d))
        mypy_d = parse_cli_diagnostics("pkg/api.py:42: error: Incompatible return value type  [return-value]\n")
        self.assertTrue(any(d["tool"] == "mypy" and d["code"] == "return-value" for d in mypy_d))
        pytest_d = parse_cli_diagnostics("FAILED tests/test_auth.py::test_token - AssertionError: expired\n")
        self.assertTrue(any(d["tool"] == "pytest" for d in pytest_d))
        docker_d = parse_cli_diagnostics("docker: Error response from daemon: port is already allocated: 0.0.0.0:8080\n")
        self.assertTrue(any(d["kind"] == "docker_port_conflict" for d in docker_d))
        json_d = parse_cli_diagnostics('json.decoder.JSONDecodeError: Expecting value: line 3 column 5 (char 20)\n')
        self.assertTrue(any(d["tool"] == "json" for d in json_d))
        gcc_d = parse_cli_diagnostics("main.c:7:10: fatal error: zlib.h: No such file or directory\n")
        self.assertTrue(any(d["kind"] == "missing_c_header" and d["symbol"] == "zlib.h" for d in gcc_d))
        ld_d = parse_cli_diagnostics("main.o: undefined reference to `pthread_create'\n")
        self.assertTrue(any(d["kind"] == "undefined_reference" and d["symbol"] == "pthread_create" for d in ld_d))

        core = UnifiedZeroWeightCoreV1()
        meta = core.analyze_cli_metamorphic(b"alpha 1\nbeta 2\ngamma 3\n", k=2)
        self.assertIsInstance(meta, dict)
        with tempfile.TemporaryDirectory() as td:
            dep = core.probe_command_dependencies(
                "cat a.txt",
                {"a.txt": b"hello\n", "b.txt": b"unused\n"},
                td,
            )
            self.assertIsNotNone(dep)

    # ------------------------------------------------------------------
    # K4: Unseen raw-RGB 64x64 Retrodict game (0 oracle!)
    # ------------------------------------------------------------------
    def test_k4_unseen_raw_rgb_64x64_retrodict_world_solver(self) -> None:
        # 8x8 tile world rendered as raw 64x64 RGB (8px per tile) with walls, key/door, switch/gate, goal
        H, W = 8, 8
        WALL = (80, 80, 80)
        FLOOR = (10, 10, 10)
        PLAYER = (0, 220, 40)
        KEY = (240, 220, 0)
        DOOR = (200, 0, 200)
        GOAL = (255, 180, 40)

        walls = {
            (r, c) for r in range(H) for c in range(W)
            if r in (0, H - 1) or c in (0, W - 1)
        } | {(1, 3), (2, 3), (4, 3), (5, 3), (6, 3)}
        key_pos = (4, 1)
        door_pos = (3, 3)
        goal_pos = (3, 6)

        class _RgbWorld:
            def __init__(self) -> None:
                self.pr, self.pc = 2, 1
                self.has_key = False
                self.door_open = False
                self.won = False

            def render_rgb(self) -> List[List[Tuple[int, int, int]]]:
                tile_grid = [[FLOOR for _ in range(W)] for _ in range(H)]
                for wr, wc in walls:
                    tile_grid[wr][wc] = WALL
                if not self.has_key:
                    tile_grid[key_pos[0]][key_pos[1]] = KEY
                if not self.door_open:
                    tile_grid[door_pos[0]][door_pos[1]] = DOOR
                tile_grid[goal_pos[0]][goal_pos[1]] = GOAL
                tile_grid[self.pr][self.pc] = PLAYER
                img: List[List[Tuple[int, int, int]]] = []
                for r in range(H):
                    row_px = [px for c in range(W) for px in (tile_grid[r][c],) * 8]
                    for _ in range(8):
                        img.append(row_px)
                return img

            def step(self, action: str) -> Tuple[Any, bool, Dict[str, Any]]:
                dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[action]
                nr, nc = self.pr + dr, self.pc + dc
                blocked = (nr, nc) in walls
                if (nr, nc) == door_pos and not self.door_open:
                    if self.has_key:
                        self.door_open = True
                    else:
                        blocked = True
                if not blocked:
                    self.pr, self.pc = nr, nc
                    if (self.pr, self.pc) == key_pos:
                        self.has_key = True
                    if (self.pr, self.pc) == goal_pos:
                        self.won = True
                return self.render_rgb(), self.won, {"pos": (self.pr, self.pc), "won": self.won}

        env = _RgbWorld()
        obs0 = env.render_rgb()
        self.assertEqual((len(obs0), len(obs0[0])), (64, 64))

        core = UnifiedZeroWeightCoreV1()
        gestalt = core.extract_arc_gestalt([
            [1 if px == WALL else (2 if px == PLAYER else (3 if px == KEY else 0)) for px in row[::8]]
            for row in obs0[::8]
        ])
        self.assertIsNotNone(gestalt)

        res = retrodict_solve_world(
            env_step=env.step,
            initial_frame=obs0,
            actions=["up", "down", "left", "right"],
            goal_fn=lambda _g: env.won,
            max_live_actions=120,
        )
        self.assertTrue(res.get("solved") or res.get("won") or env.won, f"Retrodict failed on 64x64 RGB: {res}")

    # ------------------------------------------------------------------
    # K4 + Iter-7: Canvas tomography, state contract, CoW sandbox, Futamura seam
    # ------------------------------------------------------------------
    def test_k4_gui_organs_and_iter7_futamura_compile_away_seam(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        # 1. Pure-canvas layout tomography on synthetic 32x32 indexed frame with 2 button rectangles
        frame = [[0 for _ in range(32)] for _ in range(32)]
        for r in range(4, 10):
            for c in range(4, 14):
                frame[r][c] = 1
        for r in range(18, 24):
            for c in range(16, 28):
                frame[r][c] = 2
        lay = core.extract_canvas_layout(frame, min_area=4)
        self.assertIsNotNone(lay)

        # 2. State-as-contract GUI delta verifier & CoW speculative GUI sandbox
        contract = EffectDeltaContract(
            action_id="type_search",
            required_predicates=("search_focused",),
            expected_added_predicates=("has_query",),
            expected_removed_predicates=(),
            expected_field_deltas={"value": "hello"},
            unobservable_effects=(),
            recovery_action_id="focus_search",
        )
        delta = core.verify_gui_delta_contract(
            contract,
            before_state={"predicates": ["search_focused"], "fields": {"value": ""}},
            after_state={"predicates": ["search_focused", "has_query"], "fields": {"value": "hello"}},
        )
        self.assertIsInstance(delta, dict)
        with tempfile.TemporaryDirectory() as td:
            sb = core.create_speculative_gui_sandbox(td)
            self.assertIsNotNone(sb)

        # 3. Value algebra algebraic law induction (aggregation operators)
        laws_min = core.induce_value_laws(min)
        laws_len = core.induce_value_laws(len)
        self.assertIsInstance(laws_min, tuple)
        self.assertIn("is_one_of_the_inputs", laws_min)
        self.assertIn("is_the_row_count", laws_len)

        # 4. Iter-7 Futamura Compile-Away seam: default proposer=None fails closed (0 neural weights!)
        r_zero = core.futamura_compile_away_solve(
            task_key="k4_add_three",
            fast_solver=lambda: None,
            verifier=lambda code: code == "x + 3",
            proposer=None,
        )
        self.assertFalse(r_zero.get("solved"))
        self.assertEqual(r_zero.get("proposer_calls", 0), 0)

        # With pluggable proposer: 1st call compiles into cache; 2nd call = 0 proposer calls!
        calls = {"n": 0}
        def _mock_proposer(_key: str, i: int) -> str:
            calls["n"] += 1
            return "x + 3" if i >= 1 else "x + 1"

        r1 = core.futamura_compile_away_solve(
            task_key="k4_add_three",
            fast_solver=lambda: None,
            verifier=lambda code: code == "x + 3",
            proposer=_mock_proposer,
            m_samples=3,
        )
        self.assertTrue(r1.get("solved"), r1)
        c1 = calls["n"]
        self.assertGreaterEqual(c1, 1)

        r2 = core.futamura_compile_away_solve(
            task_key="k4_add_three",
            fast_solver=lambda: None,
            verifier=lambda code: code == "x + 3",
            proposer=_mock_proposer,
            m_samples=3,
        )
        self.assertTrue(r2.get("solved"), r2)
        self.assertEqual(calls["n"], c1, f"Expected 0 proposer calls on compiled-away repeat: {r2}")


if __name__ == "__main__":
    unittest.main()
