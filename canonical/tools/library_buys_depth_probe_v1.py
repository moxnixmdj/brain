#!/usr/bin/env python3
"""library_buys_depth_probe_v1 -- does experience buy search depth on unseen tasks,
and does that compounding continue round after round?

Zero model calls, zero stored parameters, zero network. Pure Python.

The mechanism under test (the only reason "instant learning without a model" could
be real):

    A solved program is compressed into a parameterised abstraction (Plotkin LGG of
    two sub-terms, MDL-selected, charged its own size).  An abstraction is one node.
    So a library turns cost-4 programs into cost-1 nodes, and a solver with a fixed
    node budget reaches programs it could not reach before -- on tasks it has never
    seen.

Measured, per task, with identical solver and identical algebra:
    min_budget_A   smallest node budget at which the solver finds the task (inf = never)
    min_budget_B   same, with the library learned from earlier rounds only
    wall seconds at a common budget

Rounds, to test compounding:
    round 0  solve batch 0, learn lib_0
    round 1  solve batch 1 (unseen, needs lib_0 depth) with lib_0, learn lib_1 on top
    round 2  solve batch 2 (unseen, needs lib_1 depth) with lib_0+lib_1

If min_budget_B does not fall, or round 2 does not need lib_1, the compounding claim
is false and this whole direction should be deleted rather than extended.
"""

from __future__ import annotations

import argparse
import json
import time
from collections import defaultdict
from itertools import product

# ------------------------------------------------------------------ algebra
# every primitive costs 1 node.  Types: list / int / bool / fn_i / fn_b
SIG = {
    "input": (),
    "nil": (),
    "rev": ("list",), "sort": ("list",), "tl": ("list",), "dedupe": ("list",),
    "empty": ("list",),
    "singleton": ("int",), "cons": ("int", "list"), "app": ("list", "list"),
    "map": ("fn_i", "list"), "filter": ("fn_b", "list"),
    "i0": (), "i1": (), "i2": (), "im1": (),
    "add1": ("int",), "add2": ("int",), "mul2": ("int",),
    "ispos": ("int",), "isneg": ("int",), "even": ("int",),
    "lam_arg": (), "lam_add1": (), "lam_mul2": (), "lam_neg": (),
    "pred_ispos": (), "pred_isneg": (), "pred_even": (),
}
RET = {
    "input": "list", "nil": "list", "rev": "list", "sort": "list", "tl": "list",
    "dedupe": "list", "singleton": "list", "cons": "list", "app": "list",
    "map": "list", "filter": "list",
    "i0": "int", "i1": "int", "i2": "int", "im1": "int",
    "add1": "int", "add2": "int", "mul2": "int",
    "empty": "bool", "ispos": "bool", "isneg": "bool", "even": "bool",
    "lam_arg": "fn_i", "lam_add1": "fn_i", "lam_mul2": "fn_i", "lam_neg": "fn_i",
    "pred_ispos": "fn_b", "pred_isneg": "fn_b", "pred_even": "fn_b",
}
INT_UNIVERSE = (-2, -1, 0, 1, 2, 3)
LIST_CAP = 32
LIBRARY: list = []
ALLOW_LIB = True


class Fail(Exception):
    pass


def ev(t, env):
    k = t[0]
    if k == "LIB":
        return ev(instantiate(LIBRARY[t[1]]["pattern"], [ev(c, env) for c in t[2:]]), env)
    if k == "input":
        return env
    if k == "nil":
        return ()
    if k == "i0":
        return 0
    if k == "i1":
        return 1
    if k == "i2":
        return 2
    if k == "im1":
        return -1
    if k == "rev":
        return tuple(reversed(ev(t[1], env)))
    if k == "sort":
        return tuple(sorted(ev(t[1], env)))
    if k == "tl":
        x = ev(t[1], env)
        if not x:
            raise Fail("tl")
        return x[1:]
    if k == "dedupe":
        out = []
        for x in ev(t[1], env):
            if x not in out:
                out.append(x)
        return tuple(out)
    if k == "empty":
        return len(ev(t[1], env)) == 0
    if k == "singleton":
        return (ev(t[1], env),)
    if k == "cons":
        i, l = ev(t[1], env), ev(t[2], env)
        if len(l) >= LIST_CAP:
            raise Fail("long")
        return (i,) + l
    if k == "app":
        x, y = ev(t[1], env), ev(t[2], env)
        if len(x) + len(y) > LIST_CAP:
            raise Fail("long")
        return x + y
    if k == "map":
        return tuple(call(ev(t[1], env), x) for x in ev(t[2], env))
    if k == "filter":
        return tuple(x for x in ev(t[2], env) if call(ev(t[1], env), x))
    if k == "add1":
        return ev(t[1], env) + 1
    if k == "add2":
        return ev(t[1], env) + 2
    if k == "mul2":
        return ev(t[1], env) * 2
    if k == "ispos":
        return ev(t[1], env) > 0
    if k == "isneg":
        return ev(t[1], env) < 0
    if k == "even":
        return ev(t[1], env) % 2 == 0
    if k == "lam_arg":
        return ("arg0", 0)
    if k == "lam_add1":
        return ("+", 1)
    if k == "lam_mul2":
        return ("*", 2)
    if k == "lam_neg":
        return ("neg", 0)
    if k in ("pred_ispos", "pred_isneg", "pred_even"):
        return (k[5:], 0)
    raise Fail("unknown " + k)


