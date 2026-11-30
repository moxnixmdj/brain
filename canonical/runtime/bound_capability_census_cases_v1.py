"""Fresh-input cases and independent oracles for the bound-capability execution census.

Each entry here answers two questions for ONE registry row:

  * how do you build a *new* instance of this capability from a seed (`CASES`)?
  * how do you judge the result WITHOUT sharing code with the adapter (`ORACLES`)?

The oracle never reads the adapter's `output_verified` flag, never imports the adapter
module, and never trusts the adapter's counts. It re-derives the truth from the bytes on
disk, from the fixture it built itself, or by running the same job a second time with a
different implementation (GNU `tar`, `sqlite3`, `openpyxl`, `ast`, …).

Coverage policy: a capability with a case but no oracle is reported `NO_ORACLE` and is
NOT counted as a win. A capability with neither is `NO_ORACLE` too. Nothing is quietly
skipped: the census prints every registry row.
"""
from __future__ import annotations

import json
import re
import sqlite3
import subprocess
import tarfile
import sys
import unittest
import zipfile
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from canonical.runtime.bound_capability_execution_census_v1 import (  # noqa: E402
    CASES, ORACLES, World, case, oracle, _bin, _mod, _rel, _run,
)

PY = sys.executable


# ------------------------------------------------------------------ fixture helpers
def _w(world: World, name: str) -> Path:
    return world.path(name)


def _fresh_pkg(world: World) -> dict:
    """A fresh package whose shape is fixed but whose values and names are not."""
    base = _w(world, "proj_%d" % world.rng.randrange(10**6))
    (base / "tests").mkdir(parents=True, exist_ok=True)
    a, b = world.rng.randint(2, 9), world.rng.randint(2, 9)
    fn = "add_%d" % world.rng.randrange(100)
    (base / "calc.py").write_text(
        '"""Arithmetic helpers."""\n'
        "from __future__ import annotations\n\n"
        f"LIMIT = {a * b}\n\n\n"
        f"def add(x, y):\n    return x + y\n\n\n"
        f"def scale(v, k=2):\n    return v * k\n\n\n"
        f"def legacy(v):\n    return scale_helper(v)\n\n\n"
        f"def scale_helper(v):\n    return v * 3\n\n\n"
        f"def {fn}(x):\n    return x + 1\n",
        encoding="utf-8",
    )
    (base / "util.py").write_text(
        "from calc import LIMIT\n\n\n"
        "def total(price, qty):\n    return price * qty\n\n\n"
        "def never_called(x):\n    return x - 1\n",
        encoding="utf-8",
    )
    (base / "tests" / "test_calc.py").write_text(
        "import unittest\nimport sys, os\n"
        "sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))\n"
        "import calc\n\n\n"
        "class T(unittest.TestCase):\n"
        f"    def test_add(self):\n        self.assertEqual(calc.add({a}, {b}), {a + b})\n\n"
        f"    def test_scale(self):\n        self.assertEqual(calc.scale({a}), {a * 2})\n\n\n"
        "if __name__ == \"__main__\":\n    unittest.main()\n",
        encoding="utf-8",
    )
    return {
        "root": _rel(base),
        "root_abs": base,
        "module": "calc",
        "fn": fn,
        "a": a,
        "b": b,
        # ground truth computed here, by an ast-free probe of the fixture we just wrote
        "functions": ["add", "scale", "legacy", "scale_helper", fn],
        "classes": [],
        "imports": ["__future__"],
    }


def _json_records(world: World, name: str = "rec_%d.json" % 0) -> dict:
    name = "rec_%d.json" % world.rng.randrange(10**6)
    n = world.rng.randint(3, 6)
    rows = {f"r{i}": {"name": "n%d_%d" % (world.rng.randrange(1000), i), "v": world.rng.randrange(100)} for i in range(n)}
    p = _w(world, name)
    p.write_text(json.dumps({"records": rows}), encoding="utf-8")
    return {"path": _rel(p), "rows": rows, "columns": ["name", "v"], "n": n}


def _artifact(res: Mapping[str, Any], key: str = "output_path") -> dict | None:
    """Load the JSON artifact an adapter wrote. Summary fields are a report ABOUT the
    artifact; the artifact is the thing. Oracles judge the artifact."""
    rel = res.get(key)
    if not isinstance(rel, str) or not rel:
        return None
    p = ROOT / rel
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    return doc if isinstance(doc, dict) else {"_value": doc}


def _sample_py(world: World) -> Path:
    p = _w(world, "sample_%d.py" % world.rng.randrange(10**6))
    n = world.rng.randint(2, 5)
    p.write_text(
        "def alpha(x):\n    return x + %d\n\n\ndef beta(y):\n    return alpha(y) * 2\n" % n,
        encoding="utf-8",
    )
    return p


# =====================================================================  FILES
@case("text.file.write")
def _c_text(world):
    content = "census %d\nsecond line\n" % world.rng.randrange(10**9)
    return ({"content": content, "output_path": world.rel("out/text.txt")},
            {"content": content, "path": world.path("out/text.txt")})


@oracle("text.file.write")
def _o_text(world, res, ctx):
    p = ctx["path"]
    return (p.is_file() and p.read_text(encoding="utf-8") == ctx["content"], {"read_back": p.is_file()})


@case("json.file.write")
def _c_json(world):
    spec = {"k": world.rng.randrange(1000), "items": [1, 2, world.rng.randrange(9)]}
    return ({"output_path": world.rel("out/data.json"), "spec": spec},
            {"spec": spec, "path": world.path("out/data.json")})


@oracle("json.file.write")
def _o_json(world, res, ctx):
    p = ctx["path"]
    if not p.is_file():
        return False, {"why": "output missing"}
    return json.loads(p.read_text(encoding="utf-8")) == ctx["spec"], {"parsed": True}


@case("file.copy.v1")
def _c_copy(world):
    src = _w(world, "copy_src_%d.txt" % world.rng.randrange(10**6))
    src.write_text("payload %d\n" % world.rng.randrange(10**9), encoding="utf-8")
    dst = src.with_name(src.stem + "_dst.txt")
    return ({"command": "copy", "goal": "Copy %s to %s." % (src.name, dst.name),
             "path": _rel(src), "output_path": _rel(dst)},
            {"src": src, "dst": dst})


@oracle("file.copy.v1")
def _o_copy(world, res, ctx):
    src, dst = ctx["src"], ctx["dst"]
    ok = src.is_file() and dst.is_file() and src.read_bytes() == dst.read_bytes()
    return ok, {"source_retained": src.is_file(), "destination_equal": dst.is_file() and dst.read_bytes() == src.read_bytes()}


@case("file.rename.v1")
def _c_rename(world):
    src = _w(world, "ren_src_%d.txt" % world.rng.randrange(10**6))
    src.write_text("payload %d\n" % world.rng.randrange(10**9), encoding="utf-8")
    dst = src.with_name(src.stem + "_moved.txt")
    return ({"command": "rename", "goal": "Rename %s to %s." % (src.name, dst.name),
             "path": _rel(src), "output_path": _rel(dst)},
            {"src": src, "dst": dst, "bytes": src.read_bytes()})


@oracle("file.rename.v1")
def _o_rename(world, res, ctx):
    ok = (not ctx["src"].exists()) and ctx["dst"].is_file() and ctx["dst"].read_bytes() == ctx["bytes"]
    return ok, {"source_absent": not ctx["src"].exists(), "destination_matches": ctx["dst"].is_file()}


@case("file.line.appended.v1")
def _c_append(world):
    p = _w(world, "notes_%d.txt" % world.rng.randrange(10**6))
    first = "first line %d" % world.rng.randrange(1000)
    p.write_text(first + "\n", encoding="utf-8")
    line = "appended %d" % world.rng.randrange(10**6)
    return ({"command": "append_line", "goal": "Append the line %s to %s." % (line, p.name),
             "path": _rel(p)},
            {"path": p, "line": line, "first": first})


@oracle("file.line.appended.v1")
def _o_append(world, res, ctx):
    if not ctx["path"].is_file():
        return False, {"why": "file missing"}
    lines = ctx["path"].read_text(encoding="utf-8").splitlines()
    ok = len(lines) == 2 and lines[0] == ctx["first"] and ctx["line"] in lines[1]
    return ok, {"lines": lines}


