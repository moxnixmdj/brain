"""Blind-generalization and regression tests for P0-P5 zero-weight upgrades."""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

from canonical.runtime.fast_substrate_v1 import (
    JitRLAdvantageTable,
    RawTraceLedger,
    SQLiteKnowledgeStore,
    StructureMappingEngine,
    SuffixArrayIndex,
    batch_cvec_hash64,
)
from canonical.runtime.unified_zero_weight_core_v1 import (
    FirstOrderAGMMemory,
    UnifiedZeroWeightCoreV1,
    estitch_compress_corpus,
    python_ast_to_term,
)
from canonical.runtime.zero_weight_env_v1 import (
    CheckpointedWorkflowExecutor,
    NumericSafeActionModel,
    OpineActiveWorldModel,
    compress_a11y_tree,
    diagnose_cli_error_v2,
    ground_ui_action_v2,
    motion_delta_segment,
    segment_rgb_frame_v2,
)
from canonical.runtime.zero_weight_nl_cas_v1 import (
    diff_expr,
    format_expr,
    integrate_expr,
    parse_expr,
    solve_equation_general,
)
from canonical.runtime.zero_weight_swe_v1 import (
    CoWTestZygote,
    GetafixASTMiner,
    ObsEGraph,
    RepoSymbolGraph,
    induce_conditional_guard,
    load_dormant_swe_organ,
    localize_zero_line,
)


def test_fast_substrate_components(tmp_path: Path) -> None:
    hashes = batch_cvec_hash64([[1, 2, 3], [1, 2, 3], [3, 2, 1]])
    assert hashes[0] == hashes[1] and hashes[0] != hashes[2]

    sa = SuffixArrayIndex()
    sa.build(["alpha", "beta", "gamma", "alpha", "beta", "delta"])
    assert sa.count(["alpha", "beta"]) == 2
    assert sa.count(["beta", "delta"]) == 1
    matched_n, dist = sa.next_token_distribution(["alpha", "beta"])
    assert matched_n >= 2
    assert {tok for tok, _ in dist[:2]} == {"gamma", "delta"}
    assert dist[0][1] > dist[2][1]

    ks = SQLiteKnowledgeStore(tmp_path / "kb.sqlite")
    ks.add_document("d1", "DBSP", "incremental view maintenance via differential dataflow", "test")
    assert len(ks.search_docs("differential")) == 1
    ks.add_triples([("a", "rel", "b", "test"), ("b", "rel", "c", "test"), ("c", "rel", "d", "test")])
    path = ks.multihop_path("a", "d")
    assert path is not None and len(path) == 3
    ks.close()

    ledger = RawTraceLedger(tmp_path / "raw.jsonl")
    ledger.record({"domain": "swe", "status": "miss", "score": 0})
    ledger.record({"domain": "swe", "status": "hit", "score": 1})
    assert len(ledger.query(domain="swe", status="hit")) == 1

    adv = JitRLAdvantageTable()
    adv.observe("s", "good", 1.0)
    adv.observe("s", "bad", 0.0)
    assert adv.advantage("s", "good") > adv.advantage("s", "bad")

    sme = StructureMappingEngine.align(
        [("causes", "heat", "expansion"), ("greater", "sun", "earth")],
        [("causes", "voltage", "current"), ("greater", "battery", "resistor")],
    )
    assert sme["mapping"].get("heat") == "voltage"


def test_broad_nl_drs_coref_and_three_valued_logic() -> None:
    core = UnifiedZeroWeightCoreV1()
    # Zero <function> closure leaks on complex clauses
    for sent in (
        "Alice gave Bob the book and he read it.",
        "The server was restarted by the engineer after it crashed.",
        "Although the cache expired, the old value was returned.",
        "Neither Carol nor Dave owns a laptop.",
    ):
        parsed = core.parse_ccg(sent)
        assert parsed and "<function" not in repr(parsed)

    assert core.reason_english_3val("Alice gave Bob the book and he read it.", "Did Bob read the book?") is True
    assert core.reason_english_3val("The server was restarted by the engineer.", "Who restarted the server?") == ["engineer"]
    assert core.reason_english_3val("Although the cache expired, the old value was returned.", "Was the old value returned?") is True
    assert core.reason_english_3val("If a user lacks admin, the request is rejected. Eve lacks admin.", "Is the request rejected?") is True
    assert core.reason_english_3val("Neither Carol nor Dave owns a laptop.", "Does Carol own a laptop?") is False
    # Open-world Unknown must return None, not False
    assert core.reason_english_3val("Alice is a doctor.", "Is Bob a doctor?") is None


