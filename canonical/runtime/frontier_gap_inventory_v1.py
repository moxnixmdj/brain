"""Current-head, read-only reachability and admission census.

The inventory is deliberately a census, not a capability score.  A declared
capability is not evidence of task success; the output preserves that boundary
by separating declared, routable, executable, admitted, blocked, and unknown
surfaces.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any, Mapping


SCHEMA = "BRAIN_FRONTIER_GAP_INVENTORY_V1"


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _records_by_id(records: Any) -> dict[str, Mapping[str, Any]]:
    if not isinstance(records, list):
        return {}
    out: dict[str, Mapping[str, Any]] = {}
    for record in records:
        if isinstance(record, Mapping) and record.get("id"):
            out[str(record["id"])] = record
    return out


def build_inventory(model_path: str | Path) -> dict[str, Any]:
    """Read a compiled model and return a deterministic static gap census."""
    path = Path(model_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    caps = _records_by_id(raw.get("capabilities"))
    engines = _records_by_id(raw.get("engines"))
    harvested = _records_by_id(raw.get("harvested_capabilities"))
    source_index = _records_by_id(raw.get("source_index"))

    cap_contracts = Counter()
    for record in caps.values():
        inputs = record.get("input_names")
        if isinstance(inputs, list) and inputs:
            cap_contracts["structured_inputs"] += 1
        else:
            cap_contracts["missing_structured_inputs"] += 1
    executable = {
        cid: record for cid, record in caps.items()
        if record.get("adapter_module") and record.get("entrypoint")
    }
    admitted_harvested = {
        cid: record for cid, record in harvested.items()
        if record.get("admitted") is True or record.get("admission_state") == "ADMITTED"
    }
    blocked_harvested = {
        cid: record for cid, record in harvested.items()
        if record.get("admitted") is False or record.get("admission_state") == "DISCOVERED_NOT_ADMITTED"
    }
    orphan_sources = {
        sid: record for sid, record in source_index.items()
        if str(record.get("classification", "")).upper() == "ORPHAN"
    }
    routed_sources = {
        sid: record for sid, record in source_index.items()
        if str(record.get("classification", "")).upper() != "ORPHAN"
    }
    return {
        "schema": SCHEMA,
        "model_path": str(path),
        "model_sha256": _sha256(path),
        "counts": {
            "capabilities_declared": len(caps),
            "engines_declared": len(engines),
            "capabilities_with_structured_inputs": cap_contracts["structured_inputs"],
            "capabilities_without_structured_inputs": cap_contracts["missing_structured_inputs"],
            "capabilities_executable_by_descriptor": len(executable),
            "harvested_surfaces": len(harvested),
            "harvested_surfaces_admitted": len(admitted_harvested),
            "harvested_surfaces_blocked": len(blocked_harvested),
            "source_modules": len(source_index),
            "source_modules_routed": len(routed_sources),
            "source_modules_orphaned": len(orphan_sources),
        },
        "ratios": {
            "source_routed_ratio": (len(routed_sources) / len(source_index)) if source_index else 0.0,
            "descriptor_contract_ratio": (cap_contracts["structured_inputs"] / len(caps)) if caps else 0.0,
            "harvested_admission_ratio": (len(admitted_harvested) / len(harvested)) if harvested else 0.0,
        },
        "classes": {
            "declared_capability_ids": sorted(caps),
            "declared_engine_ids": sorted(engines),
            "executable_capability_ids": sorted(executable),
            "admitted_harvested_ids": sorted(admitted_harvested),
            "blocked_harvested_ids": sorted(blocked_harvested),
            "orphan_source_ids": sorted(orphan_sources),
        },
        "non_claims": [
            "STATIC_CENSUS_IS_NOT_TASK_SUCCESS",
            "DECLARATIONS_ARE_NOT_INDEPENDENT_VERIFICATION",
            "ROUTING_REACHABILITY_IS_NOT_SOUNDNESS",
            "NO_REAL_DISTRIBUTION_DENOMINATOR_IS_INFERRED",
        ],
    }


def dump_inventory(model_path: str | Path, output_path: str | Path) -> dict[str, Any]:
    result = build_inventory(model_path)
    Path(output_path).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result
