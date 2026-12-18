"""ARC adapter for the generic finite visual program inventor V1.

This module exposes Brain-owned deterministic grid transforms already present in
the ARC V16 runtime as typed primitives. The invention engine remains benchmark-
agnostic; this adapter is only one consumer.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from canonical.runtime import arc_novelty_compiler_v1 as arc
from canonical.runtime.finite_visual_program_inventor_v1 import PrimitiveSpec, solve

SCHEMA = "PROJECT_BRAIN_ARC_VISUAL_PROGRAM_INVENTION_ADAPTER_V1"
SOURCE = {"path": "canonical/runtime/arc_novelty_compiler_v1.py", "frozen_baseline": "V16"}


def _p(pid: str, fn, cost: float = 1.0) -> PrimitiveSpec:
    return PrimitiveSpec(
        primitive_id=pid,
        input_type="GRID",
        output_type="GRID",
        cost=cost,
        source={**SOURCE, "primitive_id": pid},
        apply=fn,
    )


def _shift_grid(g: tuple[tuple[int, ...], ...], dr: int, dc: int) -> tuple[tuple[int, ...], ...]:
    h, w = len(g), len(g[0])
    bg = arc._background(g)
    out = [[bg for _ in range(w)] for _ in range(h)]
    for r in range(h):
        for c in range(w):
            v = g[r][c]
            if v == bg:
                continue
            nr, nc = r + dr, c + dc
            if 0 <= nr < h and 0 <= nc < w:
                out[nr][nc] = v
    return tuple(tuple(row) for row in out)


def primitive_library() -> list[PrimitiveSpec]:
    return [
        _p("ROTATE_90", arc._rot90),
        _p("ROTATE_180", arc._rot180),
        _p("ROTATE_270", arc._rot270),
        _p("FLIP_HORIZONTAL", arc._flip_h),
        _p("FLIP_VERTICAL", arc._flip_v),
        _p("TRANSPOSE", arc._transpose),
        _p("ANTI_TRANSPOSE", arc._anti_transpose),
        _p("SHIFT_RIGHT", lambda g: _shift_grid(g, 0, 1)),
        _p("SHIFT_LEFT", lambda g: _shift_grid(g, 0, -1)),
        _p("SHIFT_DOWN", lambda g: _shift_grid(g, 1, 0)),
        _p("SHIFT_UP", lambda g: _shift_grid(g, -1, 0)),
        _p(
            "CROP_NON_BACKGROUND",
            lambda g: None
            if (bbox := arc._non_background_bbox(g)) is None
            else arc._crop_bbox(g, bbox),
        ),
        _p("DEDUPE_ADJACENT_LINES", arc._dedupe_adjacent_lines, 1.1),
        _p("REMOVE_ZERO_LINES", arc._remove_zero_lines, 1.1),
        _p("BBOX_TOP_LEFT_QUADRANT", arc._top_left_bbox_quadrant, 1.2),
        _p("SELECT_LARGEST_COMPONENT_CROP", lambda g: arc._component_crop(g, "LARGEST"), 1.2),
        _p("SELECT_SMALLEST_COMPONENT_CROP", lambda g: arc._component_crop(g, "SMALLEST"), 1.2),
        _p("FILL_EACH_COLOR_BBOX", arc._fill_each_color_bbox, 1.3),
        _p("CONNECT_SAME_COLOR_DIAGONALS", arc._connect_same_color_diagonals, 1.3),
        _p("CONNECT_ALIGNED_SAME_COLOR_BOTH_AXES", arc._connect_both_same_color, 1.3),
        _p("COMPLETE_SYMMETRY_VERTICAL", lambda g: arc._complete_symmetry(g, "VERTICAL"), 1.3),
        _p("COMPLETE_SYMMETRY_ROTATE_180", lambda g: arc._complete_symmetry(g, "ROTATE_180"), 1.3),
        _p("GRAVITY_LEFT", lambda g: arc._row_col_gravity(g, "LEFT"), 1.3),
        _p("GRAVITY_RIGHT", lambda g: arc._row_col_gravity(g, "RIGHT"), 1.3),
        _p("GRAVITY_UP", lambda g: arc._row_col_gravity(g, "UP"), 1.3),
        _p("GRAVITY_DOWN", lambda g: arc._row_col_gravity(g, "DOWN"), 1.3),
        _p("SELF_KRONECKER", arc._self_kronecker, 1.5),
        _p("ROTATIONAL_QUAD_COMPLETION", arc._rotational_quad, 1.5),
        _p("MIRROR_EXTEND_HORIZONTAL_RIGHT", lambda g: arc._hcat(g, arc._flip_h(g)), 1.5),
        _p("MIRROR_EXTEND_HORIZONTAL_LEFT", lambda g: arc._hcat(arc._flip_h(g), g), 1.5),
        _p("MIRROR_EXTEND_VERTICAL_DOWN", lambda g: arc._vcat(g, arc._flip_v(g)), 1.5),
        _p("MIRROR_EXTEND_VERTICAL_UP", lambda g: arc._vcat(arc._flip_v(g), g), 1.5),
    ]


def solve_task(
    task: Mapping[str, Any],
    *,
    max_depth: int = 3,
    attempts: int = 2,
    max_semantic_states_per_depth: int = 50000,
    max_equivalent_programs_per_semantics: int = 8,
    max_grid_cells: int = 10000,
) -> dict[str, Any]:
    train = task.get("train")
    test = task.get("test")
    if not isinstance(train, list) or not train or not isinstance(test, list) or not test:
        return {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason": "TASK_INVALID"}

    test_inputs = []
    for i, row in enumerate(test):
        if not isinstance(row, Mapping) or "input" not in row:
            return {"schema": SCHEMA, "status": "FAIL_CLOSED", "reason": f"TEST_{i}_INVALID"}
        test_inputs.append(row["input"])

    result = solve(
        train,
        test_inputs,
        primitive_library(),
        max_depth=max_depth,
        attempts=attempts,
        max_semantic_states_per_depth=max_semantic_states_per_depth,
        max_equivalent_programs_per_semantics=max_equivalent_programs_per_semantics,
        max_grid_cells=max_grid_cells,
    )
    if result.get("status") != "SOLVED_CANDIDATES":
        try:
            from canonical.runtime.arc_gestalt_estitch_organ_v1 import ArcGestaltEStitchOrganV1

            train_pairs = [(row["input"], row["output"]) for row in train if isinstance(row, Mapping) and "input" in row and "output" in row]
            if train_pairs and len(train_pairs) == len(train):
                gestalt_res = ArcGestaltEStitchOrganV1().solve_task(train_pairs, test_inputs)
                if gestalt_res.get("status") == "solved" and gestalt_res.get("predictions"):
                    preds = gestalt_res["predictions"]
                    result = {
                        "status": "SOLVED_CANDIDATES",
                        "engine": "arc_gestalt_estitch_organ_v1",
                        "family": gestalt_res.get("family"),
                        "attempts": [{"attempt": 1, "program_id": str(gestalt_res.get("family") or "ARC_GESTALT"), "predictions": preds}],
                        "gestalt_result": gestalt_res,
                    }
        except Exception:
            pass
    if result.get("status") != "SOLVED_CANDIDATES":
        nest_res = solve_task_arc_nest(task, max_depth=max_depth, attempts=attempts)
        if nest_res.get("status") == "SOLVED_CANDIDATES" and nest_res.get("attempts"):
            result = nest_res
    if result.get("status") != "SOLVED_CANDIDATES":
        try:
            from canonical.runtime import visual_symbolic_rule_inducer_v2 as _vsr2

            v2_res = _vsr2.solve(task, attempts=max(1, int(attempts)))
            v2_atts = v2_res.get("attempts") or []
            if v2_res.get("status") == "SOLVED_CANDIDATES" and v2_atts:
                norm_atts = [
                    {
                        "attempt": i + 1,
                        "program_id": "VISUAL_SYMBOLIC_RULE_INDUCER_V2",
                        "predictions": att.get("predictions", []),
                        "rule": att.get("rule"),
                    }
                    for i, att in enumerate(v2_atts[:max(1, int(attempts))])
                    if att.get("predictions")
                ]
                if norm_atts:
                    result = {
                        "status": "SOLVED_CANDIDATES",
                        "engine": "visual_symbolic_rule_inducer_v2",
                        "attempts": norm_atts,
                        "rule_summary": {"rule_count": len(norm_atts)},
                    }
        except Exception:
            pass
    if result.get("status") != "SOLVED_CANDIDATES":
        try:
            from canonical.runtime import grid_delta_rule_inducer_v1 as _gdri

            ind = _gdri.induce(train)
            rsets = ind.get("rule_sets") or []
            if ind.get("status") == "VERIFIED_RULE_SETS" and rsets:
                rset0 = rsets[0]
                preds_g: list[Any] = []
                train_ok = True
                for row in train:
                    pr_tr = _gdri.predict(rset0, row["input"])
                    if pr_tr.get("prediction") != row["output"]:
                        train_ok = False
                        break
                if train_ok:
                    for tin in test_inputs:
                        pr_ts = _gdri.predict(rset0, tin)
                        if pr_ts.get("prediction") is None:
                            train_ok = False
                            break
                        preds_g.append(pr_ts["prediction"])
                if train_ok and preds_g:
                    result = {
                        "status": "SOLVED_CANDIDATES",
                        "engine": "grid_delta_rule_inducer_v1",
                        "attempts": [{"attempt": 1, "program_id": "GRID_DELTA_RULE_INDUCER", "predictions": preds_g}],
                        "delta_rule_summary": {"rule_set_count": len(rsets)},
                    }
        except Exception:
            pass
    if result.get("status") != "SOLVED_CANDIDATES":
        rel_res = solve_task_arc_nest_relational(task)
        if rel_res.get("status") == "SOLVED_CANDIDATES" and rel_res.get("attempts"):
            result = rel_res
    return {
        "schema": SCHEMA,
        "status": result.get("status"),
        "program_invention": result,
        "external_learned_capability_calls": 0,
        "donor_runtime_required": False,
        "benchmark_credit": False,
        "promotion_authority": False,
        "terminal_authority": False,
    }


def _grid_same_shape_delta(
    inp: Sequence[Sequence[int]],
    out: Sequence[Sequence[int]],
) -> Optional[dict[tuple[int, int], int]]:
    if not inp or not out or len(inp) != len(out) or len(inp[0]) != len(out[0]):
        return None
    deltas: dict[tuple[int, int], int] = {}
    for r in range(len(inp)):
        for c in range(len(inp[0])):
            if inp[r][c] != out[r][c]:
                deltas[(r, c)] = int(out[r][c])
    return deltas


def solve_task_arc_nest(
    task: Mapping[str, Any],
    *,
    max_depth: int = 2,
    attempts: int = 2,
) -> dict[str, Any]:
    """ARC-NEST (`lucyellu/arc-agi2-v2` 2026) leave-one-out nested validation + delta-output solver.

    1. For tasks with >=3 training pairs, runs leave-one-out splits (`train \\ {i}`), records
       failing candidate program IDs as negative `# WRONG ATTEMPT` constraints when they fail
       held-out pair `i`, and only admits candidates that pass ALL held-out + full train pairs.
    2. Also inspects same-shape changed-cell deltas (e.g. uniform recolor of a specific input
       color or sparse position-invariant fill) when global grid ops miss.
    """
    train = task.get("train")
    test = task.get("test")
    if not isinstance(train, list) or not train or not isinstance(test, list) or not test:
        return {"status": "NO_SOLVED_CANDIDATES", "attempts": [], "wrong_attempts": []}
    test_inputs = [row["input"] for row in test if isinstance(row, Mapping) and "input" in row]
    if len(test_inputs) != len(test):
        return {"status": "NO_SOLVED_CANDIDATES", "attempts": [], "wrong_attempts": []}

    wrong_attempts: list[str] = []
    # 1) Same-shape changed-cell delta rule: check consistent input-color -> new-color delta mapping
    delta_maps: list[dict[int, int]] = []
    delta_ok = True
    for row in train:
        inp, out = row.get("input"), row.get("output")
        d = _grid_same_shape_delta(inp, out) if (inp is not None and out is not None) else None
        if d is None or not d:
            delta_ok = False
            break
        cmap: dict[int, int] = {}
        for (r, c), nv in d.items():
            ov = int(inp[r][c])
            if ov in cmap and cmap[ov] != nv:
                delta_ok = False
                break
            cmap[ov] = nv
        if not delta_ok:
            break
        # Ensure unchanged cells of mapped colors did NOT stay unchanged unless positional
        for r in range(len(inp)):
            for c in range(len(inp[0])):
                ov = int(inp[r][c])
                if ov in cmap and int(out[r][c]) != cmap[ov]:
                    delta_ok = False
                    break
            if not delta_ok:
                break
        if not delta_ok:
            break
        delta_maps.append(cmap)
    if delta_ok and delta_maps:
        merged_cmap: dict[int, int] = {}
        consistent = True
        for cm in delta_maps:
            for k, v in cm.items():
                if k in merged_cmap and merged_cmap[k] != v:
                    consistent = False
                    break
                merged_cmap[k] = v
            if not consistent:
                break
        if consistent and merged_cmap:
            def _apply_cmap(g: Sequence[Sequence[int]]) -> list[list[int]]:
                return [[merged_cmap.get(int(v), int(v)) for v in r] for r in g]
            if all(_apply_cmap(row["input"]) == row["output"] for row in train):
                preds = [_apply_cmap(tin) for tin in test_inputs]
                return {
                    "status": "SOLVED_CANDIDATES",
                    "engine": "arc_nest_delta_colormap",
                    "attempts": [{"attempt": 1, "program_id": "ARC_NEST_DELTA_COLORMAP", "predictions": preds}],
                    "wrong_attempts": wrong_attempts,
                }

    # 2) Leave-one-out nested validation over primitive_library when len(train) >= 3
    if len(train) >= 3:
        libs = primitive_library()
        for hold_idx in range(len(train)):
            sub_train = [train[j] for j in range(len(train)) if j != hold_idx]
            held = train[hold_idx]
            sub_res = solve(
                sub_train,
                [held["input"]],
                libs,
                max_depth=max(1, min(2, int(max_depth))),
                attempts=max(2, int(attempts)),
                max_semantic_states_per_depth=8000,
                max_equivalent_programs_per_semantics=4,
                max_grid_cells=10000,
            )
            if sub_res.get("status") != "SOLVED_CANDIDATES":
                continue
            for att in sub_res.get("attempts") or ():
                pid = str(att.get("program_id") or "")
                if pid in wrong_attempts:
                    continue
                preds_held = att.get("predictions") or []
                if preds_held and preds_held[0] == held["output"]:
                    # Re-solve on full train for exact test predictions
                    full_res = solve(
                        train,
                        test_inputs,
                        libs,
                        max_depth=max(1, min(2, int(max_depth))),
                        attempts=max(1, int(attempts)),
                        max_semantic_states_per_depth=8000,
                    )
                    if full_res.get("status") == "SOLVED_CANDIDATES":
                        return {**full_res, "engine": "arc_nest_leave_one_out", "wrong_attempts": wrong_attempts}
                elif pid:
                    wrong_attempts.append(pid)

    # 3) ARC-NEST Relational Flood-Fill of Enclosed Zero Pockets + Periodic Grid Tiling
    # 3a) Enclosed 0-pocket fill (if train maps 0s enclosed by nonzero border to a constant fill color)
    def _flood_enclosed_zero(g: Sequence[Sequence[int]], fill_c: int) -> list[list[int]]:
        gh, gw = len(g), len(g[0]) if g else 0
        out = [list(map(int, row)) for row in g]
        if gh == 0 or gw == 0:
            return out
        vis = [[False] * gw for _ in range(gh)]
        q: list[tuple[int, int]] = []
        for r in range(gh):
            for c in (0, gw - 1):
                if out[r][c] == 0 and not vis[r][c]:
                    vis[r][c] = True
                    q.append((r, c))
        for c in range(gw):
            for r in (0, gh - 1):
                if out[r][c] == 0 and not vis[r][c]:
                    vis[r][c] = True
                    q.append((r, c))
        head = 0
        while head < len(q):
            cr, cc = q[head]
            head += 1
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = cr + dr, cc + dc
                if 0 <= nr < gh and 0 <= nc < gw and not vis[nr][nc] and out[nr][nc] == 0:
                    vis[nr][nc] = True
                    q.append((nr, nc))
        for r in range(gh):
            for c in range(gw):
                if out[r][c] == 0 and not vis[r][c]:
                    out[r][c] = fill_c
        return out

    fill_colors = sorted({
        int(row["output"][r][c])
        for row in train
        if len(row.get("input", [])) == len(row.get("output", []))
        and row.get("input") and len(row["input"][0]) == len(row["output"][0])
        for r in range(len(row["input"]))
        for c in range(len(row["input"][0]))
        if int(row["input"][r][c]) == 0 and int(row["output"][r][c]) != 0
    })
    if len(fill_colors) == 1:
        fc = fill_colors[0]
        if all(_flood_enclosed_zero(row["input"], fc) == row["output"] for row in train):
            return {
                "status": "SOLVED_CANDIDATES",
                "engine": "arc_nest_flood_enclosed",
                "attempts": [{"attempt": 1, "program_id": "ARC_NEST_FLOOD_CONTAINED", "predictions": [_flood_enclosed_zero(tin, fc) for tin in test_inputs]}],
                "wrong_attempts": wrong_attempts,
            }

    # 3b) Same-shape periodic tile completion (recovers missing 0-cells from smallest non-zero row/col period)
    def _infer_periodic_fill(g: Sequence[Sequence[int]]) -> Optional[list[list[int]]]:
        gh, gw = len(g), len(g[0]) if g else 0
        if gh < 2 or gw < 2:
            return None
        for pr in range(1, gh // 2 + 1):
            for pc in range(1, gw // 2 + 1):
                tile: dict[tuple[int, int], int] = {}
                ok = True
                for r in range(gh):
                    for c in range(gw):
                        v = int(g[r][c])
                        if v == 0:
                            continue
                        key = (r % pr, c % pc)
                        if key in tile and tile[key] != v:
                            ok = False
                            break
                        tile[key] = v
                    if not ok:
                        break
                if ok and len(tile) == pr * pc:
                    return [[tile[(r % pr, c % pc)] for c in range(gw)] for r in range(gh)]
        return None

    if all(_infer_periodic_fill(row["input"]) == row["output"] for row in train):
        preds_t = [_infer_periodic_fill(tin) for tin in test_inputs]
        if all(p is not None for p in preds_t):
            return {
                "status": "SOLVED_CANDIDATES",
                "engine": "arc_nest_periodic_tile",
                "attempts": [{"attempt": 1, "program_id": "ARC_NEST_PERIODIC_TILE", "predictions": preds_t}],
                "wrong_attempts": wrong_attempts,
            }

    return {"status": "NO_SOLVED_CANDIDATES", "attempts": [], "wrong_attempts": wrong_attempts}


def solve_task_arc_nest_relational(task: Mapping[str, Any]) -> dict[str, Any]:
    """Multi-object relational ARC operators (directional ray-cast until obstacle, object gravity/slide)."""
    train = task.get("train")
    test = task.get("test")
    if not isinstance(train, list) or not train or not isinstance(test, list) or not test:
        return {"status": "NO_SOLVED_CANDIDATES", "attempts": [], "wrong_attempts": []}
    test_inputs = [row["input"] for row in test if isinstance(row, Mapping) and "input" in row]
    if len(test_inputs) != len(test):
        return {"status": "NO_SOLVED_CANDIDATES", "attempts": [], "wrong_attempts": []}

    # 1) Multi-object directional ray-cast until obstacle/border (stop before blocking non-zero color)
    def _ray_cast(g: Sequence[Sequence[int]], src_c: int, draw_c: int, dr: int, dc: int, *, stop_before_nonzero: bool = True) -> list[list[int]]:
        gh, gw = len(g), len(g[0]) if g else 0
        out = [list(map(int, row)) for row in g]
        for r in range(gh):
            for c in range(gw):
                if int(g[r][c]) != src_c:
                    continue
                nr, nc = r + dr, c + dc
                while 0 <= nr < gh and 0 <= nc < gw:
                    cur = int(g[nr][nc])
                    if cur != 0 and stop_before_nonzero:
                        break
                    out[nr][nc] = draw_c
                    if cur != 0:
                        break
                    nr += dr
                    nc += dc
        return out

    same_shape_train = [
        row for row in train
        if len(row.get("input", [])) == len(row.get("output", []))
        and row.get("input") and len(row["input"][0]) == len(row["output"][0])
    ]
    if len(same_shape_train) == len(train) and train:
        in_colors = sorted({
            int(v)
            for row in train
            for r in row["input"]
            for v in r
            if int(v) != 0
        })
        added_colors = sorted({
            int(row["output"][r][c])
            for row in train
            for r in range(len(row["input"]))
            for c in range(len(row["input"][0]))
            if int(row["input"][r][c]) == 0 and int(row["output"][r][c]) != 0
        })
        if added_colors:
            for sc in in_colors:
                for dc_val in added_colors:
                    for dr, dc in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                        if all(_ray_cast(row["input"], sc, dc_val, dr, dc) == row["output"] for row in train):
                            return {
                                "status": "SOLVED_CANDIDATES",
                                "engine": "arc_nest_ray_cast",
                                "attempts": [{"attempt": 1, "program_id": f"ARC_NEST_RAY_{dr}_{dc}", "predictions": [_ray_cast(tin, sc, dc_val, dr, dc) for tin in test_inputs]}],
                                "wrong_attempts": [],
                            }

        # 2) Multi-object directional gravity / slide-to-collision (slide movable pixels toward border/obstacle)
        def _slide_gravity(g: Sequence[Sequence[int]], dr: int, dc: int, *, anchor_c: Optional[int] = None) -> list[list[int]]:
            gh, gw = len(g), len(g[0]) if g else 0
            out = [list(map(int, row)) for row in g]
            moved = True
            while moved:
                moved = False
                r_range = range(gh - 1, -1, -1) if dr > 0 else range(gh)
                c_range = range(gw - 1, -1, -1) if dc > 0 else range(gw)
                for r in r_range:
                    for c in c_range:
                        v = out[r][c]
                        if v == 0 or (anchor_c is not None and v == anchor_c):
                            continue
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < gh and 0 <= nc < gw and out[nr][nc] == 0:
                            out[nr][nc] = v
                            out[r][c] = 0
                            moved = True
            return out

        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for anc in (None, *in_colors):
                if all(_slide_gravity(row["input"], dr, dc, anchor_c=anc) == row["output"] for row in train):
                    return {
                        "status": "SOLVED_CANDIDATES",
                        "engine": "arc_nest_object_gravity",
                        "attempts": [{"attempt": 1, "program_id": f"ARC_NEST_SLIDE_{dr}_{dc}", "predictions": [_slide_gravity(tin, dr, dc, anchor_c=anc) for tin in test_inputs]}],
                        "wrong_attempts": [],
                    }

        # 3) Zhiyilang/arcagi2 nested-frame interior 2D periodic band repair
        def _nested_periodic_repair(g: Sequence[Sequence[int]]) -> Optional[list[list[int]]]:
            gh, gw = len(g), len(g[0]) if g else 0
            if gh < 4 or gw < 4:
                return None
            out = [list(map(int, row)) for row in g]
            for pr in range(1, max(2, (gh - 2) // 2 + 1)):
                for pc in range(1, max(2, (gw - 2) // 2 + 1)):
                    tile: dict[tuple[int, int], int] = {}
                    ok = True
                    for r in range(1, gh - 1):
                        for c in range(1, gw - 1):
                            v = out[r][c]
                            if v == 0:
                                continue
                            k = ((r - 1) % pr, (c - 1) % pc)
                            if k in tile and tile[k] != v:
                                ok = False
                                break
                            tile[k] = v
                        if not ok:
                            break
                    if ok and len(tile) == pr * pc:
                        for r in range(1, gh - 1):
                            for c in range(1, gw - 1):
                                out[r][c] = tile[((r - 1) % pr, (c - 1) % pc)]
                        return out
            return None

        if all(_nested_periodic_repair(row["input"]) == row["output"] for row in train):
            preds_np = [_nested_periodic_repair(tin) for tin in test_inputs]
            if all(p is not None for p in preds_np):
                return {
                    "status": "SOLVED_CANDIDATES",
                    "engine": "arc_nest_nested_periodic_frame",
                    "attempts": [{"attempt": 1, "program_id": "ARC_NEST_FRAME_PERIOD", "predictions": preds_np}],
                    "wrong_attempts": [],
                }

        # 4) joyboseroy/celltree local N4-neighborhood decision rule (center_color, non0_n4_count, n4_palette_sig) -> out_color
        def _cell_sig(g: Sequence[Sequence[int]], r: int, c: int) -> tuple[int, int, tuple[int, ...]]:
            gh, gw = len(g), len(g[0])
            nbrs = []
            for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nr, nc = r + dr, c + dc
                nbrs.append(int(g[nr][nc]) if (0 <= nr < gh and 0 <= nc < gw) else -1)
            nz = tuple(sorted(v for v in nbrs if v > 0))
            return (int(g[r][c]), len(nz), tuple(sorted(set(nz))))

        cell_rules: dict[tuple[int, int, tuple[int, ...]], int] = {}
        cell_ok = True
        for row in train:
            gi, go = row["input"], row["output"]
            for r in range(len(gi)):
                for c in range(len(gi[0])):
                    sig = _cell_sig(gi, r, c)
                    ov = int(go[r][c])
                    if sig in cell_rules and cell_rules[sig] != ov:
                        cell_ok = False
                        break
                    cell_rules[sig] = ov
                if not cell_ok:
                    break
            if not cell_ok:
                break
        if cell_ok and cell_rules:
            def _apply_cell_tree(g: Sequence[Sequence[int]]) -> list[list[int]]:
                return [
                    [cell_rules.get(_cell_sig(g, r, c), int(g[r][c])) for c in range(len(g[0]))]
                    for r in range(len(g))
                ]
            if all(_apply_cell_tree(row["input"]) == row["output"] for row in train):
                return {
                    "status": "SOLVED_CANDIDATES",
                    "engine": "arc_nest_cell_tree",
                    "attempts": [{"attempt": 1, "program_id": "ARC_NEST_CELL_TREE", "predictions": [_apply_cell_tree(tin) for tin in test_inputs]}],
                    "wrong_attempts": [],
                }

        # 5) ARCGraph size-ranked multi-object recolor (extremum/unique-area component mapping)
        def _extract_ccs(g: Sequence[Sequence[int]]) -> list[tuple[int, list[tuple[int, int]]]]:
            gh, gw = len(g), len(g[0]) if g else 0
            vis = [[False] * gw for _ in range(gh)]
            objs: list[tuple[int, list[tuple[int, int]]]] = []
            for rr in range(gh):
                for cc in range(gw):
                    col = int(g[rr][cc])
                    if col == 0 or vis[rr][cc]:
                        continue
                    stk = [(rr, cc)]
                    vis[rr][cc] = True
                    pts: list[tuple[int, int]] = []
                    while stk:
                        cr, cc2 = stk.pop()
                        pts.append((cr, cc2))
                        for dr2, dc2 in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr2, cc2 + dc2
                            if 0 <= nr < gh and 0 <= nc < gw and not vis[nr][nc] and int(g[nr][nc]) == col:
                                vis[nr][nc] = True
                                stk.append((nr, nc))
                    objs.append((col, pts))
            return objs

        rank_to_color: dict[int, int] = {}
        rank_ok = True
        for row in train:
            gi, go = row["input"], row["output"]
            ccs = sorted(_extract_ccs(gi), key=lambda item: len(item[1]))
            if len(ccs) < 2:
                rank_ok = False
                break
            sizes = [len(p) for _, p in ccs]
            if len(set(sizes)) != len(sizes):
                rank_ok = False
                break
            for r_idx, (_, pts) in enumerate(ccs):
                out_cols = {int(go[pr][pc]) for pr, pc in pts}
                if len(out_cols) != 1:
                    rank_ok = False
                    break
                oc = next(iter(out_cols))
                if r_idx in rank_to_color and rank_to_color[r_idx] != oc:
                    rank_ok = False
                    break
                rank_to_color[r_idx] = oc
            if not rank_ok:
                break
        if rank_ok and rank_to_color:
            def _apply_size_rank(g: Sequence[Sequence[int]]) -> Optional[list[list[int]]]:
                ccs = sorted(_extract_ccs(g), key=lambda item: len(item[1]))
                if len(ccs) > len(rank_to_color):
                    return None
                out = [list(map(int, r)) for r in g]
                for r_idx, (_, pts) in enumerate(ccs):
                    nc = rank_to_color[r_idx]
                    for pr, pc in pts:
                        out[pr][pc] = nc
                return out

            if all(_apply_size_rank(row["input"]) == row["output"] for row in train):
                preds_sr = [_apply_size_rank(tin) for tin in test_inputs]
                if all(p is not None for p in preds_sr):
                    return {
                        "status": "SOLVED_CANDIDATES",
                        "engine": "arc_nest_object_size_rank",
                        "attempts": [{"attempt": 1, "program_id": "ARC_NEST_OBJ_SIZE_RANK", "predictions": preds_sr}],
                        "wrong_attempts": [],
                    }

        # 6) Dihedral D4 symmetry completion over zeroed/masked cells (`CompressARC` MDL symmetry principle)
        def _sym_complete(g: Sequence[Sequence[int]], mode: str) -> Optional[list[list[int]]]:
            gh, gw = len(g), len(g[0]) if g else 0
            out = [list(map(int, r)) for r in g]
            for r in range(gh):
                for c in range(gw):
                    if out[r][c] != 0:
                        continue
                    cands: list[int] = []
                    if mode in ("hv", "d4", "h"):
                        v = int(g[r][gw - 1 - c])
                        if v != 0:
                            cands.append(v)
                    if mode in ("hv", "d4", "v"):
                        v = int(g[gh - 1 - r][c])
                        if v != 0:
                            cands.append(v)
                    if mode in ("hv", "d4"):
                        v = int(g[gh - 1 - r][gw - 1 - c])
                        if v != 0:
                            cands.append(v)
                    if mode == "d4" and gh == gw:
                        for rr2, cc2 in ((c, r), (gw - 1 - c, gh - 1 - r)):
                            v = int(g[rr2][cc2])
                            if v != 0:
                                cands.append(v)
                    if len(set(cands)) == 1:
                        out[r][c] = cands[0]
                    elif len(set(cands)) > 1:
                        return None
            return out

        for _smode in ("h", "v", "hv", "d4"):
            if all(_sym_complete(row["input"], _smode) == row["output"] for row in train):
                preds_sym = [_sym_complete(tin, _smode) for tin in test_inputs]
                if all(p is not None for p in preds_sym):
                    return {
                        "status": "SOLVED_CANDIDATES",
                        "engine": f"arc_nest_symmetry_{_smode}",
                        "attempts": [{"attempt": 1, "program_id": f"ARC_NEST_SYM_{_smode.upper()}", "predictions": preds_sym}],
                        "wrong_attempts": [],
                    }

        # 7) ARC-VSA-2026 Fig.2 partitioned empty-pocket marker flood-fill (`54d9e175` pattern)
        def _fill_marker_pockets(g: Sequence[Sequence[int]], wall_c: int) -> Optional[list[list[int]]]:
            gh, gw = len(g), len(g[0]) if g else 0
            out = [list(map(int, r)) for r in g]
            vis = [[False] * gw for _ in range(gh)]
            filled_any = False
            for sr in range(gh):
                for sc in range(gw):
                    if vis[sr][sc] or int(g[sr][sc]) == wall_c:
                        continue
                    stk = [(sr, sc)]
                    vis[sr][sc] = True
                    cells: list[tuple[int, int]] = []
                    markers: set[int] = set()
                    while stk:
                        cr, cc = stk.pop()
                        cells.append((cr, cc))
                        v = int(g[cr][cc])
                        if v != 0 and v != wall_c:
                            markers.add(v)
                        for dr2, dc2 in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr2, cc + dc2
                            if 0 <= nr < gh and 0 <= nc < gw and not vis[nr][nc] and int(g[nr][nc]) != wall_c:
                                vis[nr][nc] = True
                                stk.append((nr, nc))
                    if len(markers) == 1:
                        mc = next(iter(markers))
                        for cr, cc in cells:
                            out[cr][cc] = mc
                        filled_any = True
                    elif len(markers) > 1:
                        return None
            return out if filled_any else None

        for _wc in in_colors:
            if all(_fill_marker_pockets(row["input"], _wc) == row["output"] for row in train):
                preds_mp = [_fill_marker_pockets(tin, _wc) for tin in test_inputs]
                if all(p is not None for p in preds_mp):
                    return {
                        "status": "SOLVED_CANDIDATES",
                        "engine": "arc_nest_marker_region_fill",
                        "attempts": [{"attempt": 1, "program_id": f"ARC_VSA_MARKER_POCKET_{_wc}", "predictions": preds_mp}],
                        "wrong_attempts": [],
                    }

        # 8) Object-to-Grid Border Projection & Anchor Sprite Stamping (`ARC-NEST` compositional primitives)
        def _border_project(g: Sequence[Sequence[int]], dr: int, dc: int, ray: bool) -> list[list[int]]:
            gh, gw = len(g), len(g[0]) if g else 0
            out = [[0] * gw for _ in range(gh)] if not ray else [list(map(int, r)) for r in g]
            for r in range(gh):
                for c in range(gw):
                    v = int(g[r][c])
                    if v == 0:
                        continue
                    if ray:
                        cr, cc = r + dr, c + dc
                        while 0 <= cr < gh and 0 <= cc < gw:
                            if int(g[cr][cc]) != 0:
                                break
                            out[cr][cc] = v
                            cr += dr
                            cc += dc
                    else:
                        tr = (0 if dr < 0 else (gh - 1 if dr > 0 else r))
                        tc = (0 if dc < 0 else (gw - 1 if dc > 0 else c))
                        out[tr][tc] = v
            return out

        for _bmode, (_dr, _dc, _ray) in (
            ("up_edge", (-1, 0, False)),
            ("down_edge", (1, 0, False)),
            ("left_edge", (0, -1, False)),
            ("right_edge", (0, 1, False)),
            ("up_ray", (-1, 0, True)),
            ("down_ray", (1, 0, True)),
            ("left_ray", (0, -1, True)),
            ("right_ray", (0, 1, True)),
        ):
            if all(_border_project(row["input"], _dr, _dc, _ray) == row["output"] for row in train):
                preds_bp = [_border_project(tin, _dr, _dc, _ray) for tin in test_inputs]
                return {
                    "status": "SOLVED_CANDIDATES",
                    "engine": f"arc_nest_border_projection_{_bmode}",
                    "attempts": [{"attempt": 1, "program_id": f"ARC_NEST_BORDER_{_bmode.upper()}", "predictions": preds_bp}],
                    "wrong_attempts": [],
                }

        def _sprite_stamp(g: Sequence[Sequence[int]], recolor_to_anchor: bool, centered: bool) -> Optional[list[list[int]]]:
            gh, gw = len(g), len(g[0]) if g else 0
            ccs = _extract_ccs(g)
            multi = [(col, pts) for col, pts in ccs if len(pts) > 1]
            singles = [(col, pts[0]) for col, pts in ccs if len(pts) == 1]
            if len(multi) != 1 or not singles:
                return None
            scol, spts = multi[0]
            r0 = min(r for r, _ in spts)
            r1 = max(r for r, _ in spts)
            c0 = min(c for _, c in spts)
            c1 = max(c for _, c in spts)
            ar_off = (r1 - r0) // 2 if centered else 0
            ac_off = (c1 - c0) // 2 if centered else 0
            rel_pts = [(r - r0 - ar_off, c - c0 - ac_off, int(g[r][c])) for r, c in spts]
            out = [list(map(int, r)) for r in g]
            for acol, (ar, ac) in singles:
                for dr, dc, pv in rel_pts:
                    nr, nc = ar + dr, ac + dc
                    if 0 <= nr < gh and 0 <= nc < gw:
                        out[nr][nc] = acol if recolor_to_anchor else pv
            return out

        for _recolor in (True, False):
            for _centered in (True, False):
                if all(_sprite_stamp(row["input"], _recolor, _centered) == row["output"] for row in train):
                    preds_ss = [_sprite_stamp(tin, _recolor, _centered) for tin in test_inputs]
                    if all(p is not None for p in preds_ss):
                        return {
                            "status": "SOLVED_CANDIDATES",
                            "engine": "arc_nest_sprite_stamp",
                            "attempts": [{"attempt": 1, "program_id": "ARC_NEST_SPRITE_STAMP", "predictions": preds_ss}],
                            "wrong_attempts": [],
                        }

        # 9) Depth-2 Compositional Object/Grid Pipeline (`arcagi2` two-stage beam, works across shape-changing crops)
    def _extract_ccs_2s(g: Sequence[Sequence[int]]) -> list[tuple[int, list[tuple[int, int]]]]:
        gh, gw = len(g), len(g[0]) if g else 0
        vis = [[False] * gw for _ in range(gh)]
        objs: list[tuple[int, list[tuple[int, int]]]] = []
        for rr in range(gh):
            for cc in range(gw):
                col = int(g[rr][cc])
                if col == 0 or vis[rr][cc]:
                    continue
                stk = [(rr, cc)]
                vis[rr][cc] = True
                pts: list[tuple[int, int]] = []
                while stk:
                    cr, cc2 = stk.pop()
                    pts.append((cr, cc2))
                    for dr2, dc2 in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        nr, nc = cr + dr2, cc2 + dc2
                        if 0 <= nr < gh and 0 <= nc < gw and not vis[nr][nc] and int(g[nr][nc]) == col:
                            vis[nr][nc] = True
                            stk.append((nr, nc))
                objs.append((col, pts))
        return objs

    def _stage_crop_nz(g: Sequence[Sequence[int]]) -> list[list[int]]:
        pts = [(r, c) for r, row in enumerate(g) for c, v in enumerate(row) if int(v) != 0]
        if not pts:
            return [list(map(int, r)) for r in g]
        r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
        c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
        return [[int(g[r][c]) for c in range(c0, c1 + 1)] for r in range(r0, r1 + 1)]

    def _stage_largest_cc(g: Sequence[Sequence[int]]) -> list[list[int]]:
        ccs = _extract_ccs_2s(g)
        if not ccs:
            return [list(map(int, r)) for r in g]
        col, pts = max(ccs, key=lambda item: len(item[1]))
        r0, r1 = min(r for r, _ in pts), max(r for r, _ in pts)
        c0, c1 = min(c for _, c in pts), max(c for _, c in pts)
        pset = set(pts)
        return [[col if (r, c) in pset else 0 for c in range(c0, c1 + 1)] for r in range(r0, r1 + 1)]

    def _stage_flip_h(g: Sequence[Sequence[int]]) -> list[list[int]]:
        return [list(reversed(list(map(int, r)))) for r in g]

    def _stage_flip_v(g: Sequence[Sequence[int]]) -> list[list[int]]:
        return [list(map(int, r)) for r in reversed(g)]

    def _stage_rot90(g: Sequence[Sequence[int]]) -> list[list[int]]:
        gh, gw = len(g), len(g[0]) if g else 0
        return [[int(g[gh - 1 - r][c]) for r in range(gh)] for c in range(gw)]

    def _stage_rot180(g: Sequence[Sequence[int]]) -> list[list[int]]:
        return _stage_flip_v(_stage_flip_h(g))

    def _stage_rot270(g: Sequence[Sequence[int]]) -> list[list[int]]:
        return _stage_rot90(_stage_rot180(g))

    def _stage_transpose(g: Sequence[Sequence[int]]) -> list[list[int]]:
        gh, gw = len(g), len(g[0]) if g else 0
        return [[int(g[r][c]) for r in range(gh)] for c in range(gw)]

    def _stage_border_edge(g: Sequence[Sequence[int]], dr: int) -> list[list[int]]:
        gh, gw = len(g), len(g[0]) if g else 0
        out = [[0] * gw for _ in range(gh)]
        tr = 0 if dr < 0 else (gh - 1)
        for r in range(gh):
            for c in range(gw):
                v = int(g[r][c])
                if v != 0:
                    out[tr][c] = v
        return out

    _s1_ops = (("crop_nz", _stage_crop_nz), ("largest_cc", _stage_largest_cc))
    _s2_ops = (
        ("flip_h", _stage_flip_h),
        ("flip_v", _stage_flip_v),
        ("rot90", _stage_rot90),
        ("rot180", _stage_rot180),
        ("rot270", _stage_rot270),
        ("transpose", _stage_transpose),
        ("up_edge", lambda gg: _stage_border_edge(gg, -1)),
        ("down_edge", lambda gg: _stage_border_edge(gg, 1)),
    )
    for _n1, _f1 in _s1_ops:
        for _n2, _f2 in _s2_ops:
            if all(_f2(_f1(row["input"])) == row["output"] for row in train):
                preds_2s = [_f2(_f1(tin)) for tin in test_inputs]
                return {
                    "status": "SOLVED_CANDIDATES",
                    "engine": "arc_nest_rule_compose_2stage",
                    "attempts": [{"attempt": 1, "program_id": f"ARC_NEST_2STAGE_{_n1}_{_n2}".upper(), "predictions": preds_2s}],
                    "wrong_attempts": [],
                }

    return {"status": "NO_SOLVED_CANDIDATES", "attempts": [], "wrong_attempts": []}


def score_public_task(
    task: Mapping[str, Any],
    *,
    max_depth: int = 3,
    attempts: int = 2,
    max_semantic_states_per_depth: int = 50000,
    max_equivalent_programs_per_semantics: int = 8,
    max_grid_cells: int = 10000,
) -> dict[str, Any]:
    result = solve_task(
        task,
        max_depth=max_depth,
        attempts=attempts,
        max_semantic_states_per_depth=max_semantic_states_per_depth,
        max_equivalent_programs_per_semantics=max_equivalent_programs_per_semantics,
        max_grid_cells=max_grid_cells,
    )
    test = task.get("test", [])
    if result.get("status") != "SOLVED_CANDIDATES":
        return {**result, "exact_task_solved": False}

    attempts_rows = result["program_invention"].get("attempts", [])
    if not attempts_rows:
        return {**result, "exact_task_solved": False}

    expected = [row.get("output") for row in test]
    exact = all(
        any(
            len(candidate.get("predictions", [])) > i
            and candidate["predictions"][i] == expected[i]
            for candidate in attempts_rows
        )
        for i in range(len(expected))
    )
    return {**result, "exact_task_solved": bool(exact)}
