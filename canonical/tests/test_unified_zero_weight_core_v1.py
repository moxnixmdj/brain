"""Live unit tests for UnifiedZeroWeightCoreV1 (0 weights, 0 hardcoded templates)."""

from __future__ import annotations

import glob
from pathlib import Path

from canonical.runtime.unified_zero_weight_core_v1 import (
    BidirectionalSpecLearner,
    FirstOrderAGMMemory,
    RefusalLoop,
    RelationalWorldLearner,
    UnifiedZeroWeightCoreV1,
    anti_unify,
    estitch_compress_corpus,
    estitch_compress_hierarchical,
    eval_formal_term,
    expand_term,
    python_ast_to_term,
    slice_neighbor_tests,
)


def test_bidirectional_spec_learner_cross_domain() -> None:
    learner = BidirectionalSpecLearner()
    learner.learn("solve x = 2 mod 3 and x = 4 mod 5", ("CRT", (2, 3), (4, 5)))
    learner.learn("solve x = 1 mod 4 and x = 2 mod 7", ("CRT", (1, 4), (2, 7)))
    parsed_math = learner.parse("solve x = 5 mod 11 and x = 6 mod 13")
    assert parsed_math == ("CRT", (5, 11), (6, 13))
    # End-to-end exact symbolic evaluation: 71 % 11 == 5 and 71 % 13 == 6
    assert eval_formal_term(parsed_math) == 71

    learner.learn("click the submit button", ("Click", "submit"))
    learner.learn("click the cancel button", ("Click", "cancel"))
    assert learner.parse("click the delete button") == ("Click", "delete")

    # Variable-length LCS span generalization (different sentence lengths!)
    learner.learn("click the big red submit button", ("Click", "big red submit"))
    assert learner.parse("click the primary blue confirm order button") == (
        "Click",
        "primary blue confirm order",
    )


def test_refusal_loop_multistep_shell(tmp_path: Path) -> None:
    loop = RefusalLoop()
    loop.learn_refusal_law("/bin/sh: 1: ./alpha.sh: Permission denied", ("ChmodX", "alpha.sh"))
    loop.learn_refusal_law("/bin/sh: 1: ./beta.sh: Permission denied", ("ChmodX", "beta.sh"))
    loop.learn_refusal_law("ERROR: missing env var FOO_KEY", ("SetEnv", "FOO_KEY", "ok"))
    loop.learn_refusal_law("ERROR: missing env var BAR_VAL", ("SetEnv", "BAR_VAL", "ok"))

    script = tmp_path / "deploy_app.sh"
    script.write_text(
        '#!/bin/sh\nif [ -z "$MY_TOKEN" ]; then echo "ERROR: missing env var MY_TOKEN" >&2; exit 1; fi\n'
        'echo "DEPLOY_OK:$MY_TOKEN"\n',
        encoding="utf-8",
    )
    res = loop.run_shell("./deploy_app.sh", cwd=tmp_path, max_steps=6)
    assert res["pass"] is True
    assert res["steps"] == 3
    assert res["stdout"] == "DEPLOY_OK:ok"


def test_lossless_cons_tree_estitch_real_production_code() -> None:
    core = UnifiedZeroWeightCoreV1()
    paths = sorted(glob.glob("canonical/tests/fixtures/retained_repair_projects_v1/*.py"))
    assert len(paths) >= 4
    rep = core.compress_python_files(paths, max_macros=64)
    assert rep.corpus_size == 83
    assert rep.node_compression_ratio >= 2.0
    assert rep.depth_collapse_k >= 1.75


def test_obsequiv_synthesis_unseen_specs() -> None:
    core = UnifiedZeroWeightCoreV1()
    assert core.synthesize_with_memory(["x"], [((-5,), 0), ((0,), 0), ((7,), 7)]) is not None
    assert core.synthesize_with_memory(["a", "b"], [((1, 5), 5), ((9, 2), 9)]) is not None
    assert 0 in core.learned_constants


