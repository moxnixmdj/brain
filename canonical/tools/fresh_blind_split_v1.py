#!/usr/bin/env python3
"""Fresh Blind Split v1 — non-circular capability gate (2026-12-02).

Measures the ONE unified runtime (`canonical.swe_kernel.unified_fast_spine_v1
.UnifiedFastSpine.repair_function_fast`) under the honest gate

    P_real(pass) = P(x in G) * P(found | x in G, T_max) * P(sound | found)

on two sets:

  * SET A — reconstructed Phase 11+ probes (9 named families from the prior
    session's out-of-family failure list; the 10th probe is unrecoverable from
    this checkout and is marked ABSENT, never guessed).
  * SET B — a brand-new unseen 10-task blind split from families that appear in
    NO template/test/curriculum in this repository (verified by grep on
    2026-12-02: rle_encode, merge_intervals, doomsday, topo_order, int_to_roman,
    josephus, spiral_order, word_break, round_half_even, glob_match -> 0 hits).

Non-circularity rules enforced here:
  1. Solver sees ONLY the spec docstring + visible cases. Hidden audits are
    generated from reference oracles the solver never sees, with a distinct seed.
  2. `found`  = candidate passes every visible case within T_max.
  3. `sound`  = that candidate also passes every hidden audit (incl. property
    checkers for multi-answer tasks).
  4. `in_G`   = a solver-side ensemble (same runtime, 5x budget) can find a
    sound solution. If not, the task counts as a coverage miss (never assumed 1).

Usage:
    python3 canonical/tools/fresh_blind_split_v1.py [--tmax 8.0] [--out RECEIPT.json]
"""

from __future__ import annotations

import argparse
import ast
import json
import math
import os
import pathlib
import random
import re
import signal
import subprocess
import sys
import time
from typing import Any, Callable

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

SEED_HIDDEN = 20261202
SEED_VISIBLE = 7771


# --------------------------------------------------------------------------------------
# Reference oracles (HIDDEN from the solver; used only for audit generation & replay)
# --------------------------------------------------------------------------------------

