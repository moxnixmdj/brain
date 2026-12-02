from __future__ import annotations

import pathlib

from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
    ArcGestaltEStitchSolver,
    induce_cavity_fill_by_attribute,
    induce_contextual_legend_recolor,
    induce_per_color_microtile_upscale,
    to_grid,
)
from canonical.runtime.five_organ_kernel_v1 import FiveOrganUniversalKernel
from canonical.runtime.zero_weight_five_stage_engine_v1 import (
    ContinualEStitchLibrary,
    ZeroWeightFiveStageEngine,
    check_input_dependency_gate,
    compile_function_contract,
)
import ast


def test_stage1_contract_and_input_dependency_gate() -> None:
    prompt = '''
def sum_even_squares(nums: list[int]) -> int:
    """Return the sum of squares of even integers in nums.
    >>> sum_even_squares([1, 2, 3, 4])
    20
    >>> sum_even_squares([])
    0
    """
'''
    contract = compile_function_contract(prompt)
    assert contract.func_name == "sum_even_squares"
    assert tuple(contract.param_names) == ("nums",)
    assert len(contract.examples) == 2

    # Constant cheat body must be rejected by input-dependency gate
    bad_fn = ast.parse("def sum_even_squares(nums):\n    return 20\n").body[0]
    assert isinstance(bad_fn, ast.FunctionDef)
    ok_bad, _ = check_input_dependency_gate(bad_fn)
    assert not ok_bad

    good_fn = ast.parse("def sum_even_squares(nums):\n    return sum(x * x for x in nums if x % 2 == 0)\n").body[0]
    assert isinstance(good_fn, ast.FunctionDef)
    ok_good, _ = check_input_dependency_gate(good_fn)
    assert ok_good


def test_stage3_greenfield_synthesis_generalizes_beyond_doctests() -> None:
    eng = ZeroWeightFiveStageEngine()
    prompt = '''
def filter_positive_sorted(xs: list[int]) -> list[int]:
    """Return sorted positive integers from xs.
    >>> filter_positive_sorted([-3, 5, 0, 2, -1])
    [2, 5]
    >>> filter_positive_sorted([-4, 0])
    []
    """
'''
    res = eng.synthesize_function(prompt)
    assert res["pass"] is True
    ns: dict[str, object] = {}
    exec(compile(str(res["completed_module"]), "<test_synth>", "exec"), ns)  # noqa: S102
    fn = ns["filter_positive_sorted"]
    assert callable(fn)
    # Held-out test cases never present in doctests
    assert fn([9, -2, 4, 1, 0, -8, 7]) == [1, 4, 7, 9]
    assert fn([]) == []


def test_stage4_cow_zygote_workspace_repair_and_pyc_invalidation(tmp_path: pathlib.Path) -> None:
    pkg = tmp_path / "pkg"
    tests = tmp_path / "tests"
    pkg.mkdir()
    tests.mkdir()
    # Equal-byte-length reversal bug (`result + digit` vs `digit + result`)
    buggy_file = pkg / "conv.py"
    buggy_file.write_text(
        "def rev_digits(n):\n"
        "    alphabet = '0123456789'\n"
        "    result = ''\n"
        "    while n > 0:\n"
        "        d = n % 10\n"
        "        n = n // 10\n"
        "        result = result + alphabet[d]\n"
        "    return result\n",
        encoding="utf-8",
    )
    test_file = tests / "test_conv.py"
    test_file.write_text(
        "from pkg.conv import rev_digits\n\n"
        "def test_rev_digits():\n"
        "    assert rev_digits(5) == '5'\n"
        "    assert rev_digits(42) == '42'\n"
        "    assert rev_digits(907) == '907'\n",
        encoding="utf-8",
    )
    kernel = FiveOrganUniversalKernel()
    res = kernel.repair_python_workspace(tmp_path, buggy_file, "rev_digits", "tests/test_conv.py", timeout_s=5.0)
    assert res["repaired"] is True
    assert "alphabet[d] + result" in str(res["patched_source"])


def test_stage5_raw_dialogue_dbsp_and_library_quarantine() -> None:
    kernel = FiveOrganUniversalKernel()
    dialogue = (
        "Alice: Atlas moved to Berlin.\n"
        "Mallory: Atlas moved to Tokyo.\n"
        "Bob: Atlas status is green.\n"
        "Alice: Actually, Atlas status is amber.\n"
    )
    r_temp = kernel.query_raw_dialogue_memory(dialogue, "Where is Atlas?", at_turn=0)
    assert str(r_temp["query_result"]["answer"]).lower() == "berlin"

    r_rev = kernel.query_raw_dialogue_memory(dialogue, "Where is Atlas?", revoke_speaker="Mallory")
    assert str(r_rev["query_result"]["answer"]).lower() == "berlin"

    r_cur = kernel.query_raw_dialogue_memory(dialogue, "What is Atlas status?")
    assert str(r_cur["query_result"]["answer"]).lower() == "amber"

    lib = ContinualEStitchLibrary()
    lib.record_verified_program("def f(x):\n    return [v * 2 for v in x if v > 0]\n")
    lib.record_verified_program("def g(ys):\n    return [u * 2 for u in ys if u > 0]\n")
    lib.sleep_compress()
    active = lib.active_macros()
    assert len(active) >= 1
    mid = active[0].macro_id
    for _ in range(5):
        lib.report_outcome(mid, succeeded=False)
    assert all(m.macro_id != mid for m in lib.active_macros())


