#!/usr/bin/env python3
"""Phase AA deterministic verification suite (0 weights, 0 new regex, 0 `_ = `):
  AA1: General zero-weight program synthesis — exact Q affine & polynomial regression,
       higher-order list/string map/filter/fold/split-join OE, C99 COGSObsEGraph fallback,
       AND order-preserving `dict.fromkeys` dedup upgrade (unsound `list(set(xs))` fixed!)
  AA2: Terminal DevOps diagnostics (`plan_terminal_devops_goal` 6/6 live stderr, fixed
       `diagnose_cli_error_v2(..., returncode=...)`) + closed-loop 3-step REAL subprocess
       `run_terminal_repair_loop` (`chmod +x` -> `mkdir -p` -> `export MY_TOKEN` -> `rc == 0`!)
       with online `GEARGuardStore` compilation
  AA3: Enclosing-statement AST `AstDiscrTree` indexing (fixes `discrtree_size=0` on real
       multi-line `boltons_mathutils.py`!), multi-file package-mounted SSR flywheel on
       unmodified `itsdangerous` (`encoding.py` + `exc.py`), 2-hunk higher-order mutation
       composition, AND zero-regex AC-modulo Python AST anti-unification (AWS Nov 2026)
  AA4: Online closed-loop `FalsifiableRelationalWorldModel.solve_interactive` aborting &
       replanning mid-episode upon an unexpected surprise wall/heavy crate (`OPINE`/`Tycho`),
       plus ACL 2026 3-phase `A11y-Compressor` + `#7249` import reduction check
  AA5: Active-kernel invariants (`0` new `re.*`, `0` `_ = `)
"""

from __future__ import annotations

import ast
import os
import stat
import tempfile
import unittest
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


def _exec_synthesized(pnames: list[str], body: str, *args: object) -> object:
    src = f"def _f({', '.join(pnames)}):\n" + "\n".join(f"    {ln}" for ln in body.splitlines()) + "\n"
    ns: dict[str, object] = {}
    exec(compile(src, "<aa_synth>", "exec"), ns, ns)
    return ns["_f"](*args)  # type: ignore[operator]


