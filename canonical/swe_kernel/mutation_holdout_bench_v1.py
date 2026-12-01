"""Hold-out measurement: how much of the real bug distribution does the edit set cover?

Why this file exists
--------------------
`minimal_edit_repair_v1` repaired 4/4 real historical fixtures. That is n=4 and the
fixtures are in the tree, so it proves the engine works, not that it generalizes. Any
number that comes from bugs we chose is a number we can accidentally fit.

This harness removes the choice. It takes **real functions out of this repository**,
injects a mutation drawn by a seeded RNG from the closed operator set, deletes the
original, and asks the engine to recover behaviour that passes the function's own
observed input/output pairs. Nothing about the bug is chosen by hand and the engine is
never told where it is.

What the number means
---------------------
`single_edit_repair_rate` is the fraction of *single-operator mutants* the engine
recovers. It is an upper bound on the share of real bugs a minimal-edit search can
reach, because real bugs also include missing statements, missing branches,
restructuring, and type-contract changes, which are not single-operator edits.

That is the honest reading: this is a **coverage** measurement of the operator set, not
a benchmark score, and it is reported with the shapes it structurally cannot reach.
"""
from __future__ import annotations

import ast
import io
import json
import pathlib
import random
import signal
import sys
import tempfile
import tokenize
import time
from dataclasses import dataclass
from typing import Any, Iterable

from canonical.swe_kernel.minimal_edit_repair_v1 import (
    BINOP_SIBLINGS,
    BOOLOP_SIBLINGS,
    CMP_SIBLINGS,
    repair,
)

SCHEMA = "BRAIN_MUTATION_HOLDOUT_BENCH_V1"

_MUTATION_KINDS = ("cmp", "const", "binop", "boolop")


@dataclass
class CaseResult:
    case: str
    kind: str
    repaired: bool
    status: str
    attempts: int
    elapsed_ms: float


def _prelude(tree: ast.Module) -> str:
    """The module's own import statements, so a harvested function can execute.

    Real functions read module-level names (`math`, `re`, `pathlib`). Dropping them
    would make the harness unrepresentative; keeping the whole module would make it
    unimportable. The imports are the minimal prefix that resolves the function.
    """
    lines: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            try:
                seg = ast.unparse(node)
            except Exception:
                continue
            lines.append(seg)
        elif isinstance(node, ast.Assign) and all(
                isinstance(t, ast.Name) for t in node.targets):
            try:
                value = ast.literal_eval(node.value)
            except Exception:
                continue
            names = [t.id for t in node.targets if isinstance(t, ast.Name)]
            lines.append(f"{', '.join(names)} = {value!r}")
    return "\n".join(lines)


def _harvest(paths: Iterable[pathlib.Path], *, min_lines: int = 3,
             max_lines: int = 60) -> list[tuple[str, str, str, str]]:
    """(module_name, function_name, source) for self-contained, pure, small functions.

    Self-contained means: every name it reads is a parameter, a local, a builtin, or a
    module-level import that resolves — otherwise the harness cannot execute it and it
    would be measuring the harness.
    """
    import builtins
    allowed = set(dir(builtins))
    out: list[tuple[str, str, str, str]] = []
    for path in paths:
        try:
            src = path.read_text(encoding="utf-8")
            tree = ast.parse(src)
        except Exception:
            continue
        prelude = _prelude(tree)
        imported: set[str] = set()
        for line in prelude.splitlines():
            ns: dict = {}
            try:
                exec(compile(line, "<prelude>", "exec"), ns)
            except Exception:
                continue
            imported |= {k for k in ns if not k.startswith("__")}
        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            if node.decorator_list or node.name.startswith("_"):
                continue
            try:
                chunk = ast.get_source_segment(src, node)
            except Exception:
                continue
            if not chunk:
                continue
            n = len(chunk.splitlines())
            if not (min_lines <= n <= max_lines):
                continue
            params = {a.arg for a in node.args.args} | {a.arg for a in node.args.kwonlyargs}
            locals_ = {t.id for t in ast.walk(node) if isinstance(t, ast.Name)
                       and isinstance(t.ctx, ast.Store)}
            # `import x` and `from m import y` bind names without an ast.Name Store;
            # a function that imports its own dependency is self-contained.
            for sub in ast.walk(node):
                if isinstance(sub, (ast.Import, ast.ImportFrom)):
                    for alias in sub.names:
                        bound = alias.asname or alias.name.split(".")[0]
                        locals_.add(bound)
            reads = {t.id for t in ast.walk(node) if isinstance(t, ast.Name)
                     and isinstance(t.ctx, ast.Load)}
            free = reads - params - locals_ - allowed
            if free - imported:
                continue  # reads a global that is neither imported nor assigned
            if not any(isinstance(t, (ast.Compare, ast.BinOp, ast.BoolOp))
                       for t in ast.walk(node)):
                continue  # no mutable site: the mutant set would be empty
            # Only signatures a typed pool can actually call: int/str/bool/float or
            # unannotated with arithmetic use. A `Mapping`/`Callable` parameter cannot be
            # synthesised here, and pretending otherwise makes every mutant look
            # equivalent, which would overstate the repair rate.
            SAMPLEABLE = {"int", "str", "bool", "float", "bytes", "None", ""}
            anns = [(a.annotation, a.arg) for a in node.args.args if a.arg not in ("self", "cls")]
            if node.args.vararg or node.args.kwarg:
                continue
            if not all(ast.unparse(a) in SAMPLEABLE for a, _ in anns if a is not None):
                continue
            if len(anns) > 3 or not anns:
                continue
            if not any(isinstance(t, ast.Return) for t in ast.walk(node)):
                continue
            out.append((path.stem, node.name, prelude + '\n' + chunk, prelude))
    return out