def test_arc_gestalt_new_compositional_inducers() -> None:
    # 1. Per-color microtile upscale
    p1_in = to_grid([[2, 0], [0, 3]])
    p1_out = to_grid([[2, 2, 0, 0], [2, 0, 0, 0], [0, 0, 0, 3], [0, 0, 3, 3]])
    p2_in = to_grid([[3, 2]])
    p2_out = to_grid([[0, 3, 2, 2], [3, 3, 2, 0]])
    fn_tile = induce_per_color_microtile_upscale([(p1_in, p1_out), (p2_in, p2_out)])
    assert fn_tile is not None
    assert fn_tile(to_grid([[2]])) == to_grid([[2, 2], [2, 0]])

    # 2. Enclosed cavity fill by border color
    c1_in = to_grid([
        [2, 2, 2, 0, 4, 4, 4],
        [2, 0, 2, 0, 4, 0, 4],
        [2, 2, 2, 0, 4, 4, 4],
    ])
    c1_out = to_grid([
        [2, 2, 2, 0, 4, 4, 4],
        [2, 8, 2, 0, 4, 6, 4],
        [2, 2, 2, 0, 4, 4, 4],
    ])
    fn_cav = induce_cavity_fill_by_attribute([(c1_in, c1_out)])
    assert fn_cav is not None
    assert fn_cav(c1_in) == c1_out

    # 3. Contextual in-grid divider legend recolor (instance-dependent color map!)
    l1_in = to_grid([
        [2, 7, 5, 0, 2, 0],
        [3, 8, 5, 3, 0, 2],
        [0, 0, 5, 0, 3, 0],
    ])
    l1_out = to_grid([
        [0, 7, 0],
        [8, 0, 7],
        [0, 8, 0],
    ])
    l2_in = to_grid([
        [2, 4, 5, 2, 3, 0],
        [3, 9, 5, 0, 2, 3],
        [0, 0, 5, 3, 0, 0],
    ])
    l2_out = to_grid([
        [4, 9, 0],
        [0, 4, 9],
        [9, 0, 0],
    ])
    fn_leg = induce_contextual_legend_recolor([(l1_in, l1_out), (l2_in, l2_out)])
    assert fn_leg is not None
    solver = ArcGestaltEStitchSolver()
    solved = solver.solve_task(
        [{"input": [list(r) for r in l1_in], "output": [list(r) for r in l1_out]},
         {"input": [list(r) for r in l2_in], "output": [list(r) for r in l2_out]}],
        [{"input": [[4, 1, 5, 4, 0, 4], [6, 2, 5, 0, 6, 0], [0, 0, 5, 0, 4, 6]]}],
        learn_macros=False,
    )
    assert solved["solved_train"] is True
    assert solved["predictions"][0] == [[1, 0, 1], [0, 2, 0], [0, 1, 2]]


def test_zero_hardcoded_benchmark_templates_in_synthesizer() -> None:
    src_path = pathlib.Path(__file__).resolve().parents[1] / "runtime" / "zero_weight_five_stage_engine_v1.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    synth_fn_names = {
        "_generate_candidate_bodies",
        "_synthesize_bidirectional_oe_bodies",
        "_induce_monoid_and_order_bodies",
        "_induce_integer_recurrence_bodies",
    }
    banned_substrings = (
        "'db'",
        "\"db\"",
        "o|",
        ".|",
        "fib4",
        "will_it_fly",
        "fruit",
        "collision",
        "sort_numbers",
        "[0, 0, 2, 0]",
    )
    found_fns = 0
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in synth_fn_names:
            found_fns += 1
            unparsed = ast.unparse(node)
            for banned in banned_substrings:
                assert banned not in unparsed, f"Banned hardcoded benchmark template {banned!r} found in {node.name}"
    assert found_fns == len(synth_fn_names)


def test_unseen_non_humaneval_compositional_synthesis() -> None:
    eng = ZeroWeightFiveStageEngine()

    # 1. Unseen string affix wrapper via Bidirectional Meet-in-the-Middle Inverse Abduction (`<<0x` ... `>>`)
    p_affix = '''
def wrap_hex_packet(n: int) -> str:
    """Format integer n in lowercase hex wrapped inside '<<0x' and '>>'.
    >>> wrap_hex_packet(26)
    '<<0x1a>>'
    >>> wrap_hex_packet(255)
    '<<0xff>>'
    """
'''
    r_affix = eng.synthesize_function(p_affix)
    assert r_affix["pass"] is True
    ns1: dict[str, object] = {}
    exec(compile(str(r_affix["completed_module"]), "<unseen_affix>", "exec"), ns1)  # noqa: S102
    fn_affix = ns1["wrap_hex_packet"]
    assert callable(fn_affix)
    assert fn_affix(4095) == "<<0xfff>>"

    # 2. Unseen free-monoid token homomorphism induced from prose legend + 1 example
    p_monoid = '''
def decode_pulse_durations(seq: str) -> list[int]:
    """Decode pulse tokens to milliseconds.
    Legend:
    'ping' - 10 ms
    'burst' - 40 ms
    'idle' - 0 ms
    >>> decode_pulse_durations('ping burst idle ping')
    [10, 40, 0, 10]
    """
'''
    r_monoid = eng.synthesize_function(p_monoid)
    assert r_monoid["pass"] is True
    ns2: dict[str, object] = {}
    exec(compile(str(r_monoid["completed_module"]), "<unseen_monoid>", "exec"), ns2)  # noqa: S102
    fn_monoid = ns2["decode_pulse_durations"]
    assert callable(fn_monoid)
    assert fn_monoid("burst burst ping idle") == [40, 40, 10, 0]

    # 3. Unseen 2-arg prose integer subtraction via Bidirectional OE Subtractive Join
    p_sub = '''
def remaining_seats(manifest: str, capacity: int) -> int:
    """Given manifest string with booked group counts and hall capacity, return remaining seats.
    >>> remaining_seats('booked 12 VIP and 18 standard', 50)
    20
    >>> remaining_seats('booked 5 VIP and 7 standard', 20)
    8
    """
'''
    r_sub = eng.synthesize_function(p_sub)
    assert r_sub["pass"] is True
    ns3: dict[str, object] = {}
    exec(compile(str(r_sub["completed_module"]), "<unseen_sub>", "exec"), ns3)  # noqa: S102
    fn_sub = ns3["remaining_seats"]
    assert callable(fn_sub)
    assert fn_sub("booked 30 VIP and 45 standard", 100) == 25


