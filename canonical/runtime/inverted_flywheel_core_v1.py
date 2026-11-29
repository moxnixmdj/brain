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
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Protocol, Sequence

import numpy as np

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

        if self.negative_guard.is_refuted(orig_source, patched_source):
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
                failure_reason="NEGATIVE_SPACE_REFUTED",
                elapsed_ms=(time.perf_counter() - t0) * 1000.0,
            )

        try:
            ast.parse(patched_source)
            gate.observe("ast_syntax", passed=True, null_pass_prob=0.5)
        except SyntaxError as exc:
            self.negative_guard.record_refutation(orig_source, patched_source, f"SYNTAX_ERROR:{exc}")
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

    def verify_math_exact(self, question: str, *, task_id: str = "flywheel_math") -> dict[str, Any]:
        """Exact zero-hallucination CAS/SymPy/Z3 mathematical verification via `hle_exact_cas_solver_v1`."""
        from canonical.runtime import hle_exact_cas_solver_v1 as hle

        res = hle.propose(task_id=task_id, question=question, has_nonempty_image_payload=False)
        return dict(res) if isinstance(res, Mapping) else {"solved": False, "raw": res}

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
        self._A = np.zeros((self.dim, self.rank), dtype=np.float64)
        self._B = np.zeros((self.dim, self.rank), dtype=np.float64)
        self._slot = 0
        self.updates = 0

    def _featurize(self, text: str) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float64)
        tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*|[0-9]+|==|!=|<=|>=|[+\-*/%<>:]", text)
        for tok in tokens:
            h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16)
            vec[h % self.dim] += 1.0
        for i in range(len(tokens) - 1):
            bg = f"{tokens[i]}__{tokens[i + 1]}"
            h = int(hashlib.blake2b(bg.encode("utf-8"), digest_size=4).hexdigest(), 16)
            vec[h % self.dim] += 0.5
        norm = float(np.linalg.norm(vec))
        return vec / norm if norm > 1e-12 else vec

    def score_candidate(self, query_text: str, candidate_text: str) -> float:
        q = self._featurize(query_text)
        c = self._featurize(candidate_text)
        base = float(np.dot(q, c))
        # Low-rank adapted bilinear score: q^T (I + A B^T) c
        adapted = float((q @ self._A) @ (self._B.T @ c))
        return base + adapted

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
        if self.updates >= self.rank:
            # Exponential forgetting retention factor (MIRAS momentum decay)
            self._A[:, col] = 0.7 * self._A[:, col] + scale * q
            self._B[:, col] = 0.7 * self._B[:, col] + scale * c
        else:
            self._A[:, col] = scale * q
            self._B[:, col] = scale * c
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


class CompileCore:
    """Dual-mode instant continual learner: closed E-Stitch + LILO AutoDoc + Mealy + Online Adapter."""

    def __init__(self, *, adapter_backend: InstantAdapterBackend | None = None) -> None:
        self.witnesses: list[estitch.SemanticEditWitness] = []
        self.rules: dict[str, AutoDocRuleEntry] = {}
        self.workflows: dict[str, CompiledSymbolicMealyMachine] = {}
        self.adapter: InstantAdapterBackend = adapter_backend or FastRankRSubspaceAdapter()
        self.adapter_receipts: list[AdapterCompileReceipt] = []
        self._mealy_learner = ErrorAwareSymbolicMealyLearner()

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
                    self.rules[rule.rule_id] = AutoDocRuleEntry(
                        rule=rule,
                        docstring=_synthesize_lilo_autodoc(rule),
                        anchor_ops=_extract_ir_ops(rule.before_pattern),
                        created_at=time.time(),
                        verified_hits=0,
                    )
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
                self.rules[exact_id] = AutoDocRuleEntry(
                    rule=exact_rule,
                    docstring=_synthesize_lilo_autodoc(exact_rule),
                    anchor_ops=_extract_ir_ops(exact_rule.before_pattern),
                    created_at=time.time(),
                    verified_hits=0,
                )
                new_rules += 1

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
    ) -> list[dict[str, Any]]:
        """Generate `<10ms`, `$0`, 0-LLM executable patch candidates from compiled closed E-Stitch rules."""
        if not self.rules:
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

        # Rank closed rules via LILO AutoDoc + FastRankRSubspaceAdapter + concrete specificity
        scored_entries: list[tuple[float, AutoDocRuleEntry]] = []
        for entry in self.rules.values():
            if not estitch.is_closed_executable_rule(entry.rule):
                continue
            overlap = len(target_ops & set(entry.anchor_ops)) / max(1, len(entry.anchor_ops))
            if overlap <= 0.0:
                continue
            adapter_bonus = self.adapter.score_candidate(
                query_context or target_source, entry.docstring
            )
            # Prefer generalized rules (support >= 2) and previously verified hits
            gen_bonus = 0.25 if len(entry.rule.support_witnesses) >= 2 else 0.0
            hit_bonus = min(0.5, 0.1 * entry.verified_hits)
            score = overlap + gen_bonus + hit_bonus + 0.35 * adapter_bonus
            scored_entries.append((score, entry))
        scored_entries.sort(key=lambda x: x[0], reverse=True)

        out: list[dict[str, Any]] = []
        seen_src: set[str] = set()
        for rank_score, entry in scored_entries:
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
                        "function": c.get("function", ""),
                        "source": "R0_CLOSED_ESTITCH",
                    }
                )
                if len(out) >= max_candidates:
                    return out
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
        }


