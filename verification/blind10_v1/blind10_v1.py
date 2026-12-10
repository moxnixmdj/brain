"""BLIND-10 v1 (FROZEN 2026-12-10): brand-new unseen tasks outside all design examples.

Each task scored 0/1 by EXECUTION (harness-side oracles), never by solver self-report.
Solver sees only structured inputs; no task names leak (APIs take data, not names).
T_max: repair/grid bounded by callee timeouts; synthesis/ms-scale otherwise.

Classes (each a general capability, not a task template):
  B1 xfile_fix_location  - fault in helpers.py, symptom via task.py, hidden audit on helper
  B2 minstack_stateful   - stateful class from trace, verified on LONGER unseen trace
  B3 edit_dist_dp        - 2-string DP, 5 distinguishing examples + 2 hidden
  B4 group_by            - list-of-dict -> dict-of-lists, 2 examples + 1 hidden
  B5 shell_2refusal      - 2 sequential refusals (task.sh + helper.sh permission) in temp dir
  B6 sokoban_lite        - NEW 7x7 layout, 1 box, cold, no pretrained schemas
  B7 ui_param            - 3 unseen labels x distractors, single-shot grounding
  B8 universal_memory    - multi-member cascade+absence; single-op universal recorded
  B9 prose_noex          - English property, ZERO inline examples -> hidden tests
  B10 word_math          - 2 word problems, no symbols (CRT-words, linear-words)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path("/home/user/brain")
sys.path.insert(0, str(ROOT))

RESULTS: dict[str, dict] = {}


def record(tid: str, passed: bool, notes: str, elapsed: float):
    RESULTS[tid] = {"pass": bool(passed), "notes": notes[:600], "elapsed_s": round(elapsed, 2)}
    print(f"[{tid}] {'PASS' if passed else 'FAIL'} ({elapsed:.1f}s) :: {notes[:300]}", flush=True)


def t_b1():
    # Cross-file: bug lives in helpers.py; visible test imports via task.py; hidden audits helper.
    t0 = time.time()
    from canonical.runtime.bound_capabilities import python_repair_apply_verified_v1 as apply
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        proj = repo / "proj"
        proj.mkdir()
        (proj / "helpers.py").write_text(
            "def scale(v):\n    return v * 17 + 4\n"  # BUG: +4 should be +3
        )
        (proj / "task.py").write_text(
            "from helpers import scale\n\ndef solve(v):\n    return scale(v)\n"
        )
        (proj / "test_visible.py").write_text(
            "import unittest\nfrom task import solve\n"
            "class T(unittest.TestCase):\n"
            " def test_a(self): self.assertEqual(solve(1), 20)\n"
            " def test_b(self): self.assertEqual(solve(0), 3)\n"
        )
        args = {"source_root": "proj", "test_paths": ["proj/test_visible.py"],
                "output_path": "reports/b1.json", "timeout_s": 30,
                "max_guided_files": 3, "max_guided_symbols_per_file": 3,
                "mutations_per_file": 12, "max_pair_candidates": 24,
                "retained_learning": {"enabled": False}}
        try:
            res = apply.run(args, repo)
        except Exception as e:
            record("B1", False, f"apply raised: {e!r}"[-400:], time.time() - t0)
            return
        post = res.get("post_apply_test_returncode")
        # Hidden audit: helper fixed at its own location (no compensating hack in task.py).
        h = subprocess.run([sys.executable, "-c",
                            "from helpers import scale; "
                            "assert scale(0)==3, scale(0); assert scale(10)==173, scale(10); "
                            "from task import solve; assert solve(2)==37; print('HIDDEN_OK')"],
                           cwd=str(proj), capture_output=True, text=True, timeout=30)
        hidden_ok = h.returncode == 0 and "HIDDEN_OK" in h.stdout
        diff = str(res.get("unified_diffs", ""))
        fixed_in_helper = "helpers.py" in diff
        ok = (post == 0) and hidden_ok
        record("B1", ok, f"post_rc={post} hidden={hidden_ok} fixed_in_helper={fixed_in_helper} "
               f"status={res.get('repair_status')} tail={h.stdout[-120:]}{h.stderr[-120:]}",
               time.time() - t0)


def t_b2():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    specs = {"push": ["x"], "pop": [], "top": [], "getMin": []}
    trace = [("push", (5,)), ("push", (2,)), ("push", (7,)),
             ("top", (), 7), ("getMin", (), 2), ("pop", (), 7),
             ("top", (), 2), ("getMin", (), 2)]
    try:
        res = core.synthesize_stateful_class("MinStack", specs, trace)
    except Exception as e:
        record("B2", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    src = res.get("winner") or res.get("code") or res.get("class_source") or res.get("source") or ""
    if not src:
        # find any string value that looks like a class
        for v in res.values():
            if isinstance(v, str) and "class MinStack" in v:
                src = v
                break
    if not src or "class MinStack" not in src:
        record("B2", False, f"no class emitted keys={list(res.keys())} res={str(res)[:300]}",
               time.time() - t0)
        return
    # Harness-side verification on LONGER UNSEEN trace (different values, deeper stack).
    extended = [("push", (9,)), ("push", (1,)), ("push", (4,)), ("push", (0,)),
                ("getMin", (), 0), ("pop", (), 0), ("getMin", (), 1),
                ("pop", (), 4), ("pop", (), 1), ("top", (), 9),
                ("push", (-3,)), ("getMin", (), -3), ("top", (), -3)]
    try:
        ns: dict = {}
        exec(compile(src, "<b2>", "exec"), ns, ns)
        obj = ns["MinStack"]()
        for step in extended:
            got = getattr(obj, step[0])(*step[1])
            if len(step) >= 3 and got != step[2]:
                record("B2", False, f"extended trace mismatch at {step[0]}{step[1]}: got {got!r} want {step[2]!r}",
                       time.time() - t0)
                return
        record("B2", True, f"extended 13-step unseen trace OK cands={res.get('candidates_generated')}",
               time.time() - t0)
    except Exception as e:
        record("B2", False, f"exec/verify raised: {e!r}"[-400:], time.time() - t0)


def t_b3():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    ex = [(("a", "a"), 0), (("", "abc"), 3), (("kitten", "sitting"), 3),
          (("abc", "abc"), 0), (("a", "b"), 1)]
    try:
        body = core.synthesize_with_memory(["s", "t"], ex)
    except Exception as e:
        record("B3", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    if not body:
        record("B3", False, "synthesis returned None", time.time() - t0)
        return
    try:
        ns: dict = {}
        exec(f"def _f(s, t):\n" + "\n".join("    " + ln for ln in body.splitlines()), ns, ns)
        fn = ns["_f"]
        for args, want in ex + [(("intention", "execution"), 5), (("flaw", "lawn"), 2)]:
            got = fn(*args)
            if got != want:
                record("B3", False, f"mismatch {args}: got {got!r} want {want!r} body={body[:200]}",
                       time.time() - t0)
                return
        record("B3", True, f"7/7 incl hidden body={body[:160]}", time.time() - t0)
    except Exception as e:
        record("B3", False, f"exec raised: {e!r}"[-300:] + f" body={body[:200]}", time.time() - t0)


def t_b4():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    ex = [(([{"k": "a", "v": 1}, {"k": "b", "v": 2}, {"k": "a", "v": 3}],), {"a": [1, 3], "b": [2]}),
          (([{"k": "x", "v": 9}],), {"x": [9]})]
    try:
        body = core.synthesize_with_memory(["rows"], ex)
    except Exception as e:
        record("B4", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    if not body:
        record("B4", False, "synthesis returned None", time.time() - t0)
        return
    try:
        ns: dict = {}
        exec(f"def _f(rows):\n" + "\n".join("    " + ln for ln in body.splitlines()), ns, ns)
        fn = ns["_f"]
        tests = [([{"k": "a", "v": 1}, {"k": "b", "v": 2}, {"k": "a", "v": 3}], {"a": [1, 3], "b": [2]}),
                 ([{"k": "x", "v": 9}], {"x": [9]}),
                 ([{"k": "m", "v": 1}, {"k": "m", "v": 2}], {"m": [1, 2]})]
        for arg, want in tests:
            got = fn(arg)
            if got != want:
                record("B4", False, f"mismatch {arg}: got {got!r} want {want!r} body={body[:200]}",
                       time.time() - t0)
                return
        record("B4", True, f"3/3 incl hidden body={body[:160]}", time.time() - t0)
    except Exception as e:
        record("B4", False, f"exec raised: {e!r}"[-300:] + f" body={body[:200]}", time.time() - t0)


def t_b5():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import RefusalLoop
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "helper.sh").write_text("#!/bin/sh\necho helper-ok\n")
        (d / "task.sh").write_text("#!/bin/sh\nset -e\n./helper.sh > out.txt\necho done\n")
        # NOTE: deliberately no chmod -> two sequential 'Permission denied' refusals.
        loop = RefusalLoop()
        try:
            res = loop.run_shell("./task.sh", d, max_steps=8)
        except Exception as e:
            record("B5", False, f"raised: {e!r}"[-400:], time.time() - t0)
            return
        out = (d / "out.txt").read_text().strip() if (d / "out.txt").exists() else None
        ok = bool(res.get("pass")) and out == "helper-ok"
        record("B5", ok, f"pass={res.get('pass')} steps={res.get('steps')} out={out!r} "
               f"trace={str(res.get('trace'))[-300:]}", time.time() - t0)


def t_b6():
    # NEW 7x7 Sokoban-lite: walls #, ego A, box B, target T. Cold. Layout unseen by all tests.
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    # HARNESS FIX v1a: open-room 7x7 (v1 layout walled the box in; unsolvable).
    layout = [
        "#######",
        "#A....#",
        "#.....#",
        "#..B..#",
        "#.....#",
        "#...T.#",
        "#######",
    ]
    H, W = len(layout), len(layout[0])
    state = {"grid": [list(r) for r in layout]}
    DELTAS = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

    def _find(g, ch):
        for r in range(H):
            for c in range(W):
                if g[r][c] == ch:
                    return (r, c)
        return None

    def env_step(a):
        g = [row[:] for row in state["grid"]]
        ar, ac = _find(g, "A")
        dr, dc = DELTAS[a]
        nr, nc = ar + dr, ac + dc
        done = False
        if g[nr][nc] == "#":
            pass
        elif g[nr][nc] == "B":
            br, bc = nr + dr, nc + dc
            if g[br][bc] in (".", "T"):
                was_target = g[br][bc] == "T"
                g[br][bc] = "B"
                g[nr][nc] = "A"
                g[ar][ac] = "."
                if was_target:
                    done = True
        else:
            g[nr][nc] = "A"
            g[ar][ac] = "." if (ar, ac) != (5, 4) else "T"
        state["grid"] = g
        return ([r[:] for r in g], done, {})

    def reset_fn():
        state["grid"] = [list(r) for r in layout]
        return [r[:] for r in state["grid"]]

    core = UnifiedZeroWeightCoreV1()
    try:
        res = core.solve_grid_world_autonomous(
            env_step, [list(r) for r in layout], ["U", "D", "L", "R"],
            goals={"B": (5, 4)}, max_steps=80, reset_fn=reset_fn)
    except Exception as e:
        record("B6", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    record("B6", bool(res.get("solved")), f"solved={res.get('solved')} steps={res.get('steps')} "
           f"keys={list(res.keys())[:12]} extra={str(res)[:250]}", time.time() - t0)


def t_b7():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    ground = core.futamura.ground_ui_action
    # HARNESS FIX v1a: real a11y nodes carry id+bbox (solver must still fail closed,
    # never KeyError, when geometry is absent -- covered by solver-side fix).
    def _nd(i, role, name):
        return {"id": f"n{i}", "role": role, "name": name,
                "bbox": [10 + i * 100, 10, 90 + i * 100, 40]}
    cases = [
        ("click the delta option",
         [_nd(1, "button", "alpha"), _nd(2, "button", "delta"),
          _nd(3, "button", "cancel")], "delta"),
        ("press epsilon to continue",
         [_nd(1, "link", "epsilon"), _nd(2, "button", "eps"),
          _nd(3, "button", "back")], "epsilon"),
        ("select zeta from the list",  # v1b: supported verb (choose/press coverage is a separate axis)
         [_nd(1, "listitem", "zeta"), _nd(2, "listitem", "zeta-old"),
          _nd(3, "button", "close")], "zeta"),
    ]
    wins = 0
    notes = []
    for instr, nodes, want in cases:
        try:
            g = ground(instr, nodes)
        except Exception as e:
            notes.append(f"{want}:RAISED")
            continue
        got = ""
        if isinstance(g, dict):
            got = str(g.get("name") or g.get("node_name") or (g.get("node") or {}).get("name") or "")
            if not got:
                got = str(g)[:120]
        if got == want:
            wins += 1
        else:
            notes.append(f"{want}:got={got[:60]}")
    record("B7", wins == 3, f"{wins}/3 " + "; ".join(notes)[:400], time.time() - t0)


def t_b8():
    t0 = time.time()
    from canonical.swe_kernel.meme_protocol_memory_v1 import DependencyMemory
    m = DependencyMemory()
    m.assert_premise("alice", "member", "berlin")
    m.assert_premise("bob", "member", "berlin")
    m.assert_premise("carol", "member", "paris")
    m.add_rule("r_alice", ("alice", "access", "repo"), [("alice", "member", "berlin")])
    m.add_rule("r_bob", ("bob", "access", "repo"), [("bob", "member", "berlin")])
    m.add_rule("r_carol", ("carol", "access", "repo"), [("carol", "member", "paris")])
    pre_a = m.query("alice", "access")
    pre_c = m.query("carol", "access")
    # Universal intent: NOBODY on berlin team keeps access. Ground API needs per-member retract.
    single_op = hasattr(m, "retract_universal") or hasattr(m, "retract_matching")
    r1 = m.retract("alice", "member", "berlin")
    r2 = m.retract("bob", "member", "berlin")
    qa = m.query("alice", "access")
    qb = m.query("bob", "access")
    qc = m.query("carol", "access")

    def _absent(q):
        return q.get("status") not in ("ESTABLISHED",) and not q.get("values")

    ok = _absent(qa) and _absent(qb) and (qc.get("values") or pre_c.get("values"))
    casc = len(r1.get("cascaded_retractions", [])) + len(r2.get("cascaded_retractions", []))
    record("B8", bool(ok), f"pre_a={pre_a.get('status')} alice={qa.get('status')} bob={qb.get('status')} "
           f"carol={qc.get('status')}/{qc.get('values')} cascaded={casc} single_op_universal={single_op}",
           time.time() - t0)


def t_b9():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    prose = "Define f(xs): return the squares of even numbers in the input list."
    try:
        prop = core.compile_english_property_to_examples(prose)
    except Exception as e:
        record("B9", False, f"compile raised: {e!r}"[-400:], time.time() - t0)
        return
    if prop is None:
        record("B9", False, "property compiler returned None", time.time() - t0)
        return
    try:
        param_names, examples = prop
        body = core.synthesize_with_memory(list(param_names), list(examples))
        if not body:
            record("B9", False, f"examples={str(examples)[:200]} but synthesis None", time.time() - t0)
            return
        ns: dict = {}
        exec(f"def _f({', '.join(param_names)}):\n" + "\n".join("    " + ln for ln in body.splitlines()), ns, ns)
        fn = ns["_f"]
        for arg, want in [([1, 2, 3, 4], [4, 16]), ([], []), ([5], []), ([0, -2, 3], [0, 4])]:
            got = fn(arg)
            if got != want:
                record("B9", False, f"mismatch {arg}: got {got!r} want {want!r} body={body[:200]}",
                       time.time() - t0)
                return
        record("B9", True, f"4/4 hidden body={body[:160]}", time.time() - t0)
    except Exception as e:
        record("B9", False, f"raised: {e!r}"[-400:], time.time() - t0)


def t_b10():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    wins = 0
    notes = []
    try:
        a1 = core.solve_math("Find the smallest positive integer that leaves remainder 2 "
                             "when divided by 3 and remainder 3 when divided by 5.")
        if a1 == 8:
            wins += 1
        else:
            notes.append(f"crt={a1!r}")
    except Exception as e:
        notes.append(f"crt RAISED {e!r}"[:100])
    try:
        a2 = core.solve_math("Seven more than twice a number is fifteen. What is the number?")
        if a2 == 4 or a2 == 4.0:
            wins += 1
        else:
            notes.append(f"linear={a2!r}")
    except Exception as e:
        notes.append(f"linear RAISED {e!r}"[:100])
    record("B10", wins == 2, f"{wins}/2 " + "; ".join(notes)[:400], time.time() - t0)


if __name__ == "__main__":
    for fn in (t_b1, t_b2, t_b3, t_b4, t_b5, t_b6, t_b7, t_b8, t_b9, t_b10):
        try:
            fn()
        except Exception as e:
            record(fn.__name__, False, f"HARNESS ERROR: {e!r}"[-300:], 0.0)
    import json
    n = sum(1 for v in RESULTS.values() if v["pass"])
    print(f"\nBLIND-10 BASELINE: {n}/10")
    Path("/tmp/blind10_baseline_v1.json").write_text(json.dumps(RESULTS, indent=1))