def test_compositional_cas_and_latex() -> None:
    core = UnifiedZeroWeightCoreV1()
    assert format_expr(diff_expr(parse_expr("sin(x^2)"), "x")) == "2*x*cos(x^2)"
    assert integrate_expr(parse_expr("x * e^x"), "x") is not None
    assert solve_equation_general("|2x - 5|", "x + 1", "x") == [Fraction(4, 3), 6]
    assert core.solve_math("What is the remainder when 7^2026 is divided by 13?") == 4
    assert core.solve_math("Find the sum of all integers from 1 to 100 that are divisible by 3 or 5.") == 2418
    assert core.solve_math("How many distinct permutations of the letters of MISSISSIPPI exist?") == 34650
    assert core.solve_math("Two dice are rolled; what is the probability their sum is prime given both are odd?") == Fraction(1, 9)
    assert core.solve_math("Compute the integral of x * e^x from 0 to 1.") == 1
    assert core.solve_math("A cyclic group of order 12 has how many subgroups?") == 6
    assert core.solve_math(r"Evaluate \frac{2}{3} + \frac{5}{6}") == Fraction(3, 2)


def test_strict_mdl_accounting_and_docstring_bootstrap() -> None:
    import ast

    src = Path("canonical/runtime/fast_substrate_v1.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    terms = [python_ast_to_term(n) for n in tree.body if isinstance(n, ast.FunctionDef)][:8]
    _, rep = estitch_compress_corpus(terms, max_macros=4)
    assert rep.true_mdl_nodes_after == rep.total_nodes_after + rep.dictionary_nodes + rep.spine_dictionary_nodes
    assert rep.true_mdl_compression_ratio > 0.0

    core = UnifiedZeroWeightCoreV1()
    boot = core.bootstrap_from_python_docstrings(["canonical/runtime/unified_zero_weight_core_v1.py"])
    assert boot["pairs_harvested"] > 0 and boot["rules_induced"] > 0


def test_swe_localizer_getafix_cogs_chompy_cow_and_quarantine() -> None:
    repo = RepoSymbolGraph.from_files({
        "pkg/parser.py": "def parse_iso_timestamp(raw):\n    '''Parse RFC3339 date string.'''\n    return raw\n",
        "pkg/store.py": "def flush_wal_buffer(fd):\n    '''Sync write-ahead log pages.'''\n    return fd\n",
    })
    hits = localize_zero_line("RFC3339 timestamp parsing fails on offset", repo, top_k=2)
    assert hits[0]["file"] == "pkg/parser.py"

    miner = GetafixASTMiner()
    stats = miner.fit([
        ("def f(x):\n    return x.old_api()\n", "def f(x):\n    return x.new_api()\n"),
        ("def g(a):\n    return a < 10\n", "def g(a):\n    return a <= 10\n"),
    ])
    assert stats["unique_templates"] >= 2
    cands = miner.generate_candidates("def h(z):\n    return z.old_api()\n")
    assert any("new_api()" in cs for cs, _, _ in cands)

    # COGS e-class splitting
    eg = ObsEGraph([({"x": 0}, 0), ({"x": 2}, 4)])
    eg.add("x + x", 3, lambda e: e["x"] + e["x"])
    eg.add("x * x", 3, lambda e: e["x"] * e["x"])
    assert eg.split_on_counterexample({"x": 3}, 9) == 1

    # CHOMPY guard induction
    g = induce_conditional_guard([{"v": 2}, {"v": 5}], [{"v": 0}, {"v": -1}])
    assert g is not None and g[1]({"v": 0}) and not g[1]({"v": 2})

    # CoW fork test zygote
    z = CoWTestZygote()
    res = z.run_candidate("def add1(n):\n    return n + 1\n", lambda ns: (ns["add1"](4) == 5, "ok"))
    assert res["passed"] is True

    # Quarantine strictly blocks benchmark twin module
    blocked = False
    try:
        load_dormant_swe_organ("canonical.swe_kernel.causal_twin_solvers_v1")
    except ValueError:
        blocked = True
    assert blocked is True

    # Sibling-function entry-guard plastic surgery + stdlib dual + BoolOp drop + regex suffix
    donor_file = (
        "def sibling_fn(seq, n):\n"
        "    if n < 0:\n"
        "        raise ValueError('n must be >= 0')\n"
        "    if n == 0:\n"
        "        return\n"
        "    yield from seq[:n]\n\n"
        "def target_fn(seq, n):\n"
        "    '''Take first n items.'''\n"
        "    yield from seq[:n]\n"
    )
    sg_cands = miner.generate_candidates(donor_file, target_lines=[10], max_candidates=24)
    assert any("sibling_guard:sibling_fn->target_fn" in desc for _, desc, _ in sg_cands)

    miner_re = GetafixASTMiner()
    miner_re.fit([('PAT = r"^[a-z]+$"\n', 'PAT = r"^[a-z]+\\Z"\n')])
    re_cands = miner_re.generate_candidates('OTHER = r"^[0-9]+$"\n', target_lines=[1])
    assert any(r"\Z" in cs for cs, _, _ in re_cands)

    dual_cands = miner.generate_candidates('a, b = s.split("@", 1)\n', target_lines=[1])
    assert any('s.rsplit("@", 1)' in cs for cs, _, _ in dual_cands)

    bool_cands = miner.generate_candidates('if a is None or not b or c == 1:\n    pass\n', target_lines=[1])
    assert any("if a is None or not b:" in cs for cs, _, _ in bool_cands)

    # 1-variable alpha-renaming in sibling entry-guard plastic surgery (never renames self/cls)
    alpha_file = (
        "class Helper:\n"
        "    def step(self, x):\n"
        "        if self.ready:\n"
        "            return None\n"
        "        return x\n\n"
        "def donor_fn(items, size):\n"
        "    if size < 0:\n"
        "        raise ValueError('size must be >= 0')\n"
        "    if size == 0:\n"
        "        return\n"
        "    yield from items[:size]\n\n"
        "def consumer_fn(iterable, chunk_size):\n"
        "    yield from iterable[:chunk_size]\n"
    )
    alpha_cands = miner.generate_candidates(alpha_file, target_lines=[15], max_candidates=24)
    assert any("donor_fn[size->chunk_size]->consumer_fn" in desc and "if chunk_size < 0:" in cs for cs, desc, _ in alpha_cands)
    assert not any("[self->" in desc for _, desc, _ in alpha_cands)

    # Formatting-independent AST equivalence + standalone zero-line historical project repair
    from pathlib import Path
    from canonical.runtime.zero_weight_swe_v1 import ast_equivalent, repair_historical_project

    assert ast_equivalent("# comment\nf(\n    'a',\n    b,\n)\n", 'f("a", b)\n')
    assert not ast_equivalent("f(a, b)\n", "f(b, a)\n")

    # Same-scope dual identifier swap + sibling isinstance / except tuple widening
    swap_src = "def clip(x, lower, upper):\n    if x > lower:\n        return upper\n    return x\n"
    sw_cands = miner.generate_candidates(swap_src, target_lines=[2], max_candidates=40)
    assert any("if x > upper:" in cs for cs, _, _ in sw_cands)

    widen_src = (
        "def f1(x):\n"
        "    if isinstance(x, (str, bytes)):\n"
        "        return True\n"
        "    try:\n"
        "        return int(x)\n"
        "    except (TypeError, ValueError):\n"
        "        return 0\n\n"
        "def f2(y):\n"
        "    if isinstance(y, str):\n"
        "        return True\n"
        "    try:\n"
        "        return int(y)\n"
        "    except ValueError:\n"
        "        return 0\n"
    )
    wi_cands = miner.generate_candidates(widen_src, target_lines=[10, 14], max_candidates=40)
    assert any("isinstance(y, (str, bytes))" in cs for cs, _, _ in wi_cands)
    assert any("except (TypeError, ValueError):" in cs for cs, _, _ in wi_cands)

    bits_dir = Path("canonical/tests/fixtures/historical_repair_projects_v1/bits_capacity")
    if bits_dir.exists():
        hres = repair_historical_project(bits_dir, miner=miner, max_candidates=30, timeout_sec=5.0)
        assert hres["repaired"] is True
        assert hres["localization_mode"] == "auto_zero_line"
        assert hres["ast_matches_upstream_after"] is True


def test_cli_gui_vision_and_zero_oracle_opine() -> None:
    assert diagnose_cli_error_v2("error while loading shared libraries: libfoo.so.1")["kind"] == "missing_shared_lib"
    assert diagnose_cli_error_v2("Makefile:8: *** missing separator.  Stop.")["kind"] == "make_missing_separator"
    assert diagnose_cli_error_v2("error[E0382]: borrow of moved value: `buf`")["kind"] == "rust_borrow_moved"
    assert diagnose_cli_error_v2("OSError: [Errno 98] Address already in use")["kind"] == "port_in_use"

    nsam = NumericSafeActionModel()
    nsam.observe("step", ["ok"], {"fuel": 10.0}, ["ok"], {"fuel": 8.0})
    nsam.observe("step", ["ok"], {"fuel": 4.0}, ["ok"], {"fuel": 2.0})
    assert nsam.is_safe("step", {"ok"}, {"fuel": 6.0})
    assert not nsam.is_safe("step", {"ok"}, {"fuel": 1.0})
    assert nsam.predict("step", {"ok"}, {"fuel": 6.0})[1]["fuel"] == 4.0

    # A11y-Compressor & leaf specificity (never picks <body>!)
    html = "<html><body><div><div><label for='q'>Query</label><input id='q' type='text'/><button id='go'>Search</button></div></div></body></html>"
    comp = compress_a11y_tree(html)
    assert comp["kept_nodes"] < comp["total_nodes"]
    assert ground_ui_action_v2("click 'Search'", html)["id"] == "go"
    assert ground_ui_action_v2("type 'cats' into 'Query'", html)["id"] == "q"

    # Cut-vertex checkpoint rollback
    wf = CheckpointedWorkflowExecutor()
    state = {"x": 10}
    out = wf.execute_step(
        "delete record",
        snapshot_fn=lambda: dict(state),
        restore_fn=lambda s: state.update(s),
        apply_fn=lambda: state.update({"x": -1}),
        invariant_fn=lambda _: state["x"] >= 0,
    )
    assert out["rolled_back"] is True and state["x"] == 10

    # Quantized C11 RGB segmentation never explodes a gradient into 255 1-px objects
    grad = [[(r * 16, c * 16, 0) for c in range(16)] for r in range(16)]
    _, objs = segment_rgb_frame_v2(grad, quant_step=64)
    assert 1 <= len(objs) < 40
    shifted = [row[1:] + [row[0]] for row in grad]
    assert motion_delta_segment(grad, shifted, threshold=10)["changed_pixels"] > 0

    # Zero-oracle OpineActiveWorldModel on small Key-Door-Goal RGB grid
    from canonical.tools.real_dist_gate_v1 import _make_key_door_rgb_env

    reset, step = _make_key_door_rgb_env(seed=11, jitter=4)
    wm = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48)
    f = reset()
    won = False
    for _ in range(90):
        a = wm.choose_action(f)
        nf, rew, done = step(a)
        wm.observe(f, a, nf, reward=rew, done=done)
        f = nf
        if done:
            won = True
            break
    assert won is True
    assert wm.contradiction_count() == 0

    # Boundary-straddling RGB prototype clustering (`50±6`, `240±6` cross fixed multiples of 48)
    wm_p = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48)
    g1 = wm_p._quantize_grid([[(44, 108, 234), (246, 206, 28)]])
    g2 = wm_p._quantize_grid([[(56, 114, 246), (234, 214, 34)]])
    assert g1 == g2 and len(wm_p._color_protos) == 2

    # Incremental Angluin L* equivalence-class splitting on 2-key conjunction door
    import random as _rnd

    krng = _rnd.Random(7)
    walls = {(r, 3) for r in range(5) if r != 2}
    st_k = {}

    def _ren_2k():
        return [[
            tuple(max(0, min(255, ch + krng.randint(-6, 6))) for ch in (
                (50, 110, 240) if (r, c) == st_k["pos"] else
                (110, 110, 110) if (r, c) in walls else
                (210, 50, 50) if (r, c) == (2, 3) else
                (240, 210, 30) if (r, c) == (0, 1) and not st_k["ka"] else
                (50, 210, 210) if (r, c) == (4, 1) and not st_k["kb"] else
                (50, 220, 70) if (r, c) == (2, 6) else (20, 20, 20)
            ))
            for c in range(7)
        ] for r in range(5)]

    wm_2k = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48, enable_lstar=True)
    solved_eps = 0
    for _ in range(3):
        wm_2k.reset_episode()
        st_k.update({"pos": (2, 1), "ka": False, "kb": False})
        fr = _ren_2k()
        for _ in range(100):
            ac = wm_2k.choose_action(fr)
            dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[ac]
            nr, nc = st_k["pos"][0] + dr, st_k["pos"][1] + dc
            if 0 <= nr < 5 and 0 <= nc < 7 and (nr, nc) not in walls and not ((nr, nc) == (2, 3) and not (st_k["ka"] and st_k["kb"])):
                st_k["pos"] = (nr, nc)
                if (nr, nc) == (0, 1):
                    st_k["ka"] = True
                if (nr, nc) == (4, 1):
                    st_k["kb"] = True
            dn = st_k["pos"] == (2, 6)
            nfr = _ren_2k()
            wm_2k.observe(fr, ac, nfr, reward=(1.0 if dn else 0.0), done=dn)
            fr = nfr
            if dn:
                solved_eps += 1
                break
    assert solved_eps == 3 and wm_2k.latent_splits == 2 and wm_2k.contradiction_count() == 0
