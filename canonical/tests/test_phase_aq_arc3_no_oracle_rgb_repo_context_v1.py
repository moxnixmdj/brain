"""Phase AQ Verification Suite — 0 neural weights, $0.00, re=0.

Covers:
  - AQ1: No-goal-oracle (`goals=None`) ARC-AGI-3 autonomous goal inference, raw multi-pixel
    HxWx3 RGB sprite lifting via PR #7254's C99 `segment_rgb_frame_fast` (`_core_fast.c`) +
    GCD tile detection (40x40x3 -> 10x10), walkable floor marker preservation, non-local
    remote switch -> gate toggle, and teleporter portal link induction inside A*.
  - AQ2: `RepoContextSymbolResolver` — exact cross-file/same-file symbol typo, kwarg typo,
    dominant sibling kwarg insertion, attribute typo, and wrapper/method idiom repairs,
    wired live into `closed_loop_swe_repair_instant` + measured on real unmodified repo sources.
  - AQ3: Exact `117 raw / 79 unique` parity on `real_fix_pairs_87` after deleting redundant
    full-function `ast.dump` inside `minimal_subtree_transfer_v1.extract_function_ast_deltas`.
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any, Dict, List, Tuple

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.swe_kernel.minimal_subtree_transfer_v1 import MinimalSubtreeTransferStore


class TestPhaseAQArc3NoOracleRgbRepoContextV1(unittest.TestCase):
    def test_aq1_no_goal_oracle_sokoban_with_floor_marker(self) -> None:
        # 8x8 room with ego 'P', box 'B', and target floor pad 'G' — NO goals= argument passed!
        # Agent must explore, realize stepping onto 'G' alone does NOT win (and 'G' reappears as a
        # floor marker when ego steps off!), discover 'B' is pushable, hypothesize {'B': pos(G)}, and win!
        h, w = 8, 8
        walls = (
            {(0, c) for c in range(w)}
            | {(h - 1, c) for c in range(w)}
            | {(r, 0) for r in range(h)}
            | {(r, w - 1) for r in range(h)}
        )
        goal_pos = (5, 5)
        st = {"p": (2, 2), "b": (3, 3)}
        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

        def render() -> List[List[str]]:
            g = [["." for _ in range(w)] for _ in range(h)]
            for r, c in walls:
                g[r][c] = "#"
            g[goal_pos[0]][goal_pos[1]] = "G"
            g[st["b"][0]][st["b"][1]] = "B"
            g[st["p"][0]][st["p"][1]] = "P"
            return g

        def reset() -> List[List[str]]:
            st["p"] = (2, 2)
            st["b"] = (3, 3)
            return render()

        def step(a: str) -> Tuple[List[List[str]], bool, Dict[str, Any]]:
            dr, dc = dirs[a]
            nr, nc = st["p"][0] + dr, st["p"][1] + dc
            if (nr, nc) in walls:
                return render(), False, {"outcome": "running"}
            if (nr, nc) == st["b"]:
                br, bc = nr + dr, nc + dc
                if (br, bc) in walls:
                    return render(), False, {"outcome": "running"}
                st["b"] = (br, bc)
            st["p"] = (nr, nc)
            won = st["b"] == goal_pos
            return render(), won, {"outcome": "level_complete" if won else "running", "score": 1.0 if won else 0.0}

        res = UnifiedZeroWeightCoreV1.solve_arc3_lifted_world(
            step, render(), ["U", "D", "L", "R"],
            reset_fn=reset, goals=None, max_steps=160, max_resets=8,
        )
        self.assertTrue(res["solved"], res)
        self.assertGreaterEqual(res["autonomous_goal_hypotheses"], 1)
        self.assertIn("B", res["schemas"]["pushable_tokens"])

    def test_aq1_rgb_pixel_frame_40x40x3_c99_lifting_no_goal_oracle(self) -> None:
        # 10x10 world rendered as raw 40x40x3 RGB pixels (4x4 tiled sprites), NO goals= oracle!
        h, w, ts = 10, 10, 4
        colors = {
            ".": (16, 16, 24),
            "#": (96, 96, 112),
            "P": (32, 224, 64),
            "E": (240, 200, 16),
        }
        walls = (
            {(0, c) for c in range(w)}
            | {(h - 1, c) for c in range(w)}
            | {(r, 0) for r in range(h)}
            | {(r, w - 1) for r in range(h)}
            | {(4, c) for c in range(1, 7)}
        )
        st = {"p": (2, 2)}
        exit_pos = (7, 3)
        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

        def render_rgb() -> List[List[Tuple[int, int, int]]]:
            frame = [[colors["."] for _ in range(w * ts)] for _ in range(h * ts)]
            for r in range(h):
                for c in range(w):
                    tok = "#" if (r, c) in walls else ("E" if (r, c) == exit_pos else ".")
                    if (r, c) == st["p"]:
                        tok = "P"
                    rgb = colors[tok]
                    for dr in range(ts):
                        row = frame[r * ts + dr]
                        base = c * ts
                        for dc in range(ts):
                            row[base + dc] = rgb
            return frame

        def step(a: str) -> Tuple[List[List[Tuple[int, int, int]]], bool, Dict[str, Any]]:
            dr, dc = dirs[a]
            nr, nc = st["p"][0] + dr, st["p"][1] + dc
            if (nr, nc) not in walls:
                st["p"] = (nr, nc)
            won = st["p"] == exit_pos
            return render_rgb(), won, {"outcome": "level_complete" if won else "running"}

        lifted_info = UnifiedZeroWeightCoreV1.rgb_frame_to_lifted_grid(render_rgb())
        self.assertEqual(lifted_info["tile_size"], 4)
        self.assertEqual((lifted_info["height"], lifted_info["width"]), (10, 10))

        res = UnifiedZeroWeightCoreV1.solve_arc3_lifted_world(
            step, render_rgb(), ["U", "D", "L", "R"],
            goals=None, max_steps=100,
        )
        self.assertTrue(res["solved"], res)
        self.assertGreater(res["rgb_frames_lifted"], 0)
        self.assertLessEqual(res["steps"], 40)

    def test_aq1_remote_switch_gate_and_teleporter_portal(self) -> None:
        # 7x9 world split into 3 chambers:
        #   Col 0..2: start P=(3,1), remote switch 'S' at (1,2) opens remote gate 'G' at (3,3)
        #   Col 4..5: portal 'T' at (3,5) teleports ego directly across solid wall col 6 to (3,7)!
        #   Col 7: exit 'E' at (5,7)
        h, w = 7, 9
        walls = (
            {(0, c) for c in range(w)}
            | {(h - 1, c) for c in range(w)}
            | {(r, 0) for r in range(h)}
            | {(r, w - 1) for r in range(h)}
            | {(r, 3) for r in range(1, h - 1) if r != 3}
            | {(r, 6) for r in range(1, h - 1)}
        )
        st = {"p": (3, 1), "gate_open": False, "sw_used": False}
        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

        def render() -> List[List[str]]:
            g = [["." for _ in range(w)] for _ in range(h)]
            for r, c in walls:
                g[r][c] = "#"
            if not st["sw_used"]:
                g[1][2] = "S"
            if not st["gate_open"]:
                g[3][3] = "G"
            g[3][5] = "T"
            g[5][7] = "E"
            g[st["p"][0]][st["p"][1]] = "P"
            return g

        def step(a: str) -> Tuple[List[List[str]], bool, Dict[str, Any]]:
            dr, dc = dirs[a]
            nr, nc = st["p"][0] + dr, st["p"][1] + dc
            if (nr, nc) in walls or ((nr, nc) == (3, 3) and not st["gate_open"]):
                return render(), False, {"outcome": "running"}
            if (nr, nc) == (1, 2) and not st["sw_used"]:
                st["sw_used"] = True
                st["gate_open"] = True
            if (nr, nc) == (3, 5):
                nr, nc = 3, 7
            st["p"] = (nr, nc)
            won = st["p"] == (5, 7)
            return render(), won, {"outcome": "level_complete" if won else "running"}

        res = UnifiedZeroWeightCoreV1.solve_arc3_lifted_world(
            step, render(), ["U", "D", "L", "R"],
            goals=None, max_steps=120,
        )
        self.assertTrue(res["solved"], res)
        self.assertIn("S", res["schemas"]["switch_tokens"])
        self.assertTrue(res["schemas"]["portal_links"])

    def test_aq2_repo_context_symbol_kwarg_and_idiom_repairs(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        # 1. Cross-function keyword argument typo resolved from repo def signature
        src_kw = (
            "def format_record(name, *, include_header=False, uppercase=False):\n"
            "    s = name.upper() if uppercase else name\n"
            "    return ('HDR:' + s) if include_header else s\n\n"
            "def make_badge(user):\n"
            "    return format_record(user, include_headr=True, uppercase=True)\n"
        )
        r_kw = core.closed_loop_swe_repair_instant(
            src_kw, ["assert make_badge('ada') == 'HDR:ADA'"]
        )
        self.assertEqual(r_kw.get("status"), "repaired", r_kw)
        self.assertEqual(r_kw.get("repair_mode"), "repo_kwarg_typo_fix")

        # 2. Missing dominant sibling kwarg mined from repo call sites
        src_sib = (
            "def encode_val(v, *, strict=False):\n"
            "    if strict and v is None:\n"
            "        raise ValueError('none')\n"
            "    return str(v)\n\n"
            "def c1(x): return encode_val(x, strict=True)\n"
            "def c2(x): return encode_val(x, strict=True)\n"
            "def c3(x): return encode_val(x)\n"
        )
        r_sib = core.closed_loop_swe_repair_instant(
            src_sib,
            [
                "assert c3('ok') == 'ok'",
                "try:\n    c3(None)\n    assert False\nexcept ValueError:\n    pass",
            ],
        )
        self.assertEqual(r_sib.get("status"), "repaired", r_sib)

        # 3. Real sibling-file symbol typo resolved against RepoContextSymbolResolver
        sib = "def normalize_identifier(raw):\n    return raw.strip().lower()\n"
        bug = "def handle(x):\n    return normalise_identifier(x)\n"
        rsv = UnifiedZeroWeightCoreV1.index_repo_symbols([sib])
        props = UnifiedZeroWeightCoreV1.propose_repo_context_repairs(bug, [2], resolver=rsv)
        self.assertTrue(any("normalize_identifier(x)" in p[3] for p in props), props)

        # 4. Same-repo wrapper idiom mined from sibling sources
        sib_w = (
            "def a(token): return sanitize_tok(token)\n"
            "def b(token): return sanitize_tok(token)\n"
        )
        bug_w = "def c(token):\n    return token\n"
        props_w = UnifiedZeroWeightCoreV1.propose_repo_context_repairs(bug_w, [2], sibling_sources=[sib_w])
        self.assertTrue(any("sanitize_tok(token)" in p[3] for p in props_w), props_w)

    def test_aq1_rgb_zero_shot_transfer_40_to_60_and_live_router(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        colors = {".": (16, 16, 24), "#": (96, 96, 112), "P": (32, 224, 64), "E": (240, 200, 16)}
        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}

        def make_rgb(h: int, w: int, ts: int, br: int, be: int, s: Tuple[int, int], g: Tuple[int, int]):
            wl = (
                {(0, c) for c in range(w)}
                | {(h - 1, c) for c in range(w)}
                | {(r, 0) for r in range(h)}
                | {(r, w - 1) for r in range(h)}
                | {(br, c) for c in range(1, be)}
            )
            st = {"p": s}

            def rend():
                f = [[colors["."]] * (w * ts) for _ in range(h * ts)]
                for r in range(h):
                    for c in range(w):
                        tok = "#" if (r, c) in wl else ("E" if (r, c) == g else ".")
                        if (r, c) == st["p"]:
                            tok = "P"
                        rgb = colors[tok]
                        for dr in range(ts):
                            row = f[r * ts + dr]
                            base = c * ts
                            for dc in range(ts):
                                row[base + dc] = rgb
                return f

            def stp(a: str):
                dr, dc = dirs[a]
                nr, nc = st["p"][0] + dr, st["p"][1] + dc
                if (nr, nc) not in wl:
                    st["p"] = (nr, nc)
                won = st["p"] == g
                return rend(), won, {"outcome": "level_complete" if won else "running"}

            return rend, stp

        r1, s1 = make_rgb(10, 10, 4, 4, 7, (2, 2), (7, 3))
        res1 = core.solve_grid_world_autonomous(s1, r1(), ["U", "D", "L", "R"], goals=None, max_steps=100)
        self.assertTrue(res1["solved"], res1)
        self.assertLessEqual(res1["steps"], 28)

        r2, s2 = make_rgb(15, 15, 4, 7, 12, (2, 2), (12, 3))
        res2 = core.solve_grid_world_autonomous(
            s2, r2(), ["U", "D", "L", "R"], goals=None, max_steps=120, pretrained_schemas=res1["schemas"],
        )
        self.assertTrue(res2["solved"], res2)
        self.assertEqual(res2["emulator_mismatches"], 0)
        self.assertLessEqual(res2["steps"], 36)

    def test_aq1_key_door_hazard_no_goal_oracle_reset_safety(self) -> None:
        dirs = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}
        wl = (
            {(0, c) for c in range(8)}
            | {(7, c) for c in range(8)}
            | {(r, 0) for r in range(8)}
            | {(r, 7) for r in range(8)}
            | {(r, 4) for r in range(1, 7) if r != 4}
        )
        haz = {(2, 2), (5, 2)}
        st = {"p": (3, 1), "key": False, "door": False}

        def rend():
            g = [["."] * 8 for _ in range(8)]
            for r, c in wl:
                g[r][c] = "#"
            for r, c in haz:
                g[r][c] = "X"
            if not st["key"]:
                g[1][3] = "K"
            if not st["door"]:
                g[4][4] = "D"
            g[6][6] = "E"
            g[st["p"][0]][st["p"][1]] = "P"
            return g

        def rst():
            st["p"] = (3, 1)
            st["key"] = False
            st["door"] = False
            return rend()

        def stp(a: str):
            dr, dc = dirs[a]
            nr, nc = st["p"][0] + dr, st["p"][1] + dc
            if (nr, nc) in haz:
                return rst(), False, {"outcome": "reset"}
            if (nr, nc) in wl or ((nr, nc) == (4, 4) and not st["door"] and not st["key"]):
                return rend(), False, {"outcome": "running"}
            if (nr, nc) == (1, 3) and not st["key"]:
                st["key"] = True
            if (nr, nc) == (4, 4) and st["key"]:
                st["door"] = True
            st["p"] = (nr, nc)
            won = st["p"] == (6, 6)
            return rend(), won, {"outcome": "level_complete" if won else "running"}

        res = UnifiedZeroWeightCoreV1.solve_arc3_lifted_world(
            stp, rend(), ["U", "D", "L", "R"], reset_fn=rst, goals=None, max_steps=140, max_resets=6,
        )
        self.assertTrue(res["solved"], res)
        self.assertIn("X", res["schemas"]["hazard_tokens"])
        self.assertEqual(res["schemas"]["action_vec"].get("R"), [0, 1])

    def test_aq3_rfp87_exact_117_79_parity_after_ast_dump_deletion(self) -> None:
        root = Path(__file__).resolve().parents[2]
        rfp = json.loads((root / "canonical/corpus/real_fix_pairs_20261119_V1.json").read_text())["tasks"]
        ts = MinimalSubtreeTransferStore()
        tot = sum(ts.learn_from_file_pair(it["before"], it["after"]) for it in rfp)
        self.assertEqual(tot, 117)
        self.assertEqual(len(ts.rules()), 79)


if __name__ == "__main__":
    unittest.main()
