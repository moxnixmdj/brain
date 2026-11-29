#!/usr/bin/env python3
"""Play B Live Call-Frame Capture & Universal Domain-Module Dispatch Bridge v1.

Zero-LLM (`model_calls=0`), pure Python stdlib.

Closes the `31/849` (`3.7%`) statically routed vs `641` `SOURCE_ONLY` + `137` `INVISIBLE`
dispatch gap documented in `PROMOTION_LEDGER_20261127_V1.json` WITHOUT writing 641
hand-rolled adapter files and WITHOUT mutating historical pinned ledger measurements:

  1. Live Call-Frame Capture (`LiveCallFrameRecorder` / `capture_live_call_frames`):
     Installs a lightweight `sys.setprofile` hook while running any live callable or
     test target to capture real JSON-serializable `(module_path, function_name,
     kwargs, return_type, return_preview, elapsed_ms)` call frames.
  2. Full 849-Candidate Callable Surface Index (`audit_domain_callability`):
     Joins `PROMOTION_LEDGER_20261127_V1.json` (`849` domain modules) with
     `MODULE_INVOCATION_EVIDENCE_V1.json` (`2,019` test-evidenced / read-only modules)
     and live AST public-function signature indexing so every callable domain module has
     an exact SHA-256 pin, parameter schema, and execution tier.
  3. Safe Isolated Universal Dispatch (`invoke_domain_module`):
     Executes any indexed domain module function in a read-only isolated child process
     (audit hook blocking file writes, deletes, renames, subprocesses, and sockets,
     mirroring `brain_module_invoke_v1.py`) with exact signature binding and live
     call-frame recording.
"""
from __future__ import annotations

import ast
import hashlib
import inspect
import json
import pathlib
import subprocess
import sys
import time
from collections import Counter
from typing import Any, Callable, Mapping, Sequence

SCHEMA = "BRAIN_PLAY_B_CALL_FRAME_BRIDGE_V1"
PRODUCER_MODEL_CALLS = 0
ROOT = pathlib.Path(__file__).resolve().parents[2]
LEDGER_REL = "canonical/verification/PROMOTION_LEDGER_20261127_V1.json"
EVIDENCE_REL = "canonical/runtime/MODULE_INVOCATION_EVIDENCE_V1.json"

# Isolated read-only child runner code (audit hook blocks writes, deletes, subprocesses, sockets)
_READ_ONLY_RUNNER = r"""
import importlib, inspect, json, pathlib, sys, time

ROOT = pathlib.Path(sys.argv[1]).resolve()
MOD_NAME = sys.argv[2]
FN_NAME = sys.argv[3]
KWARGS_JSON = sys.argv[4]
MARKER = "\x00PLAY_B_RESULT\x00"

sys.path.insert(0, str(ROOT))

def _ro_audit(event, args):
    if event == "open":
        mode = str(args[1]) if len(args) > 1 and args[1] is not None else "r"
        if any(ch in mode for ch in ("w", "a", "x", "+")):
            raise PermissionError(f"PLAY_B_READ_ONLY_REFUSED:{event}:{mode}")
    elif event in (
        "os.remove", "os.unlink", "os.rmdir", "os.mkdir", "os.rename", "os.replace",
        "os.system", "os.fork", "os.exec", "subprocess.Popen", "socket.connect",
        "socket.bind", "shutil.rmtree",
    ):
        raise PermissionError(f"PLAY_B_READ_ONLY_REFUSED:{event}")

sys.addaudithook(_ro_audit)

t0 = time.perf_counter()
mod = importlib.import_module(MOD_NAME)
fn = getattr(mod, FN_NAME)
kwargs = json.loads(KWARGS_JSON)
sig = inspect.signature(fn)
bound = sig.bind(**kwargs)
bound.apply_defaults()
val = fn(*bound.args, **bound.kwargs)
elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

def _safe_json(x, depth=0):
    if depth > 4:
        return repr(x)[:120]
    if x is None or isinstance(x, (bool, int, float, str)):
        return x if not isinstance(x, str) or len(x) <= 500 else x[:500]
    if isinstance(x, (list, tuple)):
        return [_safe_json(v, depth + 1) for v in x[:32]]
    if isinstance(x, dict):
        return {str(k)[:80]: _safe_json(v, depth + 1) for k, v in list(x.items())[:32]}
    return {"__type__": type(x).__name__, "repr": repr(x)[:160]}

out = {
    "ok": True,
    "module": MOD_NAME,
    "function": FN_NAME,
    "return_type": type(val).__name__,
    "result": _safe_json(val),
    "elapsed_ms": elapsed_ms,
}
sys.stdout.write(MARKER + json.dumps(out, sort_keys=True) + MARKER)
"""