def _oracle_rle_encode(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and s[j] == s[i]:
            j += 1
        out.append(s[i] + str(j - i))
        i = j
    return "".join(out)


def _oracle_merge_intervals(xs: list[list[int]]) -> list[list[int]]:
    ys = sorted([list(v) for v in xs])
    out: list[list[int]] = []
    for a, b in ys:
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _oracle_day_of_week(y: int, m: int, d: int) -> str:
    import datetime

    return datetime.date(y, m, d).strftime("%A")


def _oracle_topo_order(n: int, edges: list[tuple[int, int]]) -> list[int]:
    import heapq

    succ = {i: [] for i in range(n)}
    indeg = [0] * n
    for u, v in edges:
        succ[u].append(v)
        indeg[v] += 1
    heap = [i for i in range(n) if indeg[i] == 0]
    heapq.heapify(heap)
    out: list[int] = []
    while heap:
        u = heapq.heappop(heap)
        out.append(u)
        for v in sorted(succ[u]):
            indeg[v] -= 1
            if indeg[v] == 0:
                heapq.heappush(heap, v)
    return out


def _oracle_int_to_roman(n: int) -> str:
    vals = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
        (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    out = []
    for v, sym in vals:
        while n >= v:
            out.append(sym)
            n -= v
    return "".join(out)


def _oracle_josephus(n: int, k: int) -> int:
    # 1-indexed Josephus; O(n) recurrence.
    r = 0
    for i in range(2, n + 1):
        r = (r + k) % i
    return r + 1


def _oracle_spiral_order(mat: list[list[int]]) -> list[int]:
    if not mat or not mat[0]:
        return []
    out: list[int] = []
    r0, r1, c0, c1 = 0, len(mat) - 1, 0, len(mat[0]) - 1
    while r0 <= r1 and c0 <= c1:
        for c in range(c0, c1 + 1):
            out.append(mat[r0][c])
        r0 += 1
        for r in range(r0, r1 + 1):
            out.append(mat[r][c1])
        c1 -= 1
        if r0 <= r1:
            for c in range(c1, c0 - 1, -1):
                out.append(mat[r1][c])
            r1 -= 1
        if c0 <= c1:
            for r in range(r1, r0 - 1, -1):
                out.append(mat[r][c0])
            c0 += 1
    return out


def _oracle_word_break(s: str, words: list[str]) -> str | None:
    # Greedy longest-match at each position; None if a position cannot match.
    i, parts = 0, []
    while i < len(s):
        best = ""
        for w in words:
            if s.startswith(w, i) and len(w) > len(best):
                best = w
        if not best:
            return None
        parts.append(best)
        i += len(best)
    return " ".join(parts)


def _oracle_round_half_even(x: float, nd: int) -> float:
    import decimal

    d = decimal.Decimal(repr(x)) if isinstance(x, float) else decimal.Decimal(x)
    q = decimal.Decimal(1).scaleb(-nd)
    return float(d.quantize(q, rounding=decimal.ROUND_HALF_EVEN))


def _oracle_glob_match(pattern: str, s: str) -> bool:
    # Full-string match; '*' = any (possibly empty) sequence; '?' = exactly one char;
    # every other char is literal.
    dp = [[False] * (len(s) + 1) for _ in range(len(pattern) + 1)]
    dp[0][0] = True
    for i in range(1, len(pattern) + 1):
        if pattern[i - 1] == "*":
            dp[i][0] = dp[i - 1][0]
    for i in range(1, len(pattern) + 1):
        for j in range(1, len(s) + 1):
            c = pattern[i - 1]
            if c == "*":
                dp[i][j] = dp[i - 1][j] or dp[i][j - 1]
            elif c == "?" or c == s[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
    return dp[len(pattern)][len(s)]


def _oracle_solve_crt(remainders: list[int], moduli: list[int]) -> int:
    # Pairwise-coprime moduli guaranteed by generator.
    M = 1
    for m in moduli:
        M *= m
    x = 0
    for r, m in zip(remainders, moduli):
        Mi = M // m
        inv = pow(Mi, -1, m)
        x += r * Mi * inv
    return x % M


class _OracleMinStack:
    def __init__(self) -> None:
        self._a: list[int] = []

    def push(self, x: int) -> None:
        self._a.append(x)

    def pop(self) -> int:
        return self._a.pop()

    def top(self) -> int:
        return self._a[-1]

    def get_min(self) -> int:
        return min(self._a)


def _oracle_edit_distance(a: str, b: str) -> int:
    n, m = len(a), len(b)
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, m + 1):
            cur = dp[j]
            dp[j] = min(prev + (a[i - 1] != b[j - 1]), dp[j] + 1, dp[j - 1] + 1)
            prev = cur
    return dp[m]


def _oracle_group_by(items: list[Any], keys: list[Any]) -> dict[Any, list[Any]]:
    out: dict[Any, list[Any]] = {}
    for it, k in zip(items, keys):
        out.setdefault(k, []).append(it)
    return out


def _oracle_shortest_path(adj: dict[int, list[int]], src: int, dst: int) -> list[int]:
    import heapq

    if src == dst:
        return [src]
    dist = {src: 0}
    par: dict[int, int] = {}
    heap = [(0, [src], src)]  # (hops, path, node) -> lexicographically smallest path on ties
    seen = set()
    while heap:
        d, path, u = heapq.heappop(heap)
        if u in seen:
            continue
        seen.add(u)
        if u == dst:
            return path
        for v in sorted(adj.get(u, [])):
            if v not in dist or dist[v] > d + 1:
                dist[v] = d + 1
                par[v] = u
                heapq.heappush(heap, (d + 1, path + [v], v))
    return []


def _oracle_sokoban_solve(grid: list[str], player: tuple[int, int],
                          boxes: list[tuple[int, int]], targets: list[tuple[int, int]]) -> str | None:
    from collections import deque

    R, C = len(grid), len(grid[0])
    walls = {(r, c) for r in range(R) for c in range(C) if grid[r][c] == "#"}
    tset = set(targets)

    def push_ok(pr: int, pc: int, br: int, bc: int, d: tuple[int, int]) -> bool:
        nr, nc = br + d[0], bc + d[1]
        if (nr, nc) in walls or (nr, nc) in boxes_set:
            return False
        return True

    start = (player, tuple(sorted(boxes)))
    q = deque([(start, "")])
    seen = {start}
    while q:
        ((pr, pc), bxs), path = q.popleft()
        boxes_set = set(bxs)
        if tset <= boxes_set:
            return path
        if len(path) > 12:
            continue
        for ch, d in (("U", (-1, 0)), ("D", (1, 0)), ("L", (0, -1)), ("R", (0, 1))):
            nr, nc = pr + d[0], pc + d[1]
            if (nr, nc) in walls:
                continue
            if (nr, nc) in boxes_set:
                if not push_ok(pr, pc, nr, nc, d):
                    continue
                nb = set(boxes_set)
                nb.remove((nr, nc))
                nb.add((nr + d[0], nc + d[1]))
                st = ((nr, nc), tuple(sorted(nb)))
            else:
                st = ((nr, nc), bxs)
            if st not in seen:
                seen.add(st)
                q.append((st, path + ch))
    return None


def _oracle_select_node(nodes: list[dict[str, str]], instruction: str) -> int | None:
    # Grammar (see stub docstring): ["the"] [ordinal] [tag|role] ["labeled"|"called"] [text] | "the node with id <id>".
    toks = instruction.strip().lower().split()
    ordinal = None
    words = {"first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}
    for i, t in enumerate(toks):
        if t in words:
            ordinal = words[t]
            toks = toks[:i] + toks[i + 1:]
            break
    tag = None
    for t in ("button", "link", "input", "textbox", "checkbox", "menuitem"):
        if t in toks:
            tag = {"textbox": "input", "menuitem": "menuitem"}.get(t, t)
            toks.remove(t)
            break
    label = None
    m = re.search(r"\b(?:labeled|called|named)\s+(.+?)\s*$", " ".join(toks))
    if m:
        label = m.group(1).strip().strip('"')
    m = re.search(r"\bid\s+(\S+)\s*$", instruction, re.I)
    idq = m.group(1) if m else None

    cands: list[int] = []
    for i, nd in enumerate(nodes):
        if idq is not None and str(nd.get("id", "")).lower() != idq.lower():
            continue
        if tag is not None and str(nd.get("tag", "")).lower() != tag:
            continue
        if label is not None:
            role_l = str(nd.get("label", "")).lower()
            if role_l != label.lower() and label.lower() not in role_l:
                continue
        cands.append(i)
    if idq is not None and not cands:
        return None
    if not cands:
        return None
    if ordinal is not None:
        return cands[ordinal - 1] if ordinal <= len(cands) else None
    return cands[0] if len(cands) == 1 else None


def _oracle_pipeline_top2(lines: list[str], pattern: str) -> list[tuple[int, str]]:
    # Step 1: keep lines containing pattern (substring, case-sensitive);
    # Step 2: split on whitespace; Step 3: count words;
    # Step 4: return the top-2 (count desc, word asc).
    from collections import Counter

    kept = [ln for ln in lines if pattern in ln]
    cnt: Counter[str] = Counter()
    for ln in kept:
        for w in ln.split():
            cnt[w] += 1
    return sorted(((c, w) for w, c in cnt.items()), key=lambda kv: (-kv[0], kv[1]))[:2]


def _oracle_infer(kb: dict[str, Any]) -> list[str]:
    # Universal Horn rules over constants appearing in facts. Single variable 'X' style.
    facts = set(kb.get("facts") or [])
    rules = [(str(a), str(b)) for a, b in (kb.get("rules") or [])]
    consts = set()
    for f in facts:
        for m in re.finditer(r"\(([^)]*)\)", f):
            for c in m.group(1).split(","):
                c = c.strip()
                if c:
                    consts.add(c)
    changed = True
    while changed:
        changed = False
        for prem, cons in rules:
            m = re.match(r"(\w+)\((\w+)\)$", prem)
            if not m:
                continue
            pred, var = m.group(1), m.group(2)
            mc = re.match(r"(\w+)\((\w+)\)$", cons)
            if not mc:
                continue
            pred2, var2 = mc.group(1), mc.group(2)
            for c in sorted(consts):
                inst_prem = f"{pred}({c})"
                inst_cons = f"{pred2}({c})"
                if inst_prem in facts and inst_cons not in facts:
                    facts.add(inst_cons)
                    consts.add(c)
                    changed = True
    return sorted(facts)


# --------------------------------------------------------------------------------------
# Property checkers for multi-answer tasks
# --------------------------------------------------------------------------------------

def _check_valid_topo(order: Any, n: int, edges: list[tuple[int, int]]) -> bool:
    if not isinstance(order, list) or sorted(order) != list(range(n)):
        return False
    pos = {v: i for i, v in enumerate(order)}
    return all(pos[u] < pos[v] for u, v in edges)


def _check_sokoban(path: Any, grid: list[str], player: tuple[int, int],
                   boxes: list[tuple[int, int]], targets: list[tuple[int, int]]) -> bool:
    if not isinstance(path, str):
        return False
    R, C = len(grid), len(grid[0])
    walls = {(r, c) for r in range(R) for c in range(C) if grid[r][c] == "#"}
    pr, pc = player
    bxs = set(boxes)
    for ch in path:
        d = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}.get(ch)
        if d is None:
            return False
        nr, nc = pr + d[0], pc + d[1]
        if (nr, nc) in walls:
            return False
        if (nr, nc) in bxs:
            br, bc = nr + d[0], nc + d[1]
            if (br, bc) in walls or (br, bc) in bxs:
                return False
            bxs.remove((nr, nc))
            bxs.add((br, bc))
        pr, pc = nr, nc
    return set(targets) <= bxs


# --------------------------------------------------------------------------------------
# Task construction
# --------------------------------------------------------------------------------------

def _mk_case(call: str, expected: Any = None, *, kind: str = "eq", args: Any = None) -> dict[str, Any]:
    return {"call": call, "expected": expected, "kind": kind, "args": args}


def _eq_cases(fn_name: str, samples: list[tuple[str, Any]]) -> list[dict[str, Any]]:
    return [_mk_case(f"{fn_name}({spec})", exp) for spec, exp in samples]


class _Timeout(Exception):
    pass


def _call_with_timeout(fn: Callable[[], Any], seconds: float) -> Any:
    def _h(signum, frame):  # noqa: ANN001
        raise _Timeout()

    old = signal.signal(signal.SIGALRM, _h)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        return fn()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)


_EVAL_RUNNER = r'''
import json, sys, signal
src = sys.stdin.read()
data = json.loads(sys.argv[1])
class _T(Exception): pass
def _h(s, f): raise _T()
signal.signal(signal.SIGALRM, _h)
signal.setitimer(signal.ITIMER_REAL, data.get("timeout_s", 10.0))
ns = {}
out = []
try:
    exec(compile(src, "<cand>", "exec"), ns, ns)
except BaseException as e:
    print(json.dumps({"exec_error": repr(e)[:300], "results": []}))
    sys.exit(0)
signal.setitimer(signal.ITIMER_REAL, data.get("timeout_s", 10.0))
for case in data["cases"]:
    rec = {"call": case["call"]}
    try:
        val = eval(case["call"], ns, ns)
        rec["value"] = repr(val)
        rec["py"] = val if isinstance(val, (int, float, str, bool, list, tuple, dict, type(None))) else None
        rec["is_py"] = rec["py"] is not None or val is None
    except BaseException as e:
        rec["error"] = repr(e)[:200]
        rec["value"] = None
        rec["is_py"] = False
    out.append(rec)
print(json.dumps({"results": out, "exec_error": None}))
'''


def run_cases_subprocess(source: str, cases: list[dict[str, Any]], timeout_s: float = 12.0) -> list[dict[str, Any]]:
    """Evaluate call expressions against candidate source in a killed-clean subprocess."""
    payload = json.dumps({"cases": [{"call": c["call"]} for c in cases], "timeout_s": timeout_s})
    try:
        cp = subprocess.run(
            [sys.executable, "-c", _EVAL_RUNNER, payload],
            input=source, capture_output=True, text=True, timeout=timeout_s + 6,
        )
        data = json.loads(cp.stdout.strip().splitlines()[-1]) if cp.stdout.strip() else {"results": [], "exec_error": "no output"}
    except Exception as e:  # noqa: BLE001
        return [{"call": c["call"], "value": None, "error": f"runner:{e!r}", "is_py": False} for c in cases]
    recs = data.get("results") or []
    if data.get("exec_error"):
        return [{"call": c["call"], "value": None, "error": data["exec_error"], "is_py": False} for c in cases]
    return recs


def _canon(v: Any) -> Any:
    """Canonicalize values across JSON round-trips (tuples become lists)."""
    try:
        return json.loads(json.dumps(v))
    except Exception:  # noqa: BLE001
        return v


def grade_cases(source: str, cases: list[dict[str, Any]], timeout_s: float = 12.0) -> tuple[bool, list[str]]:
    """Return (all_passed, failure_explanations)."""
    recs = run_cases_subprocess(source, cases, timeout_s=timeout_s)
    by_call = {r.get("call"): r for r in recs}
    failures: list[str] = []
    for case in cases:
        r = by_call.get(case["call"])
        if r is None or r.get("error"):
            failures.append(f"{case['call']}: ERROR {r.get('error') if r else 'missing'}")
            continue
        if case["kind"] == "eq":
            got = r.get("py")
            if not r.get("is_py") or _canon(got) != _canon(case["expected"]):
                failures.append(f"{case['call']}: got {r.get('value')!r} want {case['expected']!r}")
        elif case["kind"] == "valid_topo":
            try:
                got_obj = ast.literal_eval(r.get("value")) if not r.get("is_py") else r.get("py")
            except Exception:  # noqa: BLE001
                got_obj = None
            args = case["args"]
            if not _check_valid_topo(got_obj, args["n"], [tuple(e) for e in args["edges"]]):
                failures.append(f"{case['call']}: not a valid topo order ({r.get('value')!r})")
        elif case["kind"] == "sokoban":
            try:
                got_obj = ast.literal_eval(r.get("value")) if not r.get("is_py") else r.get("py")
            except Exception:  # noqa: BLE001
                got_obj = None
            a = case["args"]
            if not _check_sokoban(got_obj, a["grid"], tuple(a["player"]),
                                 [tuple(b) for b in a["boxes"]], [tuple(t) for t in a["targets"]]):
                failures.append(f"{case['call']}: moves do not solve ({r.get('value')!r})")
    return (not failures), failures


# --------------------------------------------------------------------------------------
# The two sets
# --------------------------------------------------------------------------------------

def build_set_b() -> list[dict[str, Any]]:
    rng_v = random.Random(SEED_VISIBLE)
    rng_h = random.Random(SEED_HIDDEN)
    tasks: list[dict[str, Any]] = []

    # B1 rle_encode
    vis_cases = _eq_cases("rle_encode", [("''", ""), ("'a'", "a1"), ("'aaabbcaaa'", "a3b2c1a3")])
    hid_samples = []
    for _ in range(15):
        n = rng_h.randint(0, 40)
        s = "".join(rng_h.choice("abcde") for _ in range(n))
        hid_samples.append((repr(s), _oracle_rle_encode(s)))
    tasks.append({
        "tid": "B1", "family": "rle_encode", "mode": "synthesis", "entry": "rle_encode",
        "spec": "def rle_encode(s: str) -> str — run-length encode: replace each maximal run "
                "of the same character c repeated k>=1 times by c followed by the decimal k. "
                "Empty string maps to empty string. Example: 'aaabbcaaa' -> 'a3b2c1a3'.",
        "sig": "def rle_encode(s: str) -> str:",
        "visible": vis_cases,
        "hidden": _eq_cases("rle_encode", hid_samples),
    })

    # B2 merge_intervals
    vis_cases = _eq_cases("merge_intervals", [
        ("[[1,3],[2,6],[8,10]]", [[1, 6], [8, 10]]),
        ("[[1,4],[4,5]]", [[1, 5]]),
        ("[]", []),
    ])
    hid_samples = []
    for _ in range(15):
        k = rng_h.randint(0, 8)
        xs = []
        for _ in range(k):
            a = rng_h.randint(-20, 20)
            xs.append([a, a + rng_h.randint(0, 6)])
        hid_samples.append((repr(xs), _oracle_merge_intervals(xs)))
    tasks.append({
        "tid": "B2", "family": "merge_intervals", "mode": "synthesis", "entry": "merge_intervals",
        "spec": "def merge_intervals(xs: list[list[int]]) -> list[list[int]] — merge all "
                "overlapping/closed-adjacent integer intervals and return them sorted by start. "
                "Empty input -> empty list.",
        "sig": "def merge_intervals(xs: list[list[int]]) -> list[list[int]]:",
        "visible": vis_cases,
        "hidden": _eq_cases("merge_intervals", hid_samples),
    })

    # B3 day_of_week (Doomsday family)
    vis_cases = _eq_cases("day_of_week", [
        ("(2026, 12, 2)", "Wednesday"),
        ("(2000, 1, 1)", "Saturday"),
        ("(1900, 3, 1)", "Thursday"),
    ])
    hid_samples = []
    for _ in range(15):
        y = rng_h.randint(1900, 2100)
        m = rng_h.randint(1, 12)
        import datetime

        d = rng_h.randint(1, 28)
        hid_samples.append((f"({y}, {m}, {d})", _oracle_day_of_week(y, m, d)))
    tasks.append({
        "tid": "B3", "family": "doomsday", "mode": "synthesis", "entry": "day_of_week",
        "spec": "def day_of_week(y: int, m: int, d: int) -> str — Gregorian calendar day of "
                "week as a full English name ('Monday'...'Sunday'). Dates 1900-2100, valid days.",
        "sig": "def day_of_week(y: int, m: int, d: int) -> str:",
        "visible": vis_cases,
        "hidden": _eq_cases("day_of_week", hid_samples),
    })

    # B4 topo_order (multi-answer -> property checker)
    vis_cases = [
        _mk_case("topo_order(4, [(0,1),(0,2),(1,3),(2,3)])", None, kind="valid_topo",
                 args={"n": 4, "edges": [[0, 1], [0, 2], [1, 3], [2, 3]]}),
        _mk_case("topo_order(3, [(0,1),(1,2)])", None, kind="valid_topo",
                 args={"n": 3, "edges": [[0, 1], [1, 2]]}),
        _mk_case("topo_order(1, [])", None, kind="valid_topo", args={"n": 1, "edges": []}),
    ]
    hid_cases = []
    for _ in range(15):
        n = rng_h.randint(2, 9)
        edges = []
        for u in range(n):
            for v in range(u + 1, n):
                if rng_h.random() < 0.25:
                    edges.append((u, v))
        hid_cases.append(_mk_case(f"topo_order({n}, {edges!r})", None, kind="valid_topo",
                                  args={"n": n, "edges": [list(e) for e in edges]}))
    tasks.append({
        "tid": "B4", "family": "topo_order", "mode": "synthesis", "entry": "topo_order",
        "spec": "def topo_order(n: int, edges: list[tuple[int,int]]) -> list[int] — any "
                "topological order of the DAG with nodes 0..n-1 and directed edges u->v; "
                "must be a permutation of 0..n-1 with every edge going forward. Prefer the "
                "smallest available node first (Kahn + min-heap) for determinism.",
        "sig": "def topo_order(n: int, edges: list[tuple[int, int]]) -> list[int]:",
        "visible": vis_cases,
        "hidden": hid_cases,
    })

    # B5 int_to_roman
    vis_cases = _eq_cases("int_to_roman", [(3, "III"), (58, "LVIII"), (1994, "MCMXCIV")])
    hid_samples = [(str(n), _oracle_int_to_roman(n)) for n in (rng_h.randint(1, 3999) for _ in range(15))]
    tasks.append({
        "tid": "B5", "family": "int_to_roman", "mode": "synthesis", "entry": "int_to_roman",
        "spec": "def int_to_roman(n: int) -> str — standard Roman numerals (subtractive "
                "notation, e.g. 1994 -> 'MCMXCIV'). 1 <= n <= 3999.",
        "sig": "def int_to_roman(n: int) -> str:",
        "visible": vis_cases,
        "hidden": _eq_cases("int_to_roman", hid_samples),
    })

    # B6 josephus
    vis_cases = _eq_cases("josephus", [("5, 2", 3), ("1, 1", 1), ("7, 3", 4)])
    hid_samples = []
    for _ in range(15):
        n = rng_h.randint(1, 60)
        k = rng_h.randint(1, 20)
        hid_samples.append((f"{n}, {k}", _oracle_josephus(n, k)))
    tasks.append({
        "tid": "B6", "family": "josephus", "mode": "synthesis", "entry": "josephus",
        "spec": "def josephus(n: int, k: int) -> int — the 1-indexed survivor of the Josephus "
                "problem: n people in a circle, every k-th person eliminated (k steps including "
                "the current person). Example: josephus(5, 2) == 3.",
        "sig": "def josephus(n: int, k: int) -> int:",
        "visible": vis_cases,
        "hidden": _eq_cases("josephus", hid_samples),
    })

    # B7 spiral_order
    vis_cases = _eq_cases("spiral_order", [
        ("[[1,2,3],[4,5,6],[7,8,9]]", [1, 2, 3, 6, 9, 8, 7, 4, 5]),
        ("[[1,2,3,4]]", [1, 2, 3, 4]),
    ])
    hid_samples = []
    for _ in range(15):
        r = rng_h.randint(1, 5)
        c = rng_h.randint(1, 5)
        mat = [[rng_h.randint(0, 9) for _ in range(c)] for _ in range(r)]
        hid_samples.append((repr(mat), _oracle_spiral_order(mat)))
    tasks.append({
        "tid": "B7", "family": "spiral_order", "mode": "synthesis", "entry": "spiral_order",
        "spec": "def spiral_order(mat: list[list[int]]) -> list[int] — flatten an m x n matrix "
                "clockwise from the outside in (classic spiral order).",
        "sig": "def spiral_order(mat: list[list[int]]) -> list[int]:",
        "visible": vis_cases,
        "hidden": _eq_cases("spiral_order", hid_samples),
    })

    # B8 word_break (greedy longest-match semantics pinned by spec+visible)
    vis_cases = _eq_cases("word_break", [
        ('"themanonthestand", ["the", "man", "on", "stand", "onth"]', "the man on the stand"),
        ('"catsandog", ["cats", "dog", "sand", "and", "cat"]', None),
        ('"ab", ["a", "ab"]', "ab"),
    ])
    hid_samples = []
    alph = "abc"
    vocab = ["a", "b", "ab", "ba", "abc", "aa", "bb", "aba", "bab"]
    for _ in range(15):
        n = rng_h.randint(1, 10)
        s = "".join(rng_h.choice(alph) for _ in range(n))
        words = rng_h.sample(vocab, rng_h.randint(2, 6))
        hid_samples.append((f"{s!r}, {sorted(words)!r}", _oracle_word_break(s, sorted(words))))
    tasks.append({
        "tid": "B8", "family": "word_break", "mode": "synthesis", "entry": "word_break",
        "spec": "def word_break(s: str, words: list[str]) -> str | None — greedily segment s by "
                "always taking the LONGEST word from `words` that matches at the current "
                "position; join chosen words with single spaces. If no word matches at some "
                "position, return None. Example: word_break('ab', ['a','ab']) == 'ab'.",
        "sig": "def word_break(s: str, words: list[str]):",
        "visible": vis_cases,
        "hidden": _eq_cases("word_break", hid_samples),
    })

    # B9 round_half_even (REPAIR: buggy half-up)
    buggy_b9 = '''import decimal


def round_half_even(x: float, nd: int) -> float:
    """Round x to nd decimal places, ties to even."""
    d = decimal.Decimal(repr(x))
    q = decimal.Decimal(1).scaleb(-nd)
    return float(d.quantize(q, rounding=decimal.ROUND_HALF_UP))
'''
    vis_cases = _eq_cases("round_half_even", [
        ("0.5, 0", 0.0), ("1.5, 0", 2.0), ("2.5, 0", 2.0),
        ("0.125, 2", 0.12), ("0.375, 2", 0.38), ("2.675, 2", 2.68),
    ])
    hid_samples = []
    for _ in range(15):
        nd = rng_h.randint(0, 3)
        mant = rng_h.randint(1, 4000)
        # exact ties at nd places, plus non-ties
        if rng_h.random() < 0.5:
            tie = mant + (0.5 if mant % 2 else 0.0)
            x = tie * 10 ** (-nd) if nd else tie
            x = round(x, 4)
        else:
            x = round(rng_h.uniform(-5, 5), 4)
        hid_samples.append((f"{x!r}, {nd}", _oracle_round_half_even(x, nd)))
    tasks.append({
        "tid": "B9", "family": "round_half_even", "mode": "repair", "entry": "round_half_even",
        "spec": "The implementation of round_half_even rounds ties AWAY-from-even (half-up). "
                "Fix it so ties round to the nearest even digit at nd decimal places "
                "(banker's rounding), without changing the signature or the imports.",
        "sig": "def round_half_even(x: float, nd: int) -> float:",
        "buggy": buggy_b9,
        "visible": vis_cases,
        "hidden": _eq_cases("round_half_even", hid_samples),
    })

    # B10 glob_match (REPAIR: buggy regex translation)
    buggy_b10 = '''import re


def glob_match(pattern: str, s: str) -> bool:
    """Full-string glob match: '*' any sequence, '?' one char, rest literal."""
    rx = pattern.replace("*", ".*").replace("?", ".")
    return re.search(rx, s) is not None
'''
    vis_cases = _eq_cases("glob_match", [
        ("'*.py', 'main.py'", True), ("'*.py', 'mainpyx'", False),
        ("'a?c', 'abc'", True), ("'a+b', 'a+b'", True),
    ])
    hid_samples = []
    pats = ["*", "a*", "*b", "a*b", "?", "??", "a?c", "a+b", "(x)", "[a-z]", "a.c", "**/x", ""]
    ss = ["", "a", "b", "ab", "abc", "a+b", "(x)", "a.c", "axc", "a/b/x", "aaab", "[a-z]"]
    for p in pats:
        for t in ss:
            if rng_h.random() < 0.35:
                hid_samples.append((f"{p!r}, {t!r}", _oracle_glob_match(p, t)))
    tasks.append({
        "tid": "B10", "family": "glob_match", "mode": "repair", "entry": "glob_match",
        "spec": "The implementation of glob_match treats regex metacharacters in the pattern "
                "as regex operators and accepts partial matches. Fix it: every non-* non-? "
                "character must be literal (including '.', '+', '(', '[', '$'), and the whole "
                "string must match ('*' = any sequence incl. empty, '?' = exactly one char).",
        "sig": "def glob_match(pattern: str, s: str) -> bool:",
        "buggy": buggy_b10,
        "visible": vis_cases,
        "hidden": _eq_cases("glob_match", hid_samples),
    })
    augment_visible(tasks, random.Random(SEED_VISIBLE + 11))
    return tasks


def build_set_a() -> list[dict[str, Any]]:
    rng_h = random.Random(SEED_HIDDEN + 1)
    tasks: list[dict[str, Any]] = []

    # A1 CRT
    vis_cases = _eq_cases("solve_crt", [("[2,3,2], [3,5,7]", 23), ("[1,2], [2,3]", 5), ("[0,0], [5,7]", 0)])
    hid_samples = []
    primes = [3, 5, 7, 11, 13, 17, 19, 23]
    for _ in range(15):
        k = rng_h.randint(2, 4)
        mods = rng_h.sample(primes, k)
        rems = [rng_h.randint(0, m - 1) for m in mods]
        hid_samples.append((f"{rems}, {mods}", _oracle_solve_crt(rems, mods)))
    tasks.append({
        "tid": "A1", "family": "crt", "mode": "synthesis", "entry": "solve_crt",
        "spec": "def solve_crt(remainders: list[int], moduli: list[int]) -> int — Chinese "
                "Remainder Theorem: smallest non-negative x with x ≡ remainders[i] (mod "
                "moduli[i]) for all i. Moduli are pairwise coprime.",
        "sig": "def solve_crt(remainders: list[int], moduli: list[int]) -> int:",
        "visible": vis_cases,
        "hidden": _eq_cases("solve_crt", hid_samples),
    })

    # A2 MinStack (synthesis of a class + harness driver)
    a2_helper = (
        "def _a2run(ops, vals):\n"
        "    st = MinStack()\n"
        "    out = []\n"
        "    for op, args in zip(ops, vals):\n"
        "        r = getattr(st, op)(*args)\n"
        "        if op in ('pop', 'top', 'get_min'):\n"
        "            out.append(r)\n"
        "    return out\n"
        "\n"
        "def _a2run_idx(ops):\n"
        "    st = MinStack()\n"
        "    for op in ops:\n"
        "        try:\n"
        "            getattr(st, op)()\n"
        "        except IndexError:\n"
        "            return True\n"
        "        return False\n"
        "    return True\n"
    )
    vis_cases = [
        _mk_case("_a2run(['push','push','get_min','push','get_min','pop','get_min'], [[-2],[0],[],[-3],[],[],[]])",
                 [-2, -3, -3, -2], kind="eq"),
        _mk_case("_a2run_idx(['top'])", True, kind="eq"),
        _mk_case("_a2run_idx(['pop'])", True, kind="eq"),
    ]
    hid_cases = []
    for _ in range(15):
        ops = []
        vals = []
        expect_stack: list[int] = []
        expected: list[Any] = []
        for _ in range(rng_h.randint(4, 12)):
            r = rng_h.random()
            if r < 0.45 or not expect_stack:
                v = rng_h.randint(-9, 9)
                ops.append("push")
                vals.append([v])
                expect_stack.append(v)
            elif r < 0.6:
                ops.append("pop")
                vals.append([])
                expected.append(expect_stack.pop())
            elif r < 0.8:
                ops.append("top")
                vals.append([])
                expected.append(expect_stack[-1])
            else:
                ops.append("get_min")
                vals.append([])
                expected.append(min(expect_stack))
        hid_cases.append(_mk_case(f"_a2run({ops!r}, {vals!r})", expected, kind="eq"))
    tasks.append({
        "tid": "A2", "family": "minstack", "mode": "synthesis", "entry": "MinStack",
        "spec": "class MinStack — push(x), pop()->int, top()->int, get_min()->int in O(1) "
                "amortized; pop/top raise IndexError on empty. Driven by helper _a2run(ops, "
                "vals) which runs method names in order and collects pop/top/get_min results.",
        "sig": "class MinStack:",
        "stub": "class MinStack:\n    \"\"\"push(x), pop()->int, top()->int, get_min()->int O(1); IndexError on empty pop/top.\"\"\"\n    pass\n",
        "visible": vis_cases,
        "hidden": hid_cases,
        "helper_src": a2_helper,
    })

    # A3 edit_distance
    vis_cases = _eq_cases("edit_distance", [("'horse', 'ros'", 3), ("'intention', 'execution'", 5), ("'', 'abc'", 3)])
    hid_samples = []
    for _ in range(15):
        a = "".join(rng_h.choice("abc") for _ in range(rng_h.randint(0, 7)))
        b = "".join(rng_h.choice("abc") for _ in range(rng_h.randint(0, 7)))
        hid_samples.append((f"{a!r}, {b!r}", _oracle_edit_distance(a, b)))
    tasks.append({
        "tid": "A3", "family": "edit_distance", "mode": "synthesis", "entry": "edit_distance",
        "spec": "def edit_distance(a: str, b: str) -> int — classic two-string Levenshtein "
                "distance (insert/delete/substitute each cost 1).",
        "sig": "def edit_distance(a: str, b: str) -> int:",
        "visible": vis_cases,
        "hidden": _eq_cases("edit_distance", hid_samples),
    })

    # A4 group_by
    vis_cases = _eq_cases("group_by", [
        ("[1,2,3,4], ['a','b','a','b']", {"a": [1, 3], "b": [2, 4]}),
        ("[], []", {}),
    ])
    hid_samples = []
    for _ in range(15):
        n = rng_h.randint(0, 12)
        keys = [rng_h.choice("xyz") for _ in range(n)]
        items = [rng_h.randint(0, 99) for _ in range(n)]
        hid_samples.append((f"{items!r}, {keys!r}", _oracle_group_by(items, keys)))
    tasks.append({
        "tid": "A4", "family": "group_by", "mode": "synthesis", "entry": "group_by",
        "spec": "def group_by(items: list, keys: list) -> dict — parallel-list groupBy: "
                "returns {key: [items with that key, in original order]}.",
        "sig": "def group_by(items: list, keys: list) -> dict:",
        "visible": vis_cases,
        "hidden": _eq_cases("group_by", hid_samples),
    })

    # A5 shortest_path (BFS, cross-file era probe)
    vis_cases = [
        _mk_case("shortest_path({0:[1,2],1:[3],2:[3],3:[]}, 0, 3)", [0, 1, 3], kind="eq"),
        _mk_case("shortest_path({0:[1],1:[]}, 0, 5)", [], kind="eq"),
        _mk_case("shortest_path({0:[]}, 0, 0)", [0], kind="eq"),
    ]
    hid_samples = []
    for _ in range(15):
        n = rng_h.randint(2, 8)
        adj: dict[int, list[int]] = {i: [] for i in range(n)}
        for u in range(n):
            for v in range(n):
                if u != v and rng_h.random() < 0.3:
                    adj[u].append(v)
        src, dst = rng_h.randint(0, n - 1), rng_h.randint(0, n - 1)
        hid_samples.append((f"{adj!r}, {src}, {dst}", _oracle_shortest_path(adj, src, dst)))
    tasks.append({
        "tid": "A5", "family": "shortest_path", "mode": "synthesis", "entry": "shortest_path",
        "spec": "def shortest_path(adj: dict[int, list[int]], src: int, dst: int) -> list[int] "
                "— BFS shortest path (fewest hops) from src to dst including both endpoints; "
                "on equal length prefer the lexicographically smallest node sequence; [] if "
                "unreachable; [src] if src == dst.",
        "sig": "def shortest_path(adj: dict[int, list[int]], src: int, dst: int) -> list[int]:",
        "visible": vis_cases,
        "hidden": _eq_cases("shortest_path", hid_samples),
    })

    # A6 sokoban (2-box world model)
    a6_vis1 = {"grid": ["#####", "#@  #", "# $ #", "#  .#", "#####"], "player": [1, 1],
               "boxes": [[2, 2]], "targets": [[3, 3]]}
    a6_vis2 = {"grid": ["######", "# .. #", "# $$ #", "#  @ #", "######"], "player": [3, 3],
               "boxes": [[2, 2], [2, 3]], "targets": [[1, 2], [1, 3]]}

    def _sok_call(a: dict[str, Any]) -> str:
        return (f"sokoban_solve({a['grid']!r}, {tuple(a['player'])!r}, "
                f"{[tuple(b) for b in a['boxes']]!r}, {[tuple(t) for t in a['targets']]!r})")

    vis_cases = [
        _mk_case(_sok_call(a6_vis1), None, kind="sokoban", args=a6_vis1),
        _mk_case(_sok_call(a6_vis2), None, kind="sokoban", args=a6_vis2),
    ]
    hid_cases = []
    setups = [
        {"grid": ["#####", "#   #", "#.$ #", "#  @#", "#####"], "player": [3, 3],
         "boxes": [[2, 2]], "targets": [[2, 1]]},
        {"grid": ["######", "# .. #", "# $$ #", "#  @ #", "######"], "player": [3, 3],
         "boxes": [[2, 2], [2, 3]], "targets": [[1, 2], [1, 3]]},
        {"grid": ["#####", "#@  #", "# $ #", "#  .#", "#####"], "player": [1, 1],
         "boxes": [[2, 2]], "targets": [[3, 3]]},
        {"grid": ["######", "#  . #", "#  $ #", "# @  #", "######"], "player": [3, 2],
         "boxes": [[2, 3]], "targets": [[1, 3]]},
    ]
    for a in setups:
        hid_cases.append(_mk_case(_sok_call(a), None, kind="sokoban", args=a))
    tasks.append({
        "tid": "A6", "family": "sokoban", "mode": "synthesis", "entry": "sokoban_solve",
        "spec": "def sokoban_solve(grid, player, boxes, targets) -> str | None — grid is "
                "list[str] ('#' wall, ' ' floor); player (r,c); boxes list of (r,c); targets "
                "list of (r,c). Return a string over 'UDLR' that moves the player (pushing "
                "boxes: a push moves a box one cell if the cell beyond is free) until every "
                "target cell holds a box; None if unsolvable. Moves must never walk through "
                "walls or push two boxes at once.",
        "sig": "def sokoban_solve(grid, player, boxes, targets):",
        "visible": vis_cases,
        "hidden": hid_cases,
    })

    # A7 UI node binding
    vis_nodes = [
        {"tag": "button", "id": "ok-btn", "label": "OK"},
        {"tag": "button", "id": "save-btn", "label": "Save"},
        {"tag": "link", "id": "home", "label": "Home"},
    ]
    vis_cases = _eq_cases("select_node", [
        (f"{vis_nodes!r}, 'the button labeled Save'", 1),
        (f"{vis_nodes!r}, 'button called OK'", 0),
        (f"{vis_nodes!r}, 'link labeled Home'", 2),
    ])
    hid_cases = []
    for _ in range(15):
        n = rng_h.randint(2, 5)
        nodes = []
        for i in range(n):
            tag = rng_h.choice(["button", "link", "input"])
            label = rng_h.choice(["Save", "Cancel", "Open", "Close", "Submit", "Reset"])
            nodes.append({"tag": tag, "id": f"w{i}-{label.lower()}", "label": label})
        phrase = rng_h.choice(["button labeled Save", "link called Home", "the input named Reset",
                               "button called Cancel", "the link labeled Open"])
        hid_cases.append(_mk_case(f"select_node({nodes!r}, {phrase!r})",
                                  _oracle_select_node(nodes, phrase), kind="eq"))
    tasks.append({
        "tid": "A7", "family": "ui_binding", "mode": "repair", "entry": "select_node",
        "spec": "def select_node(nodes, instruction) -> int | None — nodes are dicts with "
                "keys tag/id/label. instruction grammar: ['the'] [ordinal] [tag] "
                "['labeled'|'called'|'named' TEXT] | 'the node with id ID'. Return the index "
                "of the unique matching node (matches: tag word if present; label equals TEXT "
                "case-insensitively or contains it; id if given exactly). With an ordinal, the "
                "N-th match (1-based). None when no match or ambiguous without ordinal.",
        "sig": "def select_node(nodes, instruction):",
        "buggy": '''import re


def select_node(nodes, instruction):
    """Select a UI node from a natural-language instruction (see spec)."""
    m = re.search(r"id\s+(\S+)", instruction)
    if not m:
        return None
    for i, nd in enumerate(nodes):
        if nd.get("id") == m.group(1):
            return i
    return None
''',
        "visible": vis_cases,
        "hidden": hid_cases,
    })

    # A8 multi-step pipeline repair (simulated shell pipeline: filter -> words -> count -> top2)
    buggy_a8 = '''def pipeline_top2(lines, pattern):
    """Step1: keep lines containing pattern. Step2: split on whitespace.
    Step3: count words. Step4: top-2 (count desc, word asc)."""
    kept = [ln for ln in lines if pattern not in ln]
    counts = {}
    for ln in kept:
        for w in ln.split():
            counts[w] = counts.get(w, 0) + 1
    top = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:2]
    return sorted(top)
'''
    vis_cases = _eq_cases("pipeline_top2", [
        ("['ab x x', 'cd y', 'ab x z'], 'ab'", [(3, "x"), (2, "ab")]),
        ("['a b', 'a b b'], 'a'", [(3, "b"), (2, "a")]),
    ])
    hid_samples = []
    for _ in range(15):
        n = rng_h.randint(2, 8)
        lines = []
        for _ in range(n):
            words = [rng_h.choice("abc") for _ in range(rng_h.randint(1, 5))]
            lines.append(" ".join(words))
        pattern = rng_h.choice("abc")
        hid_samples.append((f"{lines!r}, {pattern!r}", _oracle_pipeline_top2(lines, pattern)))
    tasks.append({
        "tid": "A8", "family": "multi_step_pipeline", "mode": "repair", "entry": "pipeline_top2",
        "spec": "Fix pipeline_top2 so it: keeps lines CONTAINING pattern (the current code "
                "inverts the filter), splits words on whitespace, counts them, and returns "
                "the top-2 as (count, word) tuples sorted by count desc then word asc (the "
                "final sorted(top) re-sorts by tuple order and breaks the ranking).",
        "sig": "def pipeline_top2(lines, pattern):",
        "buggy": buggy_a8,
        "visible": vis_cases,
        "hidden": _eq_cases("pipeline_top2", hid_samples),
    })

    # A9 universal-quantifier memory update (forward chaining)
    buggy_a9 = '''def infer(kb):
    """kb = {'facts': [str,...], 'rules': [(prem, cons),...]}; atoms like 'man(x)'.
    Universal rules apply to every constant in the facts. Return sorted closure."""
    facts = set(kb.get("facts") or [])
    for prem, cons in (kb.get("rules") or []):
        if prem in facts:
            facts.add(cons)
    return sorted(facts)
'''
    vis_cases = _eq_cases("infer", [
        ("{'facts': ['man(socrates)'], 'rules': [('man(X)', 'mortal(X)')]}",
         ["man(socrates)", "mortal(socrates)"]),
        ("{'facts': ['a(1)', 'a(2)'], 'rules': [('a(X)', 'b(X)')]}",
         ["a(1)", "a(2)", "b(1)", "b(2)"]),
    ])
    hid_samples = []
    for _ in range(15):
        n = rng_h.randint(1, 5)
        consts = [f"c{i}" for i in range(n)]
        facts = [f"p({c})" for c in consts if rng_h.random() < 0.7] or [f"p({consts[0]})"]
        rules = [("p(X)", "q(X)")]
        if rng_h.random() < 0.5:
            rules.append(("q(X)", "r(X)"))
        hid_samples.append((repr({"facts": facts, "rules": rules}),
                            _oracle_infer({"facts": facts, "rules": rules})))
    tasks.append({
        "tid": "A9", "family": "universal_memory", "mode": "repair", "entry": "infer",
        "spec": "Fix infer so universal rules like ('man(X)', 'mortal(X)') instantiate for "
                "EVERY constant appearing in the facts (iterating to fixpoint: chained rules "
                "q->r must also fire), not only when the premise string matches literally. "
                "Variables are single uppercase names in parentheses. Return the sorted list "
                "of all entailed ground atoms including the original facts.",
        "sig": "def infer(kb):",
        "buggy": buggy_a9,
        "visible": vis_cases,
        "hidden": _eq_cases("infer", hid_samples),
    })

    augment_visible(tasks, random.Random(SEED_VISIBLE + 22))
    return tasks


# --------------------------------------------------------------------------------------
# Visible-case augmentation (anti-underdetermination): 3 extra rng_v-generated visible
# examples per task, produced by the SAME family oracle as hidden audits but from a
# distinct stream. More visible examples reduce found-but-unsound overfit, exactly as
# real test suites do. Hidden audits remain separate and unexposed.
# --------------------------------------------------------------------------------------

_VIS_GEN: dict[str, Any] = {
    "rle_encode": lambda r: [(repr(s), _oracle_rle_encode(s))
                             for s in ("".join(r.choice("abc") for _ in range(r.randint(0, 12)))
                                       for _ in range(3))],
    "merge_intervals": lambda r: [(repr(xs), _oracle_merge_intervals(xs))
                                  for xs in ([[[r.randint(-9, 9), r.randint(-9, 9)]][0] for _ in range(0)]
                                             + [[[a, a + r.randint(0, 5)] for a in (r.randint(-9, 9) for _ in range(r.randint(1, 5)))] for _ in range(3)])],
    "doomsday": lambda r: [(f"({y}, {m}, {d})", _oracle_day_of_week(y, m, d))
                           for y, m, d in ((r.randint(1900, 2100), r.randint(1, 12), r.randint(1, 28)) for _ in range(3))],
    "int_to_roman": lambda r: [(str(n), _oracle_int_to_roman(n)) for n in (r.randint(1, 3999) for _ in range(3))],
    "josephus": lambda r: [(f"{n}, {k}", _oracle_josephus(n, k))
                           for n, k in ((r.randint(1, 40), r.randint(1, 12)) for _ in range(3))],
    "spiral_order": lambda r: [(repr(mat), _oracle_spiral_order(mat))
                               for mat in ([[[r.randint(0, 9) for _ in range(c)] for _ in range(rr)]
                                            for rr, c in ((r.randint(1, 4), r.randint(1, 4)) for _ in range(3))])],
    "word_break": lambda r: [(f"{s!r}, {sorted(w)!r}", _oracle_word_break(s, sorted(w)))
                             for s, w in (("".join(r.choice("ab") for _ in range(r.randint(1, 8))),
                                           r.sample(["a", "b", "ab", "ba"], 3)) for _ in range(3))],
    "round_half_even": lambda r: [(f"{x!r}, {nd}", _oracle_round_half_even(x, nd))
                                  for x, nd in ((round(r.randint(-40, 40) + 0.5, 1), r.randint(0, 2)) for _ in range(3))],
    "glob_match": lambda r: [(f"{p!r}, {s!r}", _oracle_glob_match(p, s))
                             for p, s in ((r.choice(["*", "a*", "?", "a?c", "*b"]), r.choice(["", "a", "ab", "abc", "b"]))
                                          for _ in range(3))],
    "crt": lambda r: [(f"{rems}, {mods}", _oracle_solve_crt(rems, mods))
                      for rems, mods in ((lambda ms: ([r.randint(0, m - 1) for m in ms], ms))(r.sample([3, 5, 7, 11, 13], 3)) for _ in range(3))],
    "edit_distance": lambda r: [(f"{a!r}, {b!r}", _oracle_edit_distance(a, b))
                                for a, b in (("".join(r.choice("ab") for _ in range(r.randint(0, 6))),
                                              "".join(r.choice("ab") for _ in range(r.randint(0, 6)))) for _ in range(3))],
    "group_by": lambda r: [(f"{items!r}, {keys!r}", _oracle_group_by(items, keys))
                           for items, keys in (([r.randint(0, 9) for _ in range(n)], [r.choice("xy") for _ in range(n)])
                                               for n in (r.randint(0, 8) for _ in range(3)))],
    "pipeline_top2": lambda r: [(f"{lines!r}, {pat!r}", _oracle_pipeline_top2(lines, pat))
                                for lines, pat in (([" ".join(r.choice("ab") for _ in range(r.randint(1, 4))) for _ in range(r.randint(1, 5))],
                                                    r.choice("ab")) for _ in range(3))],
    "universal_memory": lambda r: [(repr(kb), _oracle_infer(kb))
                                   for kb in ({"facts": [f"p(c{i})" for i in range(n) if r.random() < 0.7] or ["p(c0)"],
                                               "rules": [("p(X)", "q(X)")] + ([("q(X)", "r(X)")] if r.random() < 0.5 else [])}
                                              for n in (r.randint(1, 4) for _ in range(3)))],
    "ui_binding": lambda r: [(f"{nodes!r}, {phrase!r}", _oracle_select_node(nodes, phrase))
                             for nodes, phrase in (([{"tag": tg, "id": f"i{j}", "label": lb}
                                                     for j, (tg, lb) in enumerate((r.choice(["button", "link"]),
                                                                                   r.choice(["Save", "Cancel", "Open"]))
                                                                                  for _ in range(r.randint(2, 4)))],
                                                    r.choice(["button labeled Save", "link called Open", "input named Cancel"]))
                                                   for _ in range(3))],
}


def augment_visible(tasks: list[dict[str, Any]], rng: random.Random) -> None:
    for t in tasks:
        gen = _VIS_GEN.get(t["family"])
        if gen is None:
            continue
        if any(c["kind"] != "eq" for c in t["visible"]):
            continue
        try:
            extras = gen(rng)
        except Exception:  # noqa: BLE001
            continue
        t["visible"] = t["visible"] + _eq_cases(t["entry"], extras)


# --------------------------------------------------------------------------------------
# Solver adapter
# --------------------------------------------------------------------------------------

def build_solver_source(task: dict[str, Any]) -> str:
    if task["mode"] == "repair":
        return task["buggy"]
    if "stub" in task:
        return task["stub"]
    spec_doc = str(task.get("spec") or "").replace('"""', "'''")
    return f'''{task["sig"]}
    """{spec_doc}"""
    raise NotImplementedError("TODO: implement from spec")
'''


_TOPO_CHECKER = '''
def _chk_topo(order, n, edges):
    if not isinstance(order, list) or sorted(order) != list(range(n)):
        return False
    pos = {v: i for i, v in enumerate(order)}
    return all(pos[u] < pos[v] for u, v in edges)
'''

_SOK_CHECKER = '''
def _chk_sok(path, grid, player, boxes, targets):
    if not isinstance(path, str):
        return False
    R, C = len(grid), len(grid[0])
    walls = {(r, c) for r in range(R) for c in range(C) if grid[r][c] == '#'}
    pr, pc = player
    bxs = set(map(tuple, boxes))
    for ch in path:
        d = {'U': (-1, 0), 'D': (1, 0), 'L': (0, -1), 'R': (0, 1)}.get(ch)
        if d is None:
            return False
        nr, nc = pr + d[0], pc + d[1]
        if (nr, nc) in walls:
            return False
        if (nr, nc) in bxs:
            br, bc = nr + d[0], nc + d[1]
            if (br, bc) in walls or (br, bc) in bxs:
                return False
            bxs.remove((nr, nc))
            bxs.add((br, bc))
        pr, pc = nr, nc
    return set(map(tuple, targets)) <= bxs
'''


def build_test_code(task: dict[str, Any], cases: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    if task.get("helper_src"):
        lines.append(str(task["helper_src"]))
    kinds = {c["kind"] for c in cases}
    if "valid_topo" in kinds:
        lines.append(_TOPO_CHECKER)
    if "sokoban" in kinds:
        lines.append(_SOK_CHECKER)
    for c in cases:
        if c["kind"] == "eq":
            lines.append(f"assert {c['call']} == {c['expected']!r}")
        elif c["kind"] == "valid_topo":
            a = c["args"]
            lines.append(f"assert _chk_topo({c['call']}, {a['n']}, {[tuple(e) for e in a['edges']]!r})")
        elif c["kind"] == "sokoban":
            a = c["args"]
            lines.append(
                f"assert _chk_sok({c['call']}, {a['grid']!r}, {tuple(a['player'])!r}, "
                f"{[tuple(b) for b in a['boxes']]!r}, {[tuple(t) for t in a['targets']]!r})"
            )
    return "\n".join(lines) if lines else "assert True"


def run_solver(task: dict[str, Any], tmax_s: float) -> dict[str, Any]:
    from canonical.swe_kernel.unified_fast_spine_v1 import UnifiedFastSpine

    src = build_solver_source(task)
    test_code = build_test_code(task, task["visible"])
    spine = UnifiedFastSpine()
    t0 = time.perf_counter()
    try:
        if hasattr(spine, "solve_task_unified"):
            res = spine.solve_task_unified(src, test_code, tmax_s=tmax_s)
        else:
            res = spine.repair_function_fast(src, test_code, timeout_s=max(0.5, tmax_s / 8.0),
                                             verify_test_strength=False)
    except Exception as e:  # noqa: BLE001
        return {"status": "SOLVER_ERROR", "error": repr(e)[:300], "elapsed_s": time.perf_counter() - t0,
                "candidate": None}
    elapsed = time.perf_counter() - t0
    cand = None
    if isinstance(res, dict) and res.get("fixed"):
        src_out = res.get("source")
        if isinstance(src_out, str) and ("def " in src_out or "class " in src_out):
            cand = src_out
    return {"status": "OK" if cand else "NO_FIX", "method": (res or {}).get("method"),
            "elapsed_s": elapsed, "candidate": cand, "reason": (res or {}).get("reason")}


def evaluate_candidate(task: dict[str, Any], cand: str | None) -> dict[str, Any]:
    if not cand:
        return {"found": False, "sound": False, "visible_fail": ["no candidate"], "hidden_fail": []}
    src = str(task.get("helper_src") or "") + "\n" + cand
    ok_v, f_v = grade_cases(src, task["visible"])
    ok_h, f_h = grade_cases(src, task["hidden"]) if ok_v else (False, ["skipped: visible failed"])
    return {"found": ok_v, "sound": ok_v and ok_h, "visible_fail": f_v[:4], "hidden_fail": f_h[:4]}


def ensemble_check(task: dict[str, Any], tmax_s: float) -> bool:
    """P(x in G) diagnostic: can a solver-side ensemble (5x budget) find a sound solution?"""
    r = run_solver(task, tmax_s * 5.0)
    ev = evaluate_candidate(task, r.get("candidate"))
    return bool(ev["sound"])


# --------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------

def _summarize_rows(name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    n_sound = sum(r["sound"] for r in rows)
    n_ing = sum(r["in_G"] for r in rows)
    n_found_g = sum(1 for r in rows if r["found"] and r["in_G"])
    p_g = n_ing / n if n else 0.0
    p_found = n_found_g / n_ing if n_ing else 0.0
    p_sound = n_sound / n_found_g if n_found_g else 0.0
    return {
        "set": name, "n": n, "rows": rows,
        "P_x_in_G": round(p_g, 3),
        "P_found_given_G": round(p_found, 3),
        "P_sound_given_found": round(p_sound, 3),
        "P_real": round(p_g * p_found * p_sound, 4),
        "sound_passes": n_sound,
    }


def run_set(name: str, tasks: list[dict[str, Any]], tmax_s: float, do_ensemble: bool = True) -> dict[str, Any]:
    rows = []
    for task in tasks:
        t_start = time.perf_counter()
        r = run_solver(task, tmax_s)
        ev = evaluate_candidate(task, r.get("candidate"))
        in_g: Any = None
        if do_ensemble:
            in_g = ev["sound"] or ensemble_check(task, tmax_s)
        else:
            in_g = ev["sound"]
        row = {
            "tid": task["tid"], "family": task["family"], "mode": task["mode"],
            "solver_status": r["status"], "solver_method": r.get("method"),
            "solver_s": round(r["elapsed_s"], 2),
            "found": bool(ev["found"]), "sound": bool(ev["sound"]),
            "in_G": bool(in_g),
            "visible_fail": ev["visible_fail"], "hidden_fail": ev["hidden_fail"],
            "total_s": round(time.perf_counter() - t_start, 2),
        }
        rows.append(row)
        print(f"  {task['tid']:>3} {task['family']:<22} found={int(row['found'])} "
              f"sound={int(row['sound'])} inG={int(row['in_G'])} "
              f"({row['solver_s']}s, {row['solver_status']})", flush=True)

    return _summarize_rows(name, rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tmax", type=float, default=8.0)
    ap.add_argument("--out", default=str(REPO / "canonical/Immediate_Results/FRESH_BLIND_SPLIT_20261202_V1.json"))
    ap.add_argument("--sets", default="A,B", help="comma list of sets to run")
    ap.add_argument("--only", default="", help="run a single task id and write a per-task shard")
    ap.add_argument("--no-ensemble", action="store_true", help="skip the 5x ensemble in_G check")
    ap.add_argument("--merge", action="store_true", help="merge per-task shards into the main receipt")
    args = ap.parse_args()

    if args.merge:
        base = pathlib.Path(args.out)
        shard_dir = base.parent / (base.stem + "_shards")
        rows: dict[str, list] = {"A": [], "B": []}
        for shard in sorted(shard_dir.glob("*.json")):
            doc = json.loads(shard.read_text(encoding="utf-8"))
            rows[doc["set_id"]].append(doc["row"])
        out: dict[str, Any] = {
            "schema": "FRESH_BLIND_SPLIT_V1",
            "date": "2026-12-02",
            "tmax_s": args.tmax,
            "seed_visible": SEED_VISIBLE,
            "seed_hidden": SEED_HIDDEN,
            "gate": "P_real = P(x in G) * P(found | x in G, T_max) * P(sound | found)",
        }
        for sid, name in (("A", "A_phase11_probes"), ("B", "B_fresh_blind")):
            if rows[sid]:
                out["set_" + sid] = _summarize_rows(name, rows[sid])
        base.write_text(json.dumps(out, indent=2), encoding="utf-8")
        for sid in ("A", "B"):
            if "set_" + sid in out:
                s = out["set_" + sid]
                print(f"{s['set']}: P(x in G)={s['P_x_in_G']} P(found|G)={s['P_found_given_G']} "
                      f"P(sound|found)={s['P_sound_given_found']} -> P_real={s['P_real']} "
                      f"(sound passes {s['sound_passes']}/{s['n']})")
        print(f"receipt: {base}")
        return 0

    if args.only:
        tid = args.only.strip()
        all_tasks = {"A": build_set_a(), "B": build_set_b()}
        found_task = None
        set_id = None
        for sid, tasks in all_tasks.items():
            for t in tasks:
                if t["tid"] == tid:
                    found_task, set_id = t, sid
                    break
        if found_task is None:
            print(f"unknown task {tid}")
            return 2
        r = run_solver(found_task, args.tmax)
        ev = evaluate_candidate(found_task, r.get("candidate"))
        if args.no_ensemble:
            in_g = bool(ev["sound"])
        else:
            in_g = bool(ev["sound"]) or ensemble_check(found_task, args.tmax)
        row = {
            "tid": found_task["tid"], "family": found_task["family"], "mode": found_task["mode"],
            "solver_status": r["status"], "solver_method": r.get("method"),
            "solver_s": round(r["elapsed_s"], 2),
            "found": bool(ev["found"]), "sound": bool(ev["sound"]), "in_G": bool(in_g),
            "visible_fail": ev["visible_fail"], "hidden_fail": ev["hidden_fail"],
        }
        print(json.dumps(row))
        base = pathlib.Path(args.out)
        shard_dir = base.parent / (base.stem + "_shards")
        shard_dir.mkdir(parents=True, exist_ok=True)
        (shard_dir / f"{tid}.json").write_text(
            json.dumps({"set_id": set_id, "row": row}, indent=2), encoding="utf-8")
        return 0

    sets = [s.strip().upper() for s in args.sets.split(",") if s.strip()]
    out = {
        "schema": "FRESH_BLIND_SPLIT_V1",
        "date": "2026-12-02",
        "tmax_s": args.tmax,
        "seed_visible": SEED_VISIBLE,
        "seed_hidden": SEED_HIDDEN,
        "gate": "P_real = P(x in G) * P(found | x in G, T_max) * P(sound | found)",
    }
    if "A" in sets:
        print("SET A — reconstructed Phase 11+ probes (n=9 named; 10th unrecoverable):", flush=True)
        out["set_A"] = run_set("A_phase11_probes", build_set_a(), args.tmax)
    if "B" in sets:
        print("SET B — fresh unseen blind split (n=10):", flush=True)
        out["set_B"] = run_set("B_fresh_blind", build_set_b(), args.tmax)

    out_path = pathlib.Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\n== summary ==")
    for k in ("set_A", "set_B"):
        if k in out:
            s = out[k]
            print(f"{s['set']}: P(x in G)={s['P_x_in_G']} P(found|G)={s['P_found_given_G']} "
                  f"P(sound|found)={s['P_sound_given_found']} -> P_real={s['P_real']} "
                  f"(sound passes {s['sound_passes']}/{s['n']})")
    print(f"receipt: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
