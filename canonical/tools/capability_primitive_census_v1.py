#!/usr/bin/env python3
"""capability_primitive_census_v1 -- how many parts does the machine actually have,
and which of them are load-bearing?

Zero model calls, zero parameters, zero network.

Question this answers, and nothing else:
    The registry advertises N capabilities.  If the substrate were "one root and N
    adapters", how many distinct *mechanisms* would sit at the leaves, and how many
    of the registered capabilities does anything else depend on?

Two numbers decide what to delete:
    leaf_mechanisms      distinct substrate modules (adapter_path) behind the registry
    load_bearing         capabilities that appear in another row's `requires`
    unreachable_requires requires-predicates with no provider in any row
    orphans              registered capabilities nothing requires and that require
                         nothing (a `count` that would go up if you duplicated them)

An architecture with 1,000 adapters over 40 mechanisms is not 1,000 parts.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict

REG = "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", default=REG)
    ap.add_argument("--json", default="")
    args = ap.parse_args(argv)

    d = json.load(open(args.registry, encoding="utf8"))
    rows = d.get("capabilities", d)
    ids = set(rows)

    provides = defaultdict(list)          # provided predicate -> rows
    requires = defaultdict(list)          # required predicate -> rows
    adapters = Counter()
    adapter_capabilities = defaultdict(list)
    keywords = Counter()
    effects = Counter()

    for cid, r in rows.items():
        for p in r.get("provides", []):
            provides[p].append(cid)
        for q in r.get("requires", []):
            requires[q].append(cid)
        src = r.get("source", {})
        ap_ = src.get("adapter_path") or r.get("adapter_module") or "<none>"
        adapters[ap_] += 1
        adapter_capabilities[ap_].append(cid)
        for k in r.get("keywords", []):
            keywords[k] += 1
        effects[r.get("effect", r.get("confined_effect", "<none>"))] += 1

    load_bearing = [cid for cid in ids if cid in requires]
    orphans = [cid for cid, r in rows.items()
               if not r.get("requires") and cid not in requires]
    unreachable = sorted(q for q in requires if q not in provides and q not in ids)

    missing_receipt = []
    for cid, r in rows.items():
        vp = r.get("verification", {}).get("receipt_path")
        if vp and not os.path.exists(vp):
            missing_receipt.append((cid, vp))

    out = {
        "schema": "CAPABILITY_PRIMITIVE_CENSUS_V1",
        "registry": args.registry,
        "registered_capabilities": len(ids),
        "leaf_mechanisms": len(adapters),
        "capabilities_per_mechanism_mean": round(len(ids) / max(1, len(adapters)), 2),
        "load_bearing": len(load_bearing),
        "orphans": len(orphans),
        "unreachable_requires": len(unreachable),
        "missing_verification_receipt": len(missing_receipt),
        "distinct_keywords": len(keywords),
        "top_keywords": keywords.most_common(12),
        "top_mechanisms": adapters.most_common(15),
        "orphan_ids": orphans[:40],
        "unreachable_require_samples": unreachable[:15],
        "missing_receipt_samples": missing_receipt[:10],
        "claim": "a part is a mechanism, not a row; count mechanisms, not adapters",
        "model_calls": 0, "parameters": 0, "network": 0,
    }
    print(json.dumps(out, indent=2))
    if args.json:
        open(args.json, "w").write(json.dumps(out, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
