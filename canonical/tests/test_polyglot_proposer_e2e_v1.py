#!/usr/bin/env python3
"""End-to-end polyglot verification tests for UnifiedFastSpine, Harbor agent, and hunk slicing.

Guards against silent disconnects:
1. `apply_patch=False` must NEVER mutate Python/JS/Go files on disk.
2. Polyglot BM25 localization must target the failing function in multi-function JS/TS/Go repos at $0.
3. `ContainerExecBridge` must execute transactional overlays for Go and TypeScript (`.test.ts`).
4. `arise_def_use_slice` must extract `live_vars` from indented diff hunk snippets.
"""
from __future__ import annotations

import pathlib
import subprocess
import tempfile

from canonical.eval.harbor.swebench_pro_v2_agent import CausalEngineAgent, load_proposer_fn_from_env, run_engine_on_tree
from canonical.runtime._zw_phase_as_residual_nsam_ssr_v1 import arise_def_use_slice
from canonical.swe_kernel import container_exec_bridge_v1 as ceb
from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine


def _run_bash(cmd_shell: str, timeout_s: float) -> tuple[int, str, str]:
    p = subprocess.run(["bash", "-c", cmd_shell], capture_output=True, text=True, timeout=timeout_s)
    return (p.returncode, p.stdout, p.stderr)


def test_js_multifunction_harbor_localized_zero_cost() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "package.json").write_text('{"name":"demo"}\n', encoding="utf-8")
        (root / "src").mkdir()
        (root / "src" / "helper.js").write_text("function getName(x) { return x.name || 'anon'; }\nmodule.exports = { getName };\n", encoding="utf-8")
        (root / "src" / "server.js").write_text(
            "function formatLabel(opt) { return opt.label || 'default'; }\n"
            "function resolveTimeoutMs(cfg) { return cfg.timeoutMs || 5000; }\n"
            "module.exports = { formatLabel, resolveTimeoutMs };\n",
            encoding="utf-8",
        )
        (root / "test").mkdir()
        (root / "test" / "server.test.js").write_text(
            "const assert = require('assert');\n"
            "const { formatLabel, resolveTimeoutMs } = require('../src/server');\n"
            "assert.strictEqual(formatLabel({ label: '' }), 'default');\n"
            "assert.strictEqual(resolveTimeoutMs({ timeoutMs: 0 }), 0);\n"
            "assert.strictEqual(resolveTimeoutMs({ timeoutMs: 120 }), 120);\n"
            "assert.strictEqual(resolveTimeoutMs({}), 5000);\n",
            encoding="utf-8",
        )
        res = run_engine_on_tree(
            root,
            "resolveTimeoutMs returns 5000 when timeoutMs is 0 (falsy fallback)",
            proposer_fn=None,
            timeout_s=15.0,
        )
        assert res["engine_pass"] is True
        assert res["model_calls"] == 0
        assert res["changed"]["modified"] == ["src/server.js"]
        txt = (root / "src" / "server.js").read_text(encoding="utf-8")
        assert "formatLabel(opt) { return opt.label || 'default'; }" in txt
        assert "resolveTimeoutMs(cfg) { return cfg.timeoutMs ?? 5000; }" in txt


def test_go_and_ts_container_bridge_non_mutating() -> None:
    spine = UnifiedFastSpine()

    # Go bridge + apply_patch=False non-mutation invariant
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / "repo"
        root.mkdir()
        (root / "go.mod").write_text("module example.com/lim\n\ngo 1.21\n", encoding="utf-8")
        (root / "pkg").mkdir()
        orig_go = "package pkg\n\nfunc IsAllowed(count, limit int) bool {\n\treturn count < limit\n}\n"
        (root / "pkg" / "limit.go").write_text(orig_go, encoding="utf-8")
        (root / "pkg" / "limit_test.go").write_text(
            'package pkg\nimport "testing"\nfunc TestIsAllowed(t *testing.T) { if !IsAllowed(5, 5) { t.Fatal("expected true") } }\n',
            encoding="utf-8",
        )
        fake_go = pathlib.Path(td) / "fake_go.sh"
        fake_go.write_text("#!/usr/bin/env bash\nif grep -q 'count <= limit' pkg/limit.go; then echo PASS; exit 0; fi\necho FAIL; exit 1\n", encoding="utf-8")
        fake_go.chmod(0o755)
        tc = ceb.ContainerToolchain(workdir=str(root), go_exe=str(fake_go))
        br = ceb.ContainerExecBridge(workdir=str(root), host_root=root, exec_fn=_run_bash, toolchain=tc)
        with ceb.activate_bridge(br):
            res_go = spine.solve_with_verified_proposer(
                root,
                "IsAllowed boundary check fails when count is equal to limit (inclusive)",
                proposer_fn=None,
                apply_patch=False,
                timeout_s=10.0,
            )
        assert res_go["solved"] is True
        assert res_go["model_calls"] == 0
        assert br.calls > 0
        assert (root / "pkg" / "limit.go").read_text(encoding="utf-8") == orig_go

    # TS Jest bridge + .test.ts priority + apply_patch=False non-mutation invariant
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / "repo"
        root.mkdir()
        (root / "package.json").write_text('{"name":"tsdemo"}\n', encoding="utf-8")
        (root / "src").mkdir()
        orig_ts = "export function atLeast(n: number, min: number): boolean { return n > min; }\n"
        (root / "src" / "clamp.ts").write_text(orig_ts, encoding="utf-8")
        (root / "src" / "clamp.test.ts").write_text("test('boundary', () => expect(atLeast(3, 3)).toBe(true));\n", encoding="utf-8")
        fake_jest = pathlib.Path(td) / "fake_jest.sh"
        fake_jest.write_text("#!/usr/bin/env bash\nif grep -q 'n >= min' src/clamp.ts; then echo PASS; exit 0; fi\necho FAIL; exit 1\n", encoding="utf-8")
        fake_jest.chmod(0o755)
        tc = ceb.ContainerToolchain(workdir=str(root), jest_bin=str(fake_jest))
        br = ceb.ContainerExecBridge(workdir=str(root), host_root=root, exec_fn=_run_bash, toolchain=tc)
        with ceb.activate_bridge(br):
            res_ts = spine.solve_with_verified_proposer(
                root,
                "atLeast fails on boundary when n equals min",
                proposer_fn=None,
                apply_patch=False,
                timeout_s=10.0,
            )
        assert res_ts["solved"] is True
        assert res_ts["method"] == "VERIFIED_PROPOSER_CONTAINER_COW_V1"
        assert res_ts["model_calls"] == 0
        assert (root / "src" / "clamp.ts").read_text(encoding="utf-8") == orig_ts