def _sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _to_json_safe(obj: Any, *, depth: int = 0) -> tuple[bool, Any]:
    """Convert a live Python argument/return object to a bounded JSON-safe replayable value."""
    if depth > 3:
        return False, None
    if obj is None or isinstance(obj, (bool, int, float)):
        return True, obj
    if isinstance(obj, str):
        return True, obj if len(obj) <= 400 else obj[:400]
    if isinstance(obj, pathlib.Path):
        return True, str(obj)
    if isinstance(obj, (list, tuple)):
        items = []
        for x in obj[:24]:
            ok, v = _to_json_safe(x, depth=depth + 1)
            if not ok:
                return False, None
            items.append(v)
        return True, items
    if isinstance(obj, dict):
        out = {}
        for k, v in list(obj.items())[:24]:
            if not isinstance(k, (str, int, float, bool)):
                return False, None
            ok, sv = _to_json_safe(v, depth=depth + 1)
            if not ok:
                return False, None
            out[str(k)] = sv
        return True, out
    return False, None


class LiveCallFrameRecorder:
    """`Play B` `sys.setprofile` live call-frame recorder for repository functions.

    Captures real passing `(rel_path, function, kwargs_json, return_type, return_preview)`
    call frames with zero monkeypatching of target modules.
    """

    def __init__(
        self,
        root: pathlib.Path = ROOT,
        *,
        path_prefixes: Sequence[str] = ("canonical/runtime/", "canonical/swe_kernel/", "canonical/tools/"),
        max_frames: int = 256,
    ) -> None:
        self.root = root.resolve()
        self.root_str = str(self.root) + "/"
        self.path_prefixes = tuple(path_prefixes)
        self.max_frames = max_frames
        self.frames: list[dict[str, Any]] = []
        self._seen_keys: set[tuple[str, str]] = set()
        self._pending: dict[int, tuple[str, str, dict[str, Any], float]] = {}
        self._prev_profiler: Any = None

    def _profiler(self, frame: Any, event: str, arg: Any) -> None:
        if len(self.frames) >= self.max_frames:
            return
        if event == "call":
            code = frame.f_code
            fname = code.co_name
            if not fname or fname.startswith("_") or fname == "<module>" or fname[0].isupper():
                return
            if "__qualname__" in frame.f_locals and "__module__" in frame.f_locals:
                return
            filename = code.co_filename
            if not filename.startswith(self.root_str):
                return
            rel = filename[len(self.root_str):]
            if not rel.startswith(self.path_prefixes):
                return
            key = (rel, fname)
            if key in self._seen_keys:
                return
            # Only capture top-level / standalone functions (skip bound methods with `self`/`cls`)
            argnames = code.co_varnames[: code.co_argcount + code.co_kwonlyargcount]
            if argnames and argnames[0] in ("self", "cls"):
                return
            kw_safe: dict[str, Any] = {}
            all_safe = True
            for an in argnames:
                if an not in frame.f_locals:
                    continue
                ok, val = _to_json_safe(frame.f_locals[an])
                if not ok:
                    all_safe = False
                    break
                kw_safe[an] = val
            if not all_safe:
                return
            self._pending[id(frame)] = (rel, fname, kw_safe, time.perf_counter())
        elif event == "return":
            rec = self._pending.pop(id(frame), None)
            if rec is None:
                return
            rel, fname, kw_safe, t0 = rec
            key = (rel, fname)
            if key in self._seen_keys:
                return
            self._seen_keys.add(key)
            ok_r, ret_val = _to_json_safe(arg)
            self.frames.append(
                {
                    "path": rel,
                    "module": rel[:-3].replace("/", "."),
                    "function": fname,
                    "kwargs": kw_safe,
                    "return_type": type(arg).__name__,
                    "return_json_safe": ok_r,
                    "return_preview": ret_val if ok_r else repr(arg)[:140],
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
                }
            )

    def __enter__(self) -> "LiveCallFrameRecorder":
        self._prev_profiler = sys.getprofile()
        sys.setprofile(self._profiler)
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        sys.setprofile(self._prev_profiler)