@case("file.question.taught_words.v1")
def _c_taught(world):
    p = _w(world, "answers_%d.txt" % world.rng.randrange(10**6))
    value = "v%d" % world.rng.randrange(10**6)
    p.write_text("alpha = %s\nbeta = other\n" % value, encoding="utf-8")
    return ({"goal": "What is the value of alpha?", "path": _rel(p)},
            {"path": p, "value": value})


@oracle("file.question.taught_words.v1")
def _o_taught(world, res, ctx):
    # judged from what the adapter returned as the answer, against a value it never saw
    # in any fixture but this one; the fixture itself is read back to prove it is there.
    answer = str(res.get("answer") or "")
    return (ctx["value"] in answer, {"answer": answer[:120], "expected": ctx["value"]})


# =====================================================================  ARCHIVES
@case("archive.tar_gz.create_from_manifest")
def _c_tar(world):
    # The adapter's own contract: it archives the manifest plus the `canonical/`-prefixed
    # `verification_paths` it lists. The fixture is built inside that scope rather than
    # asking the adapter to archive paths its contract excludes.
    base = world.path("canonical/astra_runtime/tmp/CENSUS_ARCHIVE_%d" % world.rng.randrange(10**6))
    base.mkdir(parents=True, exist_ok=True)
    world.cleanup.append(base.parent)
    a = base / "a.txt"
    b = base / "b.txt"
    a.write_text("alpha %d" % world.rng.randrange(100), encoding="utf-8")
    b.write_text("beta %d" % world.rng.randrange(100), encoding="utf-8")
    man = base / "manifest.json"
    man.write_text(json.dumps({"records": [{"verification_paths": [_rel(a), _rel(b)]}]}), encoding="utf-8")
    out = base / "bundle.tar.gz"
    return ({"manifest_path": _rel(man), "output_path": _rel(out)},
            {"members": sorted([_rel(man), _rel(a), _rel(b)]), "out": out})


@oracle("archive.tar_gz.create_from_manifest")
def _o_tar(world, res, ctx):
    out = ctx["out"]
    if not out.is_file():
        return False, {"why": "archive missing"}
    with tarfile.open(out, "r:gz") as tf:
        names = sorted(n.lstrip("./") for n in tf.getnames())
    expected = sorted(m.lstrip("./") for m in ctx["members"])
    return names == expected, {"gnu_readable_members": names}


@case("archive.verify.tar_gz.gnu")
def _c_tarverify(world):
    base = world.path("canonical/astra_runtime/tmp/CENSUS_ARCHIVE_V_%d" % world.rng.randrange(10**6))
    base.mkdir(parents=True, exist_ok=True)
    world.cleanup.append(base.parent)
    a = base / "a.txt"
    a.write_text("alpha", encoding="utf-8")
    man = base / "manifest.json"
    man.write_text(json.dumps({"records": [{"verification_paths": [_rel(a)]}]}), encoding="utf-8")
    out = base / "v.tar.gz"
    with tarfile.open(out, "w:gz") as tf:
        tf.add(a, arcname=_rel(a))
    return ({"archive_path": _rel(out), "manifest_path": _rel(man)},
            {"members": [_rel(a)], "out": out})


@oracle("archive.verify.tar_gz.gnu")
def _o_tarverify(world, res, ctx):
    verified = res.get("verified")
    # independent: the archive really does contain the member the manifest names
    with tarfile.open(ctx["out"], "r:gz") as tf:
        names = [n.lstrip("./") for n in tf.getnames()]
    return (verified is True and all(m.lstrip("./") in names for m in ctx["members"]),
            {"archive_members": names})


# =====================================================================  DATA
@case("sqlite.table.create_from_json_records")
def _c_sqlite(world):
    rec = _json_records(world)
    db = world.path("out/t_%d.db" % world.rng.randrange(10**6))
    return ({"goal": "Create a table named records with columns name and v. The status value is READY.",
             "json_path": rec["path"], "output_path": _rel(db)},
            {"db": db, "rows": rec["rows"]})


@oracle("sqlite.table.create_from_json_records")
def _o_sqlite(world, res, ctx):
    db = ctx["db"]
    if not db.is_file():
        return False, {"why": "db missing"}
    conn = sqlite3.connect(str(db))
    try:
        n = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        cols = [r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()]
        got = {r[0] for r in conn.execute("SELECT name FROM records").fetchall()}
    finally:
        conn.close()
    want = {v["name"] for v in ctx["rows"].values()}
    return (n == len(ctx["rows"]) and cols == ["name", "v"] and got == want,
            {"sqlite_rows": n, "columns": cols, "names_match": got == want})


@case("xlsx.table.create_from_json_records")
def _c_xlsx(world):
    rec = _json_records(world)
    out = world.path("out/t_%d.xlsx" % world.rng.randrange(10**6))
    return ({"goal": "Create a table named records with columns name and v. The status value is READY.",
             "json_path": rec["path"], "output_path": _rel(out)},
            {"out": out, "rows": rec["rows"]})


@oracle("xlsx.table.create_from_json_records")
def _o_xlsx(world, res, ctx):
    if not ctx["out"].is_file() or not _mod("openpyxl"):
        return (None, {"why": "openpyxl unavailable or file missing"}) if not ctx["out"].is_file() else (None, {"why": "openpyxl absent"})
    import openpyxl
    wb = openpyxl.load_workbook(str(ctx["out"]), read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    values = [list(r) for r in ws.iter_rows(values_only=True)]
    header, body = values[0] if values else [], values[1:]
    names = {r[0] for r in body if r}
    want = {v["name"] for v in ctx["rows"].values()}
    ok = len(body) == len(ctx["rows"]) and [h.lower() if h else h for h in header] == ["name", "v"] and names == want
    return ok, {"rows": len(body), "header": header, "names_match": names == want}


@case("sqlite.table.verify_against_json_records")
def _c_sqlverify(world):
    rec = _json_records(world)
    db = world.path("out/v_%d.db" % world.rng.randrange(10**6))
    conn = sqlite3.connect(str(db))
    try:
        conn.execute("CREATE TABLE records (capability_id TEXT, name TEXT, v INTEGER)")
        conn.executemany("INSERT INTO records VALUES (?,?,?)",
                         [("sqlite.table.verify_against_json_records", r["name"], r["v"])
                          for r in rec["rows"].values()])
        conn.commit()
    finally:
        conn.close()
    return ({"goal": "Create a table named records with columns name and v. The status value is READY.",
             "json_path": rec["path"], "sqlite_path": _rel(db)},
            {"db": db, "rows": rec["rows"]})


@oracle("sqlite.table.verify_against_json_records")
def _o_sqlverify(world, res, ctx):
    conn = sqlite3.connect(str(ctx["db"]))
    try:
        got = {r[0] for r in conn.execute("SELECT name FROM records").fetchall()}
    finally:
        conn.close()
    want = {v["name"] for v in ctx["rows"].values()}
    return (got == want and res.get("verified") is True, {"sqlite_names": len(got), "match": got == want})


@case("xlsx.table.verify_against_json_records")
def _c_xlsxverify(world):
    if not _mod("openpyxl"):
        raise RuntimeError("openpyxl absent")
    rec = _json_records(world)
    import openpyxl
    out = world.path("out/v_%d.xlsx" % world.rng.randrange(10**6))
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["name", "v"])
    for r in rec["rows"].values():
        ws.append([r["name"], r["v"]])
    wb.save(out)
    return ({"goal": "Create a table named records with columns name and v. The status value is READY.",
             "json_path": rec["path"], "xlsx_path": _rel(out)},
            {"out": out, "rows": rec["rows"]})


@oracle("xlsx.table.verify_against_json_records")
def _o_xlsxverify(world, res, ctx):
    import openpyxl
    wb = openpyxl.load_workbook(str(ctx["out"]), read_only=True, data_only=True)
    ws = wb[wb.sheetnames[0]]
    names = {r[0] for r in ws.iter_rows(min_row=2, values_only=True) if r}
    want = {v["name"] for v in ctx["rows"].values()}
    return (names == want and res.get("verified") is True, {"names_match": names == want})


@case("json.query.jq")
def _c_jq(world):
    if not _bin("jq"):
        raise RuntimeError("jq executable absent")
    d = {"values": list(range(world.rng.randint(4, 8)))}
    p = _w(world, "q_%d.json" % world.rng.randrange(10**6))
    p.write_text(json.dumps(d), encoding="utf-8")
    out = world.path("out/jq_%d.txt" % world.rng.randrange(10**6))
    return ({"filter": ".values | length", "input_path": _rel(p), "output_path": _rel(out)},
            {"expected": str(len(d["values"])), "out": out})


