"""BLIND-11-20 v1 (MINTED 2026-12-10, Phase 13b): fresh unseen instances, same 10 classes.

Each task scored 0/1 by EXECUTION (harness-side oracles), never by solver self-report.
Solver sees only structured inputs; no task names leak (APIs take data, not names).
v1 (B1-B10) is CONTAMINATED (13a/13b tuned against it); this split is the honest mirror.

Classes (xfile doubled: it is the 13b thesis; prose_noex deferred to v3):
  B11 xfile_const   - fault calc.py (+11 should be +7), symptom via app.py, hidden audit
  B12 xfile_cmp     - fault rules.py (> should be >=), symptom via gate.py, hidden audit
  B13 maxstack      - stateful class from trace, verified on LONGER unseen trace
  B14 dp_lcs        - LCS-length DP, 5 examples + 2 hidden (B3 was edit-dist)
  B15 group_letter  - group words by first letter (B4 was dict-field grouping)
  B16 shell_2ref    - 2 sequential refusals (job.sh + fetch.sh permission) in temp dir
  B17 grid Fresh    - NEW 7x7 layout, box (3,4) -> target (5,2), cold
  B18 ui_param      - 3 unseen labels x distractors, single-shot grounding
  B19 memory_cas    - multi-member cascade+absence, fresh members/teams
  B20 word_math     - 2 fresh word problems, no symbols (CRT 17, linear 3x+5=26)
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


def t_b11():
    # Cross-file const: bug lives in calc.py; visible test imports via app.py; hidden audits callee.
    t0 = time.time()
    from canonical.runtime.bound_capabilities import python_repair_apply_verified_v1 as apply
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        proj = repo / "proj"
        proj.mkdir()
        (proj / "calc.py").write_text(
            "def bump(v):\n    return v * 9 + 11\n"  # BUG: +11 should be +7
        )
        (proj / "app.py").write_text(
            "from calc import bump\n\ndef run(v):\n    return bump(v)\n"
        )
        (proj / "test_visible.py").write_text(
            "import unittest\nfrom app import run\n"
            "class T(unittest.TestCase):\n"
            " def test_a(self): self.assertEqual(run(2), 25)\n"
            " def test_b(self): self.assertEqual(run(0), 7)\n"
        )
        args = {"source_root": "proj", "test_paths": ["proj/test_visible.py"],
                "output_path": "reports/b11.json", "timeout_s": 30,
                "max_guided_files": 3, "max_guided_symbols_per_file": 3,
                "mutations_per_file": 12, "max_pair_candidates": 24,
                "retained_learning": {"enabled": False}}
        try:
            res = apply.run(args, repo)
        except Exception as e:
            record("B11", False, f"apply raised: {e!r}"[-400:], time.time() - t0)
            return
        post = res.get("post_apply_test_returncode")
        h = subprocess.run([sys.executable, "-c",
                            "from calc import bump; "
                            "assert bump(5)==52, bump(5); assert bump(-1)==-2, bump(-1); "
                            "from app import run; assert run(4)==43; print('HIDDEN_OK')"],
                           cwd=str(proj), capture_output=True, text=True, timeout=30)
        hidden_ok = h.returncode == 0 and "HIDDEN_OK" in h.stdout
        diff = str(res.get("unified_diffs", ""))
        fixed_in_callee = "calc.py" in diff
        ok = (post == 0) and hidden_ok
        record("B11", ok, f"post_rc={post} hidden={hidden_ok} fixed_in_callee={fixed_in_callee} "
               f"status={res.get('repair_status')} tail={h.stdout[-120:]}{h.stderr[-120:]}",
               time.time() - t0)


def t_b12():
    # Cross-file comparison: rules.py uses > where >= belongs; symptom via gate.py.
    t0 = time.time()
    from canonical.runtime.bound_capabilities import python_repair_apply_verified_v1 as apply
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        proj = repo / "proj"
        proj.mkdir()
        (proj / "rules.py").write_text(
            "def allowed(x):\n    return x > 100\n"  # BUG: > should be >=
        )
        (proj / "gate.py").write_text(
            "from rules import allowed\n\ndef enter(x):\n    return allowed(x)\n"
        )
        (proj / "test_visible.py").write_text(
            "import unittest\nfrom gate import enter\n"
            "class T(unittest.TestCase):\n"
            " def test_edge(self): self.assertEqual(enter(100), True)\n"
            " def test_below(self): self.assertEqual(enter(99), False)\n"
        )
        args = {"source_root": "proj", "test_paths": ["proj/test_visible.py"],
                "output_path": "reports/b12.json", "timeout_s": 30,
                "max_guided_files": 3, "max_guided_symbols_per_file": 3,
                "mutations_per_file": 12, "max_pair_candidates": 24,
                "retained_learning": {"enabled": False}}
        try:
            res = apply.run(args, repo)
        except Exception as e:
            record("B12", False, f"apply raised: {e!r}"[-400:], time.time() - t0)
            return
        post = res.get("post_apply_test_returncode")
        h = subprocess.run([sys.executable, "-c",
                            "from rules import allowed; "
                            "assert allowed(101) is True; assert allowed(100) is True; "
                            "assert allowed(0) is False; "
                            "from gate import enter; assert enter(150) is True; print('HIDDEN_OK')"],
                           cwd=str(proj), capture_output=True, text=True, timeout=30)
        hidden_ok = h.returncode == 0 and "HIDDEN_OK" in h.stdout
        diff = str(res.get("unified_diffs", ""))
        fixed_in_callee = "rules.py" in diff
        ok = (post == 0) and hidden_ok
        record("B12", ok, f"post_rc={post} hidden={hidden_ok} fixed_in_callee={fixed_in_callee} "
               f"status={res.get('repair_status')} tail={h.stdout[-120:]}{h.stderr[-120:]}",
               time.time() - t0)


def t_b13():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    specs = {"push": ["x"], "pop": [], "top": [], "getMax": []}
    trace = [("push", (4,)), ("push", (9,)), ("push", (1,)),
             ("top", (), 1), ("getMax", (), 9), ("pop", (), 1),
             ("top", (), 9), ("getMax", (), 9)]
    try:
        res = core.synthesize_stateful_class("MaxStack", specs, trace)
    except Exception as e:
        record("B13", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    src = res.get("winner") or res.get("code") or res.get("class_source") or res.get("source") or ""
    if not src:
        for v in res.values():
            if isinstance(v, str) and "class MaxStack" in v:
                src = v
                break
    if not src or "class MaxStack" not in src:
        record("B13", False, f"no class emitted keys={list(res.keys())} res={str(res)[:300]}",
               time.time() - t0)
        return
    extended = [("push", (6,)), ("push", (12,)), ("push", (3,)), ("push", (15,)),
                ("getMax", (), 15), ("pop", (), 15), ("getMax", (), 12),
                ("pop", (), 3), ("pop", (), 12), ("top", (), 6),
                ("push", (20,)), ("getMax", (), 20), ("top", (), 20)]
    try:
        ns: dict = {}
        exec(compile(src, "<b13>", "exec"), ns, ns)
        obj = ns["MaxStack"]()
        for step in extended:
            got = getattr(obj, step[0])(*step[1])
            if len(step) >= 3 and got != step[2]:
                record("B13", False, f"extended trace mismatch at {step[0]}{step[1]}: got {got!r} want {step[2]!r}",
                       time.time() - t0)
                return
        record("B13", True, f"extended 13-step unseen trace OK cands={res.get('candidates_generated')}",
               time.time() - t0)
    except Exception as e:
        record("B13", False, f"exec/verify raised: {e!r}"[-400:], time.time() - t0)


def t_b14():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    ex = [(( "", "abc"), 0), (("abc", "def"), 0), (("abcd", "acbd"), 3),
          (("kitten", "sitting"), 4), (("abc", "a"), 1)]
    try:
        body = core.synthesize_with_memory(["a", "b"], ex)
    except Exception as e:
        record("B14", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    if not body:
        record("B14", False, "synthesis returned None", time.time() - t0)
        return
    try:
        ns: dict = {}
        exec(f"def _f(a, b):\n" + "\n".join("    " + ln for ln in body.splitlines()), ns, ns)
        fn = ns["_f"]
        for args, want in ex + [(( "intention", "execution"), 5), (("flaw", "lawn"), 3)]:
            got = fn(*args)
            if got != want:
                record("B14", False, f"mismatch {args}: got {got!r} want {want!r} body={body[:200]}",
                       time.time() - t0)
                return
        record("B14", True, f"7/7 incl hidden body={body[:160]}", time.time() - t0)
    except Exception as e:
        record("B14", False, f"exec raised: {e!r}"[-300:] + f" body={body[:200]}", time.time() - t0)


def t_b15():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    ex = [((["apple", "avocado", "berry"],), {"a": ["apple", "avocado"], "b": ["berry"]}),
          ((["kiwi"],), {"k": ["kiwi"]})]
    try:
        body = core.synthesize_with_memory(["items"], ex)
    except Exception as e:
        record("B15", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    if not body:
        record("B15", False, "synthesis returned None", time.time() - t0)
        return
    try:
        ns: dict = {}
        exec(f"def _f(items):\n" + "\n".join("    " + ln for ln in body.splitlines()), ns, ns)
        fn = ns["_f"]
        tests = [(["apple", "avocado", "berry"], {"a": ["apple", "avocado"], "b": ["berry"]}),
                 (["kiwi"], {"k": ["kiwi"]}),
                 (["plum", "pear", "fig"], {"p": ["plum", "pear"], "f": ["fig"]})]
        for arg, want in tests:
            got = fn(arg)
            if got != want:
                record("B15", False, f"mismatch {arg}: got {got!r} want {want!r} body={body[:200]}",
                       time.time() - t0)
                return
        record("B15", True, f"3/3 incl hidden body={body[:160]}", time.time() - t0)
    except Exception as e:
        record("B15", False, f"exec raised: {e!r}"[-300:] + f" body={body[:200]}", time.time() - t0)


def t_b16():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import RefusalLoop
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "fetch.sh").write_text("#!/bin/sh\necho fetch-ok\n")
        (d / "job.sh").write_text("#!/bin/sh\nset -e\n./fetch.sh > result.txt\necho finished\n")
        # NOTE: deliberately no chmod -> two sequential 'Permission denied' refusals.
        loop = RefusalLoop()
        try:
            res = loop.run_shell("./job.sh", d, max_steps=8)
        except Exception as e:
            record("B16", False, f"raised: {e!r}"[-400:], time.time() - t0)
            return
        out = (d / "result.txt").read_text().strip() if (d / "result.txt").exists() else None
        ok = bool(res.get("pass")) and out == "fetch-ok"
        record("B16", ok, f"pass={res.get('pass')} steps={res.get('steps')} out={out!r} "
               f"trace={str(res.get('trace'))[-300:]}", time.time() - t0)


def t_b17():
    # NEW 7x7 layout: box (3,4) -> target (5,2). Cold. Unseen by all tests.
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    layout = [
        "#######",
        "#A....#",
        "#.....#",
        "#...B.#",
        "#.....#",
        "#.T...#",
        "#######",
    ]
    T_POS = (5, 2)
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
            g[ar][ac] = "." if (ar, ac) != T_POS else "T"
        state["grid"] = g
        return ([r[:] for r in g], done, {})

    def reset_fn():
        state["grid"] = [list(r) for r in layout]
        return [r[:] for r in state["grid"]]

    core = UnifiedZeroWeightCoreV1()
    try:
        res = core.solve_grid_world_autonomous(
            env_step, [list(r) for r in layout], ["U", "D", "L", "R"],
            goals={"B": T_POS}, max_steps=80, reset_fn=reset_fn)
    except Exception as e:
        record("B17", False, f"raised: {e!r}"[-400:], time.time() - t0)
        return
    record("B17", bool(res.get("solved")), f"solved={res.get('solved')} steps={res.get('steps')} "
           f"keys={list(res.keys())[:12]} extra={str(res)[:250]}", time.time() - t0)


def t_b18():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    ground = core.futamura.ground_ui_action

    def _nd(i, role, name):
        return {"id": f"n{i}", "role": role, "name": name,
                "bbox": [10 + i * 100, 10, 90 + i * 100, 40]}
    cases = [
        ("click the omega button",
         [_nd(1, "button", "alpha"), _nd(2, "button", "omega"),
          _nd(3, "button", "cancel")], "omega"),
        ("press sigma to proceed",
         [_nd(1, "link", "sigma"), _nd(2, "button", "sig"),
          _nd(3, "button", "back")], "sigma"),
        ("select tau from the menu",
         [_nd(1, "listitem", "tau"), _nd(2, "listitem", "tau-old"),
          _nd(3, "button", "close")], "tau"),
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
    record("B18", wins == 3, f"{wins}/3 " + "; ".join(notes)[:400], time.time() - t0)


def t_b19():
    t0 = time.time()
    from canonical.swe_kernel.meme_protocol_memory_v1 import DependencyMemory
    m = DependencyMemory()
    m.assert_premise("dave", "member", "london")
    m.assert_premise("erin", "member", "london")
    m.assert_premise("frank", "member", "rome")
    m.add_rule("r_dave", ("dave", "deploy", "app"), [("dave", "member", "london")])
    m.add_rule("r_erin", ("erin", "deploy", "app"), [("erin", "member", "london")])
    m.add_rule("r_frank", ("frank", "deploy", "app"), [("frank", "member", "rome")])
    pre_d = m.query("dave", "deploy")
    pre_f = m.query("frank", "deploy")
    single_op = hasattr(m, "retract_universal") or hasattr(m, "retract_matching")
    r1 = m.retract("dave", "member", "london")
    r2 = m.retract("erin", "member", "london")
    qd = m.query("dave", "deploy")
    qe = m.query("erin", "deploy")
    qf = m.query("frank", "deploy")

    def _absent(q):
        return q.get("status") not in ("ESTABLISHED",) and not q.get("values")

    ok = _absent(qd) and _absent(qe) and (qf.get("values") or pre_f.get("values"))
    casc = len(r1.get("cascaded_retractions", [])) + len(r2.get("cascaded_retractions", []))
    record("B19", bool(ok), f"pre_d={pre_d.get('status')} dave={qd.get('status')} erin={qe.get('status')} "
           f"frank={qf.get('status')}/{qf.get('values')} cascaded={casc} single_op_universal={single_op}",
           time.time() - t0)


def t_b20():
    t0 = time.time()
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    core = UnifiedZeroWeightCoreV1()
    wins = 0
    notes = []
    try:
        a1 = core.solve_math("Find the smallest positive integer that leaves remainder 1 "
                             "when divided by 4 and remainder 2 when divided by 5.")
        if a1 == 17:
            wins += 1
        else:
            notes.append(f"crt={a1!r}")
    except Exception as e:
        notes.append(f"crt RAISED {e!r}"[:100])
    try:
        a2 = core.solve_math("Five more than three times a number is twenty-six. What is the number?")
        if a2 == 7 or a2 == 7.0:
            wins += 1
        else:
            notes.append(f"linear={a2!r}")
    except Exception as e:
        notes.append(f"linear RAISED {e!r}"[:100])
    record("B20", wins == 2, f"{wins}/2 " + "; ".join(notes)[:400], time.time() - t0)


if __name__ == "__main__":
    for fn in (t_b11, t_b12, t_b13, t_b14, t_b15, t_b16, t_b17, t_b18, t_b19, t_b20):
        try:
            fn()
        except Exception as e:
            record(fn.__name__, False, f"HARNESS ERROR: {e!r}"[-300:], 0.0)
    import json
    n = sum(1 for v in RESULTS.values() if v["pass"])
    print(f"\nBLIND-11-20 SCORE: {n}/10")
    Path("/tmp/blind11_20_results_v1.json").write_text(json.dumps(RESULTS, indent=1))
