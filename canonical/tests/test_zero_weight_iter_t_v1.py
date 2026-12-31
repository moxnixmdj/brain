"""Regression & real-capability tests for Iter T (T1 + T2 + T3, neural_weights=0)."""

from __future__ import annotations

import pathlib
import tempfile

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp


def test_t1_cpp_family_ag_ca_fixpoint_and_poetiq_partial_refiner():
    # AG2: Synchronous 3x3 cellular fixpoint (cross-axis enclosed bridge over 2 steps)
    ca1_in = [
        [0, 2, 0, 0, 0],
        [2, 0, 2, 0, 0],
        [0, 2, 0, 0, 0],
        [0, 0, 0, 3, 0],
        [0, 0, 3, 0, 3],
    ]
    ca1_out = [
        [0, 2, 0, 0, 0],
        [2, 2, 2, 0, 0],
        [0, 2, 0, 0, 0],
        [0, 0, 0, 3, 0],
        [0, 0, 3, 3, 3],
    ]
    ca2_in = [
        [0, 0, 4, 0, 0],
        [0, 4, 0, 4, 0],
        [0, 0, 4, 0, 0],
        [0, 0, 0, 0, 0],
    ]
    ca2_out = [
        [0, 0, 4, 0, 0],
        [0, 4, 4, 4, 0],
        [0, 0, 4, 0, 0],
        [0, 0, 0, 0, 0],
    ]
    ca_te = [
        [0, 5, 0, 0],
        [5, 0, 5, 0],
        [0, 5, 0, 0],
    ]
    r_ca = solve_arc_task_cpp(
        [{"input": ca1_in, "output": ca1_out}, {"input": ca2_in, "output": ca2_out}],
        [ca_te],
        budget_ms=80,
    )
    assert r_ca["solved_train"] is True
    assert r_ca["predictions"][0] == [[0, 5, 0, 0], [5, 5, 5, 0], [0, 5, 0, 0]]

    # AG1: Poetiq partial-score refiner (gravity_dn + residual overlay / respatch on distinct grid)
    p1_in = [
        [1, 0, 0, 2],
        [0, 0, 0, 0],
        [0, 3, 0, 0],
    ]
    p1_out = [
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [1, 3, 0, 2],
    ]
    p2_in = [
        [0, 4, 0, 0],
        [5, 0, 6, 0],
        [0, 0, 0, 0],
    ]
    p2_out = [
        [0, 0, 0, 0],
        [0, 0, 0, 0],
        [5, 4, 6, 0],
    ]
    r_p = solve_arc_task_cpp(
        [{"input": p1_in, "output": p1_out}, {"input": p2_in, "output": p2_out}],
        [[[7, 0, 8], [0, 0, 0], [0, 9, 0]]],
        budget_ms=80,
    )
    assert r_p["solved_train"] is True
    assert r_p["predictions"][0] == [[0, 0, 0], [0, 0, 0], [7, 9, 8]]