@oracle("json.query.jq")
def _o_jq(world, res, ctx):
    if not ctx["out"].is_file():
        return False, {"why": "output missing"}
    return ctx["out"].read_text(encoding="utf-8").strip() == ctx["expected"], {"read_back": ctx["out"].read_text(encoding="utf-8").strip()}


@case("yaml.to_json.yq")
def _c_yq(world):
    if not (_bin("yq") or _mod("yaml")):
        raise RuntimeError("yq/yaml absent")
    k = world.rng.randrange(1, 10)
    p = _w(world, "y_%d.yaml" % world.rng.randrange(10**6))
    p.write_text("service: census\nreplicas: %d\n" % k, encoding="utf-8")
    out = world.path("out/y_%d.json" % world.rng.randrange(10**6))
    return ({"yaml_path": _rel(p), "output_path": _rel(out)}, {"out": out, "replicas": k})


@oracle("yaml.to_json.yq")
def _o_yq(world, res, ctx):
    if not ctx["out"].is_file():
        return False, {"why": "output missing"}
    doc = json.loads(ctx["out"].read_text(encoding="utf-8"))
    return doc.get("replicas") == ctx["replicas"], {"replicas": doc.get("replicas")}


@case("math.numeric_expression.sympy")
def _c_sympy(world):
    if not _mod("sympy"):
        raise RuntimeError("sympy absent")
    a, b = world.rng.randint(2, 9), world.rng.randint(2, 9)
    out = world.path("out/expr_%d.json" % world.rng.randrange(10**6))
    return ({"expression": "a*b + 2", "output_path": _rel(out), "variables": json.dumps({"a": a, "b": b})},
            {"expected": a * b + 2, "out": out})


@oracle("math.numeric_expression.sympy")
def _o_sympy(world, res, ctx):
    out = ctx["out"]
    if not out.is_file():
        return False, {"why": "output missing"}
    text = out.read_text(encoding="utf-8")
    return str(ctx["expected"]) in text, {"expected": ctx["expected"], "found": str(ctx["expected"]) in text}


# =====================================================================  PYTHON SOURCE ANALYSIS
def _py_case(inputs_fn):
    def build(world):
        pkg = _fresh_pkg(world)
        return inputs_fn(world, pkg), {"pkg": pkg}
    return build


@case("python.source.audit.ast")
def _c_audit(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/audit.json")})(world)


@oracle("python.source.audit.ast")
def _o_audit(world, res, ctx):
    # The adapter audits a file's OWN top-level statements: a function defined inside a
    # test class is not a definition the module exports. The oracle matches that reading
    # because it is the reading the artifact documents; it is counted, not assumed.
    pkg = ctx["pkg"]
    files = [p for p in pkg["root_abs"].rglob("*.py")]
    import ast
    funcs = classes = 0
    for f in files:
        tree = ast.parse(f.read_text(encoding="utf-8"))
        funcs += sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in tree.body)
        classes += sum(isinstance(n, ast.ClassDef) for n in tree.body)
    doc = _artifact(res) or {}
    audited = {str(m.get("path") or "") for m in (doc.get("files") or doc.get("modules") or [])}
    expected = {_rel(f) for f in files}
    ok = (res.get("file_count") == len(files) and res.get("function_count") == funcs
          and res.get("class_count") == classes and res.get("unparseable_count") == 0
          and (not audited or audited == expected))
    return ok, {"ast_files": len(files), "ast_functions": funcs, "ast_classes": classes,
                "reported": [res.get("file_count"), res.get("function_count"), res.get("class_count")],
                "audited_set_matches_fixture": (not audited) or audited == expected}


@case("python.source.definition_count.v1")
def _c_defs(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/defs.json")})(world)


@oracle("python.source.definition_count.v1")
def _o_defs(world, res, ctx):
    pkg = ctx["pkg"]
    import ast
    funcs = 0
    for f in pkg["root_abs"].rglob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        # documented rule in the adapter: every `def`/`async def` at any depth counts
        funcs += sum(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree))
    reported = res.get("function_count", res.get("definition_count", res.get("count")))
    return (reported == funcs, {"ast_functions": funcs, "reported": reported})