def test_harbor_agent_accepts_proposer_fn_and_hunk_slice_dedents() -> None:
    import os
    assert load_proposer_fn_from_env("") is None
    prev = os.environ.get("BRAIN_PROPOSER_SPEC")
    try:
        os.environ["BRAIN_PROPOSER_SPEC"] = "canonical.eval.harbor.swebench_pro_v2_agent:load_proposer_fn_from_env"
        with tempfile.TemporaryDirectory() as td:
            ag_env = CausalEngineAgent(logs_dir=pathlib.Path(td))
            assert ag_env.proposer_fn is load_proposer_fn_from_env
    finally:
        if prev is None:
            os.environ.pop("BRAIN_PROPOSER_SPEC", None)
        else:
            os.environ["BRAIN_PROPOSER_SPEC"] = prev
    with tempfile.TemporaryDirectory() as td:
        fn = lambda _ctx: []
        ag = CausalEngineAgent(logs_dir=pathlib.Path(td), proposer_fn=fn)
        assert ag.proposer_fn is fn

    indented_hunk = "    with open(path, 'rb') as fp:\n        data = load(fp)\n    return data\n"
    sl = arise_def_use_slice(indented_hunk, [2])
    assert "fp" in sl["live_vars"] or "data" in sl["live_vars"]