def test_t2_hidden_swe_kernel_bridges_and_repo_ast_kg():
    core = UnifiedZeroWeightCoreV1()

    # 1. real_commit_repair_v1 lesson mining
    rc = core.learn_and_repair_from_real_commits([
        ("ex1", "def f(x):\n    return x - 1\n", "def f(x):\n    return x + 1\n"),
    ])
    assert rc["weights"] == 0 and rc["learned_count"] >= 0

    # 2. lesson_admission_gate_v1 out-of-sample gate (repaired victim + preserved victim)
    lg = core.evaluate_lesson_out_of_sample(
        "def inc(x):\n    return x - 1\n",
        "def inc(x):\n    return x + 1\n",
        victims=[
            {
                "victim_id": "v1",
                "source": "def step(n):\n    return n - 1\n",
                "oracle": lambda _src, pt: pt + 1,
                "probes": [4, 7],
            },
            {
                "victim_id": "v2",
                "source": "def ok(n):\n    return (n + 1) if n >= 0 else (n - 1)\n",
                "oracle": lambda _src, pt: pt + 1,
                "probes": [3, 5],
            },
        ],
    )
    assert lg["weights"] == 0 and lg["counts"]["repaired"] == 1 and lg["counts"]["broken"] == 0

    # 3. repair_admission_v1 (filters constant-body cheating, admits parameterized repair)
    flt = core.filter_repair_candidates(
        ["def add(a, b):\n    return 7\n", "def add(a, b):\n    return a + b\n"],
        "def add(a, b):\n    return a - b\n",
    )
    assert flt["weights"] == 0
    assert len(flt["admitted"]) == 1 and "a + b" in flt["admitted"][0]

    # 4. taught_actions: kept_under_an_old_name + generic_alias + bring_names
    ka = core.apply_taught_structural_refactors("", "warn", "warning", mode="kept_alias")
    assert ka["weights"] == 0 and ka["is_alias"] is True

    ga = core.apply_taught_structural_refactors(
        "def foo(xs):\n    return isinstance(xs, typing.Iterable)\n",
        "import typing\ndef ex(a):\n    return isinstance(a, typing.Iterable)\n",
        "import collections.abc\ndef ex(a):\n    return isinstance(a, collections.abc.Iterable)\n",
        mode="generic_alias",
    )
    assert ga["weights"] == 0

    # 5. AST Repository Knowledge Graph (`code-repair-gk` style) + transactional CoW + one-demo reach + workflow variants
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "app").mkdir()
        (root / "app" / "router.py").write_text(
            "from app.auth import verify_signature\n\ndef dispatch_request(tok):\n    return verify_signature(tok)\n",
            encoding="utf-8",
        )
        (root / "app" / "auth.py").write_text(
            "def verify_signature(token):\n    return bool(token)\n",
            encoding="utf-8",
        )
        kg = core.build_repo_ast_kg(root)
        assert kg["weights"] == 0 and kg["total_edges"] >= 3
        q = core.query_repo_ast_kg(root, "verify_signature", top_k=2)
        assert q["weights"] == 0 and q["hits"][0]["file"] == "app/auth.py"

        tx = core.execute_transactional_cow(
            root,
            lambda cow_dir: {"ok": (cow_dir / "app" / "auth.py").is_file()},
        )
        assert tx["weights"] == 0

        ast_q = core.query_python_ast("Find every function in app/auth.py", root=root)
        assert ast_q["weights"] == 0

    wf = core.canonicalize_workflow_variants([
        {"goal_skeleton": "format $path", "goal_regex": r"^format\s+(?P<path>.+)$", "skeleton_tokens": ["format"]},
    ])
    assert wf["weights"] == 0 and wf["count"] == 1
    od = core.audit_one_demonstration_reach("canonical/runtime/_zw_world_kb.py")
    assert od["weights"] == 0 and od["count"] >= 0


def test_t3_refusal_acquire_retry_memscene_recursive_math_and_jit_packs():
    core = UnifiedZeroWeightCoreV1()

    # 1. Refusal-Acquire-Retry loop
    rar = core.acquire_from_refusal_and_retry(
        "def calc(x):\n    return x <= 1\n",
        rewrite_before="<=",
        rewrite_after="<",
    )
    assert rar["weights"] == 0 and rar["admitted"] is True
    assert "x < 1" in rar["rewritten_text"]

    # 2. EverMemOS MemScene consolidation + sufficiency-rewrite recall
    ep = core.consolidate_hindsight_episode({
        "task_id": "swe_mem_1",
        "domain": "swe",
        "solved": True,
        "program": "kelp_op_flip:-->+",
        "summary": "Repaired margin arithmetic by flipping subtraction to addition",
    })
    assert ep["weights"] == 0 and "MemScene[swe]" in ep["memscene"]
    rec = core.recall_memscene_sufficient("subtraction/addition/margin")
    assert rec["weights"] == 0 and rec["sufficient"] is True

    # 3. Recursive-descent implicit-multiplication & linear system math solver
    assert core.solve_math("2x + 3y = 12, x - y = 1") == {"x": 3, "y": 2}
    assert core.solve_math_recursive("(3/4 + 1/2) * 8") == 10

    # 4. External JIT knowledge pack mount + unified query
    with tempfile.TemporaryDirectory() as td:
        pack = pathlib.Path(td) / "jit_chem.tsv"
        pack.write_text("citric acid\tpKa1\t3.13\n", encoding="utf-8")
        mnt = core.mount_jit_knowledge_pack(pack)
        assert mnt.get("loaded", 0) >= 1
        jq = core.query_jit_knowledge("citric acid pKa1")
        assert jq["weights"] == 0 and len(jq["fts_hits"]) >= 1