def test_zero_shot_math_prose_cas() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Unseen Unicode/LaTeX CRT (zero prior examples!)
    assert core.solve_math("Find x such that x ≡ 5 (mod 11) and x ≡ 6 (mod 13)") == 71
    # Unseen linear equation
    assert core.solve_math("Solve 3*x + 7 = 22 for x") == 5
    # Unseen quadratic equation
    assert core.solve_math("Solve x^2 - 5x + 6 = 0") == [2, 3]
    # Unseen 2x2 linear system
    assert core.solve_math("Solve 2x + 3y = 13 and x - y = -1") == {"x": 2, "y": 3}
    # Unseen 3x3 linear system (general N x N Gaussian elimination)
    assert core.solve_math("x + y + z = 6; 2x - y + z = 3; x + 2y - z = 2") == {
        "x": 1,
        "y": 2,
        "z": 3,
    }
    # Unseen exact symbolic differentiation & integration
    assert core.solve_math("Find the derivative of 3x^3 - 2x^2 + 5x - 7") == "9x^2-4x+5"
    assert core.solve_math("integrate 3x^2 + 2x from 0 to 2") == 12
    assert core.solve_math("integral of 3x^2 + 2x") == "x^3+x^2"
    # Unseen exact dimensional / unit conversion
    assert core.solve_math("convert 90 km/h to m/s") == 25
    assert core.solve_math("convert 2 hours to seconds") == 7200
    # Unseen exact Boolean SAT solver
    sat_model = core.solve_math("satisfy (A or B) and (not A or C) and (not B or not C)")
    assert isinstance(sat_model, dict) and (sat_model["A"] or sat_model["B"]) and (not sat_model["A"] or sat_model["C"]) and (not sat_model["B"] or not sat_model["C"])
    assert core.solve_math("satisfy (P -> Q) and P and not Q") == "UNSAT"
    # Unseen exact weighted graph shortest path (Dijkstra)
    assert core.solve_math("shortest path from A to D in A->B:4, A->C:2, C->B:1, B->D:5, C->D:10") == {
        "distance": 8,
        "path": ["A", "C", "B", "D"],
    }
    # Unseen exact number theory (modular inverse, modpow, prime factorization, Euler's totient)
    assert core.solve_math("modular inverse of 3 mod 11") == 4
    assert core.solve_math("2^100 mod 13") == 3
    assert core.solve_math("prime factorization of 360") == [2, 2, 2, 3, 3, 5]
    assert core.solve_math("Euler's totient of 36") == 12
    # Unseen exact N x N matrix algebra (determinant, matmul, inverse)
    assert core.solve_math("determinant of [[2, 1, 3], [0, -1, 4], [5, 2, 0]]") == 19
    assert core.solve_math("multiply [[1, 2], [3, 4]] and [[5, 6], [7, 8]]") == [[19, 22], [43, 50]]
    assert core.solve_math("inverse of [[1, 2], [3, 5]]") == [[-5, 2], [3, -1]]
    # Unseen exact statistics (mean, median, variance over Fraction)
    assert core.solve_math("mean of [2, 4, 6, 8]") == 5
    assert core.solve_math("median of [10, 2, 8, 4]") == 6
    assert core.solve_math("variance of [2, 4, 6, 8]") == 5
    # Unseen exact sequences, series & combinatorics
    assert core.solve_math("fibonacci 10") == 55
    assert core.solve_math("P(10, 3)") == 720
    assert core.solve_math("10 choose 3") == 120
    assert core.solve_math("sum of arithmetic series a=3 d=4 n=10") == 210
    assert core.solve_math("sum of geometric series a=2 r=3 n=5") == 242
    # Unseen exact arbitrary-radix base conversion
    assert core.solve_math("convert 255 from base 10 to base 16") == "FF"
    assert core.solve_math("convert 101101 from base 2 to base 10") == 45
    assert core.solve_math("convert FF from base 16 to base 2") == "11111111"
    # Unseen exact set theory
    assert core.solve_math("union of {1, 2, 3} and {3, 4, 5}") == [1, 2, 3, 4, 5]
    assert core.solve_math("intersection of {1, 2, 3} and {2, 3, 4}") == [2, 3]
    assert core.solve_math("difference of {1, 2, 3, 4} and {2, 4}") == [1, 3]
    assert core.solve_math("symmetric difference of {1, 2, 3} and {3, 4}") == [1, 2, 4]
    assert core.solve_math("is {1, 2} a subset of {1, 2, 3}") is True
    # Unseen exact vector & geometry engine
    assert core.solve_math("dot product of [1, 2, 3] and [4, 5, 6]") == 32
    assert core.solve_math("cross product of [1, 0, 0] and [0, 1, 0]") == [0, 0, 1]
    assert core.solve_math("manhattan distance between [1, 2, 3] and [4, 6, 3]") == 7
    assert core.solve_math("euclidean distance between [0, 0] and [3, 4]") == 5
    # Unseen exact higher-degree polynomial rational roots
    assert core.solve_math("Solve x^3 - 6x^2 + 11x - 6 = 0") == [1, 2, 3]
    # Unseen exact 2D DP string engine (edit distance & LCS)
    assert core.solve_math("edit distance between 'kitten' and 'sitting'") == 3
    assert core.solve_math("longest common subsequence of 'AGGTAB' and 'GXTXAYB'") == "GTAB"
    # Unseen exact combinatorial DP optimizer (0/1 Knapsack & min coin change)
    assert core.solve_math("knapsack capacity 7 with weights [1, 3, 4, 5] and values [1, 4, 5, 7]") == 9
    assert core.solve_math("min coins for 11 using [1, 5, 6]") == 2
    # Unseen exact DAG topological sort & cycle detection
    assert core.solve_math("topological sort of A->B, A->C, B->D, C->D") == ["A", "B", "C", "D"]
    assert core.solve_math("topological sort of A->B, B->C, C->A") == "CYCLE"
    # Unseen exact Minimum Spanning Tree (Kruskal)
    assert core.solve_math("minimum spanning tree of A-B:4, A-C:2, B-C:1, B-D:5, C-D:8") == {
        "weight": 8,
        "edges": [["B", "C"], ["A", "C"], ["B", "D"]],
    }
    # Unseen exact Maximum Flow (Edmonds-Karp)
    assert core.solve_math("max flow from S to T in S->A:10, S->B:5, A->B:15, A->T:5, B->T:10") == 15
    # Unseen exact interval algebra (merge intervals & max non-overlapping scheduling)
    assert core.solve_math("merge intervals [[1, 3], [2, 6], [8, 10], [15, 18]]") == [[1, 6], [8, 10], [15, 18]]
    assert core.solve_math("max non-overlapping intervals [[1, 4], [2, 3], [3, 5], [5, 7]]") == 3
    # Unseen exact sequence optimization (LIS & Kadane max subarray)
    assert core.solve_math("longest increasing subsequence of [10, 9, 2, 5, 3, 7, 101, 18]") == 4
    assert core.solve_math("maximum subarray sum of [-2, 1, -3, 4, -1, 2, 1, -5, 4]") == 6
    # Unseen exact 2D computational geometry (convex hull & Shoelace polygon area)
    assert core.solve_math("convex hull of [(0, 0), (1, 1), (2, 2), (2, 0), (0, 2), (1, 0.5)]") == [
        [0, 0], [2, 0], [2, 2], [0, 2]
    ]
    assert core.solve_math("area of polygon [(0, 0), (4, 0), (4, 3), (0, 3)]") == 12
    # Unseen exact Tarjan SCC & bipartite 2-coloring
    assert core.solve_math("strongly connected components of A->B, B->C, C->A, C->D, D->E, E->D") == [
        ["A", "B", "C"], ["D", "E"]
    ]
    assert core.solve_math("is graph bipartite A-B, B-C, C-D, D-A") is True
    assert core.solve_math("is graph bipartite A-B, B-C, C-A") is False
    # Unseen exact Bayesian inference over Fraction
    from fractions import Fraction
    assert core.solve_math("Bayes P(A)=0.01, P(B|A)=0.9, P(B|~A)=0.05") == Fraction(2, 13)
    assert core.solve_math("Bayes P(A)=1/10, P(B|A)=4/5, P(B|~A)=1/5") == Fraction(4, 13)
    # Unseen exact information theory (Shannon entropy & KL divergence in bits)
    assert core.solve_math("shannon entropy of [0.5, 0.5]") == 1.0
    assert core.solve_math("shannon entropy of [0.25, 0.25, 0.25, 0.25]") == 2.0
    assert core.solve_math("kl divergence of [0.5, 0.5] from [0.5, 0.5]") == 0.0
    # Unseen exact Ordinary Least Squares linear regression over Fraction
    assert core.solve_math("linear regression of [(1, 3), (2, 5), (3, 7), (4, 9)]") == {
        "slope": 2,
        "intercept": 1,
    }
    # Unseen exact Baby-Step Giant-Step discrete logarithm
    assert core.solve_math("discrete log 3^x = 13 mod 17") == 4
    assert core.solve_math("discrete log 2^x = 8 mod 11") == 3
    # Unseen exact Extended Euclidean Algorithm & linear congruence
    eg = core.solve_math("extended gcd of 240 and 46")
    assert eg["gcd"] == 2 and 240 * eg["x"] + 46 * eg["y"] == 2
    assert core.solve_math("solve 6x = 8 mod 14") == [6, 13]
    # Unseen exact All-Pairs Shortest Paths (Floyd-Warshall with negative edges)
    assert core.solve_math("all pairs shortest paths of A->B:3, B->C:-2, A->C:4, C->A:2") == {
        "A": {"A": 0, "B": 3, "C": 1},
        "B": {"A": 0, "B": 0, "C": -2},
        "C": {"A": 2, "B": 5, "C": 0},
    }
    # Unseen exact Maximum Bipartite Matching
    bm = core.solve_math("max bipartite matching of A-1, A-2, B-2, C-2, C-3")
    assert bm["size"] == 3 and bm["matching"] == {"A": "1", "B": "2", "C": "3"}
    # Unseen exact Eulerian Path / Circuit (Hierholzer's algorithm)
    assert core.solve_math("eulerian path of A->B, B->C, C->A, A->D") == ["A", "B", "C", "A", "D"]
    assert core.solve_math("eulerian circuit of A->B, B->C, C->A") == ["A", "B", "C", "A"]
    # Unseen exact KMP pattern search & longest palindromic substring
    assert core.solve_math("find all occurrences of 'aba' in 'ababa'") == [0, 2]
    assert core.solve_math("longest palindrome in 'babad'") == "bab"
    # Unseen exact Sieve of Eratosthenes & integer partition count p(n)
    assert core.solve_math("primes up to 30") == [2, 3, 5, 7, 11, 13, 17, 19, 23, 29]
    assert core.solve_math("10th prime") == 29
    assert core.solve_math("integer partitions of 10") == 42
    # Unseen exact Tarjan Articulation Points & Bridges
    assert core.solve_math("articulation points of A-B, B-C, C-D, B-D") == ["B"]
    assert core.solve_math("bridges of A-B, B-C, C-D, B-D") == [["A", "B"]]
    # Unseen exact Matrix Rank & RREF over Fraction
    assert core.solve_math("rank of [[1, 2, 3], [2, 4, 6], [1, 1, 1]]") == 2
    assert core.solve_math("rref of [[1, 2, -1, -4], [2, 3, -1, -11], [-2, 0, -3, 22]]") == [
        [1, 0, 0, -8],
        [0, 1, 0, 1],
        [0, 0, 1, -2],
    ]
    # Unseen exact Tonelli-Shanks modular square root
    assert core.solve_math("sqrt of 2 mod 7") == [3, 4]
    assert core.solve_math("sqrt of 5 mod 11") == [4, 7]
    assert core.solve_math("sqrt of 3 mod 7") == []
    # Unseen exact Lagrange polynomial interpolation over Fraction
    assert core.solve_math("interpolate [(0, 1), (1, 3), (2, 7)] at x=4") == 21
    assert core.solve_math("interpolate [(1, 2), (2, 5), (3, 10)] at x=5") == 26
    # Unseen exact rational continued fraction expansion
    assert core.solve_math("continued fraction of 415/93") == [4, 2, 6, 7]
    assert core.solve_math("continued fraction of 649/200") == [3, 4, 12, 4]
    # Unseen exact Graph Chromatic Number
    assert core.solve_math("chromatic number of A-B, B-C, C-A, A-D") == 3
    assert core.solve_math("chromatic number of A-B, B-C, C-D, D-A") == 2
    # Unseen exact Maximum Clique & Maximum Independent Set (Bron-Kerbosch)
    assert core.solve_math("maximum clique of A-B, B-C, C-A, A-D") == ["A", "B", "C"]
    assert core.solve_math("maximum independent set of A-B, B-C, C-D, D-E") == ["A", "C", "E"]
    # Unseen exact Traveling Salesman Problem (Held-Karp DP)
    assert core.solve_math("tsp of A-B:10, A-C:15, A-D:20, B-C:35, B-D:25, C-D:30") == 80
    # Unseen exact Matrix Trace & 2x2 Eigenvalues
    assert core.solve_math("trace of [[3, 1, 2], [0, 5, 4], [1, 2, 7]]") == 15
    assert core.solve_math("eigenvalues of [[4, 1], [2, 3]]") == [2, 5]
    # Unseen exact Multiplicative Order & Primitive Root
    assert core.solve_math("multiplicative order of 2 mod 7") == 3
    assert core.solve_math("primitive root mod 7") == 3
    # Unseen exact Enumerative Combinatorics (Catalan, Stirling 2nd kind, Derangements)
    assert core.solve_math("catalan 5") == 42
    assert core.solve_math("stirling 5 2") == 15
    assert core.solve_math("derangements of 5") == 44
    # Unseen exact Bellman-Ford shortest path with negative weights & negative cycle
    assert core.solve_math("bellman ford from A to D in A->B:4, A->C:5, C->B:-3, B->D:2") == {
        "distance": 4,
        "path": ["A", "C", "B", "D"],
    }
    assert core.solve_math("bellman ford from A to B in A->B:1, B->C:-3, C->A:1") == "NEGATIVE_CYCLE"
    # Unseen exact Polynomial Euclidean Division over Fraction
    assert core.solve_math("divide polynomial [1, -3, 2] by [1, -1]") == {"quotient": [1, -2], "remainder": [0]}
    assert core.solve_math("divide polynomial [1, 0, -1] by [1, -1]") == {"quotient": [1, 1], "remainder": [0]}
    # Unseen exact Game Theory (Nim-Sum & 2x2 Zero-Sum Nash Equilibrium)
    assert core.solve_math("nim sum of [3, 4, 5]") == 2
    assert core.solve_math("nash equilibrium of [[3, 0], [1, 2]]") == {
        "row": [Fraction(1, 4), Fraction(3, 4)],
        "col": [Fraction(1, 2), Fraction(1, 2)],
        "value": Fraction(3, 2),
    }
    # Unseen exact Markov Chain Stationary Distribution over Fraction
    assert core.solve_math("stationary distribution of [[0.7, 0.3], [0.4, 0.6]]") == [Fraction(4, 7), Fraction(3, 7)]
    assert core.solve_math("stationary distribution of [[0.5, 0.5], [0.25, 0.75]]") == [Fraction(1, 3), Fraction(2, 3)]
    # Unseen exact Arithmetic Functions (sigma_1, tau, Mobius mu)
    assert core.solve_math("sum of divisors of 12") == 28
    assert core.solve_math("number of divisors of 36") == 9
    assert core.solve_math("mobius of 30") == -1
    # Unseen exact Kirchhoff's Matrix-Tree Theorem (number of spanning trees)
    assert core.solve_math("number of spanning trees of A-B, B-C, C-A") == 3
    assert core.solve_math("number of spanning trees of A-B, B-C, C-D, D-A, A-C") == 8
    # Unseen exact Minimum-Weight Assignment (Hungarian algorithm)
    assert core.solve_math("minimum assignment of [[4, 1, 3], [2, 0, 5], [3, 2, 2]]") == {
        "cost": 5,
        "assignment": [1, 0, 2],
    }
    # Unseen exact Matrix Chain Multiplication & Rod Cutting DP
    assert core.solve_math("matrix chain multiplication of [10, 30, 5, 60]") == 4500
    assert core.solve_math("rod cutting length 8 with prices [1, 5, 8, 9, 10, 17, 17, 20]") == 22
    # Unseen exact Discrete Convolution / Polynomial Multiplication
    assert core.solve_math("convolve [1, 2, 3] and [4, 5]") == [4, 13, 22, 15]
    assert core.solve_math("convolve [1, -1] and [1, 1]") == [1, 0, -1]
    # Unseen exact Pell's Equation fundamental solution (including Fermat's D=61 challenge)
    assert core.solve_math("pell equation D=2") == {"x": 3, "y": 2}
    assert core.solve_math("pell equation D=7") == {"x": 8, "y": 3}
    assert core.solve_math("pell equation D=61") == {"x": 1766319049, "y": 226153980}
    # Unseen exact Sum of Two Squares & Lagrange Four-Square Decomposition
    assert core.solve_math("sum of two squares for 65") == [1, 8]
    assert core.solve_math("sum of two squares for 7") is None
    fs = core.solve_math("four squares for 31")
    assert fs is not None and len(fs) == 4 and sum(x * x for x in fs) == 31
    # Unseen exact Subset Sum with subset reconstruction
    ss_hit = core.solve_math("subset sum target 9 from [3, 34, 4, 12, 5, 2]")
    assert ss_hit is not None and sum(ss_hit) == 9
    assert core.solve_math("subset sum target 30 from [3, 34, 4, 12, 5, 2]") is None
    # Unseen symbolic combinatorics / arithmetic
    assert core.solve_math("comb(10, 3) + gcd(48, 18)") == 126


