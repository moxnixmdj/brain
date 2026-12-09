"""Fresh real-task stream: mine bug-fix commits from live GitHub, gate them two-sided.

Why this exists
---------------
Every benchmark number in this repository is either stale (saved receipts from
Nov 11-13) or contaminated (SWE-bench Verified: OpenAI's Feb 2026 audit found
59.4% of the hardest failed tests broken, and every frontier model had seen the
solutions).  A system that claims "frontier parity" needs an instrument that is
(a) real, (b) fresh, (c) verified by execution, (d) impossible to have been
trained on.  Commits merged in the last weeks satisfy all four.

Method (same gate as SWE-bench Pro V2, 2026-09-22)
--------------------------------------------------
For a commit that changes both source and tests:
  base   = repository at the parent commit (tarball, no .git -> no git-log cheat)
  test   = the commit's test files, copied over the base
  gold   = the commit's non-test files
  F2P    = tests that FAIL on base+test and PASS on base+test+gold
  P2P    = a sample of other tests that PASS on both
A task is admitted only if F2P is non-empty (empty patch fails) and P2P holds
(gold patch passes) -- the two-sided gate.

Output: one directory per task under $FRESH_STREAM_DATA (default
/home/user/fresh_stream_data/tasks/<id>/) holding task.json, base.tar.gz and the
before/after bytes of every changed file.  Nothing here is committed to git.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import pathlib
import random
import re
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

DATA = pathlib.Path(os.environ.get("FRESH_STREAM_DATA", "/home/user/fresh_stream_data"))
ENVS = pathlib.Path(os.environ.get("FRESH_STREAM_ENVS", "/home/user/stream_envs"))
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""

FIX_RE = re.compile(
    r"\b(fix|bug|correct|handle|avoid|prevent|resolve|crash|error|edge|off.by|regression|"
    r"raise|wrong|invalid|broken|fail|panic|leak|overflow|underflow|None|empty|zero)\w*", re.I)
# A changed file only counts as "the test" if it is itself a test module: a
# helper or conftest under tests/ collects zero tests and gates nothing.
TEST_PATH_RE = re.compile(r"(^|/)test_[^/]*\.py$|_test\.py$")
MERGE_RE = re.compile(r"^Merge (pull request|branch|remote)", re.I)

MAX_SRC_LINES = 60
MAX_TEST_LINES = 200
MAX_SRC_FILES = 4
MAX_TEST_FILES = 3
P2P_SAMPLE = 100
P2P_FAST = 25
P2P_TIMEOUT_S = 300
PYTEST_TIMEOUT_S = 420
PER_TEST_TIMEOUT_S = 30


# ----------------------------------------------------------------- github api
def gh(url: str, *, raw: bool = False, tries: int = 4):
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}" if TOKEN else "",
        "Accept": "application/vnd.github+json",
        "User-Agent": "brain-fresh-stream",
    })
    for k in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as f:
                body = f.read()
                return body if raw else json.loads(body)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429, 502, 503) and k < tries - 1:
                time.sleep(5 * (k + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if k < tries - 1:
                time.sleep(3 * (k + 1))
                continue
            raise


def list_commits(repo: str, since: str, per_page: int = 100) -> list[dict]:
    out, page = [], 1
    while page <= 3:
        batch = gh(f"https://api.github.com/repos/{repo}/commits?since={since}"
                   f"&per_page={per_page}&page={page}")
        if not batch:
            break
        out.extend(batch)
        if len(batch) < per_page:
            break
        page += 1
    return out


def commit_detail(repo: str, sha: str) -> dict:
    return gh(f"https://api.github.com/repos/{repo}/commits/{sha}")


def file_bytes(repo: str, path: str, ref: str) -> bytes | None:
    try:
        d = gh(f"https://api.github.com/repos/{repo}/contents/{path}?ref={ref}")
    except urllib.error.HTTPError:
        return None
    if isinstance(d, dict) and d.get("encoding") == "base64":
        return base64.b64decode(d["content"])
    return None


def tarball(repo: str, ref: str) -> bytes:
    return gh(f"https://codeload.github.com/{repo}/tar.gz/{ref}", raw=True)


# ----------------------------------------------------------------- selection
def is_test_path(p: str) -> bool:
    return bool(TEST_PATH_RE.search(p))


def classify(detail: dict) -> dict | None:
    files = detail.get("files") or []
    src, tst = [], []
    for f in files:
        p = f["filename"]
        if f.get("status") not in ("added", "modified"):
            return None  # removed / renamed: keep the gate simple
        if not p.endswith(".py"):
            continue
        (tst if is_test_path(p) else src).append(f)
    if not src or not tst:
        return None
    if len(src) > MAX_SRC_FILES or len(tst) > MAX_TEST_FILES:
        return None
    if sum(f["additions"] + f["deletions"] for f in src) > MAX_SRC_LINES:
        return None
    if sum(f["additions"] + f["deletions"] for f in tst) > MAX_TEST_LINES:
        return None
    if any("patch" not in f for f in src + tst):
        return None  # diff truncated by GitHub
    return {"src": [f["filename"] for f in src], "tst": [f["filename"] for f in tst]}


# ----------------------------------------------------------------- workspace
def extract_base(tar_bytes: bytes, dest: pathlib.Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:gz") as tf:
        members = tf.getmembers()
        root = members[0].name.split("/")[0]
        safe = []
        for m in members:
            rel = m.name[len(root) + 1:] if m.name.startswith(root + "/") else m.name
            if not rel or rel.startswith("..") or "/../" in rel:
                continue
            m.name = rel
            safe.append(m)
        tf.extractall(dest, members=safe)


def materialize(task_dir: pathlib.Path, work: pathlib.Path, *, with_gold: bool) -> None:
    if work.exists():
        shutil.rmtree(work)
    extract_base((task_dir / "base.tar.gz").read_bytes(), work)
    meta = json.loads((task_dir / "task.json").read_text())
    for rel in meta["test_files"]:
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_bytes((task_dir / "files" / (rel + ".after")).read_bytes())
    if with_gold:
        for rel in meta["src_files"]:
            (work / rel).write_bytes((task_dir / "files" / (rel + ".after")).read_bytes())


# ----------------------------------------------------------------- test runs
def pytest_env(python: str, work: pathlib.Path) -> dict:
    env = dict(os.environ)
    pp = [str(work)]
    if (work / "src").is_dir():
        pp.append(str(work / "src"))
    env["PYTHONPATH"] = os.pathsep.join(pp + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else []))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONHASHSEED"] = "0"
    env.pop("PYTEST_ADDOPTS", None)
    return env


VERDICT_PLUGIN = '''
import json, os

def pytest_runtest_logreport(report):
    out = os.environ.get("FS_VERDICT_OUT")
    if not out:
        return
    if report.when == "setup":
        if report.outcome == "passed":
            return
        st = "SKIPPED" if report.outcome == "skipped" else "ERROR"
    elif report.when == "call":
        st = {"passed": "PASSED", "failed": "FAILED", "skipped": "SKIPPED"}[report.outcome]
    else:
        return
    with open(out, "a") as f:
        f.write(json.dumps([report.nodeid, st]) + "\\n")
'''


def run_pytest(python: str, work: pathlib.Path, targets: list[str], *,
               timeout_s: int = PYTEST_TIMEOUT_S) -> tuple[dict, str]:
    """Return ({nodeid: status}, raw output).  Node ids are pytest's own."""
    plug_dir = DATA / "_plugin"
    plug_dir.mkdir(parents=True, exist_ok=True)
    (plug_dir / "fs_verdict.py").write_text(VERDICT_PLUGIN, encoding="utf-8")
    out_file = work / "_verdicts.jsonl"
    if out_file.exists():
        out_file.unlink()
    cmd = [python, "-m", "pytest", "-q", "--tb=no", "-p", "no:cacheprovider", "-p", "fs_verdict",
           f"--timeout={PER_TEST_TIMEOUT_S}", "-o", "addopts=", "-o", "testpaths="]
    cmd += targets
    env = pytest_env(python, work)
    env["FS_VERDICT_OUT"] = str(out_file)
    env["PYTHONPATH"] = str(plug_dir) + os.pathsep + env["PYTHONPATH"]
    try:
        p = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=timeout_s)
        out = (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired as e:
        out = "TIMEOUT " + str(e)
    verdicts: dict[str, str] = {}
    if out_file.exists():
        for line in out_file.read_text().splitlines():
            try:
                nid, st = json.loads(line)
                verdicts[nid] = st
            except Exception:
                pass
        out_file.unlink()
    return verdicts, out


def collect_nodeids(python: str, work: pathlib.Path) -> list[str]:
    p = subprocess.run([python, "-m", "pytest", "-q", "--collect-only", "-p", "no:cacheprovider",
                        "-o", "addopts=", "-o", "testpaths="],
                       cwd=work, env=pytest_env(python, work), capture_output=True, text=True,
                       timeout=PYTEST_TIMEOUT_S)
    ids = []
    for line in p.stdout.splitlines():
        line = line.strip()
        if "::" in line and not line.startswith("<") and " " not in line:
            ids.append(line)
    return ids


# ----------------------------------------------------------------- env setup
def ensure_env(repo: str, work: pathlib.Path) -> str | None:
    slug = repo.replace("/", "__")
    envdir = ENVS / slug
    py = envdir / "bin" / "python"
    if py.exists():
        return str(py)
    envdir.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "-m", "venv", str(envdir)], check=True, capture_output=True)
    pip = [str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    # Tarballs carry no .git, so setuptools-scm / vcs-versioning cannot derive a
    # version; give them one instead of failing the whole repository.
    build_env = dict(os.environ)
    build_env["SETUPTOOLS_SCM_PRETEND_VERSION"] = "0.0.0"
    build_env["VCS_VERSIONING_PRETEND_VERSION"] = "0.0.0"
    build_env["HATCH_VCS_PRETEND_VERSION"] = "0.0.0"
    subprocess.run(pip + ["-U", "pip", "setuptools", "wheel", "pytest", "pytest-timeout"],
                   capture_output=True, timeout=600, env=build_env)
    ok = False
    for extra in (".[tests]", ".[test]", "."):
        r = subprocess.run(pip + ["-e", extra], cwd=work, capture_output=True, text=True,
                           timeout=900, env=build_env)
        if r.returncode == 0:
            ok = True
            break
    for req in ("tests/requirements.txt", "test-requirements.txt", "requirements-dev.txt"):
        if (work / req).exists():
            subprocess.run(pip + ["-r", req], cwd=work, capture_output=True, timeout=900, env=build_env)
    for pkg in ("hypothesis", "freezegun", "pytest-mock", "mock"):
        subprocess.run(pip + [pkg], capture_output=True, timeout=600, env=build_env)
    return str(py) if ok else None


# ----------------------------------------------------------------- harvest
def harvest_repo(repo: str, since: str, limit: int, log) -> list[str]:
    slug = repo.replace("/", "__")
    made: list[str] = []
    try:
        commits = list_commits(repo, since)
    except Exception as e:
        log(f"[{repo}] commit listing failed: {e}")
        return made
    cands = []
    for c in commits:
        msg = c["commit"]["message"]
        if MERGE_RE.search(msg) or not FIX_RE.search(msg.split("\n")[0]):
            continue
        if len(c.get("parents", [])) != 1:
            continue
        cands.append(c)
    log(f"[{repo}] {len(commits)} commits, {len(cands)} fix-ish candidates")
    env_ready = False
    python = None
    for c in cands:
        if len(made) >= limit:
            break
        sha = c["sha"]
        parent = c["parents"][0]["sha"]
        tid = f"{slug}__{sha[:10]}"
        tdir = DATA / "tasks" / tid
        if (tdir / "task.json").exists():
            made.append(tid)
            continue
        try:
            detail = commit_detail(repo, sha)
        except Exception as e:
            log(f"[{repo}] {sha[:8]} detail failed: {e}")
            continue
        cls = classify(detail)
        if cls is None:
            continue
        # fetch bytes for every changed file, before and after
        files_dir = tdir / "files"
        files_dir.mkdir(parents=True, exist_ok=True)
        ok = True
        for rel in cls["src"] + cls["tst"]:
            for ref, tag in ((parent, "before"), (sha, "after")):
                b = file_bytes(repo, rel, ref)
                if b is None:
                    ok = False
                    break
                dst = files_dir / f"{rel}.{tag}"
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(b)
            if not ok:
                break
        if not ok:
            shutil.rmtree(tdir, ignore_errors=True)
            continue
        try:
            (tdir / "base.tar.gz").write_bytes(tarball(repo, parent))
        except Exception as e:
            log(f"[{repo}] {sha[:8]} tarball failed: {e}")
            shutil.rmtree(tdir, ignore_errors=True)
            continue
        meta = {
            "id": tid, "repo": repo, "fix_sha": sha, "parent_sha": parent,
            "date": c["commit"]["committer"]["date"],
            "message": c["commit"]["message"],
            "src_files": cls["src"], "test_files": cls["tst"],
            "src_lines_changed": sum(f["additions"] + f["deletions"]
                                     for f in detail["files"] if f["filename"] in cls["src"]),
        }
        (tdir / "task.json").write_text(json.dumps(meta, indent=1))
        work = DATA / "work" / tid
        try:
            materialize(tdir, work, with_gold=False)
            if not env_ready:
                python = ensure_env(repo, work)
                if python is None:
                    log(f"[{repo}] environment setup failed; skipping repo")
                    shutil.rmtree(tdir, ignore_errors=True)
                    shutil.rmtree(work, ignore_errors=True)
                    return made
                env_ready = True
            gold = DATA / "work" / (tid + "__gold")
            materialize(tdir, gold, with_gold=True)
            t0 = time.time()
            v_base, out_base = run_pytest(python, work, cls["tst"])
            v_gold, out_gold = run_pytest(python, gold, cls["tst"])
            f2p = sorted(n for n, s in v_base.items() if s in ("FAILED", "ERROR") and v_gold.get(n) == "PASSED")
            f2p_assert = sorted(n for n in f2p if v_base.get(n) == "FAILED")
            f2p_error = sorted(n for n in f2p if v_base.get(n) == "ERROR")
            if not f2p:
                log(f"[{repo}] {sha[:8]} rejected: no fail->pass test "
                    f"({len(v_base)} collected, {sum(s=='FAILED' for s in v_base.values())} failing before)")
                shutil.rmtree(tdir, ignore_errors=True)
                shutil.rmtree(work, ignore_errors=True)
                shutil.rmtree(gold, ignore_errors=True)
                continue
            # P2P sample from untouched test files
            ids = collect_nodeids(python, gold)
            tstset = set(cls["tst"])
            pool = [n for n in ids if n.split("::", 1)[0] not in tstset]
            rng = random.Random(sha)
            rng.shuffle(pool)
            sample = pool[:P2P_SAMPLE]
            p2p: list[str] = []
            if sample:
                vb2, _ = run_pytest(python, work, sample, timeout_s=P2P_TIMEOUT_S)
                vg2, _ = run_pytest(python, gold, sample, timeout_s=P2P_TIMEOUT_S)
                p2p = sorted(n for n in sample if vb2.get(n) == "PASSED" and vg2.get(n) == "PASSED")
            if len(p2p) < 5 and pool:
                log(f"[{repo}] {sha[:8]} rejected: P2P too small ({len(p2p)})")
                shutil.rmtree(tdir, ignore_errors=True)
                shutil.rmtree(work, ignore_errors=True)
                shutil.rmtree(gold, ignore_errors=True)
                continue
            meta.update({"f2p": f2p, "f2p_assert": f2p_assert, "f2p_error": f2p_error,
                         "p2p": p2p, "p2p_fast": p2p[:P2P_FAST], "python": python,
                         "gate_seconds": round(time.time() - t0, 1),
                         "n_collected_in_changed_files": len(v_base)})
            tmp = tdir / "task.json.tmp"
            tmp.write_text(json.dumps(meta, indent=1))
            os.replace(tmp, tdir / "task.json")  # atomic: readers never see a half-gated task
            made.append(tid)
            log(f"[{repo}] {sha[:8]} ADMITTED f2p={len(f2p)} (assert={len(f2p_assert)} "
                f"error={len(f2p_error)}) p2p={len(p2p)} src_lines={meta['src_lines_changed']} "
                f"({meta['gate_seconds']}s)")
        except Exception as e:
            log(f"[{repo}] {sha[:8]} gate error: {type(e).__name__}: {e}")
            shutil.rmtree(tdir, ignore_errors=True)
        finally:
            shutil.rmtree(DATA / "work" / tid, ignore_errors=True)
            shutil.rmtree(DATA / "work" / (tid + "__gold"), ignore_errors=True)
    return made


DEFAULT_REPOS = [
    "more-itertools/more-itertools", "mahmoud/boltons", "pallets/click", "pallets/markupsafe",
    "python-jsonschema/jsonschema", "marshmallow-code/marshmallow", "jazzband/tablib",
    "r1chardj0n3s/parse", "jazzband/inflect", "dateutil/dateutil", "pypa/packaging",
    "pyparsing/pyparsing", "tkem/cachetools", "Suor/funcy", "jab/bidict", "seperman/deepdiff",
    "un33k/python-slugify", "jquast/wcwidth", "python-attrs/attrs", "python-attrs/cattrs",
    "dry-python/returns", "agronholm/anyio", "pallets/werkzeug", "pallets/flask",
    "jd/tenacity", "tox-dev/tox", "pypa/virtualenv",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", nargs="*", default=DEFAULT_REPOS)
    ap.add_argument("--since", default="2026-09-01T00:00:00Z")
    ap.add_argument("--limit", type=int, default=8, help="max admitted tasks per repo")
    ap.add_argument("--log", default=str(DATA / "harvest.log"))
    a = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    logf = open(a.log, "a", buffering=1)

    def log(msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        print(line, flush=True)
        logf.write(line + "\n")

    allmade: list[str] = []
    for repo in a.repos:
        allmade += harvest_repo(repo, a.since, a.limit, log)
    log(f"DONE admitted={len(allmade)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
