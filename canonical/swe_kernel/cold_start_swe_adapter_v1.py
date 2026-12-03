#!/usr/bin/env python3
"""Cold-Start SWE Adapter (`cold_start_swe_adapter_v1`).

The bottleneck this removes
---------------------------
`UnifiedModel.solve_swe_repo_native` needs `(repo_root, test_targets, candidate_files)`.
A person (and every real benchmark) supplies `(repository, natural-language issue)`. That
gap is why PR #7080's measured SWE-bench Pro V2 Hard-51 result is **0/51**: not a failure
of repair, a failure of *reaching* repair. Nothing is learned from a goal the system
cannot even phrase to itself.

What this does, in the §9.1 order (Goal -> Scan -> Recall -> Acquire -> Act -> Verify)
------------------------------------------------------------------------------
1. **Goal.** Keep the issue text whole. It is the fixed point everything is measured against.
2. **Scan.** Walk the repository: test files, source files, the test framework actually used,
   the newest/noisiest artifacts. This is the same information a person gets from `ls` and
   `git status`, obtained by reading, not by guessing.
3. **Bind.** Choose `test_targets` and `candidate_files` by *evidence*:
      * targets  <- files named by the issue's own DRT contract (the zero-model
                    `ExecutableSpecContract` compiler the five-organ kernel exposes
                    as `compile_issue`), then files whose names match the issue's own
                    nouns, then test files that import a symbol the issue names, then
                    every test file (bounded);
      * candidates <- files that define a symbol the tests import and the issue names,
                    then files the targets import, then every source file ranking by
                    issue-term overlap.
   No model. Term overlap and import graphs only.
4. **Act & verify.** Recall the nearest own-verified repairs from the JIT index
   (A3, instant learning at the door), hand the bound inputs plus those recalled
   demonstrations to `solve_swe_repo_native`, and — only after its lanes are
   exhausted — give the computed monoid-identity-injection lane (A2) one
   runner-verified chance. Everything stays honest about failure (`FAIL_CLOSED`
   with a named missing fact); nothing guesses green.
5. **Refuse honestly.** With no test file, there is no oracle, so there is no verification,
   so there is no repair. That returns `FAIL_CLOSED: NO_ORACLE_TARGET` rather than a patch
   nobody can check. This is the largest single honesty constraint in the module.

Every result reports `model_calls: 0` and the evidence used to bind, so a wrong binding is
inspectable rather than mysterious (§11: separate verified / unverified / failed).
"""
from __future__ import annotations

import ast
import hashlib
import json
import pathlib
import re
from typing import Any, Iterable, Mapping, Sequence

SCHEMA = "COLD_START_SWE_ADAPTER_V1"
AUTHORITY = "NONE_SANDBOX"

_SKIP_PARTS = frozenset({
    ".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", ".venv", "venv", "build", "dist", ".tox", ".nox",
})

_STOPWORDS = frozenset(
    """
    a an the is are was were be been being of in on at to for from by with without and or not
    no if then else when while this that these those it its as into about over under after
    before should would could can cannot does do did done has have had having we you they he
    she i me my our your their them us but so than too very just also only same such which who
    what where how why all any both each few more most other some there here use used using
    get gets got make makes made cause causes caused when where fix fixes fixed bug bugs issue
    error errors fail fails failed failure test tests testing expected expect actual instead
    instead return returns returned call calls called function functions method methods value
    values code file files line lines still instead currently always never must shall need
    needs needed want wants work works working broken breaks broke crash crashes crashed
    raises raise raised exception via per non none true false null undefined
    """.split()
)

_TEST_NAME_RE = re.compile(r"^(?:test_.*|.*_test)\.py$")


