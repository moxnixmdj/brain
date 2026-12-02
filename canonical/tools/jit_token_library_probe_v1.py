#!/usr/bin/env python3
"""jit_token_library_probe_v1 -- what a parameterless memory is worth in TOKENS.

Zero model calls, zero parameters, zero network. Pure Python + `ast` + `tokenize`.

Why tokens: inference cost is tokens, and the frontier's headline gains on hard
agentic benchmarks come from *carrying structure forward* (compaction / retained
context), not from more weights.  So the question that decides the architecture is:

    Can experience be stored as a library of parameterised shapes that is cheaper
    than the code it replaces, measured in tokens, including the cost of the library?

Two orders of generalisation, because they are not the same capability:
    first-order   a shape whose leaves are identifiers/literals (type only)
                  -> exact syntactic match, no notion of "the same name"
    higher-order  a shape with HOLEs bound by the program's own repeated subterms
                  -> `f(x)` and `f(y)` share one entry; this is the one that
                     transfers across programs and is what "JIT knowledge" means

Reported:
    k_tokens = corpus tokens / (rewritten corpus tokens + library tokens)
    charge    = library tokens counted once, and per-use call cost is 2
    use_rate  = abstractions that fire, and how many times
    seconds   = wall clock

A k <= 1 means the library is not a cheaper representation and should be deleted.
"""

from __future__ import annotations

import argparse
import ast
import glob
import io
import json
import os
import random
import sys
import time
import tokenize
from collections import defaultdict

CALL_COST = 2   # a library call `f(k)` is two tokens
HOLE_COST = 1   # a bound hole `k`
MIN_TOK = 4     # do not call a 4-token idiom an abstraction


def build_term(src: str, tree: ast.AST):
    """AST -> (kind, tokens, (children,)) where tokens is the token count in that
    node's source span, computed from tokenize positions (so it is what a tokenizer
    would actually pay)."""
    lines = src.splitlines(keepends=True)
    offsets = [0]
    for ln in lines:
        offsets.append(offsets[-1] + len(ln))
    try:
        tok_pos = [offsets[t.start[0] - 1] + t.start[1]
                   for t in tokenize.generate_tokens(io.StringIO(src).readline)
                   if t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT,
                                     tokenize.DEDENT, tokenize.ENDMARKER,
                                     tokenize.COMMENT)]
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return None
    if not tok_pos:
        return None
    import bisect

    def build(node):
        kids = [build(ch) for ch in ast.iter_child_nodes(node)]
        end = getattr(node, "end_col_offset", None)
        if end is not None:
            start = offsets[getattr(node, "lineno", 1) - 1] + getattr(node, "col_offset", 0)
            stop = offsets[getattr(node, "end_lineno", 1) - 1] + end
            i = bisect.bisect_left(tok_pos, start)
            j = bisect.bisect_left(tok_pos, stop)
            ntok = max(1, j - i)
        elif kids:
            # Module and friends have no span: they are their content
            ntok = sum(k[1] for k in kids)
        else:
            ntok = 1
        return (type(node).__name__, ntok, tuple(kids))

    return build(tree), len(tok_pos)


def tsize(t):
    return t[1]


def subtree_key(t):
    return (t[0], tuple(subtree_key(c) for c in t[2]))


def bind_holes(t):
    """Program-local repeated subterms (>= MIN_TOK tokens, seen twice) become holes.
    The hole binds whatever the program actually wrote there, so `f(x)` and `f(y)`
    are one shape -- this is the higher-order move, and it is what makes an entry
    learned in one program fire in another."""
    counts = defaultdict(int)
    for u in _preorder(t):
        if u[1] >= MIN_TOK:
            counts[subtree_key(u)] += 1
    order = {}
    for k in _preorder(t):
        key = subtree_key(k)
        if k[1] >= MIN_TOK and counts[key] >= 2 and key not in order:
            order[key] = len(order)

    def rewrite(u):
        key = subtree_key(u)
        if key in order:
            return ("HOLE", HOLE_COST, ())
        return (u[0], u[1], tuple(rewrite(c) for c in u[2]))

    return rewrite(t), order


def _preorder(t, acc=None):
    if acc is None:
        acc = []
    acc.append(t)
    for c in t[2]:
        _preorder(c, acc)
    return acc


def render(t, lim=90):
    if t[0] == "HOLE":
        return "k"
    if not t[2]:
        return t[0]
    s = t[0] + "(" + ",".join(render(c) for c in t[2]) + ")"
    return s[:lim]