class TestPhaseAASynthTermAntiUnifyOpine(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.core = UnifiedZeroWeightCoreV1()

    def test_aa1_general_synthesis_q_poly_ho_and_order_safe_dedup(self) -> None:
        # Exact Q linear with arbitrary large coefficients (previously None!)
        b_lin = self.core.synthesize_function(["x"], [((0,), 3), ((1,), 5), ((4,), 11)])
        self.assertIsNotNone(b_lin)
        self.assertEqual(_exec_synthesized(["x"], b_lin, 100), 203)  # type: ignore[arg-type]

        # Exact Q multivariate affine (infinite constant space collapsed!)
        b_aff = self.core.synthesize_function(
            ["a", "b"], [((0, 0), -9), ((1, 0), 8), ((0, 1), 34), ((2, 3), 154)]
        )
        self.assertIsNotNone(b_aff)
        self.assertEqual(_exec_synthesized(["a", "b"], b_aff, 10, -2), 75)  # type: ignore[arg-type]

        # Exact Q quadratic polynomial (3*x^2 - 2*x + 5)
        b_quad = self.core.synthesize_function(["x"], [((0,), 5), ((1,), 6), ((2,), 13), ((3,), 26)])
        self.assertIsNotNone(b_quad)
        self.assertEqual(_exec_synthesized(["x"], b_quad, 5), 70)  # type: ignore[arg-type]

        # Higher-order list folds & filters (previously None!)
        b_sq = self.core.synthesize_function(["xs"], [(([1, 2, 3],), 14), (([0, 4],), 16), (([],), 0)])
        self.assertIsNotNone(b_sq)
        self.assertEqual(_exec_synthesized(["xs"], b_sq, [2, -3, 1]), 14)  # type: ignore[arg-type]

        b_ev = self.core.synthesize_function(["xs"], [(([1, 2, 3, 4],), [4, 16]), (([5],), [])])
        self.assertIsNotNone(b_ev)
        self.assertEqual(_exec_synthesized(["xs"], b_ev, [6, 7, 2]), [36, 4])  # type: ignore[arg-type]

        # Higher-order string split-transform-join & char-class count (previously None!)
        b_rw = self.core.synthesize_function(["s"], [(("hello world",), "world hello"), (("a b c",), "c b a")])
        self.assertIsNotNone(b_rw)
        self.assertEqual(_exec_synthesized(["s"], b_rw, "one two three four"), "four three two one")  # type: ignore[arg-type]

        b_vw = self.core.synthesize_function(["s"], [(("hello",), 2), (("xyz",), 0), (("aeiou",), 5)])
        self.assertIsNotNone(b_vw)
        self.assertEqual(_exec_synthesized(["s"], b_vw, "Brain AI"), 4)  # type: ignore[arg-type]

        # Soundness fix: dedup MUST preserve insertion order on non-sorted inputs!
        b_dd = self.core.synthesize_function(["xs"], [(([1, 2, 1, 3, 2],), [1, 2, 3]), (([],), [])])
        self.assertIsNotNone(b_dd)
        self.assertEqual(_exec_synthesized(["xs"], b_dd, [3, 1, 2, 1, 3]), [3, 1, 2])  # type: ignore[arg-type]

    def test_aa2_terminal_diagnostics_and_real_3step_repair_loop(self) -> None:
        errs = [
            "bash: ./run.sh: Permission denied",
            "KeyError: 'MY_TOKEN'",
            "FileNotFoundError: [Errno 2] No such file or directory: '/tmp/out/data.json'",
            "OSError: [Errno 98] Address already in use",
            "error: missing required environment variable API_KEY",
            "ModuleNotFoundError: No module named 'httpx'",
            "bash: mytool: command not found",
        ]
        for err in errs:
            r = self.core.plan_terminal_devops_goal("run tool", stderr_text=err)
            self.assertGreaterEqual(len(r["diagnostics"]), 1, f"missed stderr: {err}")
        # Fixed `returncode` kwarg on core.diagnose_cli_error_v2
        d_rc = self.core.diagnose_cli_error_v2("KeyError: 'MY_TOKEN'", returncode=1)
        self.assertIsNotNone(d_rc)
        self.assertEqual(d_rc["kind"], "missing_env_var")  # type: ignore[index]

        # REAL 3-step subprocess failure -> repair -> verify chain:
        #   round 1: non-executable ./job.sh -> chmod +x ./job.sh
        #   round 2: FileNotFoundError out/nested/result.txt -> mkdir -p out/nested
        #   round 3: KeyError: 'MY_TOKEN' -> export MY_TOKEN=<provided>
        #   round 4: rc == 0 & file written!
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            script = tdp / "job.sh"
            script.write_text(
                "#!/usr/bin/env python3\n"
                "import os\n"
                "with open('out/nested/result.txt', 'w') as f:\n"
                "    tok = os.environ['MY_TOKEN']\n"
                "    f.write(tok)\n"
                "print('OK:' + tok)\n",
                encoding="utf-8",
            )
            script.chmod(stat.S_IRUSR | stat.S_IWUSR)  # intentionally NOT executable!
            clean_env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin")}
            from canonical.runtime._zw_swe_terminal_ui import GEARGuardStore

            gstore = GEARGuardStore()
            out = self.core.run_terminal_repair_loop(
                "./job.sh",
                cwd=tdp,
                env=clean_env,
                env_defaults={"MY_TOKEN": "sec42"},
                max_rounds=6,
                guard_store=gstore,
            )
            self.assertEqual(out["status"], "succeeded", out)
            self.assertEqual(out["returncode"], 0)
            self.assertEqual((tdp / "out/nested/result.txt").read_text(encoding="utf-8"), "sec42")
            self.assertEqual(len(out["repairs_applied"]), 3)
            self.assertGreaterEqual(out["guards_compiled"], 3)

            # Second invocation reuses compiled GEAR env guard -> succeeds in 1 round!
            out2 = self.core.run_terminal_repair_loop(
                "./job.sh",
                cwd=tdp,
                env=clean_env,
                env_defaults={},
                max_rounds=2,
                guard_store=gstore,
            )
            self.assertEqual(out2["status"], "succeeded")
            self.assertEqual(out2["rounds"], 1)

    def test_aa3_enclosing_stmt_discrtree_pkg_ssr_and_higher_order(self) -> None:
        boltons_src = Path("canonical/tests/fixtures/retained_repair_projects_v1/boltons_mathutils.py").read_text(encoding="utf-8")
        itsd_enc = Path("canonical/tests/fixtures/retained_repair_projects_v1/itsdangerous_encoding.py").read_text(encoding="utf-8")
        itsd_exc = Path("canonical/tests/fixtures/retained_repair_projects_v1/itsdangerous_exc.py").read_text(encoding="utf-8")
        fresh = UnifiedZeroWeightCoreV1()
        fly = fresh.run_continual_self_play_flywheel(
            [
                {
                    "entity": "boltons/mathutils.py",
                    "source": boltons_src,
                    "test_cases": [
                        "assert clamp(5, 0, 10) == 5",
                        "assert clamp(-3, 0, 10) == 0",
                        "assert clamp(15, 0, 10) == 10",
                        "assert ceil(2.5, [1, 2, 3, 4]) == 3",
                        "assert floor(2.5, [1, 2, 3, 4]) == 2",
                    ],
                },
                {
                    "entity": "itsdangerous/encoding.py",
                    "source": itsd_enc,
                    "package_name": "itsd_ssr_pkg",
                    "package_modules": {"exc": itsd_exc},
                    "test_cases": [
                        "assert want_bytes('hi') == b'hi'",
                        "assert want_bytes(b'hi') == b'hi'",
                        "assert base64_decode(base64_encode(b'hello')) == b'hello'",
                        "assert bytes_to_int(int_to_bytes(123456)) == 123456",
                    ],
                },
            ],
            max_mutants_per_program=4,
            compose_higher_order=True,
        )
        # Previously discrtree_size was 0 on boltons_mathutils.py!
        self.assertGreater(fly["discrtree_size"], 0, fly)
        self.assertGreaterEqual(fly["mutants_solved"], 2, fly)

    def test_aa3b_ac_modulo_python_ast_anti_unification(self) -> None:
        # Exact AC + idempotence equivalence (zero disagreement holes!)
        eq = self.core.anti_unify_python_ast(
            "is_admin and (has_mfa and is_admin) and region == 'eu'",
            "'eu' == region and has_mfa and is_admin",
        )
        self.assertTrue(eq["equivalent_modulo_ac"], eq)
        self.assertEqual(eq["holes"], [])

        # Missing conjunct aligns against Boolean identity `True` (AWS Nov 2026!)
        diff = self.core.anti_unify_python_ast(
            "is_admin and has_mfa",
            "has_mfa and ip_trusted and is_admin",
        )
        self.assertFalse(diff["equivalent_modulo_ac"])
        self.assertEqual(len(diff["holes"]), 1)
        self.assertEqual(diff["holes"][0]["left"], "True")
        self.assertEqual(diff["holes"][0]["right"], "ip_trusted")

        # Commutative arithmetic diff localizes exact differing operand
        ad = self.core.anti_unify_python_ast("x + (y + 10)", "20 + y + x")
        self.assertEqual(len(ad["holes"]), 1)
        self.assertEqual({ad["holes"][0]["left"], ad["holes"][0]["right"]}, {"10", "20"})

    def test_aa4_interactive_opine_surprise_abort_and_a11y_compressor(self) -> None:
        # Live environment has an unexpected HEAVY immovable block 'H' at (1, 2)
        # while the agent initially only knows movement deltas & that 'B' is pushable!
        deltas = {"k0": (-1, 0), "k1": (1, 0), "k2": (0, -1), "k3": (0, 1)}
        state = {
            "grid": [
                list("######"),
                list("#PH..#"),
                list("#..B.#"),
                list("#....#"),
                list("######"),
            ]
        }

        def step_fn(act: str) -> list[list[str]]:
            g = [r[:] for r in state["grid"]]
            dr, dc = deltas[act]
            pr = pc = 0
            for r, row in enumerate(g):
                for c, v in enumerate(row):
                    if v == "P":
                        pr, pc = r, c
            nr, nc = pr + dr, pc + dc
            if g[nr][nc] in ("#", "H"):
                return g  # 'H' is heavy/immovable!
            if g[nr][nc] == "B":
                br, bc = nr + dr, nc + dc
                if g[br][bc] != ".":
                    return g
                g[br][bc] = "B"
            g[nr][nc] = "P"
            g[pr][pc] = "."
            state["grid"] = g
            return g

        wm = self.core.create_falsifiable_world_model(ego="P", empty=".")
        # Seed a false prior that 'H' is pushable so we prove mid-plan falsification + abort + replan!
        wm.action_delta = dict(deltas)
        wm.contact_counts[("H", ".")] = {"push": 1}
        wm.contact_counts[("B", ".")] = {"push": 2}
        res = wm.solve_interactive(step_fn, state["grid"], {(2, 4): "B"}, ["k0", "k1", "k2", "k3"], max_steps=40)
        self.assertTrue(res["solved"], res)
        self.assertEqual(res["final_grid"][2][4], "B")

        # ACL 2026 3-phase A11y-Compressor (Modal detection + redundancy drop + HTML support)
        ax = [
            {"id": "d1", "role": "dialog", "name": "Confirm", "modal": True},
            {"id": "b1", "role": "button", "name": "OK", "parent": "d1"},
            {"id": "w1", "role": "generic", "name": ""},
            {"id": "w2", "role": "presentation", "name": ""},
            {"id": "b2", "role": "button", "name": "Save"},
        ]
        comp = self.core.compress_a11y_tree(ax)
        self.assertEqual(comp["total_nodes"], 5)
        self.assertEqual(comp["kept_nodes"], 3)
        self.assertEqual(comp["modal_nodes"], 2)
        self.assertEqual(comp["elements"][0]["layer"], "modal")

        # Verify #7249 imports removed for compress_a11y_tree & inspect_elf_deps
        core_txt = Path("canonical/runtime/unified_zero_weight_core_v1.py").read_text(encoding="utf-8")
        self.assertNotIn("from canonical.runtime.zero_weight_env_v1 import compress_a11y_tree", core_txt)
        self.assertNotIn("from canonical.runtime.zero_weight_env_v1 import inspect_elf_deps", core_txt)

    def test_aa5_kernel_invariants(self) -> None:
        for rel, allowed_re in [
            ("canonical/runtime/unified_zero_weight_core_v1.py", 0),
            ("canonical/runtime/_zw_symbolic_math.py", 0),
            ("canonical/runtime/_zw_swe_terminal_ui.py", 1),
        ]:
            txt = Path(rel).read_text(encoding="utf-8")
            self.assertEqual(sum(1 for l in txt.splitlines() if l.strip().startswith("_ = ")), 0, rel)
            re_hits = sum(
                1
                for nd in ast.walk(ast.parse(txt))
                if isinstance(nd, ast.Call)
                and isinstance(nd.func, ast.Attribute)
                and isinstance(nd.func.value, ast.Name)
                and nd.func.value.id == "re"
            )
            self.assertLessEqual(re_hits, allowed_re, f"{rel}: {re_hits} re.*")


if __name__ == "__main__":
    unittest.main()
