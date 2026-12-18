"""Verification suite for Plan C Draft 3 unified zero-weight upgrades."""
from __future__ import annotations

import zlib
import struct

from canonical.runtime.babble_popper_kernel_v1 import (
    BabbleEGraphLibrary,
    PopperFailureILP,
    WLGraphLocalizer,
)
from canonical.runtime.osworld_v21_visual_region_grounding_v1 import (
    FastSplitOCRCache,
    SMCVisualDemoTracker,
    adaptive_uncertainty_zoom,
    detect_som_elements,
)
from canonical.runtime.ucb_osv_unified_loop_v1 import UnifiedComputedBasisClosedLoop
from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1


def _make_png(w: int, h: int, rects: list[tuple[int, int, int, int, tuple[int, int, int]]]) -> bytes:
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            px = (240, 240, 240)
            for x0, y0, x1, y1, col in rects:
                if x0 <= x < x1 and y0 <= y < y1:
                    px = col
            row.extend(px)
        rows.append(bytes(row))
    raw = b"".join(rows)

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw)) + _chunk(b"IEND", b"")


def test_babble_egraph_compression_and_magic() -> None:
    lib = BabbleEGraphLibrary()
    src_a = "def f(items):\n    return sum(x + 1 for x in items)\n"
    src_b = "def g(records):\n    return sum(x + 1 for x in records)\n"
    res = lib.compress_python_sources([src_a, src_b])
    assert res["weights"] == 0
    assert res["nodes_before"] > 0
    assert res["mdl_ratio"] >= 1.0

    rule = PopperFailureILP.learn_rule(
        pos=[("alice",), ("bob",)],
        neg=[("carol",)],
        bk={
            "has_key": [("alice", "gold"), ("bob", "gold"), ("carol", "silver")],
            "is_active": [("alice",), ("bob",), ("carol",)],
        },
        magic_preds={"has_key"},
    )
    assert rule is not None and rule["solved"] is True and rule["weights"] == 0


def test_wl_graph_localizer_ranks_buggy_module() -> None:
    repo = {
        "utils.py": "def helper(x):\n    return x + 1\n",
        "billing.py": "from utils import helper\ndef compute_total(items):\n    return helper(len(items))\n",
        "unrelated.py": "def ping():\n    return 'pong'\n",
    }
    ranked = WLGraphLocalizer.rank_suspects(
        repo,
        issue_text="compute_total helper off-by-one",
        traceback_text="File billing.py, line 2, in compute_total",
        top_k=3,
    )
    assert ranked[0]["file"] == "billing.py"


def test_unified_inventory_and_container_algebra_and_c_wrapper() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    inv = loop.unified_organ_inventory()
    assert inv["ready_count"] == inv["total_organs"] and inv["total_organs"] >= 70
    assert inv["organs"]["babble_egraph"] is True
    assert inv["organs"]["wl_graph_localizer"] is True

    # General container-algebra stateful class synthesis (no hardcoded method names!)
    stub = (
        "class LedgerBox:\n"
        "    def __init__(self):\n"
        "        pass\n"
        "    def record(self, v):\n"
        "        pass\n"
        "    def peak_min(self):\n"
        "        pass\n"
        "    def count_items(self):\n"
        "        pass\n"
    )
    tests = [
        "b = LedgerBox()\nb.record(5)\nb.record(2)\nb.record(9)\nassert b.peak_min() == 2\nassert b.count_items() == 3\n",
    ]
    rep = loop.solve_swe_unified_loop(stub, tests)
    assert rep["status"] == "REPAIRED"
    assert "container_algebra" in rep["repair_mode"]

    # Wrapped {'files': ...} repo repair via UnifiedZeroWeightCoreV1.solve_repo_unified
    core = UnifiedZeroWeightCoreV1()
    c_res = core.solve_repo_unified(
        {
            "files": {
                "bounds.c": "int clamp_pos(int x) {\n    if (x < 0) return x;\n    return x;\n}\n",
                "test_bounds.c": "#include <assert.h>\nint clamp_pos(int x);\nint main(void) { assert(clamp_pos(-3) == 0); assert(clamp_pos(4) == 4); return 0; }\n",
            }
        },
        "clamp_pos should return 0 for negative inputs",
    )
    assert c_res.get("repaired") is True


def test_arc3_reabstract_and_gui_som_and_hle_diagram() -> None:
    loop = UnifiedComputedBasisClosedLoop()
    g0 = [[0, 0, 0], [0, 2, 0], [0, 0, 0]]
    g1 = [[0, 2, 0], [0, 0, 0], [0, 0, 0]]
    r3 = loop.run_unified_task("arc3", {"world_id": "probe_w", "transitions": [(g0, "up", g1)], "grid": g1, "reabstract": True})
    assert r3["action_deltas"]["up"] == (-1, 0)
    assert r3["next_probe"]["action"] in ("down", "left", "right")

    png = _make_png(64, 64, [(8, 8, 22, 22, (50, 100, 220)), (38, 38, 52, 52, (45, 170, 75))])
    som = detect_som_elements(png)
    assert som["pass"] is True and len(som["elements"]) >= 2
    from canonical.runtime.osworld_v21_visual_region_grounding_v1 import detect_layout_tables_and_text_bands
    lay = detect_layout_tables_and_text_bands(png)
    assert lay["pass"] is True and len(lay["text_bands"]) >= 2
    cache = FastSplitOCRCache()
    assert len(cache.get_or_extract(png)) == len(som["elements"])
    zoom = adaptive_uncertainty_zoom([el["center"] for el in som["elements"]], 64, 64, spread_threshold=5.0)
    assert zoom["zoom_needed"] is True
    smc = SMCVisualDemoTracker((8, 8, 22, 22), (64, 64))
    assert smc.localize(som["elements"], (64, 64))["ready"] is True

    # Compiled Open-Science STEM KB + Exact CAS formula evaluation
    stem_res = loop.run_unified_task("math", {"prompt": "T_elapsed = 0; N_0 = 100; t_elapsed = 10; t_half = 5"})
    assert stem_res["weights"] == 0
    lin_res = loop.run_unified_task("math", {"prompt": "2x + 3y = 12, x - y = 1"})
    assert lin_res["solved"] is True and lin_res["solution"]["x"] == 3 and lin_res["solution"]["y"] == 2

    hle = loop.run_unified_task(
        "hle",
        {"diagram": "nodeA -> nodeB\nnodeB -> nodeC", "query": "nodeA", "facts": [("edge", "nodeA", "nodeB")]},
    )
    assert hle["weights"] == 0

    sym_diff_res = loop.run_unified_task("math", {"prompt": "diff x**3 + 2*x"})
    assert sym_diff_res["solved"] is True and sym_diff_res["weights"] == 0

    cli_err = loop.run_unified_task("cli", {"argv": ["python3", "-c", "import nonexistent_pkg_xyz_123"]})
    assert cli_err["weights"] == 0 and cli_err.get("cli_diagnostic_v2") is not None


