"""Honest, Non-Circular, Fast (<15s) Real-Distribution Benchmark Gate.

Evaluates `canonical/runtime/unified_zero_weight_core_v1.py` and its 4 zero-weight
modules strictly against unmodified real repo corpora + locked unseen blind splits
+ controlled ablations, reporting BOTH wins AND honest failures/ceilings.

Raw failure traces are written to `/tmp/brain_real_dist_traces/` (never tracked in git).
"""

from __future__ import annotations

import ast
import difflib
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from canonical.evaluation.meme_protocol_bench_v1 import run_benchmark as run_meme_bench
from canonical.runtime.fast_substrate_v1 import (
    RawTraceLedger,
    SQLiteKnowledgeStore,
    StructureMappingEngine,
    SuffixArrayIndex,
    batch_cvec_hash64,
    get_fast_c_lib,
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
    compile_cli_help_v2,
    compress_a11y_tree,
    diagnose_cli_error_v2,
    ground_ui_action_v2,
    inspect_elf_deps,
    motion_delta_segment,
    segment_rgb_frame_v2,
)
from canonical.runtime.zero_weight_nl_cas_v1 import BroadEnglishDRSParser
from canonical.runtime.zero_weight_swe_v1 import (
    CoWTestZygote,
    GetafixASTMiner,
    ObsEGraph,
    RepoSymbolGraph,
    ast_equivalent,
    ast_equivalent_any,
    repair_historical_project,
    closed_loop_repair_file,
    induce_conditional_guard,
    load_dormant_swe_organ,
    localize_zero_line,
)


def _split_hash(key: str, dev_frac: float = 0.6) -> str:
    h = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) / float(0xFFFFFFFF)
    return "dev" if h < dev_frac else "blind"


def _parse_unified_diff_before_after(diff_text: str) -> Tuple[str, str]:
    before_lines: List[str] = []
    after_lines: List[str] = []
    for ln in diff_text.splitlines():
        if ln.startswith(("+++", "---", "@@", "diff ", "index ")):
            continue
        if ln.startswith("-"):
            before_lines.append(ln[1:])
        elif ln.startswith("+"):
            after_lines.append(ln[1:])
        elif ln.startswith(" "):
            before_lines.append(ln[1:])
            after_lines.append(ln[1:])
    return "\n".join(before_lines), "\n".join(after_lines)


