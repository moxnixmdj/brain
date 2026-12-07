"""Reproducible external Docker/Harbor/RewardKit benchmark execution recipe.

Covers all 12 protocol-separated Dec 2026 frontier boards (plus legacy 5-suite
aliases `swe`, `tb4`, `osworld`, `arc3`, `hle`) without conflating incompatible
releases, metrics, or harnesses.

STRICT HONESTY INVARIANT:
  - Emits `measured: false` and `truth.achieved: false` until executed inside an
    actual external Docker/VM harness outside this sandbox with an independent
    verifier receipt.
  - Default agent mode is strictly `--mode zero-weight` (`default_weights: 0`).
  - Opt-in `--mode super-analysis-cegis` escalates ONLY on fail-closed `None`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
import sys
from typing import Any, Dict, Mapping

SCHEMA_VERSION = "BRAIN_EXTERNAL_HARBOR_RECIPE_V3"

BOARDS: Dict[str, Dict[str, Any]] = {
    "swe_bench_pro_scale": {
        "family": "swe",
        "board": "SWE-bench Pro (Scale AI public repos)",
        "protocol_tag": "scale_public_repo_docker_v1",
        "metric": "resolved_rate_binary",
        "harness": "harbor",
        "container_image": "ghcr.io/scaleapi/swe-bench-pro-runner:2026.11",
        "command_template": [
            "harbor", "run", "--suite", "swe-bench-pro",
            "--agent-module", "canonical.eval.harbor.swebench_pro_v2_agent:ZeroWeightSWEAgent",
            "--mode", "{mode}", "--task", "{task_json}",
            "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Muse Spark 1.1", "score": 0.615},
    },
    "swe_bench_pro_vendor": {
        "family": "swe",
        "board": "SWE-bench Pro (BenchLM vendor self-reported lane)",
        "protocol_tag": "benchlm_vendor_self_reported_2026_12",
        "metric": "resolved_rate_binary_vendor_lane",
        "harness": "harbor",
        "container_image": "ghcr.io/scaleapi/swe-bench-pro-runner:2026.12",
        "command_template": [
            "harbor", "run", "--suite", "swe-bench-pro",
            "--agent-module", "canonical.eval.harbor.swebench_pro_v2_agent:ZeroWeightSWEAgent",
            "--mode", "{mode}", "--task", "{task_json}",
            "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Fable 5.2 (vendor)", "score": 0.930},
    },
    "frontierswe_v2": {
        "family": "swe",
        "board": "FrontierSWE v2 (Proximal / Epoch)",
        "protocol_tag": "frontierswe_v2_binary",
        "metric": "resolved_rate_binary",
        "harness": "harbor",
        "container_image": "ghcr.io/proximal-ai/frontierswe-v2:2026.11",
        "command_template": [
            "harbor", "run", "--suite", "frontierswe-v2",
            "--agent-module", "canonical.eval.harbor.swebench_pro_v2_agent:ZeroWeightSWEAgent",
            "--mode", "{mode}", "--task", "{task_json}",
            "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Fable 5.2", "score": 0.699},
    },
    "deepswe_v1_1": {
        "family": "swe",
        "board": "DeepSWE v1.1 (113 tasks)",
        "protocol_tag": "deepswe_v1_1_verified",
        "metric": "resolved_rate_binary",
        "harness": "harbor",
        "container_image": "ghcr.io/deepswe/eval-runner:1.1",
        "command_template": [
            "harbor", "run", "--suite", "deepswe-v1.1",
            "--agent-module", "canonical.eval.harbor.swebench_pro_v2_agent:ZeroWeightSWEAgent",
            "--mode", "{mode}", "--task", "{task_json}",
            "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Muse Wonder Full", "score": 0.790},
    },
    "terminal_bench_4_1": {
        "family": "tb4",
        "board": "Terminal-Bench 4.1 (tbench.ai official)",
        "protocol_tag": "tbench_4_1_rewardkit_workers",
        "metric": "task_success_rate_3trials",
        "harness": "rewardkit",
        "container_image": "ghcr.io/tbench-ai/terminal-bench-worker:4.1.0",
        "command_template": [
            "rewardkit", "eval", "--benchmark", "terminal-bench-4.1",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite tb4 --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Copilot Fusion (max)", "score": 0.7121},
    },
    "terminal_bench_4_0": {
        "family": "tb4",
        "board": "Terminal-Bench 4.0 (Vals.ai 66 tasks, avg@3)",
        "protocol_tag": "tbench_4_0_vals_mini_swe_agent",
        "metric": "task_success_rate_3trials",
        "harness": "rewardkit",
        "container_image": "ghcr.io/tbench-ai/terminal-bench-worker:4.0.0",
        "command_template": [
            "rewardkit", "eval", "--benchmark", "terminal-bench-4.0",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite tb4 --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Fable 5.2 / Opus 5.5", "score": 0.6515},
    },
    "osworld_2_v2_1_bin": {
        "family": "osworld",
        "board": "OSWorld 2.0 (v2.1 official strict binary)",
        "protocol_tag": "osworld_2_v2_1_strict_binary_500steps",
        "metric": "strict_binary_completion",
        "harness": "osworld-vm",
        "container_image": "ghcr.io/xlang-ai/osworld2-ubuntu-vm:2.1",
        "command_template": [
            "python3", "-m", "osworld2.run", "--release", "v2.1", "--metric", "binary", "--max-steps", "500",
            "--agent", "canonical.runtime.osworld_v21_brain_agent_adapter_v1:BrainOSWorldAdapter",
            "--mode", "{mode}", "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Opus 5 max", "score": 0.4433},
    },
    "osworld_2_v0808_bin": {
        "family": "osworld",
        "board": "OSWorld 2.0 (v2026.08.08 108-task strict binary)",
        "protocol_tag": "osworld_2_v2026_08_08_strict_binary",
        "metric": "strict_binary_completion",
        "harness": "osworld-vm",
        "container_image": "ghcr.io/xlang-ai/osworld2-ubuntu-vm:2026.08.08",
        "command_template": [
            "python3", "-m", "osworld2.run", "--release", "v2026.08.08", "--metric", "binary", "--max-steps", "500",
            "--agent", "canonical.runtime.osworld_v21_brain_agent_adapter_v1:BrainOSWorldAdapter",
            "--mode", "{mode}", "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Opus 5 max", "score": 0.314},
    },
    "osworld_2_offline_part": {
        "family": "osworld",
        "board": "OSWorld 2.0 (v2026.08.08 offline partial score)",
        "protocol_tag": "osworld_2_v2026_08_08_offline_partial",
        "metric": "checkpoint_partial_score",
        "harness": "osworld-vm",
        "container_image": "ghcr.io/xlang-ai/osworld2-ubuntu-vm:2026.08.08-offline",
        "command_template": [
            "python3", "-m", "osworld2.run", "--release", "v2026.08.08", "--subset", "offline", "--metric", "partial",
            "--agent", "canonical.runtime.osworld_v21_brain_agent_adapter_v1:BrainOSWorldAdapter",
            "--mode", "{mode}", "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "GPT-6 Astra", "score": 0.726},
    },
    "osworld_2_v2_1_partial": {
        "family": "osworld",
        "board": "OSWorld 2.1 (partial credit vendor lane)",
        "protocol_tag": "osworld_2_v2_1_partial_vendor_2026_12",
        "metric": "checkpoint_partial_score",
        "harness": "osworld-vm",
        "container_image": "ghcr.io/xlang-ai/osworld2-ubuntu-vm:2.1",
        "command_template": [
            "python3", "-m", "osworld2.run", "--release", "v2.1", "--metric", "partial", "--max-steps", "500",
            "--agent", "canonical.runtime.osworld_v21_brain_agent_adapter_v1:BrainOSWorldAdapter",
            "--mode", "{mode}", "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Fable 5.2 (partial)", "score": 0.893},
    },
    "arc_agi_2_private": {
        "family": "arc2",
        "board": "ARC-AGI-2 (Private Eval, ARC Prize 2026)",
        "protocol_tag": "arc_agi_2_private_2026_12",
        "metric": "exact_grid_pass_at_2",
        "harness": "arcprize-sandbox",
        "container_image": "ghcr.io/arcprize/arc-agi-2-offline:2026.12",
        "command_template": [
            "arc2-eval", "--offline", "--network", "none",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite arc2 --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Yi-Chia Chen (Fields Model)", "score": 0.9125},
    },
    "arc_agi_3_kaggle": {
        "family": "arc3",
        "board": "ARC-AGI-3 (Kaggle private offline, 0 internet)",
        "protocol_tag": "arc_agi_3_kaggle_offline_2026",
        "metric": "action_efficiency_score",
        "harness": "arcprize-sandbox",
        "container_image": "ghcr.io/arcprize/arc-agi-3-offline:2026.12",
        "command_template": [
            "arc3-eval", "--offline", "--network", "none",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite arc3 --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Tufa Labs", "score": 0.7256},
    },
    "arc_agi_3_semipriv": {
        "family": "arc3",
        "board": "ARC-AGI-3 (Semi-Private standard harness)",
        "protocol_tag": "arc_agi_3_semiprivate_standard_2026",
        "metric": "action_efficiency_score",
        "harness": "arcprize-sandbox",
        "container_image": "ghcr.io/arcprize/arc-agi-3-standard:2026.12",
        "command_template": [
            "arc3-eval", "--split", "semi-private", "--harness", "standard",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite arc3 --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "GPT-6.2 Astra", "score": 0.703},
    },
    "hle_scale_full": {
        "family": "hle",
        "board": "Humanity's Last Exam (Scale AI official full set)",
        "protocol_tag": "hle_scale_2500_official",
        "metric": "pass_at_1_accuracy",
        "harness": "rewardkit",
        "container_image": "ghcr.io/centerforaisafety/hle-eval:2026.11",
        "command_template": [
            "rewardkit", "eval", "--benchmark", "hle-full",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite math --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Fable 5.2 (tools)", "score": 0.732},
    },
    "hle_aa_text_only": {
        "family": "hle",
        "board": "Humanity's Last Exam (Artificial Analysis 2,158Q text-only)",
        "protocol_tag": "hle_aa_2158_text_only_2026_12",
        "metric": "pass_at_1_accuracy",
        "harness": "rewardkit",
        "container_image": "ghcr.io/centerforaisafety/hle-eval:2026.12",
        "command_template": [
            "rewardkit", "eval", "--benchmark", "hle-text-only", "--no-tools",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite math --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Opus 5.5", "score": 0.614},
    },
    "hle_diamond_closed": {
        "family": "hle",
        "board": "HLE-Diamond (1,000Q closed-book: 500 reason / 500 know)",
        "protocol_tag": "hle_diamond_1000_no_tools",
        "metric": "pass_at_1_accuracy",
        "harness": "rewardkit",
        "container_image": "ghcr.io/centerforaisafety/hle-diamond-eval:2026.09",
        "command_template": [
            "rewardkit", "eval", "--benchmark", "hle-diamond", "--no-tools",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite math --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "Claude Fable 5.2", "score": 0.743},
    },
    "hle_diamond_tools": {
        "family": "hle",
        "board": "HLE-Diamond (1,000Q with web + code tools)",
        "protocol_tag": "hle_diamond_1000_web_code_tools",
        "metric": "pass_at_1_accuracy",
        "harness": "rewardkit",
        "container_image": "ghcr.io/centerforaisafety/hle-diamond-eval:2026.09",
        "command_template": [
            "rewardkit", "eval", "--benchmark", "hle-diamond", "--tools", "web,code",
            "--agent-cmd", "python3 -m canonical.runtime.unified_zero_weight_core_v1 harness --suite math --mode {mode}",
            "--task", "{task_json}", "--receipt-out", "{receipt_out}",
        ],
        "reference_leader_dec2026": {"model": "GPT-6 Astra", "score": 0.829},
    },
}

LEGACY_SUITE_ALIASES: Dict[str, str] = {
    "swe": "swe_bench_pro_scale",
    "tb4": "terminal_bench_4_1",
    "osworld": "osworld_2_v2_1_bin",
    "arc3": "arc_agi_3_kaggle",
    "hle": "hle_scale_full",
    "swebench_pro": "swe_bench_pro_scale",
    "swebench_pro_public": "swe_bench_pro_scale",
    "terminal_bench": "terminal_bench_4_1",
    "terminal_bench_4": "terminal_bench_4_1",
    "osworld_v2": "osworld_2_v2_1_bin",
    "osworld_2_0": "osworld_2_v2_1_bin",
    "arc_agi_3": "arc_agi_3_kaggle",
    "hle_diamond": "hle_diamond_closed",
}


def build_recipe(
    suite_or_board: str,
    task_json: str,
    *,
    mode: str = "zero-weight",
    receipt_out: str = "/tmp/external_receipt.json",
) -> Dict[str, Any]:
    if mode not in ("zero-weight", "super-analysis-cegis"):
        raise ValueError(f"unsupported mode: {mode!r}")
    board_key = LEGACY_SUITE_ALIASES.get(suite_or_board, suite_or_board)
    if board_key not in BOARDS:
        raise ValueError(f"unknown suite/board: {suite_or_board!r}")
    meta: Mapping[str, Any] = BOARDS[board_key]
    argv = [tok.format(mode=mode, task_json=task_json, receipt_out=receipt_out) for tok in meta["command_template"]]
    docker_ok = bool(shutil.which("docker"))
    payload: Dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "requested": suite_or_board,
        "board_key": board_key,
        "family": meta["family"],
        "board": meta["board"],
        "protocol_tag": meta["protocol_tag"],
        "metric": meta["metric"],
        "harness": meta["harness"],
        "container_image": meta["container_image"],
        "mode": mode,
        "default_weights": 0,
        "opt_in_rung3_enabled": mode != "zero-weight",
        "task_json": str(pathlib.Path(task_json)),
        "receipt_out": receipt_out,
        "command": argv,
        "docker_available_here": docker_ok,
        "reference_leader_dec2026": dict(meta["reference_leader_dec2026"]),
        "measured": False,
        "truth": {
            "achieved": False,
            "reason": "Dry-run recipe specification only; external container verifier has not been executed.",
        },
        "expected_receipt_schema": {
            "required_keys": [
                "board_key", "protocol_tag", "mode", "tasks_total",
                "tasks_passed", "tasks_abstained", "rung3_calls",
                "verifier_sha256", "wall_clock_s", "measured",
            ],
            "fail_closed_invariant": "Silent wrong rate reported separately from None abstentions.",
        },
    }
    canon = json.dumps(payload, sort_keys=True).encode("utf-8")
    payload["manifest_sha256"] = hashlib.sha256(canon).hexdigest()
    return payload


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Dry-run Harbor/RewardKit external evaluation recipe builder.")
    ap.add_argument("--suite", "--board", dest="suite", help="Legacy suite alias (swe|swebench_pro|tb4|osworld|arc3|hle) or exact board key.")
    ap.add_argument("--task-json", default="/tmp/example_task.json", help="Path to external task JSON manifest.")
    ap.add_argument("--mode", default="zero-weight", choices=("zero-weight", "super-analysis-cegis"))
    ap.add_argument("--receipt-out", default="/tmp/external_receipt.json")
    ap.add_argument("--dry-run", action="store_true", help="Print JSON recipe without launching containers.")
    ap.add_argument("--list-boards", action="store_true", help="List all 12 protocol-separated boards.")
    args = ap.parse_args(argv)

    if args.list_boards:
        print(json.dumps({"schema": SCHEMA_VERSION, "boards": sorted(BOARDS), "aliases": LEGACY_SUITE_ALIASES, "measured": False, "truth": {"achieved": False}}, indent=2))
        return 0
    if not args.suite:
        ap.error("--suite is required unless --list-boards is specified")
    spec = build_recipe(args.suite, args.task_json, mode=args.mode, receipt_out=args.receipt_out)
    if not args.dry_run and not spec["docker_available_here"]:
        sys.stderr.write("error: docker unavailable in sandbox; pass --dry-run to emit reproducible recipe JSON.\n")
        return 2
    print(json.dumps(spec, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