def _issue_contract(issue_text: str) -> dict[str, Any]:
    """Compile the issue with the instant-learning organ's DRT compiler.

    This is the zero-model, zero-weight ``ExecutableSpecContract`` lane that
    ``five_organ_kernel.compile_issue`` already exposes at the front door
    (``semantic_fm_jit_organ_v1.CompositionalDRTCompiler.compile_issue_to_contract``):
    named files, backticked symbols, fenced code, doctests, exception names,
    RFC/PEP references and behavioral constraint clauses, all regex/AST-derived.
    The cold-start path previously ignored it and rebound from raw stopword
    overlap alone, which is why the JIT organ never touched a repair.

    Fail-open by contract: any error yields an empty contract and binding falls
    back to the legacy lexical path unchanged. Never raises, never calls a model.
    """
    try:
        from canonical.runtime import semantic_fm_jit_organ_v1 as sem_organ

        contract = sem_organ.CompositionalDRTCompiler().compile_issue_to_contract(issue_text or "")
        return contract if isinstance(contract, dict) else {}
    except Exception:
        return {}


def _contract_terms(contract: Mapping[str, Any]) -> list[str]:
    """Extra salient terms a contract contributes beyond the raw issue words."""
    out: dict[str, None] = {}
    for sym in contract.get("target_symbols") or ():
        for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", str(sym)):
            lw = w.lower()
            if lw not in _STOPWORDS:
                out.setdefault(lw, None)
    for clause in contract.get("constraints") or ():
        for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", str(clause)):
            lw = w.lower()
            if lw not in _STOPWORDS:
                out.setdefault(lw, None)
    return sorted(out, key=lambda s: (-len(s), s))


def _issue_terms(issue_text: str) -> list[str]:
    """Salient terms from the issue, longest first (longer terms are more specific)."""
    words = re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", issue_text or "")
    seen: dict[str, None] = {}
    for w in words:
        lw = w.lower()
        if lw in _STOPWORDS:
            continue
        seen.setdefault(lw, None)
    return sorted(seen, key=lambda s: (-len(s), s))


def _repo_files(root: pathlib.Path, suffix: str = ".py") -> list[str]:
    out: list[str] = []
    for p in sorted(root.rglob(f"*{suffix}")):
        rel = p.relative_to(root)
        if any(part in _SKIP_PARTS for part in rel.parts):
            continue
        out.append(rel.as_posix())
    return out


