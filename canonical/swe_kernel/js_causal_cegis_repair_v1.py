"""Polyglot JavaScript / Node.js Causal CEGIS Repair Engine (Zero Runtime Model Calls).

Uses native Node.js (`node` + V8 stack traces + `NODE_V8_COVERAGE` bytecode coverage) for
deterministic fault localization, paired with:
  1. JS Null/Undefined Guard & Optional-Chaining synthesis (`TypeError` causal repair);
  2. Universal JS Boolean-Guard, Operator, Boundary & Scope-Option Habitation CEGIS;
  3. Bidirectional FST Lens synthesis (reusing `reverse_tomography_algebra_v1`);
  4. Polyglot L2 skill crystallization into `ExternalCausalLawStore`.

Strictly 0 external model calls and 0 external npm dependencies required.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Mapping, Sequence


_V8_FRAME_RE = re.compile(r"at\s+(?:([A-Za-z0-9_$.<>]+)\s+)?\(?([^\s():]+?\.[cm]?[jt]s):(\d+):(\d+)\)?")
_REQUIRE_RE = re.compile(r"""(?:require\(\s*['"]([^'"]+)['"]\s*\)|from\s+['"]([^'"]+)['"])""")
_TYPEERR_PROP_RE = re.compile(r"Cannot read propert(?:y|ies) of (null|undefined)\s*\(reading ['\"]([^'\"]+)['\"]\)")

# Minimal zero-dependency CommonJS `tap` test shim used ONLY when `node_modules/tap` is absent!
_TAP_SHIM_JS = r"""'use strict'
const assert = require('assert')
let _failures = 0
let _total = 0

function makeT(prefix) {
  const t = {
    equal(a, b, msg) {
      _total++
      try { assert.strictEqual(a, b, msg) }
      catch (e) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'actual=', a, 'expected=', b); }
    },
    strictEqual(a, b, msg) { t.equal(a, b, msg) },
    not(a, b, msg) {
      _total++
      try { assert.notStrictEqual(a, b, msg) }
      catch (e) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'unexpected=', a); }
    },
    same(a, b, msg) {
      _total++
      try { assert.deepStrictEqual(a, b, msg) }
      catch (e) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'actual=', a, 'expected=', b); }
    },
    strictSame(a, b, msg) { t.same(a, b, msg) },
    ok(v, msg) {
      _total++
      if (!v) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'expected truthy, got=', v); }
    },
    notOk(v, msg) {
      _total++
      if (v) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'expected falsy, got=', v); }
    },
    throws(fn, err, msg) {
      _total++
      try {
        if (typeof err === 'string' && msg === undefined) { assert.throws(fn) }
        else { assert.throws(fn, err, msg) }
      }
      catch (e) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'did not throw'); }
    },
    doesNotThrow(fn, msg) {
      _total++
      try { assert.doesNotThrow(fn, msg) }
      catch (e) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'threw:', e && e.message); }
    },
    match(found, wanted, msg) {
      _total++
      try {
        if (wanted instanceof RegExp) { assert.match(String(found), wanted, msg) }
        else if (wanted && typeof wanted === 'object' && found && typeof found === 'object') {
          for (const k of Object.keys(wanted)) {
            if (wanted[k] instanceof RegExp) assert.match(String(found[k]), wanted[k], msg)
            else assert.deepStrictEqual(found[k], wanted[k], msg)
          }
        } else { assert.strictEqual(found, wanted, msg) }
      } catch (e) { _failures++; console.error('TAP_FAIL:', prefix, msg || '', 'match failed'); }
    },
    plan() {},
    end() {},
    comment() {},
    test(name, opts, fn) {
      if (typeof opts === 'function') { fn = opts; }
      if (typeof fn !== 'function') return Promise.resolve()
      const sub = makeT((prefix ? prefix + ' > ' : '') + name)
      try {
        const r = fn(sub)
        if (r && typeof r.then === 'function') {
          return r.catch(err => { _failures++; console.error('TAP_ERR:', name, err && err.stack || err) })
        }
      } catch (err) {
        _failures++
        console.error('TAP_ERR:', name, err && err.stack || err)
      }
      return Promise.resolve()
    },
  }
  return t
}

const rootT = makeT('')
process.on('beforeExit', () => {
  if (_failures > 0) {
    console.error('TAP_SUMMARY: total=' + _total + ' failures=' + _failures)
    process.exitCode = 1
  }
})
module.exports = rootT
"""


def _find_node() -> str | None:
    return shutil.which("node")


def _ensure_tap_shim_dir() -> pathlib.Path:
    d = pathlib.Path(tempfile.gettempdir()) / "_brain_js_node_path"
    tap_dir = d / "tap"
    tap_idx = tap_dir / "index.js"
    if not tap_idx.is_file() or tap_idx.read_text(encoding="utf-8", errors="replace") != _TAP_SHIM_JS:
        tap_dir.mkdir(parents=True, exist_ok=True)
        tap_idx.write_text(_TAP_SHIM_JS, encoding="utf-8")
    return d


def run_js_test(
    repo_root: str | pathlib.Path,
    test_file: str,
    *,
    timeout_s: int = 12,
    collect_v8_coverage: bool = False,
) -> dict[str, Any]:
    """Run a JS/Node.js test file and parse V8 stack frames, error class, and optional V8 line coverage."""
    node = _find_node()
    if not node:
        return {"passed": False, "reason": "NO_NODE_RUNTIME", "model_calls": 0}

    root = pathlib.Path(repo_root).resolve()
    t0 = time.monotonic()
    env = dict(os.environ)
    if not (root / "node_modules" / "tap").exists():
        shim_dir = str(_ensure_tap_shim_dir())
        prev_np = env.get("NODE_PATH", "")
        env["NODE_PATH"] = f"{prev_np}{os.pathsep}{shim_dir}" if prev_np else shim_dir

    cov_td = tempfile.TemporaryDirectory(prefix="brain_v8cov_") if collect_v8_coverage else None
    if cov_td is not None:
        env["NODE_V8_COVERAGE"] = cov_td.name

    try:
        test_path = (root / test_file).resolve()
        use_node_test = False
        is_ts = test_file.endswith((".ts", ".mts", ".cts"))
        try:
            txt = test_path.read_text(encoding="utf-8", errors="replace")
            use_node_test = ("node:test" in txt) or ("require('node:test')" in txt)
            if ".ts'" in txt or '.ts"' in txt:
                is_ts = True
        except OSError:
            pass
        cmd = [node]
        if is_ts:
            cmd.extend(["--experimental-strip-types", "--no-warnings"])
        if use_node_test:
            cmd.append("--test")
        cmd.append(test_file)
        try:
            cp = subprocess.run(cmd, cwd=str(root), env=env, capture_output=True, text=True, timeout=timeout_s)
        except subprocess.TimeoutExpired:
            return {"passed": False, "returncode": 124, "reason": "TIMEOUT", "frames": [], "executed_lines": {}, "model_calls": 0}

        comb = cp.stdout + "\n" + cp.stderr
        frames: list[dict[str, Any]] = []
        for m in _V8_FRAME_RE.finditer(comb):
            raw_f = m.group(2)
            try:
                rel = pathlib.Path(raw_f).resolve().relative_to(root).as_posix()
            except Exception:
                continue
            frames.append(
                {"func": m.group(1) or "", "file": rel, "line": int(m.group(3)), "col": int(m.group(4))}
            )

        err_kind = ""
        err_prop = ""
        m_te = _TYPEERR_PROP_RE.search(comb)
        if m_te:
            err_kind = "NULL_PROP_DEREF"
            err_prop = m_te.group(2)
        elif "TypeError:" in comb:
            err_kind = "TYPE_ERROR"
        elif "RangeError:" in comb:
            err_kind = "RANGE_ERROR"
        elif "ReferenceError:" in comb:
            err_kind = "REFERENCE_ERROR"
        elif "TAP_FAIL:" in comb or "AssertionError" in comb:
            err_kind = "ASSERTION_FAIL"

        # Parse V8 bytecode coverage -> executed line numbers per repo `.js` file
        executed_lines: dict[str, set[int]] = {}
        if cov_td is not None:
            for jf in pathlib.Path(cov_td.name).glob("*.json"):
                try:
                    data = json.loads(jf.read_text(encoding="utf-8"))
                except Exception:
                    continue
                for res in data.get("result") or ():
                    url = str(res.get("url") or "")
                    if not url.startswith("file://"):
                        continue
                    fp = pathlib.Path(url[len("file://") :])
                    try:
                        rel = fp.resolve().relative_to(root).as_posix()
                    except Exception:
                        continue
                    if rel.startswith("node_modules/") or rel == test_file:
                        continue
                    try:
                        src = fp.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue
                    # Precompute newline offsets
                    nl_pos = [0]
                    idx = 0
                    while True:
                        ni = src.find("\n", idx)
                        if ni == -1:
                            break
                        nl_pos.append(ni + 1)
                        idx = ni + 1
                    import bisect
                    hit_lines = executed_lines.setdefault(rel, set())
                    for fn_cov in res.get("functions") or ():
                        for rng in fn_cov.get("ranges") or ():
                            if int(rng.get("count") or 0) <= 0:
                                continue
                            s_off = int(rng.get("startOffset") or 0)
                            e_off = int(rng.get("endOffset") or s_off)
                            ln_s = bisect.bisect_right(nl_pos, s_off)
                            ln_e = bisect.bisect_right(nl_pos, max(s_off, e_off - 1))
                            for ln_i in range(ln_s, min(ln_e + 1, len(nl_pos) + 1)):
                                hit_lines.add(ln_i)

        tap_fails = [
            ln for ln in comb.splitlines()
            if "TAP_FAIL:" in ln or "TAP_ERR:" in ln or re.match(r"^\s*not ok\s+\d+", ln)
        ]
        m_sum = re.search(r"TAP_SUMMARY:\s+total=(\d+)\s+failures=(\d+)", comb)
        m_tape = re.search(r"^#\s+fail\s+(\d+)", comb, re.M)
        if m_sum:
            failure_count = int(m_sum.group(2))
        elif m_tape:
            failure_count = int(m_tape.group(1))
        else:
            failure_count = len(tap_fails) if tap_fails else (0 if cp.returncode == 0 else 1)
        if not err_kind and failure_count > 0:
            err_kind = "ASSERTION_FAIL"
        passed = (cp.returncode == 0) and (failure_count == 0) and ("AssertionError" not in comb)
        return {
            "passed": passed,
            "returncode": int(cp.returncode),
            "failure_count": failure_count,
            "err_kind": err_kind,
            "err_prop": err_prop,
            "frames": frames,
            "tap_fails": tap_fails[:12],
            "executed_lines": {k: sorted(v) for k, v in executed_lines.items()},
            "stdout_tail": cp.stdout[-600:],
            "stderr_tail": cp.stderr[-600:],
            "elapsed_ms": int((time.monotonic() - t0) * 1000),
            "model_calls": 0,
        }
    finally:
        if cov_td is not None:
            cov_td.cleanup()


def _discover_js_target_files(
    root: pathlib.Path, test_file: str, base: Mapping[str, Any]
) -> list[str]:
    """Order candidate editable `.js` source files by V8 crash frames -> stem match -> direct `require()` -> V8 coverage."""
    crash_ordered: list[str] = []
    other_ordered: list[str] = []

    def _valid(rel: str) -> bool:
        p = root / rel
        if not p.is_file():
            return False
        if rel == test_file or rel.startswith(("test/", "tests/", "node_modules/")):
            return False
        return True

    # 1. V8 crash stack frames (highest precision!)
    for fr in base.get("frames") or ():
        rel = str(fr.get("file") or "")
        if _valid(rel) and rel not in crash_ordered:
            crash_ordered.append(rel)

    def _add_other(rel: str) -> None:
        if _valid(rel) and rel not in crash_ordered and rel not in other_ordered:
            other_ordered.append(rel)

    # 2. Direct relative `require(...)` / `import ... from '...'` from `test_file`
    tf_p = root / test_file
    if tf_p.is_file():
        txt = tf_p.read_text(encoding="utf-8", errors="replace")
        for m in _REQUIRE_RE.finditer(txt):
            spec = m.group(1) or m.group(2) or ""
            if not spec.startswith("."):
                continue
            cand_base = (tf_p.parent / spec).resolve()
            for cand in (
                cand_base,
                cand_base.with_suffix(".js"),
                cand_base.with_suffix(".ts"),
                cand_base / "index.js",
                cand_base / "index.ts",
            ):
                if cand.is_file():
                    try:
                        _add_other(cand.relative_to(root).as_posix())
                    except Exception:
                        pass
                    break

    # 3. Remaining files executed in V8 coverage
    for rel in sorted((base.get("executed_lines") or {}).keys()):
        _add_other(rel)

    # Prioritize exact filename-stem matches with `test_file` (e.g. `test/parse.js` -> `lib/parse.js`)
    # ahead of auxiliary utilities directly imported by the test harness!
    test_stem = pathlib.Path(test_file).stem.lower().replace(".test", "").replace(".spec", "")
    other_ordered.sort(key=lambda rel: (0 if pathlib.Path(rel).stem.lower() == test_stem else 1))

    return crash_ordered + other_ordered


def _mine_repo_js_bool_methods(root: pathlib.Path) -> list[str]:
    """Codebase-Internal JS/TS Type-Habitation: mine frequent 1-arg boolean predicate methods in repo files."""
    counts: collections.Counter[str] = collections.Counter()
    skip_m = {"log", "error", "warn", "push", "pop", "join", "split", "map", "forEach", "slice", "replace", "match"}
    for pat in ("*.js", "*.ts"):
        for fp in sorted(root.rglob(pat)):
            rel = fp.relative_to(root).as_posix()
            if rel.startswith(("test/", "tests/", "node_modules/", ".git/")):
                continue
            try:
                txt = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for m in re.finditer(r"(?:if\s*\([^)]*|&&\s*|\|\|\s*)!?[A-Za-z0-9_$\[\]\)\.]+\.([a-z][A-Za-z0-9_]{2,})\([^,()]{1,40}\)", txt):
                meth = m.group(1)
                if meth not in skip_m:
                    counts[meth] += 1
    return [m for m, _ in counts.most_common(4)]


_JS_VM_BATCH_RUNNER = r"""'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const Module = require('module');

const payload = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const rootDir = payload.root;
const targetAbs = path.resolve(rootDir, payload.target_file);
const testAbs = path.resolve(rootDir, payload.test_file);
const testSrc = fs.readFileSync(testAbs, 'utf8');
const testDir = path.dirname(testAbs);
const targetDir = path.dirname(targetAbs);
const perMs = payload.per_cand_ms || 35;
const totalBudgetMs = payload.total_budget_ms || 3500;
const startTs = Date.now();
const cands = payload.candidates || [];

const testScript = new vm.Script('(function(exports, require, module, __filename, __dirname){\n' + testSrc + '\n})(__t_args[0], __t_args[1], __t_args[2], __t_args[3], __t_args[4]);', { filename: testAbs });
const baseReqForTarget = Module.createRequire(targetAbs);
const baseReqForTest = Module.createRequire(testAbs);