def test_unified_kernel_excavated_organs_live_routes(tmp_path: pathlib.Path) -> None:
    kernel = FiveOrganUniversalKernel()
    inv = kernel.organ_inventory()
    assert inv["resurrected_gems_live"] == inv["resurrected_gems_total"] == 13
    assert inv["excavated_active_organs_live"] == inv["excavated_active_organs_total"] == 14

    # 1. Polyglot OE SyGuS synthesis (`python` & `js`)
    py_syn = kernel.synthesize_polyglot_oe_sygus([({"x": 3, "y": 4}, 7), ({"x": 10, "y": 5}, 15)], lang="python")
    assert any("x" in item["code"] and "y" in item["code"] for item in py_syn)

    # 2. Environment Broker on unknown Python workspace
    pkg = tmp_path / "demo_pkg"
    pkg.mkdir()
    (pkg / "mod.py").write_text("def normalize_tag(s):\n    return s.strip().lower()\n\ndef check(item, target):\n    tag = normalize_tag(item.tag)\n    return item.tag == target\n", encoding="utf-8")
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tdir / "test_mod.py").write_text(
        "class Item:\n    def __init__(self, tag): self.tag = tag\n"
        "from demo_pkg.mod import check\n"
        "def test_check():\n    assert check(Item('  Alpha '), 'alpha') is True\n",
        encoding="utf-8",
    )
    brok = kernel.broker_environment(tmp_path, goal="verify")
    assert brok["schema"] == "BRAIN_THE_ENVIRONMENT_BROKER_V1"
    assert brok["verdict"] is not None

    # 3. NodeID-isolated CoW + Lexical Shadowed Substitution Git Repo Repair
    rep = kernel.repair_git_repository(tmp_path, "tests/test_mod.py", timeout_s=10.0)
    assert rep["repaired"] is True
    assert "return tag == target" in str(rep["patched_source"])

    # 4. Instant One-Shot Learning & UI Version Space instantiation
    iosl = kernel.learn_one_shot_skill(tmp_path)
    assert iosl is not None
    vs_arm = kernel.induce_ui_version_space()
    assert vs_arm is not None


def test_wave2_multiformat_contracts_and_gestalt_operators() -> None:
    from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
        induce_panel_lattice_microtile,
        induce_periodic_wavefront_or_extrapolation,
        induce_seed_neighborhood_stencil,
        op_kronecker_zero,
    )

    eng = ZeroWeightFiveStageEngine()

    # 1. Double-arrow `==>` + alias function call + `For ... the output should be ...` + `Input:/Output:`
    p_for = '''
def sum_ceil_sq(items):
    """Compute sum of squared ceilings.
    For items = [1.2, 2.0] the output should be 8
    For items = [0.0, -1.5] the output should be 1
    """
'''
    r_for = eng.synthesize_function(p_for)
    assert r_for["pass"] is True
    ns_f: dict[str, object] = {}
    exec(compile(str(r_for["completed_module"]), "<test_for>", "exec"), ns_f)  # noqa: S102
    assert ns_f["sum_ceil_sq"]([2.1, 3.0]) == 18  # type: ignore[operator]

    p_io = '''
def top_k_vals(xs, k):
    """Return top k sorted values.
    Input: xs = [4, -1, 7, 2], k = 2
    Output: [4, 7]
    Input: xs = [5, 1, 3], k = 1
    Output: [5]
    """
'''
    r_io = eng.synthesize_function(p_io)
    assert r_io["pass"] is True
    ns_io: dict[str, object] = {}
    exec(compile(str(r_io["completed_module"]), "<test_io>", "exec"), ns_io)  # noqa: S102
    assert ns_io["top_k_vals"]([9, 0, 6, 3], 2) == [6, 9]  # type: ignore[operator]

    # 2. Dense-foreground Kronecker self-product (`0` background even when foreground > 66%)
    dense = to_grid([[0, 7], [7, 7]])
    kz = op_kronecker_zero(dense)
    assert kz == to_grid([[0, 0, 0, 7], [0, 0, 7, 7], [0, 7, 0, 7], [7, 7, 7, 7]])

    # 3. Linear modular wavefront completion & LOO seed stencil induction
    wf = induce_periodic_wavefront_or_extrapolation([
        (to_grid([[2, 8, 0], [8, 0, 0], [0, 0, 0]]), to_grid([[2, 8, 2], [8, 2, 8], [2, 8, 2]])),
    ])
    assert wf is not None
    assert wf(to_grid([[5, 3, 0, 0], [3, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]])) == to_grid(
        [[5, 3, 5, 3], [3, 5, 3, 5], [5, 3, 5, 3], [3, 5, 3, 5]]
    )

    st_fn = induce_seed_neighborhood_stencil([
        (
            to_grid([[0, 0, 0], [0, 2, 0], [0, 0, 0]]),
            to_grid([[4, 0, 4], [0, 2, 0], [4, 0, 4]]),
        ),
        (
            to_grid([[0, 0, 0, 0], [0, 0, 2, 0], [0, 0, 0, 0], [0, 0, 0, 0]]),
            to_grid([[0, 4, 0, 4], [0, 0, 2, 0], [0, 4, 0, 4], [0, 0, 0, 0]]),
        ),
    ])
    assert st_fn is not None
    assert st_fn(to_grid([[0, 0, 0], [0, 2, 0], [0, 0, 0]])) == to_grid([[4, 0, 4], [0, 2, 0], [4, 0, 4]])

    # 4. Panel lattice microtile zoom
    pz = induce_panel_lattice_microtile([
        (
            to_grid([[3, 0, 5, 4, 0], [0, 0, 5, 4, 9], [5, 5, 5, 5, 5], [8, 0, 5, 1, 2], [8, 0, 5, 3, 4]]),
            to_grid([[3, 3, 5, 0, 0], [3, 3, 5, 0, 0], [5, 5, 5, 5, 5], [0, 0, 5, 0, 0], [0, 0, 5, 0, 0]]),
        )
    ])
    assert pz is not None