def test_relational_world_learner_sokoban_no_oracle() -> None:
    world = RelationalWorldLearner()
    # Observe raw frame transitions (no rules given!)
    g0 = [list("....."), list(".@B.."), list("..#.."), list(".....")]
    g1 = [list("....."), list("..@B."), list("..#.."), list(".....")]
    world.observe(g0, "R", g1)
    g2 = [list("....."), list("....."), list("..#.."), list(".....")]
    g_u0 = [list("....."), list(".@..."), list("....."), list(".....")]
    g_u1 = [list(".@..."), list("....."), list("....."), list(".....")]
    world.observe(g_u0, "U", g_u1)
    world.observe(g_u1, "D", g_u0)
    g_l1 = [list("....."), list("@...."), list("....."), list(".....")]
    world.observe(g_u0, "L", g_l1)
    # Blocked by wall '#'
    g_w = [list("....."), list("..@.."), list("..#.."), list(".....")]
    world.observe(g_w, "D", g_w)

    assert world.ego_token == "@"
    assert "B" in world.pushable_tokens
    assert "#" in world.wall_tokens

    # Plan pushing box B to (1, 4) on an unseen grid
    plan = world.plan_push(g0, "B", (1, 4))
    assert plan == ["R", "R"]


def test_first_order_agm_universal_quantifier_memory() -> None:
    mem = FirstOrderAGMMemory()
    mem.assert_fact("alice", "member_of", "berlin_team")
    mem.assert_fact("bob", "member_of", "berlin_team")
    mem.assert_fact("carol", "member_of", "tokyo_team")
    mem.assert_fact("alice", "has_role", "admin")
    mem.assert_fact("bob", "has_role", "admin")
    mem.assert_fact("carol", "has_role", "admin")

    # Universal quantifier: "nobody on the Berlin team has admin"
    removed = mem.retract_for_group("berlin_team", "has_role", "admin")
    assert removed == 2
    assert mem.query(pred="has_role", obj="admin") == [("carol", "has_role", "admin")]