def learn_library(corpus, iters, verbose=False):
    """Greedy MDL library learning over a token-weighted corpus.

    One iteration = pick the shape with the largest net token gain (uses x (shape - call
    cost) - shape), collapse every occurrence to a CALL of CALL_COST tokens, re-count.
    The library pays for itself inside the same objective, which is what stops it from
    learning a thousand private idioms.
    """
    counts = defaultdict(lambda: [0, 0])
    for b in corpus:
        for s_ in _preorder(b):
            if s_[1] >= MIN_TOK and s_[0] != "HOLE":
                key = subtree_key(s_)
                counts[key][0] += 1
                counts[key][1] = s_[1]
    names, curve, cur = [], [], list(corpus)
    for it in range(iters):
        best_key, best_gain, best_w = None, 0, 0
        for key, (c, w) in counts.items():
            if c < 2:
                continue
            gain = c * (w - CALL_COST) - w
            if gain > best_gain:
                best_key, best_gain, best_w = key, gain, w
        if best_key is None:
            break
        idx = len(names)
        names.append(best_key)
        uses = counts[best_key][0]
        cur = [_collapse(t, best_key, idx) for t in cur]
        curve.append({"iter": it, "abstraction": f"f{idx}", "tokens": best_w,
                      "uses": uses, "net_gain": best_gain,
                      "corpus_after": sum(x[1] for x in cur),
                      "shape": render(_rebuild(best_key))})
        if verbose:
            print(f"  it{it}: {curve[-1]['shape'][:58]:58s} tok={best_w:4d} "
                  f"uses={uses:4d} gain={best_gain:6d} corpus={curve[-1]['corpus_after']:,}")
        counts = defaultdict(lambda: [0, 0])
        for b in cur:
            for s_ in _preorder(b):
                if s_[1] >= MIN_TOK and s_[0] != "HOLE":
                    key = subtree_key(s_)
                    counts[key][0] += 1
                    counts[key][1] = s_[1]
    return curve, names, cur


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="canonical/runtime")
    ap.add_argument("--files", type=int, default=400)
    ap.add_argument("--iters", type=int, default=6)
    ap.add_argument("--max-tokens", type=int, default=250000)
    ap.add_argument("--train-frac", type=float, default=0.8)
    ap.add_argument("--json", default="")
    args = ap.parse_args(argv)

    t0 = time.time()
    paths = sorted(glob.glob(os.path.join(args.root, "**", "*.py"), recursive=True))
    random.Random(20261202).shuffle(paths)
    terms, kept, budget = [], [], args.max_tokens
    for p in paths:
        if len(kept) >= args.files or budget <= 0:
            break
        try:
            if os.path.getsize(p) > 40000:
                continue
            src = open(p, encoding="utf8", errors="ignore").read()
            tree = ast.parse(src)
        except Exception:
            continue
        t, ntok = build_term(src, tree)
        if t is None or t[1] > 40000:
            continue
        terms.append(t)
        kept.append(p)
        budget -= ntok
    corpus_tokens = sum(t[1] for t in terms)
    cut = int(len(terms) * args.train_frac)
    train_terms, held_terms = terms[:cut], terms[cut:]
    print(f"modules {len(terms)}  corpus tokens {corpus_tokens:,}  "
          f"train {len(train_terms)} held {len(held_terms)}")

    # higher-order view
    bound, holes_total, holes_used = [], 0, 0
    held_bound = []
    for t in terms:
        b, order = bind_holes(t)
        holes_total += len(order)
        holes_used += sum(1 for h in _preorder(b) if h[0] == "HOLE")
        if len(bound) >= 0:
            bound.append(b)
    bound_train, bound_held = bound[:cut], bound[cut:]
    print(f"program-local holes: {holes_total} distinct, {holes_used} uses "
          f"({holes_used / max(1, holes_total):.2f} uses per hole)")

    # candidate library entries: every bound subtree with >= MIN_TOK weight
    counts = defaultdict(lambda: [0, 0])
    for b in bound_train:
        for s in _preorder(b):
            if s[1] >= MIN_TOK and s[0] != "HOLE":
                key = subtree_key(s)
                counts[key][0] += 1
                counts[key][1] = s[1]   # token weight (holes weigh 1)

    curve, names, cur = learn_library(bound_train, args.iters, verbose=True)
    corpus_after = sum(x[1] for x in cur)
    lib_cost = sum(c["tokens"] for c in curve)

    # held-out transfer: apply the train library, no adaptation at all
    held_before = sum(t[1] for t in bound_held)
    held_after_terms = []
    for b in bound_held:
        x = b
        for i, key in enumerate(names):
            x = _collapse(x, key, i)
        held_after_terms.append(x)
    held_after = sum(x[1] for x in held_after_terms)
    k_held = held_before / (held_after + lib_cost) if held_after + lib_cost else 0.0
    k = corpus_tokens / (corpus_after + lib_cost) if corpus_after + lib_cost else 0
    out = {
        "schema": "JIT_TOKEN_LIBRARY_PROBE_V1",
        "corpus": {"root": args.root, "modules": len(terms), "tokens": corpus_tokens,
                   "program_local_holes": holes_total, "hole_uses": holes_used},
        "library": {"abstractions": len(curve), "tokens": lib_cost,
                    "corpus_after": corpus_after, "k_tokens": round(k, 4),
                    "curve": curve},
        "transfer": {"held_tokens": held_before, "held_after": held_after,
                     "k_on_held_out": round(k_held, 4),
                     "saved_tokens": held_before - held_after},
        "speed": {"seconds": round(time.time() - t0, 2)},
        "model_calls": 0, "parameters": 0, "network": 0,
    }
    print(json.dumps({kk: vv for kk, vv in out.items() if kk != "library"}, indent=2))
    print("k_tokens =", round(k, 4), " abstractions =", len(curve),
          " lib tokens =", lib_cost, " k_held =", round(k_held, 4),
          " held saved =", held_before - held_after)
    if args.json:
        open(args.json, "w").write(json.dumps(out, indent=2) + "\n")
        print("wrote", args.json)
    return 0


def _rebuild(key):
    if key[0] == "HOLE":
        return (key[0], HOLE_COST, ())
    return (key[0], key_weight(key), tuple(_rebuild(c) for c in key[1]))


def key_weight(key):
    if key[0] == "HOLE":
        return HOLE_COST
    return max(1, 1 + sum(key_weight(c) for c in key[1]))


def _collapse(t, key, idx):
    """Replace every occurrence of the template `key` by a library call of CALL_COST."""
    if t[0] == "HOLE":
        return t
    if subtree_key(t) == key:
        return ("CALL%d" % idx, CALL_COST, ())
    kids = tuple(_collapse(c, key, idx) for c in t[2])
    return (t[0], max(1, t[1] - sum(c[1] for c in t[2]) + sum(c[1] for c in kids)), kids)


if __name__ == "__main__":
    sys.exit(main())
