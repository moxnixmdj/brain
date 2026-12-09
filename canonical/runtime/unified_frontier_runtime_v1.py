"""Small generic control-plane wrapper around the existing unified model.

This is intentionally not a second solver.  It provides a descriptor-shaped
front door, exact pre-action admission, and read-only current-head inventory.
The underlying model remains the authority for execution and can still refuse
when a concrete capability contract is absent.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from canonical.runtime.frontier_gap_inventory_v1 import build_inventory
from canonical.runtime.pre_action_math_gate_v1 import (
    PreActionDecision,
    PreActionGateError,
    PreActionPlan,
    evaluate_pre_action,
)


class UnifiedFrontierRuntimeV1:
    """Model-free admission and descriptor dispatch facade."""

    def __init__(self, model: Any, *, model_path: str | Path | None = None):
        self.model = model
        self.model_path = Path(model_path) if model_path is not None else None

    def pre_action_gate(self, plan: PreActionPlan | Mapping[str, Any]) -> dict[str, Any]:
        return evaluate_pre_action(plan).as_dict()

    def inventory(self) -> dict[str, Any]:
        if self.model_path is None:
            raise ValueError("model_path is required for a current-head inventory")
        return build_inventory(self.model_path)

    def dispatch_descriptor(
        self,
        descriptor: Mapping[str, Any],
        *,
        goal: str,
        inputs: Mapping[str, Any] | None = None,
        gate: PreActionPlan | Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Admit and dispatch one explicit descriptor, otherwise refuse.

        Descriptors are generic records with ``capability_id`` or ``mode``;
        there is no named-task branch here.  The caller must supply the gate
        receipt because this method is the pre-action boundary.
        """
        if not isinstance(descriptor, Mapping):
            return self._refusal(goal, "DESCRIPTOR_REQUIRED")
        if gate is None:
            return self._refusal(goal, "PRE_ACTION_GATE_REQUIRED")
        try:
            decision: PreActionDecision = evaluate_pre_action(gate)
        except PreActionGateError as exc:
            return self._refusal(
                goal,
                "PRE_ACTION_GATE_INVALID__" + type(exc).__name__,
            )
        if not decision.admitted:
            return self._refusal(goal, "PRE_ACTION_GATE_REJECTED", gate=decision.as_dict())
        capability_id = descriptor.get("capability_id")
        mode = descriptor.get("mode")
        request = dict(inputs or {})
        try:
            if capability_id:
                result = self.model.solve(
                    goal,
                    inputs=request,
                    capability_id=str(capability_id),
                    mode=str(mode or "AUTO"),
                )
            elif mode:
                result = self.model.solve(goal, inputs=request, mode=str(mode))
            else:
                return self._refusal(goal, "DESCRIPTOR_MISSING_CAPABILITY_OR_MODE", gate=decision.as_dict())
        except Exception as exc:  # the facade must remain fail-closed at the boundary
            return self._refusal(goal, "DISPATCH_EXCEPTION__" + type(exc).__name__, gate=decision.as_dict())
        if not isinstance(result, Mapping):
            return self._refusal(goal, "DISPATCH_RETURNED_NON_MAPPING", gate=decision.as_dict())
        out = dict(result)
        out.setdefault("control_plane", {})
        out["control_plane"].update({"pre_action_gate": decision.as_dict(), "descriptor": dict(descriptor)})
        return out

    @staticmethod
    def _refusal(goal: str, reason: str, *, gate: Mapping[str, Any] | None = None) -> dict[str, Any]:
        result: dict[str, Any] = {
            "schema": "BRAIN_UNIFIED_FRONTIER_RUNTIME_RECEIPT_V1",
            "goal": goal,
            "status": "FAIL_CLOSED",
            "pass": False,
            "reason": reason,
            "model_calls": 0,
            "authority": "NONE",
        }
        if gate is not None:
            result["pre_action_gate"] = dict(gate)
        return result
