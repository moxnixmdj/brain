"""Permanent regression tests for the 5-Organ Minimal Zero-LLM Universal Kernel."""

from __future__ import annotations

import importlib.util
import pathlib

from canonical.runtime.brain_unified_model_v1 import open_model


def test_five_organ_inventory_and_resurrected_gems():
    m = open_model()
    k = m.five_organ_kernel()
    inv = k.organ_inventory()
    assert inv["model_calls"] == 0
    assert len(inv["organs"]) == 5
    assert inv["resurrected_gems_live"] == inv["resurrected_gems_total"] == 13
    if importlib.util.find_spec("tree_sitter") is not None:
        assert set(inv["tree_sitter_langs"]) == {"python", "javascript", "typescript", "go", "rust"}


def test_organ_1_and_2_compositional_drt_fm_and_graphtm():
    from canonical.runtime.semantic_fm_jit_organ_v1 import GraphInput, GraphTsetlinMachine

    m = open_model()
    contract = m.compile_issue_contract(
        "When calling `parse_date` in `src/dates.py`, passing an empty string raises ValueError "
        "instead of returning None. Expected `None`, actual `ValueError`."
    )
    assert "parse_date" in contract["target_symbols"]
    assert "src/dates.py" in contract["target_files"]
    assert "ValueError" in contract["exceptions"]

    fm_res = m.five_organ_kernel().index_and_query_fm(
        {"doc1": "Alice moved to Lisbon in May 2024 and opened a pottery studio."},
        "Where did Alice open a pottery studio?",
        allow_network_jit=False,
    )
    assert fm_res["model_calls"] == 0
    assert fm_res["local_hits"][0][0] == "doc1"
    assert fm_res["quco"]["cooccur_docs"] == 1

    gtm = GraphTsetlinMachine(n_features=16, n_clauses_per_class=16, threshold_t=8, seed=7)
    g_yes = GraphInput(node_features=(0b101, 0b010), edges=((0, 1, 0),))
    g_no = GraphInput(node_features=(0b001, 0b100), edges=((0, 1, 1),))
    gtm.fit([(g_yes, "YES"), (g_no, "NO")] * 4, epochs=15)
    assert gtm.predict(g_yes)[0] == "YES"
    assert gtm.predict(g_no)[0] == "NO"


def test_organ_3_and_5_instant_world_automata_and_pfsm_quarantine():
    m = open_model()

    # 1. CAV 2026 L#_box with 40% don't-cares
    def exec_box(seq):
        st = 0
        out = []
        for a in seq:
            if st == 0 and a == "x":
                st = 1
                out.append("ok")
            elif st == 1 and a == "y":
                st = 2
                out.append("win")
            else:
                out.append(None if len(out) % 2 == 1 else "stay")
        return out

    lbox = m.learn_partial_apartness(alphabet=("x", "y"), execute_trace=exec_box)
    assert lbox["model_calls"] == 0
    assert lbox["state_count"] == 3

    # 2. SL^lambda Register Automaton on unseen keys
    def exec_vault(trace):
        reg = None
        out = []
        for op, val in trace:
            if op == "set":
                reg = val
                out.append("stored")
            elif op == "open":
                out.append("UNLOCKED" if (reg is not None and val == reg) else "DENIED")
        return out

    ra = m.learn_register_automaton(ops=("set", "open"), execute_trace=exec_vault)
    assert ra["model_calls"] == 0
    assert ra["predict"]([("set", 424242), ("open", 424242)]) == ["stored", "UNLOCKED"]
    assert ra["predict"]([("set", 424242), ("open", 111111)]) == ["stored", "DENIED"]

    # 3. Unseen 0-instruction interactive grid world + PFSM drift quarantine
    pos = [1, 1]
    base_grid = [
        [1, 1, 1, 1, 1],
        [1, 0, 0, 9, 1],
        [1, 1, 1, 1, 1],
    ]

    def _render():
        g = [row[:] for row in base_grid]
        g[pos[0]][pos[1]] = 2
        return g

    def _reset():
        pos[0], pos[1] = 1, 1
        return _render()

    def _step(a):
        dr, dc = {"A0": (-1, 0), "A1": (1, 0), "A2": (0, -1), "A3": (0, 1)}[a]
        nr, nc = pos[0] + dr, pos[1] + dc
        if base_grid[nr][nc] != 1:
            pos[0], pos[1] = nr, nc
        done = (pos[0], pos[1]) == (1, 3)
        return _render(), (1.0 if done else 0.0), done

    w = m.solve_interactive_world(reset_fn=_reset, step_fn=_step, actions=("A0", "A1", "A2", "A3"))
    assert w["solved"] is True
    assert w["model_calls"] == 0

    k = m.five_organ_kernel()
    sk = k.distill_pfsm_skill(
        domain="cli",
        trace=[("mkdir /tmp/proj", "ok"), ("cd /tmp/proj", "ok")],
        bindings={"dir": "/tmp/proj"},
    )
    assert k.execute_pfsm_skill(sk.skill_id, bindings={"dir": "/tmp/other"}, exec_step_fn=lambda _: "ok")["ok"]
    # Trigger drift below 60%
    k.execute_pfsm_skill(sk.skill_id, bindings={"dir": "/tmp/other"}, exec_step_fn=lambda _: "ERR")
    r3 = k.execute_pfsm_skill(sk.skill_id, bindings={"dir": "/tmp/other"}, exec_step_fn=lambda _: "ERR")
    assert r3["quarantined"] is True