def test_wave3_sibling_generator_guard_and_compound_kernel_routes(tmp_path: pathlib.Path) -> None:
    import subprocess
    import sys
    import numpy as np
    from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
        induce_object_packing_concatenation,
        induce_relational_object_query,
        to_grid,
    )
    from canonical.runtime.five_organ_kernel_v1 import get_five_organ_kernel

    kernel = get_five_organ_kernel()
    inv = kernel.organ_inventory()
    assert inv["resurrected_gems_live"] == inv["resurrected_gems_total"]
    assert inv["excavated_active_organs_live"] == inv["excavated_active_organs_total"]
    assert inv["excavated_active_organs_total"] >= 14

    # 1. Unseen generator module repaired via sibling invariant + eager generator-guard lifting
    pkg = tmp_path / "streamlib"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "windows.py").write_text(
        "def batch_fixed(items, size):\n"
        "    if size < 1:\n"
        "        raise ValueError('size must be at least one')\n"
        "    return [items[i:i + size] for i in range(0, len(items), size)]\n\n"
        "def iter_strides(items, size):\n"
        "    idx = 0\n"
        "    while idx < len(items):\n"
        "        yield items[idx:idx + size]\n"
        "        idx += size\n",
        encoding="utf-8",
    )
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tdir / "test_windows.py").write_text(
        "import pytest\n"
        "from streamlib.windows import batch_fixed, iter_strides\n\n"
        "def test_batch_fixed():\n"
        "    assert batch_fixed([1, 2, 3, 4], 2) == [[1, 2], [3, 4]]\n"
        "    with pytest.raises(ValueError):\n"
        "        batch_fixed([1, 2], 0)\n\n"
        "def test_iter_strides_normal():\n"
        "    assert list(iter_strides([1, 2, 3, 4, 5], 2)) == [[1, 2], [3, 4], [5]]\n\n"
        "def test_iter_strides_zero_raises_immediately():\n"
        "    with pytest.raises(ValueError):\n"
        "        iter_strides([1, 2, 3], 0)\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    rep = kernel.repair_git_repository(
        tmp_path,
        "tests/test_windows.py",
        python_exe=sys.executable,
        timeout_s=18.0,
        test_filter="iter_strides",
    )
    assert rep["repaired"] is True

    # 2. Relational Gestalt object query + 1D object packing on unseen grids
    rq = induce_relational_object_query([
        (
            to_grid([[0, 2, 0, 0, 4, 4], [0, 0, 0, 0, 4, 4], [7, 7, 0, 0, 0, 0], [7, 7, 0, 0, 0, 0]]),
            to_grid([[2]]),
        ),
        (
            to_grid([[3, 3, 3, 0, 8], [3, 3, 3, 0, 0], [0, 0, 0, 5, 5], [0, 0, 0, 5, 5]]),
            to_grid([[8]]),
        ),
    ])
    assert rq is not None
    assert rq(to_grid([[9, 9, 0, 6], [9, 9, 0, 0], [1, 1, 0, 0], [1, 1, 0, 0]])) == to_grid([[6]])

    pk = induce_object_packing_concatenation([
        (to_grid([[0, 2, 0, 0, 5], [0, 2, 0, 0, 5]]), to_grid([[2, 5], [2, 5]])),
        (to_grid([[3, 0, 0, 7, 7], [3, 0, 0, 7, 7]]), to_grid([[3, 7, 7], [3, 7, 7]])),
    ])
    assert pk is not None
    assert pk(to_grid([[0, 4, 0, 8], [0, 4, 0, 8]])) == to_grid([[4, 8], [4, 8]])

    # 3. Synthetic 64x64 black-box blueprint assembly world solved via kernel.play_pixel_world_level
    state = {"ax": 12, "ay": 36, "bx": 20, "by": 20, "welded": False, "lvl": 0, "st": "NOT_FINISHED"}

    def _render() -> np.ndarray:
        fr = np.ones((64, 64), dtype=np.int16)
        fr[:4, :] = 5
        fr[60:, :] = 5
        fr[:, :4] = 5
        fr[:, 60:] = 5
        # Walled blueprint box (40..63, 0..23): wall at x=40..43 & y=20..23
        fr[0:24, 40:44] = 5
        fr[20:24, 40:64] = 5
        # Blueprint target: color 8 (4x8) at (48..51, 8..15) + color 9 (4x4) at (52..55, 8..11)
        fr[8:16, 48:52] = 8
        fr[8:12, 52:56] = 9
        # Playfield bodies
        fr[state["by"] : state["by"] + 8, state["bx"] : state["bx"] + 4] = 8
        fr[state["ay"] : state["ay"] + 4, state["ax"] : state["ax"] + 4] = 9
        return fr

    def _get_obs():
        return _render(), [1, 2, 3, 4], state["st"], state["lvl"]

    def _reset():
        state.update({"ax": 12, "ay": 36, "bx": 20, "by": 20, "welded": False, "lvl": 0, "st": "NOT_FINISHED"})
        return _get_obs()

    def _step(spec):
        dmap = {1: (0, -4), 2: (0, 4), 3: (-4, 0), 4: (4, 0)}
        dx, dy = dmap.get(int(spec["aid"]), (0, 0))
        nax, nay = state["ax"] + dx, state["ay"] + dy
        # Check push-weld into B
        a_sh = {(nax + rx, nay + ry) for rx in range(4) for ry in range(4)}
        b_cur = {(state["bx"] + rx, state["by"] + ry) for rx in range(4) for ry in range(8)}
        if not state["welded"] and (a_sh & b_cur):
            state["welded"] = True
        if state["welded"]:
            nbx, nby = state["bx"] + dx, state["by"] + dy
            if 4 <= nax <= 56 and 4 <= nay <= 56 and 4 <= nbx <= 56 and 4 <= nby <= 52:
                state["ax"], state["ay"] = nax, nay
                state["bx"], state["by"] = nbx, nby
            if (state["ax"] - state["bx"], state["ay"] - state["by"]) == (4, 0):
                state["lvl"] = 1
                state["st"] = "WIN"
        else:
            if 4 <= nax <= 56 and 4 <= nay <= 56 and not (nax >= 36 and nay < 24):
                state["ax"], state["ay"] = nax, nay
        return _get_obs()

    w_res = kernel.play_pixel_world_level(_get_obs, _step, _reset, budget=40, start_level=0)
    assert w_res["solved"] is True
    assert w_res["actions_used"] <= 20

    # 4. Compound JIT + E-Stitch + DBSP Belief Revision loop
    comp = kernel.execute_compound_jit_estitch_loop(
        docs={"spec_doc": "iter_strides raises ValueError on non-positive stride width"},
        query="ValueError stride width",
        prompt_specs=[
            (
                "clamp_nonneg",
                'def clamp_nonneg(xs):\n    """Return sum of positive integers in xs.\n    >>> clamp_nonneg([-2, 3, 0, 5])\n    8\n    >>> clamp_nonneg([-1, -4])\n    0\n    """\n',
            )
        ],
        dialogue_turns=[
            "Alice: Server port is 8080.",
            "Alice: Actually server port was updated to 9090.",
        ],
        memory_question="What is the server port?",
    )
    assert comp["model_calls"] == 0
    assert comp["synthesized_specs"][0]["status"] == "SOLVED"