def test_neighbor_test_regression_slicer(tmp_path: Path) -> None:
    (tmp_path / "test_alpha.py").write_text("import alpha.core\n", encoding="utf-8")
    (tmp_path / "test_beta.py").write_text("from beta import util\n", encoding="utf-8")
    (tmp_path / "test_both.py").write_text("from alpha.sub import x\n", encoding="utf-8")
    sliced = slice_neighbor_tests(tmp_path, ["alpha"])
    assert sliced == ["test_alpha.py", "test_both.py"]


def test_bootstrap_docstrings_and_macro_reuse() -> None:
    core = UnifiedZeroWeightCoreV1()
    paths = sorted(glob.glob("canonical/tests/fixtures/retained_repair_projects_v1/*.py"))
    stats = core.bootstrap_from_python_docstrings(paths)
    assert stats["pairs_harvested"] >= 20

    # Verify O(1) macro body reuse on a second call with new I/O examples of same semantics
    b1 = core.synthesize_with_memory(["x"], [((-5,), 0), ((0,), 0), ((7,), 7)])
    b2 = core.synthesize_with_memory(["x"], [((-99,), 0), ((42,), 42)])
    assert b1 is not None and b2 == b1


def test_synthesize_from_prose_spec_zero_shot() -> None:
    core = UnifiedZeroWeightCoreV1()
    prose = (
        "Write a function clamp_zero(x) such that "
        "clamp_zero(-5) == 0, clamp_zero(0) == 0, and clamp_zero(7) == 7."
    )
    res = core.synthesize_from_prose_spec(prose)
    assert res is not None
    assert res["func_name"] == "clamp_zero"
    ns: dict = {}
    exec(res["code"], ns)
    assert ns["clamp_zero"](-10) == 0
    assert ns["clamp_zero"](42) == 42