def _eval_gap1_nl_and_math(core: UnifiedZeroWeightCoreV1, ledger: RawTraceLedger) -> Dict[str, Any]:
    t0 = time.perf_counter()

    # 1A. 10 varied complex English clauses (baseline was 1/10)
    varied_clauses = [
        "Alice gave Bob the book and he read it.",
        "The server was restarted by the engineer after it crashed.",
        "If a user lacks admin privileges, the request is rejected.",
        "Although the cache expired, the old value was returned.",
        "Water boils when heated to 100 degrees.",
        "The doctor diagnosed her with anemia because her iron was low.",
        "Cars that use electric motors emit no exhaust.",
        "Neither Alice nor Bob attended the meeting.",
        "The function returned None instead of raising ValueError.",
        "The former outperformed the latter during stress testing.",
    ]
    varied_ok = 0
    for s in varied_clauses:
        p = core.parse_ccg(s)
        good = bool(p) and not any(callable(sem) for _, sem in p) and "<function" not in repr(p)
        if good:
            varied_ok += 1
        else:
            ledger.record({"gate": "nl_varied", "status": "fail", "sentence": s, "parsed": repr(p)})

    # 1B. Unmodified real SWE-Verified issue sentences (baseline was 0/44)
    swe_path = REPO_ROOT / "canonical/corpus/swe_verified_issue_text_20261124_V1.json"
    swe_sents: List[str] = []
    if swe_path.exists():
        raw = json.loads(swe_path.read_text(encoding="utf-8")).get("per_instance", {})
        for iid in sorted(raw):
            title = str(raw[iid].get("title", "")).strip()
            body = str(raw[iid].get("body", "")).strip()
            if title and len(title.split()) >= 4:
                swe_sents.append(title)
            if len(swe_sents) >= 44:
                break
            for ln in body.splitlines():
                ls = ln.strip()
                if len(ls.split()) >= 5 and len(ls) <= 140 and not ls.startswith(("```", "#", "http", ">>>", "...")):
                    swe_sents.append(ls)
                    break
            if len(swe_sents) >= 44:
                break
    swe_parsed = 0
    swe_structured = 0
    for s in swe_sents:
        p = core.parse_ccg(s)
        if p and "<function" not in repr(p):
            swe_parsed += 1
            form = p[0][1]
            if isinstance(form, tuple) and form and form[0] not in ("np_frag", "empty"):
                swe_structured += 1
        else:
            ledger.record({"gate": "nl_swe_issue", "status": "fail", "sentence": s})

    # 1C. 3-valued open-world English reasoning (dev 5 + locked blind 5; baseline was 1/5)
    qa_dev = [
        ("Alice gave Bob the book and he read it.", "Did Bob read the book?", True),
        ("The server was restarted by the engineer after it crashed.", "Who restarted the server?", ["engineer"]),
        ("Although the cache expired, the old value was returned.", "Was the old value returned?", True),
        ("If a user lacks admin, the request is rejected. Eve lacks admin.", "Is the request rejected?", True),
        ("Alice is a doctor. Bob is a pilot.", "Is Charlie a doctor?", None),
    ]
    qa_blind = [
        ("Carol sent Dave the report and he saved it.", "Did Dave save the report?", True),
        ("The patch was approved by the reviewer.", "Who approved the patch?", ["reviewer"]),
        ("Though the timeout occurred, the fallback was rendered.", "Was the fallback rendered?", True),
        ("Neither Frank nor Grace owns a bike.", "Does Frank own a bike?", False),
        ("Water is liquid. Iron is solid.", "Is mercury solid?", None),
    ]
    dev_qa_ok = 0
    for ctx, q, exp in qa_dev:
        got = core.reason_english_3val(ctx, q)
        if got == exp:
            dev_qa_ok += 1
        else:
            ledger.record({"gate": "nl_qa_dev", "ctx": ctx, "q": q, "expected": exp, "got": got})
    blind_qa_ok = 0
    for ctx, q, exp in qa_blind:
        got = core.reason_english_3val(ctx, q)
        if got == exp:
            blind_qa_ok += 1
        else:
            ledger.record({"gate": "nl_qa_blind", "ctx": ctx, "q": q, "expected": exp, "got": got})

    # 1D. MEME structured protocol + Raw-English dependency cascade episode
    meme_struct = run_meme_bench(per_op=6, seed=20261126)
    mem_raw = FirstOrderAGMMemory()
    core.ccg.ingest_paragraph("Every intern on alpha has prod_key. Alice is an intern. Alice is member_of alpha.", mem_raw)
    mem_raw.assert_fact("alice", "member_of", "alpha")
    BroadEnglishDRSParser.deduce_memory(mem_raw)
    before_revoke = core.ccg.answer_question("Does Alice have prod_key?", mem_raw, open_world=True)
    core.ccg.ingest_paragraph("No intern on alpha has prod_key.", mem_raw)
    after_revoke = core.ccg.answer_question("Does Alice have prod_key?", mem_raw, open_world=True)
    absence_q = core.ccg.answer_question("Does Zara have prod_key?", mem_raw, open_world=True)
    meme_raw_ok = int(before_revoke is True) + int(after_revoke is not True) + int(absence_q is None)

    # 1E. Docstring bootstrapping (baseline was 0 rules induced!)
    fresh_core = UnifiedZeroWeightCoreV1()
    boot = fresh_core.bootstrap_from_python_docstrings([REPO_ROOT / "canonical/runtime/unified_zero_weight_core_v1.py"])

    # 1F. Unseen natural & LaTeX Math CAS (10 dev + 8 locked unseen blind; baseline was 1/10)
    math_dev = [
        ("What is the remainder when 7^2026 is divided by 13?", pow(7, 2026, 13)),
        ("Find the sum of all integers from 1 to 100 that are divisible by 3 or 5.", 2418),
        ("How many distinct permutations of the letters of MISSISSIPPI exist?", 34650),
        ("Two dice are rolled; what is the probability their sum is prime given both are odd?", Fraction(1, 9)),
        ("If f(x) = sin(x^2), what is f'(x)?", "2*x*cos(x^2)"),
        ("Compute the integral of x * e^x from 0 to 1.", 1),
        ("A cyclic group of order 12 has how many subgroups?", 6),
        ("A train leaves at 60 km/h and another 2 hours later at 90 km/h; when does the second catch the first after the second leaves?", 4),
        ("Find all real solutions to |2x - 5| = x + 1.", [Fraction(4, 3), 6]),
        (r"Evaluate \frac{3}{4} + \frac{5}{6}", Fraction(19, 12)),
    ]
    math_blind = [
        ("What is the remainder when 5^2027 is divided by 11?", pow(5, 2027, 11)),
        ("Find the sum of all integers from 1 to 1000 that are divisible by 4 or 6.", sum(n for n in range(1, 1001) if n % 4 == 0 or n % 6 == 0)),
        ("How many distinct anagrams of the word BANANA exist?", 60),
        ("Two dice are rolled; what is the probability their sum is at least 10 given both are even?", Fraction(1, 3)),
        ("What is the derivative of cos(3x)?", "-3*sin(3x)"),
        ("Compute the integral of x * e^(2x) from 0 to 1.", round((1.0 * (2.718281828459045 ** 2) + 1.0) / 4.0, 8)),
        ("A cyclic group of order 30 has how many generators?", 8),
        ("Find all real solutions to |3x + 2| = 2x + 7.", [-Fraction(9, 5), 5]),
    ]
    def _math_eq(got: Any, exp: Any) -> bool:
        if got == exp:
            return True
        if isinstance(exp, str) and isinstance(got, str):
            norm_g = re.sub(r"(\d)([A-Za-z(])", r"\1*\2", got.replace(" ", ""))
            norm_e = re.sub(r"(\d)([A-Za-z(])", r"\1*\2", exp.replace(" ", ""))
            if norm_g == norm_e:
                return True
            try:
                from canonical.runtime._zw_symbolic_math import sym_parse, sym_simplify
                return sym_simplify(sym_parse(got)) == sym_simplify(sym_parse(exp))
            except Exception:
                return False
        if isinstance(exp, float) and isinstance(got, (int, float, Fraction)):
            return abs(float(got) - exp) < 1e-6
        return False

    m_dev_ok = 0
    for q, exp in math_dev:
        got = core.solve_math(q)
        if _math_eq(got, exp):
            m_dev_ok += 1
        else:
            ledger.record({"gate": "math_dev", "q": q, "expected": repr(exp), "got": repr(got)})
    m_blind_ok = 0
    for q, exp in math_blind:
        got = core.solve_math(q)
        if _math_eq(got, exp):
            m_blind_ok += 1
        else:
            ledger.record({"gate": "math_blind", "q": q, "expected": repr(exp), "got": repr(got)})

    return {
        "nl_varied_clauses": f"{varied_ok}/{len(varied_clauses)}",
        "nl_swe_real_parsed": f"{swe_parsed}/{len(swe_sents)}",
        "nl_swe_real_structured": f"{swe_structured}/{len(swe_sents)}",
        "nl_qa_3val_dev": f"{dev_qa_ok}/{len(qa_dev)}",
        "nl_qa_3val_blind": f"{blind_qa_ok}/{len(qa_blind)}",
        "meme_structured": f"{meme_struct['results']['dependency_memory']['passed']}/{meme_struct['results']['dependency_memory']['instances']} (vs flat {meme_struct['results']['flat_retrieval']['passed']}/{meme_struct['results']['flat_retrieval']['instances']})",
        "meme_raw_english": f"{meme_raw_ok}/3",
        "docstring_bootstrap": boot,
        "math_natural_dev": f"{m_dev_ok}/{len(math_dev)}",
        "math_natural_blind": f"{m_blind_ok}/{len(math_blind)}",
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def _eval_substrate_and_mdl() -> Dict[str, Any]:
    t0 = time.perf_counter()
    c_lib = get_fast_c_lib()
    # C11 cvec throughput on 5,000 vectors of length 8
    vecs = [[(i * 7 + j) % 997 for j in range(8)] for i in range(5000)]
    th0 = time.perf_counter()
    hashes = batch_cvec_hash64(vecs)
    hash_ms = round((time.perf_counter() - th0) * 1000, 2)

    # SuffixArrayIndex on zero_weight_nl_cas_v1.py
    src = (REPO_ROOT / "canonical/runtime/zero_weight_nl_cas_v1.py").read_text(encoding="utf-8")
    toks = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", src)
    ts0 = time.perf_counter()
    sa = SuffixArrayIndex()
    sa.build(toks)
    sa_build_ms = round((time.perf_counter() - ts0) * 1000, 2)
    sa_cnt = sa.count(["def", "parse_expr"])

    # SQLiteKnowledgeStore FTS5 + SPO multihop
    ks = SQLiteKnowledgeStore(":memory:")
    ks.add_document("doc1", "COGS", "COGS observational e-graph counterexample splitting", "local")
    ks.add_triples([("orca", "is", "whale", "local"), ("whale", "is", "mammal", "local"), ("mammal", "has", "lungs", "local")])
    fts_hits = len(ks.search_docs("counterexample"))
    mh_path = ks.multihop_path("orca", "lungs")
    ks.close()

    # SME cross-domain analogy (solar system -> Rutherford atom)
    solar = [("revolves_around", "planet", "sun"), ("attracts", "sun", "planet"), ("more_massive", "sun", "planet")]
    atom = [("revolves_around", "electron", "nucleus"), ("attracts", "nucleus", "electron"), ("more_massive", "nucleus", "electron")]
    sme_res = StructureMappingEngine.align(solar, atom)

    # Strict two-part MDL check on 20 real functions from zero_weight_swe_v1.py
    tree = ast.parse((REPO_ROOT / "canonical/runtime/zero_weight_swe_v1.py").read_text(encoding="utf-8"))
    f_terms = [python_ast_to_term(n) for n in tree.body if isinstance(n, ast.FunctionDef)][:15]
    _, rep = estitch_compress_corpus(f_terms, max_macros=5)

    return {
        "c11_kernel_loaded": c_lib is not None,
        "cvec_5k_hash_ms": hash_ms,
        "cvec_unique_hashes": len(set(hashes)),
        "suffix_array_tokens": len(toks),
        "suffix_array_build_ms": sa_build_ms,
        "suffix_array_exact_hit": sa_cnt,
        "sqlite_fts_hits": fts_hits,
        "sqlite_multihop_ok": bool(mh_path),
        "sme_mapping_ok": sme_res.get("mapping", {}).get("sun") == "nucleus",
        "estitch_nodes_before": rep.total_nodes_before,
        "estitch_raw_ratio": rep.node_compression_ratio,
        "estitch_m_dict_nodes": rep.dictionary_nodes,
        "estitch_v_spine_count": getattr(rep, "spine_macro_count", len(rep.macros_learned)),
        "estitch_v_dict_nodes": rep.spine_dictionary_nodes,
        "estitch_v_single_use": getattr(rep, "spine_single_use_count", 0),
        "estitch_true_mdl_ratio": rep.true_mdl_compression_ratio,
        "estitch_true_mdl_saved": getattr(rep, "true_mdl_net_saved", max(0, rep.total_nodes_before - rep.true_mdl_nodes_after)),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def _eval_gap2_swe(ledger: RawTraceLedger) -> Dict[str, Any]:
    t0 = time.perf_counter()

    # 2A. Strict 60/40 dev/blind split on unmodified real_fix_pairs_20261119_V1.json (87 pairs)
    rfp_path = REPO_ROOT / "canonical/corpus/real_fix_pairs_20261119_V1.json"
    rfp_tasks = json.loads(rfp_path.read_text(encoding="utf-8")).get("tasks", []) if rfp_path.exists() else []
    dev_pairs: List[Tuple[str, str]] = []
    blind_pairs: List[Tuple[str, str, str]] = []
    for t in rfp_tasks:
        key = f"{t.get('repo','')}:{t.get('sha','')}"
        b, a = str(t.get("before", "")), str(t.get("after", ""))
        if _split_hash(key) == "dev":
            dev_pairs.append((b, a))
        else:
            blind_pairs.append((key, b, a))

    # Also strict 60/40 split on systematic_edit_corpus_v1.jsonl (393 commits)
    sec_path = REPO_ROOT / "canonical/tests/fixtures/systematic_edit_corpus_v1.jsonl"
    sec_dev: List[Tuple[str, str]] = []
    sec_blind: List[Tuple[str, str, str]] = []
    if sec_path.exists():
        for ln in sec_path.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            row = json.loads(ln)
            b, a = _parse_unified_diff_before_after(str(row.get("diff", "")))
            if not b or not a or b == a:
                continue
            key = f"{row.get('repo','')}:{row.get('sha','')}"
            if _split_hash(key) == "dev":
                sec_dev.append((b, a))
            else:
                sec_blind.append((key, b, a))

    miner = GetafixASTMiner()
    fit_rfp = miner.fit(dev_pairs)
    fit_sec = miner.fit(sec_dev)

    # Evaluate STRUCTURAL coverage, EXACT string match, AND formatting-independent AST match
    def _small_hunks(before_s: str, after_s: str) -> Tuple[int, List[int]]:
        bl = before_s.splitlines()
        al = after_s.splitlines()
        sm = difflib.SequenceMatcher(None, bl, al, autojunk=False)
        ch = 0
        hks: List[int] = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            ch += max(i2 - i1, j2 - j1)
            if tag == "insert":
                hks.append(max(1, min(len(bl), i1 + 1)))
            else:
                hks.extend(range(i1 + 1, i2 + 1))
        return ch, sorted(set(hks))

    # Dev-split 1-3L sanity check (reported separately from locked blind!)
    rfp_dev_small_total = 0
    rfp_dev_small_exact = 0
    rfp_dev_small_ast = 0
    for b, a in dev_pairs:
        ch, hks = _small_hunks(b, a)
        if ch <= 3 and len(hks) <= 4 and len(b.splitlines()) <= 2500:
            rfp_dev_small_total += 1
            cands = miner.generate_candidates(b, target_lines=hks, max_candidates=120)
            norm_a = re.sub(r"\s+\n", "\n", a.strip())
            if any(re.sub(r"\s+\n", "\n", cs.strip()) == norm_a for cs, _, _ in cands):
                rfp_dev_small_exact += 1
                rfp_dev_small_ast += 1
            elif ast_equivalent_any([cs for cs, _, _ in cands], a):
                rfp_dev_small_ast += 1

    # LOCKED BLIND split (never inspected or fit!)
    rfp_blind_struct = 0
    rfp_blind_exact = 0
    rfp_blind_ast = 0
    rfp_blind_small_total = 0
    rfp_blind_small_exact = 0
    rfp_blind_small_ast = 0
    for key, b, a in blind_pairs:
        cov = miner.explain_edit_class(b, a)
        if cov["covered"]:
            rfp_blind_struct += 1
        changed_size, hunk_lines = _small_hunks(b, a)
        is_small = changed_size <= 3 and len(hunk_lines) <= 4
        if is_small:
            rfp_blind_small_total += 1
        if len(b.splitlines()) <= 2500:
            cands = miner.generate_candidates(b, target_lines=hunk_lines[:16], max_candidates=120)
            norm_a = re.sub(r"\s+\n", "\n", a.strip())
            matched_str = any(re.sub(r"\s+\n", "\n", cs.strip()) == norm_a for cs, _, _ in cands)
            matched_ast = matched_str or ast_equivalent_any([cs for cs, _, _ in cands], a)
            if matched_str:
                rfp_blind_exact += 1
                if is_small:
                    rfp_blind_small_exact += 1
            if matched_ast:
                rfp_blind_ast += 1
                if is_small:
                    rfp_blind_small_ast += 1
            else:
                ledger.record({"gate": "swe_rfp_blind_exact", "key": key, "changed_lines": changed_size, "is_small": is_small, "struct_cov": cov["covered"]})
        else:
            ledger.record({"gate": "swe_rfp_blind_exact", "key": key, "reason": "file_gt_2500L", "changed_lines": changed_size, "struct_cov": cov["covered"]})

    sec_blind_struct = sum(1 for _, b, a in sec_blind if miner.explain_edit_class(b, a)["covered"])

    # 2A-2. Real upstream executable historical bugs via standalone `repair_historical_project`
    #       (ZERO manual target_lines hints + FULL unmodified upstream test suites in CoW fork!)
    hist_root = REPO_ROOT / "canonical/tests/fixtures/historical_repair_projects_v1"
    hist_cases = ("bits_capacity", "unit_boundary", "chunked_even_zero", "ichunked_zero")
    hist_solved = 0
    hist_upstream_tests_passed = 0
    hist_details: Dict[str, Any] = {}
    for hname in hist_cases:
        hdir = hist_root / hname
        if not (hdir / "before.py").exists():
            continue
        hres = repair_historical_project(hdir, miner=miner, max_candidates=40, timeout_sec=6.0)
        if hres["repaired"]:
            hist_solved += 1
            hist_upstream_tests_passed += int(hres.get("tests_run", 0))
            hist_details[hname] = {
                "status": "repaired",
                "selected_test": hres["selected_test"],
                "tests_run": hres["tests_run"],
                "localization": hres["localization_mode"],
                "rule": hres["rule"],
                "tested": hres["tested"],
                "loc": hres["loc"],
                "ast_eq_after": hres["ast_matches_upstream_after"],
                "elapsed_ms": hres["elapsed_ms"],
            }
        else:
            hist_details[hname] = {"status": hres.get("status", "unsolved"), "tested": hres.get("tested", 0), "loc": hres.get("loc", 0)}
            ledger.record({"gate": "swe_historical", "project": hname, "tested": hres.get("tested", 0), "base_detail": hres.get("base_detail", "")})

    # 2B. Zero-line multi-signal localization (0 traceback frames!) on multi-file repo
    synth_repo = RepoSymbolGraph.from_files({
        "auth/tokens.py": "def verify_jwt_signature(token, secret):\n    '''Validate HMAC signature and expiration claim.'''\n    return bool(token and secret)\n",
        "auth/middleware.py": "from auth.tokens import verify_jwt_signature\ndef authenticate_request(req, secret):\n    return verify_jwt_signature(req.header, secret)\n",
        "cache/lru.py": "class LRUCache:\n    def evict_expired_entries(self, now):\n        '''Drop stale keys past ttl.'''\n        return []\n",
        "db/pool.py": "def acquire_connection(timeout_ms=500):\n    '''Borrow pooled postgres socket.'''\n    return None\n",
        "render/template.py": "class Engine:\n    def render_to_string(self, ctx, autoescape=True):\n        '''Pass autoescape flag down to Context.'''\n        return str(ctx)\n",
        "net/retry.py": "def exponential_backoff(attempt, base_delay=0.1):\n    return base_delay * (2 ** attempt)\n",
    })
    loc_queries = [
        ("JWT HMAC expiration claim check fails for empty token", "auth/tokens.py"),
        ("Stale TTL entries are not dropped in LRUCache", "cache/lru.py"),
        ("Autoescape value should be passed down from Engine to Context", "render/template.py"),
        ("Pooled postgres connection borrow ignores timeout_ms", "db/pool.py"),
        ("Request header authentication delegates incorrectly", "auth/middleware.py"),
        ("Backoff delay grows wrong on retry attempt", "net/retry.py"),
    ]
    loc_top1 = sum(1 for q, gold in loc_queries if localize_zero_line(q, synth_repo, top_k=1)[0]["file"] == gold)
    loc_top3 = sum(1 for q, gold in loc_queries if any(h["file"] == gold for h in localize_zero_line(q, synth_repo, top_k=3)))

    # 2C. Executable closed-loop repair via Getafix + CoWTestZygote
    exec_bugs = [
        (
            "guard_none",
            "def norm_user(name):\n    return name.strip().lower()\n",
            lambda ns: (ns["norm_user"](" Alice ") == "alice" and ns["norm_user"](None) is None, "ok"),
        ),
        (
            "off_by_one",
            "def first_n_sum(n):\n    return sum(range(0, n))\n",
            lambda ns: (ns["first_n_sum"](4) == 10 and ns["first_n_sum"](1) == 1, "ok"),
        ),
        (
            "boundary_cmp",
            "def is_adult(age):\n    return age > 18\n",
            lambda ns: (ns["is_adult"](18) is True and ns["is_adult"](17) is False, "ok"),
        ),
        (
            "bool_default_flip",
            "def safe_parse(flag=False):\n    return flag\n",
            lambda ns: (ns["safe_parse"]() is True and ns["safe_parse"](False) is False, "ok"),
        ),
    ]
    cow_solved = 0
    cow_ms_samples: List[float] = []
    for name, bsrc, tfn in exec_bugs:
        r = closed_loop_repair_file(bsrc, tfn, miner=miner, use_cow=True)
        if r["repaired"]:
            cow_solved += 1
            cow_ms_samples.append(r["elapsed_ms"])
        else:
            ledger.record({"gate": "swe_cow_exec", "bug": name, "tested": r["tested"]})

    # 2D. COGS ObsEGraph + counterexample split + CHOMPY conditional guard induction
    eg = ObsEGraph([({"x": 2}, 4), ({"x": 0}, 0)])
    eg.add("x * 2", 3, lambda e: e["x"] * 2)
    eg.add("x * x", 3, lambda e: e["x"] * e["x"])
    splits = eg.split_on_counterexample({"x": 3}, 9)
    eg_cond = ObsEGraph([({"x": -3}, 0), ({"x": -1}, 0), ({"x": 0}, 0), ({"x": 2}, 4), ({"x": 5}, 10)])
    cond_expr = eg_cond.synthesize_int_expr(["x"], constants=(0, 2), max_depth=2, allow_conditional=True)
    guard_res = induce_conditional_guard([{"x": 1}, {"x": 5}], [{"x": 0}, {"x": -2}])

    # 2E. Verified dormant SWE organs + quarantine check
    dormant_ok = 0
    for mname in (
        "canonical.swe_kernel.concept_library_v1",
        "canonical.swe_kernel.egraph_and_deductive_synthesizer_v1",
        "canonical.swe_kernel.first_principles_mental_cegis_v1",
        "canonical.runtime.wave51_52_sliced_structural_swe_and_stranded_treasury_v1",
    ):
        if load_dormant_swe_organ(mname) is not None:
            dormant_ok += 1
    quarantine_blocked = False
    try:
        load_dormant_swe_organ("canonical.swe_kernel.causal_twin_solvers_v1")
    except ValueError:
        quarantine_blocked = True

    return {
        "rfp_split": f"dev={len(dev_pairs)} / blind={len(blind_pairs)}",
        "sec_split": f"dev={len(sec_dev)} / blind={len(sec_blind)}",
        "mined_unique_templates": len(miner.templates),
        "rfp_blind_structural_coverage": f"{rfp_blind_struct}/{len(blind_pairs)}",
        "rfp_dev_small_1_3L_str_ast": f"str={rfp_dev_small_exact}/{rfp_dev_small_total}, ast={rfp_dev_small_ast}/{rfp_dev_small_total}",
        "rfp_blind_exact_match": f"{rfp_blind_exact}/{len(blind_pairs)}",
        "rfp_blind_ast_match": f"{rfp_blind_ast}/{len(blind_pairs)}",
        "rfp_blind_small_exact_1_3L": f"{rfp_blind_small_exact}/{rfp_blind_small_total}",
        "rfp_blind_small_ast_1_3L": f"{rfp_blind_small_ast}/{rfp_blind_small_total}",
        "sec_blind_structural_coverage": f"{sec_blind_struct}/{len(sec_blind)}",
        "historical_upstream_repaired_zero_line": f"{hist_solved}/{len(hist_cases)}",
        "historical_upstream_tests_passed": hist_upstream_tests_passed,
        "historical_details": hist_details,
        "zero_line_loc_top1": f"{loc_top1}/{len(loc_queries)}",
        "zero_line_loc_top3": f"{loc_top3}/{len(loc_queries)}",
        "cow_fork_exec_repaired": f"{cow_solved}/{len(exec_bugs)}",
        "cow_fork_mean_ms": round(sum(cow_ms_samples) / len(cow_ms_samples), 2) if cow_ms_samples else 0.0,
        "cogs_eclass_splits": splits,
        "chompy_cond_expr": cond_expr,
        "chompy_guard_induced": guard_res[0] if guard_res else None,
        "dormant_organs_loaded": f"{dormant_ok}/4",
        "quarantine_enforced": quarantine_blocked,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def _eval_gap3_cli_devops(core: UnifiedZeroWeightCoreV1, ledger: RawTraceLedger) -> Dict[str, Any]:
    t0 = time.perf_counter()
    stderr_dev = [
        ("./app: error while loading shared libraries: libssl.so.3: cannot open shared object file", "missing_shared_lib"),
        ("/lib/x86_64-linux-gnu/libc.so.6: version `GLIBC_2.38' not found", "glibc_version_mismatch"),
        ("/usr/bin/ld: main.o: undefined reference to `pthread_create'", "undefined_reference"),
        ("main.c:1:10: fatal error: zlib.h: No such file or directory", "missing_c_header"),
        ("Makefile:14: *** missing separator.  Stop.", "make_missing_separator"),
        ("make: *** No rule to make target 'dist/app.o'.  Stop.", "make_no_rule"),
        ("error[E0382]: borrow of moved value: `payload`", "rust_borrow_moved"),
        ("Error: Cannot find module 'express'", "missing_node_module"),
        ("OSError: [Errno 98] Address already in use", "port_in_use"),
        ("CONFLICT (content): Merge conflict in src/app.py", "git_merge_conflict"),
        ('{"reason":"compiler-message","message":{"code":{"code":"E0425"},"message":"cannot find value `x`","spans":[{"file_name":"src/lib.rs","line_start":12}]}}', "rustc_E0425"),
        ('[{"kind":"error","message":"expected ; before return","locations":[{"caret":{"file":"a.c","line":9}}]}]', "gcc_error"),
    ]
    stderr_blind = [
        ('CMake Error: Could not find a package configuration file provided by "OpenSSL".', "cmake_missing_package"),
        ("src/index.ts(4,10): error TS2307: Cannot find module './util'.", "ts_type_error"),
        ("main.go:3:8: missing go.sum entry for module providing package github.com/pkg/errors", "go_missing_package"),
        ("sqlite3.OperationalError: database is locked", "database_locked"),
        ("ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed", "tls_cert_error"),
        ("Process exited with status 137 (Killed)", "oom_killed"),
    ]
    d_dev = 0
    for text, exp in stderr_dev:
        got = diagnose_cli_error_v2(text)["kind"]
        if got == exp:
            d_dev += 1
        else:
            ledger.record({"gate": "cli_dev", "expected": exp, "got": got, "stderr": text[:100]})
    d_blind = 0
    for text, exp in stderr_blind:
        got = diagnose_cli_error_v2(text)["kind"]
        if got == exp:
            d_blind += 1
        else:
            ledger.record({"gate": "cli_blind", "expected": exp, "got": got, "stderr": text[:100]})

    # Real `make --help` contract compilation (baseline had garbage add=['make','directory','date'])
    make_help = ""
    if shutil.which("make"):
        make_help = subprocess.run(["make", "--help"], capture_output=True, text=True, timeout=3).stdout
    make_op = core.futamura.compile_manpage_to_operator(make_help, "make")
    make_clean = not any(bad in make_op["add"] for bad in ("directory", "date")) and len(make_op["flags"]) >= 15

    # Real `ldd` inspection on current python binary
    ldd_res = inspect_elf_deps(sys.executable)

    # NumericSafeActionModel check
    nsam = NumericSafeActionModel()
    nsam.observe("alloc", ["ready"], {"quota": 10.0}, ["ready", "allocated"], {"quota": 7.0})
    nsam.observe("alloc", ["ready"], {"quota": 4.0}, ["ready", "allocated"], {"quota": 1.0})
    nsam_ok = (
        nsam.is_safe("alloc", {"ready"}, {"quota": 6.0})
        and not nsam.is_safe("alloc", {"ready"}, {"quota": 2.0})
        and nsam.predict("alloc", {"ready"}, {"quota": 6.0})[1]["quota"] == 3.0
    )

    return {
        "stderr_dev": f"{d_dev}/{len(stderr_dev)}",
        "stderr_blind": f"{d_blind}/{len(stderr_blind)}",
        "make_help_flags": len(make_op["flags"]),
        "make_help_add": make_op["add"],
        "make_help_no_garbage": make_clean,
        "ldd_resolved_count": len(ldd_res.get("resolved", [])),
        "ldd_missing_count": len(ldd_res.get("missing", [])),
        "numeric_sam_ok": nsam_ok,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def _make_key_door_rgb_env(seed: int = 7, jitter: int = 6):
    """5x7 noisy RGB Key-Door-Goal interactive environment (zero oracle exposed!)."""
    rng = random.Random(seed)
    H, W = 5, 7
    BG = (20, 20, 20)
    WALL = (120, 120, 120)
    AGENT = (40, 120, 245)
    KEY = (240, 210, 30)
    DOOR = (210, 50, 50)
    GOAL = (40, 220, 80)

    walls = {(r, 3) for r in range(H) if r != 2}
    key_pos = (0, 1)
    door_pos = (2, 3)
    goal_pos = (2, 6)
    state = {"pos": (2, 0), "has_key": False, "steps": 0, "done": False}

    def _jit(rgb):
        if jitter == 0:
            return rgb
        return tuple(max(0, min(255, c + rng.randint(-jitter, jitter))) for c in rgb)

    def render():
        f = [[_jit(BG) for _ in range(W)] for _ in range(H)]
        for wr, wc in walls:
            f[wr][wc] = _jit(WALL)
        if not state["has_key"]:
            f[key_pos[0]][key_pos[1]] = _jit(KEY)
        f[door_pos[0]][door_pos[1]] = _jit(DOOR)
        f[goal_pos[0]][goal_pos[1]] = _jit(GOAL)
        ar, ac = state["pos"]
        f[ar][ac] = _jit(AGENT)
        return f

    def step(action: str):
        dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[action]
        r, c = state["pos"]
        nr, nc = r + dr, c + dc
        state["steps"] += 1
        reward = 0.0
        if 0 <= nr < H and 0 <= nc < W and (nr, nc) not in walls:
            if (nr, nc) == door_pos and not state["has_key"]:
                pass  # locked!
            else:
                state["pos"] = (nr, nc)
                if state["pos"] == key_pos:
                    state["has_key"] = True
                if state["pos"] == goal_pos:
                    reward = 1.0
                    state["done"] = True
        return render(), reward, state["done"]

    def reset():
        state.update({"pos": (2, 0), "has_key": False, "steps": 0, "done": False})
        return render()

    return reset, step


def _eval_gap4_gui_and_arc3(core: UnifiedZeroWeightCoreV1, ledger: RawTraceLedger) -> Dict[str, Any]:
    t0 = time.perf_counter()

    # 4A. Unmodified 8 real MiniWoB DOM frames (baseline: 8/8 hit <body>!)
    obs_path = REPO_ROOT / "canonical/tests/fixtures/real_observations_20261116_frames_v1.json"
    miniwob_body_hits = 0
    miniwob_leaf_hits = 0
    miniwob_total = 0
    comp_ratios: List[float] = []
    if obs_path.exists():
        obs = json.loads(obs_path.read_text(encoding="utf-8"))
        for task_name, entry in obs.items():
            utt = str(entry.get("utterance", ""))
            elems = entry.get("observation", {}).get("elements", [])
            if not elems:
                continue
            miniwob_total += 1
            comp = compress_a11y_tree(elems)
            comp_ratios.append(comp["retention_ratio"])
            g = core.futamura.ground_ui_action(utt, elems)
            if g is None or g.get("tag") in ("body", "html"):
                miniwob_body_hits += 1
                ledger.record({"gate": "miniwob", "task": task_name, "utt": utt, "got": g})
            else:
                if g.get("is_leaf") or g.get("strictly_interactive"):
                    miniwob_leaf_hits += 1

    # 4B. Unseen blind HTML DOM & spatial AXTree suite + CheckpointedWorkflowExecutor
    blind_html = """
    <html><body>
      <div id="wrap" class="modal">
        <div class="header"><span>Account Settings</span></div>
        <label for="user_email">Email Address</label>
        <input id="user_email" type="text" placeholder="you@example.com"/>
        <button id="btn_cancel" disabled>Cancel</button>
        <button id="btn_save">Save Changes</button>
        <a id="lnk_docs" href="/docs">Read Documentation</a>
      </div>
    </body></html>
    """
    b1 = ground_ui_action_v2("type 'a@b.com' into 'Email Address'", blind_html)
    b2 = ground_ui_action_v2("click 'Save Changes'", blind_html)
    b3 = ground_ui_action_v2("open 'Read Documentation' link", blind_html)
    spatial_nodes = [
        {"id": "lbl_bill", "tag": "span", "text": "Billing", "box": [10, 100, 60, 20]},
        {"id": "btn_edit_1", "tag": "button", "role": "button", "text": "Edit", "box": [90, 20, 40, 20]},
        {"id": "btn_edit_2", "tag": "button", "role": "button", "text": "Edit", "box": [90, 100, 40, 20]},
    ]
    b4 = ground_ui_action_v2("click Edit button next to Billing", spatial_nodes)
    blind_gui_ok = (
        int(bool(b1 and b1["id"] == "user_email"))
        + int(bool(b2 and b2["id"] == "btn_save"))
        + int(bool(b3 and b3["id"] == "lnk_docs"))
        + int(bool(b4 and b4["id"] == "btn_edit_2"))
    )

    # Cut-vertex rollback check
    wf = CheckpointedWorkflowExecutor()
    box = {"balance": 100}
    r_rb = wf.execute_step(
        "delete and charge account",
        snapshot_fn=lambda: dict(box),
        restore_fn=lambda s: box.update(s),
        apply_fn=lambda: box.update({"balance": -50}),
        invariant_fn=lambda _: box["balance"] >= 0,
    )
    rollback_ok = bool(r_rb["rolled_back"] and r_rb["cut_vertex"] and box["balance"] == 100)

    # 4C. Quantized C11 RGB segmentation on 16x16 gradient + 64x64 noisy scene (baseline: 255 1-px objs!)
    grad16 = [[(r * 16, c * 16, ((r + c) * 8) & 255) for c in range(16)] for r in range(16)]
    g_grid, g_objs = core.futamura.segment_rgb_frame(grad16)
    no_ascii_overflow = all(len(tok) <= 5 and tok.isascii() for row in g_grid for tok in row)

    rng = random.Random(42)
    noisy64 = [[(20 + rng.randint(-5, 5), 20 + rng.randint(-5, 5), 20 + rng.randint(-5, 5)) for _ in range(64)] for _ in range(64)]
    for r in range(10, 22):
        for c in range(10, 22):
            noisy64[r][c] = (230 + rng.randint(-5, 5), 40 + rng.randint(-5, 5), 40 + rng.randint(-5, 5))
    for r in range(40, 52):
        for c in range(38, 54):
            noisy64[r][c] = (40 + rng.randint(-5, 5), 220 + rng.randint(-5, 5), 60 + rng.randint(-5, 5))
    ts0 = time.perf_counter()
    _, n_objs = segment_rgb_frame_v2(noisy64, quant_step=48, min_area=4)
    seg64_ms = round((time.perf_counter() - ts0) * 1000, 2)

    # Motion delta check
    noisy64_b = [list(row) for row in noisy64]
    for r in range(10, 22):
        for c in range(10, 22):
            noisy64_b[r][c] = (20, 20, 20)
            noisy64_b[r][c + 6] = (230, 40, 40)
    md = motion_delta_segment(noisy64, noisy64_b, threshold=30)

    # 4D. Zero-oracle OPINE-World active emulator on noisy RGB Key-Door-Goal + controlled L* ablation
    reset_kd, step_kd = _make_key_door_rgb_env(seed=7, jitter=6)
    wm = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48, enable_lstar=True)
    ep_steps: List[Optional[int]] = []
    for _ep in range(2):
        wm.reset_episode()
        frame = reset_kd()
        solved_step = None
        for st in range(1, 90):
            act = wm.choose_action(frame)
            nframe, rew, done = step_kd(act)
            wm.observe(frame, act, nframe, reward=rew, done=done)
            frame = nframe
            if done:
                solved_step = st
                break
        ep_steps.append(solved_step)

    # Ablation: identical environment & seed with L* latent state splitting DISABLED
    reset_ab, step_ab = _make_key_door_rgb_env(seed=7, jitter=6)
    wm_no_lstar = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48, enable_lstar=False)
    ab_steps: List[Optional[int]] = []
    for _ep in range(2):
        wm_no_lstar.reset_episode()
        frame = reset_ab()
        solved_step = None
        for st in range(1, 90):
            act = wm_no_lstar.choose_action(frame)
            nframe, rew, done = step_ab(act)
            wm_no_lstar.observe(frame, act, nframe, reward=rew, done=done)
            frame = nframe
            if done:
                solved_step = st
                break
        ab_steps.append(solved_step)

    # Ablation diagnostic using boundary-free online RGB prototypes
    lstar_door_contradictions = wm.contradiction_count()
    nolstar_door_contradictions = wm_no_lstar.contradiction_count()

    # 4E. Multi-env OPINE-World L* ablation on 7x9 noisy RGB Key-Door-2-Decoys (jitter=±6 straddling bin edges!)
    def _make_decoy_key_door_rgb(seed: int = 11, jitter: int = 6):
        drng = random.Random(seed)
        H, W = 7, 9
        walls = {(r, 4) for r in range(H) if r != 3}
        door, key, d1, d2, goal = (3, 4), (0, 0), (2, 2), (5, 2), (3, 8)
        st_d: Dict[str, Any] = {}

        def _render():
            out_f = []
            for r in range(H):
                rw = []
                for c in range(W):
                    if (r, c) == st_d["pos"]:
                        base = (50, 110, 240)
                    elif (r, c) in walls:
                        base = (110, 110, 110)
                    elif (r, c) == door:
                        base = (210, 50, 50)
                    elif (r, c) == key and not st_d["has_key"]:
                        base = (240, 210, 30)
                    elif (r, c) == d1 and not st_d["d1"]:
                        base = (190, 60, 220)
                    elif (r, c) == d2 and not st_d["d2"]:
                        base = (50, 210, 210)
                    elif (r, c) == goal:
                        base = (50, 220, 70)
                    else:
                        base = (20, 20, 20)
                    rw.append(tuple(max(0, min(255, ch + drng.randint(-jitter, jitter))) for ch in base))
                out_f.append(rw)
            return out_f

        def _reset():
            st_d.update({"pos": (3, 2), "has_key": False, "d1": False, "d2": False})
            return _render()

        def _step(act: str):
            dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[act]
            nr, nc = st_d["pos"][0] + dr, st_d["pos"][1] + dc
            if not (0 <= nr < H and 0 <= nc < W) or (nr, nc) in walls:
                return _render(), 0.0, False
            if (nr, nc) == door and not st_d["has_key"]:
                return _render(), 0.0, False
            st_d["pos"] = (nr, nc)
            if (nr, nc) == key:
                st_d["has_key"] = True
            if (nr, nc) == d1:
                st_d["d1"] = True
            if (nr, nc) == d2:
                st_d["d2"] = True
            if (nr, nc) == goal:
                return _render(), 1.0, True
            return _render(), 0.0, False

        return _reset, _step

    def _run_decoy(enable_ls: bool, seed: int = 11) -> Tuple[List[Optional[int]], int, int, int]:
        rst, stp = _make_decoy_key_door_rgb(seed=seed, jitter=6)
        m_w = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48, enable_lstar=enable_ls)
        ep_out: List[Optional[int]] = []
        for _ in range(3):
            m_w.reset_episode()
            fr = rst()
            sol = None
            for s_i in range(1, 140):
                ac = m_w.choose_action(fr)
                nfr, rw, dn = stp(ac)
                m_w.observe(fr, ac, nfr, reward=rw, done=dn)
                fr = nfr
                if dn:
                    sol = s_i
                    break
            ep_out.append(sol)
        return ep_out, m_w.latent_splits, m_w.contradiction_count(), len(m_w._color_protos)

    dec_on_all = [_run_decoy(True, sd) for sd in (11, 17, 23, 31, 42)]
    dec_off_all = [_run_decoy(False, sd) for sd in (11, 17, 23, 31, 42)]
    dec_on_eps, dec_on_splits, dec_on_contrad, dec_protos = dec_on_all[0]
    dec_off_eps, _, dec_off_contrad, _ = dec_off_all[0]
    dec_on_ep3_solved = sum(1 for eps, _, _, _ in dec_on_all if eps[2] is not None)
    dec_off_ep3_solved = sum(1 for eps, _, _, _ in dec_off_all if eps[2] is not None)

    # 4F. Incremental 2-Key Conjunction Door (BOTH yellow key_A AND cyan key_B required, jitter=±6, zero oracle!)
    def _run_two_key(enable_ls: bool, seed: int = 7) -> Tuple[List[Optional[int]], int, int]:
        krng = random.Random(seed)
        H, W = 5, 7
        walls = {(r, 3) for r in range(H) if r != 2}
        door, ka, kb, goal = (2, 3), (0, 1), (4, 1), (2, 6)
        st_k: Dict[str, Any] = {}

        def _ren():
            return [[
                tuple(max(0, min(255, ch + krng.randint(-6, 6))) for ch in (
                    (50, 110, 240) if (r, c) == st_k["pos"] else
                    (110, 110, 110) if (r, c) in walls else
                    (210, 50, 50) if (r, c) == door else
                    (240, 210, 30) if (r, c) == ka and not st_k["ka"] else
                    (50, 210, 210) if (r, c) == kb and not st_k["kb"] else
                    (50, 220, 70) if (r, c) == goal else (20, 20, 20)
                ))
                for c in range(W)
            ] for r in range(H)]

        m_k = OpineActiveWorldModel(["up", "down", "left", "right"], quant_step=48, enable_lstar=enable_ls)
        out_eps: List[Optional[int]] = []
        for _ in range(3):
            m_k.reset_episode()
            st_k.update({"pos": (2, 1), "ka": False, "kb": False})
            fr = _ren()
            sol = None
            for s_i in range(1, 140):
                ac = m_k.choose_action(fr)
                dr, dc = {"up": (-1, 0), "down": (1, 0), "left": (0, -1), "right": (0, 1)}[ac]
                nr, nc = st_k["pos"][0] + dr, st_k["pos"][1] + dc
                if 0 <= nr < H and 0 <= nc < W and (nr, nc) not in walls and not ((nr, nc) == door and not (st_k["ka"] and st_k["kb"])):
                    st_k["pos"] = (nr, nc)
                    if (nr, nc) == ka:
                        st_k["ka"] = True
                    if (nr, nc) == kb:
                        st_k["kb"] = True
                dn = st_k["pos"] == goal
                nfr = _ren()
                m_k.observe(fr, ac, nfr, reward=(1.0 if dn else 0.0), done=dn)
                fr = nfr
                if dn:
                    sol = s_i
                    break
            out_eps.append(sol)
        return out_eps, m_k.latent_splits, m_k.contradiction_count()

    tk_on_eps, tk_on_splits, tk_on_contrad = _run_two_key(True)
    tk_off_eps, _, tk_off_contrad = _run_two_key(False)

    return {
        "miniwob_frames": miniwob_total,
        "miniwob_body_bugs": miniwob_body_hits,
        "miniwob_leaf_grounded": f"{miniwob_leaf_hits}/{miniwob_total}",
        "a11y_mean_retention": round(sum(comp_ratios) / len(comp_ratios), 3) if comp_ratios else 1.0,
        "blind_gui_grounded": f"{blind_gui_ok}/4",
        "cut_vertex_rollback_ok": rollback_ok,
        "grad16_objs": len(g_objs),
        "grad16_ascii_safe": no_ascii_overflow,
        "noisy64_objs_found": len(n_objs),
        "noisy64_seg_ms": seg64_ms,
        "motion_delta_pixels": md["changed_pixels"],
        "arc3_key_door_ep1_steps": ep_steps[0],
        "arc3_key_door_ep2_steps": ep_steps[1],
        "arc3_lstar_latent_splits": wm.latent_splits,
        "arc3_lstar_door_contradictions": lstar_door_contradictions,
        "arc3_no_lstar_door_contradictions": nolstar_door_contradictions,
        "arc3_ablation_no_lstar_ep1_ep2": ab_steps,
        "arc3_decoy_7x9_opt_steps": 16,
        "arc3_decoy_7x9_lstar_on_ep1_3": dec_on_eps,
        "arc3_decoy_7x9_lstar_off_ep1_3": dec_off_eps,
        "arc3_decoy_7x9_5seed_ep3_solved_on_vs_off": f"{dec_on_ep3_solved}/5 vs {dec_off_ep3_solved}/5",
        "arc3_decoy_7x9_lstar_splits": dec_on_splits,
        "arc3_decoy_7x9_contrad_on_vs_off": [dec_on_contrad, dec_off_contrad],
        "arc3_decoy_7x9_rgb_protos": dec_protos,
        "arc3_two_key_lstar_on_ep1_3": tk_on_eps,
        "arc3_two_key_lstar_off_ep1_3": tk_off_eps,
        "arc3_two_key_lstar_splits": tk_on_splits,
        "arc3_two_key_contrad_on_vs_off": [tk_on_contrad, tk_off_contrad],
        "arc3_oracle_used": False,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 2),
    }


