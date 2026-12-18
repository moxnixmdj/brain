"""Tests for Waves 1-3 zero-weight frontier upgrades:
- Federated contract `req_list` fix (`unified_hidden_capability_federation_v1`)
- MemRL cross-domain rerank + EdgeMem hypergraph (`_zw_repograph_and_jit_kb_v1`)
- EvoSkillPackageStore + ActiveDynamicsProber (`universal_computer_agent_v1`)
- ARC subgrid periodic repair, divider-count pulse & 6k-cell tree (`arc_gestalt_estitch_organ_v1`)
- SWE compositional `kwarg_fwd`, `try_wrap`, `assert_to_raise` (`_zw_obs_swe_synthesizer_v1`)
"""

from __future__ import annotations

import ast
import unittest


class TestWave23FrontierUpgrades(unittest.TestCase):
    def test_federated_contract_req_list_no_nameerror(self) -> None:
        from canonical.runtime.unified_hidden_capability_federation_v1 import (
            audit_federated_contracts,
            run_federated_engine,
        )

        audit = audit_federated_contracts()
        self.assertGreaterEqual(audit["total_engines"], 311)
        self.assertEqual(
            audit["strict_fail_closed_on_empty"] + audit["zero_required_input_engines"],
            audit["total_engines"],
        )
        self.assertGreaterEqual(audit["zero_required_passed"], 1)
        # Engine missing required input must fail closed cleanly (never raise NameError)
        res = run_federated_engine("nonexistent_or_empty", {})
        self.assertIsInstance(res, dict)

    def test_memrl_cross_domain_and_edgemem_hypergraph(self) -> None:
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import (
            EdgeMemHypergraph,
            InstantJITKnowledgeEngine,
            MemRLUtilityTable,
        )

        ut = MemRLUtilityTable()
        for _ in range(4):
            ut.update("swe", "fix python bug", "git diff ast patch", 1.0)
        rr = ut.cross_domain_rerank(
            "fix python bug",
            [{"experience": "other", "score": 0.6}, {"experience": "git diff ast patch", "score": 0.55}],
            domain="swe",
        )
        self.assertEqual(rr[0]["experience"], "git diff ast patch")
        self.assertGreater(rr[0]["memrl_q"], rr[1]["memrl_q"])

        em = EdgeMemHypergraph()
        em.ingest_turn("Getafix AST edit mining for try except blocks", domain="swe", turn_id="t1")
        em.ingest_turn("ARC periodic grid symmetry tiling", domain="arc", turn_id="t2")
        ehits = em.retrieve("try except Getafix", top_k=2)
        self.assertTrue(ehits.get("hits"))
        self.assertIn("Getafix", str(ehits["hits"][0]))

        jit = InstantJITKnowledgeEngine()
        jit.edgemem_ingest("Getafix AST edit mining for try except blocks", domain="swe", turn_id="t1")
        jhits = jit.edgemem_retrieve("Getafix try except", top_k=2)
        self.assertTrue(jhits.get("hits"))

    def test_evoskill_package_store_and_active_dynamics_prober(self) -> None:
        from canonical.swe_kernel.universal_computer_agent_v1 import (
            ActiveDynamicsProber,
            EvoSkillPackageStore,
        )

        pkg = EvoSkillPackageStore()
        pkg.admit_package(
            skill_id="click_submit",
            app="web",
            intent="Click Submit",
            plan_steps=["focus", "click"],
            verified=True,
        )
        pkg.admit_package(
            skill_id="click_submit",
            app="web",
            intent="Click Submit",
            plan_steps=["focus", "click"],
            verified=True,
        )
        recalled = pkg.retrieve("web", "Click Submit", top_k=2)
        self.assertTrue(recalled)
        self.assertEqual(recalled[0]["skill_id"], "click_submit")

        state = {"focused": False}
        prober = ActiveDynamicsProber()
        pr = prober.probe_dynamics(
            snapshot_fn=lambda: dict(state),
            step_fn=lambda a: (state.update({"focused": True}) if a == "focus" else None, {"ok": True})[1],
            actions=["noop", "focus"],
        )
        self.assertEqual(pr["probes_used"], 2)
        self.assertEqual(pr["laws"]["noop"]["kind"], "noop")
        self.assertEqual(pr["laws"]["focus"]["kind"], "state_transition")

    def test_arc_subgrid_periodic_repair_and_divider_pulse(self) -> None:
        from canonical.runtime.arc_gestalt_estitch_organ_v1 import (
            induce_subgrid_periodic_repair_and_pulse,
        )

        # Framed subgrid with 1 corrupted cell per box
        x1 = (
            (8, 8, 8, 8, 8, 8, 8, 8),
            (8, 3, 3, 3, 3, 3, 3, 8),
            (8, 3, 1, 2, 1, 2, 3, 8),
            (8, 3, 2, 9, 2, 1, 3, 8),
            (8, 3, 1, 2, 1, 2, 3, 8),
            (8, 3, 2, 1, 2, 1, 3, 8),
            (8, 3, 3, 3, 3, 3, 3, 8),
            (8, 8, 8, 8, 8, 8, 8, 8),
        )
        y1 = (
            (8, 8, 8, 8, 8, 8, 8, 8),
            (8, 3, 3, 3, 3, 3, 3, 8),
            (8, 3, 1, 2, 1, 2, 3, 8),
            (8, 3, 2, 1, 2, 1, 3, 8),
            (8, 3, 1, 2, 1, 2, 3, 8),
            (8, 3, 2, 1, 2, 1, 3, 8),
            (8, 3, 3, 3, 3, 3, 3, 8),
            (8, 8, 8, 8, 8, 8, 8, 8),
        )
        res = induce_subgrid_periodic_repair_and_pulse([(x1, y1)])
        self.assertIsNotNone(res)
        self.assertEqual(res[1](x1), y1)

        # Divider-count pulse
        x2 = (
            (0, 5, 5, 4, 0, 0, 0, 0, 0, 0),
            (0, 0, 2, 4, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 4, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        )
        y2 = (
            (0, 5, 5, 4, 5, 0, 5, 0, 5, 0),
            (0, 0, 2, 4, 2, 2, 2, 2, 2, 2),
            (0, 0, 0, 4, 0, 0, 0, 0, 0, 0),
            (0, 0, 0, 0, 0, 0, 0, 0, 0, 0),
        )
        res2 = induce_subgrid_periodic_repair_and_pulse([(x2, y2)])
        self.assertIsNotNone(res2)
        self.assertEqual(res2[1](x2), y2)

    def test_swe_compositional_kwarg_fwd_try_wrap_assert(self) -> None:
        from canonical.runtime._zw_obs_swe_synthesizer_v1 import (
            generate_compositional_ast_candidates,
        )

        src = (
            "from mod import InnerError\n"
            "class OuterError(Exception):\n"
            "    pass\n"
            "def parse_item(x):\n"
            "    raise InnerError(x)\n"
            "def helper(node, first=True):\n"
            "    if isinstance(node, list):\n"
            "        return helper(node[0])\n"
            "    assert isinstance(node, str)\n"
            "    return parse_item(node)\n"
        )
        cands = generate_compositional_ast_candidates(src, target_lines=[8, 9, 10], max_candidates=120)
        descs = [d for _, d, _ in cands]
        self.assertTrue(any(d.startswith("kwarg_fwd:helper+=first@L8") for d in descs), descs)
        self.assertTrue(any(d.startswith("try_wrap:InnerError->OuterError@L10") for d in descs), descs)
        self.assertTrue(any(d.startswith("assert_to_raise:") for d in descs), descs)
        for cs, _, _ in cands[:10]:
            ast.parse(cs)


if __name__ == "__main__":
    unittest.main()