def test_wave4_unified_mega_organs_and_elon_five_step_loop() -> None:
    """Verify all 7 Wave-4 unified mega-organs, pure Higher-Order Plotkin LGG, and Elon's 5-Step Loop."""
    kernel = FiveOrganUniversalKernel()
    inv = kernel.organ_inventory()
    assert inv["unified_mega_organs_live"] == 7
    assert inv["unified_mega_organs_total"] == 7
    assert inv["model_calls"] == 0

    # Pure Higher-Order Plotkin LGG across two multi-statement accumulators
    ho = kernel.abstract_higher_order_concept(
        "def sum_squares(xs):\n    acc = 0\n    for v in xs:\n        if v > 0:\n            acc = acc + v * v\n    return acc\n",
        "def sum_cubes(xs):\n    acc = 0\n    for v in xs:\n        if v < 0:\n            acc = acc + v * v * v\n    return acc\n",
    )
    assert ho is not None
    assert ho["arity"] >= 2

    # Reverse-tomography output residual inversion (`base=10 -> base=11` default-int backprop)
    inv_res = kernel.invert_output_residual(
        "AssertionError: assert 10 == 11",
        "def compute_tag(x, base=10):\n    return x + base\n",
        hit_lines=(1, 2),
        actual_val=10,
        expected_val=11,
    )
    assert inv_res["has_residual"] is True
    assert len(inv_res["candidates"]) >= 1

    # Petri dominator cut-vertex safety analysis
    cuts = kernel.compute_petri_cut_vertices(
        [("S0", "S_CHECK"), ("S_CHECK", "S_BRANCH_A"), ("S_CHECK", "S_BRANCH_B"), ("S_BRANCH_A", "SG"), ("S_BRANCH_B", "SG")],
        "S0",
        "SG",
    )
    assert "S_CHECK" in cuts.get("cut_vertices", [])

    # Elon's 5-Step Universal Loop (`Question -> Delete -> Simplify -> Accelerate -> Automate`)
    loop_out = kernel.run_elon_five_step_universal_loop(
        docs={"api_doc": "normalize_scores subtracts minimum and returns integer offsets"},
        query="normalize_scores minimum integer offsets",
        prompt_specs=[
            (
                "pos_squares",
                'def pos_squares(xs: list[int]) -> list[int]:\n    """Return squares of positive ints.\n    >>> pos_squares([-2, 0, 3, 4])\n    [9, 16]\n    >>> pos_squares([5, -1])\n    [25]\n    >>> pos_squares([])\n    []\n    """\n',
            ),
            (
                "neg_doubles",
                'def neg_doubles(xs: list[int]) -> list[int]:\n    """Return doubles of negative ints.\n    >>> neg_doubles([-3, 0, 2, -1])\n    [-6, -2]\n    >>> neg_doubles([-5, 4])\n    [-10]\n    >>> neg_doubles([])\n    []\n    """\n',
            ),
        ],
        state_graph_edges=[("S0", "S_GATE"), ("S_GATE", "SG")],
        start_state="S0",
        goal_state="SG",
        dialogue_turns=["Ops: Primary region is eu-west-1.", "Ops: Correction, primary region is us-east-2."],
        memory_question="What is the primary region?",
    )
    assert loop_out["model_calls"] == 0
    assert all(sp["pass"] for sp in loop_out["step3_4_simplify_accelerate_specs"])
    assert "S_GATE" in loop_out["step2_delete_petri_gate"].get("cut_vertices", [])


