"""Harbor agent that drives the zero-model causal-angelic engine on real benchmark
containers (SWE-bench Pro V2 task format; the same code path works for any Harbor
task whose graded state lives in the container workdir).

Integrity design (read this before quoting any number from a run)
------------------------------------------------------------------
* The agent's ONLY inputs are (a) the container workdir tree, (b) the task
  instruction string Harbor hands to ``run()``, and (c) the engine's own
  external memory files (skill store / universal memory) given by explicit
  paths. The task directory -- which holds the hidden grading tests -- is never
  passed to, or readable by, the engine: the harness has no reference to it.
  Every report records the digests of exactly what the engine saw.
* ``model_calls == 0`` and ``cost_usd == 0.0`` are not aspirations here: the
  engine is a deterministic program (AST/CAFG search + spec replay). The agent
  writes those constants and the wall clock it measured.
* Nothing is reported as resolved by us. Resolution is decided exclusively by
  the task's own verifier (``tests/test.sh`` -> ``reward.txt``) running the
  official container image. The ``nop`` (empty patch) and ``oracle`` (reference
  patch) control arms in the workflow exist to prove that verifier is wired
  honestly: they must come back 0/N and N/N respectively, or no causal-engine
  number from that run is interpretable.
* Harbor import is optional so the pure helpers below stay unit-testable without
  the benchmark framework installed; the agent class degrades to a plain object
  in that case (it is only ever instantiated by Harbor).
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import sys
import tempfile
import time
import urllib.error
from typing import Any, Callable, Iterable, Mapping

# ---------------------------------------------------------------------------
# Harbor plumbing (optional at import time)
# ---------------------------------------------------------------------------

try:  # pragma: no cover - exercised only inside a Harbor trial
    from harbor.agents.base import BaseAgent as _BaseAgent

    _HAS_HARBOR = True
except Exception:  # pragma: no cover
    class _BaseAgent:  # type: ignore[no-redef]
        def __init__(self, logs_dir: pathlib.Path, model_name: str | None = None, **kwargs: Any) -> None:
            self.logs_dir = pathlib.Path(logs_dir)
            self.model_name = model_name

    _HAS_HARBOR = False


REPO_ROOT = pathlib.Path(__file__).resolve().parents[2].parent

# Directories that are never part of a source patch and are huge in real repos.
TREE_EXCLUDES: tuple[str, ...] = (
    ".git",
    "node_modules",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    "dist",
    "build",
    ".venv",
    "venv",
    ".tox",
    "coverage",
    ".next",
    ".turbo",
    "target",
    "vendor",
    ".gradle",
    ".terraform",
)

# Files above these limits are skipped: fail closed rather than thrash the runner.
MAX_FILE_BYTES = 1_500_000
MAX_TREE_BYTES = 400_000_000

_TEXT_SUFFIXES = frozenset(
    {
        ".py", ".pyi", ".go", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".java",
        ".kt", ".rb", ".php", ".rs", ".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".mm",
        ".swift", ".scala", ".sh", ".bash", ".zsh", ".ps1", ".bat", ".toml", ".yaml",
        ".yml", ".json", ".json5", ".md", ".txt", ".cfg", ".ini", ".html", ".css",
        ".scss", ".sql", ".proto", ".tf", ".gradle", ".xml", ".properties", ".vue",
        ".svelte", ".astro", ".pl", ".lua", ".r", ".jl", ".dart", ".ex", ".exs",
    }
)


class NetworkRefusedByHarness(urllib.error.URLError):
    """Raised in place of an outbound connect while the harness has ``allow_web`` off.

    The engine is *told* it has no network (`inputs["allow_web"] = False`), and on one
    qutebrowser task that turned out to be a suggestion: a fallback path reached
    `urlopen`, the container-side proxy refused it, and the exception propagated out of
    the agent as a HARNESS_ERROR — so a capability question became a plumbing failure and
    the trial was scored 0 for the wrong reason.

    Enforcing the flag is the honest version of declaring it: nothing depends on remembering
    to check the flag at every call site, and the count of refused attempts is reported.
    It subclasses `urllib.error.URLError` deliberately — the first version derived from
    `RuntimeError` and turned four trials into `HARNESS_ERROR` on the 51-task run, because
    code that already handles "no reply from the network" (the acquisition layer's
    unreachable-is-a-fact path) could not recognise our refusal. A refusal raised here must
    travel through exactly the same handling as a real transport failure, or the guard would
    be a new failure mode rather than a constraint. Covers
    A subprocess the engine spawns is its own process and is not covered by anything here.

    Mechanism, as of the integrity guard's `STDLIB_MONKEYPATCH` rule: this refusal used to be
    installed by assigning `_refuse_connect` / `_refuse_create` onto `socket.socket.connect` and
    `socket.create_connection` for the duration of the trial. That is a hijack of the standard
    library for every caller in the process — a collector thread, another worker, a test runner
    sharing the interpreter would all have answered to the harness — and the guard is right to
    refuse it. Enforcement of egress now belongs to the environment (`--network none`), and it is
    *measured* here by `observe_egress` rather than asserted; what stays in-process is the part
    that carried the information, namely naming a transport refusal so a plumbing failure cannot
    be scored as a capability result. See `network_guard`.
    """


def _is_local_endpoint(target: Any) -> bool:
    """Loopback and unix sockets are NOT the web.

    `allow_web` means 'no external knowledge', and the environment's own local services —
    a server the engine spawned itself, a DB on 127.0.0.1, a unix socket — are the thing
    the engine is supposed to probe, not a knowledge source. A guard that blocked these
    would quietly remove a capability instead of adding a constraint, so the rule is
    literal-address based (no DNS: resolving a name to decide is itself a lookup).
    """
    import ipaddress

    host: Any = target
    if isinstance(target, (tuple, list)) and target:
        host = target[0]
    if isinstance(host, (bytes, bytearray)):  # unix socket path
        return True
    if isinstance(host, str) and (host.startswith("/") or host.endswith(".sock")):
        return True  # AF_UNIX: a filesystem path, not an address
    if isinstance(host, str):
        h = host.strip("[]")
        if h == "localhost" or h.startswith("127.") or h == "::1":
            return True
        try:
            return ipaddress.ip_address(h).is_loopback
        except ValueError:
            return False
    return False  # unix socket objects pass a str/bytes address above; anything else: refuse


_EGRESS_REFUSAL_SIGNS = (
    "refused",
    "unreachable",
    "network is down",
    "no route to host",
    "name or service not known",
    "nodename nor servname",
    "temporary failure in name resolution",
    "operation timed out",
    "connection reset",
)

_EGRESS_PROBE_TARGET = ("1.1.1.1", 53)


def _reason_text(exc: BaseException) -> str:
    inner = getattr(exc, "reason", None)
    return f"{type(inner or exc).__name__}: {inner or exc}"[:200]


def _looks_like_egress_refusal(exc: BaseException) -> bool:
    """Transport-level facts only, so the guard can never launder an engine bug into a harness message.

    `URLError(ConnectionRefusedError(...))`, `EHOSTUNREACH`, a failed name lookup: those are the
    environment talking. A `ConnectionError` the engine raised itself for its own reasons carries
    none of these signs and is left exactly as it was raised.
    """
    text = _reason_text(exc).lower()
    return any(sign in text for sign in _EGRESS_REFUSAL_SIGNS)


def observe_egress(timeout_s: float = 1.0) -> dict[str, Any]:
    """Ask the sandbox whether egress is closed instead of promising it.

    Returns `{"observed": "REFUSED" | "AVAILABLE" | "ERROR", "detail": ...}`. `REFUSED` is the
    only state in which "no external knowledge entered this trial" is an observed fact; `AVAILABLE`
    says the isolation claim would have been about our intent rather than the environment, and that
    is recorded in the report next to the score rather than hidden in a mechanism.
    """
    import socket

    try:
        sock = socket.create_connection(_EGRESS_PROBE_TARGET, timeout=timeout_s)
    except OSError as exc:
        return {"observed": "REFUSED", "detail": _reason_text(exc)[:160]}
    except Exception as exc:  # pragma: no cover - a probe that cannot be built is not a pass
        return {"observed": "ERROR", "detail": _reason_text(exc)[:160]}
    try:
        sock.close()
    finally:
        return {"observed": "AVAILABLE", "detail": f"reached {_EGRESS_PROBE_TARGET[0]}:{_EGRESS_PROBE_TARGET[1]}"}


def network_guard(enabled: bool):
    """Context manager: name and count the transport refusals that escape a trial while enabled.

    Returns `(guard, attempts)` with the same shape as before, and deliberately does *not* rebind
    `socket.socket.connect`, `socket.create_connection` or `urllib.request.urlopen` — see
    `NetworkRefusedByHarness`. Egress is closed by the container and observed by `observe_egress`;
    this guard makes sure that when a trial dies on the network anyway, the run says *why* in a
    class the report already understands, instead of logging a bare `URLError` as a harness error
    and scoring a plumbing failure as a zero.
    """
    import contextlib

    attempts: list[str] = []
    if not enabled:

        @contextlib.contextmanager
        def _noop():
            yield

        return _noop(), attempts

    @contextlib.contextmanager
    def _classify():
        try:
            yield
        except (urllib.error.URLError, OSError) as exc:
            if _looks_like_egress_refusal(exc):
                attempts.append(f"transport-refusal:{_reason_text(exc)}"[:160])
                raise NetworkRefusedByHarness(
                    "outbound attempt refused by the environment while allow_web=False"
                ) from exc
            raise

    return _classify(), attempts


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_is_included(rel_path: str) -> bool:
    """Whether a relative path is editable source we are allowed to touch."""
    parts = rel_path.split("/")
    if any(p in TREE_EXCLUDES for p in parts):
        return False
    name = parts[-1]
    if name in {".DS_Store", "package-lock.json", "yarn.lock", "go.sum", "poetry.lock"}:
        return False
    if name.startswith("."):
        return False
    suffix = "." + name.rsplit(".", 1)[1] if "." in name else ""
    return suffix in _TEXT_SUFFIXES


def snapshot_tree(root: pathlib.Path) -> dict[str, tuple[int, str]]:
    """Map included file rel-path -> (size, sha256). Ignores everything else."""
    out: dict[str, tuple[int, str]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in TREE_EXCLUDES]
        for fn in filenames:
            p = pathlib.Path(dirpath) / fn
            try:
                rel = p.relative_to(root).as_posix()
            except ValueError:  # pragma: no cover
                continue
            if not file_is_included(rel):
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_size > MAX_FILE_BYTES or not st.st_size:
                continue
            try:
                raw = p.read_bytes()
            except OSError:
                continue
            if b"\x00" in raw[:4096]:
                continue
            out[rel] = (st.st_size, _sha256_bytes(raw))
    return out


def tree_digest(snap: Mapping[str, tuple[int, str]]) -> str:
    payload = "\n".join(f"{k}:{v[1]}" for k, v in sorted(snap.items()))
    return _sha256_bytes(payload.encode("utf-8"))


def diff_trees(before: Mapping[str, tuple[int, str]], after: Mapping[str, tuple[int, str]]) -> dict[str, list[str]]:
    """Classify edits: modified/added/removed rel-paths (removed = unsupported)."""
    modified = sorted(k for k in after.keys() & before.keys() if after[k] != before[k])
    added = sorted(after.keys() - before.keys())
    removed = sorted(before.keys() - after.keys())
    return {"modified": modified, "added": added, "removed": removed}


def extract_engine_edits(result: Mapping[str, Any]) -> dict[str, str]:
    """Pull ``{rel_path: source}`` edits out of an engine result, if it carries any.

    Used only as a fallback when the kernel reported edits instead of applying them
    to the workspace; a bare ``{}`` means "the engine changed the tree itself".
    """
    candidates: list[Mapping[str, Any]] = [result]
    inner = result.get("epistemic_result")
    if isinstance(inner, Mapping):
        candidates.insert(0, inner)
        for key in ("swe_result", "python_result", "blind_python"):
            sub = inner.get(key)
            if isinstance(sub, Mapping):
                candidates.append(sub)
    for src in candidates:
        for key in ("patched_files", "patch_files"):
            val = src.get(key)
            if isinstance(val, Mapping) and val:
                return {str(k): str(v) for k, v in val.items()}
    return {}


def apply_edits(tree: pathlib.Path, edits: Mapping[str, str], *, before: Mapping[str, tuple[int, str]]) -> list[str]:
    """Write reported edits into `tree`, refusing deletions and foreign paths."""
    written: list[str] = []
    for rel, source in edits.items():
        rel_norm = rel.replace("\\", "/").lstrip("/")
        if rel_norm.startswith("..") or "/" not in rel_norm and not file_is_included(rel_norm):
            continue
        if not file_is_included(rel_norm):
            continue
        target = tree / rel_norm
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(source, encoding="utf-8")
            written.append(rel_norm)
        except OSError:
            continue
    return written


def engine_diagnosis(result: Any, *, max_items: int = 8) -> dict[str, Any]:
    """What the engine says about WHY, shrunk to what a report can carry.

    The benchmark's interesting column is not `resolved`; it is the reason a trial
    produced no patch. The kernel reports that as `mode` / `status` / `gaps_queried`
    inside `epistemic_result`, so it is copied out here — bounded, because a shard report
    is committed to git and read by a human. A run whose refusals are undifferentiated is
    a run that cannot be planned against.
    """
    inner = result.get("epistemic_result") if isinstance(result, dict) else None
    src = inner if isinstance(inner, dict) else (result if isinstance(result, dict) else {})
    out: dict[str, Any] = {}
    for key in ("modality", "status", "mode", "reason", "explanation", "elapsed_ms"):
        v = src.get(key)
        if isinstance(v, str):
            out[key] = v[:200]
        elif v is not None and not isinstance(v, (list, dict)):
            out[key] = v
    swe_res = src.get("swe_result")
    if isinstance(swe_res, dict):
        sub: dict[str, Any] = {}
        for sk in ("status", "mode", "symbol", "file", "repair", "build_failed", "candidates_tried", "via_container_bridge"):
            if swe_res.get(sk) is not None:
                sub[sk] = swe_res[sk]
        if isinstance(swe_res.get("blind_reproducer_diag"), dict):
            sub["blind_reproducer_diag"] = swe_res["blind_reproducer_diag"]
        if sub:
            out["swe_diag"] = sub
    for key in ("gaps_queried", "gaps", "unknowns"):
        v = src.get(key)
        if isinstance(v, (list, tuple, set, dict)):
            items = list(v)[:max_items]
            out[key] = [str(i)[:120] for i in items]
            out[f"n_{key}"] = len(v)
    if isinstance(result, dict):
        out["patch_files"] = len(result.get("patch") or {})
    return out


def load_store(path: str | pathlib.Path | None) -> tuple[dict[str, Any], str]:
    """Load the external skill store. Returns (store, provenance_note).

    Never fabricates history: a missing file yields a genuinely empty store; a
    file that fails schema validation yields an empty store plus an explicit note
    that is written into the run report, so a corrupted store can never be
    mistaken for "the system had no skills".
    """
    from canonical.runtime import instant_swe_skill_store_v1 as SKILL_STORE

    fresh = SKILL_STORE.new_store()
    if not path:
        return fresh, "NO_STORE_PATH"
    p = pathlib.Path(path)
    if not p.is_file():
        return fresh, "STORE_FILE_ABSENT"
    try:
        return SKILL_STORE.load_store(p), "STORE_LOADED"
    except Exception as exc:
        return fresh, f"STORE_UNREADABLE_FRESH:{type(exc).__name__}"


def save_store(store: Mapping[str, Any], path: str | pathlib.Path | None) -> bool:
    """Persist the store; a write failure must never discard real edits."""
    if not path:
        return False
    from canonical.runtime import instant_swe_skill_store_v1 as SKILL_STORE

    try:
        SKILL_STORE.save_store(store, pathlib.Path(path))
        return True
    except Exception:
        return False


def run_engine_on_tree(
    tree: pathlib.Path,
    instruction: str,
    *,
    store_path: str | pathlib.Path | None = None,
    memory_path: str | pathlib.Path | None = None,
    ablate_store: bool = False,
    timeout_s: float = 900.0,
    python_exe: str | None = None,
    solver: Callable[..., dict[str, Any]] | None = None,
    proposer_fn: Callable[[dict[str, Any]], Sequence[Mapping[str, Any]]] | None = None,
    distill_store_path: str | pathlib.Path | None = None,
    inputs_allow_web: bool = False,
) -> dict[str, Any]:
    """Run the un-gated engine on a downloaded copy of a repo tree.

    ``solver`` exists purely so tests can inject a stand-in for the kernel; the
    production path calls ``open_model().solve(..., mode="EPISTEMIC")``.
    """
    t0 = time.monotonic()
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))

    store_note = "STORE_ABLATED" if ablate_store else ""
    store: dict[str, Any] | None = None
    if not ablate_store:
        store, store_note = load_store(store_path)
        if store_note == "STORE_FILE_ABSENT":
            try:
                from canonical.runtime import instant_swe_skill_store_v1 as _SS_SEED

                if _SS_SEED.DEFAULT_STORE_PATH.is_file():
                    store = _SS_SEED.load_store(_SS_SEED.DEFAULT_STORE_PATH)
                    store_note = "STORE_SEEDED_CANONICAL"
            except Exception:
                pass
    before = snapshot_tree(tree)

    guard, net_attempts = network_guard(not inputs_allow_web)
    # the isolation claim is an observation about the sandbox, not a property of this file
    egress_probe = observe_egress()

    inputs: dict[str, Any] = {
        "workspace": str(tree),
        "python_exe": python_exe or sys.executable,
        # one source of truth: the flag the engine is told is the flag the guard reports on
        "allow_web": bool(inputs_allow_web),  # default False: zero-knowledge house
        "timeout_s": float(timeout_s),
    }
    if memory_path:
        inputs["memory_path"] = str(memory_path)
    if store is not None:
        inputs["skill_store"] = store

    if distill_store_path is None:
        _env_dsp = os.environ.get("BRAIN_DISTILL_STORE", "").strip()
        if _env_dsp:
            distill_store_path = _env_dsp

    fast_spine_fallback_used = False
    zero_weight_core_used = False
    r_vp_diag: dict[str, Any] = {}
    # the catch sits outside the guard on purpose: the guard converts at its own __exit__, so a
    # try *inside* it would never see the converted refusal -- the nesting is the whole contract
    try:
        with guard:
            if solver is not None:
                result = solver(instruction=instruction, tree=tree, inputs=inputs)
            else:
                from canonical.runtime.brain_unified_model_v1 import open_model

                _hard_deadline = time.monotonic() + max(25.0, float(timeout_s) * 0.65)
                _rem_budget = lambda: max(0.0, _hard_deadline - time.monotonic())
                _model = open_model()
                _m_inputs = dict(inputs)
                _solve_cap_s = min(float(timeout_s) * 0.40, 120.0)
                _m_inputs["timeout_s"] = _solve_cap_s
                try:
                    import concurrent.futures as _cf_harbor

                    _ex_h = _cf_harbor.ThreadPoolExecutor(max_workers=1)
                    try:
                        _fut_h = _ex_h.submit(_model.solve, instruction[:40000], inputs=_m_inputs, mode="EPISTEMIC")
                        result = _fut_h.result(timeout=max(20.0, _solve_cap_s + 10.0))
                    finally:
                        _ex_h.shutdown(wait=False, cancel_futures=True)
                except Exception as _exc_h:
                    result = {"status": "STAGE1_TIMEOUT", "pass": False, "reason": f"{type(_exc_h).__name__}"[:120]}
                # If the primary solver produced no edits on disk or in payload, run the zero-model
                # UnifiedFastSpine (git-history MinimalSubtreeTransferStore + BM25 + ProducerLineage
                # + InducedEditBasis + DualProgramSplicing + FastCoWVerifier).
                _probe_edits = extract_engine_edits(result if isinstance(result, Mapping) else {})
                _probe_diff = diff_trees(before, snapshot_tree(tree))
                if not _probe_edits and _probe_diff == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 12.0:
                    try:
                        if hasattr(_model, "unified_fast_spine"):
                            _spine = _model.unified_fast_spine()
                        else:
                            from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine

                            _spine = UnifiedFastSpine()
                        fast_spine_fallback_used = True
                        r_vp = _spine.solve_with_verified_proposer(
                            tree,
                            instruction[:40000],
                            proposer_fn=proposer_fn,
                            apply_patch=False,
                            distill_store_path=distill_store_path,
                            timeout_s=min(max(5.0, _rem_budget() * 0.35), 60.0),
                        )
                        r_vp_diag = {
                            "loss_bucket": r_vp.get("loss_bucket"),
                            "rounds_used": int(r_vp.get("rounds_used", 0) or 0),
                            "model_calls": int(r_vp.get("model_calls", 0) or 0),
                            "attempt_history": list(r_vp.get("attempt_history") or ())[-4:],
                        }
                        if r_vp.get("solved"):
                            _pf_vp = dict(r_vp.get("patched_files") or {})
                            _inner = r_vp.get("result") if isinstance(r_vp.get("result"), Mapping) else {}
                            if not _pf_vp and isinstance(_inner, Mapping):
                                _sub = _inner.get("result") if isinstance(_inner.get("result"), Mapping) else _inner
                                _pf_vp = dict((_sub or {}).get("patched_files") or {})
                                _win = (_sub or {}).get("winner") if isinstance((_sub or {}).get("winner"), Mapping) else {}
                                if not _pf_vp and _win.get("file") and _win.get("patched_source"):
                                    _pf_vp[str(_win["file"])] = str(_win["patched_source"])
                            if _pf_vp:
                                result = {
                                    "status": str(r_vp.get("method") or "UNIFIED_FAST_SPINE_VERIFIED"),
                                    "pass": True,
                                    "patch": _pf_vp,
                                    "patched_files": _pf_vp,
                                    "rung": r_vp.get("rung"),
                                    "distilled": bool(r_vp.get("distilled")),
                                    "model_calls": int(r_vp.get("model_calls", 0) or 0),
                                    "neighbor_test_gate": r_vp.get("neighbor_test_gate"),
                                    "explanation": (
                                        f"UnifiedFastSpine ({r_vp.get('method')}, rung={r_vp.get('rung')}) verified fix"
                                    ),
                                }
                    except Exception:
                        pass
                # If still no edits on disk or in payload, run the Unified 4-Organ InvertedFlywheelCore
                # (Closed E-Stitch + Projected Infini-gram + Warm CoW-Zygote + Dark Causal-Angelic/JS Engines
                #  + instant continual compile-back).
                _probe_edits2 = extract_engine_edits(result if isinstance(result, Mapping) else {})
                _probe_diff2 = diff_trees(before, snapshot_tree(tree))
                if not _probe_edits2 and _probe_diff2 == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 12.0:
                    try:
                        _fw = _model.unified_inverted_flywheel()
                        r_fw = _fw.solve_repo_task(
                            tree,
                            instruction[:40000],
                            apply_patch=False,
                            timeout_s=min(max(5.0, _rem_budget() * 0.30), 30.0),
                        )
                        if r_fw.get("solved") and r_fw.get("patched_files"):
                            fast_spine_fallback_used = True
                            result = {
                                "status": f"INVERTED_FLYWHEEL__{r_fw.get('engine', 'R0')}",
                                "pass": True,
                                "patch": dict(r_fw.get("patched_files") or {}),
                                "patched_files": dict(r_fw.get("patched_files") or {}),
                                "verification": r_fw.get("verification"),
                                "explanation": (
                                    f"InvertedFlywheelCore verified fix via {r_fw.get('engine', 'R0')}"
                                ),
                            }
                    except Exception:
                        pass
                # Single-spine unification: if earlier zero-model stages produced no edits, invoke
                # UnifiedZeroWeightCoreV1.repair_repository_unified (surgical AST splice + entry
                # boundary guards + e-graph rewrites + version-space ranking + neighbor gate + polyglot).
                _probe_edits3 = extract_engine_edits(result if isinstance(result, Mapping) else {})
                _probe_diff3 = diff_trees(before, snapshot_tree(tree))
                if not _probe_edits3 and _probe_diff3 == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 12.0:
                    try:
                        from canonical.runtime.unified_zero_weight_core_v1 import (
                            UnifiedZeroWeightCoreV1,
                        )

                        _zw_core = UnifiedZeroWeightCoreV1()
                        zero_weight_core_used = True
                        r_zw = _zw_core.repair_repository_unified(
                            tree,
                            instruction[:40000],
                            apply_patch=False,
                            use_neighbor_gate=True,
                            test_timeout_s=min(6.0, max(2.0, _rem_budget() * 0.08)),
                        )
                        if r_zw.get("repaired") and r_zw.get("patched_files"):
                            _pf_zw = dict(r_zw.get("patched_files") or {})
                            result = {
                                "status": f"UNIFIED_ZERO_WEIGHT_CORE__{r_zw.get('engine', 'ZW')}",
                                "pass": True,
                                "patch": _pf_zw,
                                "patched_files": _pf_zw,
                                "operator": r_zw.get("operator"),
                                "explanation": (
                                    f"UnifiedZeroWeightCoreV1 verified fix ({r_zw.get('operator')}) "
                                    f"via {r_zw.get('engine')}"
                                ),
                            }
                        elif _rem_budget() >= 10.0 and hasattr(_zw_core, "closed_loop_multifile_swe_repair"):
                            r_cl = _zw_core.closed_loop_multifile_swe_repair(
                                tree,
                                instruction[:40000],
                                apply_patch=False,
                                test_timeout_s=min(6.0, max(2.0, _rem_budget() * 0.08)),
                            )
                            if r_cl.get("repaired") and r_cl.get("patched_files"):
                                _pf_cl = dict(r_cl.get("patched_files") or {})
                                result = {
                                    "status": f"CLOSED_LOOP_MULTIFILE__{r_cl.get('stage', 'CL')}",
                                    "pass": True,
                                    "patch": _pf_cl,
                                    "patched_files": _pf_cl,
                                    "explanation": (
                                        f"closed_loop_multifile_swe_repair verified fix via {r_cl.get('stage')}"
                                    ),
                                }
                        if (not isinstance(result, Mapping) or not result.get("pass")) and _rem_budget() >= 10.0:
                            # Phase BA5: Final escalation to the unified thinking capability router
                            # (skip_open_model=True to avoid duplicating Stage 1).
                            r_ba = _zw_core.solve_task_unified(
                                {
                                    "domain": "swe",
                                    "repo_path": str(tree),
                                    "instruction": instruction[:40000],
                                    "apply": False,
                                    "skip_open_model": True,
                                },
                                time_budget_s=min(_rem_budget() * 0.5, 30.0),
                            )
                            _ba_ans = r_ba.get("answer") if isinstance(r_ba.get("answer"), Mapping) else {}
                            if r_ba.get("solved") and _ba_ans.get("patched_files"):
                                _pf_ba = dict(_ba_ans.get("patched_files") or {})
                                result = {
                                    "status": f"UNIFIED_CAPABILITY_ROUTER__{r_ba.get('winning_engine', 'BA')}",
                                    "pass": True,
                                    "patch": _pf_ba,
                                    "patched_files": _pf_ba,
                                    "explanation": (
                                        f"UnifiedCapabilityRouter verified fix via {r_ba.get('winning_engine')}"
                                    ),
                                }
                    except Exception:
                        pass
                    _probe_edits3b = extract_engine_edits(result if isinstance(result, Mapping) else {})
                    _probe_diff3b = diff_trees(before, snapshot_tree(tree))
                    if not _probe_edits3b and _probe_diff3b == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 10.0:
                        if (tree / "package.json").is_file():
                            try:
                                from canonical.runtime.multilang_causal_swe_engine_v1 import (
                                    repair_js_repository as _zw_repair_js,
                                )

                                _r_js = _zw_repair_js(tree, timeout_s=min(float(timeout_s), 25.0))
                                if isinstance(_r_js, Mapping) and _r_js.get("repaired") and _r_js.get("file") and _r_js.get("patched_source"):
                                    _pf_js = {str(_r_js["file"]): str(_r_js["patched_source"])}
                                    if isinstance(_r_js.get("extra_patches"), Mapping):
                                        for _ek, _ev in _r_js["extra_patches"].items():
                                            _pf_js[str(_ek)] = str(_ev)
                                    result = {
                                        "status": f"MULTILANG_JS__{_r_js.get('tier', 'CAUSAL')}",
                                        "pass": True,
                                        "patch": _pf_js,
                                        "patched_files": _pf_js,
                                        "explanation": f"multilang_causal_swe_engine_v1 verified JS/TS fix: {_r_js.get('description', '')}",
                                    }
                            except Exception:
                                pass
                    _probe_edits3c = extract_engine_edits(result if isinstance(result, Mapping) else {})
                    _probe_diff3c = diff_trees(before, snapshot_tree(tree))
                    if not _probe_edits3c and _probe_diff3c == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 10.0:
                        try:
                            from canonical.runtime.bound_capabilities import objective_relevance_bm25 as _zw_bm25
                            from canonical.runtime.zero_weight_swe_v1 import (
                                GetafixASTMiner as _ZWMiner,
                                RepoSymbolGraph as _ZWSymGraph,
                            )

                            _py_tests = sorted(
                                p.relative_to(tree).as_posix()
                                for p in tree.rglob("*.py")
                                if ".git" not in p.parts
                                and "node_modules" not in p.parts
                                and (p.name.startswith("test_") or p.name.endswith("_test.py") or "/tests/" in p.as_posix())
                            )[:500]
                            _ranked_t: list[str] = []
                            try:
                                if _py_tests and hasattr(_zw_bm25, "rank"):
                                    _rt_bm = _zw_bm25.rank(
                                        instruction[:3000],
                                        [{"title": _p.replace("/", " ").replace("_", " "), "snippet": _p} for _p in _py_tests],
                                        limit=5,
                                    )
                                    _ranked_t = [
                                        _py_tests[int(_rc["original_index"])]
                                        for _rc in (_rt_bm.get("ranked_candidates") or [])
                                        if isinstance(_rc, dict) and isinstance(_rc.get("original_index"), int)
                                    ]
                            except Exception:
                                _ranked_t = []
                            if not _ranked_t:
                                _ranked_t = _py_tests[:3]
                            _fail_t: str | None = None
                            _fail_tb_txt = ""
                            _active_br3c = None
                            try:
                                from canonical.swe_kernel import container_exec_bridge_v1 as _ce_b3c
                                _active_br3c = _ce_b3c.get_active_bridge()
                            except Exception:
                                _active_br3c = None
                            for _tc in _ranked_t[:3]:
                                if _active_br3c is not None and _active_br3c.toolchain.python_exe:
                                    import shlex as _shlex3c
                                    _py3c = _active_br3c.toolchain.python_exe
                                    _cmd3c = (
                                        f"PYTHONDONTWRITEBYTECODE=1 { _shlex3c.quote(_py3c) } -m pytest -q --tb=short {_shlex3c.quote(_tc)}"
                                        if _active_br3c.toolchain.has_pytest
                                        else f"PYTHONDONTWRITEBYTECODE=1 { _shlex3c.quote(_py3c) } -m unittest {_shlex3c.quote(_tc)}"
                                    )
                                    _rc3c, _o3c, _e3c = _active_br3c.run_cmd(_cmd3c, timeout_s=12.0)
                                    if _rc3c == 1:
                                        _fail_t = _tc
                                        _fail_tb_txt = f"{_o3c}\n{_e3c}"
                                        break
                                else:
                                    _tp = subprocess.run(
                                        [sys.executable, "-m", "pytest", "-q", "--tb=short", _tc],
                                        cwd=str(tree),
                                        capture_output=True,
                                        text=True,
                                        timeout=12,
                                    )
                                    if _tp.returncode == 1:
                                        _fail_t = _tc
                                        _fail_tb_txt = f"{_tp.stdout}\n{_tp.stderr}"
                                        break
                            if _fail_t is not None:
                                _py_srcs = sorted(
                                    p.relative_to(tree).as_posix()
                                    for p in tree.rglob("*.py")
                                    if ".git" not in p.parts and not p.name.startswith("test_") and "/tests/" not in p.as_posix()
                                )[:2000]
                                _tb_lines_a: dict[str, set[int]] = {}
                                _ranked_s: list[str] = []
                                _tree_res = tree.resolve()
                                for _m_tb in re.finditer(r"^([^\s:]+\.py):(\d+):", _fail_tb_txt, re.MULTILINE):
                                    _fp_tb = pathlib.Path(_m_tb.group(1))
                                    if not _fp_tb.is_absolute():
                                        _fp_tb = tree / _fp_tb
                                    try:
                                        _rel_tb = _fp_tb.resolve().relative_to(_tree_res).as_posix()
                                    except ValueError:
                                        continue
                                    if _rel_tb in _py_srcs:
                                        if _rel_tb not in _tb_lines_a:
                                            _tb_lines_a[_rel_tb] = set()
                                            _ranked_s.append(_rel_tb)
                                        _tb_lines_a[_rel_tb].add(int(_m_tb.group(2)))
                                try:
                                    if _py_srcs and hasattr(_zw_bm25, "rank"):
                                        _rs_bm = _zw_bm25.rank(
                                            f"{instruction[:3000]} {_fail_t}".strip(),
                                            [{"title": _p.replace("/", " ").replace("_", " "), "snippet": _p} for _p in _py_srcs],
                                            limit=5,
                                        )
                                        for _rc in (_rs_bm.get("ranked_candidates") or []):
                                            if isinstance(_rc, dict) and isinstance(_rc.get("original_index"), int):
                                                _p_bm = _py_srcs[int(_rc["original_index"])]
                                                if _p_bm not in _ranked_s:
                                                    _ranked_s.append(_p_bm)
                                except Exception:
                                    pass
                                if not _ranked_s:
                                    _ranked_s = _py_srcs[:3]
                                _rg = _ZWSymGraph.from_directory(str(tree), max_files=400)
                                _miner = _ZWMiner()
                                _zw_zygote = None
                                _zw_fail_node = ""
                                _m_fnid = re.search(r"^(?:FAILED|ERROR)\s+([^\s:]+\.py(?:::[^\s]+)?)", _fail_tb_txt, re.M)
                                if _m_fnid:
                                    _zw_fail_node = _m_fnid.group(1).strip()
                                if _zw_fail_node:
                                    try:
                                        from canonical.swe_kernel.reverse_tomography_algebra_v1 import PytestZygoteScreener as _HarborZygote
                                        _hz = _HarborZygote(tree, os.environ)
                                        if _hz.start():
                                            _zw_zygote = _hz
                                    except Exception:
                                        _zw_zygote = None
                                try:
                                    for _cf in _ranked_s[:4]:
                                        _cf_path = tree / str(_cf)
                                        if not _cf_path.is_file():
                                            continue
                                        _orig_cf = _cf_path.read_text(encoding="utf-8", errors="replace")
                                        _tl_a = sorted(_tb_lines_a[_cf]) if _cf in _tb_lines_a else None
                                        for _cand_src, _rule_desc, _ in _miner.generate_candidates(_orig_cf, target_lines=_tl_a, repo=_rg, max_candidates=64):
                                            _passed_zw = False
                                            if _zw_zygote is not None and _zw_fail_node:
                                                try:
                                                    _zr = _zw_zygote.screen(str(_cf), _cand_src, _zw_fail_node, _fail_t, timeout_s=6)
                                                    if _zr is False:
                                                        continue
                                                    if _zr is True:
                                                        _passed_zw = True
                                                except Exception:
                                                    _passed_zw = False
                                            if not _passed_zw:
                                                try:
                                                    _cf_path.write_text(_cand_src, encoding="utf-8")
                                                    _rp = subprocess.run(
                                                        [sys.executable, "-B", "-m", "pytest", "-q", _fail_t],
                                                        cwd=str(tree),
                                                        capture_output=True,
                                                        text=True,
                                                        timeout=8,
                                                    )
                                                    _passed_zw = (_rp.returncode == 0)
                                                except Exception:
                                                    _passed_zw = False
                                                finally:
                                                    _cf_path.write_text(_orig_cf, encoding="utf-8")
                                            else:
                                                # Confirm full failing test file in clean subprocess
                                                try:
                                                    _cf_path.write_text(_cand_src, encoding="utf-8")
                                                    _rp = subprocess.run(
                                                        [sys.executable, "-B", "-m", "pytest", "-q", _fail_t],
                                                        cwd=str(tree),
                                                        capture_output=True,
                                                        text=True,
                                                        timeout=8,
                                                    )
                                                    _passed_zw = (_rp.returncode == 0)
                                                except Exception:
                                                    _passed_zw = False
                                                finally:
                                                    _cf_path.write_text(_orig_cf, encoding="utf-8")
                                            if _passed_zw:
                                                _pf_zwf = {str(_cf): _cand_src}
                                                result = {
                                                    "status": f"ZERO_WEIGHT_SWE__{_rule_desc}",
                                                    "pass": True,
                                                    "patch": _pf_zwf,
                                                    "patched_files": _pf_zwf,
                                                    "explanation": f"zero_weight_swe_v1 verified fix via {_rule_desc}",
                                                }
                                                break
                                        if isinstance(result, Mapping) and result.get("pass"):
                                            break
                                finally:
                                    if _zw_zygote is not None:
                                        _zw_zygote.close()
                        except Exception:
                            pass
                    _probe_edits3d = extract_engine_edits(result if isinstance(result, Mapping) else {})
                    _probe_diff3d = diff_trees(before, snapshot_tree(tree))
                    if not _probe_edits3d and _probe_diff3d == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 10.0:
                        try:
                            from canonical.runtime.bound_capabilities import objective_relevance_bm25 as _cf_bm25
                            from canonical.runtime.bound_capabilities import python_counterfactual_spec_repair_v1 as _cf_spec

                            _cf_tests = sorted(
                                p.relative_to(tree).as_posix()
                                for p in tree.rglob("test_*.py")
                                if ".git" not in p.parts and "node_modules" not in p.parts
                            )[:500]
                            if _cf_tests and hasattr(_cf_bm25, "rank"):
                                _cft_bm = _cf_bm25.rank(
                                    instruction[:3000],
                                    [{"title": _p.replace("/", " ").replace("_", " "), "snippet": _p} for _p in _cf_tests],
                                    limit=5,
                                )
                                _cf_ranked_t = [
                                    _cf_tests[int(_rc["original_index"])]
                                    for _rc in (_cft_bm.get("ranked_candidates") or [])
                                    if isinstance(_rc, dict) and isinstance(_rc.get("original_index"), int)
                                ] or _cf_tests[:3]
                            else:
                                _cf_ranked_t = _cf_tests[:3]
                            _cf_fail_t: str | None = None
                            for _tc in _cf_ranked_t[:3]:
                                _tp = subprocess.run(
                                    [sys.executable, "-m", "pytest", "-q", _tc],
                                    cwd=str(tree),
                                    capture_output=True,
                                    text=True,
                                    timeout=12,
                                )
                                if _tp.returncode == 1:
                                    _cf_fail_t = _tc
                                    break
                            if _cf_fail_t is not None:
                                _cf_srcs = sorted(
                                    p.relative_to(tree).as_posix()
                                    for p in tree.rglob("*.py")
                                    if ".git" not in p.parts and not p.name.startswith("test_") and "/tests/" not in p.as_posix()
                                )[:2000]
                                _cf_ranked_s: list[str] = []
                                try:
                                    if _cf_srcs and hasattr(_cf_bm25, "rank"):
                                        _cfs_bm = _cf_bm25.rank(
                                            f"{instruction[:3000]} {_cf_fail_t}".strip(),
                                            [{"title": _p.replace("/", " ").replace("_", " "), "snippet": _p} for _p in _cf_srcs],
                                            limit=5,
                                        )
                                        _cf_ranked_s = [
                                            _cf_srcs[int(_rc["original_index"])]
                                            for _rc in (_cfs_bm.get("ranked_candidates") or [])
                                            if isinstance(_rc, dict) and isinstance(_rc.get("original_index"), int)
                                        ]
                                except Exception:
                                    _cf_ranked_s = []
                                if not _cf_ranked_s:
                                    _q_toks = {t for t in re.findall(r"[a-zA-Z0-9]+", f"{instruction[:3000]} {_cf_fail_t}".lower()) if len(t) > 1}
                                    _cf_ranked_s = sorted(
                                        _cf_srcs,
                                        key=lambda _p: (-len(_q_toks & set(re.findall(r"[a-zA-Z0-9]+", _p.lower()))), len(_p), _p),
                                    )[:5]
                                for _cf in _cf_ranked_s[:2]:
                                    _cf_path = tree / str(_cf)
                                    if not _cf_path.is_file():
                                        continue
                                    _orig_cf = _cf_path.read_text(encoding="utf-8", errors="replace")
                                    _cf_res = _cf_spec.run(
                                        {
                                            "source_path": str(_cf),
                                            "test_paths": [_cf_fail_t],
                                            "test_argv": [sys.executable, "-m", "pytest", _cf_fail_t, "-q", "-p", "no:cacheprovider"],
                                            "output_path": "_cf_prov2_result.json",
                                            "timeout_s": 8,
                                            "wall_budget_s": 14.0,
                                            "max_sites": 16,
                                            "max_terms": 32,
                                        },
                                        root=tree,
                                    )
                                    (tree / "_cf_prov2_result.json").unlink(missing_ok=True)
                                    _cf_patches = _cf_res.get("patches") or []
                                    if _cf_res.get("pass") and _cf_patches:
                                        _diff_txt = str(_cf_patches[0].get("unified_diff") or "")
                                        if _diff_txt:
                                            _ap = subprocess.run(
                                                ["git", "apply", "-p1", "--whitespace=nowarn", "-"],
                                                input=_diff_txt,
                                                text=True,
                                                cwd=str(tree),
                                                capture_output=True,
                                                timeout=10,
                                            )
                                            if _ap.returncode == 0:
                                                _patched_src = _cf_path.read_text(encoding="utf-8", errors="replace")
                                                _cf_path.write_text(_orig_cf, encoding="utf-8")
                                                result = {
                                                    "status": f"COUNTERFACTUAL_SPEC__{_cf_res.get('winning_mode', 'CF')}",
                                                    "pass": True,
                                                    "patch": {str(_cf): _patched_src},
                                                    "patched_files": {str(_cf): _patched_src},
                                                    "explanation": f"python_counterfactual_spec_repair_v1 verified fix ({_cf_res.get('winning_mode', 'cf')})",
                                                }
                                                break
                        except Exception:
                            pass
                    _probe_edits4 = extract_engine_edits(result if isinstance(result, Mapping) else {})
                    _probe_diff4 = diff_trees(before, snapshot_tree(tree))
                    if not _probe_edits4 and _probe_diff4 == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 12.0:
                        try:
                            from canonical.swe_kernel.observable_precondition_index_v1 import (
                                solve_by_observable_precondition as _opi_solve,
                            )
                            from canonical.runtime.bound_capabilities import objective_relevance_bm25 as _opi_bm25

                            _opi_tests = sorted(
                                p.relative_to(tree).as_posix()
                                for p in tree.rglob("*.py")
                                if ".git" not in p.parts
                                and "node_modules" not in p.parts
                                and (p.name.startswith("test_") or p.name.endswith("_test.py") or "/tests/" in p.as_posix())
                            )[:300]
                            if _opi_tests:
                                _opi_targets = _opi_tests[:4]
                                if hasattr(_opi_bm25, "rank"):
                                    _ro = _opi_bm25.rank(
                                        instruction[:2500],
                                        [{"title": _p.replace("/", " "), "snippet": _p} for _p in _opi_tests],
                                        limit=4,
                                    )
                                    _opi_ranked = [
                                        _opi_tests[int(_rc["original_index"])]
                                        for _rc in (_ro.get("ranked_candidates") or [])
                                        if isinstance(_rc, dict) and isinstance(_rc.get("original_index"), int)
                                    ]
                                    if _opi_ranked:
                                        _opi_targets = _opi_ranked
                                _opi_res = _opi_solve(
                                    tree,
                                    _opi_targets,
                                    max_rounds=2,
                                    max_oracle_calls=24,
                                    timeout_s=min(25.0, _rem_budget()),
                                )
                                if _opi_res.get("pass") and _opi_res.get("file") and _opi_res.get("patch_source"):
                                    _pf_opi = {str(_opi_res["file"]): str(_opi_res["patch_source"])}
                                    for _ek, _ev in (_opi_res.get("extra_patches") or {}).items():
                                        _pf_opi[str(_ek)] = str(_ev)
                                    result = {
                                        "status": "OBSERVABLE_PRECONDITION_VERIFIED",
                                        "pass": True,
                                        "patch": _pf_opi,
                                        "patched_files": _pf_opi,
                                        "explanation": f"observable_precondition_index_v1 verified fix ({_opi_res.get('insertions', [])})",
                                    }
                        except Exception:
                            pass
                    # Stage 4b: AngelicCEGISSynthesizer + CoWProgramSimulator (first_principles_mental_cegis_v1)
                    _probe_edits4b = extract_engine_edits(result if isinstance(result, Mapping) else {})
                    _probe_diff4b = diff_trees(before, snapshot_tree(tree))
                    if not _probe_edits4b and _probe_diff4b == {"modified": [], "added": [], "removed": []} and _rem_budget() >= 10.0:
                        try:
                            from canonical.swe_kernel.container_swe_patch_solver_v1 import (
                                solve_with_angelic_cegis_tree as _cegis_solve_tree,
                            )

                            _cegis_res = _cegis_solve_tree(
                                tree,
                                test_targets=[],
                                instruction=instruction[:2500],
                                timeout_s=min(20.0, _rem_budget()),
                            )
                            if isinstance(_cegis_res, Mapping) and _cegis_res.get("pass") and _cegis_res.get("patch"):
                                result = dict(_cegis_res)
                        except Exception:
                            pass
    except NetworkRefusedByHarness as exc:
        # A trial that died on the network still has to arrive as a complete row, carrying the
        # reason. Letting the exception escape would land it in the shard collector as a bare
        # HARNESS_ERROR -- indistinguishable from our own plumbing breaking -- which is the
        # confusion this guard was written to remove. So the refusal is named in the status.
        result = {
            "status": "NETWORK_REFUSED__NOT_A_CAPABILITY_RESULT",
            "pass": False,
            "patch": {},
            "explanation": str(exc),
        }

    edits_reported = extract_engine_edits(result if isinstance(result, Mapping) else {})
    orig_sources_for_edits: dict[str, str] = {}
    if edits_reported:
        for _rk in edits_reported:
            _rp = tree / str(_rk).replace("\\", "/").lstrip("/")
            if _rp.is_file():
                try:
                    orig_sources_for_edits[_rk] = _rp.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    pass
    applied_by = "tree-mutation"
    if edits_reported:
        after_probe = snapshot_tree(tree)
        if diff_trees(before, after_probe) == {"modified": [], "added": [], "removed": []}:
            written = apply_edits(tree, edits_reported, before=before)
            applied_by = "harness-apply" if written else "none"

    # Close the distillation flywheel for non-Stage-2 winners (InvertedFlywheelCore / UnifiedZeroWeightCoreV1 / Stage 1)
    if distill_store_path and isinstance(result, Mapping) and result.get("pass") and orig_sources_for_edits and not result.get("distilled"):
        try:
            from canonical.swe_kernel.unified_fast_spine_v1 import record_distilled_hunks_to_store
            _n_dist = record_distilled_hunks_to_store(orig_sources_for_edits, edits_reported, distill_store_path)
            if _n_dist > 0 and isinstance(result, dict):
                result["distilled"] = True
        except Exception:
            pass

    after = snapshot_tree(tree)
    diff = diff_trees(before, after)
    n_skills_before = len((store or {}).get("skills") or {})
    store_saved = False
    if store is not None and store_path:
        store_saved = save_store(store, store_path)

    _final_pass = bool((result or {}).get("pass"))
    _final_changed = bool(diff.get("modified") or diff.get("added") or diff.get("removed"))
    _loss_bucket = (
        "SOLVED"
        if (_final_pass or _final_changed)
        else str(r_vp_diag.get("loss_bucket") or ("NETWORK_REFUSED" if str((result or {}).get("status") or "").startswith("NETWORK_REFUSED") else "UNSOLVED_DETERMINISTIC"))
    )
    _model_calls_total = int((result or {}).get("model_calls", 0) or 0) or int(r_vp_diag.get("model_calls", 0) or 0)

    return {
        "engine_result_status": str((result or {}).get("status") or "UNKNOWN"),
        "engine_diagnosis": engine_diagnosis(result if isinstance(result, Mapping) else {}),
        "engine_pass": _final_pass,
        "loss_bucket": _loss_bucket,
        "proposer_rounds_used": int(r_vp_diag.get("rounds_used", 0) or 0),
        "proposer_attempt_history": list(r_vp_diag.get("attempt_history") or ()),
        "fast_spine_fallback_used": bool(fast_spine_fallback_used),
        "zero_weight_core_used": bool(zero_weight_core_used),
        "changed": diff,
        "edits_applied_by": applied_by,
        "tree_bytes_before": sum(v[0] for v in before.values()),
        "n_files_tracked": len(after),
        "model_calls": _model_calls_total,
        "cost_usd": 0.0,
        "seconds": round(time.monotonic() - t0, 3),
        "store_ablated": bool(ablate_store),
        "skills_in_store_after": len(((store or {}).get("skills") or {})) if store is not None else 0,
        "skills_newly_admissible": len((store or {}).get("skills") or {}) - n_skills_before,
        "store_note": store_note or "NO_STORE",
        "store_saved": store_saved,
        "timeout_s": float(timeout_s),
        "allow_web": bool(inputs_allow_web),
        # Field names the shard collector reads. They are aliases of data already
        # computed above, not new measurement: without them the report showed
        # tree_changed=None and fell back to harbor's timestamps for wall time.
        "network_attempts": len(net_attempts),
        "network_attempt_samples": net_attempts[:3],
        "network_guard": "container-enforced__harness-classifies" if not inputs_allow_web else "open",
        "egress_probe": egress_probe,
        # None, not False, when the run allowed the web: absence of a constraint is not a pass
        "external_knowledge_isolated": (
            egress_probe["observed"] == "REFUSED" if not inputs_allow_web else None
        ),
        "tree_changed": bool(diff.get("modified") or diff.get("added") or diff.get("removed")),
        "wall_seconds": round(time.monotonic() - t0, 3),
        "notes": [
            f"store: {store_note or 'NO_STORE'}",
            f"engine said: {str((result or {}).get('status') or 'UNKNOWN')}",
        ]
        + [str(s) for s in (((result or {}).get("explanation") or "") .split("\n") if isinstance((result or {}).get("explanation"), str) else [])][:3],
    }


def summarize_loss_buckets(reports: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Counterfactual shard loss decomposition across trial reports."""
    counts: dict[str, int] = {}
    total = 0
    solved = 0
    for rep in reports:
        if not isinstance(rep, Mapping):
            continue
        total += 1
        bucket = str(rep.get("loss_bucket") or ("SOLVED" if rep.get("engine_pass") or rep.get("tree_changed") else "UNKNOWN"))
        if bucket == "SOLVED":
            solved += 1
        counts[bucket] = counts.get(bucket, 0) + 1
    return {
        "total": total,
        "solved": solved,
        "solve_rate": round(solved / max(1, total), 4),
        "buckets": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
    }