def _mutate(source: str, rng: random.Random) -> tuple[str, str] | None:
    """One random mutation at one random mutable site. Returns (mutant, description)."""
    tree = ast.parse(source)
    sites: list[tuple[str, int, ast.AST]] = []
    for idx, node in enumerate(ast.walk(tree)):
        if isinstance(node, ast.Compare) and node.ops:
            if type(node.ops[0]).__name__ in CMP_SIBLINGS:
                sites.append(("cmp", idx, node))
        elif isinstance(node, ast.Constant) and isinstance(node.value, int) \
                and not isinstance(node.value, bool):
            sites.append(("const", idx, node))
        elif isinstance(node, ast.BinOp) and type(node.op).__name__ in BINOP_SIBLINGS:
            sites.append(("binop", idx, node))
        elif isinstance(node, ast.BoolOp) and type(node.op).__name__ in BOOLOP_SIBLINGS:
            sites.append(("boolop", idx, node))
    if not sites:
        return None
    kind, idx, _ = rng.choice(sites)
    nodes = list(ast.walk(tree))
    target = nodes[idx]
    if kind == "cmp":
        sib = rng.choice(CMP_SIBLINGS[type(target.ops[0]).__name__])
        target.ops[0] = sib()
        desc = f"cmp:{sib.__name__}"
    elif kind == "const":
        delta = rng.choice((-1, 1, 2))
        target.value = target.value + delta
        desc = f"const:{delta:+d}"
    elif kind == "binop":
        sib = rng.choice(BINOP_SIBLINGS[type(target.op).__name__])
        target.op = sib()
        desc = f"binop:{sib.__name__}"
    else:
        sib = rng.choice(BOOLOP_SIBLINGS[type(target.op).__name__])
        target.op = sib()
        desc = f"boolop:{sib.__name__}"
    ast.fix_missing_locations(tree)
    return ast.unparse(tree), desc