def test_jit_hypothesis_probe_ambiguous_prose() -> None:
    core = UnifiedZeroWeightCoreV1()
    r1 = core.jit_hypothesis_probe("Solve 4*x - 8 = 12")
    assert r1["mode"] == "exact_cas" and r1["answer"] == 5

    r2 = core.jit_hypothesis_probe("How does gradient free law consolidation prevent false refutations?")
    assert r2["mode"] == "jit_grounded_hypotheses" and len(r2["hits"]) >= 1

    # Pure English with NO inline examples and NO equations:
    r3 = core.jit_hypothesis_probe("Write a function that returns the double of x plus 1")
    assert r3["mode"] == "property_prose_synthesis" and r3["result"] is not None
    r4 = core.jit_hypothesis_probe("Write a function that returns the maximum of a and b")
    assert r4["mode"] == "property_prose_synthesis" and r4["result"] is not None


def test_rule_bank_save_and_reload(tmp_path: Path) -> None:
    l1 = BidirectionalSpecLearner()
    l1.learn("click the submit button", ("Click", "submit"))
    l1.learn("click the big red cancel button", ("Click", "big red cancel"))
    bank = tmp_path / "rule_bank.json"
    meta = l1.save_rule_bank(bank)
    assert meta["varlen_rules"] >= 1

    l2 = BidirectionalSpecLearner()
    loaded = l2.load_rule_bank(bank)
    assert loaded >= 1
    assert l2.parse("click the primary green save button") == ("Click", "primary green save")


def test_cli_bootstrap_end_to_end(tmp_path: Path) -> None:
    from canonical.runtime.unified_zero_weight_core_v1 import main

    out_bank = tmp_path / "bootstrapped.json"
    paths = sorted(glob.glob("canonical/tests/fixtures/retained_repair_projects_v1/*.py"))
    rc = main(["bootstrap", *paths, "--out", str(out_bank)])
    assert rc == 0
    assert out_bank.exists() and out_bank.stat().st_size > 50


def test_cli_external_harness_adapter(tmp_path: Path) -> None:
    import json
    from canonical.runtime.unified_zero_weight_core_v1 import main

    task_file = tmp_path / "math_task.json"
    task_file.write_text(json.dumps({"prompt": "Solve x^2 - 5x + 6 = 0"}), encoding="utf-8")
    assert main(["harness", "--suite", "math", "--task-json", str(task_file)]) == 0

    osw_file = tmp_path / "osworld_task.json"
    osw_file.write_text(
        json.dumps({
            "instruction": "click the save button",
            "a11y_nodes": [{"id": "b1", "role": "button", "name": "Save", "bbox": [0, 0, 100, 40]}],
        }),
        encoding="utf-8",
    )
    assert main(["harness", "--suite", "osworld", "--task-json", str(osw_file)]) == 0

    swe_file = tmp_path / "swe_task.json"
    swe_file.write_text(
        json.dumps({"source": "def f(x):\n    return x < 5\n", "test_cases": ["assert f(5) is True"]}),
        encoding="utf-8",
    )
    assert main(["harness", "--suite", "swe", "--task-json", str(swe_file)]) == 0

    tb4_file = tmp_path / "tb4_task.json"
    tb4_file.write_text(json.dumps({"stderr": "ModuleNotFoundError: No module named 'yaml'"}), encoding="utf-8")
    assert main(["harness", "--suite", "tb4", "--task-json", str(tb4_file)]) == 0

    arc_file = tmp_path / "arc3_task.json"
    arc_file.write_text(json.dumps({"rgb_frame": [[[0, 0, 0], [255, 0, 0]], [[0, 0, 0], [0, 0, 0]]]}), encoding="utf-8")
    assert main(["harness", "--suite", "arc3", "--task-json", str(arc_file)]) == 0


