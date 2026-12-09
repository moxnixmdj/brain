"""Exact pre-action admission math for capability plans.

This module is intentionally small and model-free.  It does not estimate missing
probabilities, turn declarations into evidence, or execute a plan.  A caller
must provide independently justified lower bounds for each term in

    P(pass) = P(x in G) * P(found | x in G, T_max) * P(sound | found)

and an explicit resource budget.  Unknown terms fail closed.  ``Fraction`` is
used so a boundary decision cannot change because of floating point rounding.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Mapping


class PreActionGateError(ValueError):
    """Raised when a gate input is malformed or outside the admissible range."""


def _fraction(value: Any, *, field_name: str) -> Fraction:
    if isinstance(value, bool):
        raise PreActionGateError(f"{field_name}: boolean is not a probability or cost")
    try:
        result = value if isinstance(value, Fraction) else Fraction(str(value))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise PreActionGateError(f"{field_name}: expected an exact rational value") from exc
    return result


def _probability(value: Any, *, field_name: str) -> Fraction:
    result = _fraction(value, field_name=field_name)
    if result < 0 or result > 1:
        raise PreActionGateError(f"{field_name}: must be in [0, 1]")
    return result


def _nonnegative(value: Any, *, field_name: str) -> Fraction:
    result = _fraction(value, field_name=field_name)
    if result < 0:
        raise PreActionGateError(f"{field_name}: must be non-negative")
    return result


@dataclass(frozen=True)
class PreActionPlan:
    """A claimed plan and the resources it would consume if admitted."""

    plan_id: str
    scope: str
    scope_lower_bound: Fraction
    found_lower_bound: Fraction
    sound_lower_bound: Fraction
    target_lower_bound: Fraction
    cost_usd: Fraction = Fraction(0)
    model_calls: int = 0
    latency_ms: int = 0
    max_cost_usd: Fraction | None = None
    max_model_calls: int | None = None
    max_latency_ms: int | None = None
    evidence: tuple[str, ...] = ()
    claims: tuple[str, ...] = ()

    @classmethod
    def from_mapping(cls, data: Mapping[str, Any]) -> "PreActionPlan":
        required = ("plan_id", "scope", "scope_lower_bound", "found_lower_bound", "sound_lower_bound", "target_lower_bound")
        missing = [name for name in required if name not in data]
        if missing:
            raise PreActionGateError("missing required fields: " + ", ".join(missing))
        calls = data.get("model_calls", 0)
        latency = data.get("latency_ms", 0)
        if isinstance(calls, bool) or not isinstance(calls, int) or calls < 0:
            raise PreActionGateError("model_calls: expected a non-negative integer")
        if isinstance(latency, bool) or not isinstance(latency, int) or latency < 0:
            raise PreActionGateError("latency_ms: expected a non-negative integer")
        for name in ("max_model_calls", "max_latency_ms"):
            val = data.get(name)
            if val is not None and (isinstance(val, bool) or not isinstance(val, int) or val < 0):
                raise PreActionGateError(f"{name}: expected a non-negative integer or null")
        return cls(
            plan_id=str(data["plan_id"]),
            scope=str(data["scope"]),
            scope_lower_bound=_probability(data["scope_lower_bound"], field_name="scope_lower_bound"),
            found_lower_bound=_probability(data["found_lower_bound"], field_name="found_lower_bound"),
            sound_lower_bound=_probability(data["sound_lower_bound"], field_name="sound_lower_bound"),
            target_lower_bound=_probability(data["target_lower_bound"], field_name="target_lower_bound"),
            cost_usd=_nonnegative(data.get("cost_usd", 0), field_name="cost_usd"),
            model_calls=calls,
            latency_ms=latency,
            max_cost_usd=(None if data.get("max_cost_usd") is None else _nonnegative(data["max_cost_usd"], field_name="max_cost_usd")),
            max_model_calls=data.get("max_model_calls"),
            max_latency_ms=data.get("max_latency_ms"),
            evidence=tuple(str(item) for item in data.get("evidence", ())),
            claims=tuple(str(item) for item in data.get("claims", ())),
        )


@dataclass(frozen=True)
class PreActionDecision:
    """Immutable receipt for an admission decision."""

    admitted: bool
    decision: str
    plan_id: str
    scope: str
    formula: str
    scope_lower_bound: str
    found_lower_bound: str
    sound_lower_bound: str
    predicted_pass_lower_bound: str
    target_lower_bound: str
    cost_usd: str
    model_calls: int
    latency_ms: int
    reasons: tuple[str, ...] = field(default_factory=tuple)
    evidence: tuple[str, ...] = field(default_factory=tuple)
    claims: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": "BRAIN_PRE_ACTION_GATE_RECEIPT_V1",
            "admitted": self.admitted,
            "decision": self.decision,
            "plan_id": self.plan_id,
            "scope": self.scope,
            "formula": self.formula,
            "scope_lower_bound": self.scope_lower_bound,
            "found_lower_bound": self.found_lower_bound,
            "sound_lower_bound": self.sound_lower_bound,
            "predicted_pass_lower_bound": self.predicted_pass_lower_bound,
            "target_lower_bound": self.target_lower_bound,
            "cost_usd": self.cost_usd,
            "model_calls": self.model_calls,
            "latency_ms": self.latency_ms,
            "reasons": list(self.reasons),
            "evidence": list(self.evidence),
            "claims": list(self.claims),
        }


def evaluate_pre_action(plan: PreActionPlan | Mapping[str, Any]) -> PreActionDecision:
    """Evaluate a plan without running it.

    A product of lower bounds is itself a lower bound only when each supplied
    term is independently justified for the same distribution and time budget.
    This function cannot verify that epistemic condition, so callers must make
    the evidence explicit.  Missing/empty evidence is rejected rather than
    silently treated as zero or as proof.
    """
    if not isinstance(plan, PreActionPlan):
        plan = PreActionPlan.from_mapping(plan)
    reasons: list[str] = []
    predicted = plan.scope_lower_bound * plan.found_lower_bound * plan.sound_lower_bound
    if not plan.plan_id.strip():
        reasons.append("PLAN_ID_EMPTY")
    if not plan.scope.strip():
        reasons.append("SCOPE_EMPTY")
    if not plan.evidence:
        reasons.append("INDEPENDENT_EVIDENCE_REQUIRED")
    if plan.claims and any("parity" in claim.casefold() or "frontier" in claim.casefold() for claim in plan.claims):
        reasons.append("FRONTIER_OR_PARITY_CLAIM_REQUIRES_SEPARATE_CURRENT_HEAD_PROTOCOL")
    if predicted < plan.target_lower_bound:
        reasons.append("PREDICTED_PASS_LOWER_BOUND_BELOW_TARGET")
    if plan.max_cost_usd is not None and plan.cost_usd > plan.max_cost_usd:
        reasons.append("COST_BUDGET_EXCEEDED")
    if plan.max_model_calls is not None and plan.model_calls > plan.max_model_calls:
        reasons.append("MODEL_CALL_BUDGET_EXCEEDED")
    if plan.max_latency_ms is not None and plan.latency_ms > plan.max_latency_ms:
        reasons.append("LATENCY_BUDGET_EXCEEDED")
    admitted = not reasons
    return PreActionDecision(
        admitted=admitted,
        decision="ADMITTED" if admitted else "REJECTED__" + "__".join(reasons),
        plan_id=plan.plan_id,
        scope=plan.scope,
        formula="P(pass)=P(x in G)*P(found | x in G,Tmax)*P(sound | found)",
        scope_lower_bound=str(plan.scope_lower_bound),
        found_lower_bound=str(plan.found_lower_bound),
        sound_lower_bound=str(plan.sound_lower_bound),
        predicted_pass_lower_bound=str(predicted),
        target_lower_bound=str(plan.target_lower_bound),
        cost_usd=str(plan.cost_usd),
        model_calls=plan.model_calls,
        latency_ms=plan.latency_ms,
        reasons=tuple(reasons),
        evidence=plan.evidence,
        claims=plan.claims,
    )


def require_admission(plan: PreActionPlan | Mapping[str, Any]) -> PreActionDecision:
    """Return a receipt or raise before any side effect is permitted."""
    decision = evaluate_pre_action(plan)
    if not decision.admitted:
        raise PreActionGateError(decision.decision)
    return decision
