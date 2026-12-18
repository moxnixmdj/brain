#!/usr/bin/env python3
"""Wave 68 (Iter-15 Plan V8) non-circular polyglot JS/C/Py repair, PSN, streaming ZWFM KB & 51-organ audit tests."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path


class TestWave68Iter15UnificationV1(unittest.TestCase):
    def test_01_polyglot_js_and_c_relational_flip_and_py_guard_repair(self) -> None:
        from canonical.runtime.live_brain_route_admission_v1 import solve

        r_js = solve({
            "task_id": "w68_js",
            "domain": "repair",
            "goal": "fix JS tax discount bug",
            "files": {
                "calc.js": "function total(p, r){ return p + p * r; }\nmodule.exports = { total };\n",
                "test_calc.js": "const assert=require('assert'); const {total}=require('./calc'); assert.strictEqual(total(100, 0.1), 90);\n",
            },
        })
        self.assertTrue(r_js["pass"])
        self.assertEqual(r_js["result"]["repairs"][0]["kind"], "test_verified_js")

        r_c = solve({
            "task_id": "w68_c",
            "domain": "repair",
            "goal": "fix struct clamp max",
            "files": {
                "clamp.c": "typedef struct { int lo, hi; } Range;\nint clamp(Range r, int v){ if (v < r.lo) return r.lo; if (v < r.hi) return r.hi; return v; }\n",
                "test_c.c": "#include <assert.h>\ntypedef struct { int lo, hi; } Range;\nint clamp(Range, int);\nint main(){ Range r={0,10}; assert(clamp(r, 5)==5); assert(clamp(r, 15)==10); return 0; }\n",
            },
        })
        self.assertTrue(r_c["pass"])
        self.assertEqual(r_c["result"]["repairs"][0]["kind"], "test_verified_c")

        r_py = solve({
            "task_id": "w68_py",
            "domain": "repair",
            "goal": "fix rate and fee across modules",
            "files": {
                "rate.py": "def rate(x): return x + 10\n",
                "fee.py": "from rate import rate\ndef total(x): return rate(x) * 2\n",
                "test_fee.py": "from fee import total\nassert total(5) == 30\nassert total(10) == 20\n",
            },
        })
        self.assertTrue(r_py["pass"])
        self.assertTrue(r_py["result"]["repaired"])

    def test_02_dormant_51_of_51_zero_weight_audit(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        audit = core.dormant_breakthrough_audit()
        self.assertGreaterEqual(audit["total"], 51)
        self.assertEqual(audit["ready"], audit["total"])
        self.assertEqual(audit["weights"], 0)
        for k in (
            "cow_angelic_zygote",
            "composer_route",
            "canonical_boundary_router",
            "epistemic_admission",
            "environment_broker",
            "aimed_action",
            "computer_env",
        ):
            self.assertTrue(audit["organs"][k]["loaded"])

    def test_03_psn_skill_network_and_streaming_zwfm_shard_wikisetrisk(self) -> None:
        from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1

        core = UnifiedZeroWeightCoreV1()
        traces = [
            [["inspect", f"f{i}.py"], ["parse", "ast"], ["slice", "backward"], ["verify", "sandbox"], ["emit", f"f{i}.py"]]
            for i in range(16)
        ]
        psn = core.compile_psn_skill_network(
            traces,
            snippets=["def f(x): return x + 1", "def g(y): return y + 2"],
        )
        self.assertTrue(psn["psn_active"])
        self.assertGreaterEqual(psn["compression_ratio"], 3.0)
        self.assertTrue(psn["ir_templates"])
        self.assertEqual(psn["weights"], 0)

        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            tsv = td_p / "extra_science.tsv"
            tsv.write_text("top_quark\tmass_gev\t172.69\nhiggs_boson\tmass_gev\t125.25\n", encoding="utf-8")
            fm_p = td_p / "kb.zwfm"
            ing = core.ingest_and_index_knowledge_shard(str(tsv), out_fm_path=str(fm_p))
            self.assertGreaterEqual(ing["added"], 2)
            self.assertTrue(fm_p.is_file())
            ans = core.wiki_set_risk_retrieve("What is the mass_gev of higgs_boson?", max_hops=2, max_reads=12)
            self.assertTrue(ans["answered"])
            self.assertEqual(ans["answer"], "125.25")


if __name__ == "__main__":
    unittest.main()
