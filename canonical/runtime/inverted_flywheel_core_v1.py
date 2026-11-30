"""Inverted Flywheel Core (V1) — 5-Organ Unified Architecture for Continual Verified Intelligence.

Implements the lean 5-organ architecture built on Elon's 5-step loop (Question -> Delete ->
Simplify -> Accelerate -> Automate), unifying existing canonical verification, E-Stitch,
bi-temporal DBSP memory, Mealy workflow compilation, and online PoE-World induction into
a single closed-loop flywheel:

  1. VerifyCore  — Single ground-truth verifier (`NegativeSpaceGuard` + `ConformalEValueGate`
                   + isolated Python/neighbor test runner + `PytestCoWZygoteServer` +
                   `hle_exact_cas_solver_v1`).
  2. CompileCore — Dual-mode instant continual learner:
                   (a) Symbolic `<5ms` closed `E-Stitch` (`require_closed=True`, `$A*` attr
                       holes, `$S*` shared-context holes) + LILO AutoDoc signature index;
                   (b) Deterministic `CompiledSymbolicMealyMachine` workflow compiler;
                   (c) Instant online adapter slot (`Doc-to-LoRA` / `SEAL` hypernet protocol
                       with built-in CPU-native `FastRankRSubspaceAdapter`).
  3. MemoryCore  — Bi-temporal contradiction-proof 2-hop observational memory unifying
                   `DBSPBeliefRevisionBus` + `MIRAS` surprise-gated retention +
                   `SubspaceMemoryEncoder` + raw-span Hop-2 verification & supersession.
  4. WorldCore   — Zero-overfit, palette-invariant `PoE-World` programmatic physics experts
                   + online multiplicative-weight learning + prediction-error surprise
                   induction + zero-action in-RAM A*/BFS CEGAR planner + `TheoryCoder-2`
                   macro operators. Zero game IDs, zero hardcoded colors, zero per-game twins.
  5. ProposeCore & InvertedFlywheelOrchestrator — 3-rung escalator (`R0 Symbolic <10ms` ->
                   `R1 Local Micro-Proposer` -> `R2 Frontier Teacher`) with automatic
                   verified compile-back from R1/R2 into R0.
"""
from __future__ import annotations

import ast
import bisect
import collections
import hashlib
import heapq
import math
import pathlib
import re
import subprocess
import sys
import tempfile
import time
import zlib
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Protocol, Sequence

try:
    import numpy as np  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - bare stdlib fallback
    np = None  # type: ignore[assignment]

from canonical.runtime.futamura_leapfrog_kernel_v1 import (
    CompiledSymbolicMealyMachine,
    ConformalEValueGate,
    DBSPBeliefRevisionBus,
    ErrorAwareSymbolicMealyLearner,
)
from canonical.swe_kernel import e_stitch_semantic_generalizer_v1 as estitch
from canonical.swe_kernel.cow_angelic_zygote_v1 import (
    NegativeSpaceGuard,
    PytestCoWZygoteServer,
)
from canonical.swe_kernel.minimal_micro_models_v1 import SubspaceMemoryEncoder

SCHEMA = "BRAIN_INVERTED_FLYWHEEL_CORE_V1"


# ===========================================================================
# ORGAN 1: VerifyCore — Universal Ground-Truth Verifier
# ===========================================================================


@dataclass(frozen=True)
class VerificationReceipt:
    passed: bool
    e_value: float
    sound_decision: str
    target_ok: bool
    neighbors_passed: int
    neighbors_total: int
    syntax_ok: bool
    refuted_cached: bool
    failure_reason: str = ""
    elapsed_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "e_value": round(self.e_value, 4),
            "sound_decision": self.sound_decision,
            "target_ok": self.target_ok,
            "neighbors_passed": self.neighbors_passed,
            "neighbors_total": self.neighbors_total,
            "syntax_ok": self.syntax_ok,
            "refuted_cached": self.refuted_cached,
            "failure_reason": self.failure_reason,
            "elapsed_ms": round(self.elapsed_ms, 2),
        }


class CDCLNogoodMemory:
    """SOAR/Popper-style Failure Compilation: prunes structurally equivalent dead-end edits in `<0.1ms`.

    Instead of caching only exact source strings, compiles every failed `(before, after)` edit
    into a canonical alpha-normalized AST diff skeleton + failure class so entire equivalent
    dead subspaces are eliminated permanently across all future synthesis attempts.
    """

    def __init__(self) -> None:
        self._nogoods: dict[str, dict[str, Any]] = {}
        self.pruned_count = 0

    @staticmethod
    def _ast_skeleton(source: str) -> str:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return "SYNTAX_ERR:" + hashlib.sha256(source.encode("utf-8", errors="ignore")).hexdigest()[:16]
        env: dict[str, str] = {}
        tokens: list[str] = []

        def _var(name: str) -> str:
            if name in ("None", "True", "False", "len", "int", "str", "list", "dict", "set", "range", "isinstance"):
                return name
            if name not in env:
                env[name] = f"$V{len(env)}"
            return env[name]

        for node in ast.walk(tree):
            if isinstance(node, ast.Name):
                tokens.append(f"N:{_var(node.id)}")
            elif isinstance(node, ast.Constant):
                tokens.append(f"C:{type(node.value).__name__}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                tokens.append(type(node).__name__)
            elif isinstance(node, (ast.If, ast.For, ast.While, ast.Return, ast.Raise, ast.Compare, ast.BinOp, ast.BoolOp, ast.Call, ast.Attribute)):
                extra = ""
                if isinstance(node, ast.Attribute):
                    extra = f".{node.attr}"
                elif isinstance(node, ast.Compare):
                    extra = ":" + ",".join(type(o).__name__ for o in node.ops)
                elif isinstance(node, ast.BinOp):
                    extra = ":" + type(node.op).__name__
                elif isinstance(node, ast.BoolOp):
                    extra = ":" + type(node.op).__name__
                tokens.append(type(node).__name__ + extra)
        return hashlib.sha256("|".join(tokens).encode("utf-8")).hexdigest()[:24]

    def edit_signature(self, orig_source: str, patched_source: str, *, context_key: str = "") -> str:
        s0 = self._ast_skeleton(orig_source)
        s1 = self._ast_skeleton(patched_source)
        raw = f"{context_key}|{s0}=>{s1}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def record_failure(
        self,
        orig_source: str,
        patched_source: str,
        reason: str,
        *,
        context_key: str = "",
    ) -> str:
        sig = self.edit_signature(orig_source, patched_source, context_key=context_key)
        self._nogoods[sig] = {
            "reason": str(reason)[:160],
            "recorded_at": time.time(),
            "hits": 0,
        }
        return sig

    def is_nogood(self, orig_source: str, patched_source: str, *, context_key: str = "") -> bool:
        sig = self.edit_signature(orig_source, patched_source, context_key=context_key)
        entry = self._nogoods.get(sig)
        if entry is not None:
            entry["hits"] = int(entry.get("hits", 0)) + 1
            self.pruned_count += 1
            return True
        return False

    def __len__(self) -> int:
        return len(self._nogoods)