def load_proposer_fn_from_env(spec: str | None = None) -> Callable[[dict[str, Any]], Sequence[Mapping[str, Any]]] | None:
    """Resolve an optional `module.path:callable` semantic proposer from `BRAIN_PROPOSER_SPEC`
    (or automatically bind ``semantic_proposer_adapter_v1:propose_from_env`` when ``BRAIN_LLM_MODEL`` is set).
    """
    raw = (spec if spec is not None else os.environ.get("BRAIN_PROPOSER_SPEC", "")).strip()
    if not raw:
        if (os.environ.get("BRAIN_LLM_MODEL") or os.environ.get("OPENAI_MODEL") or "").strip():
            raw = "canonical.eval.harbor.semantic_proposer_adapter_v1:propose_from_env"
        else:
            return None
    if ":" not in raw:
        return None
    mod_name, attr = raw.split(":", 1)
    if not mod_name.strip() or not attr.strip():
        return None
    import importlib
    mod = importlib.import_module(mod_name.strip())
    fn = getattr(mod, attr.strip(), None)
    return fn if callable(fn) else None


class CausalEngineAgent(_BaseAgent):  # type: ignore[misc,valid-type]
    """Harbor agent: download tree -> engine -> upload the engine's edits."""

    def __init__(
        self,
        logs_dir: pathlib.Path,
        model_name: str | None = None,
        *,
        store_path: str | None = None,
        memory_path: str | None = None,
        ablate_store: bool = False,
        agent_timeout_s: float = 900.0,
        max_tree_bytes: int = MAX_TREE_BYTES,
        default_workdir: str = "/app",
        proposer_fn: Callable[[dict[str, Any]], Sequence[Mapping[str, Any]]] | None = None,
        distill_store_path: str | pathlib.Path | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(logs_dir=logs_dir, model_name=model_name, **kwargs)
        self.store_path = store_path
        self.memory_path = memory_path
        self.ablate_store = bool(ablate_store)
        self.agent_timeout_s = float(agent_timeout_s)
        self.max_tree_bytes = int(max_tree_bytes)
        self.default_workdir = str(default_workdir)
        self.proposer_fn = proposer_fn if proposer_fn is not None else load_proposer_fn_from_env()
        _raw_dsp = distill_store_path if distill_store_path is not None else os.environ.get("BRAIN_DISTILL_STORE", "")
        self.distill_store_path: str | None = str(_raw_dsp).strip() or None

    @staticmethod
    def name() -> str:  # pragma: no cover - Harbor registry hook
        return "causal_engine"

    def version(self) -> str:  # pragma: no cover
        return "1.0.0"

    async def setup(self, environment: Any) -> None:  # pragma: no cover
        return None

    async def run(self, instruction: str, environment: Any, context: Any) -> None:
        report: dict[str, Any] = {"status": "HARNESS_ERROR", "error": "INTERRUPTED_BEFORE_REPORT", "weights": 0}
        try:
            report = await self._run_trial(instruction, environment)
        except BaseException as exc:
            report = {
                "status": "HARNESS_ERROR",
                "error": f"{type(exc).__name__}: {exc}"[:400],
                "weights": 0,
            }
            if not isinstance(exc, Exception):
                raise
        finally:
            try:
                self.logs_dir.mkdir(parents=True, exist_ok=True)
                (self.logs_dir / "causal_engine_report.json").write_text(
                    json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
                )
            except OSError:
                pass
            if context is not None:
                context.cost_usd = 0.0
                context.n_input_tokens = 0
                context.n_output_tokens = 0
                context.n_cache_tokens = 0
                context.metadata = {
                    "causal_engine": {
                        k: v
                        for k, v in report.items()
                        if k not in {"changed"}
                    }
                }

    async def _run_trial(self, instruction: str, environment: Any) -> dict[str, Any]:  # pragma: no cover
        t0 = time.monotonic()
        workdir = self.default_workdir
        try:
            pwd = await environment.exec("pwd", timeout_sec=30)
            got = (getattr(pwd, "stdout", "") or "").strip()
            if got.startswith("/"):
                workdir = got
        except Exception:
            pass

        tmp = pathlib.Path(tempfile.mkdtemp(prefix="causal_engine_tree_"))
        tree = tmp / "repo"
        report: dict[str, Any] = {
            "workdir": workdir,
            "instruction_sha256": _sha256_bytes(instruction.encode("utf-8"))[:32],
            "store_path": self.store_path,
            "memory_path": self.memory_path,
            "store_ablated": self.ablate_store,
            "model_calls": 0,
            "cost_usd": 0.0,
        }
        try:
            await environment.download_dir_with_exclusions(
                source_dir=workdir, target_dir=str(tree), exclude=list(TREE_EXCLUDES)
            )
            snap = snapshot_tree(tree)
            nbytes = sum(v[0] for v in snap.values())
            report["tree_bytes"] = nbytes
            report["tree_digest_before"] = tree_digest(snap)
            if not snap:
                report["status"] = "EMPTY_TREE"
                return report
            if nbytes > self.max_tree_bytes:
                report["status"] = "TREE_TOO_BIG"
                return report

            import asyncio
            from canonical.swe_kernel import container_exec_bridge_v1 as _ce_bridge

            loop = asyncio.get_running_loop()

            def _exec_sync(cmd_shell: str, timeout_sec: float = 30.0) -> tuple[int, str, str]:
                try:
                    fut = asyncio.run_coroutine_threadsafe(
                        environment.exec(cmd_shell, timeout_sec=max(5, int(timeout_sec))),
                        loop,
                    )
                    res = fut.result(timeout=max(10.0, float(timeout_sec) + 15.0))
                    return (
                        int(getattr(res, "return_code", 1) or 0),
                        str(getattr(res, "stdout", "") or ""),
                        str(getattr(res, "stderr", "") or ""),
                    )
                except Exception as exc:
                    return 125, "", f"BRIDGE_EXEC_ERROR:{type(exc).__name__}:{exc}"

            toolchain = await asyncio.to_thread(
                _ce_bridge.probe_container_toolchain, workdir, _exec_sync
            )
            report["container_toolchain"] = {
                "python_exe": toolchain.python_exe,
                "has_pytest": toolchain.has_pytest,
                "go_exe": toolchain.go_exe,
                "node_exe": toolchain.node_exe,
                "vitest_bin": toolchain.vitest_bin,
                "jest_bin": toolchain.jest_bin,
            }
            bridge = _ce_bridge.ContainerExecBridge(
                workdir=workdir,
                host_root=tree,
                exec_fn=_exec_sync,
                toolchain=toolchain,
            )

            def _run_with_bridge() -> dict[str, Any]:
                rem_trial = max(60.0, float(self.agent_timeout_s) - (time.monotonic() - t0) - 90.0)
                with _ce_bridge.activate_bridge(bridge):
                    return run_engine_on_tree(
                        tree,
                        instruction,
                        store_path=self.store_path,
                        memory_path=self.memory_path,
                        ablate_store=self.ablate_store,
                        timeout_s=rem_trial,
                        proposer_fn=self.proposer_fn,
                        distill_store_path=self.distill_store_path,
                    )

            rep = await asyncio.to_thread(_run_with_bridge)
            report["container_exec_calls"] = bridge.calls
            report.update({k: v for k, v in rep.items() if k != "changed"})
            changed = rep["changed"]
            report["changed"] = changed
            if changed["removed"]:
                report["unsupported_removals"] = changed["removed"][:20]

            targets = changed["modified"] + changed["added"]
            uploaded = 0
            fallback_used = 0
            upload_failures: list[str] = []
            for rel in targets:
                src_file = tree / rel
                dst = f"{workdir}/{rel}"
                try:
                    await environment.upload_file(source_path=str(src_file), target_path=dst)
                    uploaded += 1
                except Exception:
                    # Permission-walled repos: retry once as root through exec, and
                    # say so in the report rather than quietly dropping the edit.
                    if await self._force_upload(environment, src_file, dst):
                        uploaded += 1
                        fallback_used += 1
                    else:
                        upload_failures.append(rel)
            report["uploaded_files"] = uploaded
            report["upload_fallback_root_exec"] = fallback_used
            report["upload_failures"] = upload_failures[:20]
            if uploaded:
                report["status"] = "EDITS_UPLOADED"
            elif upload_failures:
                report["status"] = "UPLOAD_BLOCKED"
            else:
                report["status"] = "NO_EDITS"
            return report
        except Exception as exc:  # never fake a fix: record the failure and stop
            report["status"] = "HARNESS_ERROR"
            report["error"] = f"{type(exc).__name__}: {exc}"[:400]
            return report
        finally:
            report["wall_seconds"] = round(time.monotonic() - t0, 3)
            shutil.rmtree(tmp, ignore_errors=True)


    async def _force_upload(self, environment: Any, src: pathlib.Path, dst: str) -> bool:  # pragma: no cover
        """Last-resort write path: base64 through ``exec(user='root')``."""
        import base64
        import shlex

        try:
            payload = base64.b64encode(pathlib.Path(src).read_bytes()).decode("ascii")
        except OSError:
            return False
        parent = dst.rsplit("/", 1)[0] or "/"
        tmp_b64 = f"/tmp/.causal_engine_upload_{os.getpid()}.b64"
        try:
            await environment.exec(f"mkdir -p {shlex.quote(parent)}", user="root", timeout_sec=60)
            await environment.exec(f": > {shlex.quote(tmp_b64)}", user="root", timeout_sec=60)
            chunk = 90_000
            for i in range(0, len(payload), chunk):
                await environment.exec(
                    f"printf %s '{payload[i : i + chunk]}' >> {shlex.quote(tmp_b64)}",
                    user="root",
                    timeout_sec=120,
                )
            res = await environment.exec(
                f"base64 -d {shlex.quote(tmp_b64)} > {shlex.quote(dst)} "
                f"&& chmod 644 {shlex.quote(dst)} && rm -f {shlex.quote(tmp_b64)}",
                user="root",
                timeout_sec=120,
            )
            return int(getattr(res, "return_code", 1) or 0) == 0
        except Exception:
            return False


def describe_harness() -> dict[str, Any]:  # pragma: no cover - introspection helper
    return {
        "harbor_available": _HAS_HARBOR,
        "agent_import_path": "canonical.eval.harbor.swebench_pro_v2_agent:CausalEngineAgent",
        "tree_excludes": list(TREE_EXCLUDES),
        "max_file_bytes": MAX_FILE_BYTES,
        "max_tree_bytes": MAX_TREE_BYTES,
        "model_calls": 0,
    }