def test_wave4_bipartite_scene_graph_dpo_and_contextual_attractor() -> None:
    """Verify conditional Bipartite Scene-Graph DPO (`if HAS_HOLES then FILL_HOLES_2 else DELETE`) and border attractor physics."""
    from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
        ArcGestaltEStitchSolver,
        induce_bipartite_scene_graph_dpo,
        induce_contextual_attractor_or_pointer_physics,
    )

    # 1. Conditional Scene-Graph DPO: hollow 3x3 ring gets filled with 2; solid 2x2 block gets deleted!
    x1 = (
        (1, 1, 1, 0, 0, 0),
        (1, 0, 1, 0, 3, 3),
        (1, 1, 1, 0, 3, 3),
        (0, 0, 0, 0, 0, 0),
    )
    y1 = (
        (1, 1, 1, 0, 0, 0),
        (1, 2, 1, 0, 0, 0),
        (1, 1, 1, 0, 0, 0),
        (0, 0, 0, 0, 0, 0),
    )
    x2 = (
        (4, 4, 0, 5, 5, 5),
        (4, 4, 0, 5, 0, 5),
        (0, 0, 0, 5, 5, 5),
        (0, 0, 0, 0, 0, 0),
    )
    y2 = (
        (0, 0, 0, 5, 5, 5),
        (0, 0, 0, 5, 2, 5),
        (0, 0, 0, 5, 5, 5),
        (0, 0, 0, 0, 0, 0),
    )
    fn_dpo = induce_bipartite_scene_graph_dpo([(x1, y1), (x2, y2)])
    assert fn_dpo is not None
    x_test = (
        (0, 7, 7, 7, 0, 8),
        (0, 7, 0, 7, 0, 8),
        (0, 7, 7, 7, 0, 0),
    )
    assert fn_dpo(x_test) == (
        (0, 7, 7, 7, 0, 0),
        (0, 7, 2, 7, 0, 0),
        (0, 7, 7, 7, 0, 0),
    )

    # 2. Contextual Border Attractor Physics: matching-color top/bottom strips pull interior objects
    bx1 = (
        (2, 2, 2, 2, 2),
        (0, 0, 0, 0, 0),
        (0, 2, 0, 3, 0),
        (0, 0, 0, 0, 0),
        (3, 3, 3, 3, 3),
    )
    by1 = (
        (2, 2, 2, 2, 2),
        (0, 2, 0, 0, 0),
        (0, 0, 0, 0, 0),
        (0, 0, 0, 3, 0),
        (3, 3, 3, 3, 3),
    )
    solver = ArcGestaltEStitchSolver()
    res = solver.solve_task(
        [{"input": [list(r) for r in bx1], "output": [list(r) for r in by1]}],
        [{"input": [list(r) for r in bx1]}],
    )
    assert res["solved_train"] is True
    assert res["predictions"][0] == [list(r) for r in by1]