class MemoryCore:
    """Bi-temporal observational memory with MIRAS surprise gating & Hop-2 raw-span verification.

    Designed specifically to resist 30-day contradiction drift (where flat vector memories lose
    >40 percentage points) by pairing `DBSPBeliefRevisionBus` bi-temporal intervals with
    explicit supersession chains and mandatory Hop-2 raw-span re-verification.
    """

    def __init__(self, *, surprise_threshold: float = 0.05) -> None:
        self.dbsp = DBSPBeliefRevisionBus()
        self.subspace = SubspaceMemoryEncoder(n_components=48)
        self.surprise_threshold = float(surprise_threshold)
        self._records: dict[str, TemporalObservation] = {}
        self._by_key: dict[tuple[str, str], list[str]] = collections.defaultdict(list)
        self._timeline: list[str] = []
        self._counter = 0
        self._subspace_dirty = True
        self.duplicates_filtered = 0
        self.supersessions_applied = 0
        self.stale_eliminated_total = 0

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
        valid_until = math.inf
        for rid in existing_ids:
            rec = self._records[rid]
            if rec.retracted:
                continue
            if rec.event_time < t_event and rec.valid_until > t_event:
                rec.valid_until = t_event
                rec.superseded_by = obs_id
                superseded_ids.append(rid)
                self.supersessions_applied += 1
                # Propagate downstream invalidation on DBSP bus!
                self.dbsp.analyze_impact(rid, mark_stale=True)
            elif rec.event_time == t_event and rec.ingestion_time < t_ingest and rec.valid_until > t_event:
                # Same event_time corrected at a later ingestion_time -> newer ingestion wins!
                rec.valid_until = t_event
                rec.superseded_by = obs_id
                superseded_ids.append(rid)
                self.supersessions_applied += 1
                self.dbsp.analyze_impact(rid, mark_stale=True)
            elif rec.event_time > t_event and rec.event_time < valid_until:
                valid_until = rec.event_time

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
        )
        self._records[obs_id] = obs
        self._by_key[sk].append(obs_id)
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

        return {
            "admitted": True,
            "obs_id": obs_id,
            "surprise": round(surprise, 4),
            "superseded": superseded_ids,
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

        # Filter retractions
        active_winners = [r for r in winners if not r.retracted]
        if not active_winners:
            return {
                "found": False,
                "value": None,
                "retracted": True,
                "hop2_verified": True,
                "conflict_detected": False,
                "stale_eliminated": stale_eliminated + len(winners),
                "citations": [
                    {"obs_id": r.obs_id, "event_time": r.event_time, "raw_span": r.raw_span}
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

    def search_observations(self, question: str, *, top_k: int = 5, active_only: bool = True) -> list[dict[str, Any]]:
        """Free-text observational retrieval using `SubspaceMemoryEncoder`, filtering out superseded beliefs."""
        pool = [
            self._records[rid]
            for rid in self._timeline
            if not self._records[rid].retracted
            and (not active_only or math.isinf(self._records[rid].valid_until))
        ]
        if not pool:
            return []
        texts = [f"{r.entity} {r.attribute} {r.value} {r.raw_span}" for r in pool]
        enc = SubspaceMemoryEncoder(n_components=min(32, max(2, len(texts))))
        enc.fit_conversation(texts)
        scores = enc.query_scores(question)
        # Combine subspace score with exact entity/attribute lexical overlap
        q_toks = set(re.findall(r"[a-z0-9_]+", question.lower()))
        ranked: list[tuple[float, TemporalObservation]] = []
        for idx, rec in enumerate(pool):
            r_toks = set(re.findall(r"[a-z0-9_]+", texts[idx].lower()))
            lex = len(q_toks & r_toks) / max(1, len(q_toks))
            sc = float(scores[idx]) if idx < len(scores) else 0.0
            ranked.append((0.6 * lex + 0.4 * sc, rec))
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
PhysicsExpertFn = Callable[[np.ndarray, int, InducedPhysicsBelief], np.ndarray]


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
        """Run the full 3-rung verified code repair loop and log verified knowledge into MemoryCore."""
        res = self.propose.solve(task, compile_back=True, timeout_s=timeout_s)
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

    def solve_math_task(self, question: str, *, task_id: str = "math") -> dict[str, Any]:
        """Rung-0 exact CAS/SymPy/Z3 solver via VerifyCore."""
        return self.verify.verify_math_exact(question, task_id=task_id)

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
            "compiled_closed_rules": len(self.compile.rules),
            "compiled_workflows": len(self.compile.workflows),
            "adapter_updates": len(self.compile.adapter_receipts),
            "memory_supersessions": self.memory.supersessions_applied,
            "memory_duplicates_filtered": self.memory.duplicates_filtered,
            "memory_stale_eliminated": self.memory.stale_eliminated_total,
            "world_surprises_induced": self.world.surprises_triggered,
            "world_ram_nodes_expanded": self.world.ram_nodes_expanded,
            "world_macros_compiled": len(self.world.macro_library),
        }


__all__ = [
    "SCHEMA",
    "VerificationReceipt",
    "VerifyCore",
    "AutoDocRuleEntry",
    "AdapterCompileReceipt",
    "InstantAdapterBackend",
    "FastRankRSubspaceAdapter",
    "CompileCore",
    "TemporalObservation",
    "MemoryCore",
    "InducedPhysicsBelief",
    "WorldCore",
    "CodeRepairTask",
    "ProposeCore",
    "InvertedFlywheelOrchestrator",
]