def call(f, x):
    op, n = f
    if op == "arg0":
        return x
    if op == "+":
        return x + n
    if op == "*":
        return x * n
    if op == "neg":
        return -x
    if op == "ispos":
        return x > 0
    if op == "isneg":
        return x < 0
    if op == "even":
        return x % 2 == 0
    raise Fail("closure")


def size(t):
    n = 1
    for c in t[1:]:
        if isinstance(c, tuple):
            n += size(c)
    return n


def render(t):
    if t[0] == "LIB":
        return "L%d(" % t[1] + ",".join(render(c) for c in t[2:]) + ")"
    if len(t) == 1:
        return t[0]
    return t[0] + "(" + ",".join(render(c) for c in t[1:]) + ")"


def type_of(t):
    return RET[t[0]] if t[0] != "LIB" else "list"


def behaviour(t, inputs):
    typ = type_of(t)
    try:
        if typ == "list":
            return tuple(tuple(ev(t, tuple(x))) for x in inputs)
        if typ in ("int", "bool"):
            return (ev(t, tuple(inputs[0])),)
        clo = ev(t, ())
        return tuple(call(clo, x) for x in INT_UNIVERSE)
    except (Fail, RecursionError, ValueError, IndexError, OverflowError, TypeError):
        return None


# ------------------------------------------------------------------ enumeration
BY_RET = defaultdict(list)
for _p, _r in RET.items():
    BY_RET[_r].append(_p)


def enumerate_terms(inputs, budget, pool_cap):
    """Bottom-up cost-ordered enumeration, behaviour-deduplicated (two programs that
    agree on every example are the same program to the user; keep the smaller)."""
    table = {}
    by_type_size = defaultdict(lambda: defaultdict(list))
    expanded = [0]

    def offer(t):
        beh = behaviour(t, inputs)
        if beh is None:
            return
        key = (type_of(t), beh)
        if key in table:
            return
        table[key] = t
        expanded[0] += 1
        by_type_size[type_of(t)][size(t)].append(t)

    for p in BY_RET["list"] + BY_RET["int"] + BY_RET["fn_i"] + BY_RET["fn_b"]:
        offer((p,))
    if ALLOW_LIB:
        for i, r in enumerate(LIBRARY):
            offer(("LIB", i) if r["params"] == 0 else None) if r["params"] == 0 else None

    for target in range(2, budget + 1):
        made = []
        for prim, kids in SIG.items():
            if not kids:
                continue
            room = target - 1
            for split in distribute(room, len(kids)):
                pools, ok = [], True
                for ct, need in zip(kids, split):
                    pool = by_type_size[ct].get(need)
                    if not pool:
                        ok = False
                        break
                    pools.append(pool[:90])
                if not ok:
                    continue
                for combo in product(*pools):
                    made.append((prim,) + combo)
        for t in made:
            offer(t)
        if len(table) > pool_cap:
            break
    return table, expanded[0]


def distribute(room, k):
    if k == 1:
        if room >= 1:
            yield (room,)
        return
    for first in range(1, room - k + 2):
        for rest in distribute(room - first, k - 1):
            yield (first,) + rest


def solve(task, budget, pool_cap=40000):
    table, expanded = enumerate_terms([tuple(x) for x in task["inputs"]], budget, pool_cap)
    hits = [t for (typ, beh), t in table.items() if typ == "list" and beh == task["target"]]
    if not hits:
        return None, expanded
    return min(hits, key=size), expanded


def min_budget(task, cap=9, pool_cap=40000):
    """Smallest node budget at which the solver reaches the task.  None = never (<= cap)."""
    for b in range(2, cap + 1):
        sol, _ = solve(task, b, pool_cap)
        if sol is not None:
            return b, sol
    return None, None


# ------------------------------------------------------------------ library learning
def flatten(t, acc):
    acc.append(t)
    for c in t[1:]:
        if isinstance(c, tuple):
            flatten(c, acc)
    return acc


def anti_unify(a, b, holes):
    if a[0] == b[0] and len(a) == len(b):
        out = [a[0]]
        for i in range(1, len(a)):
            x, y = a[i], b[i]
            if isinstance(x, tuple) and isinstance(y, tuple):
                out.append(anti_unify(x, y, holes))
            else:
                out.append(make_hole(x, y, holes))
        return tuple(out)
    return make_hole(a, b, holes)