def test_organ_3_formal_stem_prover_sympy_z3_and_fail_closed():
    m = open_model()

    # Strict fail-closed 0% hallucination on non-formal prose (always required, even stdlib-only!)
    fc = m.solve_formal_stem("Who painted the Mona Lisa in Renaissance Florence?")
    assert fc["status"] == "FAIL_CLOSED"

    if importlib.util.find_spec("sympy") is not None:
        # Exact calculus, algebra, number theory, linear algebra
        d = m.solve_formal_stem("derivative of x^3 * sin(x) with respect to x")
        assert d["status"] == "SOLVED" and "cos(x)" in d["answer"] and "sin(x)" in d["answer"]

        integ = m.solve_formal_stem("integrate x^2 from 0 to 3")
        assert integ["status"] == "SOLVED" and integ["answer"] == "9"

        lim = m.solve_formal_stem("limit of sin(x)/x as x -> 0")
        assert lim["status"] == "SOLVED" and lim["answer"] == "1"

        sys_eq = m.solve_formal_stem("solve 2*x + y = 7 and x - y = 2 for x, y")
        assert sys_eq["status"] == "SOLVED" and sys_eq["solutions"] == [{"x": "3", "y": "1"}]

        tot = m.solve_formal_stem("Euler's totient(36)")
        assert tot["status"] == "SOLVED" and tot["answer"] == "12"

        mi = m.solve_formal_stem("modular inverse of 7 mod 26")
        assert mi["status"] == "SOLVED" and mi["answer"] == "15"

        det = m.solve_formal_stem("determinant of [[2, 3], [5, 11]]")
        assert det["status"] == "SOLVED" and det["answer"] == "7"

        # PSLQ / Sequence induction (n^2 + 1)
        seq = m.five_organ_kernel().conjecture_sequence([1, 2, 5, 10, 17, 26])
        assert seq["status"] == "SOLVED" and seq["next_term"] == "37"

    if importlib.util.find_spec("z3") is not None:
        # Z3 5.4.1 theorem proving (VALID + COUNTEREXAMPLE) and integer optimization
        z_valid = m.solve_z3_constraints(
            int_vars=("x", "y"),
            constraints=("x >= 1", "y >= 1"),
            prove_formula="x + y >= 2",
        )
        assert z_valid["status"] == "SOLVED" and z_valid["verdict"] == "PROVED_VALID"

        z_refute = m.solve_z3_constraints(
            int_vars=("x", "y"),
            constraints=("x >= 0", "y >= 0"),
            prove_formula="x + y >= 1",
        )
        assert z_refute["status"] == "SOLVED" and z_refute["verdict"] == "REFUTED_WITH_COUNTEREXAMPLE"
        assert z_refute["counterexample"] == {"x": "0", "y": "0"}

        z_opt = m.solve_z3_constraints(
            int_vars=("a", "b"),
            constraints=("a >= 0", "b >= 0", "2*a + 3*b >= 13"),
            minimize="5*a + 7*b",
        )
        assert z_opt["status"] == "SOLVED" and z_opt["objective"] == "31"


def test_organ_4_polyglot_graph_and_sting_soundness_gate(tmp_path: pathlib.Path):
    (tmp_path / "calc.py").write_text("def score(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "caller.py").write_text("from calc import score\nval = score(3, 4)\n", encoding="utf-8")

    # Breaking arity change must be caught across files
    bad_arity = open_model().verify_swe_patch_polyglot(
        tmp_path,
        ["calc.py"],
        patched_contents={"calc.py": "def score(a, b, c):\n    return a + b + c\n"},
    )
    assert bad_arity["verified"] is False
    assert len(bad_arity["cross_file_impact"]["broken_callsites"]) == 1

    # Swallowed-exception anti-pattern must be caught by STING gate
    bad_sting = open_model().verify_swe_patch_polyglot(
        tmp_path,
        ["calc.py"],
        patched_contents={"calc.py": "def score(a, b):\n    try:\n        return a + b\n    except Exception:\n        pass\n"},
    )
    assert bad_sting["verified"] is False
    assert "SWALLOWED_EXCEPTION_ANTI_PATTERN" in bad_sting["sting_gates"]["calc.py"]["reasons"]

    # Clean behavior-preserving fix passes both cross-file graph & STING gate
    good = open_model().verify_swe_patch_polyglot(
        tmp_path,
        ["calc.py"],
        patched_contents={"calc.py": "def score(a, b):\n    return int(a) + int(b)\n"},
    )
    assert good["verified"] is True