def _param_pool(node: ast.FunctionDef) -> list[list[Any]]:
    """A per-parameter value pool inferred from the annotation and from how it is used.

    A hidden test that never reaches the mutated line proves nothing, so the pool has to
    be typed enough to get inside the function. The pool is the *test author's* knowledge;
    the engine still receives only the failing test and never the site.
    """
    ints = [n.value for n in ast.walk(node)
            if isinstance(n, ast.Constant) and isinstance(n.value, int)
            and not isinstance(n.value, bool)
            and abs(n.value) < 10 ** 6]
    # Rank candidates by proximity to a constant the function actually uses: a mutation
    # of `x > 100` is only witnessed by an input that straddles 100.
    cand: list[int] = [0, 1, -1, 2, 3]
    for v in ints:
        for d in (-2, -1, 0, 1, 2):
            cand.append(v + d)
    int_pool: list[int] = []
    for v in cand:
        if v not in int_pool and abs(v) < 10 ** 9:
            int_pool.append(v)
    int_pool = int_pool[:24] or [0, 1]
    # sequences must be able to carry an element the function compares against
    seq_pool: list[Any] = [[], [0], [1], [1, 2], [1, 2, 3], [1, 2, 3, 4],
                           [1, 2, 3, 4, 5], list(range(6)), list(range(7))]
    for v in ints[:4]:
        seq_pool.append([v])
        seq_pool.append([v - 1, v, v + 1])
    str_pool = ["", "a", "ab", "abc", "abcd", "abcde", "abcdef", "0", "1", "1,2,3",
                "  x  ", "a,b", "A", "aA", "aaa", "x" * 9]
    dict_pool: list[Any] = [{}, {"a": 1}, {"a": 1, "b": 2}]
    _ = dict_pool

    args = [a for a in node.args.args if a.arg not in ("self", "cls")]
    defaults = node.args.defaults
    pools: list[list[Any]] = []
    for i, a in enumerate(args):
        ann = ast.unparse(a.annotation) if a.annotation is not None else ""
        # a default literal tells us the expected type directly
        try:
            offset = len(args) - len(defaults)
            default_value = ast.literal_eval(defaults[i - offset]) if i >= offset else None
        except Exception:
            default_value = None
        if "int" in ann:
            pools.append(int_pool)
        elif "str" in ann:
            pools.append(str_pool)
        elif "list" in ann or "Sequence" in ann or "Iterable" in ann:
            pools.append(seq_pool)
        elif "dict" in ann or "Mapping" in ann:
            pools.append(dict_pool)
        elif "bool" in ann:
            pools.append([True, False])
        elif default_value is not None:
            pools.append([default_value, *([default_value] * 0)])
        else:
            # unannotated: the usage decides. Arithmetic/len/index -> int or sequence.
            used_len = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                           and n.func.id == "len" and isinstance(n.args[0], ast.Name)
                           and n.args[0].id == a.arg for n in ast.walk(node))
            pools.append(int_pool if used_len else int_pool + seq_pool[:2] + str_pool[:2])
    return pools


def _probe_points(function_source: str, rng: random.Random, n: int = 400
                  ) -> list[tuple[tuple, str]]:
    """Cartesian-ish sample of typed inputs, deterministic under the seed."""
    tree = ast.parse(function_source)
    node = next(x for x in tree.body if isinstance(x, ast.FunctionDef))
    pools = _param_pool(node)
    if not pools:
        return []
    points: list[tuple] = []
    # exhaustive over the first two parameters, sampled beyond that
    import itertools
    head = pools[:2]
    tail = pools[2:]
    for combo in itertools.product(*head):
        if tail:
            for _ in range(6):
                points.append(tuple(combo) + tuple(rng.choice(t) for t in tail))
        else:
            points.append(tuple(combo))
    rng.shuffle(points)
    return [(p, repr(p)) for p in points[:n]]


_PROXY = r'''
import json, sys, pathlib
payload = json.loads(sys.stdin.read())
ns = {}
exec(compile(payload["source"], "<fn>", "exec"), ns)
fn = ns[payload["name"]]
out = []
for args in payload["points"]:
    try:
        out.append(["ok", repr(fn(*args))])
    except Exception as exc:
        out.append(["err", type(exc).__name__])
print(json.dumps(out))
'''


def _behaviour(source: str, name: str, points: list[tuple]) -> list[list[str]] | None:
    import subprocess
    payload = json.dumps({"source": source, "name": name, "points": points})
    try:
        p = subprocess.run([sys.executable, "-c", _PROXY], input=payload,
                           capture_output=True, text=True, timeout=20)
        if p.returncode != 0:
            return None
        return json.loads(p.stdout)
    except Exception:
        return None