def make_hole(a, b, holes):
    for i, (x, y) in enumerate(holes):
        if repr(x) == repr(a) and repr(y) == repr(b):
            return ("HOLE", i)
    holes.append((a, b))
    return ("HOLE", len(holes) - 1)


def instantiate(p, args):
    if p[0] == "HOLE":
        return args[p[1]]
    return (p[0],) + tuple(instantiate(c, args) for c in p[1:])


def subpatterns(p):
    out = []

    def holes_of(u):
        if u[0] == "HOLE":
            return [u[1]]
        acc = []
        for c in u[1:]:
            if isinstance(c, tuple):
                acc += holes_of(c)
        return acc

    def walk(u):
        if u[0] == "HOLE":
            return
        hs = holes_of(u)
        if hs:
            out.append((u, max(hs) + 1))
        for c in u[1:]:
            if isinstance(c, tuple):
                walk(c)

    walk(p)
    return out


def generalise_input(t):
    if t[0] == "input":
        return ("HOLE", 0)
    return (t[0],) + tuple(generalise_input(c) for c in t[1:]) if len(t) > 1 else t


def learn_library(solutions, min_uses=1, max_lib=6, min_size=3, max_size=6):
    counts = {}
    for sol in solutions:
        sol = generalise_input(sol)
        uniq, seen = [], set()
        for s in flatten(sol, []):
            r = repr(s)
            if r not in seen:
                seen.add(r)
                uniq.append(s)
        for i in range(len(uniq)):
            for j in range(i + 1, len(uniq)):
                pat = anti_unify(uniq[i], uniq[j], [])
                for cand, nh in subpatterns(pat):
                    if nh != 1 or not (min_size <= size(cand) <= max_size):
                        continue
                    if cand[0] in ("HOLE", "input") and size(cand) < min_size:
                        continue
                    key = repr(cand)
                    rec = counts.get(key)
                    if rec is None:
                        counts[key] = [cand, nh, 1]
                    else:
                        rec[2] += 1
    scored = []
    for key, (cand, nh, c) in counts.items():
        gain = c * (size(cand) - 1) - (size(cand) + 1)
        if gain > 0 and c >= min_uses:
            scored.append((gain, cand, nh, c))
    scored.sort(key=lambda r: -r[0])
    return [{"pattern": c, "params": nh, "uses": u, "gain": g, "nodes": size(c),
             "render": render(c)} for g, c, nh, u in scored[:max_lib]]


# ------------------------------------------------------------------ tasks
# batch 0: shallow.  batch 1: needs depth from batch 0's shapes.
# batch 2: needs depth from batch 1's shapes.
def make_batches():
    b0 = [
        ("reverse",   [[3, 1, 2], [5], [2, 2]],          ("rev", ("input",))),
        ("sorted",    [[3, 1, 2], [5, 4], [9, 8, 7]],    ("sort", ("input",))),
        ("tail",      [[3, 1, 2], [5, 4], [9, 8, 7]],    ("tl", ("input",))),
        ("inc_all",   [[3, 1, 2], [5, 4], [0, 9]],       ("map", ("lam_add1",), ("input",))),
        ("positives", [[3, -1, 2], [-5, -4], [0, 9]],    ("filter", ("pred_ispos",), ("input",))),
        ("rev_sort",  [[3, 1, 2], [5, 4], [9, 8, 7]],    ("rev", ("sort", ("input",)))),
    ]
    b1 = [
        ("rev_sort_tail", [[3, 1, 2], [5, 4], [9, 8, 7]], ("tl", ("rev", ("sort", ("input",))))),
        ("sort_rev_tail", [[3, 1, 2], [5, 4], [9, 8, 7]], ("tl", ("sort", ("rev", ("input",))))),
        ("inc_then_tail", [[3, 1, 2], [5, 4], [0, 9]],    ("tl", ("map", ("lam_add1",), ("input",)))),
        ("pos_then_rev",  [[3, -1, 2], [-5, -4], [0, 9]], ("rev", ("filter", ("pred_ispos",), ("input",)))),
    ]
    b2 = [
        ("dup_rev_sort",  [[3, 1, 2], [5, 4], [9, 8, 7]], ("cons", ("i1",), ("rev", ("sort", ("input",))))),
        ("rev_sort_ded",  [[3, 1, 2], [2, 2], [9, 8, 7]], ("dedupe", ("rev", ("sort", ("input",))))),
        ("rev_sort_app",  [[3, 1, 2], [5, 4], [9, 8, 7]], ("app", ("rev", ("sort", ("input",))), ("rev", ("sort", ("input",))))),
    ]
    out = []
    for batch in (b0, b1, b2):
        rows = []
        for tid, inputs, sol in batch:
            tgt = behaviour(sol, [tuple(x) for x in inputs])
            if tgt is None:
                print("  skip (semantics):", tid)
                continue
            rows.append({"id": tid, "inputs": inputs, "target": tgt,
                         "sol": sol, "sol_nodes": size(sol)})
        out.append(rows)
    return out