function evalOne(candSrc) {
  let assertsPassed = 0;
  let assertsFailed = 0;
  try {
    const modScript = new vm.Script('(function(exports, require, module, __filename, __dirname){\n' + candSrc + '\n})(__m_args[0], __m_args[1], __m_args[2], __m_args[3], __m_args[4]);', { filename: targetAbs });
    const cMod = { exports: {} };
    const origConsole = {
      log() {}, warn() {}, error() {}, info() {},
      assert(cond) {
        if (cond) { assertsPassed++; }
        else { assertsFailed++; }
      },
    };
    let userAssert = origConsole.assert;
    const proxiedConsole = new Proxy(origConsole, {
      set(obj, prop, val) {
        if (prop === 'assert' && typeof val === 'function') {
          userAssert = function(cond) {
            if (cond) { assertsPassed++; }
            else { assertsFailed++; }
          };
          return true;
        }
        obj[prop] = val;
        return true;
      },
      get(obj, prop) {
        if (prop === 'assert') return userAssert;
        return obj[prop];
      }
    });
    const customRequire = function(id) {
      if (id && (id.startsWith('.') || id.startsWith('/'))) {
        try {
          const resolved = baseReqForTest.resolve(id);
          if (resolved === targetAbs) return cMod.exports;
        } catch (_) {}
      }
      return baseReqForTest(id);
    };
    customRequire.resolve = baseReqForTest.resolve;
    const tMod = { exports: {} };
    const ctxObj = {
      console: proxiedConsole,
      __m_args: [cMod.exports, baseReqForTarget, cMod, targetAbs, targetDir],
      __t_args: [tMod.exports, customRequire, tMod, testAbs, testDir],
      Math, Number, String, Boolean, Array, Object, Set, Map, RegExp, Date, JSON,
      Error, TypeError, RangeError, ReferenceError, SyntaxError,
      parseInt, parseFloat, isNaN, isFinite, Infinity, NaN, undefined,
      BigInt, Symbol, Float64Array, Int32Array, Uint8Array, ArrayBuffer,
      encodeURIComponent, decodeURIComponent, Buffer,
    };
    ctxObj.globalThis = ctxObj;
    const ctx = vm.createContext(ctxObj);
    modScript.runInContext(ctx, { timeout: perMs });
    testScript.runInContext(ctx, { timeout: perMs });
    if (assertsFailed > 0) return { passed: false, asserts_passed: assertsPassed, err: 'assert_fail' };
    return { passed: true, asserts_passed: assertsPassed };
  } catch (e) {
    return { passed: false, asserts_passed: assertsPassed, err: String(e && e.message || e).slice(0, 80) };
  }
}