def _is_test_path(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return bool(_TEST_NAME_RE.match(name)) or "/tests/" in f"/{rel}" or "/test/" in f"/{rel}"


def _imported_names(src: str) -> set[str]:
    """Names a module imports (`from x import a, b`) plus plain `import x` module stems."""
    out: set[str] = set()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                out.add(alias.name.split(".")[0])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                out.add(alias.name.split(".")[0])
    return out


def _defined_names(src: str) -> set[str]:
    out: set[str] = set()
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return out
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            out.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    out.add(t.id)
    return out


def _module_stem(rel: str) -> str:
    return rel.rsplit("/", 1)[-1][:-3] if rel.endswith(".py") else rel


# --------------------------------------------------------------------------------------
# A3 — JIT compounding wire: recall our own verified repairs, crystallize new ones.
#
# The instant-learning organs (semantic_fm_jit_organ_v1.InfiniGramFMIndex) were already
# built and already exposed at the front door; they were simply outside the solve path.
# Every verified repair at this door is indexed under the issue that demanded it, and
# every cold start first recalls the nearest verified repairs and feeds them to the
# spine as prior demonstrations (the same (name, defective, repaired) triples the
# spine's own crystallization path folds into its edit vocabulary). Retrieval is a
# suffix-array/tree-gram computation over our own verified history — zero model calls,
# zero network, zero stored parameters.
# --------------------------------------------------------------------------------------

def _jit_index_path(skill_store_path: str | pathlib.Path | None) -> pathlib.Path | None:
    if not skill_store_path:
        return None
    try:
        from canonical.runtime.memory_policy_v1 import can_read_memory

        if not can_read_memory():
            return None
        return pathlib.Path(str(skill_store_path) + ".jit_index.json")
    except Exception:
        return None


def _jit_recall(
    index_path: pathlib.Path | None, issue_text: str
) -> tuple[tuple[tuple[str, str, str], ...], dict[str, Any]]:
    """Nearest verified repairs to this issue, as prior-demonstration triples."""
    if index_path is None or not index_path.is_file():
        return (), {"documents": 0, "recalled": 0, "top_score": 0.0, "note": "NO_INDEX"}
    try:
        docs = json.loads(index_path.read_text(encoding="utf-8"))
        if not isinstance(docs, dict) or not docs:
            return (), {"documents": 0, "recalled": 0, "top_score": 0.0, "note": "EMPTY_INDEX"}
        from canonical.runtime import semantic_fm_jit_organ_v1 as sem_organ

        fm = sem_organ.InfiniGramFMIndex()
        for did, row in docs.items():
            fm.add_document(str(did), str((row or {}).get("text") or ""))
        fm.build()
        hits = [(did, float(sc)) for did, sc in fm.soft_match(issue_text, top_k=3) if float(sc) > 0.0]
        demos: list[tuple[str, str, str]] = []
        for did, _sc in hits[:2]:
            payload = (docs.get(did) or {}).get("payload") or {}
            if payload.get("defective") is not None and payload.get("repaired") is not None:
                demos.append((str(payload.get("name") or did), str(payload["defective"]), str(payload["repaired"])))
        return tuple(demos), {
            "documents": len(docs),
            "recalled": len(demos),
            "top_score": hits[0][1] if hits else 0.0,
            "note": "FM_TREEGRAM_SOFT_MATCH",
        }
    except Exception as exc:  # fail-open: recall never breaks the door
        return (), {"documents": 0, "recalled": 0, "top_score": 0.0,
                    "note": f"RECALL_ERROR:{type(exc).__name__}"}


def _jit_ingest(
    index_path: pathlib.Path | None,
    issue_text: str,
    snapshot: Mapping[str, str],
    root: pathlib.Path,
    lane_out: Mapping[str, Any] | None,
    keep_patch_applied: bool,
) -> dict[str, Any]:
    """Crystallize verified repairs into the JIT index. Only observed, verified pairs."""
    if index_path is None:
        return {"ingested": 0, "note": "NO_STORE_PATH"}
    try:
        from canonical.runtime.memory_policy_v1 import can_write_memory

        if not can_write_memory():
            return {"ingested": 0, "note": "MEMORY_POLICY_NO_WRITE"}
    except Exception:
        return {"ingested": 0, "note": "MEMORY_POLICY_UNKNOWN"}
    pairs: list[tuple[str, str, str]] = []
    if lane_out is not None:
        rel = str((lane_out.get("edit") or {}).get("file") or "")
        before = snapshot.get(rel)
        if before is not None and lane_out.get("patched_source"):
            pairs.append((_module_stem(rel), before, str(lane_out["patched_source"])))
    elif keep_patch_applied:
        for rel, before in sorted(snapshot.items()):
            fp = root / rel
            if not fp.is_file():
                continue
            try:
                after = fp.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if after != before:
                pairs.append((_module_stem(rel), before, after))
    if not pairs:
        return {"ingested": 0, "note": "NO_PATCHED_SOURCE_OBSERVED"}
    try:
        docs: dict[str, Any] = {}
        if index_path.is_file():
            loaded = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                docs = loaded
        added = 0
        for name, defective, repaired in pairs:
            did = hashlib.sha256(
                (issue_text + "\x00" + name + "\x00" + defective).encode("utf-8")
            ).hexdigest()[:16]
            if did in docs:
                continue
            docs[did] = {
                "text": f"{issue_text}\n{name}\n{defective[:400]}",
                "payload": {"name": name, "defective": defective, "repaired": repaired,
                            "issue": issue_text},
            }
            added += 1
        tmp = index_path.with_name(index_path.name + ".tmp")
        tmp.write_text(json.dumps(docs, sort_keys=True), encoding="utf-8")
        tmp.replace(index_path)
        return {"ingested": added, "note": "JIT_INDEX_UPDATED" if added else "ALREADY_KNOWN"}
    except Exception as exc:
        return {"ingested": 0, "note": f"INGEST_ERROR:{type(exc).__name__}"}


def _identity_lane(
    root: pathlib.Path, bound: Mapping[str, Any], timeout_s: float
) -> dict[str, Any] | None:
    """A2 last-resort computed lane: monoid-identity injection, verified by the
    project's own runner. Returns the accepted edit or None (fail-closed)."""
    try:
        from canonical.swe_kernel import identity_injection_lane_v1 as lane

        return lane.attempt(
            root,
            list(bound.get("test_targets") or ()),
            list(bound.get("candidate_files") or ()),
            timeout_s=min(10.0, max(2.0, float(timeout_s) / 3.0)),
        )
    except Exception:
        return None


def _guard_lane(
    root: pathlib.Path, bound: Mapping[str, Any], timeout_s: float
) -> dict[str, Any] | None:
    """A5 last-resort computed lane: oracle-driven idempotence guards (the
    identity-echo class A4 measured as the synthesis gap), verified by the
    project's own runner. Returns the accepted edit or None (fail-closed)."""
    try:
        from canonical.swe_kernel import idempotence_guard_lane_v1 as lane

        return lane.attempt(
            root,
            list(bound.get("test_targets") or ()),
            list(bound.get("candidate_files") or ()),
            timeout_s=min(10.0, max(2.0, float(timeout_s) / 3.0)),
        )
    except Exception:
        return None


def _raise_lane(
    root: pathlib.Path, bound: Mapping[str, Any], timeout_s: float
) -> dict[str, Any] | None:
    """A6 last-resort computed lane: oracle-demanded validation guards (raise
    obligations the current implementation does not honor), verified by the
    project's own runner. Returns the accepted edit or None (fail-closed)."""
    try:
        from canonical.swe_kernel import raise_guard_lane_v1 as lane

        return lane.attempt(
            root,
            list(bound.get("test_targets") or ()),
            list(bound.get("candidate_files") or ()),
            timeout_s=min(10.0, max(2.0, float(timeout_s) / 3.0)),
        )
    except Exception:
        return None


def scan_repository(root: pathlib.Path) -> dict[str, Any]:
    """Structural read of the repository. Pure I/O; no interpretation, no model."""
    files = _repo_files(root)
    tests = [f for f in files if _is_test_path(f)]
    sources = [f for f in files if not _is_test_path(f)]
    frameworks: list[str] = []
    test_sources = []
    for rel in tests[:40]:
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        test_sources.append(text)
        if "import pytest" in text or "from pytest" in text:
            frameworks.append("pytest")
        if "import unittest" in text:
            frameworks.append("unittest")
        if re.search(r"^\s*def test_", text, re.M):
            frameworks.append("plain_functions")
    return {
        "python_files": len(files),
        "test_files": tests,
        "source_files": sources,
        "frameworks_detected": sorted(set(frameworks)),
    }


def bind_inputs(
    issue_text: str,
    root: pathlib.Path,
    scan: Mapping[str, Any],
    *,
    contract: Mapping[str, Any] | None = None,
    max_targets: int = 6,
    max_candidates: int = 8,
) -> dict[str, Any]:
    """Bind `(test_targets, candidate_files)` from evidence, and say which evidence was used."""
    terms = _issue_terms(issue_text)
    if contract:
        # The DRT contract contributes explicit name evidence (backticked symbols,
        # constraint clauses) on top of the raw issue words. Merged, never replaced.
        _seen = set(terms)
        terms = terms + [t for t in _contract_terms(contract) if t not in _seen]
    term_set = set(terms)
    tests: list[str] = list(scan.get("test_files") or ())
    sources: list[str] = list(scan.get("source_files") or ())
    evidence: dict[str, Any] = {"issue_terms": terms[:16], "steps": []}

    # ---- DRT contract seeding: explicit names beat term overlap -----------------------
    contract_targets: list[str] = []
    if contract:
        known = set(tests) | set(sources)
        stems: set[str] = set()
        for f in contract.get("target_files") or ():
            f = str(f)
            if f in known:
                if _is_test_path(f):
                    contract_targets.append(f)
                stems.add(_module_stem(f))
        # The organ's file regex captures path-qualified names; real issues also
        # name bare files ("in lib.py"). Adapter-local evidence, same principle:
        # any scanned file mentioned by its exact basename in the issue text is
        # contract-grade naming evidence. Fail-open: no match, no seeding.
        for rel in tests + sources:
            base = rel.rsplit("/", 1)[-1]
            if base and re.search(
                r"(?<![A-Za-z0-9_.-])" + re.escape(base) + r"(?![A-Za-z0-9_])", issue_text or ""
            ):
                if _is_test_path(rel):
                    contract_targets.append(rel)
                stems.add(_module_stem(rel))
        if stems:
            for t in tests:
                if t in contract_targets:
                    continue
                tstem = _module_stem(t)
                if any(s == tstem or s in tstem or tstem in s for s in stems):
                    contract_targets.append(t)
        _dedup: set[str] = set()
        contract_targets = [t for t in contract_targets if not (t in _dedup or _dedup.add(t))]
    if contract_targets:
        evidence["steps"].append("TARGETS_BY_DRT_CONTRACT")
        evidence["contract_targets"] = contract_targets[:max_targets]

    # ---- target selection ---------------------------------------------------------------
    scored: list[tuple[int, str]] = []
    for rel in tests:
        name = rel.lower().replace("_", "").replace("-", "")
        score = sum(3 for t in terms if t.replace("_", "") in name)
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        score += sum(2 for t in terms if t in text.lower())
        if score:
            scored.append((score, rel))
    scored.sort(key=lambda x: (-x[0], x[1]))
    targets = list(dict.fromkeys([*contract_targets, *(rel for _, rel in scored)]))[:max_targets]
    if targets:
        evidence["steps"].append("TARGETS_BY_ISSUE_TERM_MATCH")
    else:
        # No lexical match: fall back to the whole test set, bounded. A wrong target still
        # produces an honest failure; a missing target produces no measurement at all.
        targets = tests[:max_targets]
        if targets:
            evidence["steps"].append("TARGETS_BY_FULL_TEST_SET_FALLBACK")

    # ---- candidate selection ------------------------------------------------------------
    wanted_symbols = _imported_names("\n".join(
        (root / t).read_text(encoding="utf-8", errors="replace") for t in targets
        if (root / t).is_file()
    ))
    evidence["symbols_tests_import"] = sorted(wanted_symbols)[:24]
    cands: list[tuple[int, str]] = []
    for rel in sources:
        try:
            text = (root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        defines = _defined_names(text)
        score = 0
        if defines & wanted_symbols:
            score += 5  # the tests import something this file defines
        if _module_stem(rel) in wanted_symbols:
            score += 5
        low = text.lower()
        score += sum(1 for t in terms if t in low)
        if score:
            cands.append((score, rel))
    cands.sort(key=lambda x: (-x[0], x[1]))
    candidates = [rel for _, rel in cands[:max_candidates]]
    if candidates:
        evidence["steps"].append("CANDIDATES_BY_IMPORT_GRAPH_AND_TERMS")
    else:
        candidates = sources[:max_candidates]
        if candidates:
            evidence["steps"].append("CANDIDATES_BY_FILE_ORDER_FALLBACK")

    return {
        "test_targets": targets,
        "candidate_files": candidates,
        "evidence": evidence,
    }


def solve_from_issue(
    issue_text: str,
    repo_root: str | pathlib.Path,
    *,
    timeout_s: float = 30.0,
    keep_patch_applied: bool = False,
    skill_store_path: str | pathlib.Path | None = None,
) -> dict[str, Any]:
    """Cold start: natural-language issue + repository in, verified repair or honest refusal out."""
    import time

    t0 = time.perf_counter()
    root = pathlib.Path(repo_root).resolve()
    base: dict[str, Any] = {
        "schema": SCHEMA,
        "authority": AUTHORITY,
        "operation": "COLD_START_SWE",
        "issue": (issue_text or "").strip()[:400],
        "repo_root": str(root),
        "model_calls": 0,
    }
    if not root.is_dir():
        return {**base, "pass": False, "status": "FAIL_CLOSED", "reason": "REPO_ROOT_MISSING"}

    scan = scan_repository(root)
    base["scan"] = {
        "python_files": scan["python_files"],
        "test_file_count": len(scan["test_files"]),
        "frameworks_detected": scan["frameworks_detected"],
    }
    if not scan["test_files"]:
        # No oracle, no verification, no repair. Saying so is the honest outcome.
        return {
            **base,
            "pass": False,
            "status": "FAIL_CLOSED",
            "reason": "NO_ORACLE_TARGET__NO_TEST_FILE_IN_REPO",
            "elapsed_s": round(time.perf_counter() - t0, 3),
        }

    # Instant-learning front end: the DRT contract compiler (same organ the
    # five-organ kernel exposes as `compile_issue`) turns the issue sentence into
    # an ExecutableSpecContract before any binding happens. Fail-open: an empty
    # contract leaves the legacy lexical binding exactly as it was.
    contract = _issue_contract(issue_text)
    bound = bind_inputs(issue_text, root, scan, contract=contract)
    base["binding"] = bound
    base["issue_contract"] = {
        "target_files": [str(f) for f in (contract.get("target_files") or ())][:8],
        "target_symbols": [str(s) for s in (contract.get("target_symbols") or ())][:12],
        "exceptions": [str(e) for e in (contract.get("exceptions") or ())][:8],
        "constraint_count": len(contract.get("constraints") or ()),
        "doctest_count": len(contract.get("doctests") or ()),
        "needs_jit_spec_fetch": bool(contract.get("needs_jit_spec_fetch")),
        "model_calls": 0,
    }

    # A3: recall our own verified repairs for this family before searching.
    index_path = _jit_index_path(skill_store_path)
    snapshot = {
        rel: (root / rel).read_text(encoding="utf-8", errors="replace")
        for rel in bound["candidate_files"]
        if (root / rel).is_file()
    }
    demos, recall_evidence = _jit_recall(index_path, issue_text)
    base["jit_recall"] = recall_evidence

    from canonical.swe_kernel.canonical_swe_spine_v1 import solve_swe_repo_native_multifile

    res = solve_swe_repo_native_multifile(
        root,
        test_targets=bound["test_targets"],
        candidate_files=bound["candidate_files"],
        keep_patch_applied=keep_patch_applied,
        timeout_s=timeout_s,
        skill_store_path=skill_store_path,
        prior_demonstrations=demos,
    )

    lane_out: dict[str, Any] | None = None
    if not res.get("pass"):
        # A2: the computed identity-injection lane runs only after the spine's
        # own lanes are exhausted, and only its runner-verified edits count.
        lane_out = _identity_lane(root, bound, timeout_s)
        if lane_out is None:
            # A5: the oracle-driven idempotence-guard lane (identity-echo class,
            # the synthesis gap A4 measured), same verification discipline.
            lane_out = _guard_lane(root, bound, timeout_s)
        if lane_out is None:
            # A6: the oracle-demanded raise-guard lane (validation class), same
            # verification discipline; compound obligations stay fail-closed.
            lane_out = _raise_lane(root, bound, timeout_s)
        if lane_out is not None and keep_patch_applied:
            try:
                (root / str(lane_out["edit"]["file"])).write_text(
                    lane_out["patched_source"], encoding="utf-8"
                )
            except OSError:
                lane_out = None  # could not persist the patch; do not claim it

    passed = bool(res.get("pass")) or lane_out is not None
    if passed:
        base["jit_ingest"] = _jit_ingest(
            index_path, issue_text, snapshot, root, lane_out, keep_patch_applied
        )
    else:
        base["jit_ingest"] = {"ingested": 0, "note": "NO_VERIFIED_REPAIR"}
    if lane_out is not None:
        base["identity_lane"] = {
            k: lane_out.get(k)
            for k in ("status", "edit", "verified_by", "passed_count", "model_calls")
        }

    return {
        **base,
        "pass": passed,
        "status": str(
            (res.get("status") if res.get("pass") else None)
            or (lane_out or {}).get("status")
            or res.get("status")
            or "UNKNOWN"
        ),
        "tier": res.get("tier") if res.get("pass") else (
            (lane_out or {}).get("tier")
            or ("IDENTITY_INJECTION_LANE" if lane_out else res.get("tier"))
        ),
        "reason": res.get("reason") or res.get("missing_fact") or (lane_out or {}).get("status") or res.get("status"),
        "swe_result": res,
        "elapsed_s": round(time.perf_counter() - t0, 3),
    }


EXPORTS = ("solve_from_issue", "bind_inputs", "scan_repository", "SCHEMA", "AUTHORITY")
