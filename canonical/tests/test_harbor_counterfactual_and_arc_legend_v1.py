#!/usr/bin/env python3
"""Focused real-execution tests for Harbor counterfactual staging, Getafix AST duals, and ARC legend hole fill."""
from __future__ import annotations

import base64
import json
import os
import pathlib
import subprocess
import sys
import tempfile

from canonical.runtime.unified_zero_weight_core_v1 import UnifiedZeroWeightCoreV1
from canonical.runtime.zero_weight_swe_v1 import GetafixASTMiner
from canonical.tools.stage_harbor_runtime_v1 import stage


def test_getafix_ast_duals_solve_real_bugs() -> None:
    miner = GetafixASTMiner()
    bit_src = "def cnt(n):\n    c = 0\n    while n:\n        n ^= n - 1\n        c += 1\n    return c\n"
    bit_cands = [src for src, _, _ in miner.generate_candidates(bit_src, max_candidates=12)]
    assert any("n &= n - 1" in c for c in bit_cands)

    gcd_src = "def gcd(a, b):\n    if b == 0:\n        return a\n    return gcd(a % b, b)\n"
    gcd_cands = [src for src, _, _ in miner.generate_candidates(gcd_src, max_candidates=12)]
    assert any("gcd(b, a % b)" in c for c in gcd_cands)

    flt_src = "def flt(arr):\n    for x in arr:\n        if isinstance(x, list):\n            for y in flt(x):\n                yield y\n        else:\n            yield flt(x)\n"
    flt_cands = [src for src, _, _ in miner.generate_candidates(flt_src, max_candidates=12)]
    assert any("yield x" in c for c in flt_cands)


def test_cold_staged_harbor_counterfactual_repair() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = pathlib.Path(tmp)
        prod = tmp_p / "producer"
        stage(prod)
        repo = tmp_p / "repo"
        repo.mkdir(parents=True)
        (repo / "pkg").mkdir()
        (repo / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (repo / "pkg" / "chunker.py").write_text(
            "def split_chunks(text, size):\n"
            "    out = []\n"
            "    while len(text) > size:\n"
            "        out.append(text[:size])\n"
            "        text = text[size:]\n"
            "    return out\n",
            encoding="utf-8",
        )
        (repo / "test_chunker.py").write_text(
            "from pkg.chunker import split_chunks\n\n"
            "def test_exact_and_remainder():\n"
            "    assert split_chunks('abcdef', 2) == ['ab', 'cd', 'ef']\n"
            "    assert split_chunks('abcde', 2) == ['ab', 'cd', 'e']\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
        subprocess.run(["git", "config", "user.email", "t@t"], cwd=str(repo), check=True)
        subprocess.run(["git", "config", "user.name", "t"], cwd=str(repo), check=True)
        subprocess.run(["git", "add", "."], cwd=str(repo), check=True)
        subprocess.run(["git", "commit", "-qm", "init"], cwd=str(repo), check=True)

        b64 = base64.b64encode(b"Fix pkg/chunker.py so test_chunker.py passes").decode()
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["PYTHONPATH"] = str(prod)
        env["HARBOR_RUNNER_STATE_DIR"] = str(tmp_p / "state")
        for ph in ("discover", "repair"):
            p = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    str(prod / "canonical/swe_kernel/harbor_in_container_runner_v1.py"),
                    "--phase",
                    ph,
                    "--instruction-b64",
                    b64,
                    "--timeout-s",
                    "45",
                ],
                cwd=str(repo),
                capture_output=True,
                text=True,
                env=env,
                timeout=60,
                check=True,
            )
            if ph == "repair":
                payload = json.loads(p.stdout.strip().splitlines()[-1])
                assert payload["pass"] is True
                assert payload["model_calls"] == 0
        verify = subprocess.run([sys.executable, "-m", "pytest", "-q", "test_chunker.py"], cwd=str(repo), capture_output=True, text=True)
        assert verify.returncode == 0


def test_arc_legend_enclosed_hole_fill() -> None:
    core = UnifiedZeroWeightCoreV1()
    tr_in1 = [
        [0, 4, 4, 4, 0, 0, 0],
        [0, 4, 0, 4, 0, 4, 3],
        [0, 4, 4, 4, 0, 7, 6],
        [0, 0, 0, 0, 0, 0, 0],
        [0, 3, 3, 3, 0, 0, 0],
        [0, 3, 0, 3, 0, 0, 0],
        [0, 3, 3, 3, 0, 0, 0],
    ]
    tr_out1 = [
        [0, 4, 4, 4, 0, 0, 0],
        [0, 4, 7, 4, 0, 4, 3],
        [0, 4, 4, 4, 0, 7, 6],
        [0, 0, 0, 0, 0, 0, 0],
        [0, 3, 3, 3, 0, 0, 0],
        [0, 3, 6, 3, 0, 0, 0],
        [0, 3, 3, 3, 0, 0, 0],
    ]
    tr_in2 = [
        [5, 1, 0, 0, 0, 0, 0],
        [7, 8, 0, 0, 0, 0, 0],
        [0, 0, 0, 5, 5, 5, 0],
        [0, 0, 0, 5, 0, 5, 0],
        [0, 0, 0, 5, 5, 5, 0],
        [0, 1, 1, 1, 0, 0, 0],
        [0, 1, 0, 1, 0, 0, 0],
        [0, 1, 1, 1, 0, 0, 0],
    ]
    tr_out2 = [
        [5, 1, 0, 0, 0, 0, 0],
        [7, 8, 0, 0, 0, 0, 0],
        [0, 0, 0, 5, 5, 5, 0],
        [0, 0, 0, 5, 7, 5, 0],
        [0, 0, 0, 5, 5, 5, 0],
        [0, 1, 1, 1, 0, 0, 0],
        [0, 1, 8, 1, 0, 0, 0],
        [0, 1, 1, 1, 0, 0, 0],
    ]
    te_in = [
        [0, 2, 2, 2, 0, 0, 0],
        [0, 2, 0, 2, 0, 0, 0],
        [0, 2, 2, 2, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 2, 5, 9, 0],
        [0, 0, 0, 8, 7, 4, 0],
    ]
    te_exp = [
        [0, 2, 2, 2, 0, 0, 0],
        [0, 2, 8, 2, 0, 0, 0],
        [0, 2, 2, 2, 0, 0, 0],
        [0, 0, 0, 0, 0, 0, 0],
        [0, 0, 0, 2, 5, 9, 0],
        [0, 0, 0, 8, 7, 4, 0],
    ]
    res = core.solve_arc_grid_transform([(tr_in1, tr_out1), (tr_in2, tr_out2)], te_in, use_gestalt=False)
    assert res.get("solved") is True
    assert res.get("prediction") == te_exp
