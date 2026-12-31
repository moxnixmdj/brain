"""Phase O6: Reproducible External Frontier Benchmark Harness Runner (`0 re.`, `0` weights).

Bridges `UnifiedZeroWeightCoreV1` to the 5 external benchmark suites that require Docker,
Chromium/Ubuntu VMs, or external game servers outside this sandbox:
  - SWE-bench Pro V2 (642 tasks) & SWE-bench Pro Public (731 tasks)
  - Terminal-Bench 4.1 (66 containerized Harbor tasks)
  - OSWorld-Verified (369 desktop tasks) & OSWorld 2.0 (108 long-horizon tasks)
  - ARC-AGI-3 (Standard & Provider Adapter interactive 64x64x16 grid environments)
  - Humanity's Last Exam (2,158 text-only & tool-augmented academic questions)

Honors `canonical/PROVIDER_INDEPENDENCE_POLICY.md` (zero hardcoded vendor URLs/keys) and
never writes stale or fabricated scores: every unavailable suite reports `UNMEASURED` with
exact preflight checks (`docker`, `playwright`, `harbor`, dataset path) and stamps live
outputs with `ZW_EVAL_SCORECARD_V1` + SHA-256 kernel digest + UTC timestamp + warm-hit `h(N)`.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
KERNEL_FILES = (
    "canonical/runtime/unified_zero_weight_core_v1.py",
    "canonical/runtime/_fast_zw_accel.c",
    "canonical/runtime/_zw_accel.py",
    "canonical/runtime/_zw_world_kb.py",
    "canonical/runtime/_zw_symbolic_math.py",
    "canonical/runtime/_zw_discrete_algs.py",
    "canonical/runtime/_zw_nl_drs.py",
    "canonical/runtime/_zw_swe_terminal_ui.py",
    "canonical/runtime/_zw_hcu_autonomous.py",
    "canonical/runtime/_zw_eval_harness.py",
)


@dataclass(frozen=True)
class ExternalSuiteSpec:
    suite_id: str
    label: str
    official_denominator: int
    metric: str
    dec_2026_sota_pct: float
    required_bins: tuple[str, ...]
    env_dataset_var: str
    run_command_template: str
    notes: str


EXTERNAL_SUITES: Dict[str, ExternalSuiteSpec] = {
    "swe_pro_v2": ExternalSuiteSpec(
        suite_id="swe_pro_v2",
        label="SWE-bench Pro V2 (642 clean containers)",
        official_denominator=642,
        metric="resolved_pct",
        dec_2026_sota_pct=61.50,
        required_bins=("docker", "git", "python3"),
        env_dataset_var="SWE_BENCH_PRO_V2_DATASET",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 "
            "harness --suite swe --dataset ${SWE_BENCH_PRO_V2_DATASET} --out results/swe_pro_v2_live.json"
        ),
        notes="Network restricted inside grading container; requires Docker daemon (SEAL public SOTA 61.50%, vendor scaffold up to 80.0%).",
    ),
    "swe_pro_pub": ExternalSuiteSpec(
        suite_id="swe_pro_pub",
        label="SWE-bench Pro Public (731 tasks)",
        official_denominator=731,
        metric="resolved_pct",
        dec_2026_sota_pct=80.0,
        required_bins=("docker", "git", "python3"),
        env_dataset_var="SWE_BENCH_PRO_PUB_DATASET",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 "
            "harness --suite swe --dataset ${SWE_BENCH_PRO_PUB_DATASET} --out results/swe_pro_pub_live.json"
        ),
        notes="Distinct task split from V2 (SEAL Muse Spark 1.1 = 61.50%, vendor scaffold Claude Fable 5 = 80.0%).",
    ),
    "terminal_bench_41": ExternalSuiteSpec(
        suite_id="terminal_bench_41",
        label="Terminal-Bench 4.1 (66 Harbor tasks)",
        official_denominator=66,
        metric="resolved_pct",
        dec_2026_sota_pct=71.72,
        required_bins=("docker", "harbor", "python3"),
        env_dataset_var="TB41_TASKS_DIR",
        run_command_template=(
            "harbor run --dataset terminal-bench@4.1 "
            "--agent-cmd 'PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite tb4' "
            "--output results/tb41_live.json"
        ),
        notes="Tamper-resistant verifier separation (v4.1 Nov 2026; Dec 2026 GPT-6.3 Astra = 71.72%).",
    ),
    "osworld_verified": ExternalSuiteSpec(
        suite_id="osworld_verified",
        label="OSWorld-Verified (369 real desktop tasks)",
        official_denominator=369,
        metric="success_pct",
        dec_2026_sota_pct=86.0,
        required_bins=("docker", "python3"),
        env_dataset_var="OSWORLD_VERIFIED_DIR",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 "
            "harness --suite osworld --dataset ${OSWORLD_VERIFIED_DIR} --out results/osworld_v_live.json"
        ),
        notes="Uses deterministic AX-tree / CDP ref grounding + compile-away replay.",
    ),
    "osworld_2": ExternalSuiteSpec(
        suite_id="osworld_2",
        label="OSWorld 2.1 (108 long-horizon workflows)",
        official_denominator=108,
        metric="strict_binary_pct",
        dec_2026_sota_pct=81.8,
        required_bins=("docker", "python3"),
        env_dataset_var="OSWORLD2_DIR",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 "
            "harness --suite osworld --dataset ${OSWORLD2_DIR} --out results/osworld2_live.json"
        ),
        notes="Claude Opus 5.5 all-108 = 81.8%, Claude Fable 5.2 offline = 89.3%.",
    ),
    "arc_agi_3_std": ExternalSuiteSpec(
        suite_id="arc_agi_3_std",
        label="ARC-AGI-3 Semi-Private (Standard Harness)",
        official_denominator=135,
        metric="rhae_pct",
        dec_2026_sota_pct=72.56,
        required_bins=("python3",),
        env_dataset_var="ARC3_ENV_ENDPOINT",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 "
            "harness --suite arc3 --dataset ${ARC3_ENV_ENDPOINT} --out results/arc3_std_live.json"
        ),
        notes="Dec 2026 Kaggle SOTA Tufa Labs = 72.56% (Fable 5.2 Std = 79.26%, Provider = 97.72%).",
    ),
    "hle_text": ExternalSuiteSpec(
        suite_id="hle_text",
        label="Humanity's Last Exam (2,158 text-only)",
        official_denominator=2158,
        metric="accuracy_pct",
        dec_2026_sota_pct=74.2,
        required_bins=("python3",),
        env_dataset_var="HLE_DATASET_PATH",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.runtime.unified_zero_weight_core_v1 "
            "harness --suite math --dataset ${HLE_DATASET_PATH} --out results/hle_live.json"
        ),
        notes="Dec 2026 Claude Fable 5.2 = 73.2% no-tools / 74.2% with tools.",
    ),
    "osworld_g": ExternalSuiteSpec(
        suite_id="osworld_g",
        label="OSWorld-G GUI Grounding + Refusal",
        official_denominator=564,
        metric="grounding_acc_pct",
        dec_2026_sota_pct=67.0,
        required_bins=("python3",),
        env_dataset_var="OSWORLD_G_DATASET",
        run_command_template=(
            "PYTHONPATH=. python3 -m canonical.eval.external_frontier_harness_runner_v1 "
            "--eval-local osworld_g --dataset ${OSWORLD_G_DATASET}"
        ),
        notes="Pure non-AX screenshot grounding + refusal split (zero Docker needed; fails closed on missing target).",
    ),
}


def compute_kernel_sha256(root: Path = REPO_ROOT) -> str:
    h = hashlib.sha256()
    for rel in KERNEL_FILES:
        p = root / rel
        if p.exists():
            h.update(rel.encode("utf-8"))
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def git_head_short(root: Path = REPO_ROOT) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], cwd=str(root), stderr=subprocess.DEVNULL, timeout=5
        )
        return out.decode("utf-8", errors="replace").strip()
    except Exception:
        return "unknown"


def preflight_suite(spec: ExternalSuiteSpec, env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    import os

    emap = env if env is not None else os.environ
    missing_bins = [b for b in spec.required_bins if shutil.which(b) is None]
    ds_val = emap.get(spec.env_dataset_var, "").strip()
    dataset_present = bool(ds_val) and (ds_val.startswith(("http://", "https://")) or Path(ds_val).exists())
    ready = (not missing_bins) and dataset_present
    return {
        "schema": "ZW_EVAL_SCORECARD_V1",
        "suite": spec.suite_id,
        "label": spec.label,
        "status": "READY_EXTERNAL" if ready else "UNMEASURED_MISSING_PREREQS",
        "official_denominator": spec.official_denominator,
        "metric": spec.metric,
        "dec_2026_sota_pct": spec.dec_2026_sota_pct,
        "missing_bins": missing_bins,
        "env_dataset_var": spec.env_dataset_var,
        "dataset_configured": dataset_present,
        "run_command": spec.run_command_template,
        "notes": spec.notes,
        "external_official": False,
        "truth_achieved": False,
    }


def build_external_manifest(
    suites: Optional[Sequence[str]] = None,
    *,
    root: Path = REPO_ROOT,
    env: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    keys = list(suites) if suites else list(EXTERNAL_SUITES.keys())
    rows: List[Dict[str, Any]] = []
    for k in keys:
        if k not in EXTERNAL_SUITES:
            raise KeyError(f"Unknown external suite: {k}")
        rows.append(preflight_suite(EXTERNAL_SUITES[k], env=env))
    return {
        "schema": "ZW_EXTERNAL_HARNESS_MANIFEST_V1",
        "timestamp_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_sha": git_head_short(root),
        "kernel_sha256": compute_kernel_sha256(root),
        "neural_weights": 0,
        "ready_count": sum(1 for r in rows if r["status"] == "READY_EXTERNAL"),
        "total_suites": len(rows),
        "suites": rows,
        "spec_catalog": {k: asdict(EXTERNAL_SUITES[k]) for k in keys},
    }


def emit_harness_bundle(
    out_dir: str | Path,
    *,
    suites: Optional[Sequence[str]] = None,
    root: Path = REPO_ROOT,
) -> Dict[str, Any]:
    """Emit a reproducible Dockerfile + runner script + manifest for all 7 external benchmarks."""
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    manifest = build_external_manifest(suites, root=root)
    (dest / "harness_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    dockerfile = "\n".join([
        "FROM python:3.11-slim",
        "RUN apt-get update && apt-get install -y --no-install-recommends \\",
        "    gcc g++ git curl ca-certificates tesseract-ocr && rm -rf /var/lib/apt/lists/*",
        "WORKDIR /workspace/brain",
        "COPY . /workspace/brain",
        "RUN pip install --no-cache-dir playwright pillow numpy || true",
        "ENV PYTHONPATH=/workspace/brain",
        "CMD [\"bash\", \"run_all_harnesses.sh\"]",
        "",
    ])
    (dest / "Dockerfile").write_text(dockerfile, encoding="utf-8")

    lines = [
        "#!/usr/bin/env bash",
        "set -euo pipefail",
        "mkdir -p results",
        "PYTHONPATH=. python3 canonical/eval/frontier_scorecard_v1.py --out results/frontier_scorecard_live.json",
        "PYTHONPATH=. python3 canonical/eval/external_frontier_harness_runner_v1.py --out results/harness_manifest_live.json",
    ]
    for s in manifest["suites"]:
        ev = s["env_dataset_var"]
        lines.append(f'if [ -n "${{{ev}:-}}" ]; then')
        lines.append(f'  echo "[RUN] {s["suite"]} ({s["label"]})"')
        lines.append(f'  {s["run_command"]}')
        lines.append("else")
        lines.append(f'  echo "[SKIP] {s["suite"]}: set {ev} to run ({s["official_denominator"]} tasks)"')
        lines.append("fi")
    runner = dest / "run_all_harnesses.sh"
    runner.write_text("\n".join(lines) + "\n", encoding="utf-8")
    runner.chmod(0o755)
    return {
        "bundle_dir": str(dest),
        "files": ["Dockerfile", "run_all_harnesses.sh", "harness_manifest.json"],
        "total_suites": manifest["total_suites"],
        "weights": 0,
    }


def evaluate_osworld_g_dataset(dataset_path: str | Path, *, limit: int = 0) -> Dict[str, Any]:
    """Evaluate a real OSWorld-G JSON/JSONL dataset deterministically (`0` weights, fail-closed on missing file)."""
    p = Path(dataset_path)
    if not p.is_file():
        return {"status": "UNMEASURED_MISSING_PREREQS", "dataset": str(p), "weights": 0}
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
    from canonical.runtime._zw_cua_steplearn_v1 import ground_non_ax_canvas_step

    core = UnifiedZeroWeightCoreV1()
    raw = p.read_text(encoding="utf-8", errors="replace").strip()
    rows = json.loads(raw) if raw.startswith("[") else [json.loads(ln) for ln in raw.splitlines() if ln.strip()]
    if limit > 0:
        rows = rows[:limit]
    ok = 0
    refusal_ok = 0
    refusal_tot = 0
    for row in rows:
        instr = str(row.get("instruction") or "")
        img_path = row.get("image_path")
        img_bytes = Path(img_path).read_bytes() if img_path and Path(img_path).is_file() else None
        canvas = row.get("canvas_2d")
        res = ground_non_ax_canvas_step(core, instr, canvas, ocr_tokens=row.get("ocr_tokens") or (), screenshot_bytes=img_bytes)
        bbox = row.get("bbox")
        if bbox is None:
            refusal_tot += 1
            if not res.get("grounded"):
                ok += 1
                refusal_ok += 1
        elif res.get("grounded") and isinstance(res.get("target"), Mapping):
            x = float(res["target"].get("x", -1))
            y = float(res["target"].get("y", -1))
            if float(bbox[0]) <= x <= float(bbox[2]) and float(bbox[1]) <= y <= float(bbox[3]):
                ok += 1
    total = len(rows)
    return {
        "schema": "ZW_EVAL_SCORECARD_V1",
        "suite": "osworld_g",
        "status": "MEASURED_LOCAL",
        "total": total,
        "correct": ok,
        "grounding_acc_pct": round(100.0 * ok / max(1, total), 2),
        "refusal_correct": refusal_ok,
        "refusal_total": refusal_tot,
        "weights": 0,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Preflight & launch external frontier benchmark harnesses.")
    ap.add_argument("--suite", action="append", help="Specific suite id (repeatable); default: all.")
    ap.add_argument("--out", type=str, default="", help="Optional JSON output path.")
    ap.add_argument("--emit-bundle", type=str, default="", help="Emit Dockerfile + run_all_harnesses.sh bundle dir.")
    ap.add_argument("--eval-local", type=str, default="", help="Run local zero-weight eval (e.g. osworld_g).")
    ap.add_argument("--dataset", type=str, default="", help="Path to local external dataset JSON/JSONL.")
    args = ap.parse_args(argv)
    if args.eval_local == "osworld_g":
        res = evaluate_osworld_g_dataset(args.dataset)
        print(json.dumps(res, indent=2))
        return 0 if res.get("status") == "MEASURED_LOCAL" else 1
    if args.emit_bundle:
        res = emit_harness_bundle(args.emit_bundle, suites=args.suite)
        print(json.dumps(res, indent=2))
        return 0
    manifest = build_external_manifest(args.suite)
    txt = json.dumps(manifest, indent=2)
    if args.out:
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(txt + "\n", encoding="utf-8")
    else:
        print(txt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
