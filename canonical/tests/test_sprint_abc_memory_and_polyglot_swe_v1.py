"""Deterministic regression suite for Sprints A, B, and C (zero LLM, $0.00).

Covers:
  - Sprint A: Front-door deterministic math + fail-closed honesty, bi-temporal equal-event_time
    cascade retraction, and apartness L* automaton learning.
  - Sprint B: LongMemEval 7-class zero-model long-horizon memory (single-session user/assistant/
    preference, chronological knowledge-update supersession, temporal-reasoning & elapsed-time
    arithmetic, multi-session diverse MMR, and Proof A/B abstention) + hybrid-index LRU caching.
  - Sprint C: JavaScript single-process Node `vm.Script` batch + 2-edit assertion-gradient CEGIS,
    cross-file `src/`-layout Python indirect-caller repair with neighbor-test gate, SWE-Pro V2
    issue-only green-suite reproducer synthesis, polyglot JS routing, and two-file monotonic repair.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys

import pytest

from canonical.runtime.brain_unified_model_v1 import open_model
from canonical.swe_kernel.unified_fast_spine_v1 import (
    UnifiedFastSpine,
    _adapt_repo_test_for_cow,
    _extract_issue_reproducer_code,
)


# ---------------------------------------------------------------------------
# Sprint A: Front-Door Honesty, Bi-Temporal Retraction & L* Apartness
# ---------------------------------------------------------------------------

def test_sprint_a_front_door_math_and_fail_closed() -> None:
    m = open_model()
    r_ok = m.solve("17 * 19 + 7")
    assert r_ok.get("status") == "SOLVED"
    assert "330" in str(r_ok.get("answer") or r_ok.get("value") or r_ok)
    r_bad = m.solve("zxqvbnm_nonexistent_gibberish_994812")
    assert r_bad.get("status") == "FAIL_CLOSED"


def test_sprint_a_bitemporal_equal_event_time_cascade_and_apartness() -> None:
    m = open_model()
    fw = m.unified_inverted_flywheel()
    fw.memory.ingest(entity="u", attribute="city", value="NYC", raw_span="lives in NYC", event_time=10, ingestion_time=1)
    r2 = fw.memory.ingest(entity="u", attribute="city", value="Seattle", raw_span="moved to Seattle", event_time=10, ingestion_time=2)
    assert fw.memory.query(entity="u", attribute="city").get("value") == "Seattle"
    fw.memory.ingest(
        entity="u",
        attribute="city",
        value="Seattle",
        raw_span="retract Seattle",
        event_time=10,
        ingestion_time=3,
        depends_on=[str(r2["obs_id"])],
        retract=True,
    )
    after = fw.memory.query(entity="u", attribute="city")
    assert after.get("status") == "FAIL_CLOSED" or after.get("value") != "Seattle"

    # 2-state parity Mealy machine via front-door learn_apartness_lsharp
    def _oracle(seq: tuple[str, ...]) -> list[str]:
        st = 0
        outs: list[str] = []
        for sym in seq:
            if sym == "1":
                st ^= 1
            outs.append("ODD" if st else "EVEN")
        return outs

    res = m.learn_apartness_lsharp(alphabet=["0", "1"], execute_trace=_oracle)
    assert res.get("pass") is True
    assert int(res.get("state_count", 0)) == 2


# ---------------------------------------------------------------------------
# Sprint B: LongMemEval 7-Class Zero-Model Long-Horizon Memory + LRU Cache
# ---------------------------------------------------------------------------

def test_sprint_b_longmemeval_7_classes_and_lru_cache() -> None:
    m = open_model()
    conv = {
        "session_1_date_time": "10 January, 2023",
        "session_1": [
            {"dia_id": "D1:1", "speaker": "User", "text": "Hi! I live in Austin and work as a systems engineer."},
            {"dia_id": "D1:2", "speaker": "Assistant", "text": "I recommend trying Hakata Ramen when you visit Fukuoka."},
            {"dia_id": "D1:3", "speaker": "User", "text": "I prefer dark roast pour-over coffee over espresso."},
            {"dia_id": "D1:4", "speaker": "User", "text": "Yesterday I finished building my wooden kayak."},
        ],
        "session_2_date_time": "20 March, 2023",
        "session_2": [
            {"dia_id": "D2:1", "speaker": "User", "text": "Big news: I moved from Austin to Seattle last week for a new role!"},
            {"dia_id": "D2:2", "speaker": "User", "text": "I also adopted a rescue greyhound named Pepper."},
        ],
        "session_3_date_time": "15 May, 2023",
        "session_3": [
            {"dia_id": "D3:1", "speaker": "User", "text": "My sister Clara just visited Seattle and we hiked Mount Rainier."},
            {"dia_id": "D3:2", "speaker": "User", "text": "I bought a titanium gravel bike for weekend rides."},
        ],
    }

    # 1. Single-session user fact
    r_user = m.unified_fast_answer_hybrid_memory(conv, "What is the name of the rescue greyhound the user adopted?")
    assert "pepper" in str(r_user.get("answer", "")).lower()

    # 2. Single-session assistant fact
    r_asst = m.unified_fast_answer_hybrid_memory(conv, "What dish did the assistant recommend trying in Fukuoka?")
    assert "ramen" in str(r_asst.get("answer", "")).lower()

    # 3. Single-session preference
    r_pref = m.unified_fast_answer_hybrid_memory(conv, "What kind of coffee does the user prefer?")
    assert "dark roast" in str(r_pref.get("answer", "")).lower() or "pour-over" in str(r_pref.get("answer", "")).lower()

    # 4. Knowledge update / chronological supersession (Austin -> Seattle)
    r_upd = m.unified_fast_answer_hybrid_memory(conv, "Where does the user currently live?")
    assert "seattle" in str(r_upd.get("answer", "")).lower()

    # 5. Temporal reasoning (relative date resolution: "Yesterday" on 10 January 2023 -> 9 January 2023)
    r_when = m.unified_fast_answer_hybrid_memory(conv, "When did the user finish building their wooden kayak?")
    ans_w = str(r_when.get("answer", "")).lower()
    assert "9 january 2023" in ans_w or "january 9" in ans_w

    # 6. Multi-session aggregation
    r_ms = m.unified_fast_answer_hybrid_memory(conv, "Who visited the user in Seattle and hiked Mount Rainier?")
    assert any(k in str(r_ms.get("answer", "")).lower() for k in ("clara", "sister"))

    # 7. Abstention (Proof A/B: unmentioned entity/attribute must abstain honestly!)
    r_abs = m.unified_fast_answer_hybrid_memory(conv, "What university did the user's brother Marcus graduate from?")
    assert r_abs.get("abstained") is True or "unanswerable" in str(r_abs.get("answer", "")).lower() or "not mentioned" in str(r_abs.get("answer", "")).lower()


# ---------------------------------------------------------------------------
# Sprint C: JS VM-Batch + 2-Edit CEGIS & Cross-File / Issue-Only / Polyglot SWE
# ---------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not available")
def test_sprint_c_js_vm_batch_single_and_2edit_cegis(tmp_path: pathlib.Path) -> None:
    m = open_model()
    shim = (
        "console.assert = (c, ...a) => { if (!c) throw new Error('Assertion failed: ' + a.join(' ')); };\n"
    )
    # 1. Single-edit Math.abs wrap verified via Node VM batch + real Node subprocess referee
    ws1 = tmp_path / "js_abs"
    ws1.mkdir()
    (ws1 / "prog.js").write_text(
        "const gap = (a, b) => {\n"
        "  let d = a - b;\n"
        "  return d;\n"
        "};\n"
        "module.exports = { gap };\n",
        encoding="utf-8",
    )
    (ws1 / "test_prog.js").write_text(
        shim
        + "const { gap } = require('./prog.js');\n"
        + "console.assert(gap(5, 2) === 3);\n"
        + "console.assert(gap(2, 5) === 3);\n"
        + "console.assert(gap(-3, 4) === 7);\n",
        encoding="utf-8",
    )
    r1 = m.unified_fast_repair_js_repo(ws1, "test_prog.js", editable_files=["prog.js"], timeout_s=5)
    assert r1.get("repaired") is True
    assert r1["result"].get("method") in ("JS_V8_VM_BATCH_CEGIS", "JS_V8_CAUSAL_CEGIS")
    for rel, content in (r1["result"].get("patched_files") or {}).items():
        (ws1 / rel).write_text(content, encoding="utf-8")
    assert subprocess.run(["node", "test_prog.js"], cwd=str(ws1), capture_output=True, timeout=3).returncode == 0

    # 2. Multi-line 2-edit JS bug solved via non-stopping assertion-gradient 2-edit beam!
    ws2 = tmp_path / "js_2edit"
    ws2.mkdir()
    (ws2 / "prog.js").write_text(
        "const isPrime = (n) => {\n"
        "  if (n < 1) return false;\n"
        "  for (let k = 1; k < n; k++) {\n"
        "    if (n % k === 0) return false;\n"
        "  }\n"
        "  return true;\n"
        "};\n"
        "module.exports = { isPrime };\n",
        encoding="utf-8",
    )
    (ws2 / "test_prog.js").write_text(
        shim
        + "const { isPrime } = require('./prog.js');\n"
        + "console.assert(isPrime(6) === false);\n"
        + "console.assert(isPrime(7) === true);\n"
        + "console.assert(isPrime(1) === false);\n"
        + "console.assert(isPrime(2) === true);\n"
        + "console.assert(isPrime(11) === true);\n",
        encoding="utf-8",
    )
    r2 = m.unified_fast_repair_js_repo(ws2, "test_prog.js", editable_files=["prog.js"], timeout_s=5)
    assert r2.get("repaired") is True
    assert r2["result"].get("method") in ("JS_V8_VM_BATCH_CEGIS", "JS_V8_VM_2EDIT_CEGIS")
    for rel, content in (r2["result"].get("patched_files") or {}).items():
        (ws2 / rel).write_text(content, encoding="utf-8")
    assert subprocess.run(["node", "test_prog.js"], cwd=str(ws2), capture_output=True, timeout=3).returncode == 0

    # 3. Truly independent 2-line 2-edit JS bug (two distinct bug types) solved via 2-edit beam!
    ws3 = tmp_path / "js_2edit_indep"
    ws3.mkdir()
    (ws3 / "prog.js").write_text(
        "const clampAdd = (x) => {\n"
        "  if (x === 0) return -1;\n"
        "  return x - 1;\n"
        "};\n"
        "module.exports = { clampAdd };\n",
        encoding="utf-8",
    )
    (ws3 / "test_prog.js").write_text(
        shim
        + "const { clampAdd } = require('./prog.js');\n"
        + "console.assert(clampAdd(0) === 0);\n"
        + "console.assert(clampAdd(5) === 6);\n"
        + "console.assert(clampAdd(10) === 11);\n",
        encoding="utf-8",
    )
    r3 = m.unified_fast_repair_js_repo(ws3, "test_prog.js", editable_files=["prog.js"], timeout_s=5)
    assert r3.get("repaired") is True
    assert r3["result"].get("method") == "JS_V8_VM_2EDIT_CEGIS"
    for rel, content in (r3["result"].get("patched_files") or {}).items():
        (ws3 / rel).write_text(content, encoding="utf-8")
    assert subprocess.run(["node", "test_prog.js"], cwd=str(ws3), capture_output=True, timeout=3).returncode == 0


def test_sprint_c_cross_file_src_layout_issue_only_and_two_file_repair(tmp_path: pathlib.Path) -> None:
    spine = UnifiedFastSpine()

    # 1. Cross-file src/-layout indirect helper bug + plain pytest `class TestApi:` + neighbor gate
    ws1 = tmp_path / "cross_src"
    (ws1 / "src" / "pkg").mkdir(parents=True)
    (ws1 / "tests").mkdir()
    (ws1 / "src" / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (ws1 / "src" / "pkg" / "helpers.py").write_text(
        "def clamp(x, lo, hi):\n"
        "    if x < lo:\n"
        "        return lo\n"
        "    if x < hi:\n"
        "        return hi\n"
        "    return x\n",
        encoding="utf-8",
    )
    (ws1 / "src" / "pkg" / "api.py").write_text(
        "from pkg.helpers import clamp\n"
        "def normalize_score(raw):\n"
        "    return clamp(raw, 0, 100)\n",
        encoding="utf-8",
    )
    (ws1 / "tests" / "test_api.py").write_text(
        "from pkg.api import normalize_score\n"
        "class TestApi:\n"
        "    def test_mid(self): assert normalize_score(42) == 42\n"
        "    def test_low(self): assert normalize_score(-5) == 0\n"
        "    def test_high(self): assert normalize_score(150) == 100\n",
        encoding="utf-8",
    )
    (ws1 / "tests" / "test_other.py").write_text(
        "from pkg.api import normalize_score\n"
        "def test_bounds():\n"
        "    assert normalize_score(0) == 0\n"
        "    assert normalize_score(100) == 100\n",
        encoding="utf-8",
    )
    r1 = spine.repair_repo_fast(
        ws1,
        "normalize_score returns 100 for values inside range (clamp bug in helpers.py)",
        apply_patch=True,
    )
    assert r1.get("repaired") is True
    assert r1.get("patched_file") == "src/pkg/helpers.py"

    # 2. Issue-only green-suite reproducer extraction + repair
    ws2 = tmp_path / "issue_only"
    (ws2 / "src" / "mathlib").mkdir(parents=True)
    (ws2 / "tests").mkdir()
    (ws2 / "src" / "mathlib" / "__init__.py").write_text("", encoding="utf-8")
    (ws2 / "src" / "mathlib" / "stats.py").write_text(
        "def safe_ratio(a, b):\n"
        "    if b == 0:\n"
        "        return 0\n"
        "    return a - b\n",
        encoding="utf-8",
    )
    (ws2 / "tests" / "test_stats.py").write_text(
        "from mathlib.stats import safe_ratio\n"
        "def test_zero_denom():\n"
        "    assert safe_ratio(10, 0) == 0\n",
        encoding="utf-8",
    )
    issue_txt = "Bug in safe_ratio:\n>>> safe_ratio(20, 4)\n5.0\n>>> safe_ratio(9, 3)\n3.0\n"
    repro = _extract_issue_reproducer_code(issue_txt, ws2, ["src/mathlib/stats.py"])
    assert "from mathlib.stats import safe_ratio" in repro and "assert (safe_ratio(20, 4)) == (5.0)" in repro
    r2 = spine.repair_repo_fast(ws2, issue_txt, apply_patch=True)
    assert r2.get("repaired") is True
    assert r2.get("patched_file") == "src/mathlib/stats.py"

    # 3. Two-file coupled Python bug monotonic worktree repair
    ws3 = tmp_path / "two_file"
    (ws3 / "pkg").mkdir(parents=True)
    (ws3 / "tests").mkdir(parents=True)
    (ws3 / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (ws3 / "pkg" / "a.py").write_text("def double(x):\n    return x + 2\n", encoding="utf-8")
    (ws3 / "pkg" / "b.py").write_text("def inc(x):\n    return x - 1\n", encoding="utf-8")
    (ws3 / "tests" / "test_ab.py").write_text(
        "from pkg.a import double\nfrom pkg.b import inc\n"
        "def test_double(): assert double(5) == 10 and double(3) == 6\n"
        "def test_inc(): assert inc(5) == 6 and inc(0) == 1\n",
        encoding="utf-8",
    )
    r3 = spine.repair_repo_fast(ws3, "double and inc return wrong values", apply_patch=True)
    assert r3.get("repaired") is True
    assert len(r3.get("patched_files") or {}) == 2
    cp = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=str(ws3),
        env={"PYTHONPATH": str(ws3)},
        capture_output=True,
        text=True,
    )
    assert cp.returncode == 0, cp.stdout + cp.stderr


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not available")
def test_sprint_c_polyglot_js_routing_uses_upgraded_js_cegis(tmp_path: pathlib.Path) -> None:
    spine = UnifiedFastSpine()
    ws = tmp_path / "poly_js"
    (ws / "lib").mkdir(parents=True)
    (ws / "test").mkdir()
    (ws / "lib" / "dist.js").write_text(
        "function absDiff(a, b) {\n  let d = a - b;\n  return d;\n}\nmodule.exports = { absDiff };\n",
        encoding="utf-8",
    )
    (ws / "test" / "dist.test.js").write_text(
        "const { absDiff } = require('../lib/dist.js');\n"
        "if (absDiff(5, 2) !== 3 || absDiff(2, 5) !== 3) throw new Error('fail');\n",
        encoding="utf-8",
    )
    res = spine.solve_swe_polyglot(ws, "absDiff returns negative distance", apply_patch=True)
    assert res.get("solved") is True
    assert res.get("engine") == "js_causal_cegis_repair_v1"
    assert subprocess.run(["node", "test/dist.test.js"], cwd=str(ws), capture_output=True, timeout=3).returncode == 0