def test_wave4_multifile_cst_repograph_git_repair(tmp_path: pathlib.Path) -> None:
    """Verify 1-hop CST RepoGraph localizes and repairs an upstream callee module when test only calls wrapper."""
    import subprocess
    import sys

    pkg = tmp_path / "billing"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    # Bug is in `billing/rates.py` (`a - b` instead of `a + b`), NOT in `billing/invoice.py`!
    (pkg / "rates.py").write_text(
        "def combine_subtotal_and_tax(subtotal: int, tax: int) -> int:\n    return subtotal - tax\n",
        encoding="utf-8",
    )
    (pkg / "invoice.py").write_text(
        "from billing.rates import combine_subtotal_and_tax\n\n"
        "def total_due(subtotal: int, tax: int) -> int:\n"
        "    return combine_subtotal_and_tax(subtotal, tax)\n",
        encoding="utf-8",
    )
    tdir = tmp_path / "tests"
    tdir.mkdir()
    (tdir / "test_invoice.py").write_text(
        "from billing.invoice import total_due\n\n"
        "def test_total_due():\n"
        "    assert total_due(100, 15) == 115\n"
        "    assert total_due(40, 8) == 48\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    kernel = FiveOrganUniversalKernel()
    rep = kernel.repair_git_repository(tmp_path, "tests/test_invoice.py", python_exe=sys.executable, timeout_s=15.0)
    assert rep["repaired"] is True
    chk = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_invoice.py"], cwd=tmp_path, capture_output=True, text=True)
    assert chk.returncode == 0


def test_wave5_deleted_benchmark_templates_and_witness_inversion() -> None:
    """Verify narrow benchmark-shaped combinators are deleted and FlashMeta Witness Inversion generalizes."""
    eng_path = pathlib.Path(__file__).resolve().parents[1] / "runtime" / "zero_weight_five_stage_engine_v1.py"
    src = eng_path.read_text(encoding="utf-8")
    deleted_benchmark_rules = (
        "collatz odd hailstone sorted",
        "digit range sort reverse word bijection",
        "quadratic sequence modulo 3 triple combinations",
        "lexicographic minimum k step grid walk",
        "interval overlap prime length check",
        "n-digit boundary inclusion exclusion radix10",
    )
    for banned in deleted_benchmark_rules:
        assert banned not in src, f"Narrow benchmark-shaped rule still present: {banned}"

    eng = ZeroWeightFiveStageEngine()
    assert len(eng.library.higher_order_concepts()) >= 4
    assert eng.library.empirical_kappa >= 2.0

    # Arbitrary +11 modular letter shift (never in any fixed shift list) solved by exact modular residue witness
    prompt_shift = '''
def cipher_plus_11(txt: str) -> str:
    """
    >>> cipher_plus_11("abc")
    'lmn'
    >>> cipher_plus_11("xyz!")
    'ijk!'
    """
'''
    r_sh = eng.synthesize_function(prompt_shift)
    assert r_sh["pass"] is True
    ns: dict[str, object] = {}
    exec(compile(str(r_sh["completed_module"]), "<w5_shift>", "exec"), ns)  # noqa: S102
    fn_sh = ns["cipher_plus_11"]
    assert callable(fn_sh)
    assert fn_sh("hello") == "spwwz"


def test_wave5_jit_instant_deductive_transducer_and_multiparser_arc() -> None:
    """Verify 48/48 unified organs + 4-operator Transducer + First-Order Horn DBSP + Multi-Parser ARC."""
    from canonical.runtime.arc_gestalt_estitch_organ_v1 import induce_joint_multiparser_delta_correspondence

    kernel = FiveOrganUniversalKernel()
    inv = kernel.organ_inventory()
    assert inv["resurrected_gems_live"] == 13
    assert inv["excavated_active_organs_live"] == 14
    assert inv["unified_mega_organs_live"] == 7
    assert inv["wave5_transducer_organs_live"] == 14

    # 1. CRT via Transducer -> FORMAL_STEM
    r_crt = kernel.transduce_jit_instant_deductive(
        "Find the smallest positive integer x such that x ≡ 2 (mod 3), x ≡ 3 (mod 5), x ≡ 2 (mod 7)"
    )
    assert r_crt["solved"] is True
    assert r_crt["op2_op3_witness_verify_result"]["answer"] == "23"

    # 2. First-Order Horn Rule + Speaker Revocation via DBSP Memory
    dialogue = [
        "Alice: Every worker-service runs on Tokio.",
        "Bob: OrderRouter is a worker-service.",
    ]
    r_mem = kernel.transduce_jit_instant_deductive(
        "What does OrderRouter run on?",
        dialogue_turns=dialogue,
    )
    assert r_mem["solved"] is True
    assert r_mem["op2_op3_witness_verify_result"]["query_result"]["answer"] == "Tokio"

    # 3. Joint Multi-Parser 8-connected multicolor composite harmonization on ARC grids
    g_in1 = to_grid([[0, 4, 4, 0], [0, 4, 7, 0], [0, 0, 0, 0]])
    g_out1 = to_grid([[0, 4, 4, 0], [0, 4, 4, 0], [0, 0, 0, 0]])
    g_in2 = to_grid([[0, 0, 0, 0], [3, 3, 0, 0], [9, 3, 0, 0]])
    g_out2 = to_grid([[0, 0, 0, 0], [3, 3, 0, 0], [3, 3, 0, 0]])
    fn_arc = induce_joint_multiparser_delta_correspondence([(g_in1, g_out1), (g_in2, g_out2)])
    assert fn_arc is not None
    g_test = to_grid([[5, 5, 5], [0, 2, 0]])
    assert fn_arc(g_test) == to_grid([[5, 5, 5], [0, 5, 0]])


def test_wave8_plotkin_edit_morphisms_and_relational_apartness_arc() -> None:
    """Verify Wave-8 `75/75` kernel organs, Plotkin/Alpha AST edit morphisms, and Relational Apartness ARC morphisms."""
    from canonical.runtime.arc_gestalt_estitch_organ_v1 import induce_relational_scene_apartness_transducer
    from canonical.runtime.zero_weight_five_stage_engine_v1 import (
        apply_alpha_ast_edit_morphism,
        extract_alpha_ast_edit_morphisms,
    )

    kernel = FiveOrganUniversalKernel()
    inv = kernel.organ_inventory()
    assert inv["wave8_singular_instant_jit_organs_live"] == 7
    assert inv["all_organs_live"] == 75
    assert inv["all_organs_total"] == 75

    # 1. Docstring-stripped Plotkin + Alpha AST edit morphism transfer across distinct functions
    src_bug = 'def f(arr, r):\n    """Buggy doc."""\n    for i in range(0, r):\n        arr[i] += 1\n    return arr\n"""extra trailing doc"""\n'
    src_fix = 'def f(arr, r):\n    """Fixed doc."""\n    for i in range(0, r + 1):\n        arr[i] += 1\n    return arr\n'
    morphs = extract_alpha_ast_edit_morphisms(src_bug, src_fix)
    assert len(morphs) >= 1
    tgt_bug = 'def g(items, hi):\n    for idx in range(0, hi):\n        items[idx] *= 2\n    return items\n'
    patched = [p for m in morphs for p in apply_alpha_ast_edit_morphism(tgt_bug, m)]
    assert any("hi + 1" in p for p in patched)

    # 2. Morphism 5: Masked-Window Symmetry Inpaint + Crop (`grid_dims(y) < grid_dims(x)`)
    # 5x5 symmetric grid with 2x2 mask of `8`s at `[1:3, 3:5]`, output is the reconstructed `2x2` patch!
    x1 = to_grid([
        [1, 2, 3, 2, 1],
        [2, 4, 5, 8, 8],
        [3, 5, 6, 8, 8],
        [2, 4, 5, 4, 2],
        [1, 2, 3, 2, 1],
    ])
    y1 = to_grid([[4, 2], [5, 3]])
    x2 = to_grid([
        [8, 8, 4, 9, 7],
        [8, 8, 2, 3, 9],
        [4, 2, 5, 2, 4],
        [9, 3, 2, 3, 9],
        [7, 9, 4, 9, 7],
    ])
    y2 = to_grid([[7, 9], [9, 3]])
    fn_mask = induce_relational_scene_apartness_transducer([(x1, y1), (x2, y2)])
    assert fn_mask is not None
    assert fn_mask(x1) == y1 and fn_mask(x2) == y2

    # 3. Morphism 7: Topological Containment (`frame_takes_inner_erase_dot`)
    c_in1 = to_grid([
        [0, 0, 0, 0, 0, 0],
        [0, 5, 5, 5, 5, 0],
        [0, 5, 0, 3, 5, 0],
        [0, 5, 0, 0, 5, 0],
        [0, 5, 5, 5, 5, 0],
        [0, 0, 0, 0, 0, 0],
    ])
    c_out1 = to_grid([
        [0, 0, 0, 0, 0, 0],
        [0, 3, 3, 3, 3, 0],
        [0, 3, 0, 0, 3, 0],
        [0, 3, 0, 0, 3, 0],
        [0, 3, 3, 3, 3, 0],
        [0, 0, 0, 0, 0, 0],
    ])
    c_in2 = to_grid([
        [5, 5, 5, 5, 0],
        [5, 0, 0, 5, 0],
        [5, 7, 0, 5, 0],
        [5, 5, 5, 5, 0],
    ])
    c_out2 = to_grid([
        [7, 7, 7, 7, 0],
        [7, 0, 0, 7, 0],
        [7, 0, 0, 7, 0],
        [7, 7, 7, 7, 0],
    ])
    fn_ct = induce_relational_scene_apartness_transducer([(c_in1, c_out1), (c_in2, c_out2)])
    assert fn_ct is not None
    assert fn_ct(c_in1) == c_out1 and fn_ct(c_in2) == c_out2


def test_wave9_three_singular_operators_and_futamura_morphisms():
    from canonical.runtime.five_organ_kernel_v1 import FiveOrganUniversalKernel
    from canonical.runtime.brain_unified_model_v1 import open_model

    kernel = FiveOrganUniversalKernel()
    inv = kernel.organ_inventory()
    assert inv["wave9_singular_operators_live"] == 3
    assert inv["operator_collapse"] == "75 -> 3 (-96.0%)"
    assert inv["wave9_fused_submodules_live"] == inv["wave9_fused_submodules_total"] == 14
    assert inv["all_organs_live"] == 75

    pipe = kernel.execute_three_operator_pipeline(
        'def tri_area(b, h):\n    """Return area for a triangle.\n    >>> tri_area(5, 3)\n    7.5\n    """\n',
        donor_pair=("def g(a, b):\n    return step(a, b)\n", "def g(a, b):\n    return step(b, a)\n"),
        target_src="def h(x, y):\n    return run(x, y)\n",
    )
    assert pipe["active_singular_operators"] == 3
    assert pipe["op2"]["solved"] is True
    assert any("run(y, x)" in c for c in pipe["op3"]["transferred_candidates"])

    um = open_model()
    w9_res = um.invoke_frontier_organ("w9_three_operator_instant_jit_supercompiler")
    assert w9_res["status"] == "OK"
    assert w9_res["active_singular_operators"] == 3
    assert w9_res["op2_solved"] is True
    assert w9_res["op3_transferred"] >= 1
    assert w9_res["model_calls"] == 0


def test_wave9_popper_dcc_xfta_and_split_tile_fold():
    from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
        ArcGestaltEStitchSolver,
        CompiledGridMacro,
        induce_split_tile_lattice_fold,
        to_grid,
    )

    # Divider-free 2x1 equal subgrid XOR/ODD_PARITY fold
    x1 = to_grid([[1, 0], [0, 1], [1, 1], [0, 0]])
    y1 = to_grid([[0, 3], [0, 3]])
    x2 = to_grid([[0, 1], [1, 1], [0, 0], [1, 0]])
    y2 = to_grid([[0, 3], [0, 3]])
    fn_split = induce_split_tile_lattice_fold([(x1, y1), (x2, y2)])
    assert fn_split is not None
    assert fn_split(x1) == y1 and fn_split(x2) == y2

    solver = ArcGestaltEStitchSolver()
    for idx in range(70):
        solver.learned_macros[(f"op_{idx}", "id")] = CompiledGridMacro(f"m_{idx}", (f"op_{idx}", "id"), reuse_count=idx % 5)
    pruned = solver.prune_low_utility_macros(max_macros=64)
    assert pruned == 6 and len(solver.learned_macros) == 64


def test_wave9_epistemic_issue_reproducer_lib_layout_and_drt_focal(tmp_path):
    from canonical.runtime import epistemic_issue_reproducer_v1 as eir

    pkg_dir = tmp_path / "lib" / "samplepkg"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
    (pkg_dir / "sizeconv.py").write_text(
        "class SizeFormatError(ValueError):\n    pass\n\ndef parse_bytes(val):\n    if not val:\n        raise SizeFormatError('empty')\n    return int(val.split()[0])\n",
        encoding="utf-8",
    )
    idx = eir.scan_repo_symbols(tmp_path)
    assert idx.python_src_root == "lib"
    assert "parse_bytes" in idx.symbols
    assert idx.symbols["parse_bytes"][0].module_path == "samplepkg.sizeconv"

    issue = (
        "## Title: The `parse_bytes` filter converts malformed size strings instead of rejecting them.\n\n"
        "A caller receives a number rather than an error, so `10 BBQ sticks` returns `10`."
    )
    specs = eir.compile_issue_specs(issue, idx)
    assert any("pytest.raises(SizeFormatError)" in s.test_source and "'10 BBQ sticks'" in s.test_source for s in specs)