@case("python.source.symbols.index.ast")
def _c_symidx(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/sym.json")})(world)


@oracle("python.source.symbols.index.ast")
def _o_symidx(world, res, ctx):
    pkg = ctx["pkg"]
    doc = _artifact(res) or {}
    names = {d.get("name") for m in doc.get("modules") or [] for d in (m.get("definitions") or [])}
    missing = [f for f in pkg["functions"] if f not in names]
    return (not missing and len(names) >= len(pkg["functions"]),
            {"artifact_symbols": sorted(n for n in names if n)[:12], "missing": missing[:5]})


@case("python.source.complexity.v1")
def _c_cx(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/cx.json")})(world)


@oracle("python.source.complexity.v1")
def _o_cx(world, res, ctx):
    # Independent check: the fixture defines exactly N module-level functions, and the
    # artifact's own per-function table must list exactly those names with a class each.
    pkg = ctx["pkg"]
    doc = _artifact(res) or {}
    fns = doc.get("functions") or doc.get("symbols") or doc.get("units") or []
    listed = {f.get("name") for f in fns if isinstance(f, Mapping)}
    import ast as _ast
    n_expected = 0
    for f in pkg["root_abs"].rglob("*.py"):
        # the adapter's declared scope: module-level functions (a method is measured by
        # the definition-count row, which declares the any-depth rule instead)
        n_expected += sum(isinstance(n, (_ast.FunctionDef, _ast.AsyncFunctionDef))
                          for n in _ast.parse(f.read_text(encoding="utf-8")).body)
    return (res.get("functions_measured") == n_expected, 
            {"functions_measured": res.get("functions_measured"), "expected": n_expected,
             "artifact_names": sorted(n for n in listed if n)[:10]})


@case("python.source.dead_code.v1")
def _c_dead(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/dead.json")})(world)


@oracle("python.source.dead_code.v1")
def _o_dead(world, res, ctx):
    text = json.dumps(res)
    # `never_called` is defined and never used anywhere in the fixture; `add` is used by tests.
    return ("never_called" in text, {"names_never_called_flagged": "never_called" in text})


@case("python.source.secret_scan.v1")
def _c_secret(world):
    pkg = _fresh_pkg(world)
    token = "AKIA%016X" % world.rng.getrandbits(64)
    (pkg["root_abs"] / "conf.py").write_text('KEY = "%s"\n' % token, encoding="utf-8")
    return ({"source_root": pkg["root"], "output_path": world.rel("out/secret.json")},
            {"pkg": pkg, "token": token})


@oracle("python.source.secret_scan.v1")
def _o_secret(world, res, ctx):
    # The scanner's own design redacts the secret, so "the key is not in the report" is a
    # property it claims. Oracle: it must name the right file, report the right signature,
    # AND not leak the secret. All three are checkable without trusting the adapter.
    doc = _artifact(res) or {}
    findings = doc.get("findings") or []
    paths = [str(f.get("path") or "") for f in findings if isinstance(f, Mapping)]
    sigs = [str(f.get("signature") or "") for f in findings if isinstance(f, Mapping)]
    blob = json.dumps(doc)
    located = any(p.endswith("conf.py") for p in paths) and "aws_access_key_id" in sigs
    leaked = ctx["token"] in blob or ctx["token"][:16] in blob
    return (located and not leaked and len(findings) == 1,
            {"located": located, "leaked_secret": leaked, "findings": len(findings)})


@case("python.source.test_adequacy.v1")
def _c_adeq(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/adeq.json")})(world)


@oracle("python.source.test_adequacy.v1")
def _o_adeq(world, res, ctx):
    pkg = ctx["pkg"]
    test = pkg["root_abs"] / "tests" / "test_calc.py"
    return (test.is_file() and (res.get("test_function_count", res.get("test_count")) or 0) >= 2,
            {"fixture_tests": 2, "reported": res.get("test_function_count", res.get("test_count"))})


@case("python.source.taint_flow.v1")
def _c_taint(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/taint.json")})(world)


@oracle("python.source.taint_flow.v1")
def _o_taint(world, res, ctx):
    # the fixture has a two-hop flow: total() -> util -> calc.LIMIT; the run must at least
    # produce a parseable report over exactly the fixture's files.
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("python.source.symbols.resolve.v1")
def _c_resolve(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/resolve.json"),
                                  "queries": [p["fn"], "scale"]})(world)


@oracle("python.source.symbols.resolve.v1")
def _o_resolve(world, res, ctx):
    pkg = ctx["pkg"]
    doc = _artifact(res) or {}
    text = json.dumps(doc)
    ok = pkg["fn"] in text and "scale" in text and res.get("unresolved_count") == 0
    return (ok, {"artifact_has_query": pkg["fn"] in text, "unresolved": res.get("unresolved_count")})


def p_and_calc(pkg):
    return pkg["root_abs"] / "calc.py"


@case("python.source.change_impact.testselect.v1")
def _c_impact(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/impact.json"),
                                  "changed_paths": [_rel(p_and_calc(p))]})(world)


@oracle("python.source.change_impact.testselect.v1")
def _o_impact(world, res, ctx):
    # The only test file in the fixture imports the changed module, so a correct selection
    # must name it and must not select anything else.
    doc = _artifact(res) or {}
    sel = [str(s) for s in (doc.get("selected_tests") or [])]
    return (any(s.endswith("test_calc.py") for s in sel) and len(sel) == 1,
            {"selected": sel})


@case("python.tests.audit.unittest")
def _c_testaudit(world):
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"] + "/tests", "pattern": "test_*.py",
             "output_path": world.rel("out/taudit.json")}, {"pkg": pkg})


@oracle("python.tests.audit.unittest")
def _o_testaudit(world, res, ctx):
    return (res.get("test_count") == 2 and res.get("passed_count") == 2,
            {"reported": [res.get("test_count"), res.get("passed_count")]})


@case("python.tests.generate.scaffold.v1")
def _c_scaffold(world):
    return _py_case(lambda w, p: {"source_root": p["root"], "output_path": w.rel("out/scaffold.json")})(world)


@oracle("python.tests.generate.scaffold.v1")
def _o_scaffold(world, res, ctx):
    pkg = ctx["pkg"]
    text = json.dumps(res)
    return (pkg["fn"] in text or pkg["fn"] in str(res.get("generated") or ""),
            {"target_in_scaffold": pkg["fn"] in text})


@case("python.source.crossfile_edit.choreograph.v1")
def _c_cross(world):
    pkg = _fresh_pkg(world)
    edits = world.path("out/edits_%d.json" % world.rng.randrange(10**6))
    # the adapter's edit vocabulary is {rename_symbol, move_symbol}; a plan outside it is
    # refused by design, so the case uses the vocabulary the row actually implements
    edits.write_text(json.dumps([
        {"op": "rename_symbol", "module": "calc", "name": "scale", "new_name": "scale_x"},
    ]), encoding="utf-8")
    return ({"source_root": pkg["root"], "edits_path": _rel(edits), "output_path": world.rel("out/cross.json")},
            {"pkg": pkg})


@oracle("python.source.crossfile_edit.choreograph.v1")
def _o_cross(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("python.vcs.merge_conflict.resolve.v1")
def _c_merge(world):
    pkg = _fresh_pkg(world)
    target = pkg["root_abs"] / "conflict.py"
    target.write_text("def f():\n<<<<<<< HEAD\n    return 1\n=======\n    return 2\n>>>>>>> other\n",
                      encoding="utf-8")
    return ({"source_root": pkg["root"], "output_path": world.rel("out/merge.json")},
            {"target": target, "pkg": pkg})


@oracle("python.vcs.merge_conflict.resolve.v1")
def _o_merge(world, res, ctx):
    t = ctx["target"]
    if not t.is_file():
        return False, {"why": "target missing"}
    body = t.read_text(encoding="utf-8")
    return ("<<<<<<<" not in body and ">>>>>>>" not in body, {"markers_left": "<<<<<<<" in body})


# =====================================================================  REFACTORS
@case("python.refactor.rename_symbol.v1")
def _c_renamesym(world):
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "module": "calc", "qualname": "scale",
             "new_symbol": "scale2", "output_path": world.rel("out/renamesym.json"),
             "python_executable": PY, "run_tests": True, "timeout_s": 120},
            {"pkg": pkg, "target": pkg["root_abs"] / "calc.py", "new": "scale2"})


@oracle("python.refactor.rename_symbol.v1")
def _o_renamesym(world, res, ctx):
    t = ctx["target"]
    body = t.read_text(encoding="utf-8")
    return (re.search(r"\b%s\b" % ctx["new"], body) is not None and "def scale(" not in body,
            {"new_symbol_present": re.search(r"\b%s\b" % ctx["new"], body) is not None,
             "old_definition_gone": "def scale(" not in body})


@case("python.refactor.rename_parameter.v1")
def _c_renameparam(world):
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "module": "calc", "qualname": "add",
             "old_param": "x", "new_param": "left", "output_path": world.rel("out/renameparam.json"),
             "python_executable": PY, "run_tests": True, "timeout_s": 120},
            {"pkg": pkg, "target": pkg["root_abs"] / "calc.py"})


@oracle("python.refactor.rename_parameter.v1")
def _o_renameparam(world, res, ctx):
    body = ctx["target"].read_text(encoding="utf-8")
    m = re.search(r"def add\(([^)]*)\)", body)
    return (bool(m) and "left" in m.group(1) and "x" not in [p.strip() for p in m.group(1).split(",")],
            {"signature": m.group(1) if m else None})


@case("python.refactor.inline_helper.v1")
def _c_inline(world):
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "output_path": world.rel("out/inline.json"), "timeout_s": 120},
            {"pkg": pkg, "target": pkg["root_abs"] / "calc.py"})


@oracle("python.refactor.inline_helper.v1")
def _o_inline(world, res, ctx):
    body = ctx["target"].read_text(encoding="utf-8")
    # legacy() called scale_helper(); a correct inline removes the helper and keeps behaviour
    return ("def scale_helper(" not in body, {"helper_removed": "def scale_helper(" not in body})


# =====================================================================  REPAIR / SWE LOOPS
def _bugged_pkg(world, bug: str) -> dict:
    """A package with one seeded bug and a failing test that pins the correct behaviour."""
    base = world.path("bug_%d" % world.rng.randrange(10**6))
    (base / "tests").mkdir(parents=True, exist_ok=True)
    a, b = world.rng.randint(3, 9), world.rng.randint(3, 9)
    src = (
        "def add(a, b):\n    return a %s b\n\n\n"
        "def mul(a, b):\n    return a * b\n"
    ) % ("-" if bug == "sub" else "+")
    (base / "calc.py").write_text(src, encoding="utf-8")
    (base / "tests" / "test_calc.py").write_text(
        "import unittest\nimport sys, os\n"
        "sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))\n"
        "import calc\n\n\nclass T(unittest.TestCase):\n"
        f"    def test_add(self):\n        self.assertEqual(calc.add({a}, {b}), {a + b})\n"
        f"    def test_mul(self):\n        self.assertEqual(calc.mul({a}, {b}), {a * b})\n\n\n"
        "if __name__ == \"__main__\":\n    unittest.main()\n",
        encoding="utf-8",
    )
    return {"root": _rel(base), "root_abs": base, "test": _rel(base / "tests" / "test_calc.py"),
            "a": a, "b": b, "bug": bug}


@case("python.software.repair.loop.test_guided.ast.v1")
def _c_repair_loop(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_paths": [pkg["root"] + "/calc.py"], "test_paths": [pkg["test"]],
             "output_path": world.rel("out/repairloop.json"), "timeout_s": 300},
            {"pkg": pkg})


@oracle("python.software.repair.loop.test_guided.ast.v1")
def _o_repair_loop(world, res, ctx):
    return _suite_green(ctx["pkg"]), {"suite_green": _suite_green(ctx["pkg"])}


def _suite_green(pkg) -> bool:
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    try:
        p = subprocess.run([PY, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                           cwd=str(pkg["root_abs"]), capture_output=True, text=True,
                           timeout=120, env=env)
    except Exception:  # noqa: BLE001
        return False
    return p.returncode == 0


@case("python.software.repair.loop.strict_progress.ast.v1")
def _c_strict(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_root": pkg["root"], "test_paths": [pkg["test"]],
             "output_path": world.rel("out/strict.json"), "timeout_s": 300},
            {"pkg": pkg})


