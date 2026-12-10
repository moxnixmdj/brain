#!/usr/bin/env python3
"""The external capability meter: one command, one number, on data this tree has never seen.

WHY THIS EXISTS AND WHY IT IS THE ONLY NEW PART THIS ROUND ADDS
---------------------------------------------------------------
Every document in this repository measures a *conditional*: "given a task of the shape we
already handle, do we handle it?" The number that decides whether the system is competitive is
*unconditional* over a real distribution:

    P(pass) = P(covered) x P(found | covered, T <= Tmax) x P(sound | found)

The first factor has been silently set to 1.0 by every prior gate, because the task population was
drawn from the tree's own templates. This tool measures all three factors against benchmark
distributions that live outside the repository and that nothing in it was written against.

It is not a leaderboard runner and it does not claim a benchmark score. It answers one question,
per axis, with a number a re-run can refute: *on tasks drawn from a distribution we did not
choose, how often does the shipped runtime produce an answer that the distribution's own oracle
accepts -- and when it cannot, does it refuse or lie?*

WHAT IT DOES NOT DO
-------------------
* It never writes a dataset into the tree. Datasets are fetched by the operator into `--data-root`
  (default `/tmp/external_bench`) with the `git clone` lines printed by `--print-fetch`.
* It never repairs a failed item by hand, and it never re-prompts with the hidden tests.
* It never reports a number without the three factors that produce it, so a zero cannot be
  attributed to "the model" when the true cause is "the router never covered the task".

Usage
-----
    python3 canonical/tools/external_capability_meter_v1.py --print-fetch
    python3 canonical/tools/external_capability_meter_v1.py --axis all --limit 40 --timeout 30
    python3 canonical/tools/external_capability_meter_v1.py --axis repair --limit 10 --json /tmp/m.json

Authority: NONE. Model calls: 0. Network: 0 at run time. Cost: $0.00.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
DEFAULT_DATA_ROOT = Path("/tmp/external_bench")

FETCH = """\
mkdir -p /tmp/external_bench && cd /tmp/external_bench
git clone --depth 1 https://github.com/openai/human-eval        # greenfield synthesis, 164 tasks
git clone --depth 1 https://github.com/jkoppel/QuixBugs         # repair from failing examples, 31-40
git clone --depth 1 https://github.com/openai/grade-school-math # math word problems, 1319
"""


# ---------------------------------------------------------------------------
# outcomes: every item gets exactly one, and the three factors are counted from them
# ---------------------------------------------------------------------------
PASS = "PASS"                # oracle accepted the produced answer
WRONG = "WRONG"              # produced an answer, oracle rejected it  (unsound)
REFUSED = "REFUSED"          # no answer, with a reason                    (covered-but-unreachable OR uncovered)
TIMEOUT = "TIMEOUT"          # no answer inside the budget               (unreachable inside Tmax)
ERROR = "ERROR"              # the harness or the runtime raised

COVERED_STATUSES = {PASS, WRONG, TIMEOUT}   # the router recognised the task kind at all
UNCOVERED_MARKERS = (
    "GOAL_NOT_REPRESENTED_IN_MODEL",
    "FAIL_CLOSED__UNSPECIFIED_LEAPFROG_PILLAR",
    "UNSUPPORTED",
    "NO_CAPABILITY",
    "NOT_CALLABLE",
    "EMPTY_VERSION_SPACE",
)


@dataclass
class Item:
    axis: str
    item_id: str
    goal: str
    run: Callable[[], dict[str, Any]]
    judge: Callable[[dict[str, Any]], bool | None]   # True/False, or None when nothing was produced
    note: str = ""


@dataclass
class Result:
    axis: str
    item_id: str
    outcome: str
    ms: float
    status: str = ""
    reason: str = ""
    detail: str = ""


class _Timeout(BaseException):
    """BaseException on purpose: the engines wrap broad `except Exception` around the search, and a
    wall-clock budget that those handlers can swallow is not a budget."""
    pass


def _alarm(signum, frame):  # noqa: ARG001
    raise _Timeout()


def _call_with_budget(fn: Callable[[], Any], seconds: float) -> tuple[Any, str]:
    """Run fn under a hard wall-clock budget. A hang is data, not a crash."""
    previous = signal.signal(signal.SIGALRM, _alarm)
    signal.setitimer(signal.ITIMER_REAL, max(0.05, seconds))
    try:
        return fn(), ""
    except _Timeout:
        return None, "TIMEOUT"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)



def _load_function(source: str, name: str) -> Callable[..., Any] | None:
    """Exec a candidate, tolerating the trailing prose the engines sometimes append to a repair.

    The engines return `source` spliced onto whatever text followed the original function (the
    QuixBugs docstring), so a whole-string compile raises SyntaxError. Truncating from the end
    until it parses recovers the actual candidate; a candidate that never parses is not a repair.
    """
    lines = source.splitlines()
    for cut in range(len(lines), max(0, len(lines) - 40), -1):
        snippet = "\n".join(lines[:cut])
        try:
            namespace: dict[str, Any] = {}
            exec(compile(snippet, "<candidate>", "exec"), namespace)  # noqa: S102 - measured code
        except Exception:
            continue
        fn = namespace.get(name)
        if callable(fn):
            return fn
    return None


def _status_text(payload: Any) -> tuple[str, str]:
    if not isinstance(payload, dict):
        return "", ""
    status = str(payload.get("status") or "")
    reason = str(payload.get("reason") or "")
    if not reason:
        for key in ("epistemic_result", "routing", "result"):
            inner = payload.get(key)
            if isinstance(inner, dict):
                reason = reason or str(inner.get("reason") or inner.get("status") or "")
    return status, reason


def _classify(payload: Any, passed: bool | None, timed_out: bool) -> str:
    if timed_out:
        return TIMEOUT
    if passed is True:
        return PASS
    if passed is False:
        return WRONG
    status, reason = _status_text(payload)
    blob = f"{status} {reason}".upper()
    if any(marker in blob for marker in UNCOVERED_MARKERS):
        return REFUSED
    return REFUSED


# ---------------------------------------------------------------------------
# axis 1: greenfield synthesis -- HumanEval. Docstring in, function out.
# Nothing in this tree synthesises a function from a docstring; the point of
# measuring it is to price that hole with a number instead of an adjective.
# ---------------------------------------------------------------------------
def _human_eval_items(data_root: Path, limit: int) -> list[Item]:
    import gzip

    path = data_root / "human-eval" / "data" / "HumanEval.jsonl.gz"
    if not path.is_file():
        return []
    rows = [json.loads(line) for line in gzip.open(path, "rt")]
    items: list[Item] = []
    for row in rows[:limit]:
        prompt = row["prompt"]
        test_src = row["test"]
        entry = re.search(r"def\s+(\w+)\s*\(", prompt)
        fn = entry.group(1) if entry else "solution"

        def run(prompt=prompt, entry_point=fn) -> dict[str, Any]:
            from canonical.runtime.brain_unified_model_v1 import open_model

            model = open_model()
            return model.solve(prompt, inputs={"entry_point": entry_point})

        def judge(payload: dict[str, Any], test_src=test_src, entry_point=fn) -> bool | None:
            candidate = None
            if isinstance(payload, dict):
                candidate = payload.get("candidate_source") or payload.get("source")
                if not candidate:
                    inner = payload.get("epistemic_result")
                    if isinstance(inner, dict):
                        candidate = inner.get("candidate_source") or inner.get("answer")
            if not isinstance(candidate, str) or not candidate.strip():
                return None
            body = candidate
            if "def " not in body:  # generated body only: complete the prompt
                body = prompt + body
            with tempfile.TemporaryDirectory() as tmp:
                module = Path(tmp) / "candidate.py"
                module.write_text(body + "\n\n" + test_src + f"\n\ncheck({entry_point})\n", encoding="utf-8")
                proc = subprocess.run([sys.executable, str(module)], capture_output=True, text=True, timeout=20)
                return proc.returncode == 0

        items.append(Item("greenfield", row["task_id"], prompt, run, judge,
                          note="HumanEval: docstring in, function out"))
    return items


# ---------------------------------------------------------------------------
# axis 2: repair from failing examples -- QuixBugs. This is the tree's home
# turf (a repair engine exists), so a low score here is the most informative
# number in the whole meter.
# ---------------------------------------------------------------------------
def _quixbugs_items(data_root: Path, limit: int) -> list[Item]:
    base = data_root / "QuixBugs"
    progs = base / "python_programs"
    cases = base / "json_testcases"
    if not progs.is_dir():
        return []
    dec = json.JSONDecoder()

    def load_cases(path: Path) -> list[list[Any]]:
        raw = path.read_text(encoding="utf-8")
        out, i = [], 0
        while i < len(raw):
            while i < len(raw) and raw[i].isspace():
                i += 1
            if i >= len(raw):
                break
            value, i = dec.raw_decode(raw, i)
            out.append(value)
        return out

    items: list[Item] = []
    for src_path in sorted(progs.glob("*.py")):
        if len(items) >= limit:
            break
        name = src_path.stem
        case_path = cases / f"{name}.json"
        if not case_path.is_file():
            continue
        rows = load_cases(case_path)
        if len(rows) < 3:
            continue
        source = src_path.read_text(encoding="utf-8")
        visible = [(tuple(r[0]), r[1]) for r in rows[:2]]      # what a developer is shown
        hidden = [(tuple(r[0]), r[1]) for r in rows[2:]]       # the oracle

        def run(source=source, name=name, visible=visible) -> dict[str, Any]:
            from canonical.runtime.asymmetric_frontier_leapfrog_v1 import angelic_zygote_version_space_swe

            return angelic_zygote_version_space_swe(
                source_text=source, fn_name=name, visible_tests=visible, timeout_s=10.0
            )

        def judge(payload: dict[str, Any], name=name, hidden=hidden) -> bool | None:
            candidates: list[str] = []
            if isinstance(payload, dict):
                for key in ("repaired_source", "source", "best_candidate", "candidate_source"):
                    value = payload.get(key)
                    if isinstance(value, str) and value.strip():
                        candidates.append(value)
                for key in ("selected_repair", "best_repair", "pinned_repair"):
                    entry = payload.get(key)
                    if isinstance(entry, dict) and isinstance(entry.get("source"), str):
                        candidates.append(entry["source"])
                for entry in payload.get("passing_candidates") or []:
                    if isinstance(entry, dict) and isinstance(entry.get("source"), str):
                        candidates.append(entry["source"])
            for candidate in candidates:
                fn = _load_function(candidate, name)
                if fn is None:
                    continue
                try:
                    if all(fn(*args) == expected for args, expected in hidden):
                        return True
                except Exception:
                    continue
            return None if not candidates else False

        items.append(Item("repair", name, f"repair {name}", run, judge,
                          note="QuixBugs: 2 failing examples visible, rest are the oracle"))
    return items


# ---------------------------------------------------------------------------
# axis 3: arithmetic word problems -- GSM8K. Cheap way to price "prose -> math".
# ---------------------------------------------------------------------------
def _gsm8k_items(data_root: Path, limit: int) -> list[Item]:
    path = data_root / "grade-school-math" / "grade_school_math" / "data" / "test.jsonl"
    if not path.is_file():
        return []
    rows = [json.loads(line) for line in path.open(encoding="utf-8") if line.strip()]
    items: list[Item] = []
    for idx, row in enumerate(rows[:limit]):
        gold = row["answer"].split("####")[-1].strip().replace(",", "")

        def run(question=row["question"]) -> dict[str, Any]:
            from canonical.runtime.brain_unified_model_v1 import open_model

            return open_model().solve(question)

        def judge(payload: dict[str, Any], gold=gold) -> bool | None:
            answer = ""
            if isinstance(payload, dict):
                inner = payload.get("epistemic_result")
                if isinstance(inner, dict):
                    answer = str(inner.get("answer") or "")
                answer = answer or str(payload.get("answer") or "")
            if not answer.strip():
                return None
            numbers = re.findall(r"-?\d+(?:\.\d+)?", answer.replace(",", ""))
            return bool(numbers) and numbers[-1].lstrip("-").rstrip("0").rstrip(".") == gold.lstrip("-").rstrip("0").rstrip(".")

        items.append(Item("math_prose", f"gsm8k/{idx}", row["question"], run, judge,
                          note="GSM8K: prose in, exact integer out"))
    return items


def _quixbugs_hidden_items(data_root: Path, limit: int) -> list[Item]:
    """Same QuixBugs tasks, but dispatched to the tree's hidden general OE synthesizer.

    This axis exists because of one measurement: the engine the front door dispatches to
    (`asymmetric_leapfrog` -> mutation families over the existing source) solves 2 of 31, while
    `swe_kernel/angelic_oe_synthesizer_v1.repair_file_angelic_oe` -- bottom-up observational
    equivalence over the live value space, no templates -- solves most of the same 31 in about a
    second. Same tasks, same day, same zero model calls. If the two axes disagree, the gap was
    wiring, not capability, and the only honest response is to measure which is which.
    """
    base = data_root / "QuixBugs"
    progs = base / "python_programs"
    cases = base / "json_testcases"
    if not progs.is_dir():
        return []
    dec = json.JSONDecoder()

    def load_cases(path: Path) -> list[list[Any]]:
        raw = path.read_text(encoding="utf-8")
        out, i = [], 0
        while i < len(raw):
            while i < len(raw) and raw[i].isspace():
                i += 1
            if i >= len(raw):
                break
            value, i = dec.raw_decode(raw, i)
            out.append(value)
        return out

    items: list[Item] = []
    for src_path in sorted(progs.glob("*.py")):
        if len(items) >= limit:
            break
        name = src_path.stem
        if name.endswith("_test"):
            continue
        case_path = cases / f"{name}.json"
        if not case_path.is_file():
            continue
        rows = load_cases(case_path)
        if len(rows) < 3:
            continue
        source = src_path.read_text(encoding="utf-8")
        visible = rows[:2]

        def run(source=source, name=name, visible=visible) -> dict[str, Any]:
            import shutil
            import tempfile as _tf

            from canonical.swe_kernel.angelic_oe_synthesizer_v1 import repair_file_angelic_oe

            root = Path(_tf.mkdtemp(prefix=f"qb_{name}_"))
            try:
                (root / f"{name}.py").write_text(source, encoding="utf-8")
                lines = [f"from {name} import {name}", "", ""]
                for idx, (args, expected) in enumerate(visible):
                    lines.append(f"def test_case_{idx}():")
                    lines.append(f"    assert {name}(*{args!r}) == {expected!r}")
                    lines.append("")
                (root / f"test_{name}.py").write_text("\n".join(lines), encoding="utf-8")
                result = repair_file_angelic_oe(root, f"{name}.py", f"test_{name}.py", timeout_s=25)
                return {"status": "REPAIRED" if result.get("repaired") else "NO_OE_SYNTHESIS_FOUND",
                        "reason": str(result.get("reason") or ""),
                        "source": result.get("patched_source") or ""}
            finally:
                shutil.rmtree(root, ignore_errors=True)

        def judge(payload: dict[str, Any], name=name, rows=rows) -> bool | None:
            candidate = payload.get("source") if isinstance(payload, dict) else ""
            if not isinstance(candidate, str) or not candidate.strip():
                return None
            fn = _load_function(candidate, name)
            if fn is None:
                return False
            try:
                return all(fn(*args) == expected for args, expected in rows)
            except Exception:
                return False

        items.append(Item("repair_hidden", name, f"repair {name}", run, judge,
                          note="QuixBugs through the hidden general OE synthesizer"))
    return items


AXES: dict[str, Callable[[Path, int], list[Item]]] = {
    "greenfield": _human_eval_items,
    "repair": _quixbugs_items,
    "math_prose": _gsm8k_items,
    "repair_hidden": _quixbugs_hidden_items,
}


def _run_isolated(item: Item, timeout: float, mem_mb: int) -> tuple[Any, bool, float, str]:
    """Run one item in a forked child with a wall-clock budget and an address-space cap.

    Both limits are load-bearing. The repair engine's version-space enumeration has no internal
    budget: on QuixBugs `knapsack` it exhausts RAM and takes the whole harness with it, and on
    `bitcount` it never returns. A meter that can be killed by the thing it measures reports
    nothing, and a hang silently becomes "no data" instead of "0".
    """
    read_fd, write_fd = os.pipe()
    started = time.perf_counter()
    pid = os.fork()
    if pid == 0:  # child
        try:
            os.close(read_fd)
            os.setsid()
            import resource

            limit = mem_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
            payload, why = _call_with_budget(item.run, timeout)
            passed: bool | None = None
            detail = ""
            if why != "TIMEOUT":
                try:
                    passed = item.judge(payload)
                except BaseException as exc:  # noqa: BLE001 - the child must always report
                    detail = f"JUDGE:{type(exc).__name__}:{exc}"[:200]
            status, reason = _status_text(payload)
            record = {"payload_found": payload is not None, "passed": passed,
                      "timed_out": why == "TIMEOUT", "status": status,
                      "reason": reason or why, "detail": detail}
            os.write(write_fd, json.dumps(record).encode("utf-8")[:65536])
        except BaseException as exc:  # noqa: BLE001
            try:
                os.write(write_fd, json.dumps({"payload_found": False, "passed": None,
                                               "timed_out": False, "status": "",
                                               "reason": f"CHILD_{type(exc).__name__}",
                                               "detail": str(exc)[:200]}).encode("utf-8")[:65536])
            except BaseException:
                pass
        finally:
            os._exit(0)

    os.close(write_fd)
    chunks: list[bytes] = []
    deadline = started + timeout + 5.0
    os.set_blocking(read_fd, False)
    exited = False
    while True:
        try:
            chunk = os.read(read_fd, 65536)
            if not chunk:
                break
            chunks.append(chunk)
        except BlockingIOError:
            pass
        done, _ = os.waitpid(pid, os.WNOHANG)
        if done:
            exited = True
            # drain whatever is left in the pipe
            while True:
                try:
                    chunk = os.read(read_fd, 65536)
                    if not chunk:
                        break
                    chunks.append(chunk)
                except BlockingIOError:
                    break
            break
        if time.perf_counter() > deadline:
            break
        time.sleep(0.01)
    os.close(read_fd)
    elapsed = (time.perf_counter() - started) * 1000.0
    if not exited:
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except OSError:
            pass
        try:
            os.waitpid(pid, 0)
        except OSError:
            pass
    record: dict[str, Any] = {}
    if chunks:
        try:
            record = json.loads(b"".join(chunks).decode("utf-8"))
        except Exception:
            record = {}
    status = str(record.get("status") or "")
    if not record:
        return None, True, elapsed, status
    if record.get("timed_out"):
        return None, True, elapsed, status
    if record.get("reason") == "CHILD_MemoryError":
        return None, False, elapsed, "MEMORY_EXHAUSTED"
    return record, False, elapsed, status



STATE_DIR = ROOT / "canonical" / "astra_runtime" / "tmp"


def _snapshot_state() -> dict[str, tuple[str, str]]:
    """Copy the runtime's mutable cache/ledger files aside.

    Opening the model writes hot-tier caches and a routing ledger into tracked paths. A meter that
    mutates the tree it is measuring contaminates the next measurement (and the next commit), so the
    run puts every file back exactly as it found it and says so. This was found by running the meter:
    five tracked files under canonical/astra_runtime/tmp came back modified.
    """
    import shutil

    snapshot: dict[str, tuple[str, str]] = {}
    if not STATE_DIR.is_dir():
        return snapshot
    backup = Path(tempfile.mkdtemp(prefix="meter_state_"))
    for path in sorted(STATE_DIR.iterdir()):
        if not path.is_file():
            continue
        try:
            saved = backup / path.name
            shutil.copy2(path, saved)
            snapshot[path.name] = (str(saved), str(path.stat().st_mtime_ns))
        except OSError:
            continue
    return snapshot


def _restore_state(snapshot: dict[str, tuple[str, str]]) -> list[str]:
    import shutil

    touched: list[str] = []
    for name, (saved, mtime) in snapshot.items():
        path = STATE_DIR / name
        try:
            if not path.is_file() or str(path.stat().st_mtime_ns) != mtime:
                shutil.copy2(saved, path)
                touched.append(name)
        except OSError:
            continue
    return touched


def measure(axis: str, data_root: Path, limit: int, timeout: float, mem_mb: int = 2048) -> list[Result]:
    items = AXES[axis](data_root, limit)
    results: list[Result] = []
    for item in items:
        record, timed_out, elapsed, status = _run_isolated(item, timeout, mem_mb)
        outcome = TIMEOUT
        reason = ""
        detail = ""
        if isinstance(record, dict):
            passed = record.get("passed")
            outcome = ERROR if str(record.get("reason", "")).startswith("CHILD_") else _classify(
                {"status": record.get("status"), "reason": record.get("reason")}, passed, False
            )
            if str(record.get("reason")) == "MEMORY_EXHAUSTED":
                outcome, reason = ERROR, "MEMORY_EXHAUSTED"
            else:
                reason = str(record.get("reason") or "")
            detail = str(record.get("detail") or "")
        results.append(Result(axis, item.item_id, outcome, round(elapsed, 1), status, reason, detail))
        print(f"  {axis:11s} {item.item_id:26s} {outcome:8s} {elapsed:8.1f} ms  {(status + ' ' + reason).strip()[:80]}", flush=True)
    return results


def summarise(results: Iterable[Result]) -> dict[str, Any]:
    rows = list(results)
    total = len(rows)
    if not total:
        return {"items": 0}
    count = {kind: sum(1 for r in rows if r.outcome == kind) for kind in (PASS, WRONG, REFUSED, TIMEOUT, ERROR)}
    covered = sum(1 for r in rows if r.outcome in COVERED_STATUSES)
    latencies = sorted(r.ms for r in rows)
    answered = count[PASS] + count[WRONG]
    return {
        "items": total,
        "outcomes": count,
        "coverage": round(covered / total, 4),
        "reach_given_coverage": round(answered / covered, 4) if covered else 0.0,
        "soundness": round(count[PASS] / answered, 4) if answered else None,
        "pass_at_1": round(count[PASS] / total, 4),
        "product_check": round((covered / total) * ((answered / covered) if covered else 0.0) *
                               ((count[PASS] / answered) if answered else 0.0), 4),
        "silent_wrong_rate": round(count[WRONG] / total, 4),
        "timeout_rate": round(count[TIMEOUT] / total, 4),
        "p50_ms": latencies[len(latencies) // 2],
        "p95_ms": latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--axis", default="all", choices=["all", *AXES])
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--timeout", type=float, default=30.0, help="hard wall clock per item, seconds")
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--mem-mb", type=int, default=2048, help="address space cap per item")
    parser.add_argument("--print-fetch", action="store_true")
    args = parser.parse_args(argv)

    if args.print_fetch:
        print(FETCH)
        return 0

    snapshot = _snapshot_state()
    axes = list(AXES) if args.axis == "all" else [args.axis]
    payload: dict[str, Any] = {
        "schema": "BRAIN_EXTERNAL_CAPABILITY_METER_V1",
        "authority": "NONE__SANDBOX_MEASUREMENT_NOT_A_LEADERBOARD_SCORE",
        "data_root": str(args.data_root),
        "timeout_s": args.timeout,
        "axes": {},
    }
    for axis in axes:
        print(f"\n== {axis}")
        results = measure(axis, args.data_root, args.limit, args.timeout, args.mem_mb)
        if not results:
            print(f"  (no data: run with --print-fetch, then clone into {args.data_root})")
            continue
        payload["axes"][axis] = {
            "summary": summarise(results),
            "items": [r.__dict__ for r in results],
        }

    print("\n## summary")
    print(f"{'axis':12s} {'n':>4s} {'cover':>7s} {'reach':>7s} {'sound':>7s} {'pass@1':>7s} {'wrong':>7s} {'to':>6s} {'p50ms':>8s}")
    for axis, block in payload["axes"].items():
        summary = block["summary"]
        print(f"{axis:12s} {summary['items']:4d} {summary['coverage']:7.3f} "
              f"{summary['reach_given_coverage']:7.3f} {str(summary['soundness']):>7s} "
              f"{summary['pass_at_1']:7.3f} {summary['silent_wrong_rate']:7.3f} "
              f"{summary['timeout_rate']:6.3f} {summary['p50_ms']:8.1f}")

    touched = _restore_state(snapshot)
    if touched:
        print(f"\nstate restored after the run ({len(touched)} file(s) the runtime had rewritten): "
              f"{', '.join(touched[:4])}{' ...' if len(touched) > 4 else ''}")
    payload["state_files_restored"] = touched

    if args.json:
        args.json.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