def run_holdout(seed: int = 20261201, limit: int = 80,
                roots: tuple[str, ...] = ("canonical/swe_kernel", "canonical/runtime/bound_capabilities"),
                max_attempts: int = 220) -> dict[str, Any]:
    rng = random.Random(seed)
    repo = pathlib.Path(__file__).resolve().parents[2]
    paths: list[pathlib.Path] = []
    for r in roots:
        paths.extend(sorted((repo / r).glob("*.py"))[:400])
    harvested = _harvest(paths)
    rng.shuffle(harvested)          # the sample is the RNG's, not ours
    harvested = harvested[:limit * 3]

    results: list[CaseResult] = []
    unprobeable = 0
    reasons: dict[str, int] = {"behaviour_unserialisable": 0,
                               "all_points_raise": 0, "no_witness_in_pool": 0}
    for module_name, fname, src, _prelude_src in harvested:
        if len(results) >= limit:
            break
        mutated = _mutate(src, rng)
        if not mutated:
            continue
        mutant, desc = mutated
        original_b = mutant_b = None
        for _round in range(3):
            points = [p for p, _ in _probe_points(src, rng)]
            original_b = _behaviour(src, fname, points)
            mutant_b = _behaviour(mutant, fname, points)
            if original_b is None or mutant_b is None:
                break
            if original_b != mutant_b:
                break
        if original_b is None or mutant_b is None:
            unprobeable += 1
            reasons["behaviour_unserialisable"] += 1
            continue
        if original_b == mutant_b:
            all_err = all(v[0] == "err" for v in original_b)
            reasons["all_points_raise" if all_err else "no_witness_in_pool"] += 1
            # The typed pool never reaches the mutated site. That is a limit of the
            # harness, not evidence the bug is harmless; count it separately and do not
            # let it improve or damage the repair rate.
            unprobeable += 1
            continue

        with tempfile.TemporaryDirectory(prefix="holdout_") as td:
            root = pathlib.Path(td)
            (root / "pkg").mkdir()
            (root / "pkg" / "__init__.py").write_text("")
            (root / "pkg" / "target.py").write_text(mutant)
            (root / "tests").mkdir()
            (root / "tests" / "__init__.py").write_text("")
            oracle = [(list(a), b) for a, b in zip(points, original_b)]
            (root / "tests" / "test_oracle.py").write_text(
                "from pkg.target import %s\n"
                "import json, pathlib\n"
                "ORACLE = json.loads(pathlib.Path(__file__).with_suffix('.json').read_text())\n"
                "def test_behaviour():\n"
                "    for args, expected in ORACLE:\n"
                "        try:\n"
                "            got = ['ok', repr(%s(*args))]\n"
                "        except Exception as exc:\n"
                "            got = ['err', type(exc).__name__]\n"
                "        assert got == expected, (args, got, expected)\n"
                % (fname, fname))
            (root / "tests" / "test_oracle.json").write_text(json.dumps(oracle))

            r = repair(root=root, module_path="pkg/target.py",
                       test_path="tests/test_oracle.py", test_func="test_behaviour",
                       function_names=[fname], max_attempts=max_attempts)
            if r.status in ("MODULE_IMPORT_FAILS", "TEST_IMPORT_FAILS", "NO_SUCH_TEST"):
                # The harvested function does not stand alone in a synthetic module. That
                # is the harness's limitation; scoring it as a repair failure would
                # understate the engine.
                unprobeable += 1
                continue
            results.append(CaseResult(
                case=f"{module_name}.{fname}", kind=desc.split(":")[0],
                repaired=r.repaired, status=r.status, attempts=r.attempts,
                elapsed_ms=r.elapsed_ms))

    n = len(results)
    repaired = sum(1 for r in results if r.repaired)
    by_kind: dict[str, list[bool]] = {}
    for r in results:
        by_kind.setdefault(r.kind, []).append(r.repaired)
    latencies = sorted(r.elapsed_ms for r in results)
    return {
        "schema": SCHEMA,
        "seed": seed,
        "cases_measured": n,
        "mutants_unprobeable_by_harness": unprobeable,
        "probe_coverage": round(n / (n + unprobeable), 4) if (n + unprobeable) else None,
        "unprobeable_reasons": reasons,
        "single_edit_repair_rate": round(repaired / n, 4) if n else None,
        "repaired": repaired,
        "by_kind": {k: f"{sum(v)}/{len(v)}" for k, v in sorted(by_kind.items())},
        "latency_ms": {
            "median": round(latencies[len(latencies) // 2], 1) if latencies else None,
            "p90": round(latencies[int(len(latencies) * 0.9)], 1) if latencies else None,
            "max": round(latencies[-1], 1) if latencies else None,
        },
        "model_calls": 0,
        "non_claims": [
            "SINGLE_OPERATOR_MUTANTS_ONLY__NOT_A_BENCHMARK_SCORE",
            "UPPER_BOUND_ON_REAL_BUG_SHARE__MISSING_STATEMENT_AND_CONTRACT_BUGS_EXCLUDED",
            "FUNCTIONS_HARVESTED_FROM_THIS_REPO__NOT_AN_EXTERNAL_CORPUS",
        ],
        "failures": [r.__dict__ for r in results if not r.repaired][:20],
    }


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=20261201)
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--out", type=str, default="")
    ap.add_argument("--roots", type=str, default="")
    a = ap.parse_args()
    t0 = time.monotonic()
    kw = {}
    if a.roots:
        kw["roots"] = tuple(r for r in a.roots.split(",") if r)
    report = run_holdout(seed=a.seed, limit=a.limit, **kw)
    report["wall_s"] = round(time.monotonic() - t0, 1)
    text = json.dumps(report, indent=1)
    print(text)
    if a.out:
        pathlib.Path(a.out).write_text(text)