def test_python_git_history_bipartite_getafix_zero_cost() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        subprocess.run(["git", "-C", str(root), "init"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(root), "config", "user.email", "t@example.com"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(root), "config", "user.name", "Tester"], check=True, capture_output=True)
        (root / "helper.py").write_text(
            "def parse_new(s):\n    return s.strip().lower()\n\n"
            "def parse_old(s):\n    return s\n\n"
            "def normalize_a(x):\n    return parse_old(x)\n",
            encoding="utf-8",
        )
        (root / "main.py").write_text(
            "from helper import parse_old, parse_new\n\n"
            "def normalize_b(y):\n    return parse_old(y)\n",
            encoding="utf-8",
        )
        (root / "test_main.py").write_text(
            "from main import normalize_b\n\n"
            "def test_normalize_b():\n    assert normalize_b('  HI ') == 'hi'\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "-C", str(root), "add", "."], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(root), "commit", "-m", "init"], check=True, capture_output=True)
        # Earlier commit migrates normalize_a from parse_old -> parse_new
        (root / "helper.py").write_text(
            "def parse_new(s):\n    return s.strip().lower()\n\n"
            "def parse_old(s):\n    return s\n\n"
            "def normalize_a(x):\n    return parse_new(x)\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "-C", str(root), "add", "helper.py"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(root), "commit", "-m", "migrate helper"], check=True, capture_output=True)

        res = UnifiedFastSpine().solve_with_verified_proposer(
            root,
            "normalize_b should behave like normalize_a",
            proposer_fn=None,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        assert "parse_new(y)" in (res["patched_files"].get("main.py") or "")


def test_python_pytest_probe_drives_blind_issue_zero_cost() -> None:
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        orig_py = "def check_quota(used: int, cap: int) -> bool:\n    return used < cap\n"
        (root / "quota.py").write_text(orig_py, encoding="utf-8")
        (root / "test_quota.py").write_text(
            "from quota import check_quota\n\n"
            "def test_quota_exact():\n    assert check_quota(5, 5) == True\n",
            encoding="utf-8",
        )
        # Issue prose has NO boundary hint words — relies on Step 0 pytest probe capturing AssertionError!
        res = UnifiedFastSpine().solve_with_verified_proposer(
            root,
            "check_quota fails in CI",
            proposer_fn=None,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        assert "used <= cap" in (res["patched_files"].get("quota.py") or "")
        assert (root / "quota.py").read_text(encoding="utf-8") == orig_py


def test_closed_keystone_distillation_flywheel_polyglot() -> None:
    """Propose (external proposer_fn) -> CoW Verify -> Distill -> $0 Replay on unseen Repo B."""
    with tempfile.TemporaryDirectory() as td:
        base = pathlib.Path(td)
        flywheel_file = base / "distill_flywheel.jsonl"

        # Repo A: external semantic proposer fixes novel 2-arg API migration `v1_encode(x)` -> `v2_encode(x, 2)`
        repo_a = base / "repo_a"
        repo_a.mkdir()
        (repo_a / "svc_a.py").write_text(
            "def v1_encode(v):\n    return v.strip()\n\n"
            "def v2_encode(v, ver):\n    return f'v{ver}:{v.strip()}'\n\n"
            "def clean_item(raw):\n    return v1_encode(raw)\n",
            encoding="utf-8",
        )
        (repo_a / "test_svc_a.py").write_text(
            "from svc_a import clean_item\n\n"
            "def test_clean():\n    assert clean_item('  abc ') == 'v2:abc'\n",
            encoding="utf-8",
        )

        def external_proposer(_ctx: dict) -> list[dict]:
            src = (repo_a / "svc_a.py").read_text(encoding="utf-8")
            return [{"patched_files": {"svc_a.py": src.replace("return v1_encode(raw)", "return v2_encode(raw, 2)")}}]

        spine = UnifiedFastSpine()
        res_a = spine.solve_with_verified_proposer(
            repo_a,
            "clean_item must migrate to v2 format",
            proposer_fn=external_proposer,
            apply_patch=False,
            distill_store_path=flywheel_file,
            timeout_s=15.0,
        )
        assert res_a["solved"] is True
        assert res_a["model_calls"] == 1
        assert res_a["distilled"] is True
        assert flywheel_file.is_file()

        # Repo B: completely separate repo (NO .git history, different fn/var names) solved at $0 (`proposer_fn=None`)!
        repo_b = base / "repo_b"
        repo_b.mkdir()
        orig_b = (
            "def v1_encode(v):\n    return v.strip()\n\n"
            "def v2_encode(v, ver):\n    return f'v{ver}:{v.strip()}'\n\n"
            "def handle_entry(payload):\n    return v1_encode(payload)\n"
        )
        (repo_b / "svc_b.py").write_text(orig_b, encoding="utf-8")
        (repo_b / "test_svc_b.py").write_text(
            "from svc_b import handle_entry\n\n"
            "def test_handle():\n    assert handle_entry('  xyz ') == 'v2:xyz'\n",
            encoding="utf-8",
        )
        res_b = spine.solve_with_verified_proposer(
            repo_b,
            "handle_entry must migrate to v2 format",
            proposer_fn=None,
            apply_patch=False,
            distill_store_path=flywheel_file,
            timeout_s=15.0,
        )
        assert res_b["solved"] is True
        assert res_b["model_calls"] == 0
        assert "v2_encode(payload, 2)" in (res_b["patched_files"].get("svc_b.py") or "")
        assert (repo_b / "svc_b.py").read_text(encoding="utf-8") == orig_b

        # And Harbor's `run_engine_on_tree` preserves `model_calls` and forwards `distill_store_path`
        res_harbor = run_engine_on_tree(
            repo_b,
            "handle_entry must migrate to v2 format",
            proposer_fn=None,
            distill_store_path=flywheel_file,
            timeout_s=15.0,
        )
        assert res_harbor["engine_pass"] is True
        assert res_harbor["model_calls"] == 0
        assert res_harbor["changed"]["modified"] == ["svc_b.py"]


def test_go_sibling_guard_and_arithmetic_zero_cost() -> None:
    """Go sibling early-return guard transfer + non-mutation via ContainerExecBridge at $0."""
    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / "repo"
        root.mkdir()
        (root / "go.mod").write_text("module example.com/guard\n\ngo 1.21\n", encoding="utf-8")
        (root / "pkg").mkdir()
        orig_go = (
            "package pkg\n\n"
            "func SumSafe(n int) int {\n"
            "\tif n <= 0 { return 0 }\n"
            "\treturn n * 2\n"
            "}\n\n"
            "func CountSafe(n int) int {\n"
            "\treturn n + 1\n"
            "}\n"
        )
        (root / "pkg" / "guard.go").write_text(orig_go, encoding="utf-8")
        (root / "pkg" / "guard_test.go").write_text(
            'package pkg\nimport "testing"\nfunc TestCountSafe(t *testing.T) { if CountSafe(-3) != 0 { t.Fatal("want 0") } }\n',
            encoding="utf-8",
        )
        fake_go = pathlib.Path(td) / "fake_go.sh"
        fake_go.write_text(
            "#!/usr/bin/env bash\n"
            "python3 -c \"import sys; s=open('pkg/guard.go').read(); idx=s.find('func CountSafe'); sys.exit(0 if idx>=0 and 'if n <= 0 { return 0 }' in s[idx:] else 1)\"\n",
            encoding="utf-8",
        )
        fake_go.chmod(0o755)
        tc = ceb.ContainerToolchain(workdir=str(root), go_exe=str(fake_go))
        br = ceb.ContainerExecBridge(workdir=str(root), host_root=root, exec_fn=_run_bash, toolchain=tc)
        with ceb.activate_bridge(br):
            res = spine.solve_with_verified_proposer(
                root,
                "CountSafe returns negative value when n <= 0",
                proposer_fn=None,
                apply_patch=False,
                timeout_s=10.0,
            )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        patched = res["patched_files"].get("pkg/guard.go") or ""
        assert "if n <= 0 { return 0 }" in patched.split("func CountSafe", 1)[1]
        assert (root / "pkg" / "guard.go").read_text(encoding="utf-8") == orig_go


def test_python_sibling_guard_zero_cost() -> None:
    """Python same-repo sibling 2-line early-return guard transfer at $0 without git history."""
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        orig_py = (
            "def safe_head(items):\n"
            "    if not items:\n"
            "        return None\n"
            "    return items[0]\n\n"
            "def safe_tail(items):\n"
            "    return items[-1]\n"
        )
        (root / "seq.py").write_text(orig_py, encoding="utf-8")
        (root / "test_seq.py").write_text(
            "from seq import safe_tail\n\n"
            "def test_empty_tail():\n"
            "    assert safe_tail([]) is None\n",
            encoding="utf-8",
        )
        res = UnifiedFastSpine().solve_with_verified_proposer(
            root,
            "safe_tail raises IndexError when items is empty",
            proposer_fn=None,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        patched = res["patched_files"].get("seq.py") or ""
        assert "if not items:" in patched.split("def safe_tail", 1)[1]
        assert (root / "seq.py").read_text(encoding="utf-8") == orig_py


def test_go_multiline_sibling_guard_zero_cost() -> None:
    """Go multi-line braced sibling guard transfer + non-mutation via ContainerExecBridge at $0."""
    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / "repo"
        root.mkdir()
        (root / "go.mod").write_text("module example.com/mlguard\n\ngo 1.21\n", encoding="utf-8")
        (root / "pkg").mkdir()
        orig_go = (
            "package pkg\n\n"
            "func SafeDouble(n int) int {\n"
            "\tif n < 0 {\n"
            "\t\treturn 0\n"
            "\t}\n"
            "\treturn n * 2\n"
            "}\n\n"
            "func SafeTriple(n int) int {\n"
            "\treturn n * 3\n"
            "}\n"
        )
        (root / "pkg" / "math.go").write_text(orig_go, encoding="utf-8")
        (root / "pkg" / "math_test.go").write_text(
            'package pkg\nimport "testing"\nfunc TestSafeTriple(t *testing.T) { if SafeTriple(-2) != 0 { t.Fatal("want 0") } }\n',
            encoding="utf-8",
        )
        fake_go = pathlib.Path(td) / "fake_go.sh"
        fake_go.write_text(
            "#!/usr/bin/env bash\n"
            "python3 -c \"import sys; s=open('pkg/math.go').read(); idx=s.find('func SafeTriple'); sys.exit(0 if idx>=0 and 'if n < 0 {' in s[idx:] and 'return 0' in s[idx:] else 1)\"\n",
            encoding="utf-8",
        )
        fake_go.chmod(0o755)
        tc = ceb.ContainerToolchain(workdir=str(root), go_exe=str(fake_go))
        br = ceb.ContainerExecBridge(workdir=str(root), host_root=root, exec_fn=_run_bash, toolchain=tc)
        with ceb.activate_bridge(br):
            res = spine.solve_with_verified_proposer(
                root,
                "SafeTriple returns negative value when n < 0",
                proposer_fn=None,
                apply_patch=False,
                timeout_s=10.0,
            )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        patched = res["patched_files"].get("pkg/math.go") or ""
        assert "if n < 0 {" in patched.split("func SafeTriple", 1)[1]
        assert (root / "pkg" / "math.go").read_text(encoding="utf-8") == orig_go


def test_python_traceback_exception_guard_zero_cost() -> None:
    """Traceback-grounded ZeroDivisionError & KeyError defensive guard synthesis at $0."""
    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        orig_py = (
            "def safe_pct(part: float, count: int) -> float:\n"
            "    scaled = part * 100.0\n"
            "    return round(scaled / count, 2)\n"
        )
        (root / "metrics.py").write_text(orig_py, encoding="utf-8")
        (root / "test_metrics.py").write_text(
            "from metrics import safe_pct\n\n"
            "def test_pct():\n"
            "    assert safe_pct(1.0, 4) == 25.0\n"
            "    assert safe_pct(3.0, 2) == 150.0\n"
            "    assert safe_pct(1.0, 0) == 0.0\n",
            encoding="utf-8",
        )
        res = spine.solve_with_verified_proposer(
            root,
            "safe_pct crashes on zero count",
            proposer_fn=None,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        patched_m = res["patched_files"].get("metrics.py") or ""
        assert ("if count == 0:" in patched_m) or ("if not count:" in patched_m)
        assert (root / "metrics.py").read_text(encoding="utf-8") == orig_py

    with tempfile.TemporaryDirectory() as td2:
        root2 = pathlib.Path(td2)
        orig_cfg = (
            "def read_port(cfg: dict) -> int:\n"
            "    raw = cfg['port']\n"
            "    return int(raw) if raw is not None else 0\n"
        )
        (root2 / "cfg.py").write_text(orig_cfg, encoding="utf-8")
        (root2 / "test_cfg.py").write_text(
            "from cfg import read_port\n\n"
            "def test_port():\n"
            "    assert read_port({'port': '8080'}) == 8080\n"
            "    assert read_port({'port': '9090', 'host': 'localhost'}) == 9090\n"
            "    assert read_port({'port': '443', 'tls': True}) == 443\n"
            "    assert read_port({'port': '3000', 'dev': True}) == 3000\n"
            "    assert read_port({}) == 0\n",
            encoding="utf-8",
        )
        res2 = spine.solve_with_verified_proposer(
            root2,
            "read_port crashes when port missing",
            proposer_fn=None,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res2["solved"] is True
        assert res2["model_calls"] == 0
        _cfg_patch = res2["patched_files"].get("cfg.py") or ((res2.get("result") or {}).get("result") or {}).get("unified_diff") or ""
        assert "cfg.get('port'" in _cfg_patch
        assert (root2 / "cfg.py").read_text(encoding="utf-8") == orig_cfg


def test_js_multiline_sibling_guard_zero_cost() -> None:
    """Live node JS multi-line sibling guard transfer at $0 with non-mutation."""
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        orig_js = (
            "function firstItem(items) {\n"
            "  if (!items || items.length === 0) {\n"
            "    return 'EMPTY_LIST';\n"
            "  }\n"
            "  return items[0];\n"
            "}\n\n"
            "function lastItem(items) {\n"
            "  return items[items.length - 1];\n"
            "}\n\n"
            "module.exports = { firstItem, lastItem };\n"
        )
        (root / "list.js").write_text(orig_js, encoding="utf-8")
        (root / "list.test.js").write_text(
            "const assert = require('assert');\n"
            "const { lastItem } = require('./list.js');\n"
            "assert.strictEqual(lastItem([]), 'EMPTY_LIST');\n"
            "assert.strictEqual(lastItem(['a', 'b']), 'b');\n",
            encoding="utf-8",
        )
        res = UnifiedFastSpine().solve_with_verified_proposer(
            root,
            "lastItem returns undefined instead of EMPTY_LIST when items is empty",
            proposer_fn=None,
            apply_patch=False,
            timeout_s=10.0,
        )
        assert res["solved"] is True
        assert res["model_calls"] == 0
        patched = res["patched_files"].get("list.js") or ""
        assert "EMPTY_LIST" in patched.split("function lastItem", 1)[1]
        assert (root / "list.js").read_text(encoding="utf-8") == orig_js


def test_unified_diff_and_search_replace_and_enriched_ctx() -> None:
    """solve_with_verified_proposer enriches ctx and accepts search_replace and unified_diff."""
    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        orig = (
            "def resolve_policy_mode(env_tag, strict_flag):\n"
            "    if env_tag == 'prod' and strict_flag:\n"
            "        return 'ENFORCE_LEGACY_V1'\n"
            "    if env_tag == 'stage':\n"
            "        return 'AUDIT_ONLY'\n"
            "    return 'PERMISSIVE'\n"
        )
        (root / "policy.py").write_text(orig, encoding="utf-8")
        (root / "test_policy.py").write_text(
            "from policy import resolve_policy_mode\n\n"
            "def test_policy_cases():\n"
            "    assert resolve_policy_mode('stage', False) == 'AUDIT_ONLY'\n"
            "    assert resolve_policy_mode('dev', False) == 'PERMISSIVE'\n"
            "    assert resolve_policy_mode('prod', True) == 'ENFORCE_STRICT_V2'\n",
            encoding="utf-8",
        )
        seen_ctx: dict[str, object] = {}

        def sr_proposer(ctx: dict) -> list[dict]:
            seen_ctx.update(ctx)
            return [
                {
                    "search_replace": [
                        {
                            "file": "policy.py",
                            "old": "        return 'ENFORCE_LEGACY_V1'",
                            "new": "        return 'ENFORCE_STRICT_V2'",
                        }
                    ]
                }
            ]

        res_sr = spine.solve_with_verified_proposer(
            root,
            "resolve_policy_mode emits wrong policy identifier in production",
            proposer_fn=sr_proposer,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res_sr["solved"] is True
        assert "policy.py" in (seen_ctx.get("file_excerpts") or {})
        assert "test_policy.py" in (seen_ctx.get("test_excerpts") or {})
        assert "AssertionError" in str(seen_ctx.get("failure_probe") or "") or "ENFORCE_STRICT_V2" in str(seen_ctx.get("failure_probe") or "")
        assert "'ENFORCE_STRICT_V2'" in res_sr["patched_files"]["policy.py"]
        assert (root / "policy.py").read_text(encoding="utf-8") == orig

        def udiff_proposer(ctx: dict) -> list[dict]:
            return [
                {
                    "unified_diff": (
                        "--- a/policy.py\n"
                        "+++ b/policy.py\n"
                        "@@ -1,5 +1,5 @@\n"
                        " def resolve_policy_mode(env_tag, strict_flag):\n"
                        "     if env_tag == 'prod' and strict_flag:\n"
                        "-        return 'ENFORCE_LEGACY_V1'\n"
                        "+        return 'ENFORCE_STRICT_V2'\n"
                        "     if env_tag == 'stage':\n"
                    )
                }
            ]

        res_ud = spine.solve_with_verified_proposer(
            root,
            "resolve_policy_mode emits wrong policy identifier in production",
            proposer_fn=udiff_proposer,
            apply_patch=False,
            timeout_s=15.0,
        )
        assert res_ud["solved"] is True
        assert "'ENFORCE_STRICT_V2'" in res_ud["patched_files"]["policy.py"]


def test_single_file_python_routes_via_container_bridge() -> None:
    """When ContainerExecBridge is active, even single-file Python patches route through the bridge."""
    import sys as _sys
    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td) / "repo"
        root.mkdir()
        orig = (
            "def build_header_tag(tag):\n"
            "    return f'LEGACY_HDR:{tag.strip()}'\n"
        )
        (root / "tags.py").write_text(orig, encoding="utf-8")
        (root / "test_tags.py").write_text(
            "import unittest\n"
            "from tags import build_header_tag\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_header(self):\n"
            "        self.assertEqual(build_header_tag('  alpha '), 'V2_HDR:alpha')\n"
            "        self.assertEqual(build_header_tag('BETA'), 'V2_HDR:BETA')\n",
            encoding="utf-8",
        )
        tc = ceb.ContainerToolchain(workdir=str(root), python_exe=_sys.executable, has_pytest=False)
        br = ceb.ContainerExecBridge(workdir=str(root), host_root=root, exec_fn=_run_bash, toolchain=tc)

        def py_proposer(_ctx: dict) -> list[dict]:
            return [{"search_replace": [{"file": "tags.py", "old": "LEGACY_HDR:", "new": "V2_HDR:"}]}]

        with ceb.activate_bridge(br):
            res = spine.solve_with_verified_proposer(
                root,
                "build_header_tag emits outdated LEGACY_HDR prefix",
                proposer_fn=py_proposer,
                apply_patch=False,
                timeout_s=15.0,
            )
        assert res["solved"] is True
        assert res["method"] == "VERIFIED_PROPOSER_CONTAINER_COW_V1"
        assert br.calls >= 2
        assert "V2_HDR:" in res["patched_files"]["tags.py"]
        assert (root / "tags.py").read_text(encoding="utf-8") == orig


def test_semantic_proposer_adapter_mock_http_and_distill() -> None:
    """OpenAI-compatible semantic_proposer_adapter_v1 works end-to-end with local mock server + distill."""
    import http.server
    import json
    import os
    import threading
    from canonical.eval.harbor.swebench_pro_v2_agent import load_proposer_fn_from_env

    payload_reply = json.dumps(
        {
            "candidates": [
                {
                    "search_replace": [
                        {
                            "file": "badge.py",
                            "old": "        return 'ROLE_GUEST_V1'",
                            "new": "        return f'ROLE_{role.upper()}_V2'",
                        }
                    ]
                }
            ]
        }
    )

    class _Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            _ = self.rfile.read(length)
            body = json.dumps({"choices": [{"message": {"content": payload_reply}}]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    thr = threading.Thread(target=srv.serve_forever, daemon=True)
    thr.start()
    prev_env = {k: os.environ.get(k) for k in ("BRAIN_PROPOSER_SPEC", "BRAIN_LLM_BASE_URL", "BRAIN_LLM_MODEL")}
    try:
        os.environ.pop("BRAIN_PROPOSER_SPEC", None)
        os.environ["BRAIN_LLM_BASE_URL"] = f"http://127.0.0.1:{port}/v1"
        os.environ["BRAIN_LLM_MODEL"] = "mock-coder-32b"
        fn = load_proposer_fn_from_env()
        assert fn is not None

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "repo"
            root.mkdir()
            distill_p = pathlib.Path(td) / "distill.jsonl"
            (root / "badge.py").write_text(
                "def format_badge(role, level):\n"
                "    if level >= 5:\n"
                "        return 'ROLE_GUEST_V1'\n"
                "    return f'LOW_{role}'\n",
                encoding="utf-8",
            )
            (root / "test_badge.py").write_text(
                "from badge import format_badge\n\n"
                "def test_badge():\n"
                "    assert format_badge('dev', 2) == 'LOW_dev'\n"
                "    assert format_badge('admin', 7) == 'ROLE_ADMIN_V2'\n"
                "    assert format_badge('ops', 5) == 'ROLE_OPS_V2'\n",
                encoding="utf-8",
            )
            res = UnifiedFastSpine().solve_with_verified_proposer(
                root,
                "format_badge returns stale guest identifier for high levels",
                proposer_fn=fn,
                apply_patch=False,
                distill_store_path=distill_p,
                timeout_s=15.0,
            )
            assert res["solved"] is True
            assert res["distilled"] is True
            assert res["model_calls"] >= 1
            assert distill_p.is_file()
            rows = [json.loads(line) for line in distill_p.read_text(encoding="utf-8").splitlines() if line.strip()]
            assert len(rows) >= 1 and rows[0]["adds"] == ["return f'ROLE_{role.upper()}_V2'"]
    finally:
        srv.shutdown()
        srv.server_close()
        for k, v in prev_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_multiturn_inspect_and_refine_with_loss_buckets() -> None:
    """Multi-turn inspect_files + grep_query + attempt_history feedback converges on Round 2."""
    from canonical.eval.harbor.swebench_pro_v2_agent import summarize_loss_buckets

    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "config_defaults.py").write_text("DEFAULT_QUOTA_CODE = 'QUOTA_TIER_9'\n", encoding="utf-8")
        (root / "quota.py").write_text(
            "def pick_quota_code(tier):\n"
            "    if tier == 'enterprise':\n"
            "        return 'QUOTA_OLD_0'\n"
            "    return 'QUOTA_FREE'\n",
            encoding="utf-8",
        )
        (root / "test_quota.py").write_text(
            "from quota import pick_quota_code\n\n"
            "def test_quota():\n"
            "    assert pick_quota_code('free') == 'QUOTA_FREE'\n"
            "    assert pick_quota_code('enterprise') == 'QUOTA_TIER_9'\n",
            encoding="utf-8",
        )

        seen_rounds: list[dict] = []

        def mt_proposer(ctx: dict) -> list[dict]:
            seen_rounds.append(dict(ctx))
            if ctx.get("round") == 1:
                return [
                    {
                        "inspect_files": ["config_defaults.py"],
                        "grep_query": "DEFAULT_QUOTA_CODE",
                        "search_replace": [
                            {"file": "quota.py", "old": "'QUOTA_OLD_0'", "new": "'QUOTA_WRONG'"}
                        ],
                    }
                ]
            inspected = (ctx.get("inspected_files") or {}).get("config_defaults.py", "")
            assert "QUOTA_TIER_9" in inspected
            assert any("DEFAULT_QUOTA_CODE" in g for g in (ctx.get("grep_results") or []))
            assert (ctx.get("attempt_history") or [{}])[0].get("loss_bucket") == "FAILED_TARGET_TEST"
            return [
                {
                    "search_replace": [
                        {"file": "quota.py", "old": "'QUOTA_OLD_0'", "new": "'QUOTA_TIER_9'"}
                    ]
                }
            ]

        res = spine.solve_with_verified_proposer(
            root,
            "pick_quota_code enterprise branch returns stale quota code",
            proposer_fn=mt_proposer,
            apply_patch=False,
            max_proposer_rounds=3,
            timeout_s=15.0,
        )
        assert res["solved"] is True
        assert res["loss_bucket"] == "SOLVED"
        assert res["rounds_used"] == 2
        assert len(seen_rounds) == 2
        assert "'QUOTA_TIER_9'" in res["patched_files"]["quota.py"]

        # Neighbor-breaking candidate in a fresh repo must fail closed with loss_bucket == "BROKE_NEIGHBOR"
        with tempfile.TemporaryDirectory() as td_nb:
            root_nb = pathlib.Path(td_nb)
            (root_nb / "discount.py").write_text(
                "def calc_discount(tier):\n"
                "    if tier == 'vip':\n"
                "        return 'DISC_OLD_10'\n"
                "    return 'DISC_STD_0'\n",
                encoding="utf-8",
            )
            (root_nb / "test_discount.py").write_text(
                "from discount import calc_discount\n\n"
                "def test_vip_tier():\n"
                "    assert calc_discount('vip') == 'DISC_VIP_30'\n",
                encoding="utf-8",
            )
            (root_nb / "test_discount_neighbor.py").write_text(
                "from discount import calc_discount\n\n"
                "def test_std_tier():\n"
                "    assert calc_discount('std') == 'DISC_STD_0'\n",
                encoding="utf-8",
            )

            def neighbor_breaker(ctx: dict) -> list[dict]:
                if ctx.get("round") == 1:
                    return [
                        {
                            "patched_files": {
                                "discount.py": (
                                    "def calc_discount(tier):\n"
                                    "    return 'DISC_VIP_30'\n"
                                )
                            }
                        }
                    ]
                return []

            res_nb = spine.solve_with_verified_proposer(
                root_nb,
                "calc_discount vip tier returns old code",
                proposer_fn=neighbor_breaker,
                apply_patch=False,
                max_proposer_rounds=2,
                timeout_s=15.0,
            )
            assert res_nb["solved"] is False
            assert res_nb["loss_bucket"] == "BROKE_NEIGHBOR"

        summary = summarize_loss_buckets([
            {"loss_bucket": "SOLVED", "engine_pass": True},
            {"loss_bucket": res_nb["loss_bucket"], "engine_pass": False},
        ])
        assert summary["total"] == 2 and summary["solved"] == 1
        assert summary["buckets"]["BROKE_NEIGHBOR"] == 1


def test_repograph_jit_memrl_wiring_in_fast_spine() -> None:
    """RepoGraph ego-slice + JITDomainCompiler + MemRL/Engram automatically feed UnifiedFastSpine & prompt."""
    from canonical.eval.harbor.semantic_proposer_adapter_v1 import build_prompt_messages

    spine = UnifiedFastSpine()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "pricing").mkdir()
        (root / "api").mkdir()
        (root / "pricing" / "__init__.py").write_text("", encoding="utf-8")
        (root / "api" / "__init__.py").write_text("", encoding="utf-8")
        (root / "pricing" / "core.py").write_text(
            "def compute_rebate(cents: int, vip: bool = False) -> int:\n"
            "    if cents < 0:\n"
            "        return 0\n"
            "    if vip:\n"
            "        return max(0, cents - 50)\n"
            "    return max(0, cents - 50)\n",
            encoding="utf-8",
        )
        (root / "api" / "checkout.py").write_text(
            "from pricing.core import compute_rebate\n\n"
            "def checkout_final(cents: int, vip: bool = False) -> int:\n"
            "    return compute_rebate(cents, vip=vip)\n",
            encoding="utf-8",
        )
        (root / "test_checkout.py").write_text(
            "from api.checkout import checkout_final\n\n"
            "def test_checkout_rebate():\n"
            "    assert checkout_final(500, vip=True) == 400\n"
            "    assert checkout_final(250, vip=True) == 150\n"
            "    assert checkout_final(30, vip=True) == 0\n"
            "    assert checkout_final(200, vip=False) == 150\n"
            "    assert checkout_final(0, vip=False) == 0\n",
            encoding="utf-8",
        )

        captured_ctx: list[dict] = []

        def cross_file_proposer(ctx: dict) -> list[dict]:
            captured_ctx.append(ctx)
            msgs = build_prompt_messages(ctx)
            assert "RepoGraph Causal Ego-Slice" in msgs[1]["content"]
            assert "JIT Repo Grammar Symbols" in msgs[1]["content"]
            return [
                {
                    "search_replace": [
                        {
                            "file": "pricing/core.py",
                            "old": "    if vip:\n        return max(0, cents - 50)",
                            "new": "    if vip:\n        return max(0, cents - 100)",
                        }
                    ]
                }
            ]

        res = spine.solve_with_verified_proposer(
            root,
            "checkout_final vip branch subtracts 50 instead of 100",
            proposer_fn=cross_file_proposer,
            apply_patch=False,
            max_proposer_rounds=2,
            timeout_s=15.0,
        )
        assert res["solved"] is True
        assert res["repograph_nodes"] >= 1
        assert res["jit_symbols_count"] >= 1
        assert "pricing/core.py" in res["patched_files"]
        assert captured_ctx and "pricing/core.py" in captured_ctx[0]["localized_files"]
        recalled = spine._memrl_utility_table.rank("python", "checkout_final vip branch subtracts 50", top_k=3, min_q=0.5)
        assert len(recalled) >= 1


def test_open_model_solve_universal_repo_dir_and_ui_mixture() -> None:
    """open_model().solve_universal routes repo_dir through UnifiedFastSpine and UI through MixtureOfGrounding."""
    from canonical.runtime.brain_unified_model_v1 import open_model
    from canonical.swe_kernel.universal_computer_agent_v1 import UniversalComputerAgent

    model = open_model()
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        (root / "ops.py").write_text(
            "def apply_fee(val: int) -> int:\n    return val + 5\n",
            encoding="utf-8",
        )
        (root / "test_ops.py").write_text(
            "from ops import apply_fee\n\ndef test_fee():\n    assert apply_fee(10) == 20\n",
            encoding="utf-8",
        )

        def fee_proposer(_ctx: dict) -> list[dict]:
            return [{"search_replace": [{"file": "ops.py", "old": "return val + 5", "new": "return val + 10"}]}]

        sw_res = model.solve_universal({
            "repo_dir": str(root),
            "issue_text": "apply_fee should add 10 instead of 5",
            "proposer_fn": fee_proposer,
            "apply_patch": False,
        })
        assert sw_res["kind"] == "swe"
        assert sw_res["repaired"] is True
        assert "ops.py" in sw_res["patched_files"]

    agent = UniversalComputerAgent()
    obs = {
        "a11y_nodes": [{"id": "nav_home", "name": "Home", "bbox": [10, 10, 80, 40], "interactable": True}],
        "ocr_spans": [{"text": "Billing", "bbox": [100, 10, 180, 40], "confidence": 0.95}],
        "omniparser_elements": [{"id": "btn_submit_invoice", "caption": "Submit Invoice button", "bbox": [200, 300, 340, 340], "interactable": True, "confidence": 0.98}],
    }
    g = agent.ground_ui_mixture("click submit invoice button", obs, app="erp")
    assert g["grounded"] is True
    assert g["best"]["channel"] == "visual_omniparser"
    assert g["best"]["center"] == (270.0, 320.0)
    assert set(g["channels_seen"]) == {"structural_axdom", "textual_ocr", "visual_omniparser"}

    r1 = agent.darwinian_memory.record("erp", "click submit invoice button", [{"action": "click", "target": "btn_submit_invoice"}], verified=True)
    assert r1["pruned"] is False and r1["fitness"] > 0.5
    assert agent.darwinian_memory.recall("erp", "click submit invoice button") is not None

    # Repeated failures decay & prune low-fitness procedures
    agent.darwinian_memory.record("erp", "broken flow", [{"action": "click", "target": "missing"}], verified=False)
    r_prune = agent.darwinian_memory.record("erp", "broken flow", [{"action": "click", "target": "missing"}], verified=False)
    assert r_prune["pruned"] is True
    assert agent.darwinian_memory.recall("erp", "broken flow") is None

    ui_res = model.solve_universal({
        "kind": "ui",
        "instruction": "Submit Invoice",
        "omniparser_elements": obs["omniparser_elements"],
        "ocr_spans": obs["ocr_spans"],
    })
    assert ui_res.get("mixture_grounding", {}).get("grounded") is True


if __name__ == "__main__":
    _ran = 0
    for _fn_name, _fn_obj in list(globals().items()):
        if _fn_name.startswith("test_") and callable(_fn_obj):
            _fn_obj()
            _ran += 1
    print(f"{_ran}/{_ran} PASS")