class VerifyCore:
    """Single deterministic ground-truth verifier for code patches, repos, and exact math."""

    def __init__(
        self,
        *,
        alpha: float = 0.05,
        negative_space_store: pathlib.Path | None = None,
    ) -> None:
        self.alpha = float(alpha)
        self.negative_guard = NegativeSpaceGuard(store_path=negative_space_store)
        self.nogoods = CDCLNogoodMemory()
        self.total_checks = 0
        self.total_passed = 0
        self.cache_blocks = 0

    def verify_python_patch(
        self,
        orig_source: str,
        patched_source: str,
        test_code: str,
        *,
        neighbor_tests: Sequence[str] = (),
        timeout_s: float = 3.0,
    ) -> VerificationReceipt:
        """Verify a Python source patch against syntax, target test, AND neighbor regression tests."""
        t0 = time.perf_counter()
        self.total_checks += 1
        gate = ConformalEValueGate(alpha=self.alpha)

        if patched_source.strip() == orig_source.strip():
            return VerificationReceipt(
                passed=False,
                e_value=0.0,
                sound_decision="REJECT",
                target_ok=False,
                neighbors_passed=0,
                neighbors_total=len(neighbor_tests),
                syntax_ok=True,
                refuted_cached=False,
                failure_reason="NO_OP_PATCH",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

        test_ctx = hashlib.sha256(
            (test_code + "\n" + "\n".join(neighbor_tests)).encode("utf-8", errors="ignore")
        ).hexdigest()[:16]

        if self.negative_guard.is_refuted(orig_source, patched_source) or self.nogoods.is_nogood(
            orig_source, patched_source, context_key=test_ctx
        ):
            self.cache_blocks += 1
            return VerificationReceipt(
                passed=False,
                e_value=0.0,
                sound_decision="REJECT",
                target_ok=False,
                neighbors_passed=0,
                neighbors_total=len(neighbor_tests),
                syntax_ok=True,
                refuted_cached=True,
                failure_reason="NEGATIVE_SPACE_OR_CDCL_NOGOOD_REFUTED",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

        try:
            ast.parse(patched_source)
            gate.observe("ast_syntax", passed=True, null_pass_prob=0.5)
        except SyntaxError as exc:
            self.negative_guard.record_refutation(orig_source, patched_source, f"SYNTAX_ERROR:{exc}")
            self.nogoods.record_failure(orig_source, patched_source, f"SYNTAX_ERROR:{exc}", context_key=test_ctx)
            gate.observe("ast_syntax", passed=False, hard_contradiction=True)
            return VerificationReceipt(
                passed=False,
                e_value=gate.e_value,
                sound_decision=str(gate.decision().get("decision", "REJECT")),
                target_ok=False,
                neighbors_passed=0,
                neighbors_total=len(neighbor_tests),
                syntax_ok=False,
                refuted_cached=False,
                failure_reason=f"SYNTAX_ERROR:{exc.msg}",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

        # Execute target test in isolated subprocess
        target_ok, target_err = self._run_isolated_python(patched_source, test_code, timeout_s=timeout_s)
        gate.observe(
            "target_test",
            passed=target_ok,
            null_pass_prob=0.1,
            hard_contradiction=not target_ok,
        )
        if not target_ok:
            self.negative_guard.record_refutation(orig_source, patched_source, f"TARGET_FAIL:{target_err[:160]}")
            self.nogoods.record_failure(orig_source, patched_source, f"TARGET_FAIL:{target_err[:160]}", context_key=test_ctx)
            return VerificationReceipt(
                passed=False,
                e_value=gate.e_value,
                sound_decision=str(gate.decision().get("decision", "REJECT")),
                target_ok=False,
                neighbors_passed=0,
                neighbors_total=len(neighbor_tests),
                syntax_ok=True,
                refuted_cached=False,
                failure_reason=target_err[:240] or "TARGET_TEST_FAILED",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

        # Execute every neighbor regression test (kills the 16/18 neighbor-breakage leak!)
        n_pass = 0
        for idx, n_code in enumerate(neighbor_tests):
            n_ok, n_err = self._run_isolated_python(patched_source, n_code, timeout_s=timeout_s)
            gate.observe(
                f"neighbor_{idx}",
                passed=n_ok,
                null_pass_prob=0.25,
                hard_contradiction=not n_ok,
            )
            if not n_ok:
                self.negative_guard.record_refutation(
                    orig_source, patched_source, f"NEIGHBOR_{idx}_FAIL:{n_err[:160]}"
                )
                self.nogoods.record_failure(
                    orig_source, patched_source, f"NEIGHBOR_{idx}_FAIL:{n_err[:160]}", context_key=test_ctx
                )
                return VerificationReceipt(
                    passed=False,
                    e_value=gate.e_value,
                    sound_decision=str(gate.decision().get("decision", "REJECT")),
                    target_ok=True,
                    neighbors_passed=n_pass,
                    neighbors_total=len(neighbor_tests),
                    syntax_ok=True,
                    refuted_cached=False,
                    failure_reason=f"NEIGHBOR_{idx}_BROKEN:{n_err[:180]}",
                    elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                )
            n_pass += 1

        self.total_passed += 1
        dec = str(gate.decision().get("decision", "ACCEPT"))
        return VerificationReceipt(
            passed=True,
            e_value=gate.e_value,
            sound_decision=dec,
            target_ok=True,
            neighbors_passed=n_pass,
            neighbors_total=len(neighbor_tests),
            syntax_ok=True,
            refuted_cached=False,
            failure_reason="",
            elapsed_ms=(time.perf_counter() - t0) * 1000.0,
        )

    def verify_repo_patch_zygote(
        self,
        repo_root: str | pathlib.Path,
        edits: Mapping[str, str],
        target_tests: Sequence[str],
        *,
        neighbor_tests: Sequence[str] = (),
        timeout_s: float = 8.0,
    ) -> VerificationReceipt:
        """Verify multi-file patch on an on-disk repository using CoW-forked `PytestCoWZygoteServer`."""
        t0 = time.perf_counter()
        self.total_checks += 1
        root = pathlib.Path(repo_root)
        gate = ConformalEValueGate(alpha=self.alpha)
        server = PytestCoWZygoteServer(root)
        try:
            started = server.start()
            if not started:
                return VerificationReceipt(
                    passed=False,
                    e_value=0.0,
                    sound_decision="REJECT",
                    target_ok=False,
                    neighbors_passed=0,
                    neighbors_total=len(neighbor_tests),
                    syntax_ok=True,
                    refuted_cached=False,
                    failure_reason="ZYGOTE_START_FAILED",
                    elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                )
            res_t = server.eval_patch(dict(edits), list(target_tests), timeout_s=timeout_s)
            t_ok = bool(res_t.get("ok", False) or res_t.get("passed", False))
            gate.observe("zygote_target", passed=t_ok, null_pass_prob=0.1, hard_contradiction=not t_ok)
            if not t_ok:
                return VerificationReceipt(
                    passed=False,
                    e_value=gate.e_value,
                    sound_decision="REJECT",
                    target_ok=False,
                    neighbors_passed=0,
                    neighbors_total=len(neighbor_tests),
                    syntax_ok=True,
                    refuted_cached=False,
                    failure_reason=str(res_t.get("error") or res_t.get("stderr") or "ZYGOTE_TARGET_FAILED")[:220],
                    elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                )
            n_pass = 0
            if neighbor_tests:
                res_n = server.eval_patch(dict(edits), list(neighbor_tests), timeout_s=timeout_s)
                n_ok = bool(res_n.get("ok", False) or res_n.get("passed", False))
                gate.observe("zygote_neighbors", passed=n_ok, null_pass_prob=0.2, hard_contradiction=not n_ok)
                if not n_ok:
                    return VerificationReceipt(
                        passed=False,
                        e_value=gate.e_value,
                        sound_decision="REJECT",
                        target_ok=True,
                        neighbors_passed=0,
                        neighbors_total=len(neighbor_tests),
                        syntax_ok=True,
                        refuted_cached=False,
                        failure_reason=str(res_n.get("error") or "ZYGOTE_NEIGHBOR_FAILED")[:220],
                        elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                    )
                n_pass = len(neighbor_tests)
            self.total_passed += 1
            return VerificationReceipt(
                passed=True,
                e_value=gate.e_value,
                sound_decision=str(gate.decision().get("decision", "ACCEPT")),
                target_ok=True,
                neighbors_passed=n_pass,
                neighbors_total=len(neighbor_tests),
                syntax_ok=True,
                refuted_cached=False,
                failure_reason="",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )
        finally:
            try:
                server.close()
            except Exception:
                pass

    def verify_repo_multi_candidate_zygote(
        self,
        repo_root: str | pathlib.Path,
        candidates: Sequence[Mapping[str, Any]],
        target_tests: Sequence[str],
        *,
        neighbor_tests: Sequence[str] = (),
        timeout_s: float = 8.0,
    ) -> dict[str, Any]:
        """Evaluate K candidate multi-file patches on ONE warm CoW-forked `PytestCoWZygoteServer`."""
        t0 = time.perf_counter()
        root = pathlib.Path(repo_root)
        if not candidates:
            return {"found": False, "winner": None, "evaluated": 0, "pruned": 0, "elapsed_ms": 0.0}
        server = PytestCoWZygoteServer(root)
        evaluated = 0
        pruned = 0
        failures: list[dict[str, Any]] = []
        test_ctx = hashlib.sha256(
            ("|".join(target_tests) + "||" + "|".join(neighbor_tests)).encode("utf-8", errors="ignore")
        ).hexdigest()[:16]
        try:
            if not server.start():
                return {
                    "found": False,
                    "winner": None,
                    "evaluated": 0,
                    "pruned": 0,
                    "error": "ZYGOTE_START_FAILED",
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            for idx, cand in enumerate(candidates):
                edits = dict(cand.get("edits") or {})
                if not edits:
                    continue
                # Syntax + CDCL nogood pre-check before touching the zygote fork
                skip_cand = False
                for rel, new_src in edits.items():
                    if rel.endswith(".py"):
                        try:
                            ast.parse(new_src)
                        except SyntaxError:
                            skip_cand = True
                            break
                        orig_p = root / rel
                        orig_src = orig_p.read_text(encoding="utf-8", errors="ignore") if orig_p.is_file() else ""
                        if self.nogoods.is_nogood(orig_src, new_src, context_key=test_ctx):
                            pruned += 1
                            skip_cand = True
                            break
                if skip_cand:
                    continue
                self.total_checks += 1
                evaluated += 1
                gate = ConformalEValueGate(alpha=self.alpha)
                res_t = server.eval_patch(edits, list(target_tests), timeout_s=timeout_s)
                t_ok = bool(res_t.get("ok", False) or res_t.get("passed", False))
                gate.observe("zygote_target", passed=t_ok, null_pass_prob=0.1, hard_contradiction=not t_ok)
                if not t_ok:
                    err_s = str(res_t.get("error") or res_t.get("stderr") or "ZYGOTE_TARGET_FAILED")[:180]
                    for rel, new_src in edits.items():
                        orig_p = root / rel
                        orig_src = orig_p.read_text(encoding="utf-8", errors="ignore") if orig_p.is_file() else ""
                        self.nogoods.record_failure(orig_src, new_src, err_s, context_key=test_ctx)
                    failures.append({"idx": idx, "source": cand.get("source"), "reason": err_s})
                    continue
                n_pass = 0
                if neighbor_tests:
                    res_n = server.eval_patch(edits, list(neighbor_tests), timeout_s=timeout_s)
                    n_ok = bool(res_n.get("ok", False) or res_n.get("passed", False))
                    gate.observe("zygote_neighbors", passed=n_ok, null_pass_prob=0.2, hard_contradiction=not n_ok)
                    if not n_ok:
                        err_s = str(res_n.get("error") or "ZYGOTE_NEIGHBOR_FAILED")[:180]
                        for rel, new_src in edits.items():
                            orig_p = root / rel
                            orig_src = orig_p.read_text(encoding="utf-8", errors="ignore") if orig_p.is_file() else ""
                            self.nogoods.record_failure(orig_src, new_src, err_s, context_key=test_ctx)
                        failures.append({"idx": idx, "source": cand.get("source"), "reason": err_s})
                        continue
                    n_pass = len(neighbor_tests)
                self.total_passed += 1
                rcpt = VerificationReceipt(
                    passed=True,
                    e_value=gate.e_value,
                    sound_decision=str(gate.decision().get("decision", "ACCEPT")),
                    target_ok=True,
                    neighbors_passed=n_pass,
                    neighbors_total=len(neighbor_tests),
                    syntax_ok=True,
                    refuted_cached=False,
                    failure_reason="",
                    elapsed_ms=(time.perf_counter() - t0) * 1000.0,
                )
                return {
                    "found": True,
                    "winner": dict(cand),
                    "receipt": rcpt.to_dict(),
                    "evaluated": evaluated,
                    "pruned": pruned,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }
            return {
                "found": False,
                "winner": None,
                "evaluated": evaluated,
                "pruned": pruned,
                "failures": failures[:8],
                "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }
        finally:
            try:
                server.close()
            except Exception:
                pass

    def verify_math_exact(self, question: str, *, task_id: str = "flywheel_math") -> dict[str, Any]:
        """Exact zero-hallucination CAS/SymPy/Z3 mathematical verification via `hle_exact_cas_solver_v1`."""
        from canonical.runtime import hle_exact_cas_solver_v1 as hle

        res = hle.propose(task_id=task_id, question=question, has_nonempty_image_payload=False)
        return dict(res) if isinstance(res, Mapping) else {"solved": False, "raw": res}

    def verify_formal_claim(self, claim: str, *, env: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Universal formal checkability oracle: CAS solver + safe pure-AST expression evaluator (`0` eval)."""
        cas = self.verify_math_exact(claim)
        if cas.get("proposed") or cas.get("answer") is not None:
            return {"verified": True, "kind": "CAS", "result": cas}
        try:
            from canonical.swe_kernel.concept_library_v1 import eval_pure_ast_expr

            expr_node = ast.parse(claim.strip(), mode="eval").body
            val = eval_pure_ast_expr(expr_node, dict(env or {}))
            return {"verified": True, "kind": "PURE_AST", "value": val}
        except Exception as exc:
            return {"verified": False, "kind": "UNVERIFIED", "reason": f"{type(exc).__name__}:{exc}"[:160]}

    @staticmethod
    def _run_isolated_python(source_code: str, test_code: str, *, timeout_s: float = 3.0) -> tuple[bool, str]:
        script = f"{source_code}\n\n# --- VERIFICATION HARNESS ---\n{test_code}\n"
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=True, encoding="utf-8") as tf:
            tf.write(script)
            tf.flush()
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", tf.name],
                    capture_output=True,
                    text=True,
                    timeout=max(0.5, float(timeout_s)),
                )
            except subprocess.TimeoutExpired:
                return False, f"TIMEOUT({timeout_s}s)"
        if proc.returncode == 0:
            return True, ""
        err = (proc.stderr or proc.stdout or f"EXIT_{proc.returncode}").strip()
        return False, err.splitlines()[-1] if err else f"EXIT_{proc.returncode}"


# ===========================================================================
# ORGAN 2: CompileCore — Dual-Mode Instant Continual Learner
# ===========================================================================


@dataclass(frozen=True)
class AutoDocRuleEntry:
    """LILO-style AutoDoc-indexed closed `SemanticEditRule`."""

    rule: estitch.SemanticEditRule
    docstring: str
    anchor_ops: tuple[str, ...]
    created_at: float
    verified_hits: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule.rule_id,
            "edit_kind": self.rule.edit_kind,
            "docstring": self.docstring,
            "anchor_ops": list(self.anchor_ops),
            "verified_hits": self.verified_hits,
            "closed": estitch.is_closed_executable_rule(self.rule),
            "before_pattern": [n.canonical_str() for n in self.rule.before_pattern],
            "after_template": [n.canonical_str() for n in self.rule.after_template],
        }


@dataclass(frozen=True)
class AdapterCompileReceipt:
    backend: str
    compile_ms: float
    rank: int
    surprise_score: float
    examples_compiled: int
    before_alignment: float
    after_alignment: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "backend": self.backend,
            "compile_ms": round(self.compile_ms, 3),
            "rank": self.rank,
            "surprise_score": round(self.surprise_score, 4),
            "examples_compiled": self.examples_compiled,
            "before_alignment": round(self.before_alignment, 4),
            "after_alignment": round(self.after_alignment, 4),
        }


class InstantAdapterBackend(Protocol):
    """Protocol for `<1s` instant weight/adapter compilation (e.g. Doc-to-LoRA, SEAL, or CPU Rank-r)."""

    def compile_episode(
        self, context_text: str, verified_target: str, *, weight: float = 1.0
    ) -> AdapterCompileReceipt: ...

    def score_candidate(self, query_text: str, candidate_text: str) -> float: ...


class FastRankRSubspaceAdapter:
    """CPU-native `<5ms` online rank-r subspace residual adapter (zero-GPU Doc-to-LoRA analogue).

    Maintains a low-rank hashed bag-of-n-grams + AST-token projection updated via online
    surprise-weighted outer-product / ridge residual updates so verified wins instantaneously
    re-rank analogous R0/R1 candidates without retraining.
    """

    def __init__(self, *, dim: int = 128, rank: int = 8, lr: float = 0.35) -> None:
        self.dim = int(dim)
        self.rank = int(rank)
        self.lr = float(lr)
        # Low-rank residual factorization delta_W = A @ B^T (dim x rank) x (rank x dim)
        if np is not None:
            self._A: Any = np.zeros((self.dim, self.rank), dtype=np.float64)
            self._B: Any = np.zeros((self.dim, self.rank), dtype=np.float64)
        else:
            self._A = [[0.0] * self.rank for _ in range(self.dim)]
            self._B = [[0.0] * self.rank for _ in range(self.dim)]
        self._slot = 0
        self.updates = 0

    def _featurize(self, text: str) -> Any:
        tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|==|!=|<=|>=|[+\-*/%<>:]", text)
        if np is not None:
            vec = np.zeros(self.dim, dtype=np.float64)
            for tok in tokens:
                h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16)
                vec[h % self.dim] += 1.0
            for i in range(len(tokens) - 1):
                bg = f"{tokens[i]}__{tokens[i + 1]}"
                h = int(hashlib.blake2b(bg.encode("utf-8"), digest_size=4).hexdigest(), 16)
                vec[h % self.dim] += 0.5
            norm = float(np.linalg.norm(vec))
            return vec / norm if norm > 1e-12 else vec
        vec_l = [0.0] * self.dim
        for tok in tokens:
            h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16)
            vec_l[h % self.dim] += 1.0
        for i in range(len(tokens) - 1):
            bg = f"{tokens[i]}__{tokens[i + 1]}"
            h = int(hashlib.blake2b(bg.encode("utf-8"), digest_size=4).hexdigest(), 16)
            vec_l[h % self.dim] += 0.5
        norm = math.sqrt(sum(v * v for v in vec_l))
        return [v / norm for v in vec_l] if norm > 1e-12 else vec_l

    def score_candidate(self, query_text: str, candidate_text: str) -> float:
        q = self._featurize(query_text)
        c = self._featurize(candidate_text)
        if np is not None:
            base = float(np.dot(q, c))
            adapted = float((q @ self._A) @ (self._B.T @ c))
            return base + adapted
        base = sum(qi * ci for qi, ci in zip(q, c))
        qa = [sum(q[i] * self._A[i][r] for i in range(self.dim)) for r in range(self.rank)]
        bc = [sum(self._B[i][r] * c[i] for i in range(self.dim)) for r in range(self.rank)]
        return float(base + sum(a * b for a, b in zip(qa, bc)))

    def compile_episode(
        self, context_text: str, verified_target: str, *, weight: float = 1.0
    ) -> AdapterCompileReceipt:
        t0 = time.perf_counter()
        q = self._featurize(context_text)
        c = self._featurize(verified_target)
        before = self.score_candidate(context_text, verified_target)
        surprise = max(0.0, min(1.0, 1.0 - max(0.0, before)))
        # Surprise-gated MIRAS rank-1 update into rotating rank-r subspace slot
        col = self._slot % self.rank
        scale = math.sqrt(max(0.05, self.lr * weight * (0.3 + surprise)))
        if np is not None:
            if self.updates >= self.rank:
                self._A[:, col] = 0.7 * self._A[:, col] + scale * q
                self._B[:, col] = 0.7 * self._B[:, col] + scale * c
            else:
                self._A[:, col] = scale * q
                self._B[:, col] = scale * c
        else:
            if self.updates >= self.rank:
                for i in range(self.dim):
                    self._A[i][col] = 0.7 * self._A[i][col] + scale * q[i]
                    self._B[i][col] = 0.7 * self._B[i][col] + scale * c[i]
            else:
                for i in range(self.dim):
                    self._A[i][col] = scale * q[i]
                    self._B[i][col] = scale * c[i]
        self._slot += 1
        self.updates += 1
        after = self.score_candidate(context_text, verified_target)
        return AdapterCompileReceipt(
            backend="FastRankRSubspaceAdapter",
            compile_ms=(time.perf_counter() - t0) * 1000.0,
            rank=self.rank,
            surprise_score=surprise,
            examples_compiled=self.updates,
            before_alignment=before,
            after_alignment=after,
        )


def _extract_ir_ops(nodes: Sequence[estitch.IRNode]) -> tuple[str, ...]:
    ops: set[str] = set()

    def _walk(n: estitch.IRNode) -> None:
        if not n.is_hole():
            ops.add(n.op)
            if n.value and not n.value.startswith("$") and n.value != "*":
                ops.add(f"{n.op}:{n.value}")
        for ch in n.children:
            _walk(ch)

    for nd in nodes:
        _walk(nd)
    return tuple(sorted(ops))


def _synthesize_lilo_autodoc(rule: estitch.SemanticEditRule) -> str:
    """LILO-style AutoDoc: concise human/search-readable spec derived purely from the closed IR rule."""
    before_s = "; ".join(n.canonical_str() for n in rule.before_pattern)
    after_s = "; ".join(n.canonical_str() for n in rule.after_template)
    holes = ", ".join(f"{k}:{v}" for k, v in sorted(rule.hole_types.items()))
    return f"[{rule.edit_kind}] Rewrite ({before_s}) -> ({after_s}) preserving [{holes or 'exact'}]"


class FuzzyPatternTsetlinEngine:
    """Zero-float 1-bit Boolean Tsetlin Clause Learner (FPTM-inspired, native int bitmask SIMD).

    Stores zero floating-point weights: each class maintains positive/negative literal inclusion
    bitmasks (`int` bitvectors) updated online via deterministic Tsetlin-automaton state counts
    and scored via pure bitwise `AND`/`XOR`/`bit_count()` in microseconds (`<50 KB` state).
    """

    def __init__(self, *, n_bits: int = 256, n_states: int = 16, margin: int = 12) -> None:
        self.n_bits = int(n_bits)
        self.n_states = max(4, int(n_states))
        self.margin = max(2, int(margin))
        self._half = self.n_states // 2
        # Per class: TA state table over 2*n_bits literals (positive bits [0..n_bits), negated [n_bits..2*n_bits))
        self._ta: dict[str, list[int]] = {}
        self._pos_mask: dict[str, int] = {}
        self._neg_mask: dict[str, int] = {}
        self._full_mask = (1 << self.n_bits) - 1
        self.updates = 0

    def featurize_bits(self, text: str) -> int:
        """Hash tokens + bigrams into an `n_bits` binary hyper-feature bitmask (0 floats)."""
        toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|==|!=|<=|>=|[+\-*/%<>:]", text.lower())
        bits = 0
        for tok in toks:
            h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16)
            bits |= 1 << (h % self.n_bits)
        for i in range(len(toks) - 1):
            bg = f"{toks[i]}_{toks[i + 1]}"
            h = int(hashlib.blake2b(bg.encode("utf-8"), digest_size=4).hexdigest(), 16)
            bits |= 1 << (h % self.n_bits)
        return bits

    def _ensure_class(self, label: str) -> None:
        if label not in self._ta:
            # Initialize all automata just below inclusion threshold
            self._ta[label] = [self._half - 1] * (2 * self.n_bits)
            self._pos_mask[label] = 0
            self._neg_mask[label] = 0

    def _rebuild_masks(self, label: str) -> None:
        ta = self._ta[label]
        pm = 0
        nm = 0
        half = self._half
        nb = self.n_bits
        for i in range(nb):
            if ta[i] >= half:
                pm |= 1 << i
            if ta[nb + i] >= half:
                nm |= 1 << i
        self._pos_mask[label] = pm
        self._neg_mask[label] = nm

    def score_bits(self, bits: int, label: str) -> int:
        """Pure bitwise fuzzy-pattern match score (positive matches minus clause violations, 0 floats)."""
        if label not in self._pos_mask:
            return 0
        pm = self._pos_mask[label]
        nm = self._neg_mask[label]
        pos_hit = (bits & pm).bit_count()
        pos_miss = ((~bits) & pm).bit_count()
        neg_miss = (bits & nm).bit_count()
        return (2 * pos_hit) - pos_miss - (2 * neg_miss)

    def update(self, text_or_bits: str | int, positive_label: str, *, negative_labels: Sequence[str] = ()) -> None:
        """Online Type-I (reward positive pattern) + Type-II (penalize rival classes) integer update."""
        bits = self.featurize_bits(text_or_bits) if isinstance(text_or_bits, str) else int(text_or_bits)
        self._ensure_class(positive_label)
        ta = self._ta[positive_label]
        nb = self.n_bits
        max_s = self.n_states - 1
        # Type-I feedback on positive class: reinforce active literals, weaken inactive ones
        for i in range(nb):
            if (bits >> i) & 1:
                if ta[i] < max_s:
                    ta[i] += 2 if ta[i] + 2 <= max_s else 1
                if ta[nb + i] > 0:
                    ta[nb + i] -= 1
            else:
                if ta[i] > 0:
                    ta[i] -= 1
        self._rebuild_masks(positive_label)

        # Type-II feedback on rival classes that mistakenly fired on `bits`
        rivals = list(negative_labels) if negative_labels else [k for k in self._ta if k != positive_label]
        for rival in rivals:
            if rival == positive_label:
                continue
            self._ensure_class(rival)
            if self.score_bits(bits, rival) >= self.score_bits(bits, positive_label) - self.margin:
                rta = self._ta[rival]
                for i in range(nb):
                    if (bits >> i) & 1:
                        # Penalize false-positive match via negative literal or forgetting positive
                        if rta[i] > 0:
                            rta[i] -= 1
                        if rta[nb + i] < max_s and ((self._pos_mask[rival] >> i) & 1) == 0:
                            rta[nb + i] += 1
                self._rebuild_masks(rival)
        self.updates += 1

    def predict(self, text_or_bits: str | int) -> tuple[str | None, dict[str, int]]:
        if not self._ta:
            return None, {}
        bits = self.featurize_bits(text_or_bits) if isinstance(text_or_bits, str) else int(text_or_bits)
        scores = {lbl: self.score_bits(bits, lbl) for lbl in self._ta}
        best = max(scores.items(), key=lambda kv: kv[1])[0]
        return best, scores


class ProjectedInfinigramSubstrate:
    """Zero-parameter Projected Structural Infini-gram ("The Corpus IS the Model").

    Indexes variable-length sequences of Alpha-Normalized AST / Structural Projections
    (`$V0`, `$V1`, `$A0`, `$NUM`, `$STR`) in a suffix-sorted index (`O(m log n)` longest-suffix
    queries, `<1ms` instant continual append) and projects matched continuations back onto
    unseen target variable names.
    """

    _PY_KEYWORDS = frozenset(
        {
            "def", "return", "if", "elif", "else", "for", "in", "while", "try", "except",
            "finally", "raise", "with", "as", "and", "or", "not", "is", "None", "True",
            "False", "pass", "break", "continue", "yield", "lambda", "class", "import",
            "from", "len", "int", "str", "float", "bool", "list", "dict", "set", "tuple",
            "range", "enumerate", "zip", "min", "max", "sum", "abs", "isinstance", "ValueError",
            "TypeError", "KeyError", "IndexError", "ZeroDivisionError",
        }
    )

    def __init__(self) -> None:
        self._episodes: list[dict[str, Any]] = []
        self._suffix_keys: list[tuple[tuple[str, ...], int, int]] = []
        self._dirty = False

    @classmethod
    def project_tokens(cls, code_or_text: str) -> tuple[list[str], dict[str, str]]:
        """Alpha-normalize identifiers into canonical slots `$V0, $V1, ...` while keeping keywords/ops."""
        raw_toks = re.findall(
            r"[A-Za-z_][A-Za-z0-9_]*|==|!=|<=|>=|->|\+=|-=|\*=|/=|[0-9]+(?:\.[0-9]+)?|\"[^\"]*\"|'[^']*'|[^\s]",
            code_or_text,
        )
        var_map: dict[str, str] = {}
        inv_map: dict[str, str] = {}
        projected: list[str] = []
        for idx, tok in enumerate(raw_toks):
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok):
                if tok in cls._PY_KEYWORDS:
                    projected.append(tok)
                elif idx > 0 and raw_toks[idx - 1] == ".":
                    # Preserve attribute/method names as structural API anchors
                    projected.append(tok)
                else:
                    if tok not in var_map:
                        slot = f"$V{len(var_map)}"
                        var_map[tok] = slot
                        inv_map[slot] = tok
                    projected.append(var_map[tok])
            elif re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", tok):
                # Keep tiny universal boundary constants (0, 1, 2); abstract large literals
                projected.append(tok if tok in ("0", "1", "2") else "$NUM")
            elif (tok.startswith('"') and tok.endswith('"')) or (tok.startswith("'") and tok.endswith("'")):
                projected.append("$STR")
            else:
                projected.append(tok)
        return projected, inv_map

    def ingest_pair(
        self,
        before_code: str,
        after_code: str,
        *,
        source_label: str = "corpus",
    ) -> dict[str, Any]:
        """Instant `<1ms` continual append of a `(before, after)` projected transformation."""
        proj_b, inv_b = self.project_tokens(before_code)
        # Project `after_code` using the SAME variable numbering established by `before_code`!
        raw_a = re.findall(
            r"[A-Za-z_][A-Za-z0-9_]*|==|!=|<=|>=|->|\+=|-=|\*=|/=|[0-9]+(?:\.[0-9]+)?|\"[^\"]*\"|'[^']*'|[^\s]",
            after_code,
        )
        fwd_b = {v: k for k, v in inv_b.items()}
        proj_a: list[str] = []
        for idx, tok in enumerate(raw_a):
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok):
                if tok in self._PY_KEYWORDS or (idx > 0 and raw_a[idx - 1] == "."):
                    proj_a.append(tok)
                elif tok in fwd_b:
                    proj_a.append(fwd_b[tok])
                else:
                    slot = f"$V{len(fwd_b)}"
                    fwd_b[tok] = slot
                    proj_a.append(slot)
            else:
                proj_a.append(tok)

        ep_idx = len(self._episodes)
        self._episodes.append(
            {
                "source_label": source_label,
                "proj_before": tuple(proj_b),
                "proj_after": tuple(proj_a),
                "before_source": before_code,
                "after_source": after_code,
                "after_template_text": self._templatize_source(after_code, {v: k for k, v in inv_b.items()}),
            }
        )
        self._dirty = True
        return {"episode_index": ep_idx, "projected_len": len(proj_b), "total_episodes": len(self._episodes)}

    @classmethod
    def _templatize_source(cls, source: str, var_map: Mapping[str, str]) -> str:
        """Replace bound variable tokens in `source` with canonical `$V*` placeholders preserving formatting."""
        if not var_map:
            return source
        # Replace longest identifiers first on word boundaries (not after '.')
        out = source
        for orig_name, slot in sorted(var_map.items(), key=lambda kv: -len(kv[0])):
            if orig_name in cls._PY_KEYWORDS:
                continue
            out = re.sub(rf"(?<!\.)\b{re.escape(orig_name)}\b", slot, out)
        return out

    @staticmethod
    def _instantiate_template(template_text: str, inv_target_map: Mapping[str, str]) -> str:
        out = template_text
        for slot, target_name in sorted(inv_target_map.items(), key=lambda kv: -len(kv[0])):
            out = out.replace(slot, target_name)
        return out

    def _ensure_index(self) -> None:
        if not self._dirty:
            return
        keys: list[tuple[tuple[str, ...], int, int]] = []
        for ep_idx, ep in enumerate(self._episodes):
            seq = ep["proj_before"]
            n = len(seq)
            for pos in range(n):
                keys.append((seq[pos : min(n, pos + 24)], ep_idx, pos))
        keys.sort(key=lambda x: x[0])
        self._suffix_keys = keys
        self._dirty = False

    def query_projected_continuations(
        self,
        target_code: str,
        *,
        min_match_tokens: int = 4,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """O(m log n) longest-projected-suffix lookup returning concretely re-bound candidate code."""
        if not self._episodes:
            return []
        self._ensure_index()
        proj_q, inv_q = self.project_tokens(target_code)
        if not proj_q:
            return []

        best_per_ep: dict[int, int] = {}
        qn = len(proj_q)
        keys = self._suffix_keys
        nkeys = len(keys)
        for start in range(qn):
            window = tuple(proj_q[start : min(qn, start + 24)])
            if len(window) < min_match_tokens:
                continue
            lo = bisect.bisect_left(keys, (window[:min_match_tokens], -1, -1))
            # Scan nearby sorted suffix window (bounded O(1) probe around binary-search landing)
            for idx in range(max(0, lo - 1), min(nkeys, lo + 24)):
                s_toks, ep_idx, _pos = keys[idx]
                lcp = 0
                lim = min(len(window), len(s_toks))
                while lcp < lim and window[lcp] == s_toks[lcp]:
                    lcp += 1
                if lcp >= min_match_tokens:
                    if lcp > best_per_ep.get(ep_idx, 0):
                        best_per_ep[ep_idx] = lcp
                elif idx > lo and s_toks[:min_match_tokens] > window[:min_match_tokens]:
                    break

        ranked = sorted(best_per_ep.items(), key=lambda kv: kv[1], reverse=True)[: max(1, int(top_k))]
        results: list[dict[str, Any]] = []
        for ep_idx, lcp in ranked:
            ep = self._episodes[ep_idx]
            inst = self._instantiate_template(ep["after_template_text"], inv_q)
            # Reject uninstantiated free `$V*` placeholders (strict closed-rule safety!)
            if re.search(r"\$V\d+", inst):
                continue
            coverage = lcp / max(1, min(len(proj_q), len(ep["proj_before"])))
            results.append(
                {
                    "patched_source": inst,
                    "source_label": ep["source_label"],
                    "longest_projected_match": lcp,
                    "projected_coverage": round(coverage, 4),
                    "source": "R0_PROJECTED_INFINIGRAM",
                }
            )
        return results

    def __len__(self) -> int:
        return len(self._episodes)


@dataclass(frozen=True)
class LicensedDomainGuard:
    """Observable sense-guard eliminating silent corruption (`one_demonstration_basin_v1`).

    Classifies a target against a learned rule's observable preconditions:
      - `LICENSED`: all required AST operators and arity/control-flow invariants match cleanly.
      - `ALIASED_NEEDS_PROBE`: surface ops match, but target has extra unguarded branch/state
        features not observed during training — requires epistemic probe or verifier check.
      - `OUT_OF_BASIN`: required structural anchors are absent.
    """

    required_ops: frozenset[str]
    expected_arg_count: int | None = None
    observed_branch_count: int = 0

    @classmethod
    def from_source(cls, source: str, anchor_ops: Sequence[str]) -> "LicensedDomainGuard":
        arg_cnt: int | None = None
        branches = 0
        try:
            tree = ast.parse(source)
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and arg_cnt is None:
                    arg_cnt = len(node.args.args)
                if isinstance(node, (ast.If, ast.For, ast.While, ast.Try)):
                    branches += 1
        except SyntaxError:
            pass
        return cls(
            required_ops=frozenset(anchor_ops),
            expected_arg_count=arg_cnt,
            observed_branch_count=branches,
        )

    def classify(self, target_source: str, target_ops: set[str]) -> str:
        if not self.required_ops or not self.required_ops.issubset(target_ops):
            return "OUT_OF_BASIN"
        try:
            tree = ast.parse(target_source)
            t_args: int | None = None
            t_branches = 0
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and t_args is None:
                    t_args = len(node.args.args)
                if isinstance(node, (ast.If, ast.For, ast.While, ast.Try)):
                    t_branches += 1
            if self.expected_arg_count is not None and t_args is not None and t_args != self.expected_arg_count:
                return "ALIASED_NEEDS_PROBE"
            if t_branches > self.observed_branch_count + 2:
                return "ALIASED_NEEDS_PROBE"
        except SyntaxError:
            return "OUT_OF_BASIN"
        return "LICENSED"


class CompileCore:
    """Universal Zero-Weight Continual Compiler: Closed E-Stitch + Projected Infini-gram + FPTM + Licensed Guards."""

    def __init__(self, *, adapter_backend: InstantAdapterBackend | None = None) -> None:
        self.witnesses: list[estitch.SemanticEditWitness] = []
        self.rules: dict[str, AutoDocRuleEntry] = {}
        self.rule_guards: dict[str, LicensedDomainGuard] = {}
        self.workflows: dict[str, CompiledSymbolicMealyMachine] = {}
        self.infinigram = ProjectedInfinigramSubstrate()
        self.tsetlin = FuzzyPatternTsetlinEngine()
        self.adapter: InstantAdapterBackend = adapter_backend or FastRankRSubspaceAdapter()
        self.adapter_receipts: list[AdapterCompileReceipt] = []
        self._mealy_learner = ErrorAwareSymbolicMealyLearner()
        self._concept_library: Any = None
        self.aliased_probes_flagged = 0

    def _get_concept_library(self) -> Any:
        if self._concept_library is None:
            try:
                from canonical.swe_kernel.concept_library_v1 import CompoundingConceptLibrary

                self._concept_library = CompoundingConceptLibrary()
            except Exception:
                self._concept_library = False
        return None if self._concept_library is False else self._concept_library

    def ingest_verified_fix(
        self,
        before_source: str,
        after_source: str,
        *,
        source_label: str = "verified_win",
        context_text: str = "",
    ) -> dict[str, Any]:
        """Compile a verified `(before, after)` code fix into closed E-Stitch rules + online adapter."""
        t0 = time.perf_counter()
        new_ws = estitch.extract_semantic_edit_witnesses(
            before_source, after_source, source_commit=source_label
        )
        added_w = 0
        existing_ids = {w.witness_id for w in self.witnesses}
        for w in new_ws:
            if w.witness_id not in existing_ids:
                self.witnesses.append(w)
                existing_ids.add(w.witness_id)
                added_w += 1

        # Induce strictly closed Plotkin LGG rules against all previously verified witnesses
        new_rules = 0
        for nw in new_ws:
            for ow in self.witnesses:
                if ow.witness_id == nw.witness_id:
                    continue
                rule = estitch.anti_unify_semantic_witnesses(ow, nw, min_concrete_anchors=3)
                if rule is None:
                    continue
                if not estitch.is_closed_executable_rule(rule, max_unbound_scalar=0):
                    continue
                if rule.rule_id not in self.rules:
                    anchor_ops = _extract_ir_ops(rule.before_pattern)
                    self.rules[rule.rule_id] = AutoDocRuleEntry(
                        rule=rule,
                        docstring=_synthesize_lilo_autodoc(rule),
                        anchor_ops=anchor_ops,
                        created_at=time.time(),
                        verified_hits=0,
                    )
                    self.rule_guards[rule.rule_id] = LicensedDomainGuard.from_source(before_source, anchor_ops)
                    self.tsetlin.update(context_text or before_source, rule.rule_id)
                    new_rules += 1

        # Also compile a strictly closed exact lifted rule if witness has zero holes
        for nw in new_ws:
            exact_sig = "|".join(
                [nw.edit_kind]
                + [n.canonical_str() for n in nw.before_ir]
                + ["=>"]
                + [n.canonical_str() for n in nw.after_ir]
            )
            exact_id = "EXACT_" + hashlib.sha256(exact_sig.encode("utf-8")).hexdigest()[:12]
            exact_rule = estitch.SemanticEditRule(
                rule_id=exact_id,
                edit_kind=nw.edit_kind,
                before_pattern=nw.before_ir,
                after_template=nw.after_ir,
                hole_types={},
                shared_holes=(),
                specificity=1.0,
                concrete_anchors=sum(n.concrete_nodes() for n in nw.before_ir),
                support_witnesses=(nw.witness_id,),
            )
            if estitch.is_closed_executable_rule(exact_rule) and exact_id not in self.rules:
                anchor_ops = _extract_ir_ops(exact_rule.before_pattern)
                self.rules[exact_id] = AutoDocRuleEntry(
                    rule=exact_rule,
                    docstring=_synthesize_lilo_autodoc(exact_rule),
                    anchor_ops=anchor_ops,
                    created_at=time.time(),
                    verified_hits=0,
                )
                self.rule_guards[exact_id] = LicensedDomainGuard.from_source(before_source, anchor_ops)
                self.tsetlin.update(context_text or before_source, exact_id)
                new_rules += 1

        # Instant `<1ms` Projected Structural Infini-gram append ("the corpus IS the model")
        ig_rcpt = self.infinigram.ingest_pair(before_source, after_source, source_label=source_label)

        # Instant weight/adapter compile-back (`<5ms` CPU / `<1s` Doc-to-LoRA GPU)
        adapter_rcpt = self.adapter.compile_episode(
            context_text or before_source, after_source
        )
        self.adapter_receipts.append(adapter_rcpt)

        return {
            "witnesses_added": added_w,
            "total_witnesses": len(self.witnesses),
            "closed_rules_added": new_rules,
            "total_closed_rules": len(self.rules),
            "all_rules_closed": all(
                estitch.is_closed_executable_rule(e.rule) for e in self.rules.values()
            ),
            "infinigram_episodes": ig_rcpt["total_episodes"],
            "tsetlin_updates": self.tsetlin.updates,
            "adapter_receipt": adapter_rcpt.to_dict(),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def propose_r0_patches(
        self,
        target_source: str,
        *,
        query_context: str = "",
        target_function: str | None = None,
        max_candidates: int = 12,
        strict_licensed_only: bool = False,
    ) -> list[dict[str, Any]]:
        """Generate `<10ms`, `$0`, 0-LLM executable patch candidates from closed E-Stitch + Projected Infini-gram."""
        if not self.rules and len(self.infinigram) == 0:
            return []
        try:
            tree = ast.parse(target_source)
        except SyntaxError:
            return []
        target_ops: set[str] = set()
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for st in fn.body:
                    target_ops.update(_extract_ir_ops([estitch.ast_to_ir(st)]))

        # Rank closed rules via LILO AutoDoc + 0-float FPTM + FastRankRSubspaceAdapter + LicensedDomainGuard
        q_ctx = query_context or target_source
        q_bits = self.tsetlin.featurize_bits(q_ctx)
        scored_entries: list[tuple[float, str, AutoDocRuleEntry]] = []
        for entry in self.rules.values():
            if not estitch.is_closed_executable_rule(entry.rule):
                continue
            overlap = len(target_ops & set(entry.anchor_ops)) / max(1, len(entry.anchor_ops))
            if overlap <= 0.0:
                continue
            guard = self.rule_guards.get(entry.rule.rule_id)
            basin_status = guard.classify(target_source, target_ops) if guard is not None else "LICENSED"
            if basin_status == "ALIASED_NEEDS_PROBE":
                self.aliased_probes_flagged += 1
                if strict_licensed_only:
                    continue
            adapter_bonus = self.adapter.score_candidate(q_ctx, entry.docstring)
            tm_raw = self.tsetlin.score_bits(q_bits, entry.rule.rule_id)
            tm_bonus = max(-0.2, min(0.35, tm_raw * 0.02))
            gen_bonus = 0.25 if len(entry.rule.support_witnesses) >= 2 else 0.0
            hit_bonus = min(0.5, 0.1 * entry.verified_hits)
            basin_bonus = 0.15 if basin_status == "LICENSED" else -0.05
            score = overlap + gen_bonus + hit_bonus + basin_bonus + tm_bonus + 0.35 * adapter_bonus
            scored_entries.append((score, basin_status, entry))
        scored_entries.sort(key=lambda x: x[0], reverse=True)

        out: list[dict[str, Any]] = []
        seen_src: set[str] = set()
        for rank_score, basin_status, entry in scored_entries:
            cands = estitch.apply_semantic_edit_rule_to_source(
                entry.rule, target_source, target_function=target_function
            )
            for c in cands:
                ps = c["patched_source"]
                if ps == target_source or ps in seen_src:
                    continue
                seen_src.add(ps)
                out.append(
                    {
                        "patched_source": ps,
                        "rule_id": entry.rule.rule_id,
                        "docstring": entry.docstring,
                        "rank_score": round(rank_score, 4),
                        "basin_status": basin_status,
                        "function": c.get("function", ""),
                        "source": "R0_CLOSED_ESTITCH",
                    }
                )
                if len(out) >= max_candidates:
                    return out

        # Append Projected Structural Infini-gram continuations (zero-param cross-variable transfer!)
        if len(out) < max_candidates and len(self.infinigram) > 0:
            ig_cands = self.infinigram.query_projected_continuations(
                target_source, min_match_tokens=4, top_k=max_candidates - len(out)
            )
            for ig in ig_cands:
                ps = ig["patched_source"]
                if ps == target_source or ps in seen_src:
                    continue
                try:
                    ast.parse(ps)
                except SyntaxError:
                    continue
                seen_src.add(ps)
                out.append(
                    {
                        "patched_source": ps,
                        "rule_id": f"INFINIGRAM:{ig['source_label']}",
                        "docstring": f"Projected Infini-gram match ({ig['longest_projected_match']} tokens)",
                        "rank_score": round(float(ig["projected_coverage"]), 4),
                        "basin_status": "LICENSED" if ig["projected_coverage"] >= 0.7 else "ALIASED_NEEDS_PROBE",
                        "function": target_function or "",
                        "source": "R0_PROJECTED_INFINIGRAM",
                    }
                )
                if len(out) >= max_candidates:
                    break
        return out

    def synthesize_first_principles_python(
        self,
        source: str,
        *,
        exc_msg: str = "",
        actual_val: Any = None,
        expected_val: Any = None,
        ranked_lines: Sequence[Mapping[str, Any]] = (),
        max_candidates: int = 16,
    ) -> list[dict[str, Any]]:
        """Invoke dark zero-weight Reverse Tomography + Angelic OE synthesizers on failing Python code."""
        out: list[dict[str, Any]] = []
        seen: set[str] = {source}
        try:
            from canonical.swe_kernel.reverse_tomography_algebra_v1 import (
                backpropagate_ast_repairs,
                extract_output_residual,
            )

            residual = extract_output_residual(exc_msg, actual_val=actual_val, expected_val=expected_val)
            rl = list(ranked_lines)
            if not rl:
                lines = source.splitlines()
                rl = [
                    {"line": i + 1, "score": 1.0}
                    for i, ln in enumerate(lines)
                    if ln.strip() and not ln.strip().startswith(("#", "def ", "class ", "import ", "from "))
                ][:16]
            patches = backpropagate_ast_repairs(source, rl, residual, max_patches=max_candidates)
            for desc, line_no, patched in patches:
                if patched in seen:
                    continue
                try:
                    ast.parse(patched)
                except SyntaxError:
                    continue
                seen.add(patched)
                out.append(
                    {
                        "patched_source": patched,
                        "rule_id": f"REV_TOMO_L{line_no}",
                        "docstring": str(desc),
                        "rank_score": 0.5,
                        "basin_status": "LICENSED",
                        "source": "R0_DARK_REVERSE_TOMOGRAPHY",
                    }
                )
                if len(out) >= max_candidates:
                    break
        except Exception:
            pass
        return out

    def record_rule_hit(self, rule_id: str) -> None:
        entry = self.rules.get(rule_id)
        if entry is not None:
            self.rules[rule_id] = AutoDocRuleEntry(
                rule=entry.rule,
                docstring=entry.docstring,
                anchor_ops=entry.anchor_ops,
                created_at=entry.created_at,
                verified_hits=entry.verified_hits + 1,
            )

    def compile_workflow_mealy(
        self,
        workflow_id: str,
        reset_and_run: Callable[[Sequence[Any]], list[str]],
        alphabet: Sequence[str],
        *,
        error_outputs: Sequence[str] = ("ERR", "ERROR", "FAIL", "DENIED"),
        max_states: int = 32,
    ) -> CompiledSymbolicMealyMachine:
        """Compile an interactive deterministic UI/CLI/API workflow into a `<1ms` Mealy automaton."""
        mm = self._mealy_learner.learn(
            reset_and_run,
            alphabet,
            error_outputs=error_outputs,
            max_states=max_states,
        )
        self.workflows[workflow_id] = mm
        return mm


# ===========================================================================
# ORGAN 3: MemoryCore — Bi-Temporal 2-Hop Contradiction-Proof Observational Memory
# ===========================================================================


@dataclass
class TemporalObservation:
    obs_id: str
    entity: str
    attribute: str
    value: Any
    event_time: float
    ingestion_time: float
    valid_from: float
    valid_until: float  # math.inf while active
    raw_span: str
    source_id: str
    surprise: float
    superseded_by: str | None = None
    retracted: bool = False
    depends_on: tuple[str, ...] = ()
    invalidated_by: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "obs_id": self.obs_id,
            "entity": self.entity,
            "attribute": self.attribute,
            "value": self.value,
            "event_time": self.event_time,
            "ingestion_time": self.ingestion_time,
            "valid_from": self.valid_from,
            "valid_until": None if math.isinf(self.valid_until) else self.valid_until,
            "raw_span": self.raw_span,
            "source_id": self.source_id,
            "surprise": round(self.surprise, 4),
            "superseded_by": self.superseded_by,
            "retracted": self.retracted,
            "depends_on": list(self.depends_on),
            "invalidated_by": self.invalidated_by,
        }


class MemoryCore:
    """Bi-temporal observational memory with MIRAS surprise gating, RECON cascading provenance DAG,
    universal quantifier propagation, BinaryHV/zlib-MDL retrieval, and Hop-2 raw-span verification.
    """

    def __init__(self, *, surprise_threshold: float = 0.05) -> None:
        self.dbsp = DBSPBeliefRevisionBus()
        self.subspace = SubspaceMemoryEncoder(n_components=48)
        self.surprise_threshold = float(surprise_threshold)
        self._records: dict[str, TemporalObservation] = {}
        self._by_key: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
        self._dependents: dict[str, set[str]] = collections.defaultdict(set)
        self._universal_rules: list[dict[str, Any]] = []
        self._timeline: list[str] = []
        self._counter = 0
        self._subspace_dirty = True
        self.duplicates_filtered = 0
        self.supersessions_applied = 0
        self.cascading_invalidations_applied = 0
        self.stale_eliminated_total = 0

    def _cascade_invalidate(self, root_obs_id: str, cause_obs_id: str, at_time: float) -> list[str]:
        """RECON Provenance DAG: transitively invalidate every downstream belief derived from `root_obs_id`."""
        invalidated: list[str] = []
        queue: collections.deque[str] = collections.deque([root_obs_id])
        seen: set[str] = {root_obs_id}
        while queue:
            cur = queue.popleft()
            for dep_id in list(self._dependents.get(cur, ())):
                if dep_id in seen:
                    continue
                seen.add(dep_id)
                rec = self._records.get(dep_id)
                if rec is None or rec.invalidated_by is not None:
                    continue
                rec.invalidated_by = cause_obs_id
                if rec.valid_until > at_time:
                    rec.valid_until = at_time
                invalidated.append(dep_id)
                self.cascading_invalidations_applied += 1
                self.dbsp.analyze_impact(dep_id, mark_stale=True)
                queue.append(dep_id)
        return invalidated

    @staticmethod
    def _norm(s: str) -> str:
        return re.sub(r"\s+", " ", str(s).strip().lower())

    def _slot_key(self, entity: str, attribute: str) -> tuple[str, str]:
        return (self._norm(entity), self._norm(attribute))

    def ingest(
        self,
        *,
        entity: str,
        attribute: str,
        value: Any,
        raw_span: str,
        event_time: float,
        ingestion_time: float | None = None,
        source_id: str = "obs",
        depends_on: Sequence[str] = (),
        retract: bool = False,
    ) -> dict[str, Any]:
        """Ingest a timestamped observation with MIRAS surprise gate & bi-temporal supersession."""
        t_event = float(event_time)
        t_ingest = float(event_time if ingestion_time is None else ingestion_time)
        sk = self._slot_key(entity, attribute)
        key_str = f"{sk[0]}::{sk[1]}"

        existing_ids = self._by_key[sk]
        # Find active beliefs covering t_event or latest prior belief
        prior_active = [
            self._records[rid]
            for rid in existing_ids
            if not self._records[rid].retracted
            and self._records[rid].valid_from <= t_event < self._records[rid].valid_until
        ]

        # MIRAS surprise gate: exact duplicate value & non-retraction -> zero surprise, drop noise!
        if not retract and prior_active:
            latest = max(prior_active, key=lambda r: (r.event_time, r.ingestion_time))
            if latest.value == value and latest.event_time <= t_event:
                self.duplicates_filtered += 1
                return {
                    "admitted": False,
                    "reason": "MIRAS_ZERO_SURPRISE_DUPLICATE",
                    "existing_obs_id": latest.obs_id,
                    "surprise": 0.0,
                }

        # Surprise score = 1.0 for brand-new entity/attribute or contradiction; 0.6 for temporal update
        if not existing_ids:
            surprise = 1.0
        elif prior_active and any(r.value != value for r in prior_active):
            surprise = 1.0
        else:
            surprise = 0.65

        if surprise < self.surprise_threshold:
            self.duplicates_filtered += 1
            return {"admitted": False, "reason": "BELOW_SURPRISE_THRESHOLD", "surprise": surprise}

        self._counter += 1
        obs_id = f"OBS_{self._counter:05d}"

        # Bi-temporal interval maintenance:
        # 1. Any earlier belief whose valid_from < t_event and valid_until > t_event gets closed at t_event.
        # 2. If a future belief already exists with valid_from > t_event (out-of-order ingestion!),
        #    clamp the new belief's valid_until to the earliest future valid_from!
        superseded_ids: list[str] = []
        cascaded_ids: list[str] = []
        valid_until = math.inf
        for rid in existing_ids:
            rec = self._records[rid]
            if rec.retracted or rec.invalidated_by is not None:
                continue
            if rec.event_time < t_event and rec.valid_until > t_event:
                rec.valid_until = t_event
                rec.superseded_by = obs_id
                superseded_ids.append(rid)
                self.supersessions_applied += 1
                # Propagate downstream invalidation on DBSP bus + RECON provenance DAG!
                self.dbsp.analyze_impact(rid, mark_stale=True)
                cascaded_ids.extend(self._cascade_invalidate(rid, obs_id, t_event))
            elif (
                rec.event_time == t_event
                and (rec.ingestion_time < t_ingest or retract)
                and rec.valid_until >= t_event
            ):
                # Same event_time corrected at a later ingestion_time or explicitly retracted -> newer wins!
                rec.valid_until = t_event
                rec.superseded_by = obs_id
                superseded_ids.append(rid)
                self.supersessions_applied += 1
                self.dbsp.analyze_impact(rid, mark_stale=True)
                cascaded_ids.extend(self._cascade_invalidate(rid, obs_id, t_event))
            elif rec.event_time > t_event and rec.event_time < valid_until:
                valid_until = rec.event_time

        deps_tuple = tuple(str(d) for d in depends_on if d)
        obs = TemporalObservation(
            obs_id=obs_id,
            entity=entity,
            attribute=attribute,
            value=value,
            event_time=t_event,
            ingestion_time=t_ingest,
            valid_from=t_event,
            valid_until=valid_until,
            raw_span=raw_span,
            source_id=source_id,
            surprise=surprise,
            superseded_by=None,
            retracted=bool(retract),
            depends_on=deps_tuple,
            invalidated_by=None,
        )
        self._records[obs_id] = obs
        self._by_key[sk].append(obs_id)
        for parent_id in deps_tuple:
            self._dependents[parent_id].add(obs_id)
        self._timeline.append(obs_id)
        self._subspace_dirty = True

        self.dbsp.ingest_delta(
            obs_id,
            key_str,
            {"value": value, "raw_span": raw_span, "retracted": bool(retract)},
            valid_from=t_event,
            valid_to=valid_until,
            depends_on=depends_on,
            supersedes=superseded_ids[-1] if superseded_ids else None,
        )

        # If this observation asserts membership in a group (`team`/`group`/`department`), apply active universal rules!
        if not retract and self._norm(attribute) in ("team", "group", "department", "member_of"):
            self._apply_universal_rules_to_member(entity, str(value), t_event, obs_id)

        return {
            "admitted": True,
            "obs_id": obs_id,
            "surprise": round(surprise, 4),
            "superseded": superseded_ids,
            "cascaded_invalidations": cascaded_ids,
            "valid_from": t_event,
            "valid_until": None if math.isinf(valid_until) else valid_until,
        }

    def query(
        self,
        *,
        entity: str,
        attribute: str,
        as_of_event_time: float | None = None,
        as_of_ingestion_time: float | None = None,
    ) -> dict[str, Any]:
        """2-Hop Contradiction-Verified Bi-Temporal Query.

        Hop 1: Retrieve all observations for `(entity, attribute)` plus DBSP validity history.
        Hop 2: Re-verify bi-temporal windows `(valid_from <= t_event < valid_until)` and
               `(ingestion_time <= t_ingest)`, inspect raw source spans, eliminate superseded
               and retracted assertions, and fail-closed on unresolved ties.
        """
        sk = self._slot_key(entity, attribute)
        all_ids = self._by_key.get(sk, [])
        if not all_ids:
            return {
                "found": False,
                "value": None,
                "hop2_verified": True,
                "conflict_detected": False,
                "stale_eliminated": 0,
                "citations": [],
            }

        # Hop 1: collect all historical candidates respecting ingestion visibility
        t_ingest = math.inf if as_of_ingestion_time is None else float(as_of_ingestion_time)
        visible = [self._records[rid] for rid in all_ids if self._records[rid].ingestion_time <= t_ingest]
        if not visible:
            return {
                "found": False,
                "value": None,
                "hop2_verified": True,
                "conflict_detected": False,
                "stale_eliminated": len(all_ids),
                "citations": [],
            }

        # Effective query event time: explicit point-in-time OR latest known event_time
        t_event = (
            max(r.event_time for r in visible)
            if as_of_event_time is None
            else float(as_of_event_time)
        )

        # Hop 2: Raw-span & bi-temporal recomputation over visible history (exact even for past ingestion views!)
        eligible = [r for r in visible if r.event_time <= t_event]
        if not eligible:
            return {
                "found": False,
                "value": None,
                "hop2_verified": True,
                "conflict_detected": False,
                "stale_eliminated": len(visible),
                "citations": [],
            }

        # Order chronologically by (event_time, ingestion_time); latest valid assertion supersedes older ones
        max_et = max(r.event_time for r in eligible)
        at_latest_et = [r for r in eligible if r.event_time == max_et]
        max_it = max(r.ingestion_time for r in at_latest_et)
        winners = [r for r in at_latest_et if r.ingestion_time == max_it]

        stale_eliminated = len(visible) - len(winners)
        self.stale_eliminated_total += max(0, stale_eliminated)

        # Filter retractions & RECON cascading provenance invalidations
        active_winners = [r for r in winners if not r.retracted and r.invalidated_by is None]
        if not active_winners:
            invalidated_causes = [r.invalidated_by for r in winners if r.invalidated_by is not None]
            return {
                "found": False,
                "value": None,
                "retracted": any(r.retracted for r in winners),
                "invalidated_by": invalidated_causes[0] if invalidated_causes else None,
                "hop2_verified": True,
                "conflict_detected": False,
                "stale_eliminated": stale_eliminated + len(winners),
                "citations": [
                    {
                        "obs_id": r.obs_id,
                        "event_time": r.event_time,
                        "raw_span": r.raw_span,
                        "invalidated_by": r.invalidated_by,
                    }
                    for r in winners
                ],
            }

        # Check for true simultaneous contradiction (two distinct values at exact same event_time & ingestion_time)
        distinct_vals = {repr(r.value) for r in active_winners}
        if len(distinct_vals) > 1:
            return {
                "found": False,
                "value": None,
                "hop2_verified": True,
                "conflict_detected": True,
                "conflicting_values": [r.value for r in active_winners],
                "stale_eliminated": stale_eliminated,
                "citations": [
                    {
                        "obs_id": r.obs_id,
                        "event_time": r.event_time,
                        "ingestion_time": r.ingestion_time,
                        "raw_span": r.raw_span,
                        "source_id": r.source_id,
                    }
                    for r in active_winners
                ],
            }

        win = active_winners[0]
        # Verify raw_span non-emptiness (Hop-2 provenance check)
        span_ok = bool(win.raw_span and str(win.raw_span).strip())
        return {
            "found": True,
            "value": win.value,
            "obs_id": win.obs_id,
            "event_time": win.event_time,
            "ingestion_time": win.ingestion_time,
            "raw_span": win.raw_span,
            "source_id": win.source_id,
            "hop2_verified": span_ok,
            "conflict_detected": False,
            "stale_eliminated": stale_eliminated,
            "supersession_chain": [r.obs_id for r in sorted(visible, key=lambda x: (x.event_time, x.ingestion_time))],
            "citations": [
                {
                    "obs_id": win.obs_id,
                    "event_time": win.event_time,
                    "ingestion_time": win.ingestion_time,
                    "raw_span": win.raw_span,
                    "source_id": win.source_id,
                }
            ],
        }

    def _apply_universal_rules_to_member(
        self, entity: str, group_val: str, event_time: float, membership_obs_id: str
    ) -> list[dict[str, Any]]:
        """Propagate active first-order universal rules (`Nobody/Everyone in <group> ...`) to `entity`."""
        gn = self._norm(group_val)
        applied: list[dict[str, Any]] = []
        for rule in self._universal_rules:
            if self._norm(rule["group"]) != gn:
                continue
            r_attr = rule["attribute"]
            r_val = rule["value"]
            if rule["polarity"] == "NEG":
                # Only retract if entity currently holds the negated value (or record explicit negation)
                cur = self.query(entity=entity, attribute=r_attr, as_of_event_time=event_time)
                if cur.get("found") and self._norm(str(cur.get("value"))) == self._norm(str(r_val)):
                    applied.append(
                        self.ingest(
                            entity=entity,
                            attribute=r_attr,
                            value=r_val,
                            raw_span=f"UNIVERSAL_NEG_PROPAGATION: {rule['raw_span']}",
                            event_time=max(event_time, float(rule["event_time"])),
                            source_id=f"universal_rule:{rule['rule_id']}",
                            depends_on=(membership_obs_id,),
                            retract=True,
                        )
                    )
            else:
                applied.append(
                    self.ingest(
                        entity=entity,
                        attribute=r_attr,
                        value=r_val,
                        raw_span=f"UNIVERSAL_POS_PROPAGATION: {rule['raw_span']}",
                        event_time=max(event_time, float(rule["event_time"])),
                        source_id=f"universal_rule:{rule['rule_id']}",
                        depends_on=(membership_obs_id,),
                    )
                )
        return applied

    def ingest_prose(
        self,
        text: str,
        *,
        event_time: float,
        source_id: str = "prose",
        depends_on: Sequence[str] = (),
    ) -> dict[str, Any]:
        """Compositional zero-weight natural-language ingestion (facts, updates, retractions, universal rules)."""
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if s.strip()]
        ingested: list[dict[str, Any]] = []
        rules_added: list[dict[str, Any]] = []
        verb_to_attr = {
            "works at": "employer",
            "moved to": "location",
            "lives in": "location",
            "is on the": "team",
            "is in the": "team",
            "joined the": "team",
            "uses": "tool",
            "prefers": "preference",
            "owns": "asset",
            "leads": "leads",
            "manages": "manages",
            "is": "status",
        }
        for sent in sentences:
            clean = sent.rstrip(".!?").strip()
            low = clean.lower()

            # 1. Universal negative quantifier: "Nobody on/in the <group> [team] uses/has <val>"
            m_uneg = re.match(
                r"^(?:nobody|no\s+one)\s+(?:on|in)\s+(?:the\s+)?([a-z0-9_\-\s]+?)\s+(uses|prefers|has|is)\s+(.+)$",
                low,
            )
            if m_uneg:
                grp = re.sub(r"\s+(?:team|group)$", "", m_uneg.group(1).strip())
                verb = m_uneg.group(2).strip()
                val = m_uneg.group(3).strip()
                attr = "tool" if verb == "uses" else ("preference" if verb == "prefers" else "status")
                rid = f"URULE_{len(self._universal_rules) + 1:04d}"
                rule = {
                    "rule_id": rid,
                    "polarity": "NEG",
                    "group": grp,
                    "attribute": attr,
                    "value": val,
                    "event_time": float(event_time),
                    "raw_span": clean,
                }
                self._universal_rules.append(rule)
                rules_added.append(rule)
                # Propagate immediately to all existing active members of `grp`!
                for (ent_n, attr_n), ids in list(self._by_key.items()):
                    if attr_n not in ("team", "group", "department", "member_of"):
                        continue
                    q_mem = self.query(entity=ent_n, attribute=attr_n, as_of_event_time=event_time)
                    if q_mem.get("found") and self._norm(str(q_mem["value"])) == self._norm(grp):
                        ingested.extend(
                            self._apply_universal_rules_to_member(ent_n, grp, event_time, str(q_mem["obs_id"]))
                        )
                continue

            # 2. Universal positive quantifier: "Everyone on/in the <group> uses/prefers <val>"
            m_upos = re.match(
                r"^(?:everyone|everybody|all\s+members\s+of)\s+(?:on|in)?\s*(?:the\s+)?([a-z0-9_\-\s]+?)\s+(uses|prefers|has)\s+(.+)$",
                low,
            )
            if m_upos:
                grp = re.sub(r"\s+(?:team|group)$", "", m_upos.group(1).strip())
                verb = m_upos.group(2).strip()
                val = m_upos.group(3).strip()
                attr = "tool" if verb == "uses" else ("preference" if verb == "prefers" else "status")
                rid = f"URULE_{len(self._universal_rules) + 1:04d}"
                rule = {
                    "rule_id": rid,
                    "polarity": "POS",
                    "group": grp,
                    "attribute": attr,
                    "value": val,
                    "event_time": float(event_time),
                    "raw_span": clean,
                }
                self._universal_rules.append(rule)
                rules_added.append(rule)
                for (ent_n, attr_n), ids in list(self._by_key.items()):
                    if attr_n not in ("team", "group", "department", "member_of"):
                        continue
                    q_mem = self.query(entity=ent_n, attribute=attr_n, as_of_event_time=event_time)
                    if q_mem.get("found") and self._norm(str(q_mem["value"])) == self._norm(grp):
                        ingested.extend(
                            self._apply_universal_rules_to_member(ent_n, grp, event_time, str(q_mem["obs_id"]))
                        )
                continue

            # 3. Explicit negation / retraction: "<Entity> no longer uses/works at/lives in <Val>"
            m_neg = re.match(
                r"^([A-Za-z0-9_\-]+(?:\s+[A-Za-z0-9_\-]+)?)\s+(?:no\s+longer|does\s+not|doesn't|stopped)\s+(uses?|works?\s+at|lives?\s+in|using)\s+(.+)$",
                clean,
                flags=re.IGNORECASE,
            )
            if m_neg:
                ent = m_neg.group(1).strip()
                v_raw = m_neg.group(2).lower().strip()
                val = m_neg.group(3).strip()
                attr = "tool" if "us" in v_raw else ("employer" if "work" in v_raw else "location")
                ingested.append(
                    self.ingest(
                        entity=ent,
                        attribute=attr,
                        value=val,
                        raw_span=clean,
                        event_time=event_time,
                        source_id=source_id,
                        depends_on=depends_on,
                        retract=True,
                    )
                )
                continue

            # 4. General declarative relational assertion: "<Entity> <verb> <Value>"
            matched_fact = False
            for verb, attr in sorted(verb_to_attr.items(), key=lambda kv: -len(kv[0])):
                m = re.match(
                    rf"^([A-Za-z0-9_\-]+(?:\s+[A-Za-z0-9_\-]+)?)\s+{re.escape(verb)}\s+(.+)$",
                    clean,
                    flags=re.IGNORECASE,
                )
                if m:
                    ent = m.group(1).strip()
                    val = m.group(2).strip()
                    if attr == "team":
                        val = re.sub(r"\s+(?:team|group)$", "", val, flags=re.IGNORECASE).strip()
                    ingested.append(
                        self.ingest(
                            entity=ent,
                            attribute=attr,
                            value=val,
                            raw_span=clean,
                            event_time=event_time,
                            source_id=source_id,
                            depends_on=depends_on,
                        )
                    )
                    matched_fact = True
                    break
            if not matched_fact:
                # Store unstructured span cleanly under normalized subject token so nothing is lost
                toks = re.findall(r"[A-Za-z0-9_\-]+", clean)
                ent = toks[0] if toks else "note"
                ingested.append(
                    self.ingest(
                        entity=ent,
                        attribute="statement",
                        value=clean,
                        raw_span=clean,
                        event_time=event_time,
                        source_id=source_id,
                        depends_on=depends_on,
                    )
                )

        return {
            "sentences_processed": len(sentences),
            "facts_ingested": ingested,
            "universal_rules_added": len(rules_added),
        }

    @staticmethod
    def _ncd_similarity(a: str, b: str) -> float:
        """Zero-parameter Normalized Compression Distance (zlib-MDL) similarity in [0, 1]."""
        ba = a.lower().encode("utf-8", errors="ignore")
        bb = b.lower().encode("utf-8", errors="ignore")
        if not ba or not bb:
            return 0.0
        ca = len(zlib.compress(ba, level=6))
        cb = len(zlib.compress(bb, level=6))
        cab = len(zlib.compress(ba + b" " + bb, level=6))
        ncd = (cab - min(ca, cb)) / max(1, max(ca, cb))
        return max(0.0, min(1.0, 1.0 - ncd))

    def search_observations(self, question: str, *, top_k: int = 5, active_only: bool = True) -> list[dict[str, Any]]:
        """Hybrid zero-weight retrieval: Lexical + BinaryHV (2048-bit HDC) + Subspace + zlib-MDL."""
        pool = [
            self._records[rid]
            for rid in self._timeline
            if not self._records[rid].retracted
            and self._records[rid].invalidated_by is None
            and (not active_only or math.isinf(self._records[rid].valid_until))
        ]
        if not pool:
            return []
        texts = [f"{r.entity} {r.attribute} {r.value} {r.raw_span}" for r in pool]
        enc = SubspaceMemoryEncoder(n_components=min(32, max(2, len(texts))))
        enc.fit_conversation(texts)
        scores = enc.query_scores(question)

        # Optional 2048-bit BinaryHV similarity from awakened dark `hdc_semantic_engine_v1`
        hv_fn = None
        try:
            from canonical.swe_kernel.hdc_semantic_engine_v1 import hv_similarity, seed_hv

            def _hv_text(t: str) -> int:
                acc = 0
                for tok in set(re.findall(r"[a-z0-9_]+", t.lower())):
                    acc ^= seed_hv(tok)
                return acc

            q_hv = _hv_text(question)
            hv_fn = lambda t: max(0.0, float(hv_similarity(q_hv, _hv_text(t))))
        except Exception:
            hv_fn = None

        q_toks = set(re.findall(r"[a-z0-9_]+", question.lower()))
        ranked: list[tuple[float, TemporalObservation]] = []
        for idx, rec in enumerate(pool):
            txt = texts[idx]
            r_toks = set(re.findall(r"[a-z0-9_]+", txt.lower()))
            lex = len(q_toks & r_toks) / max(1, len(q_toks))
            sub_sc = float(scores[idx]) if idx < len(scores) else 0.0
            mdl_sc = self._ncd_similarity(question, txt)
            hv_sc = hv_fn(txt) if hv_fn is not None else 0.0
            total = 0.45 * lex + 0.25 * sub_sc + 0.20 * mdl_sc + 0.10 * hv_sc
            ranked.append((total, rec))
        ranked.sort(key=lambda x: x[0], reverse=True)
        return [
            {**rec.to_dict(), "relevance_score": round(sc, 4)}
            for sc, rec in ranked[: max(1, int(top_k))]
        ]


# ===========================================================================
# ORGAN 4: WorldCore — Zero-Overfit PoE-World + Surprise Induction + RAM A*
# ===========================================================================


@dataclass
class InducedPhysicsBelief:
    """Strictly palette-invariant physics parameters induced purely from live transitions."""

    bg_color: int | None = None
    avatar_color: int | None = None
    # action_id -> (dr, dc) learned purely from observed avatar displacement!
    action_deltas: dict[int, tuple[int, int]] = field(default_factory=dict)
    solid_colors: set[int] = field(default_factory=set)
    pushable_colors: set[int] = field(default_factory=set)
    goal_colors: set[int] = field(default_factory=set)
    # Non-local causal mechanics induced ONLY upon prediction surprise:
    # portal_map[(r, c)] = (dest_r, dest_c)
    portal_map: dict[tuple[int, int], tuple[int, int]] = field(default_factory=dict)
    # switch_triggers[(r, c)] = list of ((br, bc), new_color) remote deltas
    switch_triggers: dict[tuple[int, int], list[tuple[tuple[int, int], int]]] = field(default_factory=dict)
    # Ice-slide flag induced when avatar slides >= 2 steps on a single directional action
    ice_slide: bool = False
    # Cell stride (in pixels) for macro-tiled grids (1 for single-cell grids, k for kxk blocks)
    step_stride: int = 1


# Type for modular PoE-World Python expert:
# (grid, action_id, belief) -> predicted next grid (np.ndarray)
PhysicsExpertFn = Callable[[Any, int, InducedPhysicsBelief], Any]


def _find_avatar_cell(grid: np.ndarray, avatar_color: int | None) -> tuple[int, int] | None:
    if avatar_color is None:
        return None
    ys, xs = np.where(grid == avatar_color)
    if len(ys) == 0:
        return None
    # Use top-left of connected avatar block (works for 1x1 and kxk sprites)
    return (int(ys.min()), int(xs.min()))


def _avatar_footprint(grid: np.ndarray, avatar_color: int) -> list[tuple[int, int]]:
    ys, xs = np.where(grid == avatar_color)
    if len(ys) == 0:
        return []
    r0, c0 = int(ys.min()), int(xs.min())
    return [(int(y - r0), int(x - c0)) for y, x in zip(ys, xs)]


def _expert_noop(grid: np.ndarray, _action: int, _belief: InducedPhysicsBelief) -> np.ndarray:
    return grid.copy()


def _expert_avatar_step(grid: np.ndarray, action: int, belief: InducedPhysicsBelief) -> np.ndarray:
    """Modular Expert 1: Rigid avatar translation with wall collision + portals + switch triggers."""
    out = grid.copy()
    if belief.avatar_color is None or belief.bg_color is None or action not in belief.action_deltas:
        return out
    pos = _find_avatar_cell(out, belief.avatar_color)
    if pos is None:
        return out
    dr, dc = belief.action_deltas[action]
    h, w = out.shape
    nr, nc = pos[0] + dr, pos[1] + dc
    if not (0 <= nr < h and 0 <= nc < w):
        return out
    dest_col = int(out[nr, nc])
    if dest_col in belief.solid_colors:
        return out
    # Apply induced portal warp if landing cell is a known portal
    final_r, final_c = belief.portal_map.get((nr, nc), (nr, nc))
    if not (0 <= final_r < h and 0 <= final_c < w):
        return out
    out[pos[0], pos[1]] = belief.bg_color
    out[final_r, final_c] = belief.avatar_color
    # Apply induced remote switch/barrier trigger if stepping onto trigger cell
    for trig_pos in ((nr, nc), (final_r, final_c)):
        if trig_pos in belief.switch_triggers:
            for (br, bc), new_c in belief.switch_triggers[trig_pos]:
                if 0 <= br < h and 0 <= bc < w and (br, bc) != (final_r, final_c):
                    out[br, bc] = new_c
    return out


def _expert_sokoban_push(grid: np.ndarray, action: int, belief: InducedPhysicsBelief) -> np.ndarray:
    """Modular Expert 2: Avatar translation + Sokoban push physics + switches + portals."""
    out = grid.copy()
    if belief.avatar_color is None or belief.bg_color is None or action not in belief.action_deltas:
        return out
    pos = _find_avatar_cell(out, belief.avatar_color)
    if pos is None:
        return out
    dr, dc = belief.action_deltas[action]
    h, w = out.shape
    nr, nc = pos[0] + dr, pos[1] + dc
    if not (0 <= nr < h and 0 <= nc < w):
        return out
    dest_col = int(out[nr, nc])
    if dest_col in belief.solid_colors:
        return out
    if dest_col in belief.pushable_colors:
        br, bc = nr + dr, nc + dc
        if not (0 <= br < h and 0 <= bc < w):
            return out
        behind_col = int(out[br, bc])
        if behind_col in belief.solid_colors or behind_col in belief.pushable_colors:
            return out
        out[br, bc] = dest_col
        out[nr, nc] = belief.avatar_color
        out[pos[0], pos[1]] = belief.bg_color
        if (br, bc) in belief.switch_triggers:
            for (tr, tc), new_c in belief.switch_triggers[(br, bc)]:
                if 0 <= tr < h and 0 <= tc < w:
                    out[tr, tc] = new_c
        return out
    return _expert_avatar_step(grid, action, belief)


def _expert_ice_slide(grid: np.ndarray, action: int, belief: InducedPhysicsBelief) -> np.ndarray:
    """Modular Expert 3: Frictionless ice-slide inertia until wall/obstacle + portals + switches."""
    out = grid.copy()
    if belief.avatar_color is None or belief.bg_color is None or action not in belief.action_deltas:
        return out
    pos = _find_avatar_cell(out, belief.avatar_color)
    if pos is None:
        return out
    dr, dc = belief.action_deltas[action]
    h, w = out.shape
    r, c = pos
    moved = False
    for _ in range(max(h, w)):
        nr, nc = r + dr, c + dc
        if not (0 <= nr < h and 0 <= nc < w):
            break
        cell_c = int(out[nr, nc])
        if cell_c in belief.solid_colors or cell_c in belief.pushable_colors:
            break
        r, c = nr, nc
        moved = True
        if (r, c) in belief.portal_map:
            r, c = belief.portal_map[(r, c)]
            break
        if (r, c) in belief.switch_triggers or cell_c in belief.goal_colors:
            break
    if not moved:
        return out
    out[pos[0], pos[1]] = belief.bg_color
    out[r, c] = belief.avatar_color
    if (r, c) in belief.switch_triggers:
        for (br, bc), new_c in belief.switch_triggers[(r, c)]:
            if 0 <= br < h and 0 <= bc < w and (br, bc) != (r, c):
                out[br, bc] = new_c
    return out


class WorldCore:
    """Zero-overfit PoE-World programmatic world model + surprise induction + RAM A* planner.

    Learns environment physics online from raw pixel/grid transitions with:
      - ZERO game IDs,
      - ZERO hardcoded colors (100% invariant to arbitrary color permutations),
      - ZERO hardcoded action-to-direction mappings (discovers controls online!),
      - ZERO public-game twins.
    """

    def __init__(
        self,
        *,
        surprise_threshold: float = 1e-6,
        eta: float = 4.0,
        expert_synthesizer: Callable[[list[tuple[np.ndarray, int, np.ndarray]]], tuple[str, PhysicsExpertFn] | None]
        | None = None,
    ) -> None:
        self.surprise_threshold = float(surprise_threshold)
        self.eta = float(eta)
        self.expert_synthesizer = expert_synthesizer
        self.belief = InducedPhysicsBelief()
        self.experts: dict[str, PhysicsExpertFn] = {
            "noop": _expert_noop,
            "avatar_step": _expert_avatar_step,
            "sokoban_push": _expert_sokoban_push,
            "ice_slide": _expert_ice_slide,
        }
        self.expert_weights: dict[str, float] = {k: 1.0 / len(self.experts) for k in self.experts}
        self.transitions: list[tuple[np.ndarray, int, np.ndarray]] = []
        self.surprises_triggered = 0
        self.ram_nodes_expanded = 0
        self.macro_library: dict[str, list[int]] = {}  # TheoryCoder-2 reusable subgoal macros

    def reset_episode_beliefs(self, *, keep_macros: bool = True) -> None:
        self.belief = InducedPhysicsBelief()
        self.expert_weights = {k: 1.0 / len(self.experts) for k in self.experts}
        self.transitions.clear()
        if not keep_macros:
            self.macro_library.clear()

    def register_expert(self, name: str, fn: PhysicsExpertFn, *, initial_weight: float = 0.5) -> None:
        """Register an F3-synthesized modular Python physics expert into the PoE-World ensemble."""
        self.experts[name] = fn
        self.expert_weights[name] = float(initial_weight)
        self._normalize_weights()

    def _normalize_weights(self) -> None:
        total = sum(max(1e-9, w) for w in self.expert_weights.values())
        for k in list(self.expert_weights):
            self.expert_weights[k] = max(1e-9, self.expert_weights[k]) / total

    def dominant_expert_name(self) -> str:
        # Exclude noop when an active physics expert has competitive weight
        non_noop = {k: v for k, v in self.expert_weights.items() if k != "noop"}
        if non_noop:
            best_active = max(non_noop.items(), key=lambda kv: kv[1])
            if best_active[1] >= 0.15:
                return best_active[0]
        return max(self.expert_weights.items(), key=lambda kv: kv[1])[0]

    def predict(self, grid: np.ndarray, action: int) -> np.ndarray:
        """Predict next grid state using the highest-weight PoE-World physics expert."""
        name = self.dominant_expert_name()
        return self.experts[name](grid, action, self.belief)

    @staticmethod
    def _grid_error(pred: np.ndarray, actual: np.ndarray) -> float:
        if pred.shape != actual.shape:
            return 1.0
        return float(np.count_nonzero(pred != actual)) / max(1, int(actual.size))

    def observe_transition(
        self,
        grid_before: np.ndarray,
        action: int,
        grid_after: np.ndarray,
    ) -> dict[str, Any]:
        """Update PoE-World expert weights online and trigger surprise-driven induction on error."""
        self.transitions.append((grid_before.copy(), int(action), grid_after.copy()))

        # 1. Compute pre-update prediction surprise
        pred_before = self.predict(grid_before, action)
        surprise = self._grid_error(pred_before, grid_after)

        # 2. If prediction error exceeds surprise threshold -> induce missing physics from diff!
        induced_events: list[str] = []
        if surprise > self.surprise_threshold or action not in self.belief.action_deltas:
            if surprise > self.surprise_threshold:
                self.surprises_triggered += 1
            induced_events = self._induce_from_transition(grid_before, action, grid_after)

        # 3. Multiplicative-weight update across all PoE-World experts on this transition
        for name, fn in self.experts.items():
            try:
                p = fn(grid_before, action, self.belief)
                err = self._grid_error(p, grid_after)
            except Exception:
                err = 1.0
            # Penalize pixel errors sharply; slightly prefer non-noop on moving transitions
            moved = not np.array_equal(grid_before, grid_after)
            if name == "noop" and moved:
                err = max(err, 0.25)
            self.expert_weights[name] *= math.exp(-self.eta * err * 20.0)
        self._normalize_weights()

        # 4. If residual error remains AFTER internal induction, optionally call F3 expert synthesizer
        post_pred = self.predict(grid_before, action)
        post_err = self._grid_error(post_pred, grid_after)
        if post_err > self.surprise_threshold and self.expert_synthesizer is not None:
            synth = self.expert_synthesizer(self.transitions)
            if synth is not None:
                sname, sfn = synth
                self.register_expert(sname, sfn, initial_weight=1.0)
                induced_events.append(f"F3_SYNTH_EXPERT:{sname}")
                post_err = self._grid_error(self.predict(grid_before, action), grid_after)

        return {
            "surprise_before": round(surprise, 5),
            "error_after": round(post_err, 5),
            "induced": induced_events,
            "dominant_expert": self.dominant_expert_name(),
            "weights": {k: round(v, 4) for k, v in self.expert_weights.items()},
        }

    def _induce_from_transition(
        self,
        g0: np.ndarray,
        action: int,
        g1: np.ndarray,
    ) -> list[str]:
        """Purely palette-invariant, coordinate-free online induction from a single pixel diff."""
        events: list[str] = []
        h, w = g0.shape
        diff_mask = g0 != g1
        diff_coords = list(zip(*np.where(diff_mask)))

        # Infer background color if unknown: most frequent interior color (excluding solid border frame)
        if self.belief.bg_color is None:
            inner = g0[1:-1, 1:-1] if (h >= 3 and w >= 3) else g0
            vals, cnts = np.unique(inner, return_counts=True)
            self.belief.bg_color = int(vals[int(np.argmax(cnts))])
            events.append(f"bg={self.belief.bg_color}")

        # Case A: No-op transition -> infer solid wall in the direction of `action`!
        if not diff_coords:
            if self.belief.avatar_color is not None and action in self.belief.action_deltas:
                pos = _find_avatar_cell(g0, self.belief.avatar_color)
                if pos is not None:
                    dr, dc = self.belief.action_deltas[action]
                    nr, nc = pos[0] + dr, pos[1] + dc
                    if 0 <= nr < h and 0 <= nc < w:
                        blocker = int(g0[nr, nc])
                        if blocker != self.belief.bg_color and blocker != self.belief.avatar_color:
                            # Only mark solid if not blocked by pushable-against-wall
                            br, bc = nr + dr, nc + dc
                            if blocker in self.belief.pushable_colors and 0 <= br < h and 0 <= bc < w:
                                b2 = int(g0[br, bc])
                                if b2 != self.belief.bg_color and b2 not in self.belief.pushable_colors:
                                    self.belief.solid_colors.add(b2)
                                    events.append(f"solid={b2}")
                            else:
                                self.belief.solid_colors.add(blocker)
                                events.append(f"solid={blocker}")
            return events

        # Identify vanished vs appeared cells by color
        vanished: dict[int, list[tuple[int, int]]] = collections.defaultdict(list)
        appeared: dict[int, list[tuple[int, int]]] = collections.defaultdict(list)
        for r, c in diff_coords:
            c0, c1 = int(g0[r, c]), int(g1[r, c])
            vanished[c0].append((int(r), int(c)))
            appeared[c1].append((int(r), int(c)))

        # Identify which color is the controllable avatar (appears at 1 cell, vanishes at 1 cell,
        # and leaves background color behind)
        moved_colors: list[tuple[int, tuple[int, int], tuple[int, int]]] = []
        for col, a_cells in appeared.items():
            v_cells = vanished.get(col, [])
            if len(a_cells) == 1 and len(v_cells) == 1 and col != self.belief.bg_color:
                moved_colors.append((col, v_cells[0], a_cells[0]))

        # Refine background color from what replaced the avatar's vacated cell
        if self.belief.avatar_color is None and moved_colors:
            # Prefer a color that is unique (count == 1) on the board!
            for col, vpos, apos in moved_colors:
                if int(np.count_nonzero(g0 == col)) == 1:
                    self.belief.avatar_color = col
                    # The color left behind at vpos is the true floor/bg color
                    self.belief.bg_color = int(g1[vpos[0], vpos[1]])
                    events.append(f"avatar={col}")
                    break
            if self.belief.avatar_color is None:
                col, vpos, _ = moved_colors[0]
                self.belief.avatar_color = col
                self.belief.bg_color = int(g1[vpos[0], vpos[1]])
                events.append(f"avatar={col}")

        # Track avatar's exact old -> new position
        av_old: tuple[int, int] | None = None
        av_new: tuple[int, int] | None = None
        if self.belief.avatar_color is not None:
            for col, vpos, apos in moved_colors:
                if col == self.belief.avatar_color:
                    av_old, av_new = vpos, apos
                    break

        if av_old is not None and av_new is not None:
            dr_raw = av_new[0] - av_old[0]
            dc_raw = av_new[1] - av_old[1]
            manhattan = abs(dr_raw) + abs(dc_raw)

            # 1. Unit step -> learn action_deltas[action] directly!
            if manhattan == 1:
                self.belief.action_deltas[action] = (dr_raw, dc_raw)
                events.append(f"act[{action}]=({dr_raw},{dc_raw})")
            elif (dr_raw == 0 or dc_raw == 0) and manhattan >= 2:
                # Check if unobstructed path -> ice slide inertia!
                udr = 0 if dr_raw == 0 else (1 if dr_raw > 0 else -1)
                udc = 0 if dc_raw == 0 else (1 if dc_raw > 0 else -1)
                # Check if cell beyond av_new is non-bg (obstacle stopping slide) or edge
                stop_r, stop_c = av_new[0] + udr, av_new[1] + udc
                hit_edge = not (0 <= stop_r < h and 0 <= stop_c < w)
                hit_obs = (not hit_edge) and int(g0[stop_r, stop_c]) != self.belief.bg_color
                if hit_edge or hit_obs:
                    self.belief.ice_slide = True
                    self.belief.action_deltas[action] = (udr, udc)
                    if hit_obs:
                        self.belief.solid_colors.add(int(g0[stop_r, stop_c]))
                    events.append(f"ice_slide_act[{action}]=({udr},{udc})")
                else:
                    # Non-local jump along axis -> portal warp!
                    if action in self.belief.action_deltas:
                        ddr, ddc = self.belief.action_deltas[action]
                        entry = (av_old[0] + ddr, av_old[1] + ddc)
                        self.belief.portal_map[entry] = av_new
                        events.append(f"portal:{entry}->{av_new}")
            else:
                # Non-axis non-local teleport -> portal warp!
                if action in self.belief.action_deltas:
                    ddr, ddc = self.belief.action_deltas[action]
                    entry = (av_old[0] + ddr, av_old[1] + ddc)
                    self.belief.portal_map[entry] = av_new
                    events.append(f"portal:{entry}->{av_new}")

            # 2. Check if another object was pushed by the EXACT same delta (Sokoban!)
            if action in self.belief.action_deltas:
                udr, udc = self.belief.action_deltas[action]
                for col, vpos, apos in moved_colors:
                    if col == self.belief.avatar_color:
                        continue
                    if vpos == av_new and apos == (av_new[0] + udr, av_new[1] + udc):
                        self.belief.pushable_colors.add(col)
                        self.belief.solid_colors.discard(col)
                        events.append(f"pushable={col}")

            # 3. Check for remote causal side-effects (switch / key opening remote barrier/door!)
            local_cells = {av_old, av_new}
            for col, vpos, apos in moved_colors:
                if col in self.belief.pushable_colors:
                    local_cells.add(vpos)
                    local_cells.add(apos)
            remote_deltas: list[tuple[tuple[int, int], int]] = []
            for r, c in diff_coords:
                if (r, c) not in local_cells:
                    remote_deltas.append(((int(r), int(c)), int(g1[r, c])))
            if remote_deltas:
                # Trigger cell is either where avatar landed OR where a pushed box landed
                trig_cell = av_new
                for col, _vpos, apos in moved_colors:
                    if col in self.belief.pushable_colors:
                        trig_cell = apos
                        break
                self.belief.switch_triggers[trig_cell] = remote_deltas
                events.append(f"switch:{trig_cell}->len({len(remote_deltas)})")

        return events

    def plan_in_ram(
        self,
        start_grid: np.ndarray,
        goal_fn: Callable[[np.ndarray], bool],
        available_actions: Sequence[int],
        *,
        heuristic_fn: Callable[[np.ndarray], float] | None = None,
        max_nodes: int = 2500,
    ) -> list[int] | None:
        """Zero-action-cost in-RAM A*/BFS planner over the currently induced PoE-World model."""
        if goal_fn(start_grid):
            return []
        acts = [int(a) for a in available_actions if int(a) in self.belief.action_deltas]
        if not acts:
            return None

        start_key = start_grid.tobytes()
        h0 = float(heuristic_fn(start_grid)) if heuristic_fn else 0.0
        pq: list[tuple[float, int, int, np.ndarray, list[int]]] = [(h0, 0, 0, start_grid.copy(), [])]
        best_g: dict[bytes, int] = {start_key: 0}
        tie = 0
        expanded = 0

        while pq and expanded < max_nodes:
            _f, g, _t, cur, path = heapq.heappop(pq)
            if g > best_g.get(cur.tobytes(), 10**9):
                continue
            expanded += 1
            self.ram_nodes_expanded += 1
            for a in acts:
                nxt = self.predict(cur, a)
                if np.array_equal(nxt, cur):
                    continue
                npath = path + [a]
                if goal_fn(nxt):
                    return npath
                nkey = nxt.tobytes()
                ng = g + 1
                if ng < best_g.get(nkey, 10**9):
                    best_g[nkey] = ng
                    tie += 1
                    nh = float(heuristic_fn(nxt)) if heuristic_fn else 0.0
                    heapq.heappush(pq, (ng + nh, ng, tie, nxt, npath))
        return None

    def play_grid_episode(
        self,
        get_obs: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
        step_fn: Callable[[int], tuple[np.ndarray, Sequence[int], str, int]],
        reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]] | None = None,
        *,
        budget: int = 120,
        start_level: int = 0,
    ) -> dict[str, Any]:
        """Solve an unseen discrete grid game via PoE-World online induction + RAM A* CEGAR."""
        grid, avail, st_name, lvl = get_obs()
        avail_list = [int(a) for a in avail if int(a) in (1, 2, 3, 4)]
        if not avail_list:
            avail_list = [int(a) for a in avail]

        actions_used = 0
        visited_positions: set[tuple[int, int]] = set()
        re_plans = 0

        def _is_done() -> bool:
            return st_name == "WIN" or lvl > start_level

        def _do_step(aid: int) -> tuple[bool, dict[str, Any]]:
            nonlocal grid, avail, st_name, lvl, actions_used
            g_prev = grid.copy()
            grid, avail, st_name, lvl = step_fn(aid)
            actions_used += 1
            obs_info = self.observe_transition(g_prev, aid, grid)
            if self.belief.avatar_color is not None:
                p = _find_avatar_cell(grid, self.belief.avatar_color)
                if p is not None:
                    visited_positions.add(p)
            return obs_info["surprise_before"] > self.surprise_threshold, obs_info

        # Phase 1: Epistemic probing — try each unknown directional action until controls are discovered
        for aid in avail_list:
            if _is_done() or actions_used >= budget:
                break
            if aid not in self.belief.action_deltas:
                _do_step(aid)
                if st_name == "GAME_OVER" and reset_fn is not None and actions_used < budget:
                    grid, avail, st_name, lvl = reset_fn()
                    actions_used += 1

        # If some directional actions were blocked on the initial tile, retry them once avatar moves
        if self.belief.avatar_color is not None:
            p0 = _find_avatar_cell(grid, self.belief.avatar_color)
            if p0 is not None:
                visited_positions.add(p0)

        # Phase 2: Alternating RAM A* planning & live CEGAR execution
        # Candidate goal/subgoal targets: rare non-bg, non-avatar, non-solid cells (goals, switches, portals, boxes)
        def _interesting_cells(g: np.ndarray) -> list[tuple[int, int]]:
            vals, cnts = np.unique(g, return_counts=True)
            color_counts = {int(v): int(c) for v, c in zip(vals, cnts)}
            h, w = g.shape
            targets: list[tuple[int, int]] = []
            for r in range(h):
                for c in range(w):
                    col = int(g[r, c])
                    if (
                        col == self.belief.bg_color
                        or col == self.belief.avatar_color
                        or col in self.belief.solid_colors
                    ):
                        continue
                    # Rare markers (count <= 4) are high-priority goals/switches/portals/boxes
                    if color_counts.get(col, 999) <= 4:
                        targets.append((r, c))
            return targets

        tried_targets: set[tuple[int, int]] = set()
        probed_unknown_at: set[tuple[int, tuple[int, int] | None]] = set()
        no_progress_rounds = 0

        while not _is_done() and actions_used < budget:
            av_pos = _find_avatar_cell(grid, self.belief.avatar_color)
            # Only retry an unknown action if we haven't already tried it from this exact position!
            unprobed_here = [
                a for a in avail_list
                if a not in self.belief.action_deltas and (a, av_pos) not in probed_unknown_at
            ]
            if unprobed_here:
                a_try = unprobed_here[0]
                probed_unknown_at.add((a_try, av_pos))
                _do_step(a_try)
                continue

            plan: list[int] | None = None

            # Priority 1: If pushable objects AND distinct rare target markers exist -> RAM A* Sokoban push!
            if self.belief.pushable_colors:
                rare = _interesting_cells(grid)
                box_cells = [p for p in rare if int(grid[p[0], p[1]]) in self.belief.pushable_colors]
                goal_cells = [p for p in rare if int(grid[p[0], p[1]]) not in self.belief.pushable_colors]
                if box_cells and goal_cells:
                    goal_set = set(goal_cells)
                    push_cols = set(self.belief.pushable_colors)

                    def _sokoban_done(g: np.ndarray) -> bool:
                        return all(int(g[r, c]) in push_cols for (r, c) in goal_set)

                    def _sokoban_h(g: np.ndarray) -> float:
                        total_d = 0.0
                        for (gr, gc) in goal_set:
                            if int(g[gr, gc]) in push_cols:
                                continue
                            # Min distance from any pushable box to this goal
                            bpos = list(zip(*np.where(np.isin(g, list(push_cols)))))
                            if bpos:
                                total_d += min(abs(int(r) - gr) + abs(int(c) - gc) for r, c in bpos)
                        return total_d

                    plan = self.plan_in_ram(grid, _sokoban_done, avail_list, heuristic_fn=_sokoban_h, max_nodes=3500)

            # Priority 2: Plan in RAM to reach an untried rare object (goal, switch, portal, key!)
            if plan is None:
                rare = [p for p in _interesting_cells(grid) if p not in tried_targets and p != av_pos]
                if av_pos is not None:
                    rare.sort(key=lambda p: abs(p[0] - av_pos[0]) + abs(p[1] - av_pos[1]))
                for tgt in rare:
                    tr, tc = tgt
                    av_col = self.belief.avatar_color

                    def _reach_tgt(g: np.ndarray, _tr: int = tr, _tc: int = tc, _ac: int | None = av_col) -> bool:
                        return _ac is not None and int(g[_tr, _tc]) == _ac

                    def _dist_h(g: np.ndarray, _tr: int = tr, _tc: int = tc, _ac: int | None = av_col) -> float:
                        p = _find_avatar_cell(g, _ac)
                        return float(abs(p[0] - _tr) + abs(p[1] - _tc)) if p else 0.0

                    p_try = self.plan_in_ram(grid, _reach_tgt, avail_list, heuristic_fn=_dist_h, max_nodes=1800)
                    if p_try:
                        plan = p_try
                        tried_targets.add(tgt)
                        break

            # Priority 3: Epistemic frontier exploration in RAM — reach nearest unvisited floor cell
            if plan is None and self.belief.avatar_color is not None:
                av_col = self.belief.avatar_color

                def _reach_unvisited(g: np.ndarray, _ac: int = av_col) -> bool:
                    p = _find_avatar_cell(g, _ac)
                    return p is not None and p not in visited_positions

                plan = self.plan_in_ram(grid, _reach_unvisited, avail_list, max_nodes=1200)

            # Execute planned trajectory with live CEGAR surprise abort!
            if plan:
                no_progress_rounds = 0
                re_plans += 1
                executed: list[int] = []
                for step_a in plan:
                    if _is_done() or actions_used >= budget:
                        break
                    surprised, _info = _do_step(step_a)
                    executed.append(step_a)
                    if st_name == "GAME_OVER" and reset_fn is not None and actions_used < budget:
                        grid, avail, st_name, lvl = reset_fn()
                        actions_used += 1
                        break
                    if surprised:
                        # Live reality contradicted RAM model -> immediate CEGAR re-plan!
                        tried_targets.clear()
                        break
                if _is_done() and executed:
                    self.macro_library[f"macro_lvl_{start_level}"] = executed
            else:
                # Fallback single epistemic probe across actions (e.g. if a new corridor opened)
                no_progress_rounds += 1
                if no_progress_rounds > len(avail_list) * 2:
                    break
                aid = avail_list[(actions_used + no_progress_rounds) % len(avail_list)]
                surprised, _ = _do_step(aid)
                if surprised:
                    tried_targets.clear()

        return {
            "solved": _is_done(),
            "actions_used": actions_used,
            "dominant_expert": self.dominant_expert_name(),
            "expert_weights": {k: round(v, 4) for k, v in self.expert_weights.items()},
            "surprises_triggered": self.surprises_triggered,
            "ram_nodes_expanded": self.ram_nodes_expanded,
            "re_plans": re_plans,
            "induced_portals": len(self.belief.portal_map),
            "induced_switches": len(self.belief.switch_triggers),
            "induced_pushables": len(self.belief.pushable_colors),
            "ice_slide_detected": self.belief.ice_slide,
            "macros_compiled": len(self.macro_library),
        }

    def segment_grid_objects(
        self,
        grid: np.ndarray,
        *,
        bg_color: int | None = None,
        ignore_border_hud: bool = True,
    ) -> list[dict[str, Any]]:
        """Palette-invariant connected-component multi-pixel sprite segmentation (works on 64x64 or 1x1)."""
        arr = np.asarray(grid)
        if arr.ndim != 2 or arr.size == 0:
            return []
        h, w = arr.shape
        if bg_color is None:
            inner = arr[1:-1, 1:-1] if (h >= 4 and w >= 4) else arr
            vals, cnts = np.unique(inner, return_counts=True)
            bg_color = int(vals[int(np.argmax(cnts))])

        visited = np.zeros((h, w), dtype=bool)
        objs: list[dict[str, Any]] = []
        for r in range(h):
            for c in range(w):
                if visited[r, c]:
                    continue
                col = int(arr[r, c])
                if col == bg_color:
                    visited[r, c] = True
                    continue
                # 4-connected flood fill
                stack = [(r, c)]
                visited[r, c] = True
                cells: list[tuple[int, int]] = []
                rmin = rmax = r
                cmin = cmax = c
                while stack:
                    cr, cc = stack.pop()
                    cells.append((cr, cc))
                    if cr < rmin:
                        rmin = cr
                    if cr > rmax:
                        rmax = cr
                    if cc < cmin:
                        cmin = cc
                    if cc > cmax:
                        cmax = cc
                    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr, cc + dc
                        if 0 <= nr < h and 0 <= nc < w and not visited[nr, nc] and int(arr[nr, nc]) == col:
                            visited[nr, nc] = True
                            stack.append((nr, nc))
                area = len(cells)
                # Optionally filter full-span perimeter HUD/frame borders on large boards
                if ignore_border_hud and h >= 12 and w >= 12:
                    on_edge = (rmin == 0 and rmax <= 1) or (rmax == h - 1 and rmin >= h - 2)
                    if on_edge and (cmax - cmin + 1) >= int(0.7 * w):
                        continue
                cent_r = int(round(sum(x for x, _ in cells) / area))
                cent_c = int(round(sum(y for _, y in cells) / area))
                objs.append(
                    {
                        "color": col,
                        "area": area,
                        "bbox": (rmin, cmin, rmax, cmax),
                        "centroid": (cent_r, cent_c),
                        "is_square": (rmax - rmin) == (cmax - cmin),
                    }
                )
        # Sort rarest/most compact interactive sprites first
        color_freq = collections.Counter(o["color"] for o in objs)
        objs.sort(key=lambda o: (color_freq[o["color"]], o["area"], o["centroid"]))
        return objs

    def propose_click_targets(self, grid: np.ndarray, *, max_targets: int = 8) -> list[dict[str, Any]]:
        """Generate palette-invariant `aid=6` coordinate click candidates targeting segmented sprite centroids."""
        objs = self.segment_grid_objects(grid, bg_color=self.belief.bg_color)
        out: list[dict[str, Any]] = []
        for o in objs[: max(1, int(max_targets))]:
            r, c = o["centroid"]
            out.append({"action_id": 6, "x": int(c), "y": int(r), "color": o["color"], "area": o["area"]})
        return out

    def select_epistemic_probe_action(
        self,
        grid: np.ndarray,
        candidate_actions: Sequence[int],
    ) -> dict[str, Any]:
        """F_active Epistemic Information-Gain selector: picks action maximally splitting surviving experts."""
        cands = [int(a) for a in candidate_actions]
        if not cands:
            return {"action": None, "epistemic_disagreement": 0.0, "scores": {}}
        active_experts = [(k, fn, self.expert_weights.get(k, 0.0)) for k, fn in self.experts.items() if self.expert_weights.get(k, 0.0) > 1e-4]
        scores: dict[int, float] = {}
        for a in cands:
            preds: list[tuple[float, np.ndarray]] = []
            for _k, fn, w in active_experts:
                try:
                    preds.append((w, fn(grid, a, self.belief)))
                except Exception:
                    continue
            # Expected pairwise weighted disagreement = version-space split power
            disagree = 0.0
            for i in range(len(preds)):
                wi, pi = preds[i]
                for j in range(i + 1, len(preds)):
                    wj, pj = preds[j]
                    disagree += wi * wj * self._grid_error(pi, pj)
            # Bonus for completely unprobed actions whose delta is still unknown
            unknown_bonus = 0.25 if a not in self.belief.action_deltas else 0.0
            scores[a] = round(disagree + unknown_bonus, 6)
        best_a = max(cands, key=lambda a: scores[a])
        return {
            "action": best_a,
            "epistemic_disagreement": scores[best_a],
            "scores": scores,
        }

    @staticmethod
    def perceive_canvas(
        canvas_2d: Sequence[Sequence[int]],
        *,
        min_area: int = 4,
        contrast_threshold: int = 20,
    ) -> list[dict[str, Any]]:
        """Zero-weight pure-canvas UI widget perception via awakened `cross_modal_tomography_petri_v1`."""
        from canonical.swe_kernel.cross_modal_tomography_petri_v1 import extract_canvas_layout_graph

        widgets = extract_canvas_layout_graph(
            canvas_2d, min_area=min_area, contrast_threshold=contrast_threshold
        )
        return [
            {
                "widget_id": getattr(w, "widget_id", ""),
                "role": getattr(w, "role", ""),
                "bbox": getattr(w, "bbox", None),
                "area": getattr(w, "area", 0),
                "centroid": getattr(w, "centroid", None),
            }
            for w in widgets
        ]

    @staticmethod
    def compile_cli_docs(binary: str, raw_help_text: str, *, subcommand: str = "") -> dict[str, Any]:
        """Zero-weight CLI `--help`/manpage contract compiler via awakened `epistemic_doc_compiler_agent_v1`."""
        from canonical.runtime.epistemic_doc_compiler_agent_v1 import compile_cli_help_to_contracts

        contract = compile_cli_help_to_contracts(binary, raw_help_text, subcommand=subcommand)
        return {
            "binary": getattr(contract, "binary", binary),
            "subcommand": getattr(contract, "subcommand", subcommand),
            "options": [
                {
                    "flags": list(getattr(o, "flags", ())),
                    "takes_value": bool(getattr(o, "takes_value", False)),
                    "description": str(getattr(o, "description", ""))[:120],
                }
                for o in getattr(contract, "options", ())
            ],
            "subcommands": list(getattr(contract, "subcommands", ())),
        }


# ===========================================================================
# ORGAN 5: ProposeCore & InvertedFlywheelOrchestrator (R0 -> R1 -> R2)
# ===========================================================================


@dataclass(frozen=True)
class CodeRepairTask:
    task_id: str
    buggy_source: str
    test_code: str
    neighbor_tests: tuple[str, ...] = ()
    description: str = ""
    target_function: str | None = None


ProposerFn = Callable[[CodeRepairTask], Sequence[str]]


class ProposeCore:
    """3-Rung Escalator (`R0 Symbolic <10ms` -> `R1 Local Micro-Proposer` -> `R2 Frontier Teacher`)."""

    def __init__(
        self,
        *,
        compile_core: CompileCore,
        verify_core: VerifyCore,
        r1_proposer: ProposerFn | None = None,
        r2_proposer: ProposerFn | None = None,
    ) -> None:
        self.compile_core = compile_core
        self.verify_core = verify_core
        self.r1_proposer = r1_proposer
        self.r2_proposer = r2_proposer

    def solve(
        self,
        task: CodeRepairTask,
        *,
        compile_back: bool = True,
        timeout_s: float = 3.0,
    ) -> dict[str, Any]:
        """Execute strict R0 -> R1 -> R2 cascade gated by VerifyCore with automatic instant compile-back."""
        t0 = time.perf_counter()
        attempts: list[dict[str, Any]] = []

        # --- RUNG 0: Zero-Cost Closed Symbolic E-Stitch (<10ms, $0, 0 LLM calls) ---
        r0_cands = self.compile_core.propose_r0_patches(
            task.buggy_source,
            query_context=task.description or task.buggy_source,
            target_function=task.target_function,
        )
        for cand in r0_cands:
            rcpt = self.verify_core.verify_python_patch(
                task.buggy_source,
                cand["patched_source"],
                task.test_code,
                neighbor_tests=task.neighbor_tests,
                timeout_s=timeout_s,
            )
            attempts.append({"rung": "R0_SYMBOLIC", "rule_id": cand["rule_id"], "passed": rcpt.passed})
            if rcpt.passed:
                self.compile_core.record_rule_hit(cand["rule_id"])
                return {
                    "solved": True,
                    "task_id": task.task_id,
                    "rung_used": "R0_SYMBOLIC",
                    "model_calls": 0,
                    "patched_source": cand["patched_source"],
                    "rule_id": cand["rule_id"],
                    "verification": rcpt.to_dict(),
                    "compile_back": None,
                    "attempts": attempts,
                    "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                }

        # --- RUNG 1: Local Micro-Proposer (e.g. 3B-active MoE / 9B) ---
        r1_calls = 0
        if self.r1_proposer is not None:
            r1_calls = 1
            for idx, p_src in enumerate(self.r1_proposer(task)):
                rcpt = self.verify_core.verify_python_patch(
                    task.buggy_source,
                    p_src,
                    task.test_code,
                    neighbor_tests=task.neighbor_tests,
                    timeout_s=timeout_s,
                )
                attempts.append({"rung": "R1_LOCAL", "cand_idx": idx, "passed": rcpt.passed})
                if rcpt.passed:
                    cb = (
                        self.compile_core.ingest_verified_fix(
                            task.buggy_source,
                            p_src,
                            source_label=f"R1:{task.task_id}",
                            context_text=task.description or task.buggy_source,
                        )
                        if compile_back
                        else None
                    )
                    return {
                        "solved": True,
                        "task_id": task.task_id,
                        "rung_used": "R1_LOCAL",
                        "model_calls": r1_calls,
                        "patched_source": p_src,
                        "verification": rcpt.to_dict(),
                        "compile_back": cb,
                        "attempts": attempts,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }

        # --- RUNG 2: Frontier Teacher Escalation (ONLY when R0 & R1 both fail!) ---
        r2_calls = 0
        if self.r2_proposer is not None:
            r2_calls = 1
            for idx, p_src in enumerate(self.r2_proposer(task)):
                rcpt = self.verify_core.verify_python_patch(
                    task.buggy_source,
                    p_src,
                    task.test_code,
                    neighbor_tests=task.neighbor_tests,
                    timeout_s=timeout_s,
                )
                attempts.append({"rung": "R2_FRONTIER", "cand_idx": idx, "passed": rcpt.passed})
                if rcpt.passed:
                    cb = (
                        self.compile_core.ingest_verified_fix(
                            task.buggy_source,
                            p_src,
                            source_label=f"R2:{task.task_id}",
                            context_text=task.description or task.buggy_source,
                        )
                        if compile_back
                        else None
                    )
                    return {
                        "solved": True,
                        "task_id": task.task_id,
                        "rung_used": "R2_FRONTIER",
                        "model_calls": r1_calls + r2_calls,
                        "patched_source": p_src,
                        "verification": rcpt.to_dict(),
                        "compile_back": cb,
                        "attempts": attempts,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }

        return {
            "solved": False,
            "task_id": task.task_id,
            "rung_used": "NONE",
            "model_calls": r1_calls + r2_calls,
            "patched_source": None,
            "verification": None,
            "compile_back": None,
            "attempts": attempts,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }


class InvertedFlywheelOrchestrator:
    """Unified 5-Organ Flywheel front door connecting Verify, Compile, Memory, World, and Propose."""

    def __init__(
        self,
        *,
        r1_proposer: ProposerFn | None = None,
        r2_proposer: ProposerFn | None = None,
        adapter_backend: InstantAdapterBackend | None = None,
        expert_synthesizer: Callable[
            [list[tuple[np.ndarray, int, np.ndarray]]], tuple[str, PhysicsExpertFn] | None
        ]
        | None = None,
    ) -> None:
        self.verify = VerifyCore()
        self.compile = CompileCore(adapter_backend=adapter_backend)
        self.memory = MemoryCore()
        self.world = WorldCore(expert_synthesizer=expert_synthesizer)
        self.propose = ProposeCore(
            compile_core=self.compile,
            verify_core=self.verify,
            r1_proposer=r1_proposer,
            r2_proposer=r2_proposer,
        )
        self._rung_counts: dict[str, int] = collections.Counter()
        self._total_model_calls = 0

    def solve_code_task(self, task: CodeRepairTask, *, timeout_s: float = 3.0) -> dict[str, Any]:
        """Run the full verified code repair loop (R0 E-Stitch + Infini-gram + Reverse Tomography -> R1/R2)."""
        res = self.propose.solve(task, compile_back=True, timeout_s=timeout_s)
        if not res["solved"]:
            # Fallback to dark zero-weight Reverse Tomography before giving up
            t0_rt = time.perf_counter()
            rt_cands = self.compile.synthesize_first_principles_python(
                task.buggy_source, exc_msg=task.description
            )
            for cand in rt_cands:
                rcpt = self.verify.verify_python_patch(
                    task.buggy_source,
                    cand["patched_source"],
                    task.test_code,
                    neighbor_tests=task.neighbor_tests,
                    timeout_s=timeout_s,
                )
                if rcpt.passed:
                    cb = self.compile.ingest_verified_fix(
                        task.buggy_source,
                        cand["patched_source"],
                        source_label=f"R0_RT:{task.task_id}",
                        context_text=task.description or task.buggy_source,
                    )
                    res = {
                        "solved": True,
                        "task_id": task.task_id,
                        "rung_used": "R0_SYMBOLIC",
                        "model_calls": 0,
                        "patched_source": cand["patched_source"],
                        "rule_id": cand["rule_id"],
                        "verification": rcpt.to_dict(),
                        "compile_back": cb,
                        "attempts": list(res.get("attempts") or [])
                        + [{"rung": "R0_DARK_REVERSE_TOMOGRAPHY", "rule_id": cand["rule_id"], "passed": True}],
                        "elapsed_ms": round(float(res.get("elapsed_ms", 0.0)) + (time.perf_counter() - t0_rt) * 1000.0, 2),
                    }
                    break
        self._rung_counts[res["rung_used"]] += 1
        self._total_model_calls += int(res["model_calls"])
        if res["solved"]:
            self.memory.ingest(
                entity=task.task_id,
                attribute="repair_status",
                value=f"SOLVED_VIA_{res['rung_used']}",
                raw_span=f"task={task.task_id} rung={res['rung_used']} e_val={res['verification']['e_value']}",
                event_time=time.time(),
                source_id="flywheel_propose",
            )
        return res

    def solve_repo_task(
        self,
        repo_root: str | pathlib.Path,
        instruction: str = "",
        *,
        target_tests: Sequence[str] = (),
        neighbor_tests: Sequence[str] = (),
        candidate_files: Sequence[str] = (),
        apply_patch: bool = False,
        timeout_s: float = 20.0,
    ) -> dict[str, Any]:
        """Unified zero-model repository repair: R0 E-Stitch + Projected Infini-gram + Warm CoW-Zygote + Dark Engines."""
        t0 = time.perf_counter()
        root = pathlib.Path(repo_root)
        if not root.is_dir():
            return {"solved": False, "reason": "MISSING_REPO_ROOT", "model_calls": 0, "patched_files": {}}

        # Discover Python test targets if caller didn't supply explicit ones
        t_tests = list(target_tests)
        if not t_tests:
            for p in sorted(root.rglob("test_*.py")):
                if any(part in (".git", "__pycache__", ".venv", "node_modules") for part in p.parts):
                    continue
                t_tests.append(p.relative_to(root).as_posix())
                if len(t_tests) >= 8:
                    break

        # 1. R0 Zero-Cost Compiled Rules + Projected Infini-gram on suspect Python files verified via Warm CoW-Zygote!
        if t_tests and (self.compile.rules or len(self.compile.infinigram) > 0):
            suspects = list(candidate_files)
            if not suspects:
                for p in sorted(root.rglob("*.py")):
                    rel = p.relative_to(root).as_posix()
                    if rel.startswith("tests/") or "/tests/" in rel or p.name.startswith("test_"):
                        continue
                    if any(part in (".git", "__pycache__", ".venv", "node_modules") for part in p.parts):
                        continue
                    suspects.append(rel)
                    if len(suspects) >= 8:
                        break
            r0_batch: list[dict[str, Any]] = []
            for rel in suspects:
                fp = root / rel
                if not fp.is_file():
                    continue
                src = fp.read_text(encoding="utf-8", errors="ignore")
                for cand in self.compile.propose_r0_patches(src, query_context=instruction or src, max_candidates=6):
                    r0_batch.append(
                        {
                            "edits": {rel: cand["patched_source"]},
                            "orig_source": src,
                            "rel": rel,
                            "rule_id": cand["rule_id"],
                            "source": cand["source"],
                        }
                    )
            if r0_batch:
                zres = self.verify.verify_repo_multi_candidate_zygote(
                    root, r0_batch, t_tests, neighbor_tests=neighbor_tests, timeout_s=min(timeout_s, 10.0)
                )
                if zres.get("found") and isinstance(zres.get("winner"), Mapping):
                    win = zres["winner"]
                    edits = dict(win["edits"])
                    if apply_patch:
                        for rel, new_src in edits.items():
                            (root / rel).write_text(new_src, encoding="utf-8")
                    self.compile.record_rule_hit(str(win.get("rule_id", "")))
                    self._rung_counts["R0_SYMBOLIC"] += 1
                    return {
                        "solved": True,
                        "rung_used": "R0_SYMBOLIC",
                        "engine": str(win.get("source", "R0_ZYGOTE")),
                        "rule_id": str(win.get("rule_id", "")),
                        "patched_files": edits,
                        "verification": zres.get("receipt"),
                        "model_calls": 0,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }

        # 2. Awakened Dark Zero-Weight Polyglot / Causal-Angelic SWE Engines + Instant Continual Compile-Back!
        try:
            from canonical.runtime.multilang_causal_swe_engine_v1 import is_js_ts_repo, solve_js_repository

            if is_js_ts_repo(root):
                js_res = solve_js_repository(root, timeout_s=min(timeout_s, 25.0))
                if js_res.get("solved") or js_res.get("repaired"):
                    pf = dict(js_res.get("patched_files") or {})
                    if apply_patch:
                        for rel, new_src in pf.items():
                            (root / rel).write_text(new_src, encoding="utf-8")
                    self._rung_counts["R0_SYMBOLIC"] += 1
                    return {
                        "solved": True,
                        "rung_used": "R0_SYMBOLIC",
                        "engine": "DARK_MULTILANG_CAUSAL_JS_TS",
                        "patched_files": pf,
                        "model_calls": 0,
                        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                    }
        except Exception:
            pass

        if t_tests:
            try:
                from canonical.runtime.causal_angelic_swe_engine_v1 import solve_repository

                ca_res = solve_repository(
                    root,
                    t_tests,
                    max_probes=10,
                    max_candidates=40,
                    timeout_s=min(timeout_s, 20.0),
                    boundary_fuzz=False,
                )
                if ca_res.get("solved") or ca_res.get("passed"):
                    pf = dict(ca_res.get("patched_files") or {})
                    if not pf and ca_res.get("patched_file") and ca_res.get("patched_source"):
                        pf[str(ca_res["patched_file"])] = str(ca_res["patched_source"])
                    compile_backs: list[dict[str, Any]] = []
                    for rel, new_src in pf.items():
                        orig_p = root / rel
                        orig_src = orig_p.read_text(encoding="utf-8", errors="ignore") if orig_p.is_file() else ""
                        if orig_src and orig_src != new_src:
                            compile_backs.append(
                                self.compile.ingest_verified_fix(
                                    orig_src, new_src, source_label=f"DARK_CAUSAL:{rel}", context_text=instruction or orig_src
                                )
                            )
                        if apply_patch:
                            orig_p.write_text(new_src, encoding="utf-8")
                    if pf:
                        self._rung_counts["R0_SYMBOLIC"] += 1
                        return {
                            "solved": True,
                            "rung_used": "R0_SYMBOLIC",
                            "engine": "DARK_CAUSAL_ANGELIC_SWE",
                            "patched_files": pf,
                            "compile_backs": compile_backs,
                            "model_calls": 0,
                            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                        }
            except Exception:
                pass

        return {
            "solved": False,
            "rung_used": "NONE",
            "patched_files": {},
            "model_calls": 0,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def solve_math_task(self, question: str, *, task_id: str = "math") -> dict[str, Any]:
        """Rung-0 exact CAS/SymPy/Z3 solver via VerifyCore."""
        return self.verify.verify_math_exact(question, task_id=task_id)

    def solve_universal(self, goal: str, *, inputs: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """ONE minimal universal front door routing code, repo, math, memory/prose, CLI/canvas, or world tasks."""
        inp = dict(inputs or {})
        if "buggy_source" in inp and "test_code" in inp:
            task = CodeRepairTask(
                task_id=str(inp.get("task_id") or "universal_code"),
                buggy_source=str(inp["buggy_source"]),
                test_code=str(inp["test_code"]),
                neighbor_tests=tuple(inp.get("neighbor_tests") or ()),
                description=str(inp.get("description") or goal),
                target_function=inp.get("target_function"),
            )
            return self.solve_code_task(task, timeout_s=float(inp.get("timeout_s", 3.0)))
        if "repo_root" in inp or "workspace" in inp:
            return self.solve_repo_task(
                inp.get("repo_root") or inp["workspace"],
                instruction=goal,
                target_tests=tuple(inp.get("target_tests") or ()),
                neighbor_tests=tuple(inp.get("neighbor_tests") or ()),
                candidate_files=tuple(inp.get("candidate_files") or ()),
                apply_patch=bool(inp.get("apply_patch", False)),
                timeout_s=float(inp.get("timeout_s", 20.0)),
            )
        if "prose" in inp:
            ing = self.memory.ingest_prose(
                str(inp["prose"]),
                event_time=float(inp.get("event_time", time.time())),
                source_id=str(inp.get("source_id", "universal_prose")),
                depends_on=tuple(inp.get("depends_on") or ()),
            )
            out: dict[str, Any] = {"ok": True, "kind": "MEMORY_PROSE_INGEST", "ingested": ing, "model_calls": 0}
            if "query_entity" in inp and "query_attribute" in inp:
                out["query_result"] = self.memory.query(
                    entity=str(inp["query_entity"]),
                    attribute=str(inp["query_attribute"]),
                    as_of_event_time=inp.get("as_of_event_time"),
                )
            elif goal.strip():
                out["search_results"] = self.memory.search_observations(goal, top_k=int(inp.get("top_k", 5)))
            return out
        if "memory_query" in inp or ("entity" in inp and "attribute" in inp):
            if "entity" in inp and "attribute" in inp:
                return {
                    "ok": True,
                    "kind": "MEMORY_QUERY",
                    "result": self.memory.query(
                        entity=str(inp["entity"]),
                        attribute=str(inp["attribute"]),
                        as_of_event_time=inp.get("as_of_event_time"),
                    ),
                    "model_calls": 0,
                }
            return {
                "ok": True,
                "kind": "MEMORY_SEARCH",
                "results": self.memory.search_observations(str(inp["memory_query"]), top_k=int(inp.get("top_k", 5))),
                "model_calls": 0,
            }
        if "cli_help_text" in inp:
            return {
                "ok": True,
                "kind": "CLI_DOC_CONTRACT",
                "contract": self.world.compile_cli_docs(
                    str(inp.get("binary", "cli")), str(inp["cli_help_text"]), subcommand=str(inp.get("subcommand", ""))
                ),
                "model_calls": 0,
            }
        if "canvas_2d" in inp:
            return {
                "ok": True,
                "kind": "CANVAS_PERCEPTION",
                "widgets": self.world.perceive_canvas(inp["canvas_2d"]),
                "model_calls": 0,
            }
        # Default: exact formal/math checkability oracle, falling back to exact CAS math solver
        formal = self.verify.verify_formal_claim(goal, env=inp.get("env"))
        if isinstance(formal, Mapping) and (formal.get("verified") or formal.get("passed") or formal.get("ok")):
            return {
                "ok": True,
                "pass": True,
                "kind": "FORMAL_MATH",
                "result": formal,
                "model_calls": 0,
            }
        math_res = self.solve_math_task(goal, task_id=str(inp.get("task_id") or "universal_math"))
        _ans = (
            math_res.get("candidate_answer")
            if isinstance(math_res, Mapping) and math_res.get("candidate_answer") is not None
            else (math_res.get("answer") if isinstance(math_res, Mapping) else None)
        )
        if isinstance(math_res, Mapping) and _ans is not None and (
            bool(math_res.get("solved"))
            or bool(math_res.get("candidate_answer_authority"))
            or str(math_res.get("status", "")).startswith("PROPOSED_EXACT")
        ):
            return {
                "ok": True,
                "pass": True,
                "status": "SOLVED",
                "kind": "EXACT_CAS_MATH",
                "answer": _ans,
                "result": math_res,
                "model_calls": 0,
            }
        return {
            "ok": False,
            "pass": False,
            "status": "FAIL_CLOSED",
            "kind": "FORMAL_MATH",
            "result": formal,
            "math_result": math_res,
            "model_calls": 0,
        }

    def play_unseen_grid_game(
        self,
        get_obs: Callable[[], tuple[np.ndarray, Sequence[int], str, int]],
        step_fn: Callable[[int], tuple[np.ndarray, Sequence[int], str, int]],
        reset_fn: Callable[[], tuple[np.ndarray, Sequence[int], str, int]] | None = None,
        *,
        budget: int = 120,
        start_level: int = 0,
        fresh_beliefs: bool = True,
    ) -> dict[str, Any]:
        """Play an unseen interactive grid environment using zero-overfit PoE-World + RAM A*."""
        if fresh_beliefs:
            self.world.reset_episode_beliefs(keep_macros=True)
        return self.world.play_grid_episode(
            get_obs, step_fn, reset_fn, budget=budget, start_level=start_level
        )

    def telemetry(self) -> dict[str, Any]:
        solved_total = (
            self._rung_counts["R0_SYMBOLIC"]
            + self._rung_counts["R1_LOCAL"]
            + self._rung_counts["R2_FRONTIER"]
        )
        return {
            "schema": SCHEMA,
            "rung_counts": dict(self._rung_counts),
            "r0_share_of_solved": round(
                self._rung_counts["R0_SYMBOLIC"] / max(1, solved_total), 4
            ),
            "total_model_calls": self._total_model_calls,
            "verify_checks": self.verify.total_checks,
            "verify_passed": self.verify.total_passed,
            "negative_space_blocks": self.verify.cache_blocks,
            "cdcl_nogoods": len(self.verify.nogoods),
            "cdcl_pruned": self.verify.nogoods.pruned_count,
            "compiled_closed_rules": len(self.compile.rules),
            "infinigram_episodes": len(self.compile.infinigram),
            "tsetlin_updates": self.compile.tsetlin.updates,
            "aliased_probes_flagged": self.compile.aliased_probes_flagged,
            "compiled_workflows": len(self.compile.workflows),
            "adapter_updates": len(self.compile.adapter_receipts),
            "memory_supersessions": self.memory.supersessions_applied,
            "memory_cascading_invalidations": self.memory.cascading_invalidations_applied,
            "memory_duplicates_filtered": self.memory.duplicates_filtered,
            "memory_stale_eliminated": self.memory.stale_eliminated_total,
            "world_surprises_induced": self.world.surprises_triggered,
            "world_ram_nodes_expanded": self.world.ram_nodes_expanded,
            "world_macros_compiled": len(self.world.macro_library),
        }


__all__ = [
    "SCHEMA",
    "VerificationReceipt",
    "CDCLNogoodMemory",
    "VerifyCore",
    "AutoDocRuleEntry",
    "AdapterCompileReceipt",
    "InstantAdapterBackend",
    "FastRankRSubspaceAdapter",
    "FuzzyPatternTsetlinEngine",
    "ProjectedInfinigramSubstrate",
    "LicensedDomainGuard",
    "CompileCore",
    "TemporalObservation",
    "MemoryCore",
    "InducedPhysicsBelief",
    "WorldCore",
    "CodeRepairTask",
    "ProposeCore",
    "InvertedFlywheelOrchestrator",
]