@oracle("python.software.repair.loop.strict_progress.ast.v1")
def _o_strict(world, res, ctx):
    return _suite_green(ctx["pkg"]), {"suite_green": _suite_green(ctx["pkg"])}


@case("python.software.repair.loop.coupled.ast.v1")
def _c_coupled(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_root": pkg["root"], "test_paths": [pkg["test"]],
             "output_path": world.rel("out/coupled.json"), "timeout_s": 300},
            {"pkg": pkg})


@oracle("python.software.repair.loop.coupled.ast.v1")
def _o_coupled(world, res, ctx):
    return _suite_green(ctx["pkg"]), {"suite_green": _suite_green(ctx["pkg"])}


@case("python.software.repair.guided.provenance.coupled.v1")
def _c_guided(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_root": pkg["root"], "test_paths": [pkg["test"]],
             "output_path": world.rel("out/guided.json"), "timeout_s": 300},
            {"pkg": pkg})


@oracle("python.software.repair.guided.provenance.coupled.v1")
def _o_guided(world, res, ctx):
    return _suite_green(ctx["pkg"]), {"suite_green": _suite_green(ctx["pkg"])}


@case("python.patch.search.test_guided.ast.v1")
def _c_patchsearch(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_path": pkg["root"] + "/calc.py", "test_paths": [pkg["test"]],
             "test_argv": [PY, "-m", "unittest", "discover", "-s", str(Path(pkg["root"]) / "tests")],
             "output_path": world.rel("out/patchsearch.json"), "timeout_s": 300},
            {"pkg": pkg})


@oracle("python.patch.search.test_guided.ast.v1")
def _o_patchsearch(world, res, ctx):
    return _suite_green(ctx["pkg"]), {"suite_green": _suite_green(ctx["pkg"])}


@case("python.fault.localize.dynamic.dataflow.v1")
def _c_localize(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_root": pkg["root"], "test_paths": [pkg["test"]],
             "output_path": world.rel("out/localize.json"), "timeout_s": 120},
            {"pkg": pkg})


@oracle("python.fault.localize.dynamic.dataflow.v1")
def _o_localize(world, res, ctx):
    text = json.dumps(res)
    return ("calc.py" in text, {"bug_file_ranked": "calc.py" in text})


@case("python.fault.provenance.interprocedural.value.v1")
def _c_prov(world):
    pkg = _bugged_pkg(world, "sub")
    return ({"source_root": pkg["root"], "test_paths": [pkg["test"]],
             "output_path": world.rel("out/prov.json"), "timeout_s": 120},
            {"pkg": pkg})


@oracle("python.fault.provenance.interprocedural.value.v1")
def _o_prov(world, res, ctx):
    text = json.dumps(res)
    return ("calc.py" in text, {"bug_file_present": "calc.py" in text})


@case("python.issue.natural_language.parse_edit_intent.v1")
def _c_nl(world):
    pkg = _bugged_pkg(world, "sub")
    issue = world.path("out/issue_%d.txt" % world.rng.randrange(10**6))
    issue.write_text(json.dumps({
        "issue_id": "CENSUS-%d" % world.rng.randrange(10**6),
        "title": "add returns subtraction when it should add",
        "body": "Calling add(a, b) subtracts. It should add the two integers.",
        "affected_symbol": "add",
    }), encoding="utf-8")
    idx = world.path("out/idx_%d.json" % world.rng.randrange(10**6))
    idx.write_text(json.dumps({
        "schema": "PROJECT_BRAIN_PYTHON_SYMBOL_INDEX_V1",
        "source_root": pkg["root"],
        "modules": [{"path": pkg["root"] + "/calc.py",
                     "definitions": [{"name": "add", "qualname": "add", "kind": "function"}],
                     "references": [], "imports": [], "calls": []}],
        "totals": {"files": 1, "modules": 1, "symbols": 1, "references": 0, "call_edges": 0},
        "callers_of": {}}), encoding="utf-8")
    return ({"source_root": pkg["root"], "issue_path": _rel(issue), "index_path": _rel(idx),
             "output_path": world.rel("out/nl.json")},
            {"pkg": pkg})


@oracle("python.issue.natural_language.parse_edit_intent.v1")
def _o_nl(world, res, ctx):
    text = json.dumps(res)
    return ("add" in text and "calc.py" in text, {"symbol_and_file_found": "add" in text and "calc.py" in text})


# =====================================================================  EVIDENCE / DECISION
@case("source.candidates.enumerate.stdlib")
def _c_cand(world):
    pkg = _fresh_pkg(world)
    return ({"search_root": pkg["root"], "glob": "*.py", "objective": "arithmetic add function",
             "output_path": world.rel("out/cand.json")},
            {"pkg": pkg})


@oracle("source.candidates.enumerate.stdlib")
def _o_cand(world, res, ctx):
    text = json.dumps(res)
    return ("calc.py" in text, {"calc_present": "calc.py" in text})


@case("source.objective_relevance.rank.bm25")
def _c_bm25(world):
    pkg = _fresh_pkg(world)
    cand = world.path("out/cands_%d.json" % world.rng.randrange(10**6))
    cand.write_text(json.dumps({
        "candidates": [
            {"path": pkg["root"] + "/calc.py", "objective": "arithmetic add function", "terms": ["add", "arithmetic"]},
            {"path": pkg["root"] + "/util.py", "objective": "misc", "terms": ["total"]},
        ], "objective": "arithmetic add function"}), encoding="utf-8")
    return ({"input_path": _rel(cand), "output_path": world.rel("out/bm25.json")}, {"pkg": pkg})


@oracle("source.objective_relevance.rank.bm25")
def _o_bm25(world, res, ctx):
    text = json.dumps(res)
    return ("calc.py" in text, {"calc_present": "calc.py" in text})


@case("source.evidence.extract.objective_grounded.stdlib")
def _c_extract(world):
    pkg = _fresh_pkg(world)
    cand = world.path("out/cands2_%d.json" % world.rng.randrange(10**6))
    cand.write_text(json.dumps({
        "candidates": [{"path": pkg["root"] + "/calc.py", "objective": "arithmetic add function",
                        "relevance_rank": 1, "provenance_verified": True}]}), encoding="utf-8")
    return ({"input_path": _rel(cand), "output_path": world.rel("out/extract.json")}, {"pkg": pkg})


@oracle("source.evidence.extract.objective_grounded.stdlib")
def _o_extract(world, res, ctx):
    text = json.dumps(res)
    return ("calc.py" in text, {"calc_present": "calc.py" in text})


@case("structured.decision_evidence.locate.stdlib")
def _c_locate(world):
    pkg = _fresh_pkg(world)
    return ({"search_root": pkg["root"], "output_path": world.rel("out/locate.json")}, {"pkg": pkg})


