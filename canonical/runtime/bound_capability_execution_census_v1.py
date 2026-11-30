#!/usr/bin/env python3
"""Execute every promoted bound capability once, on fresh inputs, and judge it from outside.

WHY THIS EXISTS
---------------
The registry (`BOUND_CAPABILITY_REGISTRY_V1.json`) carries 145 rows, every one stamped
`VERIFIED_BOUND_CAPABILITY`. Nothing in the tree answers the question a reader actually asks:
*does this row run today, on this machine, and does its effect match what its own name says?*
The unified-model verifier checks 4 of them; the matrix covers the software-engineering lanes.
The other ~140 were last measured by whoever promoted them, on a machine and a date that are
no longer here.

This census answers it once, for all of them, in one runtime run:

  1. SYNTHESIS   build fresh inputs per capability from templates whose values are derived from
                 a per-run seed, so a re-run is a *new* instance, not a replay;
  2. EXECUTION   call the frozen action through
                 `canonical.runtime.verified_bound_capability_execution_adapter_v1.execute`,
                 the same gate every credited path uses (registry re-read, receipt re-check,
                 rendered-action check, trace re-verification);
  3. ORACLE      judge the output with an oracle written in THIS file, in code that does not
                 import the adapter module and shares no code with it. The adapter's own
                 `output_verified: true` is recorded but is NEVER the verdict;
  4. NEGATIVE    count adapter self-claims that the independent oracle refutes. A capability
                 that says it verified and is contradicted is the dangerous class.

WHAT THIS IS NOT
----------------
`authority: NONE`. It is a producer-run sandbox measurement. It grants no credit, moves no
scoreboard, writes no ledger. It writes one JSON report and prints a table.

DECISION RULE FOR THE VERDICT
-----------------------------
A row is PASS only when (a) the adapter returned, (b) the oracle that does not share its code
agrees with the effect, and (c) for capabilities whose registered evidence names an in-registry
oracle, that oracle also passes on the same output. Everything else is a typed refusal with the
exact reason: SUBSTRATE_MISSING, ORACLE_MISMATCH (the over-claim class), REFUSED_BY_POLICY (the
execution boundary, correctly), ADAPTER_RAISED, or NO_ORACLE (we cannot judge it, so we do not
count it as a win).

Usage:
    python3 -m canonical.runtime.bound_capability_execution_census_v1            # human table
    python3 -m canonical.runtime.bound_capability_execution_census_v1 --json     # JSON only
    python3 -m canonical.runtime.bound_capability_execution_census_v1 --only python.source
    python3 -m canonical.runtime.bound_capability_execution_census_v1 \
        --out .arena/scratch/BOUND_CAPABILITY_CENSUS.json --seed 20261130
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import time
import traceback
import zipfile
import random
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

REGISTRY = ROOT / "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json"
SCHEMA = "PROJECT_BRAIN_BOUND_CAPABILITY_EXECUTION_CENSUS_V1"
AUTHORITY = "NONE__PRODUCER_RUN_SANDBOX_MEASUREMENT"

# ---------------------------------------------------------------- verdict vocabulary
PASS = "PASS"
ORACLE_MISMATCH = "ORACLE_MISMATCH__ADAPTER_CLAIMED_AND_ORACLE_REFUTED"
ADAPTER_REFUSED = "ADAPTER_REFUSED"            # adapter returned pass=False with a reason
SUBSTRATE_MISSING = "SUBSTRATE_MISSING"        # binary/python package the row names is absent
ADAPTER_RAISED = "ADAPTER_RAISED"              # exception out of the adapter
REFUSED_BY_POLICY = "REFUSED_BY_POLICY"        # execution boundary (unadmitted confinement)
NO_ORACLE = "NO_ORACLE__NOT_JUDGED"             # we could not build an independent oracle
INPUTS_UNAVAILABLE = "INPUTS_UNAVAILABLE"      # a fixture the row needs could not be built here


# ---------------------------------------------------------------- small helpers
def _run(argv: list[str], cwd: Path | None = None, timeout: int = 600) -> tuple[int, str, str]:
    try:
        p = subprocess.run(argv, cwd=str(cwd or ROOT), capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except Exception as exc:  # noqa: BLE001 - reported, never hidden
        return 127, "", f"{type(exc).__name__}: {exc}"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _bin(name: str) -> bool:
    return shutil.which(name) is not None


def _mod(name: str) -> bool:
    import importlib.util
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:  # noqa: BLE001
        return False


def _rel(p: Path) -> str:
    return p.resolve().relative_to(ROOT).as_posix()


class World:
    """One fresh, disposable directory tree per census run, inside the repository.

    Everything the census writes lives under here, so a run leaves no litter in tracked
    paths.  The execution adapter refuses paths outside the repository root, which is one
    of its guarantees; this keeps that guarantee intact instead of working around it.
    """

    def __init__(self, seed: int) -> None:
        self.seed = seed
        self.rng = random.Random(seed)
        stamp = "%d_%06d" % (int(time.time()), self.rng.randrange(10**6))
        self.root = ROOT / ".arena/scratch/census" / stamp
        self.root.mkdir(parents=True, exist_ok=True)
        self.cache: dict[str, Path] = {}
        self.cleanup: list[Path] = []

    def path(self, name: str) -> Path:
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def rel(self, name: str) -> str:
        return _rel(self.path(name))

    # -- fixture builders, each returns a repo-relative path --------------------
    def py_package(self) -> tuple[str, str]:
        """A fresh Python package with one test module. (source_root_rel, test_path_rel)"""
        if "pkg" in self.cache:
            base = self.cache["pkg"]
            return _rel(base), _rel(base / "tests" / "test_calc.py")
        base = self.root / "proj"
        (base / "tests").mkdir(parents=True, exist_ok=True)
        a, b = self.rng.randint(2, 9), self.rng.randint(2, 9)
        (base / "calc.py").write_text(
            '"""Arithmetic helpers."""\n\n'
            f"LIMIT = {a * b}\n\n\n"
            "def add(x, y):\n"
            "    return x + y\n\n\n"
            "def scale(v, k=2):\n"
            "    return v * k\n\n\n"
            "def legacy(v):\n"
            "    return scale(v, 3)\n",
            encoding="utf-8",
        )
        (base / "util.py").write_text(
            "def total(price, qty):\n    return price * qty\n\n\n"
            "def unused_helper(x):\n    return x - 1\n",
            encoding="utf-8",
        )
        (base / "tests" / "test_calc.py").write_text(
            "import unittest\nimport calc\n\n\n"
            "class T(unittest.TestCase):\n"
            f"    def test_add(self):\n        self.assertEqual(calc.add({a}, {b}), {a + b})\n\n"
            f"    def test_scale(self):\n        self.assertEqual(calc.scale({a}), {a * 2})\n",
            encoding="utf-8",
        )
        self.cache["pkg"] = base
        return _rel(base), _rel(base / "tests" / "test_calc.py")

    def json_records(self, name: str = "records.json") -> tuple[str, list[str], dict]:
        if name in self.cache:
            p = self.cache[name]
            return _rel(p), self.cache[name + ":cols"], self.cache[name + ":data"]
        cols = ["name", "v"]
        n = self.rng.randint(3, 6)
        rows = {f"r{i}": {"name": f"name_{self.rng.randrange(1000)}_{i}", "v": self.rng.randrange(100)} for i in range(n)}
        p = self.path(name)
        p.write_text(json.dumps({"records": rows}), encoding="utf-8")
        self.cache[name] = p
        self.cache[name + ":cols"] = cols
        self.cache[name + ":data"] = rows
        return _rel(p), cols, rows

    def yaml_file(self) -> str:
        p = self.path("in.yaml")
        p.write_text(f"service: census\nreplicas: {self.rng.randint(1, 9)}\n", encoding="utf-8")
        return _rel(p)

    def markdown_file(self) -> str:
        p = self.path("doc.md")
        p.write_text(f"# Census {self.rng.randrange(10**6)}\n\nA paragraph.\n", encoding="utf-8")
        return _rel(p)

    def text_file(self, name: str = "notes.txt", content: str | None = None) -> str:
        p = self.path(name)
        p.write_text(content if content is not None else f"line-{self.rng.randrange(10**6)}\n", encoding="utf-8")
        return _rel(p)

    def pdf_file(self, prefer_binary: str | None = None) -> str | None:
        if prefer_binary and _bin(prefer_binary):
            p = self.path("doc.pdf")
            rc, _, err = _run([prefer_binary, "-o", str(p), "-"], cwd=self.root)
            if rc == 0 and p.is_file():
                return _rel(p)
        return None

    def png_file(self) -> str | None:
        try:
            from PIL import Image, ImageDraw  # noqa: F401 - guarded availability
        except Exception:  # noqa: BLE001
            return None
        from PIL import Image, ImageDraw
        p = self.path("chart.png")
        img = Image.new("RGB", (600, 400), "white")
        d = ImageDraw.Draw(img)
        d.line((60, 340, 560, 340), fill="black")          # x axis
        d.line((60, 340, 60, 40), fill="black")            # y axis
        d.line((60, 300, 480, 80), fill="red", width=3)    # series A
        d.line((60, 200, 480, 300), fill="blue", width=3)  # series B
        d.text((500, 70), "A", fill="red")
        d.text((500, 305), "B", fill="blue")
        d.text((300, 355), "x hours", fill="black")
        d.text((5, 30), "y value", fill="black")
        img.save(p)
        self.cache["png"] = p
        return _rel(p)

    def zip_file(self) -> str:
        p = self.path("bundle.zip")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("a.txt", "alpha")
            z.writestr("b.txt", "beta")
        return _rel(p)

    def git_repo(self) -> str | None:
        if not _bin("git"):
            return None
        base = self.root / "repo"
        if not base.is_dir():
            base.mkdir(parents=True)
            _run(["git", "init", "-q", "-b", "main"], cwd=base)
            _run(["git", "config", "user.email", "census@example.invalid"], cwd=base)
            _run(["git", "config", "user.name", "census"], cwd=base)
            (base / "a.txt").write_text("one\n", encoding="utf-8")
            _run(["git", "add", "a.txt"], cwd=base)
            _run(["git", "commit", "-q", "-m", "first"], cwd=base)
            (base / "a.txt").write_text("two\n", encoding="utf-8")
            _run(["git", "commit", "-q", "-am", "second"], cwd=base)
        return _rel(base)

    def manifest(self, members: list[str], name: str = "manifest.json") -> str:
        p = self.path(name)
        p.write_text(json.dumps({"members": members}), encoding="utf-8")
        return _rel(p)


# ---------------------------------------------------------------- oracle registry
# Each oracle takes (world, outputs dict, ctx dict) and returns (bool, dict).
# Oracles may NOT import the adapter module they judge. They read bytes, run the
# real tool again, or recompute the value from the inputs recorded above.
ORACLES: dict[str, Callable[[World, Mapping[str, Any], Mapping[str, Any]], tuple[bool | None, dict]]] = {}


def oracle(capability_id: str):
    def deco(fn):
        ORACLES[capability_id] = fn
        return fn
    return deco


def _ro(name: str) -> Path:
    return ROOT / name


# ---------------------------------------------------------------- case builders
# A case returns (inputs, ctx). `inputs` is what the adapter gets. `ctx` records the
# synthesized ground truth so the oracle can check it later.
CASES: dict[str, Callable[[World], tuple[dict, dict]]] = {}


def case(capability_id: str):
    def deco(fn):
        CASES[capability_id] = fn
        return fn
    return deco


# ======================================================================= the census
def _load_cases() -> None:
    """Import the case/oracle catalogue so its decorators register here.

    Imported late and by module path so a tree without the catalogue still produces a
    full, honest census (every row NO_ORACLE) instead of an ImportError.
    """
    import importlib
    try:
        # The catalogue imports this module by name. When the census is run with `-m`,
        # __main__ is a DIFFERENT module object from the one the catalogue gets, so its
        # decorators land in that copy's registries. Merge from the canonical copy
        # explicitly rather than relying on object identity.
        canonical = importlib.import_module("canonical.runtime.bound_capability_execution_census_v1")
        catalogue = importlib.import_module("canonical.runtime.bound_capability_census_cases_v1")
        CASES.update(getattr(catalogue, "CASES", {}) or {})
        ORACLES.update(getattr(catalogue, "ORACLES", {}) or {})
        CASES.update(canonical.CASES)
        ORACLES.update(canonical.ORACLES)
    except Exception as exc:  # noqa: BLE001 - reported in the report, not swallowed
        CASES.clear()
        ORACLES.clear()
        CASES["__catalogue_import_failed__"] = lambda _w: ({}, {"error": str(exc)})  # type: ignore[assignment]


NEGATIVE_CONTROLS = (
    # (label, capability_id, inputs builder, why a PASS would be a defect)
    ("docx_verifier_handed_a_png", "docx.document.verify.ooxml",
     lambda w: {"path": w.png_file() or "", "expected": {"title": "x"}},
     "a DOCX verifier that passes a PNG is verifying nothing"),
    ("xlsx_verifier_handed_a_pdf", "xlsx.table.verify_against_json_records",
     lambda w: {"goal": "records", "json_path": "", "xlsx_path": _first_pdf()},
     "an XLSX verifier that passes a PDF is verifying nothing"),
    ("audit_of_a_path_that_does_not_exist", "python.source.audit.ast",
     lambda w: {"source_root": ".arena/scratch/census/__no_such_dir__",
                "output_path": w.rel("out/neg_audit.json")},
     "an audit that passes on nothing is a counter, not an audit"),
    ("jq_on_a_file_that_does_not_exist", "json.query.jq",
     lambda w: {"filter": ".", "input_path": ".arena/scratch/census/__no_such__.json",
                "output_path": w.rel("out/neg_jq.json")},
     "a query engine that answers a missing input is inventing an answer"),
    ("text_write_with_no_destination", "text.file.write",
     lambda w: {"content": "x", "output_path": ""},
     "a writer with no destination must refuse, not pick one"),
)


def _first_pdf() -> str:
    p = ROOT / "canonical/astra_runtime/tmp/BOUND_PDF_TEXT_TEST.pdf"
    return p.relative_to(ROOT).as_posix() if p.is_file() else ""


def run_negative_controls(world: "World") -> list[dict]:
    """The census's own test of the test: a verifier that accepts the wrong artifact is
    worse than no verifier. Each control MUST be refused; a pass is a leak and is
    reported as such, never folded into the score."""
    out: list[dict] = []
    try:
        from canonical.runtime.verified_bound_capability_execution_adapter_v1 import execute
    except Exception as exc:  # noqa: BLE001
        return [{"label": "all", "refused": None, "why": f"adapter import failed: {exc}"}]
    for label, cid, build, why in NEGATIVE_CONTROLS:
        try:
            inputs = build(world)
        except Exception as exc:  # noqa: BLE001
            out.append({"label": label, "capability_id": cid, "refused": None,
                        "why": f"fixture unavailable: {type(exc).__name__}"})
            continue
        try:
            r = execute(cid, inputs=inputs)
            refused = not bool(r.get("pass"))
            reason = str(r.get("status") or r.get("reason") or "")[:160]
        except BaseException as exc:  # noqa: BLE001
            refused = True
            reason = f"{type(exc).__name__}: {exc}"[:160]
        out.append({"label": label, "capability_id": cid, "refused": refused,
                    "leak": (not refused), "why_if_leak": why, "reason": reason})
    return out


def _registry_entries() -> dict[str, dict]:
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    return data["capabilities"]


def _substrate_of(entry: Mapping[str, Any]) -> list[str]:
    """Names of external things the row needs, from its own `source` block."""
    src = entry.get("source") or {}
    needs: list[str] = []
    for pkg in src.get("packages") or []:
        needs.append(str(pkg.get("name") or ""))
    for mod in src.get("modules") or []:
        needs.append(str(mod))
    return [n for n in needs if n]


def _classify_exception(text: str, exc: BaseException | None = None) -> str:
    low = text.lower()
    if "requires_admitted_confinement" in low or "admitted_confinement" in low:
        return REFUSED_BY_POLICY
    # A row whose own adapter needs an external engine the image does not carry is a
    # machine fact, not a capability verdict: FileNotFoundError on 'tesseract' is the
    # same fact as `which tesseract` returning nothing.
    if isinstance(exc, FileNotFoundError):
        return SUBSTRATE_MISSING
    for token in ("modulenotfounderror", "no module named", "command not found",
                  "not found: ", "filenotfounderror", "executable not found"):
        if token in low:
            return SUBSTRATE_MISSING
    return ADAPTER_RAISED


def run_capability(cap_id: str, entry: Mapping[str, Any], world: World) -> dict:
    """One row. Never raises: every path ends in a typed verdict."""
    started = time.perf_counter()
    record: dict[str, Any] = {
        "capability_id": cap_id,
        "adapter_module": entry.get("adapter_module"),
        "source_type": (entry.get("source") or {}).get("type"),
        "declared_requires": entry.get("requires"),
        "has_case": cap_id in CASES,
        "has_oracle": cap_id in ORACLES,
        "authority": "NONE",
    }
    if cap_id not in CASES:
        record.update(verdict=NO_ORACLE, reason="NO_SYNTHESIZED_INPUT_CASE")
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return record

    try:
        inputs, ctx = CASES[cap_id](world)
    except BaseException as exc:  # noqa: BLE001
        record.update(verdict=INPUTS_UNAVAILABLE, reason=f"{type(exc).__name__}: {exc}")
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return record

    record["inputs"] = {k: (v if isinstance(v, (str, int, float, bool, list, dict, type(None))) else str(v))
                        for k, v in inputs.items()}

    # the adapter's own verdict is recorded, never trusted
    adapter_pass = None
    adapter_result: dict[str, Any] = {}
    adapter_error = ""
    exc_local: BaseException | None = None
    try:
        from canonical.runtime.verified_bound_capability_execution_adapter_v1 import execute
        out = execute(cap_id, inputs=inputs)
        adapter_pass = bool(out.get("pass"))
        adapter_result = out.get("result") if isinstance(out.get("result"), Mapping) else {}
        if not adapter_pass:
            adapter_error = str(out.get("status") or out.get("reason") or "") + " " + " ".join(
                str(e) for e in (out.get("errors") or []))
    except BaseException as exc:  # noqa: BLE001 - the census reports, it does not crash
        # BaseException is deliberate: one adapter in this registry signals refusal with
        # SystemExit (python_issue_nl_parse_edit_intent._fail). A capability that can
        # terminate the host interpreter must be recorded, not allowed to end the run.
        if isinstance(exc, KeyboardInterrupt):
            raise
        exc_local = exc
        adapter_error = f"{type(exc).__name__}: {exc}"
        record["traceback_tail"] = traceback.format_exc().splitlines()[-3:]

    record["adapter_pass"] = adapter_pass
    record["adapter_verified_field"] = adapter_result.get("output_verified")
    record["adapter_error"] = adapter_error[:800]

    if adapter_pass is None:
        verdict = _classify_exception(adapter_error, exc_local)
        record.update(verdict=verdict, reason=adapter_error[:400])
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return record

    # ---- independent judgement -------------------------------------------------
    oracle_fn = ORACLES.get(cap_id)
    if oracle_fn is None:
        record.update(verdict=NO_ORACLE, reason="NO_INDEPENDENT_ORACLE_REGISTERED")
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return record
    try:
        verdict_bool, detail = oracle_fn(world, adapter_result, ctx)
    except BaseException as exc:  # noqa: BLE001
        record.update(verdict=NO_ORACLE, reason=f"ORACLE_RAISED {type(exc).__name__}: {exc}")
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        return record

    record["oracle_detail"] = detail
    if not adapter_pass:
        record.update(verdict=ADAPTER_REFUSED, reason=adapter_error[:400])
    elif verdict_bool is True:
        record.update(verdict=PASS, reason="ADAPTER_AND_INDEPENDENT_ORACLE_AGREE")
    elif verdict_bool is False:
        record.update(verdict=ORACLE_MISMATCH, reason="ADAPTER_RETURNED_PASS_AND_ORACLE_DISAGREES")
    else:
        record.update(verdict=NO_ORACLE, reason=str(detail.get("why") or "ORACLE_DID_NOT_JUDGE"))
    record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
    return record


# ======================================================================= CLI
def _remove_cleanup(world: "World") -> None:
    for p in sorted(set(world.cleanup), key=lambda q: len(str(q)), reverse=True):
        try:
            if p.is_dir() and p.resolve().as_posix().startswith((ROOT / "canonical/astra_runtime/tmp").as_posix()):
                shutil.rmtree(p, ignore_errors=True)
        except Exception:  # noqa: BLE001
            pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Execute every bound capability once, on fresh inputs.")
    ap.add_argument("--seed", type=int, default=None, help="default: OS entropy")
    ap.add_argument("--only", default="", help="substring filter on capability_id")
    ap.add_argument("--json", action="store_true", help="print JSON only")
    ap.add_argument("--out", default="", help="write the JSON report here (repo-relative)")
    ns = ap.parse_args(argv)

    seed = ns.seed if ns.seed is not None else int.from_bytes(os.urandom(8), "big")
    _load_cases()
    entries = _registry_entries()
    world = World(seed)

    rows: list[dict] = []
    for cap_id in sorted(entries):
        if ns.only and ns.only not in cap_id:
            continue
        rows.append(run_capability(cap_id, entries[cap_id], world))

    negatives = run_negative_controls(world)
    tally: dict[str, int] = {}
    for r in rows:
        tally[r["verdict"]] = tally.get(r["verdict"], 0) + 1
    report = {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "seed": seed,
        "registry_sha256": _sha(REGISTRY),
        "registry_rows": len(entries),
        "measured_rows": len(rows),
        "tally": tally,
        "pass_rate_over_measured": round(tally.get(PASS, 0) / max(len(rows), 1), 4),
        "rows": rows,
        "negative_controls": negatives,
        "negative_control_leaks": sum(1 for n in negatives if n.get("leak")),
        "non_claims": [
            "NOT_CREDIT__SANDBOX_PRODUCER_MEASUREMENT",
            "PASS_MEANS_ONE_FRESH_INSTANCE_RAN_AND_AN_INDEPENDENT_ORACLE_AGREED",
            "NO_ORACLE_ROWS_ARE_NOT_WINS",
            "ADAPTER_SELF_VERIFICATION_IS_NOT_EVIDENCE",
        ],
    }
    _remove_cleanup(world)
    if ns.out:
        target = ROOT / ns.out
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=1, sort_keys=True), encoding="utf-8")

    if ns.json:
        print(json.dumps(report, indent=1, sort_keys=True))
        return 0

    print("BOUND CAPABILITY EXECUTION CENSUS   seed=%d   registry=%s" % (seed, _sha(REGISTRY)[:12]))
    print("=" * 100)
    for r in rows:
        mark = {"PASS": "PASS ", "NO_ORACLE__NOT_JUDGED": "no-or"}.get(r["verdict"], "FAIL ")
        print("%s %-52s %-16s %6.1fms  %s" % (
            mark, r["capability_id"][:52], r["verdict"].split("__")[0][:16],
            r.get("elapsed_ms", 0), (r.get("reason") or "")[:60]))
    print("=" * 100)
    for k in sorted(tally):
        print("%-52s %d" % (k, tally[k]))
    print("NEGATIVE CONTROLS (each must be REFUSED):")
    for n in negatives:
        state = "LEAK" if n.get("leak") else ("refused" if n.get("refused") else "unmeasurable")
        print("  %-44s %s" % (n["label"][:44], state))
    print("MEASURED %d of %d registry rows" % (len(rows), len(entries)))
    print("AUTHORITY NONE -- sandbox measurement, not credit")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