def test_ccg_semantic_parser_and_futamura_bridge(tmp_path: Path) -> None:
    core = UnifiedZeroWeightCoreV1()
    mem = FirstOrderAGMMemory()
    mem.assert_fact("alice", "member_of", "berlin")
    mem.assert_fact("bob", "member_of", "berlin")
    mem.assert_fact("carol", "member_of", "paris")
    mem.assert_fact("alice", "has", "admin")
    mem.assert_fact("bob", "has", "admin")
    mem.assert_fact("carol", "has", "admin")

    # 1. 4-Combinator Zero-Weight CCG: English -> FOL -> FirstOrderAGMMemory universal retraction
    res = core.execute_nl_memory("no engineer on berlin has admin", mem)
    assert res["status"] == "retracted_for_group"
    assert res["removed"] == 2
    assert mem.query(pred="has", obj="admin") == [("carol", "has", "admin")]

    # 2. Instant JIT Lexicon Acquisition: learn an unseen verb in <1ms and compose with quantifiers
    core.learn_ccg_word("approves", "(S\\NP)/NP", lambda o: lambda s: ("approves", s, o))
    parses = core.parse_ccg("every reviewer approves patch")
    assert parses and parses[0][0] == "S"
    assert parses[0][1] == ("forall", "x", ("implies", ("reviewer", "x"), ("approves", "x", "patch")))

    # 3. Unified Futamura + Wave41 Acceleration Bridge (Ochiai + DBSP + Operator Delta)
    buggy_src = "def f(x):\n    if x < 0:\n        return -x + 1\n    return x\n"
    ochiai = core.futamura.localize_fault_ochiai(buggy_src, ["assert f(3) == 3", "assert f(-2) == 2"])
    assert ochiai["total_pass"] == 1 and ochiai["total_fail"] == 1
    assert ochiai["ranked_lines"] and ochiai["ranked_lines"][0]["line"] == 3
    assert core.futamura.create_dbsp_belief_bus() is not None
    assert core.futamura.extract_operator_delta(
        "def f(a, b):\n    return a + b\n",
        "def f(a, b):\n    return a - b\n",
        "f",
    ) is not None

    # 4. 1-Shot Higher-Order Lexical Induction + Multi-Hop English Scientific Deduction (0 weights)
    induced = core.ccg.induce_binary_verb_from_pair("alice mentors bob", ("mentors", "alice", "bob"))
    assert induced == "mentors"
    p2 = core.parse_ccg("every senior mentors intern")
    assert p2 and p2[0][1] == ("forall", "x", ("implies", ("senior", "x"), ("mentors", "x", "intern")))

    sci_mem = FirstOrderAGMMemory()
    assert core.execute_nl_memory("orca is whale", sci_mem)["status"] == "asserted"
    assert core.execute_nl_memory("every whale is mammal", sci_mem)["status"] == "rule_asserted"
    assert core.execute_nl_memory("every mammal has lungs", sci_mem)["status"] == "rule_asserted"
    derived = core.ccg.deduce_fol(sci_mem)
    assert derived >= 2
    assert ("orca", "is", "mammal") in sci_mem.facts
    assert ("orca", "has", "lungs") in sci_mem.facts

    # 5. End-to-End Multi-Sentence English Paragraph -> CCG -> FOL Deduction -> Polar & Wh- QA
    bio_ctx = (
        "orca is whale. every whale is mammal. every mammal has lungs. "
        "salmon is fish. every fish has gills."
    )
    assert core.reason_english(bio_ctx, "does orca have lungs?") is True
    assert core.reason_english(bio_ctx, "does orca have gills?") is False
    assert core.reason_english(bio_ctx, "is orca a mammal?") is True
    assert core.reason_english(bio_ctx, "who has lungs?") == ["orca"]
    assert core.reason_english(bio_ctx, "what is orca?") == ["mammal", "whale"]

    # 6. Zero-Weight Pronoun Coreference Resolution + Passive Voice Normalization across sentences
    coref_ctx = "orca is whale. it has fins. every whale is mammal. release is audited by alice."
    assert core.reason_english(coref_ctx, "does orca have fins?") is True
    assert core.reason_english(coref_ctx, "is orca a mammal?") is True
    assert core.reason_english(coref_ctx, "who audits release?") == ["alice"]

    # 6b. Phase A: Conjunction/Relative-Clause Decomposition + External Structured KB + Bidirectional Realizer
    comp_ctx = "orca is whale, which has fins and every whale is mammal."
    assert core.reason_english(comp_ctx, "does orca have fins?") is True
    assert core.reason_english(comp_ctx, "is orca a mammal?") is True
    kb_mem = FirstOrderAGMMemory()
    core.ccg.ingest_structured_kb(
        [("electron", "is", "lepton"), ("forall", "lepton", "is", "fermion"), ("forall", "fermion", "has", "half_spin")],
        kb_mem,
    )
    assert core.ccg.answer_question("does electron have half_spin?", kb_mem) is True
    assert core.ccg.realize_fact_english(("electron", "has", "half_spin")) == "electron has half_spin."

    # 7. Zero-Weight Raw-Pixel RGB Frame -> Symbolic Grid + Connected-Component Object Graph
    BG = (0, 0, 0)
    RED = (255, 0, 0)
    BLU = (0, 0, 255)
    rgb = [
        [BG, BG, BG, BG],
        [BG, RED, BLU, BG],
        [BG, BG, BG, BG],
    ]
    grid, objs = core.futamura.segment_rgb_frame(rgb)
    assert grid[1][1] == "A" and grid[1][2] == "B" and grid[0][0] == "."
    assert len(objs) == 2 and objs[0]["color"] == RED and objs[1]["color"] == BLU

    # 8. Zero-Weight OSWorld Accessibility-Tree UI Grounder + Universal CLI Stderr Diagnostic
    a11y = [
        {"id": "btn_1", "role": "button", "name": "Submit Order", "bbox": (100, 200, 200, 240)},
        {"id": "inp_1", "role": "textbox", "name": "Search Box", "bbox": (10, 20, 310, 50)},
    ]
    g_click = core.futamura.ground_ui_action("click the submit button", a11y)
    assert g_click and g_click["node_id"] == "btn_1" and g_click["x"] == 150.0 and g_click["y"] == 220.0
    g_type = core.futamura.ground_ui_action("type hello world into search box", a11y)
    assert g_type and g_type["action"] == "type" and g_type["node_id"] == "inp_1" and g_type["text"] == "hello world"

    d1 = core.futamura.diagnose_cli_error("ModuleNotFoundError: No module named 'requests'")
    assert d1 == {"kind": "missing_python_module", "repair": "python3 -m pip install requests"}
    d2 = core.futamura.diagnose_cli_error("bash: jq: command not found")
    assert d2 and d2["kind"] == "missing_binary" and "jq" in d2["repair"]

    # 9. Closed-Loop Zero-Weight SWE Repair (Ochiai -> Targeted Mutation -> Full Test Verification)
    rep1 = core.futamura.closed_loop_swe_repair(
        "def abs_val(x):\n    if x < 0:\n        return -x + 1\n    return x\n",
        ["assert abs_val(3) == 3", "assert abs_val(-2) == 2", "assert abs_val(0) == 0"],
    )
    assert rep1["status"] == "repaired" and rep1["fault_line"] == 3
    rep2 = core.futamura.closed_loop_swe_repair(
        "def in_range(x, hi):\n    return x < hi\n",
        ["assert in_range(2, 5) is True", "assert in_range(5, 5) is True", "assert in_range(6, 5) is False"],
    )
    assert rep2["status"] == "repaired" and "<=" in rep2["patched_source"]

    # 9b. Phase B: Multi-File Closed-Loop SWE Repair across cross-importing modules
    mf_rep = core.futamura.closed_loop_multifile_swe_repair(
        files={
            "mf_math_ops.py": "def clamp_hi(x, hi):\n    return x if x < hi else hi - 1\n",
            "mf_pipeline.py": "from mf_math_ops import clamp_hi\ndef run(xs, hi):\n    return [clamp_hi(v, hi) for v in xs]\n",
        },
        test_cases=[
            "from mf_pipeline import run\nassert run([1, 5, 8], 5) == [1, 5, 5]",
        ],
    )
    assert mf_rep["status"] == "repaired" and mf_rep["patched_file"] == "mf_math_ops.py"

    # 9c. Upgrade 2: Multi-line whole-body re-synthesis (a bug NO single-token swap can fix)
    mf_rep2 = core.futamura.closed_loop_multifile_swe_repair(
        files={
            "mf2_calc.py": "def quad(x):\n    return x * 2\n",
            "mf2_use.py": "from mf2_calc import quad\ndef go(x):\n    return quad(x)\n",
        },
        test_cases=[
            "from mf2_calc import quad\nassert quad(3) == 9\nassert quad(0) == 0\nassert quad(-2) == 4",
        ],
    )
    assert mf_rep2["status"] == "repaired" and mf_rep2["patched_file"] == "mf2_calc.py"
    assert mf_rep2.get("repair_mode") == "whole_body_resynthesis"
    assert mf_rep2["candidates_tried"] >= 1 and "def quad" in mf_rep2["patched_source"]

    # 10. Universal Zero-Weight STRIPS Multi-Step Planner (DevOps & OSWorld workflows)
    devops_actions = [
        {"name": "cmake_configure", "pre": ["src_ready"], "add": ["configured"]},
        {"name": "cmake_build", "pre": ["configured"], "add": ["binary_built"]},
        {"name": "start_nginx", "pre": ["binary_built"], "add": ["server_up"]},
        {"name": "curl_verify", "pre": ["server_up"], "add": ["verified"]},
    ]
    plan = core.futamura.plan_strips(["src_ready"], ["verified"], devops_actions)
    assert plan == ["cmake_configure", "cmake_build", "start_nginx", "curl_verify"]

    # 10b. Phase C: English Goal -> STRIPS Target Predicate Compilation -> Shortest Plan
    nl_plan = core.futamura.compile_goal_to_strips_plan(
        "build the project and make sure it is verified",
        ["src_ready"],
        devops_actions,
    )
    assert nl_plan == ["cmake_configure", "cmake_build", "start_nginx", "curl_verify"]

    # 11. Phase D: Closed Raw-Pixel RGB -> RelationalWorldLearner Plan + Multi-Step OSWorld UI Workflow
    EGO = (0, 255, 0)
    BOX = (255, 165, 0)
    rgb0 = [[BG, BG, BG, BG], [EGO, BOX, BG, BG], [BG, BG, BG, BG]]
    rgb1 = [[BG, BG, BG, BG], [BG, EGO, BOX, BG], [BG, BG, BG, BG]]
    rgb_plan = core.futamura.plan_rgb_world_transitions([(rgb0, "R", rgb1)], rgb0, BOX, (1, 3))
    assert rgb_plan == ["R", "R"]

    wf = core.futamura.plan_and_ground_ui_workflow(
        ["type hello world into search box", "click the submit button"],
        a11y,
    )
    assert len(wf) == 2 and wf[0] and wf[0]["action"] == "type" and wf[1] and wf[1]["node_id"] == "btn_1"

    # 12. Upgrade 1: Auto-Compile Raw English Corpus -> Persistent Zero-Weight World Law Bank JSON -> Reload & QA
    kb_path = tmp_path / "world_law_bank.json"
    meta = core.ccg.compile_corpus_to_kb_file(
        ["proton is baryon. every baryon is hadron.", "every hadron has quarks."],
        kb_path,
    )
    assert meta["facts_saved"] >= 4
    reloaded = FirstOrderAGMMemory()
    assert reloaded.load_kb(kb_path) >= 4
    assert core.ccg.answer_question("does proton have quarks?", reloaded) is True

    # 13. Upgrade 3: Manpage corpus -> persistent STRIPS operator bank -> English-goal DevOps planning
    op_bank_path = tmp_path / "operator_bank.json"
    man_corpus = [
        ("buildtool", "buildtool -- build the project. Requires src. Use buildtool to build the binary."),
        ("deployer", "deployer -- deploy the app. Requires build. Use deployer to deploy. --env prod"),
        ("checker", "checker -- verify the endpoint. Requires deploy. Use checker to verify. --timeout 5"),
    ]
    meta2 = core.futamura.compile_manpage_corpus(man_corpus, op_bank_path)
    assert meta2["operators_saved"] == 3
    bank = core.futamura.load_operator_bank(op_bank_path)
    assert [op["name"] for op in bank] == ["buildtool", "deployer", "checker"]
    checker_op = next(op for op in bank if op["name"] == "checker")
    assert "--timeout" in checker_op["flags"] and checker_op["pre"] == ["deploy"]
    nl_plan2 = core.futamura.compile_goal_to_strips_plan(
        "build it then deploy and verify",
        ["src"],
        bank,
    )
    assert nl_plan2 == ["buildtool", "deployer", "checker"]

    # 14. Upgrade 4: Continual Instant Learning compounding — macros/bodies/constants round-trip across process boundaries
    from canonical.runtime.unified_zero_weight_core_v1 import LearnedMacro as _LearnedMacro

    bank_path = tmp_path / "compound_bank.json"
    macro = _LearnedMacro(
        "@M0", ("Add", ("Name", "$0"), ("Const", "int", "1")), 1, 4, 5, 6, "cd" * 8
    )
    core.learned_macros.append(macro)
    core.learned_constants.append(7)
    core.learned_bodies.append((("x",), "return x * 7"))
    stats4 = core.persist_compounding_bank(bank_path)
    assert bank_path.is_file() and stats4["macros"] >= 1 and stats4["bodies"] >= 1
    fresh = UnifiedZeroWeightCoreV1()
    loaded = fresh.load_compounding_bank(bank_path)
    assert loaded["loaded"] is True and loaded["macros"] >= 1
    assert any(m.digest == macro.digest for m in fresh.learned_macros)
    assert 7 in fresh.learned_constants
    assert (("x",), "return x * 7") in fresh.learned_bodies
    fresh.load_compounding_bank(bank_path)
    assert sum(1 for m in fresh.learned_macros if m.digest == macro.digest) == 1
    assert sum(1 for p, b in fresh.learned_bodies if (p, b) == (("x",), "return x * 7")) == 1