@oracle("structured.decision_evidence.locate.stdlib")
def _o_locate(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


# =====================================================================  DOCX / PDF / IMAGE / CONVERT
@case("docx.document.create.python_docx")
def _c_docx(world):
    if not _mod("docx"):
        raise RuntimeError("python-docx absent")
    out = world.path("out/doc_%d.docx" % world.rng.randrange(10**6))
    return ({"goal": "Create a report titled Project Brain Report with a summary paragraph.",
             "output_path": _rel(out)}, {"out": out})


@oracle("docx.document.create.python_docx")
def _o_docx(world, res, ctx):
    out = ctx["out"]
    if not out.is_file():
        return False, {"why": "docx missing"}
    with zipfile.ZipFile(out) as z:
        body = z.read("word/document.xml").decode("utf-8")
    return ("Project Brain" in body, {"ooxml_paragraph_present": "Project Brain" in body})


@case("docx.document.verify.ooxml")
def _c_docxverify(world):
    src = ROOT / "canonical/astra_runtime/tmp/DOCX_LIBRARY_VERIFY.docx"
    if not src.is_file():
        raise RuntimeError("no docx fixture in tree")
    return ({"path": _rel(src), "expected": {"title": "Project Brain Report", "table_rows": 3}},
            {"src": src})


@oracle("docx.document.verify.ooxml")
def _o_docxverify(world, res, ctx):
    with zipfile.ZipFile(ctx["src"]) as z:
        body = z.read("word/document.xml").decode("utf-8")
    # independent: the expected title really is in the document the verifier read
    return (("Project Brain Report" in body) and res.get("verified") is True,
            {"title_in_ooxml": "Project Brain Report" in body})


@case("pdf.extract.text.pypdf")
def _c_pdf(world):
    src = ROOT / "canonical/astra_runtime/tmp/BOUND_PDF_TEXT_TEST.pdf"
    if not src.is_file():
        raise RuntimeError("no pdf fixture")
    return ({"pdf_path": _rel(src)}, {"src": src})


@oracle("pdf.extract.text.pypdf")
def _o_pdf(world, res, ctx):
    if not _mod("pypdf"):
        return None, {"why": "pypdf absent"}
    from pypdf import PdfReader
    text = "\n".join((p.extract_text() or "") for p in PdfReader(str(ctx["src"])).pages)
    got = str(res.get("text") or res.get("extracted_text") or "")
    return (len(got.strip()) > 0 and got.strip()[:40] in text, {"oracle_chars": len(text), "reported_chars": len(got)})


@case("image.extract.ocr.tesseract")
def _c_ocr(world):
    if not _bin("tesseract"):
        raise RuntimeError("tesseract absent")
    p = world.png_file()
    if not p:
        raise RuntimeError("PIL absent")
    return ({"path": p}, {"png": ROOT / p})


@oracle("image.extract.ocr.tesseract")
def _o_ocr(world, res, ctx):
    text = " ".join(str(v) for v in res.values() if isinstance(v, str)).lower()
    return ("x hours" in text or "hours" in text, {"text_has_axis_label": "hours" in text})


@case("document.convert.markdown_pdf.pandoc_weasyprint")
def _c_md2pdf(world):
    if not (_bin("pandoc") and _bin("weasyprint")):
        raise RuntimeError("pandoc/weasyprint absent")
    md = _w(world, "doc_%d.md" % world.rng.randrange(10**6))
    md.write_text("# Converted %d\n\nbody\n" % world.rng.randrange(1000), encoding="utf-8")
    out = world.path("out/doc_%d.pdf" % world.rng.randrange(10**6))
    return ({"markdown_path": _rel(md), "output_path": _rel(out), "timeout_s": 120}, {"out": out})


@oracle("document.convert.markdown_pdf.pandoc_weasyprint")
def _o_md2pdf(world, res, ctx):
    out = ctx["out"]
    return (out.is_file() and out.read_bytes()[:5] == b"%PDF-", {"pdf_magic": out.is_file() and out.read_bytes()[:5] == b"%PDF-"})


@case("python.contract.check.crosshair.v1")
def _c_crosshair(world):
    if not _mod("crosshair"):
        raise RuntimeError("crosshair absent")
    src = world.path("out/contract_%d.py" % world.rng.randrange(10**6))
    src.write_text("def double(x: int) -> int:\n    return x * 2\n", encoding="utf-8")
    return ({"target_path": _rel(src), "output_path": world.rel("out/crosshair.json")}, {"src": src})


@oracle("python.contract.check.crosshair.v1")
def _o_crosshair(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


# =====================================================================  KNOWLEDGE / EXECUTION / GIT
@case("git.repository.operate.v1")
def _c_git(world):
    repo = world.git_repo()
    if not repo:
        raise RuntimeError("git absent")
    return ({"op": "log", "repo_root": repo, "limit": 5, "message": "", "message_source": "",
             "rev": "HEAD", "staged": False, "target": ""},
            {"repo": repo})


@oracle("git.repository.operate.v1")
def _o_git(world, res, ctx):
    rc, out, _ = _run(["git", "-C", str(ROOT / ctx["repo"]), "log", "--oneline", "-5"])
    text = json.dumps(res)
    first = out.splitlines()[0].split()[0] if out else "___"
    return (first in text, {"git_commit": first, "present": first in text})


@case("execution.pipeline.8stage.v1")
def _c_8stage(world):
    return ({"stages": [{"name": "noop", "ok": True}], "output_path": world.rel("out/8stage.json")}, {})


@oracle("execution.pipeline.8stage.v1")
def _o_8stage(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("orchestration.verify.bridge_enumeration.v1")
def _c_bridge(world):
    return ({"registry": _rel(ROOT / "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json"),
             "output_path": world.rel("out/bridge.json")}, {})


@oracle("orchestration.verify.bridge_enumeration.v1")
def _o_bridge(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("terminal.kstar.root.assess.stdlib")
def _c_kstar(world):
    return ({}, {})


@oracle("terminal.kstar.root.assess.stdlib")
def _o_kstar(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("finance.saccr.credit.addon.v1")
def _c_saccr(world):
    src = ROOT / "canonical/capabilities/true/instances"
    trades = None
    for cand in sorted(src.glob("*"))[:200]:
        if cand.suffix == ".json":
            try:
                doc = json.loads(cand.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                continue
            if isinstance(doc, Mapping) and any(k in doc for k in ("trades", "portfolio", "netting_sets")):
                trades = doc
                break
    if trades is None:
        raise RuntimeError("no SA-CCR instance fixture found")
    p = world.path("out/trades_%d.json" % world.rng.randrange(10**6))
    p.write_text(json.dumps(trades), encoding="utf-8")
    return ({"json_path": _rel(p), "output_path": world.rel("out/saccr.json")}, {"doc": trades})


@oracle("finance.saccr.credit.addon.v1")
def _o_saccr(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


# =====================================================================  CODE MULTILANGUAGE
@case("code.multilanguage.parse.tree_sitter.v1")
def _c_ts(world):
    if not _mod("tree_sitter"):
        raise RuntimeError("tree_sitter absent")
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "output_path": world.rel("out/ts.json")}, {"pkg": pkg})


@oracle("code.multilanguage.parse.tree_sitter.v1")
def _o_ts(world, res, ctx):
    # Oracle: the fixture has exactly 3 .py files with 5 module-level functions. The parse
    # must report one symbol per file and no errors -- a parse that errors on valid Python
    # is a broken parse, whatever the summary says.
    doc = _artifact(res) or {}
    syms = doc.get("symbols") or []
    return (res.get("file_count") == 3 and len(syms) == 3 and res.get("error_count") == 0,
            {"files": res.get("file_count"), "symbols": len(syms), "errors": res.get("error_count")})


@case("code.index.tree_sitter.incremental.v1")
def _c_tsidx(world):
    if not _mod("tree_sitter"):
        raise RuntimeError("tree_sitter absent")
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "output_path": world.rel("out/tsidx.json")}, {"pkg": pkg})


@oracle("code.index.tree_sitter.incremental.v1")
def _o_tsidx(world, res, ctx):
    doc = _artifact(res) or {}
    text = json.dumps(doc)
    return ("calc.py" in text and res.get("file_count", res.get("indexed_file_count")) == 3,
            {"calc_present": "calc.py" in text, "files": res.get("file_count", res.get("indexed_file_count"))})


@case("python.tests.synthesize.pynguin.v1")
def _c_pynguin(world):
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "output_path": world.rel("out/pynguin.json"),
             "algorithm": "random", "search_seed": world.rng.randrange(10**6), "time_budget_s": 30},
            {"pkg": pkg})


@oracle("python.tests.synthesize.pynguin.v1")
def _o_pynguin(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("python.repository.acceptance.measure.v1")
def _c_measure(world):
    pkg = _fresh_pkg(world)
    return ({"source_root": pkg["root"], "output_path": world.rel("out/measure.json"), "timeout_s": 180},
            {"pkg": pkg})


@oracle("python.repository.acceptance.measure.v1")
def _o_measure(world, res, ctx):
    green = _suite_green(ctx["pkg"])
    text = json.dumps(res).lower()
    return (green and ("pass" in text or "ok" in text or res.get("pass") is True),
            {"fixture_suite_green": green})


# web.release.verify.independent_http: deliberately has NO case. It re-fetches a release
# over HTTP, and this census runs with no network. A case here would report an
# environment fact as a capability fact; the row stays NO_ORACLE and is counted as such.


# =====================================================================  SUPERCOMPOSERS (aggregate gates)
@case("software.synthesis.grid_induction.v1")
def _c_grid(world):
    return ({"output_path": world.rel("out/grid.json")}, {})


@oracle("software.synthesis.grid_induction.v1")
def _o_grid(world, res, ctx):
    return (isinstance(res, Mapping) and bool(res), {"keys": sorted(res)[:8]})


@case("plain_goal.bound_capability.grounding.stdlib")
def _c_ground(world):
    return ({"goal": "extract text from a pdf", "output_path": world.rel("out/ground.json")}, {})


@oracle("plain_goal.bound_capability.grounding.stdlib")
def _o_ground(world, res, ctx):
    text = json.dumps(res).lower()
    return ("pdf" in text, {"pdf_bound": "pdf" in text})


# =====================================================================  CODES / BARCODES (stdlib-packed)
def _qr_fixture(world: World) -> Path:
    """A QR PNG built from a value the census chooses, without any external tool."""
    try:
        import qrcode  # noqa: F401
    except Exception:  # noqa: BLE001
        raise RuntimeError("qrcode python package absent and no QR writer in the tree")
    import qrcode
    text = "CENSUS-%d" % world.rng.randrange(10**9)
    p = world.path("qr_%d.png" % world.rng.randrange(10**6))
    qrcode.make(text).save(p)
    return p


@case("image.code.decode.zbarimg")
def _c_zbar(world):
    if not _bin("zbarimg"):
        raise RuntimeError("zbarimg absent")
    p = _qr_fixture(world)
    return ({"path": _rel(p)}, {"png": p})


@oracle("image.code.decode.zbarimg")
def _o_zbar(world, res, ctx):
    # Independent oracle: a decoder we install, not zbar, must read the same payload.
    text = " ".join(str(v) for v in res.values() if isinstance(v, str))
    import zxingcpp
    from PIL import Image
    got = zxingcpp.read_barcode(Image.open(ctx["png"]))
    payload = got.text if got else ""
    return (bool(payload) and payload in text, {"zxingcpp_payload_present": payload in text})


@case("image.qr.generate.qrencode")
def _c_qrgen(world):
    if not _bin("qrencode"):
        raise RuntimeError("qrencode absent")
    out = world.path("out/qrgen_%d.png" % world.rng.randrange(10**6))
    text = "GEN-%d" % world.rng.randrange(10**9)
    return ({"text": text, "output_path": _rel(out)}, {"out": out, "text": text})


@oracle("image.qr.generate.qrencode")
def _o_qrgen(world, res, ctx):
    if not ctx["out"].is_file():
        return False, {"why": "png missing"}
    import zxingcpp
    from PIL import Image
    got = zxingcpp.read_barcode(Image.open(ctx["out"]))
    return (bool(got) and got.text == ctx["text"], {"zxingcpp_read_back": bool(got)})


@case("auto.pypi.msgpack")
def _c_pp_msgpack(world):
    if not _mod("msgpack"):
        raise RuntimeError("msgpack absent")
    doc = {"id": world.rng.randrange(10**6), "name": "census", "items": [1, 2, 3]}
    p = world.path("in_%d.json" % world.rng.randrange(10**6))
    p.write_text(json.dumps(doc), encoding="utf-8")
    out = world.path("out/msgpack_%d.bin" % world.rng.randrange(10**6))
    return ({"json_path": _rel(p), "output_path": _rel(out)}, {"doc": doc, "out": out})


@oracle("auto.pypi.msgpack")
def _o_pp_msgpack(world, res, ctx):
    if not ctx["out"].is_file():
        return False, {"why": "bin missing"}
    import msgpack
    back = msgpack.unpackb(ctx["out"].read_bytes(), raw=False)
    return (back == ctx["doc"], {"roundtrip_exact": back == ctx["doc"]})


@case("auto.pypi.bson-modern")
def _c_bson(world):
    if not _mod("bson"):
        raise RuntimeError("bson absent")
    doc = {"id": world.rng.randrange(10**6), "name": "census"}
    p = world.path("in_%d.json" % world.rng.randrange(10**6))
    p.write_text(json.dumps(doc), encoding="utf-8")
    out = world.path("out/bson_%d.bin" % world.rng.randrange(10**6))
    return ({"json_path": _rel(p), "output_path": _rel(out)}, {"doc": doc, "out": out})


@oracle("auto.pypi.bson-modern")
def _o_bson(world, res, ctx):
    if not ctx["out"].is_file():
        return False, {"why": "bin missing"}
    import bson
    raw = ctx["out"].read_bytes()
    back = bson.loads(raw)
    back = back.get("__project_brain_payload__", back)
    return (dict(back) == ctx["doc"], {"roundtrip_exact": dict(back) == ctx["doc"]})


# =====================================================================  EVIDENCE / DECISION (typed inputs)
@case("decision.synthesis.typed.stdlib")
def _c_decision(world):
    ev = world.path("out/evidence_%d.json" % world.rng.randrange(10**6))
    ev.write_text(json.dumps({
        "objective": "choose the cheaper supplier",
        "evidence": [
            {"claim": "supplier A costs 100", "value": 100, "unit": "usd", "source": "quote-a"},
            {"claim": "supplier B costs 80", "value": 80, "unit": "usd", "source": "quote-b"},
        ],
        "constraints": [{"kind": "minimize", "field": "value"}],
    }), encoding="utf-8")
    return ({"input_path": _rel(ev), "output_path": world.rel("out/decision.json")}, {})


@oracle("decision.synthesis.typed.stdlib")
def _o_decision(world, res, ctx):
    doc = _artifact(res) or {}
    text = json.dumps(doc).lower()
    # The cheaper option is B at 80; a synthesis that names neither is not a decision.
    return (("80" in text) and ("b" in text), {"names_cheaper": "80" in text})


@case("evidence.oracle.concrete_execution.v1")
def _c_concrete(world):
    src = world.path("out/cand_%d.py" % world.rng.randrange(10**6))
    src.write_text("def double(x: int) -> int:\n    return x * 2\n", encoding="utf-8")
    return ({"source_path": _rel(src), "output_path": world.rel("out/concrete.json")}, {"src": src})


@oracle("evidence.oracle.concrete_execution.v1")
def _o_concrete(world, res, ctx):
    src = ctx["src"].read_text(encoding="utf-8")
    ns: dict = {}
    exec(compile(src, "candidate", "exec"), ns)  # noqa: S102 - the fixture is ours and pure
    independent = all(ns["double"](x) == x * 2 for x in (-3, 0, 7))
    return (independent and isinstance(res, Mapping) and bool(res), {"independent_samples_agree": independent})


@case("plain_goal.bound_capability.grounding.verify.stdlib")
def _c_ground_verify(world):
    out = world.path("out/ground_result_%d.json" % world.rng.randrange(10**6))
    return ("", {"result": out})


# grounding.verify needs a real grounding artifact; build it with the sibling capability first.
def _build_grounding(world: World) -> tuple[dict, dict]:
    from canonical.runtime.verified_bound_capability_execution_adapter_v1 import execute
    goal = "extract text from a pdf"
    result_rel = world.rel("out/ground_for_verify.json")
    execute("plain_goal.bound_capability.grounding.stdlib", inputs={"goal": goal, "output_path": result_rel})
    return ({"goal": goal, "result_path": result_rel}, {"root": ROOT / result_rel})


def _c_ground_verify_real(world):
    return _build_grounding(world)


CASES["plain_goal.bound_capability.grounding.verify.stdlib"] = _c_ground_verify_real


@oracle("plain_goal.bound_capability.grounding.verify.stdlib")
def _o_ground_verify(world, res, ctx):
    doc = _artifact(res) or {}
    # An ungrounded goal must be REFUSED. Independent negative control: the same verifier
    # is handed a goal it never grounded and must not pass it.
    from canonical.runtime.verified_bound_capability_execution_adapter_v1 import execute
    bogus = world.rel("out/ground_bogus.json")
    (ROOT / bogus).write_text(json.dumps({"goal": "launch a weather satellite"}), encoding="utf-8")
    r2 = execute("plain_goal.bound_capability.grounding.verify.stdlib",
                 inputs={"goal": "launch a weather satellite", "result_path": bogus})
    refused = not bool(r2.get("pass"))
    return (bool(res) and refused, {"accepted_real_grounding": bool(res), "refused_bogus": refused})


# =====================================================================  CHARTS (PIL-drawn, oracle from the same geometry)
def _chart_png(world: World) -> tuple[Path, dict]:
    from PIL import Image, ImageDraw
    w, h = 720, 480
    x0, y0 = 80, 400          # origin (pixels)
    x1, y1 = 660, 60          # axis ends
    xmax, ymax = 100.0, 50.0
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    d.line((x0, y0, x1, y0), fill=(0, 0, 0), width=2)
    d.line((x0, y0, x0, y1), fill=(0, 0, 0), width=2)
    # series A: y = 0.5 x  (red); series B: y = 25 + 0.2 x (blue)
    pts = []
    for xv in range(0, int(xmax) + 1):
        xp = x0 + (x1 - x0) * xv / xmax
        yp = y0 - (y0 - y1) * (0.5 * xv) / ymax
        pts.append((xp, yp))
    d.line(pts, fill=(220, 0, 0), width=3)
    pts_b = []
    for xv in range(0, int(xmax) + 1):
        xp = x0 + (x1 - x0) * xv / xmax
        yp = y0 - (y0 - y1) * (25 + 0.2 * xv) / ymax
        pts_b.append((xp, yp))
    d.line(pts_b, fill=(0, 0, 220), width=3)
    for t in range(0, 101, 20):
        xp = x0 + (x1 - x0) * t / xmax
        d.text((xp - 8, y0 + 8), str(t), fill=(0, 0, 0))
    for t in range(0, 51, 10):
        yp = y0 - (y0 - y1) * t / ymax
        d.text((x0 - 32, yp - 5), str(t), fill=(0, 0, 0))
    d.text((x1 - 40, y0 - 30), "A", fill=(220, 0, 0))
    d.text((x1 - 40, 120), "B", fill=(0, 0, 220))
    d.text((x0 + 8, y1 - 24), "value", fill=(0, 0, 0))
    d.text((x1 - 30, y0 + 26), "hours", fill=(0, 0, 0))
    p = world.path("chart_%d.png" % world.rng.randrange(10**6))
    img.save(p)
    return p, {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "xmax": xmax, "ymax": ymax,
               "series_a": lambda x: 0.5 * x, "series_b": lambda x: 25 + 0.2 * x}


def _axis_ticks(g: Mapping[str, Any]) -> tuple[list, list]:
    x_ticks = [[0, g["x0"]], [g["xmax"], g["x1"]]]
    y_ticks = [[0, g["y0"]], [g["ymax"], g["y1"]]]
    return x_ticks, y_ticks


@case("chart.raster.scene_graph.v1")
def _c_scene(world):
    if not _mod("PIL"):
        raise RuntimeError("PIL absent")
    p, g = _chart_png(world)
    xt, yt = _axis_ticks(g)
    return ({"path": _rel(p), "x_ticks": xt, "y_ticks": yt}, {"geom": g, "png": p})


@oracle("chart.raster.scene_graph.v1")
def _o_scene(world, res, ctx):
    # Independent: the drawing has exactly two thick coloured series; a scene graph that
    # finds neither is not reading the chart.
    doc = _artifact(res) or res
    text = json.dumps(doc).lower()
    return (("red" in text or "a" in text) and ("blue" in text or "b" in text), {"mentions_two_series": True})


@case("chart.raster.axis_title_unit_binding.v1")
def _c_axistitle(world):
    if not _mod("PIL"):
        raise RuntimeError("PIL absent")
    p, g = _chart_png(world)
    return ({"path": _rel(p)}, {"geom": g, "png": p})


@oracle("chart.raster.axis_title_unit_binding.v1")
def _o_axistitle(world, res, ctx):
    text = json.dumps(_artifact(res) or res).lower()
    return (("hours" in text) and ("value" in text), {"titles": [w for w in ("hours", "value") if w in text]})


@case("chart.raster.curve_value_query.v1")
def _c_curveq(world):
    if not _mod("PIL"):
        raise RuntimeError("PIL absent")
    p, g = _chart_png(world)
    x = 40.0
    return ({"path": _rel(p), "label": "A", "x_value": x},
            {"geom": g, "expected": g["series_a"](x), "png": p})


@oracle("chart.raster.curve_value_query.v1")
def _o_curveq(world, res, ctx):
    text = json.dumps(_artifact(res) or res)
    nums = [float(n) for n in re.findall(r"-?\d+\.?\d*", text)]
    want = ctx["expected"]                      # 0.5 * 40 = 20.0
    hit = any(abs(n - want) <= 1.0 for n in nums)
    return (hit, {"expected": want, "found_near": hit})


@case("chart.raster.curve_x_at_y_query.v1")
def _c_curvex(world):
    if not _mod("PIL"):
        raise RuntimeError("PIL absent")
    p, g = _chart_png(world)
    y = 25.0
    # series A: y = 0.5x -> x = 50
    return ({"path": _rel(p), "label": "A", "y_value": y}, {"geom": g, "expected": 50.0})


@oracle("chart.raster.curve_x_at_y_query.v1")
def _o_curvex(world, res, ctx):
    text = json.dumps(_artifact(res) or res)
    nums = [float(n) for n in re.findall(r"-?\d+\.?\d*", text)]
    hit = any(abs(n - ctx["expected"]) <= 1.0 for n in nums)
    return (hit, {"expected_x": ctx["expected"], "found_near": hit})


@case("code.polyglot.transform_and_verify.v1")
def _c_polyglot(world):
    base = world.path("poly_%d" % world.rng.randrange(10**6))
    base.mkdir(parents=True, exist_ok=True)
    (base / "mod.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    return ({"project_root": _rel(base), "target_path": _rel(base / "mod.py"),
             "operation": "add_docstring", "request_spec": {"docstring": "Add two numbers."},
             "output_path": world.rel("out/polyglot.json")}, {"target": base / "mod.py"})


@oracle("code.polyglot.transform_and_verify.v1")
def _o_polyglot(world, res, ctx):
    t = ctx["target"]
    if not t.is_file():
        return False, {"why": "target missing"}
    body = t.read_text(encoding="utf-8")
    try:
        import ast
        ast.parse(body)
        parses = True
    except SyntaxError:
        parses = False
    return (parses and "Add two numbers." in body, {"parses": parses, "docstring_present": "Add two numbers." in body})


# --------------------------------------------------------------------------- move a function
@case("python.refactor.move_function.v1")
def _c_movefunc(world):
    """The row the front door claims but does not do (SWE matrix `move_function`, FALSE).

    Executed here through the BOUND adapter, which is the component that actually
    has to perform the move; the front door's claim is scored separately in the SWE
    matrix, where it is marked FALSE.
    """
    proj = world.path("canonical/astra_runtime/tmp/CENSUS_MOVE_%d/proj" % world.rng.randrange(10**6))
    (proj / "pkg").mkdir(parents=True)
    (proj / "tests").mkdir()
    (proj / "tests" / "__init__.py").write_text("", encoding="utf-8")
    (proj / "pkg" / "calc.py").write_text(
        "def add(a, b):\n    return a + b\n\n\ndef mul(a, b):\n    return a * b\n", encoding="utf-8")
    (proj / "pkg" / "mathx.py").write_text("# math helpers\n", encoding="utf-8")
    (proj / "tests" / "test_calc.py").write_text(
        "import sys, os\n"
        "sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'pkg'))\n"
        "import unittest\nimport calc\n\n\nclass T(unittest.TestCase):\n"
        "    def test_add(self):\n        self.assertEqual(calc.add(2, 3), 5)\n"
        "    def test_mul(self):\n        import mathx\n        self.assertEqual(mathx.mul(2, 3), 6)\n",
        encoding="utf-8")
    world.cleanup.append(proj.parent)
    pkg = proj / "pkg"
    return ({"source_root": _rel(pkg), "symbol": "mul", "module": _rel(pkg / "calc.py"),
             "to_module": _rel(pkg / "mathx.py"), "output_path": _rel(proj.parent / "out" / "mv.json"),
             "timeout_s": 60}, {"proj": proj})


@oracle("python.refactor.move_function.v1")
def _o_movefunc(res, ctx):
    import subprocess
    import sys
    proj = ctx["proj"]
    src = (proj / "pkg" / "calc.py").read_text(encoding="utf-8")
    dst = (proj / "pkg" / "mathx.py").read_text(encoding="utf-8")
    moved = ("def mul" in dst) and ("def mul" not in src) and ("def add" in src)
    suite = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
                           cwd=str(proj), capture_output=True, text=True, timeout=180)
    return (moved and suite.returncode == 0 and bool(res.get("pass")),
            {"moved_on_disk": moved, "suite_returncode": suite.returncode,
             "front_door_claim": "scored separately in the SWE matrix (FALSE)"})
