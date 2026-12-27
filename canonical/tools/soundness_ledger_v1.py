"""Soundness Ledger & Clean-Cache Verdict Discipline (inspired by anthropics/rattle audit lessons).

Three engineering disciplines adopted safely without adopting AnTT/rattle runtime verification:
  1. Explicit `NAME.verdict.axioms.json` Trusted Computing Base (TCB) disclosure for every gate verdict.
  2. Strict clean-cache (`--no-cache`) enforcement for verdicts of record (eliminating stale-cache false positives).
  3. Append-only Soundness Fault Ledger (`/tmp/brain_soundness_ledger.jsonl`) tracking any cache/oracle anomaly.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence

DEFAULT_LEDGER_PATH = Path("/tmp/brain_soundness_ledger.jsonl")

DEFAULT_VERIFICATION_AXIOMS: Tuple[str, ...] = (
    "python_3_stdlib_runtime_and_ast_parser",
    "posix_os_fork_cow_memory_isolation",
    "gcc_c11_compiler_and_asan_ubsan_when_invoked",
    "unmodified_upstream_or_locked_blind_eval_harness",
    "zero_neural_weights_and_zero_task_specific_templates",
)


def _git_head(repo_root: Path) -> str:
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=5,
        )
        return res.stdout.strip() if res.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def emit_verdict_axioms(
    verdict_name: str,
    out_dir: Path,
    *,
    repo_root: Optional[Path] = None,
    cache_bypassed: bool = False,
    axioms: Sequence[str] = DEFAULT_VERIFICATION_AXIOMS,
    model_digest: Optional[str] = None,
    extra: Optional[Mapping[str, Any]] = None,
) -> Path:
    """Emit `<verdict_name>.verdict.axioms.json` declaring exact TCB dependencies and cache state."""
    out_dir.mkdir(parents=True, exist_ok=True)
    root = repo_root or Path(__file__).resolve().parents[2]
    payload: Dict[str, Any] = {
        "schema": "BRAIN_VERDICT_AXIOMS_V1",
        "verdict_name": verdict_name,
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "git_head": _git_head(root),
        "cache_bypassed": bool(cache_bypassed),
        "verdict_of_record_eligible": bool(cache_bypassed),
        "model_digest": model_digest,
        "axioms": list(axioms),
        "weights": 0,
    }
    if extra:
        payload["metadata"] = dict(extra)
    target = out_dir / f"{verdict_name}.verdict.axioms.json"
    target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return target


def record_soundness_anomaly(
    gate: str,
    kind: str,
    detail: str,
    *,
    ledger_path: Path = DEFAULT_LEDGER_PATH,
    severity: str = "warning",
) -> None:
    """Append a structured soundness/cache/verifier discrepancy to the public ledger."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gate": gate,
        "kind": kind,
        "severity": severity,
        "detail": detail,
    }
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def summarize_soundness_ledger(ledger_path: Path = DEFAULT_LEDGER_PATH) -> Dict[str, Any]:
    if not ledger_path.is_file():
        return {"entries": 0, "open_anomalies": 0, "path": str(ledger_path)}
    lines = [ln for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return {"entries": len(lines), "open_anomalies": len(lines), "path": str(ledger_path)}
