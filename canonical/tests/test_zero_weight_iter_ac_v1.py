"""Iter AC (`AC1 + AC2 + AC3`) zero-weight regression suite."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))


def test_ac1_auto_mount_kb_and_donor_fallback() -> None:
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    core = UnifiedZeroWeightCoreV1()
    m1 = core.auto_mount_zero_weight_knowledge(".", max_files=12)
    assert m1["weights"] == 0 and m1["already_mounted"] is False
    assert m1["ast_donors"]["donors_indexed"] >= 1
    m2 = core.auto_mount_zero_weight_knowledge(".", max_files=12)
    assert m2["already_mounted"] is True

    syn = core.synthesize_with_donor_fallback("memoize function CODATA", workspace=".")
    assert syn["weights"] == 0
    assert syn["donor_count"] >= 1
    assert len(syn["kb_hits"]) >= 1


def test_ac2_arc_horizontal_ray_and_family_aq() -> None:
    from canonical.swe_kernel.cpp_arc_synth_v1 import solve_arc_task_cpp

    # Genuine AQ2 XOR divider-split panel fold
    t1_in = [
        [1, 0, 5, 0, 1],
        [0, 1, 5, 1, 0],
    ]
    t1_out = [
        [3, 3],
        [3, 3],
    ]
    t2_in = [
        [2, 2, 5, 2, 0],
        [0, 2, 5, 0, 2],
    ]
    t2_out = [
        [0, 3],
        [0, 0],
    ]
    te_in = [
        [4, 0, 5, 4, 4],
        [4, 4, 5, 0, 4],
    ]
    te_exp = [
        [0, 3],
        [3, 0],
    ]
    r = solve_arc_task_cpp(
        [{"input": t1_in, "output": t1_out}, {"input": t2_in, "output": t2_out}],
        [te_in],
        budget_ms=60,
    )
    assert r["weights"] == 0 and r["solved_train"] is True
    assert r["predictions"][0] == te_exp


def test_ac3_ui_icon_atlas_and_batched_ax_diff() -> None:
    from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

    core = UnifiedZeroWeightCoreV1()
    atlas = {
        "save_disk": [
            [0, 1, 1, 0],
            [1, 2, 2, 1],
            [1, 1, 1, 1],
        ],
        "trash_bin": [
            [0, 3, 3, 0],
            [0, 3, 3, 0],
            [0, 3, 3, 0],
        ],
    }
    hit = core.match_ui_icon_atlas(atlas["save_disk"], atlas)
    assert hit["matched"] is True and hit["icon"] == "save_disk" and hit["weights"] == 0

    seq = [
        [{"role": "button", "name": "Open", "bbox": [0, 0, 40, 20]}],
        [{"role": "button", "name": "Open", "bbox": [0, 0, 40, 20]}, {"role": "button", "name": "Save", "bbox": [50, 0, 90, 20]}],
    ]
    batch = core.execute_ui_batch_ax_diff(
        [
            {"instruction": "Click Open", "expected_bbox": (0, 0, 40, 20)},
            {"instruction": "Click Save", "expected_bbox": (50, 0, 90, 20)},
        ],
        seq,
    )
    assert batch["ok"] is True and batch["executed"] == 2
    assert "Save" in batch["steps"][1]["ax_added"]