def matches(t, pattern):
    """Does `t` contain an instance of a 1-hole pattern?"""
    n = 1 + max((h for h in _hole_ids(pattern)), default=-1)
    if n == 1:
        if pattern[0] != "HOLE" and t[0] == pattern[0] and len(t) == len(pattern):
            fixed_ok = all(
                (isinstance(t[i], tuple) and isinstance(pattern[i], tuple)
                 and matches_node(t[i], pattern[i]))
                for i in range(1, len(pattern)) if pattern[i][0] != "HOLE")
            if fixed_ok:
                return True
    for c in t[1:]:
        if isinstance(c, tuple) and matches(c, pattern):
            return True
    return False


def matches_node(t, p):
    if p[0] == "HOLE":
        return True
    if t[0] != p[0] or len(t) != len(p):
        return False
    return all(matches_node(t[i], p[i]) for i in range(1, len(p)))


def _hole_ids(p, acc=None):
    if acc is None:
        acc = []
    if p[0] == "HOLE":
        acc.append(p[1])
    for c in p[1:]:
        if isinstance(c, tuple):
            _hole_ids(c, acc)
    return acc


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=int, default=9, help="largest node budget tried per task")
    ap.add_argument("--budget", type=int, default=4, help="fixed budget for the timing arm")
    ap.add_argument("--json", default="")
    args = ap.parse_args(argv)

    batches = make_batches()
    t_start = time.time()
    report = {"schema": "LIBRARY_BUYS_DEPTH_PROBE_V1",
              "algebra_nodes": len(SIG), "library_kind": "Plotkin LGG, 1 hole, MDL-gated",
              "rounds": []}

    for rnd, batch in enumerate(batches):
        lib_snapshot = list(LIBRARY)
        rows = []
        for task in batch:
            ALLOW_LIB = False
            b_plain, _ = min_budget(task, args.cap)
            ALLOW_LIB = True
            b_lib, _ = min_budget(task, args.cap)
            t0 = time.time()
            sol_fixed, exp = solve(task, args.budget)
            dt = time.time() - t0
            rows.append({**{k: task[k] for k in ("id", "sol_nodes")},
                         "render_solution": render(task["sol"]),
                         "min_budget_primitives_only": b_plain,
                         "min_budget_with_library": (b_lib - 0) if b_lib else None,
                         "solved_at_fixed_budget": sol_fixed is not None,
                         "expanded_at_fixed_budget": exp,
                         "seconds": round(dt, 3)})
            print(f"  r{rnd} {task['id']:16s} nodes={task['sol_nodes']} "
                  f"budget_plain={b_plain} budget_lib={b_lib} "
                  f"fixed({args.budget})={sol_fixed is not None} expanded={exp}")
        report["rounds"].append({
            "round": rnd,
            "library_size_in": len(lib_snapshot),
            "library_in": [r["render"] for r in lib_snapshot],
            "tasks": rows,
        })
        # lifetime rule: an abstraction that never fired in this round is dropped
        if LIBRARY:
            used = set()
            for task in batch:
                for t in flatten(task["sol"], []):
                    for i in range(len(LIBRARY)):
                        if matches(task["sol"], LIBRARY[i]["pattern"]):
                            used.add(i)
            before = len(LIBRARY)
            keep = [r for i, r in enumerate(LIBRARY) if i in used]
            LIBRARY[:] = keep
            print(f"  -> lifetime check: {len(keep)}/{before} abstractions kept")

        # learn on this round's solutions and add what is new
        sols = [task["sol"] for task in batch]
        learned = learn_library(sols)
        added = []
        for r in learned:
            if r["render"] not in {x["render"] for x in LIBRARY}:
                LIBRARY.append(r)
                added.append(r)
        report["rounds"][-1]["learned"] = added
        print(f"  -> learned {len(added)} new abstractions, library now {len(LIBRARY)}")

    report["seconds"] = round(time.time() - t_start, 2)
    report["model_calls"] = 0
    report["parameters"] = 0
    print(json.dumps([{ "round": r["round"],
                        "library_in": r["library_in"],
                        "tasks": [{k: v for k, v in t.items() if k != "render_solution"}
                                  for t in r["tasks"]],
                        "learned": [x["render"] for x in r["learned"]]}
                      for r in report["rounds"]], indent=2))
    print("seconds", report["seconds"])
    if args.json:
        open(args.json, "w").write(json.dumps(report, indent=2) + "\n")
        print("wrote", args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
