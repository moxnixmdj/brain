#!/usr/bin/env python3
"""jit_library_compression_probe_v1 -- does a parameterless library-learning kernel
actually make a system get faster the more it sees?

Zero model calls, zero stored parameters, zero network. Pure Python + `ast`.

The claim under test (the only claim that matters for "instant learning without a model"):

    A corpus of real programs contains reusable shapes.  Mining the least general
    repeated shape, charging the library its own size (MDL, no free lunch), and
    repeating, must shrink the corpus by a factor k > 1 -- and the library learned
    on one half of the world must shrink the other half, which was never seen.

If k <= 1 the whole "compression is the model" premise is false and should be deleted.
If transfer ratio is low the library is memorising, not abstracting.

Measured here on real modules from this repository (not fixtures, not designed data):

    k            = total corpus nodes before / (after + library cost)
    transfer     = held-out savings from the TRAIN library / savings from a library
                   learned on the held-out set itself  (1.0 = no memorisation)
    use_rate     = fraction of learned abstractions that fire in held-out code
    seconds      = wall clock, to keep the "insanely fast" claim falsifiable

Usage:
    python3 canonical/tools/jit_library_compression_probe_v1.py
    python3 canonical/tools/jit_library_compression_probe_v1.py --json out.json
"""

from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import json
import os
import random
import sys
import time
from functools import lru_cache

LEAF = ("L",)
MIN_SHAPE = 4        # do not call a 3-node idiom an abstraction
MAX_SHAPE = 25       # cap candidate size; bigger shapes are almost never reused
MIN_COUNT = 2        # an abstraction used once only makes the corpus bigger


def term_of(node: ast.AST) -> tuple:
    """AST -> canonical shape term.  Identifiers, literals and attribute names are
    abstracted to LEAF, so `f(x, 1)` and `g(y, 2)` share a shape.  This is Plotkin's
    least general generalisation applied top-down: keep the structure, drop the name."""
    kids = []
    for child in ast.iter_child_nodes(node):
        kids.append(term_of(child))
    return (type(node).__name__, tuple(kids))


@lru_cache(maxsize=None)
def size_of(t: tuple) -> int:
    if t is LEAF or (isinstance(t, tuple) and t and t[0] == "LIB"):
        return 1
    n = 1
    for c in t[1]:
        n += size_of(c)
    return n


def shapes(t: tuple, out: dict) -> None:
    """Count every subtree shape in [MIN_SHAPE, MAX_SHAPE] once per occurrence.
    A learned abstraction is atomic: it is never re-mined and its shape is never a
    candidate, which is what keeps the iteration monotone (no shape cycles)."""
    if t is LEAF or (isinstance(t, tuple) and t and t[0] == "LIB"):
        return
    n = size_of(t)
    if MIN_SHAPE <= n <= MAX_SHAPE:
        rec = out.get(t)
        if rec is None:
            out[t] = [1, n]
        else:
            rec[0] += 1
    for c in t[1]:
        shapes(c, out)


def rewrite(t: tuple, lib: dict) -> tuple:
    """Bottom-up: if this subtree is a learned abstraction, collapse it to 1 node."""
    if t is LEAF or (isinstance(t, tuple) and t and t[0] == "LIB"):
        return t
    hit = lib.get(t)
    if hit is not None:
        return ("LIB", hit)
    return (t[0], tuple(rewrite(c, lib) for c in t[1]))


def total(t: tuple) -> int:
    return size_of(t)