def run_all(*, no_cache: bool = False) -> Dict[str, Any]:
    t_total = time.perf_counter()
    if no_cache:
        for _cf in (Path("/tmp/brain_openviking_l0l1l2.sqlite"), Path("/tmp/etcc_sha256_cache.json")):
            if _cf.exists():
                try:
                    _cf.unlink()
                except OSError:
                    pass
    trace_dir = Path("/tmp/brain_real_dist_traces")
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace_file = trace_dir / f"trace_{int(time.time())}.jsonl"
    ledger = RawTraceLedger(trace_file)
    core = UnifiedZeroWeightCoreV1()

    report = {
        "schema": "real_dist_gate_v1",
        "neural_weights": 0,
        "cache_bypassed": bool(no_cache),
        "trace_file": str(trace_file),
        "substrate_and_mdl": _eval_substrate_and_mdl(),
        "gap1_nl_and_math": _eval_gap1_nl_and_math(core, ledger),
        "gap2_swe": _eval_gap2_swe(ledger),
        "gap3_cli_devops": _eval_gap3_cli_devops(core, ledger),
        "gap4_gui_and_arc3": _eval_gap4_gui_and_arc3(core, ledger),
    }
    report["total_elapsed_ms"] = round((time.perf_counter() - t_total) * 1000, 2)
    try:
        from canonical.tools.soundness_ledger_v1 import emit_verdict_axioms, summarize_soundness_ledger

        _mpath = REPO_ROOT / "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json"
        _mdig = hashlib.sha256(_mpath.read_bytes()).hexdigest() if _mpath.is_file() else None
        _ax_path = emit_verdict_axioms(
            "real_dist_gate_v1",
            trace_dir,
            repo_root=REPO_ROOT,
            cache_bypassed=no_cache,
            model_digest=_mdig,
            extra={"trace_file": str(trace_file), "total_elapsed_ms": report["total_elapsed_ms"]},
        )
        report["verdict_axioms_path"] = str(_ax_path)
        report["soundness_ledger"] = summarize_soundness_ledger()
    except Exception:
        pass
    return report


if __name__ == "__main__":
    import argparse as _ap

    _p = _ap.ArgumentParser()
    _p.add_argument("--no-cache", action="store_true", help="Bypass warm caches for clean-cache verdict of record")
    _args = _p.parse_args()
    print(json.dumps(run_all(no_cache=bool(_args.no_cache)), indent=2, default=str))
