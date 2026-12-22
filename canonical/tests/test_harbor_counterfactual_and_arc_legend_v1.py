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


def test_getafix_step_8c_scope_and_structural_duals() -> None:
    miner = GetafixASTMiner()
    # Scope swap in enumerate
    bs_src = "def bsort(arr, k):\n    counts = [0] * k\n    out = []\n    for i, c in enumerate(arr):\n        out.extend([i] * c)\n    return out\n"
    assert any("enumerate(counts)" in s for s, _, _ in miner.generate_candidates(bs_src, max_candidates=48))
    # Subscript offset - 1
    lcs_src = "def lcs_dp(dp, i, j):\n    return 1 + dp[i - 1, j]\n"
    assert any("dp[i - 1, j - 1]" in s for s, _, _ in miner.generate_candidates(lcs_src, max_candidates=48))
    # Symmetric slice
    rec_src = "def f(a, b):\n    return f(a[1:], b)\n"
    assert any("f(a[1:], b[1:])" in s for s, _, _ in miner.generate_candidates(rec_src, max_candidates=48))
    # Counter return
    par_src = "def ok(s):\n    depth = 0\n    for c in s:\n        depth += 1 if c == '(' else -1\n    return True\n"
    assert any("return depth == 0" in s for s, _, _ in miner.generate_candidates(par_src, max_candidates=48))
    # Recursive wrapper strip + list-comp union + post-while stack push
    assert any("return f(a[1:], b[1:])" in s for s, _, _ in miner.generate_candidates("def f(a, b):\n    return 1 + f(a[1:], b[1:])\n", max_candidates=48))
    assert any("rest_sub + [[x] + y for y in rest_sub]" in s for s, _, _ in miner.generate_candidates("def p(arr):\n    x, *r = arr\n    rest_sub = p(r)\n    return [[x] + y for y in rest_sub]\n", max_candidates=48))
    sy_src = "def sy(tokens):\n    out, opstack = [], []\n    for tok in tokens:\n        if isinstance(tok, int):\n            out.append(tok)\n        else:\n            while opstack:\n                out.append(opstack.pop())\n    return out\n"
    assert any("opstack.append(tok)" in s for s, _, _ in miner.generate_candidates(sy_src, max_candidates=48))


def test_arc_oe_new_general_primitives() -> None:
    core = UnifiedZeroWeightCoreV1()
    # 1. Single-color border frame (2 train pairs so color-swap is ruled out)
    r1 = core.solve_arc_grid_transform(
        [
            ([[0, 0, 0], [0, 3, 0], [0, 0, 0]], [[3, 3, 3], [3, 0, 3], [3, 3, 3]]),
            ([[0, 0, 0, 0], [0, 4, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]], [[4, 4, 4, 4], [4, 0, 0, 4], [4, 0, 0, 4], [4, 4, 4, 4]]),
        ],
        [[0, 0, 0, 0], [0, 0, 7, 0], [0, 0, 0, 0], [0, 0, 0, 0]],
        use_gestalt=False,
    )
    assert r1.get("solved") and r1.get("prediction") == [[7, 7, 7, 7], [7, 0, 0, 7], [7, 0, 0, 7], [7, 7, 7, 7]]

    # 2. Border-double upscale (3x3 -> 5x5 rules out uniform scale2)
    r2 = core.solve_arc_grid_transform(
        [([[1, 2, 3], [4, 5, 6], [7, 8, 9]], [[1, 1, 2, 3, 3], [1, 1, 2, 3, 3], [4, 4, 5, 6, 6], [7, 7, 8, 9, 9], [7, 7, 8, 9, 9]])],
        [[5, 6, 7], [8, 9, 1], [2, 3, 4]],
        use_gestalt=False,
    )
    assert r2.get("solved") and r2.get("prediction") == [
        [5, 5, 6, 7, 7],
        [5, 5, 6, 7, 7],
        [8, 8, 9, 1, 1],
        [2, 2, 3, 4, 4],
        [2, 2, 3, 4, 4],
    ]

    # 3. Divider collision-free overlay
    r3 = core.solve_arc_grid_transform(
        [
            ([[1, 0, 5, 0, 2], [0, 0, 5, 0, 0]], [[1, 2], [0, 0]]),
            ([[1, 0, 5, 2, 0], [0, 0, 5, 0, 0]], [[1, 0], [0, 0]]),
        ],
        [[0, 3, 5, 4, 0], [0, 0, 5, 0, 0]],
        use_gestalt=False,
    )
    assert r3.get("solved") and r3.get("prediction") == [[4, 3], [0, 0]]


def test_getafix_step8c_general_duals_and_augassign() -> None:
    miner = GetafixASTMiner()
    # AugAssign dual (+= -> -=)
    aa_src = "def net(items):\n    total = 10\n    for x in items:\n        total += x\n    return total\n"
    assert any("total -= x" in s for s, _, _ in miner.generate_candidates(aa_src, max_candidates=96))
    # Null guard disjunction (if a and b -> if a or b)
    ng_src = "def walk(node1, node2):\n    if node1 is None and node2 is None:\n        return False\n    return True\n"
    assert any("if node1 is None or node2 is None:" in s for s, _, _ in miner.generate_candidates(ng_src, max_candidates=96))
    # Graph visited-set insertion
    vis_src = "def dfs(u, vis):\n    if u in vis:\n        return True\n    else:\n        for v in u:\n            dfs(v, vis)\n"
    assert any("vis.add(u)" in s for s, _, _ in miner.generate_candidates(vis_src, max_candidates=96))
    # Multi-key LHS container swap
    lhs_src = "def ins(d1, d2, k1, k2):\n    d1[k1] = 1\n    d1[k2] = 2\n"
    assert any("d2[k2] = 2" in s for s, _, _ in miner.generate_candidates(lhs_src, max_candidates=96))


def test_unified_mega_organ_isolates_failing_pytest_targets() -> None:
    core = UnifiedZeroWeightCoreV1()
    with tempfile.TemporaryDirectory() as td:
        tp = pathlib.Path(td)
        (tp / "pkg").mkdir()
        (tp / "pkg" / "__init__.py").write_text("", encoding="utf-8")
        (tp / "pkg" / "ledger.py").write_text(
            "def balance(credits, debits):\n"
            "    total = sum(credits)\n"
            "    for d in debits:\n"
            "        total += d\n"
            "    return total\n",
            encoding="utf-8",
        )
        (tp / "tests").mkdir()
        (tp / "tests" / "test_ledger.py").write_text(
            "from pkg.ledger import balance\n\n"
            "def test_balance():\n"
            "    assert balance([10, 5], [3]) == 12\n",
            encoding="utf-8",
        )
        (tp / "tests" / "test_slow_unrelated.py").write_text(
            "import time\n\n"
            "def test_slow():\n"
            "    time.sleep(3.5)\n"
            "    assert True\n",
            encoding="utf-8",
        )
        res = core.repair_repository_unified(
            tp,
            instruction="Fix balance in pkg/ledger.py so debits are subtracted.",
            apply_patch=False,
            test_timeout_s=2.0,
        )
        assert res.get("repaired") is True
        assert res.get("engine") == "getafix_ast_miner_8c"
        patched = (res.get("patched_files") or {}).get("pkg/ledger.py", "")
        assert "total -= d" in patched