def test_estitch_hierarchical_real_repo_lossless() -> None:
    """Multi-round hierarchical E-Stitch compresses real repo ASTs with 100% lossless round-trip."""
    import ast

    files = sorted(glob.glob("canonical/tests/fixtures/retained_repair_projects_v1/*.py"))
    assert len(files) >= 4
    cons_terms = []
    for f in files:
        tree = ast.parse(Path(f).read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                cons_terms.append(python_ast_to_term(node))
    assert len(cons_terms) >= 80
    res = estitch_compress_hierarchical(cons_terms, rounds=3, max_macros_per_round=48, max_spine_rounds=160)
    assert res["raw_ast_depth_collapse_k"] >= 2.35
    assert res["node_compression_ratio"] >= 3.40
    assert res["mdl_compression_ratio"] >= 1.50
    assert res["total_macros"] >= 100


def test_unified_core_jit_ingest_real_repo_compounding(tmp_path: Path) -> None:
    """UnifiedZeroWeightCoreV1 JIT-ingests a real repo, compresses it, and persists the macro bank."""
    core = UnifiedZeroWeightCoreV1()
    rep = core.jit_ingest_repo_corpus("canonical/tests/fixtures/retained_repair_projects_v1")
    assert rep.corpus_size >= 80
    assert rep.depth_collapse_k >= 2.35
    assert rep.node_compression_ratio >= 3.40
    assert rep.mdl_compression_ratio >= 1.50


def test_unified_core_solve_universal_pipeline() -> None:
    """Single universal entrypoint auto-ingests repo JIT corpus and routes math/terminal tasks."""
    core = UnifiedZeroWeightCoreV1()
    r1 = core.solve_universal({
        "kind": "math",
        "math_prose": "solve x^2 - 5x + 6 = 0",
        "repo_dir": "canonical/tests/fixtures/retained_repair_projects_v1",
    })
    assert r1["weights"] == 0
    assert r1["jit_ingested"] is True
    assert r1["jit_depth_collapse_k"] >= 2.35
    assert r1["status"] == "solved" and r1["answer"] == [2, 3]
    r2 = core.solve_universal({
        "kind": "tb4",
        "stderr": "ModuleNotFoundError: No module named 'yaml'",
    })
    assert r2["status"] == "diagnosed" and r2["diagnosis"]["kind"] == "missing_python_module"
    assert r2["next_command"] == "python3 -m pip install yaml"
    r3 = core.solve_universal({
        "kind": "swe",
        "file_path": "target.py",
        "source": "def f(x):\n    return x < 5\n",
        "test_code": "assert f(5) is True\nassert f(6) is False\n",
    })
    assert r3["weights"] == 0 and "unified_diff" in r3
    r4 = core.solve_universal({
        "kind": "arc3",
        "width": 2,
        "height": 2,
        "rgb": [0, 0, 0, 255, 0, 0, 0, 0, 0, 0, 0, 0],
    })
    assert r4["status"] == "perceived" and len(r4["objects"]) == 1 and r4["next_action"] == "probe_move_right"
    r5 = core.solve_universal({"goal": "repair python bug using ast synthesis"})
    assert r5["status"] == "routed" and r5["routed"] is not None


def test_wcoj_freejoin_and_slotted_ce_unification() -> None:
    """C++17 AGM-ordered WCOJ FreeJoin & PLDI-2025 Slotted CE-Unify reject bogus rules."""
    from canonical.runtime.babble_popper_kernel_v1 import BabbleEGraphLibrary

    facts = [f"edge(u{i}, v{i})" for i in range(120)] + [
        "edge(a, b)", "edge(b, c)", "edge(a, c)",
    ]
    wres = BabbleEGraphLibrary.match_relational_wcoj(
        facts, ["edge(?x, ?y)", "edge(?y, ?z)", "edge(?x, ?z)"]
    )
    assert wres is not None and wres["match_count"] == 1
    assert wres["matches"][0] == {"?x": "a", "?y": "b", "?z": "c"}

    r_eq = BabbleEGraphLibrary.check_equiv_slotted_ce(
        "Lambda(Args(x), add(x, 0))", "Lambda(Args(y), add(0, y))"
    )
    assert r_eq is not None and r_eq["equivalent"] is True and r_eq["ce_disproved"] is False

    r_ce = BabbleEGraphLibrary.check_equiv_slotted_ce(
        "add(x, 1)", "add(x, 2)", rules=["add(?a, 1) => add(?a, 2)"]
    )
    assert r_ce is not None and r_ce["equivalent"] is False
    assert r_ce["ce_disproved"] is True and r_ce["rejected_rules"] == 1


def test_poly_systems_and_multihunk_anti_overfit() -> None:
    """Exact Q Gröbner/linear prose systems and genuine 2-file SWE co-repair (no dead-param shortcut)."""
    core = UnifiedZeroWeightCoreV1()
    rm1 = core.solve_universal({"kind": "math", "text": "Solve x + y = 10 and x * y = 21 for integer x <= y."})
    assert rm1["status"] == "solved" and rm1["answer"] == {"x": 3, "y": 7}

    rm2 = core.solve_universal({"kind": "math", "text": "2x + 3y = 12, x - y = 1. Find x and y."})
    assert rm2["status"] == "solved" and rm2["answer"] == {"x": 3, "y": 2}

    rsw = core.solve_universal({
        "kind": "swe",
        "goal": "Fix discount calculation and cap minimum total at 0 across cart and pricing.",
        "files": {
            "shop/__init__.py": "",
            "shop/pricing.py": "def apply_discount(price, pct):\n    return price * (1 - pct)\n",
            "shop/cart.py": "from .pricing import apply_discount\ndef checkout(items, pct):\n    raw = sum(items)\n    return apply_discount(raw, pct)\n",
        },
        "tests": [
            "from shop.cart import checkout\nassert checkout([50, 50], 20) == 80\nassert checkout([50, 50], 120) == 0"
        ],
    })
    assert rsw["status"] == "solved" and rsw["repaired"] is True
    pfiles = rsw.get("patched_files") or rsw.get("files") or {}
    assert "apply_discount" in pfiles.get("shop/cart.py", "")
    assert "/ 100" in pfiles.get("shop/pricing.py", "")


def test_estitch_continual_samefile_2hunk_and_pythonpath() -> None:
    """E-Stitch continual compression, same-file 2-hunk parser repair, PYTHONPATH CLI, & WCOJ Popper ILP."""
    import glob
    from canonical.runtime.babble_popper_kernel_v1 import PopperFailureILP

    core = UnifiedZeroWeightCoreV1()
    est = core.compress_and_learn_from_repo(sorted(glob.glob("canonical/runtime/*.py"))[:8], max_functions=40)
    assert est.get("roundtrip_verified") is True and est.get("node_compression_ratio", 0) > 1.2

    r_kv = core.solve_universal({
        "kind": "swe",
        "goal": "Fix parse_kv to strip quotes/whitespace and skip comments and empty lines.",
        "files": {
            "cfg.py": (
                "def parse_kv(text):\n"
                "    out = {}\n"
                "    for line in text.splitlines():\n"
                "        k, v = line.split(\"=\")\n"
                "        out[k] = v\n"
                "    return out\n"
            )
        },
        "tests": [
            "from cfg import parse_kv\n"
            "assert parse_kv(\"# cmt\\n  a = 1 \\n\\nb = \\\"hi\\\"\\n\") == {\"a\": \"1\", \"b\": \"hi\"}\n"
        ],
    })
    assert r_kv["status"] == "solved" and r_kv["repaired"] is True

    r_tp = core.solve_universal({
        "kind": "terminal",
        "stderr": "Traceback (most recent call last):\n  File \"scripts/run.py\", line 2, in <module>\n    from mypkg.core import main\nModuleNotFoundError: No module named 'mypkg'",
        "goal": "run scripts/run.py cleanly when mypkg is in repo root",
    })
    assert r_tp.get("next_command") == "PYTHONPATH=. python3 scripts/run.py"

    ilp_res = PopperFailureILP.learn_rule(
        pos=[("a", "c"), ("d", "f")],
        neg=[("a", "b"), ("d", "e")],
        bk={
            "edge": [("a", "b"), ("b", "c"), ("d", "e"), ("e", "f")]
            + [(f"n{i}", f"m{i}") for i in range(25)]
        },
        max_body=2,
        max_vars=3,
    )
    assert ilp_res is not None and ilp_res["solved"] is True and ilp_res["neg_covered"] == 0