def capture_live_call_frames(
    callable_fn: Callable[[], Any],
    *,
    root: pathlib.Path = ROOT,
    max_frames: int = 256,
) -> dict[str, Any]:
    """Run `callable_fn()` under `LiveCallFrameRecorder` and return captured replayable call frames."""
    t0 = time.perf_counter()
    with LiveCallFrameRecorder(root=root, max_frames=max_frames) as rec:
        out = callable_fn()
    return {
        "schema": SCHEMA,
        "captured_frames_count": len(rec.frames),
        "unique_modules_captured": len({f["path"] for f in rec.frames}),
        "frames": rec.frames,
        "target_return_type": type(out).__name__,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


def _extract_public_ast_functions(path: pathlib.Path) -> list[dict[str, Any]]:
    """Extract top-level public functions and their exact required/optional parameter names via stdlib `ast`."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            args = node.args
            pos_names = [a.arg for a in args.posonlyargs] + [a.arg for a in args.args]
            n_def = len(args.defaults)
            req_pos = pos_names[: max(0, len(pos_names) - n_def)]
            opt_pos = pos_names[max(0, len(pos_names) - n_def) :]
            req_kw = [
                a.arg for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is None
            ]
            opt_kw = [
                a.arg for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is not None
            ]
            out.append(
                {
                    "name": node.name,
                    "required_params": req_pos + req_kw,
                    "optional_params": opt_pos + opt_kw,
                    "zero_arg_callable": len(req_pos) == 0 and len(req_kw) == 0,
                }
            )
    return out


def audit_domain_callability(root: pathlib.Path = ROOT) -> dict[str, Any]:
    """Join the 849 promotion-ledger domain candidates with `MODULE_INVOCATION_EVIDENCE_V1` + live AST signatures.

    Measures the exact callable surface unlocked by Play B universal dispatch compared to
    the baseline `31/849` statically routed adapters, WITHOUT mutating the pinned historical ledger.
    """
    t0 = time.perf_counter()
    base = root.resolve()
    ledger = json.loads((base / LEDGER_REL).read_text(encoding="utf-8"))
    ev_path = base / EVIDENCE_REL
    ev_mods: dict[str, Any] = {}
    if ev_path.is_file():
        ev_mods = (json.loads(ev_path.read_text(encoding="utf-8")).get("modules") or {})

    rows = ledger.get("rows") or []
    baseline_routed = sum(1 for r in rows if r.get("category") == "ROUTED")

    tier_counts: Counter[str] = Counter()
    by_ledger_cat: dict[str, Counter[str]] = {}
    callable_index: dict[str, dict[str, Any]] = {}
    zero_arg_probe_targets: list[tuple[str, str]] = []

    for row in rows:
        rel = str(row.get("path") or "")
        lcat = str(row.get("category") or "UNKNOWN")
        by_ledger_cat.setdefault(lcat, Counter())
        fpath = base / rel
        if not fpath.is_file():
            tier_counts["MISSING_FILE"] += 1
            by_ledger_cat[lcat]["MISSING_FILE"] += 1
            continue

        ast_fns = _extract_public_ast_functions(fpath)
        ev_row = ev_mods.get(rel)
        ev_fns = (ev_row.get("functions") or {}) if isinstance(ev_row, dict) else {}
        tested_fns = sorted(k for k, v in ev_fns.items() if isinstance(v, dict) and v.get("tier") == "TEST_EVIDENCED")
        ev_all_fns = sorted(ev_fns)

        if lcat == "ROUTED":
            tier = "STATIC_ROUTED_RECEIPTED"
        elif tested_fns:
            tier = "PLAY_B_TEST_EVIDENCED"
        elif ev_all_fns:
            tier = "PLAY_B_EVIDENCE_READ_ONLY"
        elif ast_fns:
            tier = "PLAY_B_AST_SIGNATURE_CALLABLE"
        else:
            tier = "NO_PUBLIC_TOPLEVEL_FN"

        tier_counts[tier] += 1
        by_ledger_cat[lcat][tier] += 1

        if tier != "NO_PUBLIC_TOPLEVEL_FN":
            callable_index[rel] = {
                "path": rel,
                "module": rel[:-3].replace("/", "."),
                "ledger_category": lcat,
                "play_b_tier": tier,
                "sha256": _sha256_file(fpath),
                "test_evidenced_functions": tested_fns[:12],
                "public_functions": [f["name"] for f in ast_fns[:16]],
                "zero_arg_functions": [f["name"] for f in ast_fns if f["zero_arg_callable"]][:8],
            }
            if lcat == "SOURCE_ONLY":
                for f in ast_fns:
                    if f["zero_arg_callable"] and f["name"] not in ("main", "cli"):
                        zero_arg_probe_targets.append((rel, f["name"]))
                        break

    total_candidates = len(rows)
    callable_via_play_b = sum(
        tier_counts[t]
        for t in (
            "STATIC_ROUTED_RECEIPTED",
            "PLAY_B_TEST_EVIDENCED",
            "PLAY_B_EVIDENCE_READ_ONLY",
            "PLAY_B_AST_SIGNATURE_CALLABLE",
        )
    )
    source_only_unlocked = sum(
        by_ledger_cat.get("SOURCE_ONLY", Counter())[t]
        for t in ("PLAY_B_TEST_EVIDENCED", "PLAY_B_EVIDENCE_READ_ONLY", "PLAY_B_AST_SIGNATURE_CALLABLE")
    )
    return {
        "schema": SCHEMA,
        "candidates_total": total_candidates,
        "baseline_static_routed": baseline_routed,
        "baseline_callable_share": round(baseline_routed / max(1, total_candidates), 4),
        "play_b_callable_total": callable_via_play_b,
        "play_b_callable_share": round(callable_via_play_b / max(1, total_candidates), 4),
        "source_only_total": int((ledger.get("totals") or {}).get("SOURCE_ONLY") or 0),
        "source_only_unlocked": source_only_unlocked,
        "tier_counts": dict(tier_counts),
        "by_ledger_category": {k: dict(v) for k, v in sorted(by_ledger_cat.items())},
        "zero_arg_source_only_probe_candidates": len(zero_arg_probe_targets),
        "_callable_index": callable_index,
        "_zero_arg_probe_targets": zero_arg_probe_targets,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


def invoke_domain_module(
    rel_path: str,
    function_name: str,
    kwargs: Mapping[str, Any] | None = None,
    *,
    root: pathlib.Path = ROOT,
    timeout_s: float = 8.0,
) -> dict[str, Any]:
    """Safely invoke any repository module function in an isolated read-only child subprocess."""
    t0 = time.perf_counter()
    base = root.resolve()
    fpath = (base / rel_path).resolve()
    if base not in fpath.parents or not fpath.is_file() or fpath.suffix != ".py":
        return {
            "schema": SCHEMA,
            "invoked": False,
            "error": f"INVALID_REPO_MODULE_PATH:{rel_path}",
            "model_calls": PRODUCER_MODEL_CALLS,
        }
    mod_name = rel_path[:-3].replace("/", ".")
    kw_json = json.dumps(dict(kwargs or {}), sort_keys=True)
    sha = _sha256_file(fpath)
    try:
        cp = subprocess.run(
            [sys.executable, "-c", _READ_ONLY_RUNNER, str(base), mod_name, function_name, kw_json],
            capture_output=True,
            text=True,
            timeout=timeout_s,
            cwd=str(base),
        )
    except subprocess.TimeoutExpired:
        return {
            "schema": SCHEMA,
            "invoked": False,
            "path": rel_path,
            "function": function_name,
            "error": "TIMEOUT",
            "model_calls": PRODUCER_MODEL_CALLS,
        }

    marker = "\x00PLAY_B_RESULT\x00"
    if cp.returncode == 0 and marker in cp.stdout:
        parts = cp.stdout.split(marker)
        if len(parts) >= 2:
            payload = json.loads(parts[1])
            return {
                "schema": SCHEMA,
                "invoked": True,
                "path": rel_path,
                "module": mod_name,
                "function": function_name,
                "source_sha256": sha,
                "guard": "isolated_child_read_only_audit_hook",
                "return_type": payload.get("return_type"),
                "result": payload.get("result"),
                "call_frame": {
                    "path": rel_path,
                    "module": mod_name,
                    "function": function_name,
                    "kwargs": dict(kwargs or {}),
                    "return_type": payload.get("return_type"),
                },
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "model_calls": PRODUCER_MODEL_CALLS,
            }

    err = (cp.stderr or cp.stdout or "").strip().splitlines()
    return {
        "schema": SCHEMA,
        "invoked": False,
        "path": rel_path,
        "module": mod_name,
        "function": function_name,
        "source_sha256": sha,
        "error": (err[-1][:220] if err else f"EXIT_{cp.returncode}"),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


def run_live_source_only_invocation_sweep(
    *,
    root: pathlib.Path = ROOT,
    max_modules: int = 20,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    """Empirically execute real `SOURCE_ONLY` domain modules through `invoke_domain_module`."""
    t0 = time.perf_counter()
    audit = audit_domain_callability(root=root)
    targets: list[tuple[str, str]] = list(audit.get("_zero_arg_probe_targets") or [])[:max_modules]
    results: list[dict[str, Any]] = []
    ok_count = 0
    for rel, fn in targets:
        res = invoke_domain_module(rel, fn, {}, root=root, timeout_s=timeout_s)
        if res.get("invoked"):
            ok_count += 1
        results.append(
            {
                "path": rel,
                "function": fn,
                "invoked": bool(res.get("invoked")),
                "return_type": res.get("return_type"),
                "error": res.get("error", ""),
            }
        )
    return {
        "schema": SCHEMA,
        "baseline_static_routed": audit["baseline_static_routed"],
        "candidates_total": audit["candidates_total"],
        "play_b_callable_total": audit["play_b_callable_total"],
        "play_b_callable_share": audit["play_b_callable_share"],
        "source_only_unlocked": audit["source_only_unlocked"],
        "live_sweep_attempted": len(targets),
        "live_sweep_succeeded": ok_count,
        "live_sweep_samples": results,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "model_calls": PRODUCER_MODEL_CALLS,
    }


__all__ = [
    "SCHEMA",
    "LiveCallFrameRecorder",
    "capture_live_call_frames",
    "audit_domain_callability",
    "invoke_domain_module",
    "run_live_source_only_invocation_sweep",
]