const baseRes = evalOne(payload.orig_src);
const baseScore = baseRes.err && baseRes.err.includes('timed out') ? -1 : baseRes.asserts_passed;
let passedIdx = -1;
let testedCount = 0;
const improving = [];
for (let i = 0; i < cands.length; i++) {
  if ((Date.now() - startTs) > totalBudgetMs) break;
  testedCount++;
  const r = evalOne(cands[i]);
  if (r.passed) {
    passedIdx = i;
    break;
  }
  if (r.asserts_passed > baseScore) {
    improving.push([i, r.asserts_passed]);
  }
}
process.stdout.write(JSON.stringify({
  base_passed: baseRes.passed,
  base_asserts: baseRes.asserts_passed,
  passed_idx: passedIdx,
  tested: testedCount,
  improving: improving.sort((a, b) => b[1] - a[1]).slice(0, 64),
}));
"""


def _can_use_js_vm_batch(root: pathlib.Path, rf: str, test_file: str) -> bool:
    """Fast sync CommonJS eligibility check for the in-process Node VM batch evaluator."""
    if not rf.endswith(".js") or test_file.endswith((".ts", ".mts", ".cts", ".mjs")):
        return False
    try:
        t_txt = (root / test_file).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    if any(k in t_txt for k in ("node:test", "require('tap')", 'require("tap")', "require('tape')", 'require("tape")', "async ", "setTimeout", "setInterval", "process.exit", "import ", "assert.throws", "instanceof ")):
        return False
    return True


def _batch_eval_js_candidates_vm(
    root: pathlib.Path,
    rf: str,
    test_file: str,
    orig_src: str,
    cand_srcs: Sequence[str],
    *,
    per_cand_ms: int = 120,
    total_timeout_s: float = 12.0,
) -> dict[str, Any] | None:
    """Evaluate hundreds of JS candidates in ONE Node.js process via isolated `vm.Script` contexts."""
    node = _find_node()
    if not node or not cand_srcs:
        return None
    runner_p = pathlib.Path(tempfile.gettempdir()) / "_brain_js_vm_batch_v1.js"
    if not runner_p.is_file() or runner_p.read_text(encoding="utf-8", errors="replace") != _JS_VM_BATCH_RUNNER:
        runner_p.write_text(_JS_VM_BATCH_RUNNER, encoding="utf-8")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tf:
        json.dump(
            {
                "root": str(root),
                "target_file": rf,
                "test_file": test_file,
                "orig_src": orig_src,
                "candidates": list(cand_srcs),
                "per_cand_ms": per_cand_ms,
                "total_budget_ms": int(max(1200, (total_timeout_s - 0.6) * 1000)),
            },
            tf,
        )
        payload_p = tf.name
    try:
        cp = subprocess.run(
            [node, str(runner_p), payload_p],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=max(2.0, total_timeout_s),
        )
        if cp.returncode == 0 and cp.stdout.strip():
            return json.loads(cp.stdout)
    except Exception:
        return None
    finally:
        try:
            os.unlink(payload_p)
        except OSError:
            pass
    return None


def _mine_js_scope_identifiers(source: str) -> tuple[list[str], list[str]]:
    """Extract in-scope parameter/local variable identifiers and array/string-like variables in `source`."""
    _JS_KW = frozenset({
        "const", "let", "var", "function", "return", "if", "else", "for", "while", "do",
        "switch", "case", "break", "continue", "default", "try", "catch", "finally", "throw",
        "new", "typeof", "instanceof", "in", "of", "true", "false", "null", "undefined",
        "this", "class", "extends", "super", "import", "export", "from", "as", "async", "await",
        "Math", "Number", "String", "Boolean", "Array", "Object", "Set", "Map", "RegExp", "Date",
        "JSON", "Error", "Infinity", "NaN", "parseInt", "parseFloat", "isNaN", "isFinite",
        "console", "module", "exports", "require", "length", "push", "pop", "shift", "unshift",
        "slice", "splice", "split", "join", "map", "filter", "reduce", "forEach", "sort",
        "reverse", "includes", "indexOf", "lastIndexOf", "toLowerCase", "toUpperCase", "trim",
        "replace", "match", "test", "startsWith", "endsWith", "charAt", "charCodeAt", "fromCharCode",
        "keys", "values", "entries", "from", "isArray", "abs", "min", "max", "floor", "ceil",
        "round", "trunc", "sqrt", "pow", "log", "sign", "toString", "valueOf", "concat", "flat",
        "some", "every", "find", "findIndex", "fill", "size", "has", "add", "get", "set", "delete",
    })
    vars_ordered: list[str] = []
    seen_v: set[str] = set()

    def _add_v(v: str) -> None:
        if v and v not in _JS_KW and v not in seen_v and re.match(r"^[A-Za-z_$][A-Za-z0-9_$]*$", v):
            seen_v.add(v)
            vars_ordered.append(v)

    # 1. Function parameters (`(a, b) =>` or `function f(a, b)`)
    for m_p in re.finditer(r"(?:function\s*[A-Za-z0-9_$]*\s*|=>\s*|\bconst\s+[A-Za-z0-9_$]+\s*=\s*)\(([^()]{1,120})\)", source):
        for raw_p in m_p.group(1).split(","):
            p = raw_p.strip().lstrip(".").split("=")[0].strip()
            _add_v(p)
    # 2. Variable & loop declarations (`let/const/var a = 0, b = [], c;`, `for (const x of ...)`)
    for m_d in re.finditer(r"\b(?:let|const|var)\s+([^\n;]{1,140})", source):
        decl_str = m_d.group(1)
        # Strip array/object literals & calls before splitting on commas so `var fact = [], i = 0` yields BOTH `fact` and `i`!
        cleaned = re.sub(r"\[[^\]]*\]|\{[^}]*\}|\([^)]*\)|'[^']*'|\"[^\"]*\"", "", decl_str)
        for seg in cleaned.split(","):
            seg_s = seg.strip().split("=")[0].strip()
            if seg_s and " " not in seg_s:
                _add_v(seg_s)
    for m_for in re.finditer(r"\bfor\s*\(\s*(?:let|const|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s+(?:of|in)\b", source):
        _add_v(m_for.group(1))
    # 3. Arrow single-param (`x =>`)
    for m_ap in re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*=>", source):
        _add_v(m_ap.group(1))

    # Identify likely array/string collections (used with `.length`, `[...]`, `of `, `.map`, `.filter`, `.reduce`, `.push`)
    seq_vars: list[str] = []
    for v in vars_ordered:
        if re.search(rf"\b{re.escape(v)}(?:\.length\b|\s*\[|\.(?:map|filter|reduce|push|pop|slice|split|forEach|includes|indexOf)\b)|of\s+{re.escape(v)}\b", source):
            seq_vars.append(v)
    return vars_ordered[:18], seq_vars[:6]


def _synthesize_treesitter_js_cst_patches(
    source: str,
    candidate_lines: Sequence[int],
    *,
    max_cst_patches: int = 380,
) -> list[tuple[str, int, str]]:
    """Native Tree-Sitter JS CST structural mutations (exact byte offsets, zero regex fragility)."""
    try:
        from canonical.swe_kernel.polyglot_graph_sting_gate_v1 import get_tree_sitter_parser
        parser = get_tree_sitter_parser("javascript")
    except Exception:
        parser = None
    if parser is None:
        return []

    src_b = source.encode("utf-8", errors="replace")
    tree = parser.parse(src_b)
    if tree is None or tree.root_node is None:
        return []

    cand_set = set(candidate_lines)
    out: list[tuple[str, int, str]] = []
    seen: set[str] = {source}

    def _emit_bytes(lbl: str, ln: int, new_b: bytes) -> None:
        if len(out) >= max_cst_patches:
            return
        try:
            s = new_b.decode("utf-8")
        except Exception:
            return
        if s not in seen:
            seen.add(s)
            out.append((lbl, ln, s))

    def _swap_nodes(lbl: str, ln: int, n1: Any, n2: Any) -> None:
        a0, a1 = n1.start_byte, n1.end_byte
        b0, b1 = n2.start_byte, n2.end_byte
        if not (0 <= a0 < a1 <= b0 < b1 <= len(src_b)):
            return
        nb = src_b[:a0] + src_b[b0:b1] + src_b[a1:b0] + src_b[a0:a1] + src_b[b1:]
        _emit_bytes(lbl, ln, nb)

    def _replace_node(lbl: str, ln: int, node: Any, repl: bytes) -> None:
        a0, a1 = node.start_byte, node.end_byte
        if not (0 <= a0 <= a1 <= len(src_b)):
            return
        _emit_bytes(lbl, ln, src_b[:a0] + repl + src_b[a1:])

    # Walk CST breadth-first
    stack = [tree.root_node]
    while stack and len(out) < max_cst_patches:
        node = stack.pop(0)
        ln = node.start_point[0] + 1
        ntype = node.type
        on_cand = (not cand_set) or (ln in cand_set)

        if on_cand:
            # 1. Binary expression: operand swap + exact subtree reduction `(L op R) -> L | R` + bitwise/arith/cmp CST duals
            if ntype == "binary_expression":
                left = node.child_by_field_name("left")
                op = node.child_by_field_name("operator")
                right = node.child_by_field_name("right")
                if left is not None and op is not None and right is not None:
                    op_s = src_b[op.start_byte:op.end_byte].decode("utf-8", errors="ignore")
                    if op_s in ("-", "/", "%", "**", "<", "<=", ">", ">="):
                        _swap_nodes(f"TS_JS_SWAP_BIN_{op_s}_L{ln}", ln, left, right)
                    # Subtree reduction `(L op R) -> L` or `R` (catches excess terms & excess boolean clauses across arbitrary parens!)
                    # Skip dropping RHS inside `while (...)` condition if it removes loop bound!
                    parent_t = node.parent.type if node.parent is not None else ""
                    if op_s in ("+", "-", "*", "/", "%", "&&", "||") and parent_t != "parenthesized_expression":
                        lb = src_b[left.start_byte:left.end_byte]
                        rb = src_b[right.start_byte:right.end_byte]
                        _replace_node(f"TS_JS_DROP_RHS_{op_s}_L{ln}", ln, node, lb)
                        if op_s in ("+", "*", "&&", "||"):
                            _replace_node(f"TS_JS_DROP_LHS_{op_s}_L{ln}", ln, node, rb)
                    elif op_s in ("+", "-", "*", "/", "%", "&&", "||"):
                        # Inside `( ... )`, only drop if parent is NOT a `while_statement` condition (avoids infinite loops!)
                        gp_t = node.parent.parent.type if (node.parent is not None and node.parent.parent is not None) else ""
                        if gp_t != "while_statement":
                            lb = src_b[left.start_byte:left.end_byte]
                            rb = src_b[right.start_byte:right.end_byte]
                            _replace_node(f"TS_JS_DROP_RHS_{op_s}_L{ln}", ln, node, lb)
                            if op_s in ("+", "*", "&&", "||"):
                                _replace_node(f"TS_JS_DROP_LHS_{op_s}_L{ln}", ln, node, rb)
                    if op_s == ">>":
                        _replace_node(f"TS_JS_RSHIFT_TO_DIV_L{ln}", ln, node, b"Math.floor(" + src_b[left.start_byte:left.end_byte] + b" / (2 ** " + src_b[right.start_byte:right.end_byte] + b"))")
                        _replace_node(f"TS_JS_RSHIFT_TO_LSHIFT_L{ln}", ln, op, b"<<")
                    elif op_s == "<<":
                        _replace_node(f"TS_JS_LSHIFT_TO_RSHIFT_L{ln}", ln, op, b">>")
                    elif op_s == "&":
                        _replace_node(f"TS_JS_BAND_TO_MOD_L{ln}", ln, node, b"(" + src_b[left.start_byte:left.end_byte] + b" % 2)")
                        _replace_node(f"TS_JS_BAND_TO_BOR_L{ln}", ln, op, b"|")
                    elif op_s == "|":
                        _replace_node(f"TS_JS_BOR_TO_BAND_L{ln}", ln, op, b"&")
                        _replace_node(f"TS_JS_BOR_TO_BXOR_L{ln}", ln, op, b"^")
                    elif op_s == "^":
                        _replace_node(f"TS_JS_BXOR_TO_POW_L{ln}", ln, op, b"**")
                    elif op_s == "==":
                        _replace_node(f"TS_JS_EQ_TO_STRICTEQ_L{ln}", ln, op, b"===")
                    elif op_s == "===":
                        _replace_node(f"TS_JS_STRICTEQ_TO_LOOSE_L{ln}", ln, op, b"==")
                    elif op_s == "&&":
                        _replace_node(f"TS_JS_AND_TO_OR_L{ln}", ln, op, b"||")
                    elif op_s == "||":
                        _replace_node(f"TS_JS_OR_TO_AND_L{ln}", ln, op, b"&&")
                    elif op_s == "**":
                        _replace_node(f"TS_JS_POW_TO_MUL_L{ln}", ln, op, b"*")
                    # Precedence fix: `(a + b) * c` -> `a + b * c` or `a + b * c` -> `(a + b) * c`
                    if op_s in ("*", "/", "%") and left.type == "binary_expression":
                        lb = src_b[left.start_byte:left.end_byte]
                        rb = src_b[right.start_byte:right.end_byte]
                        _replace_node(f"TS_JS_PAREN_LHS_L{ln}", ln, node, b"(" + lb + b") " + op_s.encode() + b" " + rb)
                    if op_s in ("+", "-") and right.type == "binary_expression":
                        r_op = right.child_by_field_name("operator")
                        if r_op is not None and src_b[r_op.start_byte:r_op.end_byte] in (b"*", b"/", b"%"):
                            r_l = right.child_by_field_name("left")
                            r_r = right.child_by_field_name("right")
                            if r_l is not None and r_r is not None:
                                _replace_node(
                                    f"TS_JS_REGROUP_PREC_L{ln}", ln, node,
                                    b"(" + src_b[left.start_byte:left.end_byte] + b" " + op_s.encode() + b" " + src_b[r_l.start_byte:r_l.end_byte] + b") " + src_b[r_op.start_byte:r_op.end_byte] + b" " + src_b[r_r.start_byte:r_r.end_byte],
                                )

            # 2. Ternary branch swap (`cond ? a : b` -> `cond ? b : a`) + collapse to branch `a` or `b`
            elif ntype == "ternary_expression":
                cons = node.child_by_field_name("consequence")
                alt = node.child_by_field_name("alternative")
                if cons is not None and alt is not None:
                    _swap_nodes(f"TS_JS_SWAP_TERNARY_L{ln}", ln, cons, alt)
                    _replace_node(f"TS_JS_TERNARY_CONS_L{ln}", ln, node, src_b[cons.start_byte:cons.end_byte])
                    _replace_node(f"TS_JS_TERNARY_ALT_L{ln}", ln, node, src_b[alt.start_byte:alt.end_byte])

            # 3. If/else branch swap (`if (c) A else B` -> `if (c) B else A`)
            elif ntype == "if_statement":
                cons = node.child_by_field_name("consequence")
                alt_clause = node.child_by_field_name("alternative")
                if cons is not None and alt_clause is not None and alt_clause.type == "else_clause":
                    alt_body = next((ch for ch in alt_clause.named_children), None)
                    if alt_body is not None and alt_body.type != "if_statement":
                        _swap_nodes(f"TS_JS_SWAP_IF_ELSE_L{ln}", ln, cons, alt_body)

            # 4. Call expression: 2-arg swap + 0-arg method chain unwrap (`x.reverse()` -> `x`) + 1-arg wrapper unwrap (`Math.abs(x)` -> `x`)
            elif ntype == "call_expression":
                fn_n = node.child_by_field_name("function")
                args_n = node.child_by_field_name("arguments")
                if args_n is not None:
                    n_args = len(args_n.named_children)
                    if n_args == 2:
                        _swap_nodes(f"TS_JS_SWAP_ARGS2_L{ln}", ln, args_n.named_children[0], args_n.named_children[1])
                    elif n_args == 0 and fn_n is not None and fn_n.type == "member_expression":
                        obj_n = fn_n.child_by_field_name("object")
                        prop_n = fn_n.child_by_field_name("property")
                        if obj_n is not None and prop_n is not None:
                            pm = src_b[prop_n.start_byte:prop_n.end_byte]
                            if pm in (b"reverse", b"sort", b"toLowerCase", b"toUpperCase", b"trim", b"flat"):
                                _replace_node(f"TS_JS_UNWRAP_METH_{pm.decode()}_L{ln}", ln, node, src_b[obj_n.start_byte:obj_n.end_byte])
                    elif n_args == 1 and fn_n is not None:
                        fn_b = src_b[fn_n.start_byte:fn_n.end_byte]
                        if fn_b in (b"Math.abs", b"Math.floor", b"Math.ceil", b"Math.round", b"Math.trunc", b"Number", b"parseInt"):
                            a0 = args_n.named_children[0]
                            _replace_node(f"TS_JS_UNWRAP_FN_L{ln}", ln, node, src_b[a0.start_byte:a0.end_byte])

            # 5. Subscript expression off-by-one for ARBITRARY index expressions (`arr[expr]` -> `arr[(expr)-1]`, `arr[(expr)+1]`)
            elif ntype == "subscript_expression":
                idx_n = node.child_by_field_name("index")
                if idx_n is not None and idx_n.type not in ("string", "template_string"):
                    ib = src_b[idx_n.start_byte:idx_n.end_byte]
                    if len(ib) <= 32:
                        _replace_node(f"TS_JS_SUB_M1_L{ln}", ln, idx_n, b"(" + ib + b") - 1")
                        _replace_node(f"TS_JS_SUB_P1_L{ln}", ln, idx_n, b"(" + ib + b") + 1")

            # 6. Augmented assignment step mutations (`i += 2` <-> `i += 1`, `+=` <-> `-=` <-> `=`)
            elif ntype == "augmented_assignment_expression":
                op_c = next((ch for ch in node.children if not ch.is_named), None)
                rhs_n = node.child_by_field_name("right")
                if op_c is not None and rhs_n is not None:
                    op_b = src_b[op_c.start_byte:op_c.end_byte]
                    rb = src_b[rhs_n.start_byte:rhs_n.end_byte]
                    if op_b == b"+=":
                        _replace_node(f"TS_JS_AUG_TO_EQ_L{ln}", ln, op_c, b"=")
                        if rb == b"2":
                            _replace_node(f"TS_JS_STEP_2_TO_1_L{ln}", ln, rhs_n, b"1")
                        elif rb == b"1":
                            _replace_node(f"TS_JS_STEP_1_TO_2_L{ln}", ln, rhs_n, b"2")
                    elif op_b == b"-=" and rb == b"2":
                        _replace_node(f"TS_JS_STEP_M2_TO_1_L{ln}", ln, rhs_n, b"1")

            # 7. Break <-> Continue swap inside loops
            elif ntype == "break_statement":
                _replace_node(f"TS_JS_BREAK_TO_CONT_L{ln}", ln, node, b"continue;")
            elif ntype == "continue_statement":
                _replace_node(f"TS_JS_CONT_TO_BREAK_L{ln}", ln, node, b"break;")

            # 8. Return expression structural transforms: self-composition `f(x)` -> `f(f(x))`, unwrap `f(x)` -> `x`, chain wraps
            elif ntype == "return_statement" and len(node.named_children) == 1:
                expr_n = node.named_children[0]
                expr_b = src_b[expr_n.start_byte:expr_n.end_byte]
                if expr_n.type == "call_expression":
                    fn_n = expr_n.child_by_field_name("function")
                    args_n = expr_n.child_by_field_name("arguments")
                    if fn_n is not None and args_n is not None and len(args_n.named_children) == 1:
                        fn_b = src_b[fn_n.start_byte:fn_n.end_byte]
                        arg0_b = src_b[args_n.named_children[0].start_byte:args_n.named_children[0].end_byte]
                        if b"." not in fn_b:
                            _replace_node(f"TS_JS_SELF_COMPOSE_L{ln}", ln, expr_n, fn_b + b"(" + expr_b + b")")
                            _replace_node(f"TS_JS_UNWRAP_CALL_L{ln}", ln, expr_n, arg0_b)
                if len(expr_b) <= 64 and expr_b not in (b"true", b"false", b"null", b"undefined", b"0", b"1", b"-1"):
                    for suf_b, tag_r in (
                        (b".slice().reverse()", "REV"),
                        (b".slice().sort((a, b) => a - b)", "SORT_ASC"),
                        (b".slice().sort((a, b) => b - a)", "SORT_DESC"),
                        (b".trim()", "TRIM"),
                        (b".toLowerCase()", "LOWER"),
                        (b".toUpperCase()", "UPPER"),
                    ):
                        if suf_b not in expr_b:
                            _replace_node(f"TS_JS_RET_{tag_r}_L{ln}", ln, expr_n, b"(" + expr_b + b")" + suf_b)
                    _replace_node(f"TS_JS_RET_DEDUP_L{ln}", ln, expr_n, b"[...new Set(" + expr_b + b")]")

            # 9. Statement block: swap adjacent non-return statements & hoist early return out of loop
            elif ntype == "statement_block":
                stmts = list(node.named_children)
                for si in range(len(stmts) - 1):
                    s1, s2 = stmts[si], stmts[si + 1]
                    if s1.type not in ("return_statement", "lexical_declaration", "variable_declaration") and s2.type not in ("lexical_declaration", "variable_declaration"):
                        if (s1.start_point[0] + 1) in cand_set or (s2.start_point[0] + 1) in cand_set:
                            _swap_nodes(f"TS_JS_SWAP_STMTS_L{s1.start_point[0]+1}", s1.start_point[0] + 1, s1, s2)
            elif ntype in ("for_statement", "for_in_statement", "while_statement"):
                body_n = node.child_by_field_name("body")
                if body_n is not None and body_n.type == "statement_block":
                    for ch in body_n.named_children:
                        if ch.type == "return_statement":
                            ret_b = src_b[ch.start_byte:ch.end_byte]
                            nb = src_b[:ch.start_byte] + src_b[ch.end_byte:node.end_byte] + b"\n  " + ret_b + src_b[node.end_byte:]
                            _emit_bytes(f"TS_JS_HOIST_RETURN_LOOP_L{ch.start_point[0]+1}", ch.start_point[0] + 1, nb)

        stack.extend(node.named_children)

    return out


def synthesize_js_causal_patches(
    source: str,
    candidate_lines: Sequence[int],
    *,
    err_kind: str = "",
    err_prop: str = "",
    habited_bool_methods: Sequence[str] = (),
    max_patches: int = 480,
) -> list[tuple[str, int, str]]:
    """Synthesize minimal first-principles JS causal repair candidates on `candidate_lines`."""
    lines = source.splitlines(keepends=True)
    out: list[tuple[str, int, str]] = []
    seen: set[str] = set()

    def _emit(lbl: str, ln: int, psrc: str) -> None:
        if psrc != source and psrc not in seen and len(out) < max_patches:
            seen.add(psrc)
            out.append((lbl, ln, psrc))

    # Mine scope boolean option properties (`options.foo` / `opts.foo`) and all in-scope variables
    opt_flags = sorted(
        set(re.findall(r"\b(?:options|opts)\.(include[A-Za-z0-9_]+|[a-z][A-Za-z0-9_]{3,})\b", source))
    )[:4]
    scope_vars, seq_vars = _mine_js_scope_identifiers(source)

    # Collect high-priority repo-native wrapper-to-method reduction matches across candidate lines first!
    # Pattern: `fn(arg0, String(obj), ...)` -> `obj.<habited_bool_method>(arg0)` (plus symmetric multi-site batch!)
    wrap_pat = re.compile(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\(\s*([^,()]+?)\s*,\s*String\(\s*([A-Za-z_$][A-Za-z0-9_$.]*)\s*\)(?:\s*,\s*[^()]+)?\)")
    for meth in habited_bool_methods[:3]:
        batch_lines = list(lines)
        batch_hits: list[int] = []
        single_cands: list[tuple[str, int, str]] = []
        for ln in candidate_lines:
            if not (1 <= ln <= len(lines)):
                continue
            txt = lines[ln - 1]
            m_w = wrap_pat.search(txt)
            if m_w:
                arg0, recv = m_w.group(2).strip(), m_w.group(3).strip()
                rep = txt[: m_w.start()] + f"{recv}.{meth}({arg0})" + txt[m_w.end() :]
                single_cands.append((f"JS_HABITED_METHOD_{meth}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:])))
                batch_lines[ln - 1] = rep
                batch_hits.append(ln)
        if len(batch_hits) >= 2:
            _emit(f"JS_HABITED_METHOD_{meth}_SYMMETRIC_{len(batch_hits)}SITES", batch_hits[0], "".join(batch_lines))
        for sc in single_cands:
            _emit(*sc)

    # Prioritize Template-Interpolation Ablation (`${ident}` -> `""` inside template strings!)
    for ln in candidate_lines:
        if not (1 <= ln <= len(lines)):
            continue
        txt = lines[ln - 1]
        if "${" in txt and ("`" in txt or (ln > 1 and "`" in lines[ln - 2])):
            for m_tpl in re.finditer(r"\$\{[A-Za-z_$][A-Za-z0-9_$.]*\}", txt):
                rep = txt[: m_tpl.start()] + txt[m_tpl.end() :]
                _emit(f"JS_TPL_ABLATE_{m_tpl.group(0)[2:-1]}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    # Prioritize JS Regex Flag Algebra (`/pat/g` -> `/pat/gi`), Copy-Before-Mutate (`.sort(` -> `.slice().sort(`),
    # Def-Use Defensive Array Alias Decoupling (`isArray(rhs)` -> `lhs = rhs.slice()` + rebind downstream `rhs -> lhs`),
    # and JS Length-Polymorphism Type Guards (`x.length === 0 && (typeof x === 'string' || Array.isArray(x))`)!
    regex_lit_re = re.compile(r"(/[^/\n]{1,48}/)([a-z]*)")
    mut_call_re = re.compile(r"\b([A-Za-z_$][A-Za-z0-9_$.]*)\.(sort|reverse|splice)\(")
    len_zero_re = re.compile(r"\b([A-Za-z_$][A-Za-z0-9_$.]*)\.length\s*===\s*0\b")
    is_arr_guard_re = re.compile(r"\b(?:Array\.)?isArray\(\s*([A-Za-z_$][A-Za-z0-9_$.]*)\s*\)")
    alias_assign_re = re.compile(r"^(\s*(?:(?:var|let|const)\s+)?)([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*([A-Za-z_$][A-Za-z0-9_$.]*)\s*;(\s*\r?\n?)$")
    for ln in candidate_lines:
        if not (1 <= ln <= len(lines)):
            continue
        txt = lines[ln - 1]
        st_l = txt.strip()
        if not st_l or st_l.startswith(("//", "/*", "*")):
            continue
        # 1. Regex flag algebra (add `i` case-insensitive flag to regex literals without `i`)
        if "/" in txt and ("replace" in txt or "match" in txt or "test" in txt or "split" in txt or "=" in txt):
            for m_rx in regex_lit_re.finditer(txt):
                pat_s, flags_s = m_rx.group(1), m_rx.group(2)
                if "i" not in flags_s and not pat_s.startswith("//"):
                    rep = txt[: m_rx.start()] + f"{pat_s}{flags_s}i" + txt[m_rx.end() :]
                    _emit(f"JS_REGEX_ADD_FLAG_i_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # 2a. Def-Use Defensive Array Copy + Alias Decoupling on `isArray(rhs)` -> `lhs = rhs;`
        # Control-flow type narrowing check: `isArray(rhs)` only proves `rhs` is an Array when NOT in an `||` disjunction!
        m_aa = alias_assign_re.match(txt)
        if m_aa:
            pre_a, lhs_a, rhs_a, suf_a = m_aa.group(1), m_aa.group(2), m_aa.group(3), m_aa.group(4)
            ctx_lines = lines[max(0, ln - 3) : ln]
            narrowed_arr = any(
                any(mg.group(1) == rhs_a for mg in is_arr_guard_re.finditer(cl)) and "||" not in cl
                for cl in ctx_lines
            )
            if narrowed_arr:
                copied_ln = f"{pre_a}{lhs_a} = {rhs_a}.slice();{suf_a}"
                _emit(f"JS_DEFENSIVE_SLICE_{lhs_a}_L{ln}", ln, "".join(lines[: ln - 1]) + copied_ln + "".join(lines[ln:]))
                # Def-Use Alias Decoupling: rebind downstream read occurrences of `rhs_a` in the same function to `lhs_a`!
                if "." in rhs_a:
                    rhs_word_re = re.compile(rf"(?<![A-Za-z0-9_$.]){re.escape(rhs_a)}(?![A-Za-z0-9_$.])")
                    decoupled = list(lines)
                    decoupled[ln - 1] = copied_ln
                    rebound_cnt = 0
                    for j_ln in range(ln, len(lines)):
                        lj = lines[j_ln]
                        if j_ln > ln and (lj.startswith("};") or lj.startswith("}") or lj.startswith("function ") or lj.startswith("module.exports")):
                            break
                        if rhs_a in lj and not re.search(rf"{re.escape(rhs_a)}\s*=(?!=)", lj):
                            new_lj = rhs_word_re.sub(lhs_a, lj)
                            if new_lj != lj:
                                decoupled[j_ln] = new_lj
                                rebound_cnt += 1
                    if rebound_cnt > 0:
                        _emit(f"JS_DEFENSIVE_SLICE_DECOUPLE_{lhs_a}_L{ln}", ln, "".join(decoupled))
        # 2b. Copy-before-mutate isolation (`arr.sort(...)` -> `arr.slice().sort(...)` AND `arr = arr.slice();`)
        for m_mc in mut_call_re.finditer(txt):
            recv, meth = m_mc.group(1), m_mc.group(2)
            rep = txt[: m_mc.start()] + f"{recv}.slice().{meth}(" + txt[m_mc.end() :]
            _emit(f"JS_COPY_BEFORE_{meth.upper()}_{recv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
            ind_l = txt[: len(txt) - len(txt.lstrip(" \t"))]
            rep_pre = f"{ind_l}{recv} = {recv}.slice();\n{txt}"
            _emit(f"JS_REBIND_SLICE_BEFORE_{meth.upper()}_{recv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep_pre + "".join(lines[ln:]))
        # 3. Length-polymorphism guard (preserving short-circuit throwing contract `P && T` BEFORE `T && P`!)
        m_lz = len_zero_re.search(txt)
        if m_lz and "typeof " not in txt:
            xv = m_lz.group(1)
            for tag_g, guard_g in (
                ("POST_STR_OR_ARR", f"{xv}.length === 0 && (typeof {xv} === 'string' || Array.isArray({xv}))"),
                ("POST_STR_ONLY", f"{xv}.length === 0 && typeof {xv} === 'string'"),
                ("PRE_STR_OR_ARR", f"(typeof {xv} === 'string' || Array.isArray({xv})) && {xv}.length === 0"),
            ):
                rep = txt[: m_lz.start()] + guard_g + txt[m_lz.end() :]
                _emit(f"JS_LEN_TYPE_GUARD_{tag_g}_{xv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    # Filter executable lines cleanly once (breadth-first across ALL lines per operator tier so
    # early lines NEVER starve later lines!)
    exec_lns: list[tuple[int, str, str, str]] = []
    for ln in candidate_lines:
        if not (1 <= ln <= len(lines)):
            continue
        txt = lines[ln - 1]
        st = txt.strip()
        if not st or st.startswith(("//", "/*", "*", "module.exports")):
            continue
        if st.startswith(("const ", "let ", "var ")) and err_kind != "NULL_PROP_DEREF" and "=" not in st:
            continue
        indent = txt[: len(txt) - len(txt.lstrip(" \t"))]
        exec_lns.append((ln, txt, st, indent))

    # --- TIER 0: NULL / UNDEFINED DEREF (`TypeError: Cannot read properties of null/undefined`) ---
    if err_kind == "NULL_PROP_DEREF" and err_prop:
        for ln, txt, st, indent in exec_lns:
            m_dot = re.search(rf"\b([A-Za-z_$][A-Za-z0-9_$.]*)\.{re.escape(err_prop)}\b", txt)
            if m_dot:
                recv = m_dot.group(1)
                rep = txt[: m_dot.start()] + f"{recv}?.{err_prop}" + txt[m_dot.end() :]
                _emit(f"JS_OPTIONAL_CHAIN_{recv}_{err_prop}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
                for rv in ("0", "''", "false", "null", "[]"):
                    rep_nc = txt[: m_dot.start()] + f"({recv}?.{err_prop} ?? {rv})" + txt[m_dot.end() :]
                    _emit(f"JS_NULLISH_COALESCE_{recv}_{err_prop}_{rv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep_nc + "".join(lines[ln:]))
                m_single_fn = re.search(r"(\{\s*)(return\b)", txt)
                if m_single_fn:
                    for rv in ("0", "null", "undefined", "false", "''"):
                        rep_sf = txt[: m_single_fn.end(1)] + f"if ({recv} == null) return {rv}; " + txt[m_single_fn.end(1):]
                        _emit(f"JS_INLINE_NULL_GUARD_RET_{rv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep_sf + "".join(lines[ln:]))
                else:
                    for rv in ("0", "null", "undefined", "false", "''"):
                        g = f"{indent}if ({recv} == null) return {rv}\n"
                        _emit(f"JS_NULL_GUARD_RET_{rv}_L{ln}", ln, "".join(lines[: ln - 1]) + g + "".join(lines[ln - 1 :]))

    # --- TIER 0.5: NATIVE TREE-SITTER CST STRUCTURAL + SYNCHRONIZED MULTI-SITE + DEAD-VAR/ARROW REPAIRS ---
    # 0.5a Native Tree-Sitter JS CST mutations (exact byte offsets: bin/ternary/if-else/arg/stmt swaps, hoist return, self-compose)
    for cst_lbl, cst_ln, cst_src in _synthesize_treesitter_js_cst_patches(source, candidate_lines, max_cst_patches=360):
        _emit(cst_lbl, cst_ln, cst_src)

    # 0.5b Corrupted arrow function inside HOF (`arr.filter(x > cond)` -> `arr.filter(x => cond)` + composed `<` <-> `<=`)
    for ln, txt, st, indent in exec_lns:
        m_hof = re.search(r"\.(filter|map|some|every|find|findIndex|forEach|sort)\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*([>=])\s*([^)]+)\)", txt)
        if m_hof and "=>" not in txt[m_hof.start():m_hof.end()]:
            meth_h, arg_h, body_h = m_hof.group(1), m_hof.group(2), m_hof.group(4)
            fixed_body_opts = [body_h]
            for a_op, b_op in ((" < ", " <= "), (" <= ", " < "), (" > ", " >= "), (" >= ", " > "), (" == ", " != "), (" === ", " !== "), (" != ", " == "), (" !== ", " === ")):
                if a_op in body_h:
                    fixed_body_opts.append(body_h.replace(a_op, b_op, 1))
            for idx_fb, fb in enumerate(fixed_body_opts):
                rep = txt[: m_hof.start()] + f".{meth_h}({arg_h} => {fb})" + txt[m_hof.end() :]
                _emit(f"JS_FIX_ARROW_{meth_h}_{idx_fb}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    # 0.5c Dead-Object / Unused-Map Lookup Pipeline Injection (e.g. declared `const value_map = {...}` never referenced!)
    for m_obj in re.finditer(r"\b(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*\{", source):
        mname = m_obj.group(1)
        if len(re.findall(rf"\b{re.escape(mname)}\b", source)) == 1:
            # Unused lookup table! Inject sort-by-map or map-by-map into any `.join(` or `.filter(` chain line
            for ln, txt, st, indent in exec_lns:
                if ".join(" in txt:
                    for inj, tag_i in (
                        (f".sort((a, b) => {mname}[a] - {mname}[b]).join(", "SORT_ASC"),
                        (f".sort((a, b) => {mname}[b] - {mname}[a]).join(", "SORT_DESC"),
                        (f".map(x => {mname}[x]).join(", "MAP"),
                    ):
                        rep = txt.replace(".join(", inj, 1)
                        _emit(f"JS_DEAD_MAP_{mname}_{tag_i}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
                elif ".filter(" in txt:
                    for inj, tag_i in (
                        (f"\n{indent}.sort((a, b) => {mname}[a] - {mname}[b])", "SORT_ASC"),
                        (f"\n{indent}.sort((a, b) => {mname}[b] - {mname}[a])", "SORT_DESC"),
                    ):
                        rep = txt.rstrip("\r\n") + inj + "\n"
                        _emit(f"JS_DEAD_MAP_AFTER_FILTER_{mname}_{tag_i}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    # 0.5d Missing Array Sort/Reverse Statement Insertion after array construction (`var arr = x.filter(...)`)
    for ln, txt, st, indent in exec_lns:
        m_arr_decl = re.match(r"^\s*(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*.+\.(?:filter|slice|map)\(", txt)
        if m_arr_decl:
            av = m_arr_decl.group(1)
            if f"{av}.sort(" not in source:
                for stmt_i, tag_s in (
                    (f"{indent}{av}.sort((a, b) => a - b);\n", "SORT_NUM_ASC"),
                    (f"{indent}{av}.sort((a, b) => b - a);\n", "SORT_NUM_DESC"),
                    (f"{indent}{av}.sort();\n", "SORT_LEX"),
                    (f"{indent}{av}.reverse();\n", "REVERSE"),
                ):
                    _emit(f"JS_INSERT_{av}_{tag_s}_L{ln}", ln, "".join(lines[:ln]) + stmt_i + "".join(lines[ln:]))

    # 0.5e Synchronized Multi-Site Atomic Repairs (fixes correlated 2-4 line bugs in ONE candidate!)
    # (i) Synchronized small-integer shift across ALL exec lines (`1 -> 2`, `0 -> 1`, `2 -> 1`)
    for old_k, new_k in (("1", "2"), ("0", "1"), ("2", "1"), ("1", "0"), ("2", "3")):
        k_pat = re.compile(rf"(?<![A-Za-z0-9_$.]){old_k}(?![A-Za-z0-9_$.])")
        hit_lns = [ln for ln, txt, _st, _ind in exec_lns if k_pat.search(txt)]
        if 2 <= len(hit_lns) <= 6:
            # First-occurrence-per-line sync (fixes `if (n < 1)` + `for (let k = 1; k < n - 1; ...)` without touching `n - 1`!)
            nl_first = list(lines)
            for hln in hit_lns:
                nl_first[hln - 1] = k_pat.sub(new_k, nl_first[hln - 1], count=1)
            _emit(f"JS_SYNC_NUM_{old_k}_TO_{new_k}_FIRST", hit_lns[0], "".join(nl_first))
            new_lns = list(lines)
            for hln in hit_lns:
                new_lns[hln - 1] = k_pat.sub(new_k, new_lns[hln - 1])
            _emit(f"JS_SYNC_NUM_{old_k}_TO_{new_k}_ALL", hit_lns[0], "".join(new_lns))
            if len(hit_lns) > 2:
                nl2 = list(lines)
                for hln in hit_lns[:2]:
                    nl2[hln - 1] = k_pat.sub(new_k, nl2[hln - 1], count=1)
                _emit(f"JS_SYNC_NUM_{old_k}_TO_{new_k}_TOP2", hit_lns[0], "".join(nl2))

    # (ii) Block-Wide / Tail Variable-Pair Swap (`v1 <-> v2` for co-occurring variables, e.g. `begin <-> end`, `left <-> right`)
    co_pairs: list[tuple[str, str]] = []
    seen_cp: set[tuple[str, str]] = set()
    for _ln, txt, _st, _ind in exec_lns:
        present = [v for v in scope_vars[:10] if re.search(rf"(?<![A-Za-z0-9_$.]){re.escape(v)}(?![A-Za-z0-9_$])", txt)]
        for i_p in range(len(present)):
            for j_p in range(i_p + 1, len(present)):
                pair = (present[i_p], present[j_p])
                if pair not in seen_cp and (pair[1], pair[0]) not in seen_cp:
                    seen_cp.add(pair)
                    co_pairs.append(pair)
    ctrl_starts = [ln for ln, _txt, st, _ind in exec_lns if st.startswith(("while", "for", "if"))]
    for v1, v2 in co_pairs[:8]:
        p1 = re.compile(rf"(?<![A-Za-z0-9_$.]){re.escape(v1)}(?![A-Za-z0-9_$])")
        p2 = re.compile(rf"(?<![A-Za-z0-9_$.]){re.escape(v2)}(?![A-Za-z0-9_$])")
        lhs_re = re.compile(rf"^\s*(?:{re.escape(v1)}|{re.escape(v2)})\s*=(?!=)")
        tok_tmp = "__BRAIN_SWAP_TMP__"
        # Try swapping from each control-flow block header onward (BOTH full-tail AND read-only / non-LHS swap!)
        for start_ln in ctrl_starts[:4]:
            tail_lines = lines[start_ln - 1 :]
            tail_txt = "".join(tail_lines)
            if p1.search(tail_txt) and p2.search(tail_txt):
                swapped_ro = "".join(
                    (tl if lhs_re.match(tl) else p2.sub(v1, p1.sub(tok_tmp, tl)).replace(tok_tmp, v2))
                    for tl in tail_lines
                )
                _emit(f"JS_SWAP_TAIL_RO_{v1}_{v2}_FROM_L{start_ln}", start_ln, "".join(lines[: start_ln - 1]) + swapped_ro)
                swapped = p2.sub(v1, p1.sub(tok_tmp, tail_txt)).replace(tok_tmp, v2)
                _emit(f"JS_SWAP_TAIL_{v1}_{v2}_FROM_L{start_ln}", start_ln, "".join(lines[: start_ln - 1]) + swapped)

    # (iii) Synchronized comparison/arithmetic operator flip across all exec lines
    for op_a, op_b in ((" < ", " <= "), (" <= ", " < "), (" > ", " >= "), (" >= ", " > "), (" === ", " !== "), (" + ", " - "), (" - ", " + ")):
        op_lns = [ln for ln, txt, _st, _ind in exec_lns if op_a in txt]
        if 2 <= len(op_lns) <= 6:
            new_lns = list(lines)
            for hln in op_lns:
                new_lns[hln - 1] = new_lns[hln - 1].replace(op_a, op_b)
            _emit(f"JS_SYNC_OP_{op_a.strip()}_TO_{op_b.strip()}", op_lns[0], "".join(new_lns))

    # --- TIER 1 (BREADTH-FIRST ALL LINES): RELATIONAL / EQUALITY / ARITHMETIC / LOGICAL / METHOD DUALS ---
    # Includes BOTH spaced and regex-boundary unspaced operators (`i<n`, `a==b`, `x+1`, `n%2`)!
    op_swaps = (
        (" === ", " !== "), (" !== ", " === "),
        (" == ", " != "), (" != ", " == "),
        (" <= ", " < "), (" < ", " <= "),
        (" >= ", " > "), (" > ", " >= "),
        (" < ", " > "), (" > ", " < "),
        (" <= ", " >= "), (" >= ", " <= "),
        (" == ", " < "), (" == ", " > "), (" == ", " <= "), (" == ", " >= "),
        (" === ", " < "), (" === ", " > "), (" === ", " <= "), (" === ", " >= "),
        (" < ", " == "), (" > ", " == "), (" <= ", " == "), (" >= ", " == "),
        (" != ", " < "), (" != ", " > "),
        (" - ", " + "), (" + ", " - "),
        (" - ", " % "), (" % ", " - "),
        (" * ", " / "), (" / ", " * "),
        (" * ", " + "), (" + ", " * "),
        (" * ", " ** "), (" ** ", " * "),
        (" % ", " / "), (" / ", " % "),
        (" += ", " -= "), (" -= ", " += "), (" *= ", " += "), (" += ", " *= "),
        (" /= ", " *= "), (" *= ", " /= "),
        (" && ", " || "), (" || ", " && "),
        (" > ", " => "),
        ("Math.max(", "Math.min("), ("Math.min(", "Math.max("),
        ("Math.floor(", "Math.ceil("), ("Math.ceil(", "Math.floor("),
        ("Math.floor(", "Math.round("), ("Math.round(", "Math.floor("),
        ("Math.ceil(", "Math.round("), ("Math.round(", "Math.ceil("),
        ("Math.floor(", "Math.trunc("), ("Math.trunc(", "Math.floor("),
        ("parseInt(", "parseFloat("), ("parseFloat(", "parseInt("), ("parseInt(", "Number("),
        (".toLowerCase()", ".toUpperCase()"), (".toUpperCase()", ".toLowerCase()"),
        (".push(", ".unshift("), (".unshift(", ".push("),
        (".pop()", ".shift()"), (".shift()", ".pop()"),
        (".indexOf(", ".lastIndexOf("), (".lastIndexOf(", ".indexOf("),
        (".startsWith(", ".endsWith("), (".endsWith(", ".startsWith("),
        (".some(", ".every("), (".every(", ".some("),
        (".find(", ".filter("), (".filter(", ".map("),
        (".replace(", ".replaceAll("), (".replaceAll(", ".replace("),
        (".slice(", ".substring("), (".substring(", ".slice("),
        (".trim()", ".trimEnd()"), (".trimEnd()", ".trim()"), (".trimStart()", ".trim()"),
        ("Object.keys(", "Object.values("), ("Object.values(", "Object.keys("),
        ("Object.keys(", "Object.entries("), ("Object.values(", "Object.entries("),
        (".sort()", ".sort((a, b) => a - b)"),
        (".sort()", ".sort((a, b) => b - a)"),
        ("(a, b) => a - b", "(a, b) => b - a"), ("(a, b) => b - a", "(a, b) => a - b"),
        ("(a,b) => a-b", "(a,b) => b-a"), ("(a,b) => b-a", "(a,b) => a-b"),
        ("a - b", "b - a"),
        ("split('')", "split(' ')"), ("split(' ')", "split('')"),
        ('split("")', 'split(" ")'), ('split(" ")', 'split("")'),
        ("join('')", "join(' ')"), ("join(' ')", "join('')"),
        ('join("")', 'join(" ")'), ('join(" ")', 'join("")'),
        ("''", "' '"), ("' '", "''"), ('""', '" "'), ('" "', '""'),
        ("break", "continue"), ("continue", "break"),
        ("Infinity", "-Infinity"), ("-Infinity", "Infinity"),
    )
    # Regex-based unspaced operator swaps (covers `i<n`, `n%2==0`, `a+b`, `x!=y`, `a<=b`, `x+=1` without spaces!)
    regex_op_swaps = (
        (re.compile(r"(?<![=!<>])===(?!=)"), ("!==", "<", ">", "<=", ">=")),
        (re.compile(r"!=="), ("===",)),
        (re.compile(r"(?<![=!<>])==(?!=)"), ("!=", "<", ">", "<=", ">=")),
        (re.compile(r"(?<!=)!=(?!=)"), ("==", "<", ">")),
        (re.compile(r"(?<!<)<=(?!=)"), ("<", ">=", ">", "==")),
        (re.compile(r"(?<!>)>=(?!=)"), (">", "<=", "<", "==")),
        (re.compile(r"(?<![<=!])<(?![<=])"), ("<=", ">", ">=", "==")),
        (re.compile(r"(?<![>=!])>(?![>=])"), (">=", "<", "<=", "==")),
        (re.compile(r"(?<!&)&{2}(?!&)"), ("||",)),
        (re.compile(r"(?<!\|)\|{2}(?!\|)"), ("&&",)),
        (re.compile(r"(?<=[A-Za-z0-9_$\)\]])\+(?=[A-Za-z0-9_$\(\[])"), ("-", "*")),
        (re.compile(r"(?<=[A-Za-z0-9_$\)\]])-(?=[A-Za-z0-9_$\(\[])"), ("+", "%")),
        (re.compile(r"(?<=[A-Za-z0-9_$\)\]])\*(?![*=])(?=[A-Za-z0-9_$\(\[])"), ("/", "+", "**")),
        (re.compile(r"(?<=[A-Za-z0-9_$\)\]])/(?![/=])(?=[A-Za-z0-9_$\(\[])"), ("*", "%")),
        (re.compile(r"(?<=[A-Za-z0-9_$\)\]])%(?!=)(?=[A-Za-z0-9_$\(\[])"), ("/", "-")),
        (re.compile(r"\+="), ("-=", "*=")),
        (re.compile(r"-="), ("+=",)),
    )
    for ln, txt, st, indent in exec_lns:
        for old_op, new_op in op_swaps:
            if old_op in txt:
                start_i = 0
                hits = 0
                while hits < 2:
                    pos = txt.find(old_op, start_i)
                    if pos == -1:
                        break
                    if old_op == " > " and pos > 0 and txt[pos] == "=":
                        start_i = pos + len(old_op)
                        continue
                    rep = txt[:pos] + new_op + txt[pos + len(old_op) :]
                    _emit(f"JS_OP_{old_op.strip()}_TO_{new_op.strip()}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
                    start_i = pos + len(old_op)
                    hits += 1
        # Unspaced regex operator swaps (deduplicated automatically by `seen`!)
        for rx_o, alts_o in regex_op_swaps:
            for m_ro in list(rx_o.finditer(txt))[:2]:
                # Never corrupt arrow `=>` or comments `//`
                if m_ro.group(0) == ">" and m_ro.start() > 0 and txt[m_ro.start() - 1] == "=":
                    continue
                if m_ro.group(0) == "/" and (
                    (m_ro.start() > 0 and txt[m_ro.start() - 1] in ("/", "*"))
                    or (m_ro.end() < len(txt) and txt[m_ro.end()] in ("/", "*"))
                ):
                    continue
                for alt_o in alts_o:
                    rep = txt[: m_ro.start()] + alt_o + txt[m_ro.end() :]
                    _emit(f"JS_ROP_{m_ro.group(0)}_TO_{alt_o}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Safe `++` / `--` mutation (NEVER turn `for (... < ...; i++)` into guaranteed infinite `i--`!)
        if "--" in txt:
            rep = txt.replace("--", "++", 1)
            _emit(f"JS_OP_DEC_TO_INC_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        elif "++" in txt and not (st.startswith("for") and "<" in txt):
            rep = txt.replace("++", "--", 1)
            _emit(f"JS_OP_INC_TO_DEC_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Boolean literal flip (`true` <-> `false` anywhere on line, not just `return true`)
        for m_bl in list(re.finditer(r"\b(true|false)\b", txt))[:2]:
            flp = "false" if m_bl.group(1) == "true" else "true"
            rep = txt[: m_bl.start()] + flp + txt[m_bl.end() :]
            _emit(f"JS_BOOL_{m_bl.group(1)}_TO_{flp}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Strip stray unary `!` (outside `!=`/`!==`) anywhere on line
        for m_bang in list(re.finditer(r"!(?!=)", txt))[:2]:
            rep = txt[: m_bang.start()] + txt[m_bang.end() :]
            _emit(f"JS_STRIP_BANG_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # JavaScript integer-division fix: wrap `a / b` in `Math.floor(a / b)` / `Math.trunc(a / b)`
        if "Math.floor(" not in txt and "Math.trunc(" not in txt:
            for m_div in list(re.finditer(r"(?<![A-Za-z0-9_$.])([A-Za-z_$][A-Za-z0-9_$.\[\]]*|\d+)\s*/\s*([A-Za-z_$][A-Za-z0-9_$.\[\]]*|\d+)(?![A-Za-z0-9_$.])", txt))[:1]:
                if (m_div.start() > 0 and txt[m_div.start() - 1] in ("/", "*")) or "//" in txt[: m_div.start()]:
                    continue
                for fn_d, tag_d in (("Math.floor", "FLOOR"), ("Math.trunc", "TRUNC")):
                    rep = txt[: m_div.start()] + f"{fn_d}({m_div.group(0)})" + txt[m_div.end() :]
                    _emit(f"JS_INTDIV_{tag_d}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Common delimiter/character literal swaps (`,`, `.`, `-`, `_`, `\n`, `'a'`/`'A'`, `'0'`/`'1'`)
        for old_ch, new_ch in (
            ("','", "' '"), ("' '", "','"), ('","', '" "'), ('" "', '","'),
            ("'.'", "' '"), ("'-'", "'_'"), ("'_'", "'-'"), ("'\\n'", "' '"),
            ("'a'", "'A'"), ("'A'", "'a'"), ("'z'", "'Z'"), ("'Z'", "'z'"),
            ('"a"', '"A"'), ('"A"', '"a"'), ('"z"', '"Z"'), ('"Z"', '"z"'),
            ("'aeiou'", "'aeiouAEIOU'"), ('"aeiou"', '"aeiouAEIOU"'),
            ("'aeiou'", "'aeiouy'"), ('"aeiou"', '"aeiouy"'),
        ):
            if old_ch in txt:
                rep = txt.replace(old_ch, new_ch, 1)
                _emit(f"JS_CHAR_SWAP_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    # --- TIER 2 (BREADTH-FIRST ALL LINES): OFF-BY-ONE, ARITHMETIC STRIP, SLICE BOUNDS & NUMERIC/SENTINEL LITERALS ---
    for ln, txt, st, indent in exec_lns:
        # Strip excess trailing arithmetic term (`+ 1`, `- 1`, `+ 1.0`, `- 1.0`, `* 2`, `/ 2`, `+ x`, `- x`, `* x`)
        for m_ex in re.finditer(r"(\s*[+\-*/]\s*(?:\d+(?:\.\d+)?|[A-Za-z_$][A-Za-z0-9_$]*))(?=\s*[;,\)\]\}]|\s*$)", txt):
            if m_ex.start() > 0 and txt[m_ex.start() - 1] in ("=", "+", "-", "*", "/"):
                continue
            rep = txt[: m_ex.start()] + txt[m_ex.end() :]
            _emit(f"JS_STRIP_ARITH_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Insert `+ 1` or `- 1` after `.length`, `Math.floor(...)`, or `slice(a, b)` / `[idx]`
        for m_len in re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$.]*\.length)\b(?!\s*[+\-])", txt):
            for suf_d, tag_d in ((" - 1", "M1"), (" + 1", "P1")):
                rep = txt[: m_len.end()] + suf_d + txt[m_len.end() :]
                _emit(f"JS_LEN_{tag_d}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        for m_sl in re.finditer(r"\.(slice|substring)\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*\)", txt):
            a_s, b_s = m_sl.group(2), m_sl.group(3)
            for new_args, tag_sl in (
                (f"{a_s}, {b_s} + 1", "B_P1"),
                (f"{a_s}, {b_s} - 1", "B_M1"),
                (f"{a_s} + 1, {b_s}", "A_P1"),
                (f"{a_s} - 1, {b_s}", "A_M1"),
                (f"{a_s}", "DROP_B"),
            ):
                rep = txt[: m_sl.start()] + f".{m_sl.group(1)}({new_args})" + txt[m_sl.end() :]
                _emit(f"JS_SLICE_{tag_sl}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Integer literal mutations (`0 <-> 1 <-> 2`, `k -> k+1, k-1, 0, 1, -k`)
        for m_num in re.finditer(r"(?<![A-Za-z0-9_$.])(\d+)(?![A-Za-z0-9_$.])", txt):
            val_i = int(m_num.group(1))
            if val_i > 1000:
                continue
            cand_nums = [1, 2, -1] if val_i == 0 else ([0, 2, -1] if val_i == 1 else [val_i + 1, val_i - 1, 0, 1, -val_i])
            for cn in cand_nums:
                rep = txt[: m_num.start()] + str(cn) + txt[m_num.end() :]
                _emit(f"JS_NUM_{val_i}_TO_{cn}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Sentinel return swaps (`return null` <-> `undefined` <-> `-1` <-> `0` <-> `""` <-> `[]` <-> `false`)
        m_sret = re.match(r"^(\s*return\s+)(null|undefined|-1|0|1|''|\"\"|\[\])(\s*;?\s*)$", txt)
        if m_sret:
            cur_sr = m_sret.group(2)
            for alt_sr in ("null", "-1", "0", "''", "[]", "false", "true"):
                if alt_sr != cur_sr:
                    _emit(f"JS_RET_SENTINEL_{alt_sr}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{m_sret.group(1)}{alt_sr}{m_sret.group(3)}\n" + "".join(lines[ln:]))
        # Array subscript index off-by-one (`arr[i]` -> `arr[i - 1]`, `arr[i + 1]`)
        for m_idx in list(re.finditer(r"(\[)([A-Za-z_$][A-Za-z0-9_$]*)(\])", txt))[:2]:
            iv = m_idx.group(2)
            for delta_s, tag_i in ((" - 1", "M1"), (" + 1", "P1")):
                rep = txt[: m_idx.start()] + f"[{iv}{delta_s}]" + txt[m_idx.end() :]
                _emit(f"JS_IDX_{tag_i}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Return-expression wraps (`return expr` -> `return !expr`, `return -expr`, `return expr + 1`, `return expr - 1`, `Math.abs/floor/round`)
        m_rex = re.match(r"^(\s*return\s+)([^;\n]+?)(\s*;?\s*)$", txt)
        if m_rex and m_rex.group(2).strip() not in ("true", "false", "null", "undefined", "0", "1", "-1", "''", '""', "[]"):
            expr_r = m_rex.group(2).strip()
            for wrap_expr, tag_rw in (
                (f"!({expr_r})", "NOT"),
                (f"-({expr_r})", "NEG"),
                (f"({expr_r}) + 1", "P1"),
                (f"({expr_r}) - 1", "M1"),
                (f"Math.abs({expr_r})", "ABS"),
                (f"Math.floor({expr_r})", "FLOOR"),
                (f"Math.round({expr_r})", "ROUND"),
                (f"Math.ceil({expr_r})", "CEIL"),
            ):
                _emit(f"JS_RET_WRAP_{tag_rw}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{m_rex.group(1)}{wrap_expr}{m_rex.group(3)}\n" + "".join(lines[ln:]))

    # --- TIER 3 (BREADTH-FIRST ALL LINES): MATH.ABS, CASE-FOLD, SPREAD, RECV-ARG SWAP, DEDUP, FILTER-RET, WHILE-SLICE ---
    for ln, txt, st, indent in exec_lns:
        # Wrap subtraction RHS in `Math.abs(...)`
        m_sub_rhs = re.search(r"(=\s*|return\s+)([^;,\n]+?\s+-\s+[^;,\n]+?)(\s*;?\s*$)", txt)
        if m_sub_rhs and "Math.abs(" not in m_sub_rhs.group(2):
            rep = txt[: m_sub_rhs.start(2)] + f"Math.abs({m_sub_rhs.group(2).strip()})" + txt[m_sub_rhs.end(2) :]
            _emit(f"JS_WRAP_ABS_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Spread array or `(acc, loopVar)` in `Math.max(arr)` / `Math.min(arr)`
        m_mm = re.search(r"\b(Math\.(?:max|min))\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)", txt)
        if m_mm:
            fn_mm, arg_mm = m_mm.group(1), m_mm.group(2)
            rep_sp = txt[: m_mm.start()] + f"{fn_mm}(...{arg_mm})" + txt[m_mm.end() :]
            _emit(f"JS_SPREAD_{fn_mm}_L{ln}", ln, "".join(lines[: ln - 1]) + rep_sp + "".join(lines[ln:]))
            m_lhs_mm = re.match(r"^\s*(?:(?:var|let|const)\s+)?([A-Za-z_$][A-Za-z0-9_$]*)\s*=", txt)
            if m_lhs_mm:
                acc_v = m_lhs_mm.group(1)
                for sv in scope_vars:
                    if sv != acc_v and sv != arg_mm:
                        rep_2 = txt[: m_mm.start()] + f"{fn_mm}({acc_v}, {sv})" + txt[m_mm.end() :]
                        _emit(f"JS_ACC_{fn_mm}_{acc_v}_{sv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep_2 + "".join(lines[ln:]))
        # Receiver-argument swap `a.meth(b)` -> `b.meth(a)`
        for m_ra in re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\.(indexOf|includes|startsWith|endsWith|lastIndexOf|localeCompare)\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)", txt):
            a_v, m_v, b_v = m_ra.group(1), m_ra.group(2), m_ra.group(3)
            if a_v != b_v:
                rep = txt[: m_ra.start()] + f"{b_v}.{m_v}({a_v})" + txt[m_ra.end() :]
                _emit(f"JS_SWAP_RECV_ARG_{m_v}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Case normalization `s` -> `s.toLowerCase()`
        if ".toLowerCase(" not in txt and any(k in txt for k in ("Set(", "==", "===", "indexOf", "includes", "split", "replace", "match")):
            for sv in scope_vars[:6]:
                for m_sv in re.finditer(rf"(?<![A-Za-z0-9_$.]){re.escape(sv)}(?![A-Za-z0-9_$.\(])", txt):
                    if re.match(r"^\s*=(?!=)", txt[m_sv.end() :]):
                        continue
                    rep = txt[: m_sv.start()] + f"{sv}.toLowerCase()" + txt[m_sv.end() :]
                    _emit(f"JS_LOWER_{sv}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
                    break
        # Unassigned pure array transform (`arr.filter(...);` -> `arr = arr.filter(...);` and `return arr.filter(...);`)
        m_unass = re.match(r"^(\s*)([A-Za-z_$][A-Za-z0-9_$]*)\.(filter|map|slice|concat|flat)\((.+)\)\s*;?\s*$", txt)
        if m_unass:
            ind_u, av_u = m_unass.group(1), m_unass.group(2)
            _emit(f"JS_ASSIGN_PURE_{av_u}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{ind_u}{av_u} = {st}\n" + "".join(lines[ln:]))
            _emit(f"JS_RETURN_PURE_{av_u}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{ind_u}return {st}\n" + "".join(lines[ln:]))
        # Deduplicate array on `return arr.sort(...)` -> `return Array.from(new Set(arr)).sort(...)`
        m_dedup = re.search(r"\breturn\s+([A-Za-z_$][A-Za-z0-9_$]*)\.sort\(", txt)
        if m_dedup and "Set(" not in txt:
            av_d = m_dedup.group(1)
            rep = txt[: m_dedup.start(1)] + f"Array.from(new Set({av_d}))" + txt[m_dedup.end(1) :]
            _emit(f"JS_DEDUP_SET_{av_d}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Double-application of helper on `return fn(arg);` -> `return fn(fn(arg));`
        m_dbl = re.match(r"^(\s*return\s+)([A-Za-z_$][A-Za-z0-9_$]*)\(([^()]+)\)(\s*;?\s*)$", txt)
        if m_dbl:
            rep = f"{m_dbl.group(1)}{m_dbl.group(2)}({m_dbl.group(2)}({m_dbl.group(3)})){m_dbl.group(4)}\n"
            _emit(f"JS_DOUBLE_CALL_{m_dbl.group(2)}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Method unwrap (`x.reverse() -> x`, `x.toLowerCase() -> x`, `x.trim() -> x`)
        for m_unw in re.finditer(r"\.(?:reverse|toLowerCase|toUpperCase|trim)\(\)", txt):
            rep = txt[: m_unw.start()] + txt[m_unw.end() :]
            _emit(f"JS_UNWRAP_METH_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Slice arg inside `while` loop (`fn(s)` -> `fn(s.slice(idx))`)
        if st.startswith("while"):
            for m_wc in re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\(\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\)", txt):
                fn_w, arg_w = m_wc.group(1), m_wc.group(2)
                for idx_v in scope_vars:
                    if idx_v != arg_w and idx_v != fn_w:
                        rep = txt[: m_wc.start()] + f"{fn_w}({arg_w}.slice({idx_v}))" + txt[m_wc.end() :]
                        _emit(f"JS_WHILE_SLICE_{arg_w}_{idx_v}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Pre-return collection fixes (`result.pop()`, `result.reverse()`, `result.sort((a,b)=>a-b)`)
        m_ret_id = re.match(r"^(\s*)return\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*;?\s*$", txt)
        if m_ret_id:
            ind_r, rv_id = m_ret_id.group(1), m_ret_id.group(2)
            if rv_id in seq_vars:
                for fix_s, tag_s in (
                    (f"{ind_r}{rv_id}.pop();\n", "POP"),
                    (f"{ind_r}{rv_id}.reverse();\n", "REV"),
                    (f"{ind_r}{rv_id}.sort((a, b) => a - b);\n", "SORT"),
                ):
                    _emit(f"JS_PRE_RET_{tag_s}_{rv_id}_L{ln}", ln, "".join(lines[: ln - 1]) + fix_s + "".join(lines[ln - 1 :]))
        # Swap operands around non-commutative binary ops (`-`, `/`, `%`) and 2-arg calls `fn(a, b)` -> `fn(b, a)`
        for m_nc in list(re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$\[\]\.]*)\s*(-|/|%)\s*([A-Za-z_$][A-Za-z0-9_$\[\]\.]*)\b", txt))[:2]:
            if m_nc.group(1) != m_nc.group(3):
                rep = txt[: m_nc.start()] + f"{m_nc.group(3)} {m_nc.group(2)} {m_nc.group(1)}" + txt[m_nc.end() :]
                _emit(f"JS_SWAP_BINOP_{m_nc.group(2)}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        for m_2a in list(re.finditer(r"\b([A-Za-z_$][A-Za-z0-9_$.]*)\(\s*([^,()]+?)\s*,\s*([^,()]+?)\s*\)", txt))[:2]:
            if m_2a.group(1) not in ("if", "for", "while", "switch", "catch", "function") and m_2a.group(2) != m_2a.group(3):
                rep = txt[: m_2a.start()] + f"{m_2a.group(1)}({m_2a.group(3)}, {m_2a.group(2)})" + txt[m_2a.end() :]
                _emit(f"JS_SWAP_ARGS_{m_2a.group(1)}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    # --- TIER 3B: UNIVERSAL EMPTY / EDGE-CASE BASE-GUARD INSERTION AT FUNCTION ENTRY (`missing logic`) ---
    if scope_vars:
        entry_ln = -1
        entry_ind = "  "
        for idx_l, raw_l in enumerate(lines):
            if re.search(r"(?:\bfunction\b|=>)\s*.*\{\s*$", raw_l):
                entry_ln = idx_l + 1  # insert right after opening `{`
                if entry_ln < len(lines):
                    nxt = lines[entry_ln]
                    entry_ind = nxt[: len(nxt) - len(nxt.lstrip(" \t"))] or "  "
                break
        if entry_ln > 0:
            p0 = scope_vars[0]
            for cond_g, tag_g in (
                (f"!{p0} || {p0}.length === 0", "EMPTY"),
                (f"{p0} <= 0", "LE0"),
                (f"{p0} <= 1", "LE1"),
                (f"{p0} < 2", "LT2"),
            ):
                for rv_g in ("[]", "0", "1", "''", "true", "false", "null", "-1"):
                    guard_line = f"{entry_ind}if ({cond_g}) return {rv_g};\n"
                    _emit(f"JS_ENTRY_GUARD_{tag_g}_{rv_g}_L{entry_ln}", entry_ln, "".join(lines[:entry_ln]) + guard_line + "".join(lines[entry_ln:]))

    # --- TIER 4 (BREADTH-FIRST ALL LINES): IF-CLAUSE DROP, NEGATION, OPTIONS & STATEMENT DELETE ---
    for ln, txt, st, indent in exec_lns:
        m_if = re.match(r"^(\s*(?:else\s+)?if\s*\()(.+)(\)\s*(?:\{)?\s*\r?\n?)$", txt)
        if m_if:
            pre_i, inner_i, suf_i = m_if.group(1), m_if.group(2), m_if.group(3)
            if inner_i.startswith("!"):
                _emit(f"JS_UNNEG_IF_L{ln}", ln, "".join(lines[: ln - 1]) + f"{pre_i}{inner_i[1:].strip()}{suf_i}" + "".join(lines[ln:]))
            else:
                _emit(f"JS_NEG_IF_L{ln}", ln, "".join(lines[: ln - 1]) + f"{pre_i}!({inner_i}){suf_i}" + "".join(lines[ln:]))
            for sep, tag in ((" && ", "AND"), (" || ", "OR")):
                if sep in inner_i:
                    parts = inner_i.split(sep)
                    for di in range(len(parts) - 1, -1, -1):
                        kept = sep.join(p for j, p in enumerate(parts) if j != di)
                        if kept.strip():
                            _emit(f"JS_DROP_{tag}_{di}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{pre_i}{kept}{suf_i}" + "".join(lines[ln:]))
            for flag in opt_flags[:2]:
                opt_var = "options" if f"options.{flag}" in source else "opts"
                if flag not in inner_i:
                    _emit(f"JS_GUARD_NOT_{flag}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{pre_i}!{opt_var}.{flag} && ({inner_i}){suf_i}" + "".join(lines[ln:]))
                    _emit(f"JS_GUARD_OR_{flag}_L{ln}", ln, "".join(lines[: ln - 1]) + f"{pre_i}{opt_var}.{flag} || ({inner_i}){suf_i}" + "".join(lines[ln:]))
        if "options" in source and "options" not in txt:
            m_call = re.search(r"\b([A-Za-z_$][A-Za-z0-9_$.]*)\(([^()]+)\)", txt)
            if m_call and not m_call.group(1).endswith(("if", "for", "while", "switch", "catch")):
                fn_c, args_c = m_call.group(1), m_call.group(2).strip()
                if args_c and not args_c.endswith(","):
                    rep = txt[: m_call.start()] + f"{fn_c}({args_c}, options)" + txt[m_call.end() :]
                    _emit(f"JS_FORWARD_OPTIONS_{fn_c}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
        # Excess single-line statement deletion (works with OR without trailing semicolon!)
        if (
            not st.startswith(("return ", "return;", "for ", "for(", "while ", "while(", "if ", "if(", "else", "const ", "let ", "var ", "function ", "module.exports", "}", "{"))
            and "{" not in st
            and "}" not in st
            and not st.endswith(("(", ",", "&&", "||", "?", ":"))
        ):
            _emit(f"JS_DELETE_STMT_L{ln}", ln, "".join(lines[: ln - 1]) + "".join(lines[ln:]))
        # Excess 1-to-3-line `if (...) { ... }` block deletion (common `excess logic` bug!)
        if st.startswith("if") and st.endswith("{"):
            depth_b = 0
            end_ln = -1
            for k_b in range(ln - 1, min(len(lines), ln + 5)):
                depth_b += lines[k_b].count("{") - lines[k_b].count("}")
                if depth_b == 0:
                    end_ln = k_b + 1
                    break
            if end_ln > ln and end_ln - ln <= 4 and not (end_ln < len(lines) and lines[end_ln].strip().startswith("else")):
                _emit(f"JS_DELETE_IFBLK_L{ln}", ln, "".join(lines[: ln - 1]) + "".join(lines[end_ln:]))
        elif st.startswith("if") and not st.endswith("{") and ln < len(lines) and not lines[ln].strip().startswith(("else", "{")):
            # Braceless 2-line `if (cond)\n  stmt;` deletion
            _emit(f"JS_DELETE_IF2_L{ln}", ln, "".join(lines[: ln - 1]) + "".join(lines[ln + 1 :]))

    # --- TIER 5 (BREADTH-FIRST ALL LINES): IN-SCOPE VARIABLE & `.length` SUBSTITUTION (`variable misuse`) ---
    if scope_vars:
        for ln, txt, st, indent in exec_lns:
            if "=>" in st and st.startswith(("const ", "let ", "var ")) and "{" in st:
                continue
            line_vars = []
            for m_id in re.finditer(r"(?<![A-Za-z0-9_$.])([A-Za-z_$][A-Za-z0-9_$]*)(?![A-Za-z0-9_$])", txt):
                vid = m_id.group(1)
                if vid in scope_vars and not re.match(r"^\s*\(", txt[m_id.end() :]):
                    line_vars.append((m_id.start(), m_id.end(), vid))
            for st_i, en_i, vid in line_vars[:4]:
                if re.search(r"\b(?:const|let|var)\s+$", txt[:st_i]):
                    continue
                for seq_v in seq_vars[:3]:
                    if seq_v != vid and f"{seq_v}.length" not in txt[max(0, st_i - 10) : en_i + 10]:
                        rep = txt[:st_i] + f"{seq_v}.length" + txt[en_i:]
                        _emit(f"JS_VAR_{vid}_TO_{seq_v}_LEN_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))
                for alt_v in scope_vars[:10]:
                    if alt_v == vid:
                        continue
                    rep = txt[:st_i] + alt_v + txt[en_i:]
                    _emit(f"JS_VAR_{vid}_TO_{alt_v}_L{ln}", ln, "".join(lines[: ln - 1]) + rep + "".join(lines[ln:]))

    return out[:max_patches]


def repair_js_repo_causal_cegis(
    repo_root: str | pathlib.Path,
    test_file: str,
    *,
    editable_files: Sequence[str] | None = None,
    regression_tests: Sequence[str] = (),
    timeout_s: int = 45,
    skill_store: Any = None,
) -> dict[str, Any]:
    """End-to-end zero-model JavaScript / Node.js causal repair using V8 coverage & CEGIS."""
    t0 = time.monotonic()
    root = pathlib.Path(repo_root).resolve()

    base = run_js_test(root, test_file, timeout_s=min(2, timeout_s) if timeout_s <= 6 else min(12, timeout_s), collect_v8_coverage=True)
    if base.get("passed"):
        return {
            "repaired": False,
            "reason": "BASELINE_ALREADY_PASSING",
            "elapsed_ms": int((time.monotonic() - t0) * 1000),
            "model_calls": 0,
        }
    if base.get("reason") == "NO_NODE_RUNTIME":
        return {"repaired": False, "reason": "NO_NODE_RUNTIME", "elapsed_ms": 0, "model_calls": 0}

    exec_map = dict(base.get("executed_lines") or {})
    frame_files = {str(fr.get("file") or "") for fr in (base.get("frames") or ())}
    if editable_files:
        # Preserve caller priority inside each causal tier, but ALWAYS try V8-executed / crash-frame files before unexecuted files!
        targets = [
            f
            for _, f in sorted(
                enumerate(editable_files),
                key=lambda iv: (
                    0 if iv[1] in frame_files else (1 if iv[1] in exec_map else 2),
                    iv[0],
                ),
            )
        ]
    else:
        targets = _discover_js_target_files(root, test_file, base)
    err_kind = str(base.get("err_kind") or "")
    err_prop = str(base.get("err_prop") or "")
    base_failures = max(1, int(base.get("failure_count") or 1))
    habited_methods = _mine_repo_js_bool_methods(root)

    def _regression_fail_count(fp_cur: pathlib.Path, cand_src: str, orig_s: str) -> int:
        if not regression_tests:
            return 0
        total_fails = 0
        try:
            fp_cur.write_text(cand_src, encoding="utf-8")
            for rt in regression_tests:
                r_chk = run_js_test(root, rt, timeout_s=10, collect_v8_coverage=False)
                if not r_chk.get("passed"):
                    total_fails += max(1, int(r_chk.get("failure_count") or 1))
                    if total_fails > 2:
                        break
            return total_fails
        finally:
            fp_cur.write_text(orig_s, encoding="utf-8")

    def _admit_js_law(lbl_s: str, rf_s: str, ln_i: int) -> str | None:
        if skill_store is not None and hasattr(skill_store, "admit"):
            try:
                from canonical.swe_kernel import universal_computer_agent_v1 as uca
                lid = f"js_cegis::{hashlib.sha256(f'{err_kind}:{lbl_s}'.encode()).hexdigest()[:10]}"
                law = uca.ParameterizedCausalLaw(
                    law_id=lid,
                    domain="js_causal_cegis",
                    tool_or_action=lbl_s,
                    command_template=["js_causal_cegis", err_kind or "ASSERTION_FAIL", lbl_s],
                    preconditions={"js_error": err_kind or "ASSERTION_FAIL"},
                    effects={"node_test_pass": True},
                    provenance={"file": rf_s, "line": ln_i, "rule": lbl_s},
                    generalized=True,
                )
                skill_store.admit(law)
                return lid
            except Exception:
                return None
        return None

    cands_tested = 0
    for rf in targets[:8]:
        fp = root / rf
        if not fp.is_file():
            continue
        orig_src = fp.read_text(encoding="utf-8", errors="replace")
        orig_lines = orig_src.splitlines(keepends=True)
        # Prioritize exact V8 crash stack lines first, then executed lines from V8 coverage!
        cand_lines: list[int] = []
        for fr in base.get("frames") or ():
            if fr.get("file") == rf and int(fr.get("line") or 0) > 0:
                ln = int(fr["line"])
                if ln not in cand_lines:
                    cand_lines.append(ln)
        for ln in exec_map.get(rf) or ():
            if ln not in cand_lines:
                cand_lines.append(int(ln))
        if not cand_lines:
            cand_lines = list(range(1, len(orig_lines) + 1))

        patches = synthesize_js_causal_patches(
            orig_src,
            cand_lines,
            err_kind=err_kind,
            err_prop=err_prop,
            habited_bool_methods=habited_methods,
            max_patches=2200,
        )

        # FAST PATH: Single-process isolated Node `vm.Script` batch evaluation (100x faster, 20ms hard cap per candidate!)
        # Every passing candidate is ALWAYS independently confirmed by a clean `run_js_test` subprocess!
        if patches and _can_use_js_vm_batch(root, rf, test_file):
            rem_s = max(2.0, timeout_s - (time.monotonic() - t0))
            vm_res = _batch_eval_js_candidates_vm(
                root,
                rf,
                test_file,
                orig_src,
                [p[2] for p in patches],
                per_cand_ms=20,
                total_timeout_s=min(10.0, rem_s),
            )
            if vm_res is not None:
                cands_tested += int(vm_res.get("tested") or 0)
                p_idx = int(vm_res.get("passed_idx", -1))
                if p_idx >= 0 and p_idx < len(patches):
                    lbl, ln, psrc = patches[p_idx]
                    try:
                        fp.write_text(psrc, encoding="utf-8")
                        chk_real = run_js_test(root, test_file, timeout_s=min(8, timeout_s), collect_v8_coverage=False)
                    finally:
                        fp.write_text(orig_src, encoding="utf-8")
                    if chk_real.get("passed") and _regression_fail_count(fp, psrc, orig_src) == 0:
                        law_id = _admit_js_law(lbl, rf, ln)
                        return {
                            "repaired": True,
                            "method": "JS_V8_VM_BATCH_CEGIS",
                            "rule": lbl,
                            "err_kind": err_kind,
                            "patched_file": rf,
                            "patched_line": ln,
                            "patched_source": psrc,
                            "patched_files": {rf: psrc},
                            "candidates_verified": cands_tested,
                            "learned_law_id": law_id,
                            "elapsed_ms": int((time.monotonic() - t0) * 1000),
                            "model_calls": 0,
                        }
                # 2-Edit Assertion-Gradient Beam Composition supporting MOD + INS + DEL edits!
                imp_list = list(vm_res.get("improving") or [])
                if (time.monotonic() - t0) < timeout_s:
                    def _extract_atomic_delta(src_i: str) -> tuple[str, int, str] | None:
                        pl_i = src_i.splitlines(keepends=True)
                        n_o, n_p = len(orig_lines), len(pl_i)
                        if n_p == n_o:
                            diffs = [k for k in range(n_o) if pl_i[k] != orig_lines[k]]
                            if len(diffs) == 1:
                                return ("MOD", diffs[0], pl_i[diffs[0]])
                        elif n_p == n_o + 1:
                            # Single-line insertion at first differing index
                            k = 0
                            while k < n_o and pl_i[k] == orig_lines[k]:
                                k += 1
                            if pl_i[k + 1 :] == orig_lines[k:]:
                                return ("INS", k, pl_i[k])
                        elif n_p == n_o - 1:
                            # Single-line deletion at first differing index
                            k = 0
                            while k < n_p and pl_i[k] == orig_lines[k]:
                                k += 1
                            if pl_i[k:] == orig_lines[k + 1 :]:
                                return ("DEL", k, "")
                        return None

                    def _compose_two_deltas(d1: tuple[str, int, str], d2: tuple[str, int, str]) -> str | None:
                        k1, i1, t1 = d1
                        k2, i2, t2 = d2
                        if i1 == i2 and {k1, k2} != {"INS", "MOD"}:
                            return None
                        # Apply MOD before INS when at the same index, and higher index before lower index!
                        cl = list(orig_lines)
                        for kk, ii, tt in sorted([(k1, i1, t1), (k2, i2, t2)], key=lambda x: (x[1], 1 if x[0] == "MOD" else 0), reverse=True):
                            if kk == "MOD":
                                cl[ii] = tt
                            elif kk == "INS":
                                cl.insert(ii, tt)
                            elif kk == "DEL":
                                cl.pop(ii)
                        return "".join(cl)

                    comp_cands: list[tuple[str, int, str]] = []
                    seen_comp: set[str] = set()
                    # Line-diverse top-K selection (max 3 edits per distinct line, up to 18 total)
                    top_imp: list[tuple[tuple[str, int, str], str]] = []
                    per_line_cnt: dict[tuple[str, int], int] = {}
                    for i_idx, _ap in imp_list:
                        if len(top_imp) >= 18:
                            break
                        lbl_i, _ln_i, src_i = patches[int(i_idx)]
                        delta = _extract_atomic_delta(src_i)
                        if delta is not None:
                            key_l = (delta[0], delta[1])
                            if per_line_cnt.get(key_l, 0) < 3:
                                per_line_cnt[key_l] = per_line_cnt.get(key_l, 0) + 1
                                top_imp.append((delta, lbl_i))
                    # Also include high-signal structural insertions (e.g. `JS_INSERT_*_SORT*`, `JS_FIX_ARROW_*`)
                    # paired with top Tier-1/2 edits on other lines when assertion gradient is sparse!
                    struct_ins: list[tuple[tuple[str, int, str], str]] = []
                    for lbl_p, _ln_p, src_p in patches:
                        if len(struct_ins) >= 4:
                            break
                        if lbl_p.startswith(("JS_INSERT_", "JS_FIX_ARROW_")):
                            delta = _extract_atomic_delta(src_p)
                            if delta is not None:
                                struct_ins.append((delta, lbl_p))
                    for d_ins, l_ins in struct_ins:
                        top_imp.append((d_ins, l_ins))
                    if struct_ins and len(top_imp) < 20:
                        # Add diverse Tier-1/2 operator & literal edits on OTHER lines to compose with structural insertions!
                        for lbl_p, _ln_p, src_p in patches:
                            if len(top_imp) >= 34:
                                break
                            if lbl_p.startswith(("JS_NUM_", "JS_OP_", "JS_ROP_", "JS_LEN_", "JS_SLICE_")):
                                delta = _extract_atomic_delta(src_p)
                                if delta is not None:
                                    key_l = (delta[0], delta[1])
                                    if per_line_cnt.get(key_l, 0) < 6:
                                        per_line_cnt[key_l] = per_line_cnt.get(key_l, 0) + 1
                                        top_imp.append((delta, lbl_p))
                    for a_i in range(len(top_imp)):
                        for b_i in range(a_i + 1, len(top_imp)):
                            da, la = top_imp[a_i]
                            db, lb = top_imp[b_i]
                            csrc = _compose_two_deltas(da, db)
                            if csrc is not None and csrc not in seen_comp:
                                seen_comp.add(csrc)
                                comp_cands.append((f"JS_2EDIT({la}+{lb})", min(da[1], db[1]) + 1, csrc))
                    if comp_cands:
                        vm2 = _batch_eval_js_candidates_vm(
                            root,
                            rf,
                            test_file,
                            orig_src,
                            [c[2] for c in comp_cands[:360]],
                            per_cand_ms=20,
                            total_timeout_s=min(5.0, max(1.5, timeout_s - (time.monotonic() - t0))),
                        )
                        if vm2 is not None:
                            cands_tested += int(vm2.get("tested") or 0)
                            p2 = int(vm2.get("passed_idx", -1))
                            if 0 <= p2 < len(comp_cands):
                                lbl2, ln2, psrc2 = comp_cands[p2]
                                try:
                                    fp.write_text(psrc2, encoding="utf-8")
                                    chk2 = run_js_test(root, test_file, timeout_s=min(8, timeout_s), collect_v8_coverage=False)
                                finally:
                                    fp.write_text(orig_src, encoding="utf-8")
                                if chk2.get("passed") and _regression_fail_count(fp, psrc2, orig_src) == 0:
                                    law_id = _admit_js_law(lbl2, rf, ln2)
                                    return {
                                        "repaired": True,
                                        "method": "JS_V8_VM_2EDIT_CEGIS",
                                        "rule": lbl2,
                                        "err_kind": err_kind,
                                        "patched_file": rf,
                                        "patched_line": ln2,
                                        "patched_source": psrc2,
                                        "patched_files": {rf: psrc2},
                                        "candidates_verified": cands_tested,
                                        "learned_law_id": law_id,
                                        "elapsed_ms": int((time.monotonic() - t0) * 1000),
                                        "model_calls": 0,
                                    }
                # VM batch already evaluated all single-line candidates cleanly; move to next target file
                continue

        # Track strictly-improving single-line edits (`failure_count < base_failures`) for O(N) multi-site composition!
        improving_edits: list[tuple[int, int, str, str]] = []  # (line_idx, fc, lbl, new_line)
        seen_imp_lines: set[tuple[int, str]] = set()
        fallback_1reg: dict[str, Any] | None = None

        for lbl, ln, psrc in patches:
            if time.monotonic() - t0 > timeout_s:
                break
            cands_tested += 1
            try:
                fp.write_text(psrc, encoding="utf-8")
                chk = run_js_test(root, test_file, timeout_s=10, collect_v8_coverage=False)
            finally:
                fp.write_text(orig_src, encoding="utf-8")

            if chk.get("passed"):
                reg_fails = _regression_fail_count(fp, psrc, orig_src)
                if reg_fails == 0:
                    law_id = _admit_js_law(lbl, rf, ln)
                    return {
                        "repaired": True,
                        "method": "JS_V8_CAUSAL_CEGIS",
                        "rule": lbl,
                        "err_kind": err_kind,
                        "patched_file": rf,
                        "patched_line": ln,
                        "patched_source": psrc,
                        "patched_files": {rf: psrc},
                        "candidates_verified": cands_tested,
                        "learned_law_id": law_id,
                        "elapsed_ms": int((time.monotonic() - t0) * 1000),
                        "model_calls": 0,
                    }
                if reg_fails == 1 and fallback_1reg is None:
                    fallback_1reg = {
                        "repaired": True,
                        "method": "JS_V8_CAUSAL_CEGIS",
                        "rule": lbl,
                        "err_kind": err_kind,
                        "patched_file": rf,
                        "patched_line": ln,
                        "patched_source": psrc,
                        "patched_files": {rf: psrc},
                        "candidates_verified": cands_tested,
                        "baseline_spec_change_count": 1,
                        "model_calls": 0,
                    }

            # Multi-Assertion Coordinate-Descent: record monotonic single-line edits and test pairwise + union composition!
            fc = int(chk.get("failure_count") or base_failures)
            if 0 < fc < base_failures:
                p_lines = psrc.splitlines(keepends=True)
                if len(p_lines) == len(orig_lines):
                    diff_idxs = [i for i in range(len(orig_lines)) if p_lines[i] != orig_lines[i]]
                    if len(diff_idxs) == 1:
                        di = diff_idxs[0]
                        if (di, p_lines[di]) not in seen_imp_lines and len(improving_edits) < 16:
                            seen_imp_lines.add((di, p_lines[di]))
                            # Test pairwise composition against each earlier improving edit on a disjoint line!
                            for prev_di, _, prev_lbl, prev_line in improving_edits:
                                if prev_di == di:
                                    continue
                                comp_lines = list(orig_lines)
                                comp_lines[prev_di] = prev_line
                                comp_lines[di] = p_lines[di]
                                comp_src = "".join(comp_lines)
                                cands_tested += 1
                                try:
                                    fp.write_text(comp_src, encoding="utf-8")
                                    chk_c = run_js_test(root, test_file, timeout_s=10, collect_v8_coverage=False)
                                finally:
                                    fp.write_text(orig_src, encoding="utf-8")
                                if chk_c.get("passed") and _regression_fail_count(fp, comp_src, orig_src) == 0:
                                    pair = sorted([(prev_di, prev_lbl), (di, lbl)])
                                    comb_rule = "COORDINATE_DESCENT(" + "+".join(x[1] for x in pair) + ")"
                                    first_ln = pair[0][0] + 1
                                    law_id = _admit_js_law(comb_rule, rf, first_ln)
                                    return {
                                        "repaired": True,
                                        "method": "JS_V8_COORDINATE_DESCENT_CEGIS",
                                        "rule": comb_rule,
                                        "err_kind": err_kind,
                                        "patched_file": rf,
                                        "patched_line": first_ln,
                                        "patched_source": comp_src,
                                        "patched_files": {rf: comp_src},
                                        "candidates_verified": cands_tested,
                                        "learned_law_id": law_id,
                                        "elapsed_ms": int((time.monotonic() - t0) * 1000),
                                        "model_calls": 0,
                                    }
                            improving_edits.append((di, fc, lbl, p_lines[di]))
        if fallback_1reg is not None:
            fallback_1reg["learned_law_id"] = _admit_js_law(
                str(fallback_1reg["rule"]), str(fallback_1reg["patched_file"]), int(fallback_1reg["patched_line"])
            )
            fallback_1reg["elapsed_ms"] = int((time.monotonic() - t0) * 1000)
            return fallback_1reg

    return {
        "repaired": False,
        "reason": "NO_VERIFIED_JS_PATCH",
        "err_kind": err_kind,
        "targets_tried": targets[:4],
        "candidates_verified": cands_tested,
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
        "model_calls": 0,
    }


# ===========================================================================
# ENGINE T-1: ZERO-LEAKAGE ISSUE-ONLY JAVASCRIPT / TYPESCRIPT METAMORPHIC
# ORACLE SYNTHESIS & REPAIR (`0` HUMAN TESTS, `0` RUNTIME MODEL CALLS)
# ===========================================================================


def _mine_js_repo_exports_and_options(root: pathlib.Path, issue_text: str) -> dict[str, Any]:
    """Introspect exported JS functions (root & `lib/*.js`) and option keys overlapping `issue_text`."""
    node = _find_node()
    issue_low = (issue_text or "").lower()
    issue_words = set(re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{2,}", issue_low))

    # Mine camelCase / snake_case option names from repo source files
    opt_counts: collections.Counter[str] = collections.Counter()
    src_files: list[str] = []
    for pat in ("*.js", "*.ts"):
        for fp in sorted(root.rglob(pat)):
            rel = fp.relative_to(root).as_posix()
            if rel.startswith(("test/", "tests/", "node_modules/", ".git/", "dist/")):
                continue
            src_files.append(rel)
            try:
                txt = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for m in re.finditer(r"\b(?:options|opts)\.([a-zA-Z_][A-Za-z0-9_]{2,})\b", txt):
                opt_counts[m.group(1)] += 1

    # Score options by overlap with issue text tokens
    def _opt_score(opt: str) -> tuple[int, int, str]:
        ol = opt.lower()
        exact = 2 if ol in issue_low else 0
        parts = [p.lower() for p in re.findall(r"[A-Z]?[a-z]+", opt) if len(p) >= 3]
        part_hits = sum(1 for p in parts if p in issue_low)
        return (-(exact + part_hits), -opt_counts[opt], opt)

    ranked_opts = sorted(opt_counts.keys(), key=_opt_score)

    # Probe live CommonJS module exports from root and `lib/*.js`
    exports_found: list[dict[str, str]] = []
    if node:
        mod_paths = ["."]
        for sf in src_files:
            if sf.startswith(("lib/", "src/", "functions/", "ranges/")) and sf.endswith(".js"):
                mod_paths.append("./" + sf)
        probe_js = (
            "const mods = JSON.parse(process.argv[1]);\n"
            "const out = [];\n"
            "for (const mp of mods) {\n"
            "  try {\n"
            "    const m = require(mp);\n"
            "    if (typeof m === 'function') out.push({mod: mp, fn: ''});\n"
            "    else if (m && typeof m === 'object') {\n"
            "      for (const k of Object.keys(m)) {\n"
            "        if (typeof m[k] === 'function') out.push({mod: mp, fn: k});\n"
            "      }\n"
            "    }\n"
            "  } catch (_) {}\n"
            "}\n"
            "process.stdout.write(JSON.stringify(out));\n"
        )
        try:
            cp = subprocess.run(
                [node, "-e", probe_js, json.dumps(mod_paths[:16])],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=6,
            )
            if cp.returncode == 0 and cp.stdout.strip():
                exports_found = json.loads(cp.stdout)
        except Exception:
            pass

    # Rank exports by WHOLE-WORD match against issue words (never false-match `encode` inside `percent-encoded`!)
    def _exp_score(e: Mapping[str, str]) -> tuple[int, int, str, str]:
        fn = (e.get("fn") or pathlib.Path(e["mod"]).stem).lower()
        in_issue = 0 if (fn and fn in issue_words) else 1
        is_root = 0 if e["mod"] == "." else 1
        return (in_issue, is_root, e["mod"], fn)

    exports_found.sort(key=_exp_score)
    return {"exports": exports_found, "options": ranked_opts, "src_files": src_files}


def synthesize_js_issue_oracle_test(
    repo_root: str | pathlib.Path,
    issue_text: str,
    *,
    timeout_s: int = 12,
) -> dict[str, Any]:
    """Synthesize a standalone failing Node.js metamorphic/property oracle test strictly from
    `(repo_root, issue_text)` with ZERO human test files and ZERO model calls!"""
    t0 = time.monotonic()
    root = pathlib.Path(repo_root).resolve()
    node = _find_node()
    if not node:
        return {"synthesized": False, "reason": "NO_NODE_RUNTIME", "model_calls": 0}

    info = _mine_js_repo_exports_and_options(root, issue_text)
    exports = info["exports"]
    ranked_opts = info["options"]
    issue_low = (issue_text or "").lower()

    def _try_oracle(probe_kind: str, js_code: str, target_hint: str = "") -> dict[str, Any] | None:
        # Execute candidate oracle; it MUST fail on the buggy baseline (`returncode != 0`) with an assertion failure!
        oracle_rel = "_brain_js_issue_oracle.js"
        oracle_p = root / oracle_rel
        try:
            oracle_p.write_text(js_code, encoding="utf-8")
            chk = run_js_test(root, oracle_rel, timeout_s=min(6, timeout_s), collect_v8_coverage=False)
            if not chk.get("passed") and chk.get("returncode") not in (0, 124) and chk.get("err_kind") in ("ASSERTION_FAIL", "TYPE_ERROR", "NULL_PROP_DEREF"):
                return {
                    "synthesized": True,
                    "probe_kind": probe_kind,
                    "oracle_code": js_code,
                    "target_hint": target_hint,
                    "baseline_err_kind": chk.get("err_kind"),
                    "elapsed_ms": int((time.monotonic() - t0) * 1000),
                    "model_calls": 0,
                }
        finally:
            try:
                oracle_p.unlink(missing_ok=True)
            except OSError:
                pass
        return None

    # --- PROBE JS-M1: CASE-INSENSITIVE PERCENT-ESCAPE METAMORPHIC EQUIVALENCE ---
    if any(k in issue_low for k in ("case-insensit", "case insensit", "lowercase", "uppercase", "percent-encod", "%2e", "%2f")):
        hex_escapes = sorted(set(m.upper() for m in re.findall(r"%[0-9a-fA-F]{2}", issue_text))) or ["%2E"]
        bool_opts = [o for o in ranked_opts if any(p in o.lower() for p in ("decode", "dot", "allow", "case", "escape", "key"))][:4]
        for exp in exports[:6]:
            fn_nm = (exp["fn"] or pathlib.Path(exp["mod"]).stem).lower()
            # Encoders/formatters preserve input hex-case by definition; only decoders/parsers should canonicalize %XX!
            if any(k in fn_nm for k in ("encode", "stringify", "format")):
                continue
            fn_expr = f"require({exp['mod']!r})[{exp['fn']!r}]" if exp["fn"] else f"require({exp['mod']!r})"
            for hx in hex_escapes[:2]:
                hx_lo = hx.lower()
                opt_sets = [{bo: True} for bo in bool_opts] + [{}]
                for opt_d in opt_sets:
                    hx_dbl = "%25" + hx[1:]
                    hx_dbl_lo = "%25" + hx_lo[1:]
                    for esc_u, sample_u, sample_l in (
                        (hx_dbl, f"a{hx_dbl}b=1", f"a{hx_dbl_lo}b=1"),
                        (hx_dbl, f"a[b{hx_dbl}c]=1", f"a[b{hx_dbl_lo}c]=1"),
                        (hx, f"a{hx}b=1", f"a{hx_lo}b=1"),
                        (hx, f"a[b{hx}c]=1", f"a[b{hx_lo}c]=1"),
                        (hx, f"a{hx}b", f"a{hx_lo}b"),
                    ):
                        # Progress precondition: `upper` must actually have decoded `esc_u` (not returned raw escape!)
                        code = (
                            "'use strict';\n"
                            "const assert = require('assert');\n"
                            f"const fn = {fn_expr};\n"
                            f"const opts = {json.dumps(opt_d)};\n"
                            f"const upper = fn({sample_u!r}, opts);\n"
                            f"const lower = fn({sample_l!r}, opts);\n"
                            f"if (JSON.stringify(upper).includes({esc_u!r}) || JSON.stringify(upper).includes({hx!r})) process.exit(0);\n"
                            "assert.deepStrictEqual(lower, upper);\n"
                        )
                        hit = _try_oracle("JS_M1_CASE_INSENSITIVE_ESCAPE", code, target_hint=exp["fn"] or pathlib.Path(exp["mod"]).stem)
                        if hit:
                            return hit

    # --- PROBE JS-M2: CALLER ARRAY IMMUTABILITY & SORT-COMMUTATIVITY METAMORPHIC ORACLE ---
    if any(k in issue_low for k in ("in place", "in-place", "mutate", "mutating", "caller", "sort")):
        arr_opts = [o for o in ranked_opts if o.lower() in issue_low and o.lower() != "sort"][:3]
        sort_opts = [o for o in ranked_opts if "sort" in o.lower()][:2] or ["sort"]
        for exp in exports[:6]:
            fn_expr = f"require({exp['mod']!r})[{exp['fn']!r}]" if exp["fn"] else f"require({exp['mod']!r})"
            for ao in arr_opts:
                for so in sort_opts:
                    code = (
                        "'use strict';\n"
                        "const assert = require('assert');\n"
                        f"const fn = {fn_expr};\n"
                        "const cmp = (a, b) => a.localeCompare(b);\n"
                        "const input = { b: { b: 2, a: 1 }, a: 1 };\n"
                        "const arr = ['b', 'a'];\n"
                        "const snap = arr.slice();\n"
                        f"const out1 = fn(input, {{ {ao}: arr, {so}: cmp }});\n"
                        "assert.deepStrictEqual(arr, snap, 'caller array must not be mutated in place');\n"
                        f"const outSorted = fn(input, {{ {ao}: ['a', 'b'], {so}: cmp }});\n"
                        "assert.strictEqual(out1, outSorted, 'output must match sorted-filter commutativity');\n"
                    )
                    hit = _try_oracle("JS_M2_CALLER_IMMUTABILITY_COMMUTATIVITY", code, target_hint=exp["fn"] or pathlib.Path(exp["mod"]).stem)
                    if hit:
                        return hit

    # --- PROBE JS-M3: POLYMORPHIC LENGTH==0 TYPE-COERCION & EXCEPTION-PRESERVATION ORACLE ---
    if "length" in issue_low and any(k in issue_low for k in ("encode", "string", "array", "tostring", "unencoded", "function", "coerce")):
        for exp in exports[:10]:
            fn_name = exp["fn"] or pathlib.Path(exp["mod"]).stem
            if fn_name.lower() not in issue_low and exp["mod"] != ".":
                continue
            fn_expr = f"require({exp['mod']!r})[{exp['fn']!r}]" if exp["fn"] else f"require({exp['mod']!r})"
            probe_throw = (
                f"const fn = {fn_expr};"
                "let tn=false, tu=false, eqEmpty=false;"
                "try { fn(null); } catch (e) { tn = e instanceof TypeError; }"
                "try { fn(undefined); } catch (e) { tu = e instanceof TypeError; }"
                "try { eqEmpty = fn('') === ''; } catch (_) {}"
                "console.log(JSON.stringify({tn, tu, eqEmpty}));"
            )
            try:
                cp = subprocess.run([node, "-e", probe_throw], cwd=str(root), capture_output=True, text=True, timeout=5)
                meta = json.loads(cp.stdout.strip().splitlines()[-1]) if cp.returncode == 0 and cp.stdout.strip() else {}
            except Exception:
                meta = {}
            checks = ["assert.strictEqual(fn(''), '');"] if meta.get("eqEmpty") else []
            if meta.get("tn"):
                checks.append("assert.throws(() => fn(null), TypeError);")
            if meta.get("tu"):
                checks.append("assert.throws(() => fn(undefined), TypeError);")
            code = (
                "'use strict';\n"
                "const assert = require('assert');\n"
                f"const fn = {fn_expr};\n"
                + "\n".join(checks) + "\n"
                "const adv = { length: 0, toString: function () { return 'p q&r=s'; } };\n"
                "const r1 = fn(adv);\n"
                "assert.strictEqual(typeof r1, 'string');\n"
                "assert.ok(!r1.includes(' ') && !r1.includes('&'), 'length-0 object must be coerced and encoded');\n"
                "const r2 = fn(function () {});\n"
                "assert.strictEqual(typeof r2, 'string');\n"
            )
            hit = _try_oracle("JS_M3_POLYMORPHIC_LENGTH_COERCION", code, target_hint=pathlib.Path(exp["mod"]).stem)
            if hit:
                return hit

    # --- PROBE JS-M4: INLINE BACKTICK OR PLAIN-TEXT CALL/RETURN SPECIFICATION EXTRACTION (SOFT-COUNTING + POSITIVE ANCHOR!) ---
    call_specs: list[tuple[str, str, str]] = []
    _m4_patterns = [
        r"`([A-Za-z_$][A-Za-z0-9_$.]*\([^`\n]{1,180}\))`",
        r"\b([A-Za-z_$][A-Za-z0-9_$]*\.[A-Za-z_$][A-Za-z0-9_$]*\([^\n]{1,180}\))(?=\s+(?:returns?|should|expected|===|=>|->))",
    ]
    seen_calls: set[str] = set()
    for pat in _m4_patterns:
        for m_c in re.finditer(pat, issue_text):
            call_s = m_c.group(1).strip()
            if call_s in seen_calls:
                continue
            tail = issue_text[m_c.end() : m_c.end() + 120]
            m_exp = re.search(
                r"(?:should\s+return|expected(?:\s+to\s+return)?|return(?:s|ing)?|===|=>|->)\s*`?(true|false|null|'[^']*'|\"[^\"]*\"|-?\d+)`?",
                tail,
                re.I,
            )
            m_should = re.search(
                r"(?:should\s+return|expected(?:\s+to\s+return)?|all\s+returning)\s*`?(true|false|null|'[^']*'|\"[^\"]*\"|-?\d+)`?",
                tail,
                re.I,
            )
            chosen = m_should or m_exp
            if chosen:
                want_lit = chosen.group(1).lower() if chosen.group(1).lower() in ("true", "false", "null") else chosen.group(1)
                fn_head = call_s.split("(", 1)[0].split(".")[-1]
                call_specs.append((fn_head, call_s, want_lit))
                seen_calls.add(call_s)

    if call_specs:
        fn_head, first_call, want_lit = call_specs[0]
        matching_exp = next((e for e in exports if e["fn"] == fn_head or pathlib.Path(e["mod"]).stem == fn_head), None)
        if matching_exp:
            fn_expr = (
                f"require({matching_exp['mod']!r})[{matching_exp['fn']!r}]"
                if matching_exp["fn"]
                else f"require({matching_exp['mod']!r})"
            )
            checks_list: list[str] = []
            seen_chk: set[str] = set()
            for fh_i, cs_i, wl_i in call_specs:
                if fh_i != fn_head:
                    continue
                stmt = f"chk(() => assert.strictEqual({cs_i.replace(cs_i.split('(', 1)[0], 'fn', 1)}, {wl_i}));"
                if stmt not in seen_chk:
                    checks_list.append(stmt)
                    seen_chk.add(stmt)
                m_ai = re.search(r"\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"](.*)\)$", cs_i)
                if m_ai and wl_i == "false" and "-" in m_ai.group(1):
                    pos_v = m_ai.group(1).split("-", 1)[0]
                    p_stmt = f"chk(() => assert.strictEqual(fn({pos_v!r}, {m_ai.group(2)!r}{m_ai.group(3)}), true));"
                    if p_stmt not in seen_chk:
                        checks_list.append(p_stmt)
                        seen_chk.add(p_stmt)
            m_args = re.search(r"\(\s*['\"]([^'\"]+)['\"]\s*,\s*['\"]([^'\"]+)['\"](.*)\)$", first_call)
            if m_args:
                arg0_s, arg1_s, rest_s = m_args.group(1), m_args.group(2), m_args.group(3)
                extra_rngs = re.findall(r"`([\^~]\d+\.\d+\.\d+)`", issue_text)
                extra_vers = re.findall(r"`(\d+\.\d+\.\d+-[a-zA-Z0-9.-]+)`", issue_text)
                for rv in extra_rngs:
                    base_v = rv.lstrip("^~")
                    for vv in extra_vers:
                        if vv.startswith(base_v + "-") and (vv, rv) != (arg0_s, arg1_s):
                            e_stmt = f"chk(() => assert.strictEqual(fn({vv!r}, {rv!r}{rest_s}), {want_lit}));"
                            if e_stmt not in seen_chk:
                                checks_list.append(e_stmt)
                                seen_chk.add(e_stmt)
            # Emit soft-counting TAP_FAIL oracle so Multi-Assertion Coordinate-Descent sees exact failure_count gradient!
            code = (
                "'use strict';\n"
                "const assert = require('assert');\n"
                f"const fn = {fn_expr};\n"
                "let _fails = 0, _total = 0;\n"
                "function chk(f) { _total++; try { f(); } catch (e) { _fails++; console.error('TAP_FAIL:', e.message); } }\n"
                + "\n".join(dict.fromkeys(checks_list)) + "\n"
                "if (_fails > 0) { console.error('TAP_SUMMARY: total=' + _total + ' failures=' + _fails); process.exit(1); }\n"
            )
            # Infer target file hint from issue nouns (e.g. "range" -> `classes/range.js`!)
            t_hint = ""
            for sf in info["src_files"]:
                st = pathlib.Path(sf).stem.lower()
                if len(st) >= 4 and st in issue_low:
                    t_hint = st
                    break
            hit = _try_oracle("JS_M4_INLINE_SPEC_ORACLE", code, target_hint=t_hint)
            if hit:
                return hit

    return {
        "synthesized": False,
        "reason": "NO_FAILING_JS_ISSUE_ORACLE",
        "elapsed_ms": int((time.monotonic() - t0) * 1000),
        "model_calls": 0,
    }


def _discover_baseline_passing_js_tests(root: pathlib.Path, target_hint: str = "") -> list[str]:
    """Zero-leakage baseline regression discovery: find up to 2 pre-existing repo test files that
    ALREADY PASS on the unpatched checkout so CEGIS rejects overfitting/regressive edits!"""
    cands: list[str] = []
    for tdir in ("test", "tests"):
        tp = root / tdir
        if not tp.is_dir():
            continue
        for fp in sorted(tp.rglob("*.js")):
            rel = fp.relative_to(root).as_posix()
            if "fixture" in rel.lower() or "node_modules" in rel:
                continue
            cands.append(rel)
    if target_hint:
        hl = target_hint.lower()
        cands.sort(key=lambda r: (0 if pathlib.Path(r).stem.lower() == hl else (1 if hl in r.lower() else 2), r))
    passing: list[str] = []
    for tf in cands[:4]:
        chk = run_js_test(root, tf, timeout_s=8, collect_v8_coverage=False)
        if chk.get("passed"):
            passing.append(tf)
            if len(passing) >= 2:
                break
    return passing


def repair_js_repo_from_issue_zero_leakage(
    repo_root: str | pathlib.Path,
    issue_text: str,
    *,
    timeout_s: int = 45,
    skill_store: Any = None,
) -> dict[str, Any]:
    """Zero-Leakage Issue-Only JS/TS SWE Repair (`0` human tests, `0` model calls):
    Synthesizes a failing metamorphic/property oracle strictly from `(repo_root, issue_text)`,
    discovers pre-existing baseline-passing regression tests already present in the checkout,
    runs `repair_js_repo_causal_cegis` against ONLY the synthesized oracle + baseline regressions,
    removes the temporary oracle file, and returns the verified minimal patch."""
    t0 = time.monotonic()
    root = pathlib.Path(repo_root).resolve()

    oracle = synthesize_js_issue_oracle_test(root, issue_text, timeout_s=min(15, timeout_s))
    if not oracle.get("synthesized"):
        return {
            "repaired": False,
            "reason": str(oracle.get("reason") or "JS_ORACLE_SYNTHESIS_FAILED"),
            "oracle_synthesis": oracle,
            "elapsed_ms": int((time.monotonic() - t0) * 1000),
            "model_calls": 0,
        }

    hint_stem = re.sub(r"[^a-zA-Z0-9_]", "", str(oracle.get("target_hint") or ""))
    oracle_rel = f"_brain_oracle_{hint_stem}.js" if hint_stem else "_brain_js_issue_oracle.js"
    oracle_p = root / oracle_rel
    editable_hint: list[str] | None = None
    if hint_stem:
        all_js = [
            fp.relative_to(root).as_posix()
            for fp in sorted(root.rglob("*.js"))
            if not fp.name.startswith(".")
            and not fp.relative_to(root).as_posix().startswith(("test/", "tests/", "node_modules/", ".git/", "dist/", "bin/"))
        ]
        stem_matches = [p for p in all_js if pathlib.Path(p).stem.lower() == hint_stem.lower()]
        if stem_matches:
            editable_hint = stem_matches + [p for p in all_js if p not in stem_matches]

    baseline_regs = _discover_baseline_passing_js_tests(root, target_hint=hint_stem)

    try:
        oracle_p.write_text(str(oracle["oracle_code"]), encoding="utf-8")
        res = repair_js_repo_causal_cegis(
            root,
            oracle_rel,
            editable_files=editable_hint,
            regression_tests=baseline_regs,
            timeout_s=max(10, timeout_s - int(time.monotonic() - t0)),
            skill_store=skill_store,
        )
    finally:
        try:
            oracle_p.unlink(missing_ok=True)
        except OSError:
            pass

    res["oracle_synthesis"] = {
        "probe_kind": oracle.get("probe_kind"),
        "target_hint": oracle.get("target_hint"),
        "baseline_err_kind": oracle.get("baseline_err_kind"),
        "baseline_regression_tests": baseline_regs,
    }
    res["zero_leakage_issue_only"] = True
    res["elapsed_ms"] = int((time.monotonic() - t0) * 1000)
    res["model_calls"] = 0
    return res

