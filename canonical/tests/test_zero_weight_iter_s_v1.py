"""Regression & real-capability tests for Iter S (S1 + S2 + S3, neural_weights=0)."""

from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_s1_cpp_family_af_and_plotkin_hindsight_macros():
    # AF1: Topological hole-count recolor (0 holes -> 2, 1 hole -> 3, 2 holes -> 4)
    g1_in = [
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 1, 1, 0, 1, 1, 1, 0, 0],
        [0, 1, 1, 0, 1, 0, 1, 0, 0],
        [0, 0, 0, 0, 1, 1, 1, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 1, 1, 1, 1, 1, 0, 0, 0],
        [0, 1, 0, 1, 0, 1, 0, 0, 0],
        [0, 1, 1, 1, 1, 1, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
    ]
    g1_out = [
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 2, 2, 0, 3, 3, 3, 0, 0],
        [0, 2, 2, 0, 3, 0, 3, 0, 0],
        [0, 0, 0, 0, 3, 3, 3, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
        [0, 4, 4, 4, 4, 4, 0, 0, 0],
        [0, 4, 0, 4, 0, 4, 0, 0, 0],
        [0, 4, 4, 4, 4, 4, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0, 0, 0],
    ]
    g2_in = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 5, 5, 5, 0, 5, 0],
        [0, 5, 0, 5, 0, 5, 0],
        [0, 5, 5, 5, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    g2_out = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 3, 3, 3, 0, 2, 0],
        [0, 3, 0, 3, 0, 2, 0],
        [0, 3, 3, 3, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    te_hole = [
        [0, 0, 0, 0, 0, 0, 0, 0],
        [0, 6, 0, 6, 6, 6, 6, 6],
        [0, 6, 0, 6, 0, 6, 0, 6],
        [0, 0, 0, 6, 6, 6, 6, 6],
        [0, 0, 0, 0, 0, 0, 0, 0],
    ]
    r_hole = solve_arc_task_cpp([{"input": g1_in, "output": g1_out}, {"input": g2_in, "output": g2_out}], [te_hole], budget_ms=80)
    assert r_hole["solved_train"] is True
    assert r_hole["program"] in {"cpp_comp_hole_recolor", "cpp_hg_recolor_by_hole_count"}
    assert r_hole["predictions"][0][1] == [0, 2, 0, 4, 4, 4, 4, 4]

    # AF2: Slide-to-obstacle physics (movable color 2 slides East until hitting wall or static 5)
    s1_in = [
        [0, 2, 0, 0, 5, 0],
        [0, 0, 2, 0, 0, 0],
    ]
    s1_out = [
        [0, 0, 0, 2, 5, 0],
        [0, 0, 0, 0, 0, 2],
    ]
    s2_in = [
        [2, 0, 5, 0, 0, 0],
        [0, 2, 0, 0, 5, 0],
    ]
    s2_out = [
        [0, 2, 5, 0, 0, 0],
        [0, 0, 0, 2, 5, 0],
    ]
    r_slide = solve_arc_task_cpp(
        [{"input": s1_in, "output": s1_out}, {"input": s2_in, "output": s2_out}],
        [[[2, 0, 0, 5, 0, 0], [0, 0, 2, 0, 0, 0]]],
        budget_ms=80,
    )
    assert r_slide["solved_train"] is True
    assert r_slide["program"].startswith(("cpp_slide_obstacle_2_", "cpp_pix_gravity_2_"))
    assert r_slide["predictions"][0] == [[0, 0, 2, 5, 0, 0], [0, 0, 0, 0, 0, 2]]

    # AF3: 2-panel separator overlay (A over B)
    d1_in = [[1, 0], [0, 0], [5, 5], [0, 3], [4, 0]]
    d1_out = [[1, 3], [4, 0]]
    d2_in = [[0, 7], [2, 0], [5, 5], [8, 0], [0, 9]]
    d2_out = [[8, 7], [2, 9]]
    r_div = solve_arc_task_cpp(
        [{"input": d1_in, "output": d1_out}, {"input": d2_in, "output": d2_out}],
        [[[0, 6], [3, 0], [5, 5], [4, 0], [0, 2]]],
        budget_ms=80,
    )
    assert r_div["solved_train"] is True
    assert r_div["program"].startswith(("cpp_div2_overlay_", "cpp_panel_alg_"))
    assert r_div["predictions"][0] == [[4, 6], [3, 2]]

    # AF4b: Enclosing container recolor via unified core (inner=2 enclosed by 7 in pair 1 and 4 in pair 2 -> impossible via cmap)
    core = UnifiedZeroWeightCoreV1()
    c1_in = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 7, 7, 7, 7, 7, 0],
        [0, 7, 0, 0, 0, 7, 0],
        [0, 7, 0, 2, 0, 7, 0],
        [0, 7, 0, 0, 0, 7, 0],
        [0, 7, 7, 7, 7, 7, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    c1_out = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 7, 7, 7, 7, 7, 0],
        [0, 7, 0, 0, 0, 7, 0],
        [0, 7, 0, 7, 0, 7, 0],
        [0, 7, 0, 0, 0, 7, 0],
        [0, 7, 7, 7, 7, 7, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    c2_in = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 4, 4, 4, 4, 4, 0],
        [0, 4, 0, 2, 0, 4, 0],
        [0, 4, 0, 2, 0, 4, 0],
        [0, 4, 4, 4, 4, 4, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    c2_out = [
        [0, 0, 0, 0, 0, 0, 0],
        [0, 4, 4, 4, 4, 4, 0],
        [0, 4, 0, 4, 0, 4, 0],
        [0, 4, 0, 4, 0, 4, 0],
        [0, 4, 4, 4, 4, 4, 0],
        [0, 0, 0, 0, 0, 0, 0],
    ]
    rc = core.solve_arc_grid_transform(
        [(c1_in, c1_out), (c2_in, c2_out)],
        [
            [0, 0, 0, 0, 0, 0, 0],
            [0, 9, 9, 9, 9, 9, 0],
            [0, 9, 0, 3, 0, 9, 0],
            [0, 9, 0, 0, 0, 9, 0],
            [0, 9, 9, 9, 9, 9, 0],
            [0, 0, 0, 0, 0, 0, 0],
        ],
        use_gestalt=True,
    )
    assert rc["solved"] is True
    assert rc["prediction"][2] == [0, 9, 0, 9, 0, 9, 0]

    # Plotkin anti-unification + hindsight macro replay
    au = core.anti_unify_arc_programs("oe_comp:rot90>>cmap(1)", "oe_comp:rot90>>cmap(3)")
    assert "$v0" in au["template"]
    assert au["weights"] == 0


def test_s2_coordinated_multihunk_dfg_kelp_vestige_and_cow_repair():
    core = UnifiedZeroWeightCoreV1()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "pkg").mkdir()
        (root / "tests").mkdir()
        (root / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        # Commit 1: clean version so git log + vestige co-change mining have real history
        (root / "pkg" / "calc_a.py").write_text(
            "def add_margin(x, y):\n    return x + y\n",
            encoding="utf-8",
        )
        (root / "pkg" / "calc_b.py").write_text(
            "def is_nonempty(count, limit):\n    return count > 0\n",
            encoding="utf-8",
        )
        (root / "tests" / "test_calc.py").write_text(
            "from pkg.calc_a import add_margin\n"
            "from pkg.calc_b import is_nonempty\n\n"
            "def test_both():\n"
            "    assert add_margin(4, 3) == 7\n"
            "    assert is_nonempty(2, 5) is True\n"
            "    assert is_nonempty(0, 5) is False\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
        subprocess.run(["git", "config", "user.email", "zw@example.com"], cwd=str(root), check=True)
        subprocess.run(["git", "config", "user.name", "ZW"], cwd=str(root), check=True)
        subprocess.run(["git", "add", "."], cwd=str(root), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "initial clean calc_a and calc_b"], cwd=str(root), check=True)

        # Introduce TWO distinct faults across TWO files:
        # 1) calc_a: `+` flipped to `-`
        # 2) calc_b: `count > 0` swapped to `limit > 0` (same-scope variable fault!)
        (root / "pkg" / "calc_a.py").write_text(
            "def add_margin(x, y):\n    return x - y\n",
            encoding="utf-8",
        )
        (root / "pkg" / "calc_b.py").write_text(
            "def is_nonempty(count, limit):\n    return limit > 0\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], cwd=str(root), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "accidental regression across calc_a and calc_b"], cwd=str(root), check=True)

        res = core.synthesize_multihunk_dfg_patch(
            root,
            failing_nodes=["tests/test_calc.py::test_both"],
            max_sites=4,
            max_candidates_per_site=12,
            verify_command=[sys.executable, "-m", "pytest", "-q", "tests/test_calc.py"],
            apply_patch=True,
        )
        assert res["weights"] == 0
        assert res["git_prewarmed"] is True
        assert res["kelp_swaps"] >= 2
        assert "pkg/calc_a.py" in res["vestige_cochanged_symbols"]
        assert res["cow_verified"] is True
        assert set(res["verified_files"]) == {"pkg/calc_a.py", "pkg/calc_b.py"}
        assert "add_margin" in res["verified_diff"] or "+    return x + y" in res["verified_diff"]
        # Verify the real tests now pass on disk after CoW-verified apply_patch=True
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_calc.py"], cwd=str(root), capture_output=True, text=True)
        assert proc.returncode == 0


def test_s3_hidden_capability_bridges_and_continual_hindsight_flywheel():
    core = UnifiedZeroWeightCoreV1()

    # 1. exact_symbolic_route + semantic_digest
    sym = core.run_exact_symbolic_route({"op": "rat", "p": [1, 2, 1, 3, 3, 4]})
    assert sym["ok"] is True and sym["result"] == "3/4" and sym["weights"] == 0

    d1 = core.compute_semantic_digest({"b": 2, "a": [1, 3]})
    d2 = core.compute_semantic_digest({"a": [1, 3], "b": 2})
    assert d1["digest"] == d2["digest"] and d1["weights"] == 0

    # 2. professional_quality_closure_normal_form_v1
    pq = core.verify_professional_quality_closure({"roots": []}, {})
    assert pq["weights"] == 0 and "errors" in pq

    # 3. taught_actions: generalization_loop, expression_operator_pack, settled_admission
    tg = core.settle_taught_generalization(
        "def f(x):\n    return x + 1\n",
        "def f(x):\n    return x + 2\n",
        "def g(y):\n    return y + 1\n",
    )
    assert tg["weights"] == 0 and "action" in tg

    tp = core.apply_taught_method_renames(
        "def use(logger):\n    return logger.warn('hello', 1)\n",
        "def ex(logger):\n    return logger.warn('x')\n",
        "def ex(logger):\n    return logger.warning('x')\n",
    )
    assert tp["weights"] == 0 and "warning" in (tp.get("text") or "")

    ta = core.admit_taught_edit(
        "def g(x):\n    return x * 2\n",
        "def f(x):\n    return x * 2\n",
        "def f(x):\n    return x * 3\n",
        oracle=lambda x: x * 3,
    )
    assert ta["weights"] == 0 and str(ta.get("action") or "").startswith("ADMIT")

    # 4. declarative_notation_grammar
    rules = [{
        "id": "surface_finish",
        "kind": "surface_finish",
        "atoms": [
            {"literal": "SF"},
            {"capture": "roughness", "type": "number", "min": 0},
            {"capture": "units", "type": "enum", "values": ["UM", "MM"], "optional": True},
        ],
    }]
    dn = core.parse_declarative_notation("SF 3.2 UM", rules)
    assert dn["weights"] == 0 and dn.get("rule_id") == "surface_finish"
    assert dn["captures"]["roughness"] == 3.2

    # 5. livebench_union25_semantic_unsat_kernel_v1 + callable harness/harbor bridges
    unsat = core.prove_semantic_unsat([
        {"instruction_id": "length_constraints:number_words", "slots": {"relation": "less than", "num_words": 5}},
        {"instruction_id": "length_constraints:number_words_alt", "slots": {"relation": "at least", "num_words": 10}},
    ])
    assert unsat["weights"] == 0
    assert callable(core.run_swe_bench_local_harness)
    assert callable(core.solve_harbor_container_fallback)

    # 6. Automated continual hindsight flywheel (MemCell -> ReMeFS L0/L1/L2 -> SkillGraph -> weight_update_admission_v1)
    ep1 = core.consolidate_hindsight_episode({
        "task_id": "arc_001",
        "domain": "arc",
        "solved": True,
        "program": "oe_comp:rot90>>cmap(1)",
        "summary": "Rotate 90 and recolor 1",
        "operation": "count",
        "concept": "array",
        "admission_domain": "json",
        "evaluate_admission": True,
    })
    assert ep1["weights"] == 0
    assert "SOLVED" in ep1["l0"] and "arc_001" in ep1["l0"]
    assert ep1["skill_hits"] >= 1
    assert ep1["admission"].get("schema") == "PROJECT_BRAIN_WEIGHT_UPDATE_ADMISSION_V1"
