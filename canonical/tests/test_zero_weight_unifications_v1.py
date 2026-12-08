"""Locks the zero-weight unification invariants added on 2026-12-08 (0 weights, 0 `re.*`).

Covers four mechanisms that were previously un-wired or over-aggressive:

1. `dual_method_prefs_from_skill_store` derives `{removed_method: [preferred_method]}`
   from verified alpha-canonical skills, and `_preferred_method_hits` prefers the
   skill-proved dual while demoting its rename siblings (the `rstrip -> lstrip` transfer).
2. Retained-repair monotonicity is already gated in K1/L1; here we assert the mechanism
   is actually *reachable* from `repair_repository` (the adapter exposes the prefs).
3. Degenerate whole-expression hole skills (`__BRAIN_HOLE_0__`) are demoted behind
   anchored skills rather than dropped (dropping them silently killed all skill transfer).
4. Cross-file sibling broadcast reports the unified `coordinated_2file:` prefix so
   multi-file coordination is one reported outcome regardless of mechanism.
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from canonical.runtime.instant_swe_skill_store_v1 import propose_from_skills
from canonical.runtime.unified_zero_weight_core_v1 import (
    UnifiedZeroWeightCoreV1,
    _preferred_method_hits,
    dual_method_prefs_from_skill_store,
)

PROVISIONAL = "PROVISIONAL__ADMITTED_FROM_VERIFIED_FIX"


def _skill(skill_id: str, before: str, after: str, *, support: int = 1) -> dict:
    return {
        "skill_id": skill_id,
        "status": PROVISIONAL,
        "mode": "expr",
        "ast_position": "expr",
        "before_pattern": before,
        "after_pattern": after,
        "hole_kinds": {"__BRAIN_HOLE_0__": "Call"},
        "hole_to_orig": {},
        "alpha_locals": [],
        "hole_dataflow": {},
        "required_hole_traits": {},
        "support_hole_traits": {},
        "exception_type_hint": "AssertionError",
        "angelic_kind_hint": "",
        "support_count": support,
        "refutations": [],
        "provenance_examples": [],
        "external_model_dependency": False,
        "parameters_stored": 0,
    }


class TestDualMethodPrefs(unittest.TestCase):
    def test_derivation_from_verified_skill(self) -> None:
        store = {"skills": {"s1": _skill("s1", "__BRAIN_HOLE_0__.rstrip", "__BRAIN_HOLE_0__.lstrip")}}
        self.assertEqual(dual_method_prefs_from_skill_store(store), {"rstrip": ["lstrip"]})

    def test_refuted_skills_do_not_steer(self) -> None:
        sk = _skill("s1", "__BRAIN_HOLE_0__.rstrip", "__BRAIN_HOLE_0__.lstrip")
        sk["status"] = "REFUTED__TESTS_STILL_FAIL"
        self.assertEqual(dual_method_prefs_from_skill_store({"skills": {"s1": sk}}), {})

    def test_preferred_beats_sibling(self) -> None:
        prefs = {"rstrip": ["lstrip"]}
        orig = '    return _int_to_bytes(num).strip(b"\\x00")\n'
        prefer = '    return _int_to_bytes(num).lstrip(b"\\x00")\n'
        sibling = '    return _int_to_bytes(num).rstrip(b"\\x00")\n'
        self.assertEqual(_preferred_method_hits(prefer, orig, prefs), (True, False))
        self.assertEqual(_preferred_method_hits(sibling, orig, prefs), (False, True))
        self.assertEqual(_preferred_method_hits(orig, orig, prefs), (False, False))

    def test_adapter_exposes_prefs_to_lcp(self) -> None:
        """retained-repair: teaching then heldout must not cost MORE candidates."""
        from canonical.tests import retained_repair_curriculum_v1 as rrc

        core = UnifiedZeroWeightCoreV1()
        with tempfile.TemporaryDirectory() as td:
            teach = rrc.build_case(Path(td) / "t", "integer_encoding", "teaching")
            r1 = core.repair_repository(Path(teach["project"]), ["test_behavior.py"], engine="zero_weight", apply=True)
            self.assertEqual(r1["status"], "repaired")
            held = rrc.build_case(Path(td) / "h", "integer_encoding", "heldout")
            r2 = core.repair_repository(Path(held["project"]), ["test_behavior.py"], engine="zero_weight", apply=True)
            self.assertEqual(r2["status"], "repaired")
            self.assertLessEqual(r2["candidates_tried"], r1["candidates_tried"])


class TestSkillDemotion(unittest.TestCase):
    def test_loose_hole_skill_is_demoted_not_dropped(self) -> None:
        import ast

        store = {
            "skills": {
                "loose": _skill("loose", "__BRAIN_HOLE_0__", "bool(__BRAIN_HOLE_0__)", support=9),
                "tight": _skill("tight", "__BRAIN_HOLE_0__.strip()", "__BRAIN_HOLE_0__.lstrip()", support=1),
            }
        }
        target = ast.parse("s.strip()\n").body[0]
        props = propose_from_skills(store, target.value, ast_position="expr")
        self.assertTrue(props, "both skills should be proposable")
        self.assertEqual(props[0]["skill_id"], "tight")
        self.assertIn("loose", [p["skill_id"] for p in props])
        self.assertEqual([p["specificity"] for p in props], ["anchored", "loose"])


class TestCoordinatedLabel(unittest.TestCase):
    def test_cross_file_broadcast_reports_coordinated_prefix(self) -> None:
        core = UnifiedZeroWeightCoreV1()
        files = {
            "alpha.py": "def inc(x):\n    return x - 1\n",
            "beta.py": "from alpha import inc\ndef score(x):\n    return inc(x) - 2\n",
        }
        tests = [
            "from alpha import inc\nassert inc(4) == 5",
            "from beta import score\nassert score(4) == 7",
        ]
        res = core.futamura.closed_loop_multifile_swe_repair(files, tests)
        self.assertEqual(res["status"], "repaired")
        self.assertTrue(res["repair_mode"].startswith("coordinated_2file:"), res["repair_mode"])
        self.assertEqual(len(res.get("patched_files") or {}), 2)


if __name__ == "__main__":
    unittest.main()