def learn(corpus: list[tuple], iters: int, verbose: bool = False):
    """Greedy MDL library learning: take the shape with the largest net saving,
    charge (size + 1) nodes for the abstraction itself, rewrite, repeat."""
    lib: dict = {}
    names: list[str] = []
    cur = list(corpus)
    curve = []
    for it in range(iters):
        counts: dict = {}
        for t in cur:
            shapes(t, counts)
        best, best_gain = None, 0
        for shape, (count, n) in counts.items():
            if count < MIN_COUNT:
                continue
            # each use turns n nodes into 1; the library entry costs n + 1
            gain = count * (n - 1) - (n + 1)
            if gain > best_gain:
                best, best_gain = shape, gain
        if best is None:
            break
        idx = len(names)
        names.append(f"f{idx}")
        lib[best] = idx
        cur = [rewrite(t, lib) for t in cur]
        curve.append({"iter": it, "abstraction": names[-1], "shape_nodes": size_of(best),
                      "uses": counts[best][0], "net_gain": best_gain,
                      "shape": render(best),
                      "corpus_after": sum(total(t) for t in cur)})
        if verbose:
            print(f"  it{it}: {names[-1]} nodes={size_of(best)} uses={counts[best][0]} "
                  f"gain={best_gain} corpus={curve[-1]['corpus_after']}")
    return lib, names, cur, curve


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="canonical/runtime")
    ap.add_argument("--files", type=int, default=700)
    ap.add_argument("--iters", type=int, default=8)
    ap.add_argument("--train-frac", type=float, default=0.8)
    ap.add_argument("--json", default="")
    args = ap.parse_args(argv)

    t0 = time.time()
    paths = sorted(glob.glob(os.path.join(args.root, "**", "*.py"), recursive=True))
    random.Random(20261202).shuffle(paths)
    terms, used, skipped = [], [], 0
    for p in paths:
        if len(terms) >= args.files:
            break
        try:
            if os.path.getsize(p) > 60000:
                skipped += 1
                continue
            src = open(p, encoding="utf8", errors="ignore").read()
            tree = ast.parse(src)
        except Exception:
            skipped += 1
            continue
        terms.append(term_of(tree))
        used.append(p)

    cut = int(len(terms) * args.train_frac)
    train, held = terms[:cut], terms[cut:]
    print(f"modules used {len(terms)} (skipped {skipped}); train {len(train)} held-out {len(held)}")

    before_train = sum(total(t) for t in train)
    before_held = sum(total(t) for t in held)
    lib, names, train_after, curve = learn(train, args.iters, verbose=True)
    train_after_nodes = sum(total(t) for t in train_after)
    lib_cost = sum(size_of(s) + 1 for s in lib)

    k_train = before_train / (train_after_nodes + lib_cost) if train_after_nodes + lib_cost else 0.0

    # held-out: apply the train library, no adaptation whatsoever
    held_after = [rewrite(t, lib) for t in held]
    held_after_nodes = sum(total(t) for t in held_after)
    held_gain = before_held - held_after_nodes
    used_abs = {n for t in held_after for n in _libs_in(t)}

    # upper bound: a library learned on the held-out set itself
    lib_h, names_h, held_own_after, _ = learn(held, args.iters)
    own_after = sum(total(t) for t in held_own_after)
    own_cost = sum(size_of(s) + 1 for s in lib_h)
    best_possible = before_held - own_after - own_cost
    transfer = (held_gain / best_possible) if best_possible > 0 else 0.0
    k_held = before_held / (held_after_nodes + lib_cost) if (held_after_nodes + lib_cost) else 0.0

    dt = time.time() - t0
    out = {
        "schema": "JIT_LIBRARY_COMPRESSION_PROBE_V1",
        "claim": "a parameterless kernel gets faster with experience; the library is the model",
        "corpus": {"root": args.root, "modules": len(terms), "train": len(train),
                   "held_out": len(held), "skipped": skipped,
                   "train_nodes": before_train, "held_nodes": before_held},
        "learned_on_train": {
            "abstractions": len(names), "library_nodes": lib_cost,
            "corpus_after": train_after_nodes,
            "k": round(k_train, 4),
            "curve": curve,
        },
        "transfer_to_unseen": {
            "held_saved_nodes": held_gain,
            "held_best_possible": best_possible,
            "transfer_ratio": round(transfer, 4),
            "k_on_held_out": round(k_held, 4),
            "abstractions_that_fire": len(used_abs),
            "use_rate": round(len(used_abs) / len(names), 4) if names else 0.0,
        },
        "speed": {"seconds": round(dt, 3), "modules_per_second": round(len(terms) / dt, 1)},
        "parameters": 0, "model_calls": 0, "network": 0,
        "digest": hashlib.sha256(json.dumps(names).encode()).hexdigest()[:16],
    }
    print(json.dumps({k: v for k, v in out.items() if k != "learned_on_train"}, indent=2))
    print("k(train) =", out["learned_on_train"]["k"],
          " abstractions =", len(names),
          " transfer =", out["transfer_to_unseen"]["transfer_ratio"],
          " k(held) =", out["transfer_to_unseen"]["k_on_held_out"],
          " seconds =", out["speed"]["seconds"])
    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        open(args.json, "w", encoding="utf8").write(json.dumps(out, indent=2) + "\n")
        print("wrote", args.json)
    return 0


def render(t: tuple, depth: int = 0) -> str:
    """A shape as a lambda term: LEAF -> _.  Used only for the report."""
    if t is LEAF:
        return "_"
    if t[0] == "LIB":
        return f"${t[1]}"
    if not t[1]:
        return t[0] + "()"
    return t[0] + "(" + ", ".join(render(c, depth + 1) for c in t[1]) + ")"


def _libs_in(t, acc=None):
    if acc is None:
        acc = set()
    if t == LEAF:
        return acc
    if t[0] == "LIB":
        acc.add(t[1])
        return acc
    for c in t[1]:
        _libs_in(c, acc)
    return acc


if __name__ == "__main__":
    sys.exit(main())
