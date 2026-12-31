#!/usr/bin/env python3
"""Compile the whole live Brain into one content-addressed model artifact.

What this is
------------
The repository already owns a large, heterogeneous capability surface:

* the live verified capability registry (promoted bound capabilities plus
  receipt-backed executions) served by ``live_integrated_brain_v1``;
* the unified cognitive fabric's engine modes;
* internalized skill procedures (``SKILL.md``) that were harvested from
  white-box donors and kept as Brain-owned text;
* the laws, research notes, governance records and orientation documents that
  define what the machine is allowed to mean by "capable".

What it did not own was *one thing*: a single artifact that can be loaded,
hashed, shipped, and executed as a model of all of that. This compiler produces
that artifact.

What the artifact is and is not
-------------------------------
It is a **compiled projection**, not a new authority:

* capabilities are *descriptors plus routes*.  Execution still goes through the
  existing verified adapter, which re-reads the live registry and re-checks the
  independent-verification evidence at call time.  Deleting a capability from
  the live registry therefore disables it in the model; the model cannot
  promote, widen, or launder anything.
* knowledge is an *index*, not an embedded copy.  The repo's theory keeps
  knowledge external and just-in-time, so the model stores content hashes,
  headings, and retrieval terms, and the runtime opens the file only when a
  query asks for it.  No text is counted as capability.
* there are no trained weights in this artifact and it does not claim any.  It
  is the deterministic executable model of what Brain currently owns.  Learned
  mechanisms (the H100 parametric packs) keep their own verification records
  and are referenced, not silently absorbed.

Determinism
-----------
No timestamps, no environment-derived values, and no unsorted iteration enter
the artifact.  Compiling twice from the same tree produces byte-identical
output, and the ``digest`` block hashes the canonical JSON of the artifact with
that block removed.  ``compile_model()`` is the only writer.
"""
from __future__ import annotations

import ast
import hashlib
import json
import marshal
import os
import re
import sys
import time
import warnings
from pathlib import Path
from typing import Any, Iterable, Mapping

_REPO_ROOT_STR = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT_STR not in sys.path:
    sys.path.insert(0, _REPO_ROOT_STR)

_DBSP_CACHE_VERSION = 3


class _RepoTreeSnapshot:
    """Wave 31 Elon-speed single-pass repository `os.scandir` snapshot shared across all compile stages."""

    def __init__(self, root_str: str) -> None:
        self.root_str = root_str
        skip_dirs = frozenset({".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules", ".venv", "venv"})
        all_files: list[tuple[str, str, os.stat_result]] = []
        stat_by_rel: dict[str, os.stat_result] = {}
        by_top: dict[str, list[tuple[str, str, os.stat_result]]] = {}
        py_by_top: dict[str, list[tuple[str, str, os.stat_result]]] = {}
        stack: list[tuple[str, str]] = [(root_str, "")]
        while stack:
            cur_dir, cur_rel = stack.pop()
            try:
                with os.scandir(cur_dir) as it:
                    for entry in it:
                        name = entry.name
                        rel = f"{cur_rel}/{name}" if cur_rel else name
                        try:
                            is_dir = entry.is_dir(follow_symlinks=True)
                        except OSError:
                            continue
                        if is_dir:
                            if name in skip_dirs:
                                continue
                            stack.append((entry.path, rel))
                            continue
                        try:
                            if not entry.is_file(follow_symlinks=True):
                                continue
                            st = entry.stat(follow_symlinks=True)
                        except OSError:
                            continue
                        item = (entry.path, rel, st)
                        all_files.append(item)
                        stat_by_rel[rel] = st
            except OSError:
                continue
        all_files.sort(key=lambda item: item[1].split("/"))
        self.all_files = all_files
        self.stat_by_rel = stat_by_rel
        py_files: list[tuple[str, str, os.stat_result]] = []
        for item in all_files:
            rel = item[1]
            slash = rel.find("/")
            top = rel[:slash] if slash != -1 else ""
            by_top.setdefault(top, []).append(item)
            if rel.endswith(".py"):
                py_files.append(item)
                py_by_top.setdefault(top, []).append(item)
        self.py_files = py_files
        self.by_top = by_top
        self.py_by_top = py_by_top

    def under(
        self,
        rel_root: str,
        *,
        suffix: str | None = None,
        skip_dirs: frozenset[str] = frozenset(),
        skip_rel_prefixes: tuple[str, ...] = (),
    ) -> list[tuple[str, str, os.stat_result]]:
        prefix = rel_root.strip("/")
        if prefix:
            slash = prefix.find("/")
            top = prefix[:slash] if slash != -1 else prefix
            pool = (self.py_by_top if suffix == ".py" else self.by_top).get(top, ())
            prefix_slash = prefix + "/"
        else:
            pool = self.py_files if suffix == ".py" else self.all_files
            prefix_slash = ""
        out: list[tuple[str, str, os.stat_result]] = []
        for item in pool:
            rel = item[1]
            if prefix_slash and not rel.startswith(prefix_slash):
                continue
            if suffix is not None and suffix != ".py" and not rel.endswith(suffix):
                continue
            if skip_dirs:
                parts = rel.split("/")[:-1]
                if any(p in skip_dirs for p in parts):
                    continue
            if skip_rel_prefixes and any(rel == p or rel.startswith(p + "/") for p in skip_rel_prefixes):
                continue
            out.append(item)
        return out


def _fast_scandir_files(
    root_str: str,
    rel_root: str,
    *,
    suffix: str | None = None,
    skip_dirs: frozenset[str] = frozenset({".git", "__pycache__"}),
    skip_rel_prefixes: tuple[str, ...] = (),
) -> list[tuple[str, str, os.stat_result]]:
    """Wave 21 Elon-speed `os.scandir` walker returning `(abs_path, rel_posix, stat)` sorted identically to `Path`."""
    start = os.path.join(root_str, rel_root) if rel_root else root_str
    if not os.path.isdir(start):
        return []
    out: list[tuple[str, str, os.stat_result]] = []
    stack: list[tuple[str, str]] = [(start, rel_root.strip("/"))]
    while stack:
        cur_dir, cur_rel = stack.pop()
        try:
            with os.scandir(cur_dir) as it:
                for entry in it:
                    name = entry.name
                    rel = f"{cur_rel}/{name}" if cur_rel else name
                    try:
                        is_dir = entry.is_dir(follow_symlinks=True)
                    except OSError:
                        continue
                    if is_dir:
                        if name in skip_dirs:
                            continue
                        if skip_rel_prefixes and any(rel == p or rel.startswith(p + "/") for p in skip_rel_prefixes):
                            continue
                        stack.append((entry.path, rel))
                        continue
                    if suffix is not None and not name.endswith(suffix):
                        continue
                    if skip_rel_prefixes and any(rel == p or rel.startswith(p + "/") for p in skip_rel_prefixes):
                        continue
                    try:
                        if not entry.is_file(follow_symlinks=True):
                            continue
                        st = entry.stat(follow_symlinks=True)
                    except OSError:
                        continue
                    out.append((entry.path, rel, st))
        except OSError:
            continue
    out.sort(key=lambda item: item[1].split("/"))
    return out


class _DBSPCompileCache:
    """Wave 14 DBSP / Merkle per-file incremental compile cache (O(|Δ|) vs O(|DB|)).

    Keyed strictly by ``(rel_posix, mtime_ns, size)`` per source file so any modified
    file is recomputed immediately while unchanged files avoid redundant AST/JSON
    parsing. Stored inside ``canonical/runtime/__pycache__/`` (gitignored) and
    bypassed when ``BRAIN_COMPILE_NO_CACHE=1``.
    """

    def __init__(self, base: Path) -> None:
        self.enabled = os.environ.get("BRAIN_COMPILE_NO_CACHE", "").strip() not in ("1", "true", "yes")
        self.path = base / "canonical" / "runtime" / "__pycache__" / "compile_brain_unified_model_dbsp_v1.marshal"
        self.tables: dict[str, dict[str, tuple[int, int, Any]]] = {
            "imports": {},
            "source": {},
            "harvest": {},
            "research": {},
            "adapter_ast": {},
            "knowledge": {},
            "ext_imports": {},
            "ext_source": {},
            "adapter_deps": {},
            "sha256": {},
            "meta": {},
        }
        self.dirty = False
        if self.enabled and self.path.is_file():
            try:
                raw = marshal.loads(self.path.read_bytes())
                if isinstance(raw, dict) and raw.get("v") == _DBSP_CACHE_VERSION:
                    for k in self.tables:
                        blk = raw.get(k)
                        if isinstance(blk, dict):
                            self.tables[k] = blk
            except Exception:
                pass

    def get(self, table: str, rel: str, st: os.stat_result) -> tuple[bool, Any]:
        if not self.enabled:
            return False, None
        entry = self.tables[table].get(rel)
        if entry is not None and entry[0] == st.st_mtime_ns and entry[1] == st.st_size:
            return True, entry[2]
        return False, None

    def put(self, table: str, rel: str, st: os.stat_result, value: Any) -> None:
        if not self.enabled:
            return
        self.tables[table][rel] = (int(st.st_mtime_ns), int(st.st_size), value)
        self.dirty = True

    def save(self) -> None:
        if not self.enabled or not self.dirty:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(f".tmp.{os.getpid()}")
            payload = {"v": _DBSP_CACHE_VERSION, **self.tables}
            tmp.write_bytes(marshal.dumps(payload, 4))
            os.replace(tmp, self.path)
            self.dirty = False
        except Exception:
            pass

SCHEMA = "PROJECT_BRAIN_UNIFIED_MODEL_V1"
MODEL_ID = "BRAIN-UNIFIED-MODEL-V1"
MODEL_VERSION = 1
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json"
DEFAULT_CORE_OUTPUT = "canonical/unified_model/BRAIN_UNIFIED_CORE_V1.json"
FABRIC_PATH = "canonical/runtime/unified_cognitive_fabric_v1.py"
REGISTRY_PATH = "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json"

# Retrieval is intentionally simple and deterministic. A token that appears in
# every capability carries no routing information; ``_idf_weight`` below makes
# that mechanical rather than a hand-tuned keyword list.
STOPWORDS = frozenset(
    """
    a an and are as at be by can could do does for from has have how i if in into
    is it its of on or our that the their them then there these this to using was
    we what when where which who why will with without you your
    """.split()
)

# Knowledge sources: markdown that carries law, research, orientation or
# procedure.  Superseded files stay in the index (history is useful context) but
# are labelled by the version rule, never presented as current authority.
KNOWLEDGE_GLOBS = (
    "*.md",
    "canonical/README.md",
    "canonical/laws/*.md",
    "canonical/research/**/*.md",
    "canonical/governance/*.md",
    "canonical/reasoning/*.md",
    "canonical/evidence/*.md",
    "canonical/handoffs/*.md",
    "canonical/verification/*.md",
    "canonical/capabilities/**/*.md",
    "canonical/research_sources/**/*.md",
)
KNOWLEDGE_EXCLUDE_PREFIXES = (
    "canonical/astra_runtime/tmp/",
    "canonical/capabilities/internalized/software_engineering/mini_swe_agent_02",
)
STRUCTURED_KNOWLEDGE_PATHS = (
    "canonical/governance/REAL_MISSION_OBJECTIVE_20261008_V1.json",
    "canonical/governance/CURRENT_TERMINAL_AUTHORITY.json",
    "canonical/verification/HONEST_SUITE_BASELINE_20261014_V1.json",
)
STRUCTURED_KNOWLEDGE_GLOBS = ("canonical/capabilities/frontier/*.json", "canonical/knowledge/*.jsonl")

HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_+.-]*")
PLACEHOLDER_RE = re.compile(r"\$\{input\.([A-Za-z0-9_]+)\}")


class UnifiedModelCompileError(ValueError):
    """A compile input was missing or contradicted the canon."""


# --------------------------------------------------------------------------- bytes


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest_value(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest_file(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def artifact_digest(model: Mapping[str, Any]) -> str:
    """Digest of the model with its own digest block removed."""
    body = {k: v for k, v in model.items() if k != "digest"}
    return digest_value(body)


# --------------------------------------------------------------------------- text


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for token in TOKEN_RE.findall(str(text or "").casefold()):
        token = token.strip("._-")
        if len(token) < 2 or token in STOPWORDS:
            continue
        out.append(token)
    return out


def _unique(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in items:
        item = str(raw or "").strip()
        if item and item not in seen:
            seen.add(item)
            out.append(item)
    return out


def _first_paragraph(text: str) -> str:
    paragraph: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("```"):
            if paragraph:
                break
            continue
        paragraph.append(stripped)
    return " ".join(paragraph)[:400]


def _headings(text: str, limit: int = 40) -> list[str]:
    out: list[str] = []
    for _, title in HEADING_RE.findall(text):
        clean = " ".join(title.split())
        if clean and clean not in out:
            out.append(clean[:160])
        if len(out) >= limit:
            break
    return out


def _term_counts(text: str, limit: int = 48) -> dict[str, int]:
    counts: dict[str, int] = {}
    for token in tokenize(text):
        counts[token] = counts.get(token, 0) + 1
    return dict(
        sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    )


def _bullets(text: str, limit: int = 40) -> list[str]:
    """Extract procedure lines from a SKILL.md.

    Skill files are the Brain-owned residue of a white-box donor: the useful
    procedure, not the donor's runtime.  Keeping the operational lines in the
    model is what makes a skill executable advice rather than a filename.
    """
    out: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith(("- ", "* ", "1. ", "2. ", "3. ", "4. ", "5. ")):
            continue
        clean = " ".join(stripped.lstrip("-*").strip().split())
        if len(clean) < 12:
            continue
        if clean not in out:
            out.append(clean[:280])
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------- law authority


def _law_family_and_version(path: Path) -> tuple[str, int] | None:
    match = re.fullmatch(r"(.+?)_V(\d+)\.md", path.name)
    if not match:
        return None
    return match.group(1), int(match.group(2))


def law_authority_map(law_paths: Iterable[Path]) -> dict[str, str]:
    """Highest version in a family is current; every lower version is history.

    This is the repository's own rule (``README.md`` section 6).  It is applied
    mechanically here so the model can never hand an agent a superseded law as
    if it were current authority.
    """
    highest: dict[str, tuple[int, str]] = {}
    known: list[tuple[str, str, int]] = []
    for path in law_paths:
        parsed = _law_family_and_version(path)
        if parsed is None:
            continue
        rel = path.relative_to(ROOT).as_posix()
        family, version = parsed
        known.append((rel, family, version))
        if family not in highest or version > highest[family][0]:
            highest[family] = (version, rel)
    current = {rel for version, rel in highest.values()}
    out: dict[str, str] = {}
    by_pass: dict[str, bool] = {}
    for path in law_paths:
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")[:4000]
        if re.search(r"status\s*:\s*SUPERSEDED", text, flags=re.IGNORECASE):
            by_pass[rel] = True
    for rel, _, _ in known:
        if rel in current and not by_pass.get(rel):
            out[rel] = "CURRENT_LAW"
        elif by_pass.get(rel):
            out[rel] = "SUPERSEDED_LAW"
        else:
            out[rel] = "HISTORICAL_LAW_VERSION"
    return out


# --------------------------------------------------------------------------- sources


def _cached_digest_file(
    path: Path,
    root: Path,
    cache: _DBSPCompileCache | None,
    *,
    snapshot: _RepoTreeSnapshot | None = None,
    rel_hint: str | None = None,
) -> str:
    if cache is not None and cache.enabled:
        try:
            rel = rel_hint if rel_hint is not None else os.path.relpath(str(path), str(root)).replace("\\", "/")
            st = snapshot.stat_by_rel.get(rel) if snapshot is not None else None
            if st is None:
                st = path.stat()
            hit, val = cache.get("sha256", rel, st)
            if hit and isinstance(val, str):
                return val
            h = digest_bytes(path.read_bytes())
            cache.put("sha256", rel, st, h)
            return h
        except Exception:
            pass
    return digest_file(path)


def _registry_stamp_sig(root: Path, snapshot: _RepoTreeSnapshot | None = None) -> tuple[Any, ...]:
    rels = (
        "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json",
        "canonical/runtime/BOUND_CAPABILITY_REGISTRY_SNAPSHOT_V1.json",
        "canonical/runtime/AUTONOMOUS_CAPABILITY_EXTENDED_REGISTRY_V1.json",
        "canonical/runtime/CAPABILITY_RECEIPT_PROJECTION_V1.json",
    )
    stamps: list[Any] = []
    for r in rels:
        p = root / r
        if p.is_file():
            st = p.stat()
            stamps.append((r, int(st.st_mtime_ns), int(st.st_size)))
        else:
            stamps.append((r, 0, 0))
    ev_dir = root / "canonical/astra_runtime/evidence"
    if ev_dir.is_dir():
        st_d = ev_dir.stat()
        stamps.append(("ev_dir", int(st_d.st_mtime_ns)))
        if snapshot is not None:
            for _a, rel, st in snapshot.under("canonical/astra_runtime/evidence"):
                stamps.append((rel, int(st.st_mtime_ns), int(st.st_size)))
        else:
            for _a, rel, st in _fast_scandir_files(str(root), "canonical/astra_runtime/evidence"):
                stamps.append((rel, int(st.st_mtime_ns), int(st.st_size)))
    return tuple(stamps)


def _live_registry(
    root: Path,
    *,
    cache: _DBSPCompileCache | None = None,
    snapshot: _RepoTreeSnapshot | None = None,
) -> dict[str, Mapping[str, Any]]:
    sig: tuple[Any, ...] | None = None
    if cache is not None and cache.enabled:
        sig = _registry_stamp_sig(root, snapshot)
        entry = cache.tables["meta"].get("live_registry")
        if entry is not None and entry[0] == len(sig) and entry[1] == 1:
            cached_sig, cached_reg = entry[2]
            if cached_sig == sig and isinstance(cached_reg, dict) and cached_reg:
                return cached_reg
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from canonical.runtime import live_integrated_brain_v1 as live_brain

    registry = live_brain.load_verified_registry()
    if not isinstance(registry, Mapping) or not registry:
        raise UnifiedModelCompileError("LIVE_VERIFIED_REGISTRY_EMPTY")
    out = {str(k): v for k, v in registry.items() if isinstance(v, Mapping)}
    if cache is not None and cache.enabled and sig is not None:
        try:
            cache.tables["meta"]["live_registry"] = (len(sig), 1, (sig, out))
            cache.dirty = True
        except Exception:
            pass
    return out


def _fabric_surfaces(root: Path) -> tuple[dict[str, str], dict[str, str]]:
    """Read the fabric's mode tables without importing ~30 engine modules."""
    path = root / FABRIC_PATH
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: dict[str, dict[str, str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if target.id in {"ENGINE_DESCRIPTORS", "META_ORCHESTRATORS"}:
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, SyntaxError) as exc:
                raise UnifiedModelCompileError(
                    "FABRIC_MODE_TABLE_NOT_LITERAL:" + target.id
                ) from exc
            if not isinstance(value, dict):
                raise UnifiedModelCompileError("FABRIC_MODE_TABLE_NOT_DICT:" + target.id)
            found[target.id] = {str(k): str(v) for k, v in value.items()}
    if "ENGINE_DESCRIPTORS" not in found:
        raise UnifiedModelCompileError("FABRIC_ENGINE_DESCRIPTORS_MISSING")
    return found["ENGINE_DESCRIPTORS"], found.get("META_ORCHESTRATORS", {})


def _placeholders(value: Any) -> list[str]:
    out: list[str] = []

    def walk(item: Any) -> None:
        if isinstance(item, str):
            for name in PLACEHOLDER_RE.findall(item):
                if name not in out:
                    out.append(name)
        elif isinstance(item, Mapping):
            for child in item.values():
                walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)

    walk(value)
    return sorted(out)


def _adapter_imports(root: Path, rel: str | None) -> list[str]:
    if not rel:
        return []
    path = root / rel
    if not path.is_file():
        return []
    try:
        # Repository sources include regex-heavy modules written before raw
        # strings were the norm. Their escape warnings are not this compiler's
        # finding, and printing them would make a deterministic build noisy.
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, UnicodeDecodeError):
        return []
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in modules:
                    modules.append(top)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            top = node.module.split(".")[0]
            if top not in modules:
                modules.append(top)
    return sorted(modules)


def _adapter_path_of(entry: Mapping[str, Any], root: Path) -> str | None:
    """The adapter source a capability will actually run, as a repo-relative path.

    ``source.adapter_path`` is authoritative when the registry states it. When it
    does not, the documented convention applies -- ``astra_runtime`` loads
    ``canonical/runtime/bound_capabilities/<adapter_module>.py`` -- and a file
    that is not there yields None rather than a guess.
    """
    source = entry.get("source") if isinstance(entry.get("source"), Mapping) else {}
    stated = source.get("adapter_path") or source.get("path")
    if stated and (root / str(stated)).is_file():
        return str(stated)
    module_name = entry.get("adapter_module")
    if module_name:
        conventional = "canonical/runtime/bound_capabilities/" + str(module_name) + ".py"
        if (root / conventional).is_file():
            return conventional
    return None


_RUNPY_TARGET = re.compile(r"""["']-m["']\s*,\s*["']([A-Za-z0-9_.]+)["']""")


def _adapter_runpy_targets(root: Path, rel: str | None) -> list[str]:
    """Modules an adapter runs with ``sys.executable -m <module>``.

    ``[sys.executable, "-m", "crosshair", "check", target]`` is the adapter
    stating, in its own source, that the module ``crosshair`` has to be
    importable for it to do anything at all. That is a tree-derived fact about
    the capability, exactly like an ``import`` line, and it was the one
    dependency of ``python.contract.check.crosshair.v1`` that nothing declared:
    the entry records only the PyPI *project* name ``crosshair-tool``, which is
    not the name Python imports, so the capability looked satisfied on a machine
    without it and was selected ahead of everything else for eight of thirteen
    ordinary Python sentences -- then failed every time with
    BOUND_PYPI_SOURCE_INCOMPLETE.
    """
    if not rel:
        return []
    path = root / rel
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return sorted({match.group(1).split(".")[0] for match in _RUNPY_TARGET.finditer(text)})


_SUBPROCESS_CALLS = frozenset({"run", "Popen", "check_output", "check_call", "call"})


def _adapter_executed_programs(root: Path, rel: str | None) -> list[str]:
    """``argv[0]`` of every subprocess the adapter starts, where the source states it.

    ``argv = ["pandoc", str(src), "-o", str(dst)]`` followed by
    ``subprocess.run(argv, ...)`` is the adapter naming the program it cannot
    work without -- as much a declaration as an ``import`` line, and just as
    tree-derived. Nothing in the registry recorded it: an apt-sourced entry
    declares distribution *package* names (``pandoc``, ``zbar-tools``,
    ``poppler-utils``), which are not always the name on PATH, so resolving the
    package name would exclude a capability on a machine that has the tool under
    a different name. argv[0] is the name that will actually be exec'd.

    Only a literal first element is reported. ``[sys.executable, "-m",
    "crosshair", ...]`` names no program -- that dependency is declared by
    ``_adapter_runpy_targets`` -- and a first element computed at run time is
    not a fact about the tree.
    """
    if not rel:
        return []
    path = root / rel
    if not path.is_file():
        return []
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (SyntaxError, UnicodeDecodeError):
        return []

    def head(node: Any) -> str | None:
        if (
            isinstance(node, ast.List)
            and node.elts
            and isinstance(node.elts[0], ast.Constant)
            and isinstance(node.elts[0].value, str)
        ):
            return str(node.elts[0].value)
        return None

    argv_lists: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            found = head(node.value)
            if found is None:
                continue
            for target in node.targets:
                if isinstance(target, ast.Name):
                    argv_lists[target.id] = found
    programs: set[str] = set()
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in _SUBPROCESS_CALLS
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in {"subprocess", "sp"}
            and node.args
        ):
            continue
        first = node.args[0]
        found = head(first)
        if found is None and isinstance(first, ast.Name):
            found = argv_lists.get(first.id)
        if found:
            programs.add(found)
    return sorted(programs)


def _adapter_static_deps(
    root: Path,
    rel: str | None,
    *,
    cache: _DBSPCompileCache | None = None,
) -> tuple[list[str], list[str], list[str]]:
    if not rel:
        return [], [], []
    path = root / rel
    if not path.is_file():
        return [], [], []
    st_dep: os.stat_result | None = None
    if cache is not None and cache.enabled:
        try:
            st_dep = path.stat()
            hit, val = cache.get("adapter_deps", rel, st_dep)
            if hit:
                return list(val[0]), list(val[1]), list(val[2])
        except OSError:
            return [], [], []
    imps = _adapter_imports(root, rel)
    runpy = _adapter_runpy_targets(root, rel)
    progs = _adapter_executed_programs(root, rel)
    if cache is not None and cache.enabled and st_dep is not None:
        cache.put("adapter_deps", rel, st_dep, (tuple(imps), tuple(runpy), tuple(progs)))
    return imps, runpy, progs


def _dependency_declaration(
    entry: Mapping[str, Any],
    root: Path,
    *,
    cache: _DBSPCompileCache | None = None,
) -> dict[str, Any]:
    """Record the capability's *declared* dependencies without probing for them.

    This used to be called ``_dependency_probe`` and it answered "are they
    present here?" by calling ``shutil.which`` and ``importlib.util.find_spec``
    at compile time.  That made the artifact depend on the machine that compiled
    it, which contradicts this module's own contract -- "no environment-derived
    values ... compiling twice from the same tree produces byte-identical
    output".  Measured, it was not a theoretical worry: installing Pillow and
    nothing else changed the model digest from ``4d7e627e...`` to ``8c158876...``
    across 6 capabilities, and the verifier's own
    ``recompilation_is_byte_identical`` case failed on that machine.

    Presence is a property of the machine, not of the tree, so it is no longer
    recorded here.  What is recorded is the tree-derived *declaration*: which
    names would have to resolve, and by which mechanism.  ``UnifiedModel``
    probes them at run time, where the answer is actually true of the machine
    answering.  Nothing here touches the file system or the import state.

    This is deliberately not called "available": BOUND_APT_METADATA_NOT_FOUND
    and a dozen other fail-closed adapter preconditions cannot be decided by
    looking at a file system.  The verifier measures actual execution; this
    field only says what an operator would have to install or import.
    """
    source = entry.get("source") if isinstance(entry.get("source"), Mapping) else {}
    source_type = str(source.get("type") or "unknown")
    adapter_path = source.get("adapter_path") or source.get("path")
    executable = source.get("executable")
    module = source.get("module")

    checked: list[str] = []
    executables: list[str] = []
    kind = "DECLARED_SOURCE_UNKNOWN"

    if executable:
        kind = "EXECUTABLE"
        checked.append(str(executable))
        executables.append(str(executable))
    elif source_type in {"pypi", "npm", "apt", "system_tool", "brain_bound_system_tool"}:
        kind = "PACKAGE_OR_SYSTEM_TOOL"
        if source_type == "npm":
            checked.append("node")
            executables.append("node")
        if module:
            checked.append(str(module))
            # An npm module is resolved by node, not by the Python import
            # machinery, so it is declared but not probed here -- matching the
            # original behaviour, which only probed the npm case via "node".
        # What the adapter itself imports or runs is a tree-derived fact about
        # this capability, and it is the only declaration that survives the
        # difference between a distribution name and an import name. Reading it
        # here keeps the artifact environment-free -- nothing is probed -- while
        # ``UnifiedModel`` resolves the names against the machine that answers.
        adapter_rel = _adapter_path_of(entry, root)
        imps, runpy, progs = _adapter_static_deps(root, adapter_rel, cache=cache)
        for name in sorted(set(imps) | set(runpy)):
            if name in {"__future__"} or name.startswith("canonical"):
                continue
            checked.append(name)
        for name in progs:
            checked.append(name)
            executables.append(name)
    else:
        kind = "PYTHON_SOURCE"
        modules, _, _ = _adapter_static_deps(
            root, str(adapter_path) if adapter_path else None, cache=cache
        )
        if module and str(module) not in modules:
            modules = sorted(set(modules) | {str(module)})
        for name in modules:
            if name in {"__future__"} or name.startswith("canonical"):
                continue
            checked.append(name)
            # Standard-library membership is a property of the interpreter, not
            # of this tree, so it is not filtered here. Resolving a stdlib name
            # succeeds at run time and costs nothing.

    return {
        "kind": kind,
        "declared_dependencies_checked": sorted(set(checked)),
        # Names resolved on PATH. Every other declared name is resolved through
        # the Python import machinery. Stating the exception rather than one
        # method per name keeps the artifact free of restated data.
        "declared_dependency_executables": sorted(set(executables)),
    }


def _capability_row(
    capability_id: str,
    entry: Mapping[str, Any],
    root: Path,
    *,
    cache: _DBSPCompileCache | None = None,
    snapshot: _RepoTreeSnapshot | None = None,
) -> dict[str, Any]:
    template = entry.get("action_template")
    declared = entry.get("declared_action_template")
    contract = declared if isinstance(declared, Mapping) and declared else template
    if not isinstance(contract, Mapping):
        contract = {}

    source = entry.get("source") if isinstance(entry.get("source"), Mapping) else {}
    verification = (
        entry.get("verification") if isinstance(entry.get("verification"), Mapping) else {}
    )
    evidence_path = verification.get("receipt_path") or verification.get("evidence_path")

    keywords = [str(x) for x in (entry.get("keywords") or []) if str(x).strip()]
    id_tokens = tokenize(capability_id.replace("/", " ").replace(".", " "))
    provides = [str(x) for x in (entry.get("provides") or []) if str(x).strip()]
    provide_tokens: list[str] = []
    for item in provides:
        provide_tokens.extend(tokenize(item.replace(".", " ").replace("_", " ")))

    triggers = _unique(
        [k.casefold() for k in keywords]
        + id_tokens
        + provide_tokens
    )

    expect = contract.get("expect") if isinstance(contract.get("expect"), Mapping) else {}
    expected_field = str(expect.get("field") or "").strip() or None

    independent = (
        verification.get("independent_verified") is True
        or verification.get("independently_verified") is True
        or isinstance(verification.get("independently_verified_by"), str)
        or verification.get("producer_independent") is True
    )

    source_path = source.get("adapter_path") or source.get("path")
    source_sha = None
    if isinstance(source_path, str):
        if snapshot is not None and source_path in snapshot.stat_by_rel:
            source_sha = _cached_digest_file(root / source_path, root, cache, snapshot=snapshot, rel_hint=source_path)
        elif (root / source_path).is_file():
            source_sha = _cached_digest_file(root / source_path, root, cache, snapshot=snapshot, rel_hint=source_path)

    evidence_sha = None
    if isinstance(evidence_path, str):
        if snapshot is not None and evidence_path in snapshot.stat_by_rel:
            evidence_sha = _cached_digest_file(root / evidence_path, root, cache, snapshot=snapshot, rel_hint=evidence_path)
        elif (root / evidence_path).is_file():
            evidence_sha = _cached_digest_file(root / evidence_path, root, cache, snapshot=snapshot, rel_hint=evidence_path)

    return {
        "id": capability_id,
        "kind": (
            "RECEIPT_BACKED_CAPABILITY"
            if entry.get("capability_source") == "receipt_projection"
            else "BOUND_CAPABILITY"
        ),
        "registry_status": str(entry.get("status") or "UNSPECIFIED"),
        "incremental_spend_usd": entry.get("incremental_spend_usd", 0),
        "cost": entry.get("cost", 1),
        "triggers": triggers,
        "input_names": _placeholders(contract),
        "input_contract_source": "declared_action_template" if contract is declared else "action_template",
        "output_fields": [expected_field] if expected_field else [],
        "requires": sorted(str(x) for x in (entry.get("requires") or [])),
        "provides": sorted(provides),
        "adapter_module": entry.get("adapter_module"),
        "entrypoint": entry.get("entrypoint"),
        "route": {
            "carrier": "verified_bound_capability_execution_adapter_v1.execute",
            "carrier_path": "canonical/runtime/verified_bound_capability_execution_adapter_v1.py",
            "call": "execute(capability_id, inputs=..., instance_id=...)",
            "authority": "LIVE_VERIFIED_REGISTRY_RECHECKED_AT_CALL_TIME",
        },
        "verification": {
            "independent_verification_evident": independent,
            "mission_id": verification.get("mission_id"),
            "producer_independent": verification.get("producer_independent"),
            "module_sha256": verification.get("module_sha256"),
            "evidence_path": evidence_path,
            "evidence_sha256": evidence_sha,
            "evidence_present_note": (
                "embedding this record does not grant credit; the adapter re-reads "
                "the live registry and its evidence on every call"
            ),
        },
        "provenance": {
            "source_path": source_path,
            "source_sha256": source_sha,
            "source_type": source.get("type"),
            "source_module": source.get("module"),
            "source_executable": source.get("executable"),
        },
        "declared_dependencies": _dependency_declaration(entry, root, cache=cache),
        "platforms": sorted(str(x) for x in (entry.get("platforms") or [])),
    }


# --------------------------------------------------------------------------- grammar


def _build_grammar(capabilities: list[Mapping[str, Any]], engines: list[Mapping[str, Any]]) -> dict[str, Any]:
    rows: list[tuple[str, str, int]] = []
    for cap in capabilities:
        cid = str(cap["id"])
        seen: set[str] = set()
        # A multiword keyword such as "direct label" contributes both of its
        # words; keeping the phrase as a single key would make it unreachable
        # because the runtime tokenizer never produces spaces.
        for trigger in cap.get("triggers") or []:
            for token in tokenize(str(trigger)):
                if token in seen:
                    continue
                seen.add(token)
                rows.append((token, cid, 3 if " " in str(trigger) else 2))
        for token in tokenize(cid):
            if token not in seen:
                rows.append((token, cid, 3))
                seen.add(token)
        # The capability id itself gets the strongest signal when a caller names
        # it, but the runtime also checks the literal id separately.
        rows.append((cid.casefold(), cid, 12))
    for engine in engines:
        eid = str(engine["id"])
        is_federated = engine.get("kind") == "FEDERATED_KERNEL_ENGINE"
        seen_eng: set[str] = set()
        for trigger in engine.get("triggers") or []:
            trig_weight = 3 if (is_federated and " " in str(trigger)) else 2
            for token in tokenize(str(trigger)):
                if token in seen_eng:
                    continue
                seen_eng.add(token)
                rows.append((token, eid, trig_weight))
        rows.append((eid.casefold().replace("engine:", ""), eid, 8))
        rows.append((eid.casefold(), eid, 12))

    postings: dict[str, dict[str, int]] = {}
    doc_freq: dict[str, int] = {}
    for token, cid, weight in rows:
        posting = postings.setdefault(token, {})
        posting[cid] = max(posting.get(cid, 0), weight)
        if token not in doc_freq:
            doc_freq[token] = 0
    for token, posting in postings.items():
        doc_freq[token] = len(posting)

    total = max(1, len(capabilities) + len(engines))
    index: dict[str, dict[str, float]] = {}
    for token in sorted(postings):
        idf = 1.0 + (total / (1.0 + doc_freq[token]))
        index[token] = {
            cid: round(weight * idf, 6)
            for cid, weight in sorted(postings[token].items())
        }

    return {
        "tokenizer": "lowercase-ascii-words-then-stopword-removal",
        "stopwords": sorted(STOPWORDS),
        "index": index,
        "confidence": {
            "minimum_best_score": 1.0,
            "minimum_coverage": 0.34,
            "coverage_definition": "matched_query_tokens / query_tokens",
            "tie_break": "lexicographic capability id",
        },
        "note": (
            "Routing is a deterministic lexical projection of declared triggers. "
            "It fails closed rather than guessing; unknown goals are exposed, not "
            "answered by a model."
        ),
    }


# --------------------------------------------------------------------------- knowledge


def _knowledge_rows(
    root: Path,
    *,
    cache: _DBSPCompileCache | None = None,
    snapshot: _RepoTreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    paths: list[Path] = []
    if snapshot is not None:
        matched_rels: set[str] = set()
        for pattern in KNOWLEDGE_GLOBS + STRUCTURED_KNOWLEDGE_GLOBS:
            if "/**/" in pattern:
                prefix, suffix_pat = pattern.split("/**/", 1)
                suffix = suffix_pat[1:] if suffix_pat.startswith("*") else suffix_pat
                for _abs, rel, _st in snapshot.under(prefix, suffix=suffix):
                    matched_rels.add(rel)
            elif "*" in pattern:
                dir_part, name_pat = (pattern.rsplit("/", 1) if "/" in pattern else ("", pattern))
                suffix = name_pat[1:] if name_pat.startswith("*") else name_pat
                prefix_slash = (dir_part + "/") if dir_part else ""
                top = dir_part.split("/", 1)[0] if dir_part else ""
                for _abs, rel, _st in snapshot.by_top.get(top, ()):
                    if prefix_slash:
                        if not rel.startswith(prefix_slash):
                            continue
                        tail = rel[len(prefix_slash):]
                    else:
                        tail = rel
                    if "/" not in tail and tail.endswith(suffix):
                        matched_rels.add(rel)
            else:
                if pattern in snapshot.stat_by_rel:
                    matched_rels.add(pattern)
        for rel in STRUCTURED_KNOWLEDGE_PATHS:
            if rel in snapshot.stat_by_rel:
                matched_rels.add(rel)
        for rel in sorted(matched_rels):
            if any(rel.startswith(prefix) for prefix in KNOWLEDGE_EXCLUDE_PREFIXES):
                continue
            paths.append(root / rel)
        unique = paths
    else:
        for pattern in KNOWLEDGE_GLOBS:
            for path in root.glob(pattern):
                if path.is_file():
                    paths.append(path)
        for pattern in STRUCTURED_KNOWLEDGE_GLOBS:
            for path in root.glob(pattern):
                if path.is_file():
                    paths.append(path)
        for rel in STRUCTURED_KNOWLEDGE_PATHS:
            path = root / rel
            if path.is_file():
                paths.append(path)

        seen: set[str] = set()
        unique = []
        for path in sorted(paths, key=lambda p: p.relative_to(root).as_posix()):
            rel = path.relative_to(root).as_posix()
            if any(rel.startswith(prefix) for prefix in KNOWLEDGE_EXCLUDE_PREFIXES):
                continue
            if rel in seen:
                continue
            seen.add(rel)
            unique.append(path)

    laws = [p for p in unique if p.relative_to(root).as_posix().startswith("canonical/laws/")]
    authority = law_authority_map(laws)

    rows: list[dict[str, Any]] = []
    for path in unique:
        rel = path.relative_to(root).as_posix()
        st_k: os.stat_result | None = None
        if cache is not None and cache.enabled and not rel.endswith(".jsonl"):
            try:
                st_k = snapshot.stat_by_rel.get(rel) if snapshot is not None else None
                if st_k is None:
                    st_k = path.stat()
                hit, cached_k = cache.get("knowledge", rel, st_k)
                if hit:
                    rows.append({
                        **cached_k,
                        "title_terms": list(cached_k["title_terms"]),
                        "headings": list(cached_k["headings"]),
                        "terms": dict(cached_k["terms"]),
                        "authority": authority.get(rel, "NOT_A_LAW"),
                    })
                    continue
            except OSError:
                pass
        raw = path.read_bytes()
        if rel.endswith(".jsonl"):
            lines_j = [ln.strip() for ln in raw.decode("utf-8", errors="replace").splitlines() if ln.strip()]
            for idx_j, ln in enumerate(lines_j):
                try:
                    obj_j = json.loads(ln)
                except Exception:
                    continue
                if not isinstance(obj_j, Mapping):
                    continue
                eid_j = str(obj_j.get("id") or f"row_{idx_j}")
                title_j = str(obj_j.get("title") or eid_j)
                dom_j = str(obj_j.get("domain") or "")
                txt_j = str(obj_j.get("text") or obj_j.get("answer") or ln)
                comb_j = f"{title_j} {dom_j} {txt_j}"
                rows.append({
                    "path": f"{rel}#{eid_j}",
                    "kind": "STRUCTURED_KB_JSONL_ENTRY",
                    "title": title_j[:240],
                    "title_terms": sorted(set(tokenize(title_j))),
                    "headings": [dom_j] if dom_j else [],
                    "summary": txt_j[:1200],
                    "bytes": len(ln.encode("utf-8")),
                    "sha256": digest_bytes(ln.encode("utf-8")),
                    "terms": _term_counts(comb_j),
                    "authority": authority.get(rel, "NOT_A_LAW"),
                })
            continue
        elif rel.endswith(".json"):
            try:
                doc = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                doc = None
            text = json.dumps(doc, sort_keys=True, ensure_ascii=False) if doc is not None else raw.decode("utf-8", errors="replace")
            title = ""
            if isinstance(doc, Mapping):
                for key in ("capability_id", "action_id", "schema", "objective", "title"):
                    value = doc.get(key)
                    if isinstance(value, str) and value.strip():
                        title = value.strip()
                        break
            headings = []
            summary = text[:400]
            kind = "STRUCTURED_RECORD"
        else:
            text = raw.decode("utf-8", errors="replace")
            headings = _headings(text)
            title = headings[0] if headings else path.stem.replace("_", " ")
            summary = _first_paragraph(text)
            kind = "LAW" if rel.startswith("canonical/laws/") else "DOCUMENT"
        k_entry = {
            "path": rel,
            "kind": kind,
            "title": title[:240],
            "title_terms": sorted(set(tokenize(title))),
            "headings": headings,
            "summary": summary,
            "bytes": len(raw),
            "sha256": digest_bytes(raw),
            "terms": _term_counts(text),
        }
        if cache is not None and cache.enabled and st_k is not None:
            cache.put("knowledge", rel, st_k, k_entry)
        rows.append({**k_entry, "authority": authority.get(rel, "NOT_A_LAW")})
    return rows


def _skill_rows(root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    paths = sorted(
        {
            path
            for path in root.glob("canonical/capabilities/**/SKILL.md")
            if path.is_file()
        }
    )
    for path in paths:
        rel = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        headings = _headings(text)
        rows.append(
            {
                "id": "skill:" + rel,
                "kind": "SKILL_PROCEDURE",
                "path": rel,
                "title": (headings[0] if headings else path.parent.name)[:240],
                "title_terms": sorted(
                    set(tokenize(headings[0] if headings else path.parent.name))
                ),
                "headings": headings,
                "procedure": _bullets(text),
                "terms": _term_counts(text),
                "bytes": len(raw),
                "sha256": digest_bytes(raw),
            }
        )
    return rows


# --------------------------------------------------------------------------- model

# Natural-language trigger supplements for federated engines.
#
# The federation descriptors carry technical triggers ("instant_one_shot_learning",
# "rule_expiry_v1") that a caller describing a goal in plain words never types.
# Measured: "learn a new capability from a single demonstration without training"
# routed to `python.source.add_function.v1` (coverage 0.5) instead of
# `engine:INSTANT_ONE_SHOT_LEARNER` (zero token overlap); "keep improving on new
# tasks without forgetting earlier ones" failed closed entirely. These phrases
# are the frontier vocabulary from DOMAIN_ATLAS queries, mapped to the engine
# that implements each function. They are routing words only: they grant no
# capability, change no required input, and cannot make an engine execute
# without its declared inputs (the federation still fails closed on those).
_FRONTIER_TRIGGER_SUPPLEMENTS: dict[str, tuple[str, ...]] = {
    "INSTANT_ONE_SHOT_LEARNER": (
        "learn from one example",
        "single demonstration",
        "learn a new capability",
        "one shot learning",
        "generalize from one episode",
        "infer a program from one example",
        "adapt from one episode without touching weights",
    ),
    "CAUSAL_TRACE_SKILL_COMPILER": (
        "compile trace to skill",
        "demonstration to program",
        "watch once learn forever",
        "elevate demonstration to program",
    ),
    "VERIFIED_SKILL_CRYSTALLIZER": (
        "crystallize skill",
        "learn rule from fix",
        "anti unify bugfix",
    ),
    "ASSOCIATIVE_EPISODIC_MEMORY": (
        "recall prior episode",
        "remember previous",
        "episodic memory",
        "context stays correct",
        "recall from memory",
        "durable memory",
        "keep a durable memory of prior runs",
    ),
    "PROCEDURE_TRAJECTORY_MEMORY": (
        "procedure memory",
        "episode journal",
        "remember procedure",
        "recall the right prior episode",
    ),
    "RULE_EXPIRY_WORLD_FINGERPRINT": (
        "keep improving without forgetting",
        "continual learning",
        "without forgetting",
        "without drifting",
        "expire stale rules",
        "detect drift",
        "keep improving on new tasks",
    ),
    "GRADIENT_FREE_LAW_CONSOLIDATION": (
        "consolidate without drift",
        "sleep consolidation",
        "consolidate learning",
        "keep the store current",
    ),
    "WAKE_SLEEP_CONSOLIDATION": (
        "promote repair episode to permanent rule",
        "check a learned rule is not a constant",
        "expire stale rules and forget low value episodes",
        "consolidate repair episodes",
        "two independent witnesses",
        "memory hygiene",
    ),
    "VERIFICATION_FIRST_MEMORY_BUS": (
        "memory operating system",
        "forget one skill without damaging others",
        "create a durable memory of prior runs",
        "organize memory into durable long term structure",
        "consolidate memory during idle time",
        "selective unlearning",
        "resolve conflicting memories",
        "keep a durable memory of prior runs",
        "drive an unfamiliar desktop application without screenshots",
    ),
    "PREDICTIVE_HOARE_CONTRACT": (
        "what action does",
        "simulate consequence",
        "what an action does before doing it",
    ),
    "INTERFACE_ACTION_GRAMMAR": (
        "drive GUI",
        "unfamiliar desktop",
        "operate desktop application",
        "computer use",
        "drive a GUI",
        "operate browser page",
        "drive an unfamiliar desktop application",
    ),
    "STATE_CONTRACT_WORLD_MODEL": (
        "screen state prediction",
        "simulate action consequence",
        "world model desktop",
        "screen state before action",
    ),
    "CAUSAL_GOAL_COMPUTER_AGENT": (
        "computer agent",
        "drive computer",
        "operate computer",
    ),
    "OSWORLD_BROWSER_OPS": (
        "browser ops",
        "operate browser page",
        "click elements on screen",
    ),
}


def _engine_rows(root: Path) -> list[dict[str, Any]]:
    from canonical.runtime.unified_hidden_capability_federation_v1 import (
        CARRIER_REL_PATH as FEDERATED_CARRIER_PATH,
        FEDERATED_KERNEL_DESCRIPTORS,
    )

    engines, meta = _fabric_surfaces(root)
    fabric_sha = digest_file(root / FABRIC_PATH)
    rows: list[dict[str, Any]] = []
    for mode, descriptor in sorted(engines.items()):
        rows.append(
            {
                "id": "engine:" + mode,
                "kind": "FABRIC_ENGINE",
                "mode": mode,
                "descriptor": descriptor,
                "triggers": tokenize(mode.replace("_", " ")),
                "route": {
                    "carrier": "unified_cognitive_fabric_v1.run",
                    "carrier_path": FABRIC_PATH,
                    "carrier_sha256": fabric_sha,
                    "call": "run({**request, 'mode': mode})",
                    "authority": "FABRIC_CONTRACTS_UNCHANGED",
                },
                "host_providers_may_be_required": True,
            }
        )
    for mode, descriptor in sorted(meta.items()):
        rows.append(
            {
                "id": "meta:" + mode,
                "kind": "FABRIC_META_ORCHESTRATOR",
                "mode": mode,
                "descriptor": descriptor,
                "triggers": tokenize(mode.replace("_", " ")),
                "route": {
                    "carrier": descriptor,
                    "carrier_path": FABRIC_PATH,
                    "carrier_sha256": fabric_sha,
                    "call": descriptor,
                    "authority": "FABRIC_CONTRACTS_UNCHANGED",
                },
                "host_providers_may_be_required": True,
            }
        )
    federated_carrier_sha = digest_file(root / FEDERATED_CARRIER_PATH)
    for mode in sorted(FEDERATED_KERNEL_DESCRIPTORS):
        spec = FEDERATED_KERNEL_DESCRIPTORS[mode]
        src_rel = str(spec["source_path"])
        src_file = root / src_rel
        src_sha = digest_file(src_file) if src_file.is_file() else None
        trig_list: list[str] = []
        seen_t: set[str] = set()
        for phrase in [
            mode.replace("_", " ").lower(),
            *(spec.get("triggers") or []),
            *(_FRONTIER_TRIGGER_SUPPLEMENTS.get(mode) or ()),
        ]:
            p_str = str(phrase).strip()
            if p_str and p_str not in seen_t:
                seen_t.add(p_str)
                trig_list.append(p_str)
        deps = sorted({str(d) for d in (spec.get("declared_dependencies") or []) if str(d)})
        rows.append(
            {
                "id": "engine:" + mode,
                "kind": "FEDERATED_KERNEL_ENGINE",
                "mode": mode,
                "domain": str(spec["domain"]),
                "descriptor": f"{src_rel}:{spec['entrypoint']}",
                "summary": str(spec["summary"]),
                "required_inputs": [str(k) for k in (spec.get("required_inputs") or [])],
                "declared_dependencies": {
                    "kind": "PYTHON_SOURCE",
                    "declared_dependencies_checked": deps,
                    "declared_dependency_executables": [],
                },
                "incremental_spend_usd": 0,
                "model_dependency_count": 0,
                "triggers": trig_list,
                "route": {
                    "carrier": "unified_hidden_capability_federation_v1.run_federated_engine",
                    "carrier_path": FEDERATED_CARRIER_PATH,
                    "carrier_sha256": federated_carrier_sha,
                    "source_path": src_rel,
                    "source_sha256": src_sha,
                    "entrypoint": str(spec["entrypoint"]),
                    "call": "run_federated_engine(mode, inputs, goal=goal)",
                    "authority": "LOCAL_DETERMINISTIC_KERNEL__ZERO_MODEL",
                },
                "host_providers_may_be_required": False,
            }
        )
    return rows


_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([A-Za-z_][\w.]*)", re.M)
_FROM_ITEMS_RE = re.compile(r"^\s*from\s+[A-Za-z_][\w.]*\s+import\s+([^\n#;]+)", re.M)


def _imported_module_stems(text: str) -> tuple[str, ...]:
    stems: set[str] = set()
    for m in _IMPORT_RE.findall(text):
        parts = m.split(".")
        stems.add(parts[0])
        stems.add(parts[-1])
    for items in _FROM_ITEMS_RE.findall(text):
        for tok in items.split(","):
            nm = tok.strip().split()[0] if tok.strip() else ""
            if nm and nm.isidentifier():
                stems.add(nm)
    return tuple(sorted(stems))


# Roots whose Python is real project source an operator may need to find.
# ``tests`` is scanned for the reverse-import graph above but is not offered as
# addressable source: it is the oracle, and indexing it would let a goal be
# answered with the test that is supposed to judge the answer.
_SOURCE_ROOTS = ("canonical/runtime", "canonical/swe_kernel")


def _harvested_rows(
    root: Path,
    admitted_paths: set[str] | None = None,
    *,
    cache: _DBSPCompileCache | None = None,
    snapshot: _RepoTreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    """Executable surfaces the registry cannot see, derived from the tree itself.

    Measured on this checkout: 625 modules carry an invocation shape (a
    ``run(args, root)`` contract or a program entry point), are absent from both
    registries and from the receipt projection, and are therefore invisible to
    ``source_index`` too -- ``source_index`` only walks ``canonical/runtime``, and
    462 of the 625 live outside it (``canonical/tools`` 322,
    ``canonical/swe_kernel`` 94, ``execution_guard`` 25).

    This is a *description*, not an admission.  Every row says
    ``admitted: false``; execution goes through the harvested-capability runtime,
    which issues a receipt and still cannot promote anything, because the loader
    requires an independent identity with signed OIDC claims to re-run it.
    """
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from canonical.tools import harvest_hidden_capabilities_v1 as census

    admitted_paths = admitted_paths or set()
    if cache is None or not cache.enabled:
        raw_rows = census.harvested_rows(root)
    else:
        decl_files = (
            "canonical/runtime/BOUND_CAPABILITY_REGISTRY_V1.json",
            "canonical/runtime/BOUND_CAPABILITY_REGISTRY_SNAPSHOT_V1.json",
            "canonical/runtime/AUTONOMOUS_CAPABILITY_EXTENDED_REGISTRY_V1.json",
            "canonical/runtime/CAPABILITY_RECEIPT_PROJECTION_V1.json",
            "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json",
        )
        decl_sig = tuple(
            (r, int((root / r).stat().st_mtime_ns), int((root / r).stat().st_size))
            if (root / r).is_file()
            else (r, 0, 0)
            for r in decl_files
        )
        meta_entry = cache.tables["meta"].get("harvest_declared")
        if meta_entry is not None and meta_entry[0] == len(decl_sig) and meta_entry[2][0] == decl_sig:
            declared, declared_paths = meta_entry[2][1], meta_entry[2][2]
        else:
            declared = census.declared_ids(root)
            declared_paths = census.declared_source_paths(root)
            cache.tables["meta"]["harvest_declared"] = (len(decl_sig), 1, (decl_sig, declared, declared_paths))
            cache.dirty = True
        shape_hint = re.compile(r"^\s*(?:async\s+)?def\s+(?:run|execute)\s*\(", re.MULTILINE)
        skip_prefixes = tuple(census.SKIP_PATH_PREFIXES)
        raw_rows = []
        py_iter = (
            snapshot.under("", suffix=".py", skip_dirs=frozenset(census.SKIP_DIRS))
            if snapshot is not None
            else _fast_scandir_files(
                str(root),
                "",
                suffix=".py",
                skip_dirs=frozenset(census.SKIP_DIRS),
            )
        )
        for abs_path, rel, st in py_iter:
            base_name = os.path.basename(abs_path)
            if census.TEST_NAME_RE.search(base_name):
                continue
            if any(rel.startswith(p) for p in skip_prefixes):
                continue
            hit, cached = cache.get("harvest", rel, st)
            if not hit:
                cached = None
                try:
                    with open(abs_path, "r", encoding="utf-8", errors="replace") as fh:
                        source = fh.read()
                except OSError:
                    source = ""
                if "__main__" in source or shape_hint.search(source) or "def main(" in source:
                    try:
                        tree = ast.parse(source)
                        kind, entrypoint = census.shape_of(tree, source)
                        if kind != "library":
                            contract = census.declared_contract(tree)
                            named = contract["capability_id"]
                            cached = {
                                "id": census.capability_id(rel),
                                "path": rel,
                                "kind": kind,
                                "entrypoint": entrypoint,
                                "doc": census.first_doc_line(tree),
                                "declared_capability_id": named,
                                "declared_inputs": list(contract["inputs"]),
                                "declared_result_fields": list(contract["result_fields"]),
                                "triggers": list(census.triggers_for(rel, named or "")),
                                "sha256": census.sha256_file(Path(abs_path)),
                            }
                    except (SyntaxError, ValueError):
                        cached = None
                cache.put("harvest", rel, st, cached)
            if cached is None:
                continue
            cid = cached["id"]
            if cid in declared or rel in declared_paths:
                continue
            named = cached["declared_capability_id"]
            if named and (named in declared or named.rsplit(".v", 1)[0] in declared):
                continue
            raw_rows.append(cached)
        raw_rows.sort(key=lambda r: r["path"])

    rows: list[dict[str, Any]] = []
    for row in raw_rows:
        # A bound capability may record only `adapter_module`, never a path, so the
        # census cannot know that `bound_capabilities/<stem>.py` is already declared.
        # The compiler can: it resolves that adapter itself.  Without this filter five
        # modules appeared both as admitted capabilities and as discovered surfaces --
        # the same file claiming two different statuses in one artifact.
        if row["path"] in admitted_paths:
            continue
        rows.append({
            "id": row["id"],
            "kind": "HARVESTED_EXECUTABLE_SURFACE",
            "path": row["path"],
            "sha256": row["sha256"],
            "invocation": row["kind"],
            "entrypoint": row["entrypoint"],
            "declared_capability_id": row.get("declared_capability_id"),
            "declared_inputs": list(row.get("declared_inputs") or []),
            "declared_result_fields": list(row.get("declared_result_fields") or []),
            "summary": row.get("doc") or "",
            "triggers": list(row["triggers"]),
            # The load-bearing distinction, on every row.
            "admitted": False,
            "capability": False,
            "admission_state": "DISCOVERED_NOT_ADMITTED",
            "route": "canonical/runtime/harvested_capability_runtime_v1.py",
        })
    return rows


def _source_index_rows(
    root: Path,
    covered: set[str],
    *,
    cache: _DBSPCompileCache | None = None,
    snapshot: _RepoTreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    """Index the source modules the model can *address* but cannot *execute*.

    Measured, the capability registry reaches 395 of the 2627 modules under the
    scanned source roots. The honest response is not to promote the rest to
    capabilities -- most are entry scripts or helpers that no receipt ever
    exercised, so calling them capabilities would claim execution that has
    never been observed. It is equally wrong to leave them invisible, because
    they are real source an operator may need to find.

    So this records them as *source*, with the distinction made explicit on
    every row: ``capability: false`` and a ``classification`` that says what the
    module actually is. Nothing here is reachable through ``solve()``.
    """
    # One reverse-import graph over the tree, so "imported by nobody" is a
    # measured fact rather than a guess.
    _seen: set[str] = set()
    importers: dict[str, set[str]] = {}
    root_str = str(root)
    py_entries: list[tuple[str, str, os.stat_result]] = []
    for name in ("canonical", "tests"):
        if snapshot is not None:
            py_entries.extend(
                snapshot.under(
                    name,
                    suffix=".py",
                    skip_rel_prefixes=("canonical/astra_runtime/tmp",),
                )
            )
        else:
            py_entries.extend(
                _fast_scandir_files(
                    root_str,
                    name,
                    suffix=".py",
                    skip_dirs=frozenset({".git", "__pycache__"}),
                    skip_rel_prefixes=("canonical/astra_runtime/tmp",),
                )
            )
    for abs_path, rel_imp, st_imp in py_entries:
        posix_imp = abs_path.replace(os.sep, "/")
        mods: tuple[str, ...] | None = None
        if cache is not None and cache.enabled:
            hit, cached_mods = cache.get("imports", rel_imp, st_imp)
            if hit:
                mods = cached_mods
        if mods is None:
            try:
                with open(abs_path, "r", encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            except OSError:
                continue
            mods = _imported_module_stems(text)
            if cache is not None and cache.enabled:
                cache.put("imports", rel_imp, st_imp, mods)
        for mod_root in mods:
            importers.setdefault(mod_root, set()).add(posix_imp)

    rows: list[dict[str, Any]] = []
    # Every source root, not only ``canonical/runtime``. Measured before this
    # change: ``find_source`` located 0 of 8 of the project's own SWE-kernel
    # modules -- the 204 files that contain the repair, CEGIS and epistemic-loop
    # machinery -- because the scan was hard-coded to one directory. The model
    # could not answer "where is this?" about the code that implements its own
    # solver. Scanning only ``runtime`` was never a decision the laws asked for;
    # it was a directory literal that happened to be written first.
    #
    # The guarantee is unchanged and still strict: a row here is *addressable
    # source*, never executable. ``capability`` stays False, ``solve()`` still
    # cannot select it, and a module that *is* a capability is still excluded by
    # ``covered`` before it can be indexed as non-executable source.
    for source_root in _SOURCE_ROOTS:
        src_iter = (
            snapshot.under(source_root, suffix=".py")
            if snapshot is not None
            else _fast_scandir_files(
                root_str,
                source_root,
                suffix=".py",
                skip_dirs=frozenset({".git", "__pycache__"}),
            )
        )
        for abs_path, rel, st_src in src_iter:
            if rel in covered or rel in _seen:
                continue
            _seen.add(rel)
            stem = os.path.splitext(os.path.basename(abs_path))[0]
            cached_src: dict[str, Any] | None = None
            if cache is not None and cache.enabled:
                hit, val = cache.get("source", rel, st_src)
                if hit:
                    cached_src = val
            if cached_src is None:
                try:
                    with open(abs_path, "rb") as fh:
                        raw = fh.read()
                except OSError:
                    continue
                text = raw.decode("utf-8", errors="replace")
                is_entry = "__main__" in text
                symbols: list[str] = []
                summary = ""
                parse_ok = True
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", DeprecationWarning)
                        tree = ast.parse(text)
                    for node in tree.body:
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                            symbols.append(node.name)
                    summary_lines = (ast.get_docstring(tree) or "").strip().splitlines()
                    summary = summary_lines[0][:240] if summary_lines else ""
                except (SyntaxError, ValueError, UnicodeDecodeError):
                    parse_ok = False
                haystack = " ".join([stem.replace("_", " "), summary, " ".join(symbols[:24])])
                cached_src = {
                    "sha256": digest_bytes(raw),
                    "is_entry": is_entry,
                    "parse_ok": parse_ok,
                    "symbol_count": len(symbols),
                    "symbols": sorted(symbols)[:24],
                    "summary": summary,
                    "terms": _term_counts(haystack),
                }
                if cache is not None and cache.enabled and st_src is not None:
                    cache.put("source", rel, st_src, cached_src)

            is_entry = bool(cached_src["is_entry"])
            n_importers = len(importers.get(stem, set()) - {rel})
            if not cached_src["parse_ok"]:
                classification = "UNPARSEABLE"
            else:
                classification = (
                    "ENTRY_POINT" if is_entry else ("INTERNAL_HELPER" if n_importers else "ORPHAN")
                )

            rows.append(
                {
                    "id": "source:" + rel,
                    "kind": "SOURCE_ADDRESSABLE_MODULE",
                    "path": rel,
                    "sha256": cached_src["sha256"],
                    "classification": classification,
                    # The load-bearing part: addressable is not executable.
                    "capability": False,
                    "executable_entry_point": is_entry,
                    "imported_by_count": n_importers,
                    "symbol_count": cached_src["symbol_count"],
                    "symbols": list(cached_src["symbols"]),
                    "summary": cached_src["summary"],
                    # Term *counts*, matching the convention `knowledge` and
                    # `skills` already use, so the runtime can score this index with
                    # the same IDF weighting as `recall`. A flat set of terms made
                    # every row look equally about "v1" -- measured, "v1" occurs in
                    # 1132 of 1859 rows -- which is why raw overlap ranked noise.
                    "terms": dict(cached_src["terms"]),
                }
            )
    return rows


# Free-text fields that actually discriminate one research record from another.
# Structural keys (schema/status/date/accounting/hard_nonclaims) are deliberately
# excluded: measured, they recur across nearly every record and would dominate a
# term-overlap ranking the way "v1" dominated the source index.
_RESEARCH_TEXT_FIELDS = (
    "action_id",
    "causal_blocker",
    "expected_parent_frontier_change",
    "selected_route",
    "capability_target",
    "subject",
    "summary",
    "title",
    "status",
)

_RESEARCH_ROOTS = (
    "canonical/governance",
    "canonical/verification",
    "canonical/action_intents",
)

# Outputs this toolchain writes, and which embed the artifact digest. Indexing
# one of them inside the artifact is a cycle: the artifact hashes the receipt,
# the receipt records the artifact's digest, so every recompile changes the
# other and the build never converges. Measured, this produced a different
# digest on each pass. Excluding generated outputs is what makes the compile a
# fixed point -- note this is a real cycle, unlike `source_index` hashing the
# runtime module, which converges because that module does not embed the digest.
_GENERATED_OUTPUTS = frozenset(
    {
        "canonical/unified_model/BRAIN_UNIFIED_MODEL_V1.json",
        "canonical/unified_model/BRAIN_UNIFIED_CORE_V1.json",
        "canonical/verification/BRAIN_UNIFIED_MODEL_V1_VERIFICATION_20261020.json",
        # Measured on the runtime answer receipt: it records the artifact's digest and wall-clock
        # percentiles, so indexing it made every recompile differ from the last one -- the same
        # cycle as the two entries above, with a clock inside it.
        "canonical/verification/RUNTIME_ANSWER_RECEIPT_20261127_V1.json",
    }
)


#: DIRECTORIES THAT ARE BUILD DEBRIS, NOT CONTENT. Measured on PR #7059: the research index
#: walked `rglob("*")` excluding only `.git`, so a `__pycache__/*.pyc` left behind by a test
#: run in `canonical/verification/` was indexed as a research record. The artifact then held
#: 7246 rows where a clean checkout holds 7245, and `recompilation_is_byte_identical` failed
#: in CI while passing locally -- the digest was a function of whether tests had been run,
#: not of what the tree contains. `python3 -m py_compile` and the default `python3 file.py`
#: both write `__pycache__`, so this is not an exotic case: any local run of any test seeds
#: it. A compiled artifact must be a function of the tree alone.
_NON_SOURCE_DIRS = frozenset({"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
                              ".git", "node_modules", ".venv", "venv"})


def _research_rows(
    root: Path,
    covered: set[str],
    *,
    cache: _DBSPCompileCache | None = None,
    snapshot: _RepoTreeSnapshot | None = None,
) -> list[dict[str, Any]]:
    """Index the research record: governance, verification, and action intents.

    These are the decisions and receipts behind the capabilities -- 6266 files,
    31.8 MB -- and none of them were reachable through the model. They are
    indexed as *records*: what was claimed, when, and under which authority. A
    record is evidence about a capability, never a capability itself, so nothing
    here is reachable through ``solve()``.

    Rows are deliberately compact (~330 bytes) and carry only discriminating
    free text. The full documents stay on disk and are addressed by path and
    sha256; embedding them would have grown the artifact by tens of megabytes to
    restate what the tree already holds.
    """
    rows: list[dict[str, Any]] = []
    root_str = str(root)
    skip_dirs = frozenset(_NON_SOURCE_DIRS)
    for rel_root in _RESEARCH_ROOTS:
        res_iter = (
            snapshot.under(rel_root, skip_dirs=skip_dirs)
            if snapshot is not None
            else _fast_scandir_files(
                root_str,
                rel_root,
                suffix=None,
                skip_dirs=skip_dirs,
            )
        )
        for abs_path, rel, st_res in res_iter:
            if rel in covered or rel in _GENERATED_OUTPUTS:
                continue
            if cache is not None and cache.enabled:
                hit, cached_row = cache.get("research", rel, st_res)
                if hit:
                    rows.append({**cached_row, "terms": dict(cached_row["terms"])})
                    continue
            try:
                with open(abs_path, "rb") as fh:
                    raw = fh.read()
            except OSError:
                continue
            text = raw.decode("utf-8", errors="replace")

            schema = ""
            status = ""
            date = ""
            action_id = ""
            parts: list[str] = []
            base_name = os.path.basename(abs_path)
            stem, ext = os.path.splitext(base_name)
            if ext == ".json":
                try:
                    doc = json.loads(text)
                except ValueError:
                    doc = None
                if isinstance(doc, Mapping):
                    schema = str(doc.get("schema") or "")
                    status = str(doc.get("status") or "")
                    date = str(doc.get("date") or "")
                    action_id = str(doc.get("action_id") or "")
                    for field in _RESEARCH_TEXT_FIELDS:
                        value = doc.get(field)
                        if isinstance(value, str) and value:
                            parts.append(value)

            haystack = " ".join(parts) + " " + stem.replace("_", " ").replace("-", " ")
            row_obj = {
                "id": "research:" + rel,
                "kind": "RESEARCH_RECORD",
                "path": rel,
                "sha256": digest_bytes(raw),
                "schema": schema[:160],
                "status": status[:80],
                "date": date[:32],
                "action_id": action_id[:160],
                # A record is evidence about a capability, not a capability.
                "capability": False,
                "terms": _term_counts(haystack, limit=32),
            }
            if cache is not None and cache.enabled:
                cache.put("research", rel, st_res, row_obj)
            rows.append(row_obj)
    return rows


def _objective_block(root: Path) -> dict[str, Any]:
    rel = "canonical/governance/REAL_MISSION_OBJECTIVE_20261008_V1.json"
    path = root / rel
    raw = path.read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    return {
        "verbatim": str(doc.get("real_objective") or ""),
        "terminality": doc.get("mission_terminality"),
        "opus_5_5_role": doc.get("opus_5_5_role"),
        "spend_rule": doc.get("spend_rule"),
        "source": rel,
        "source_sha256": digest_bytes(raw),
    }


_AST_CONFIG_SLOTS = frozenset((
    "python_executable", "search_seed", "top_k", "budget", "generate_unit_tests",
    "time_budget_s", "max_candidates", "seed", "synthesize_regression_test",
    "export_in_init", "limit", "max_edits", "max_symbols_per_file", "verbose",
    "run_tests", "max_rounds", "strict", "min_coverage_ratio", "timeout_s",
    "min_kill_ratio", "max_total_candidates", "default_expr", "pattern",
    "max_pair_candidates", "tolerance", "max_files", "max_candidates_per_file",
    "mutations_per_file", "repeats", "algorithm", "max_mutants",
))


def _extract_adapter_ast_index(
    base: Path,
    capabilities: list[dict[str, Any]],
    *,
    cache: _DBSPCompileCache | None = None,
) -> dict[str, dict[str, Any]]:
    """Pre-compute content-addressed AST metadata (`defaulted_keys` + `dispatch_ops`) per adapter."""
    index: dict[str, dict[str, Any]] = {}
    seen_paths: set[str] = set()
    for row in capabilities:
        rel = row.get("provenance", {}).get("source_path")
        if not isinstance(rel, str) or not rel.endswith(".py") or rel in seen_paths:
            continue
        seen_paths.add(rel)
        full_p = (base / rel).resolve()
        if not full_p.is_file():
            continue
        st_ast: os.stat_result | None = None
        if cache is not None and cache.enabled:
            try:
                st_ast = full_p.stat()
                hit, cached_entry = cache.get("adapter_ast", rel, st_ast)
                if hit and (cached_entry is None or "decl_sha256" in cached_entry):
                    if cached_entry is not None:
                        index[rel] = {
                            "sha256": cached_entry["sha256"],
                            "decl_sha256": cached_entry["decl_sha256"],
                            "defaulted_keys": dict(cached_entry["defaulted_keys"]),
                            "dispatch_ops": list(cached_entry["dispatch_ops"]),
                            "dispatch_phrases": list(cached_entry["dispatch_phrases"]),
                        }
                    continue
            except OSError:
                continue
        try:
            raw = full_p.read_bytes()
            sha = digest_bytes(raw)
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", SyntaxWarning)
                tree = ast.parse(raw.decode("utf-8"))
        except (OSError, UnicodeDecodeError, SyntaxError, ValueError):
            if cache is not None and cache.enabled and st_ast is not None:
                cache.put("adapter_ast", rel, st_ast, None)
            continue

        guarded_nodes: set[int] = set()
        dispatch_ops: set[str] = set()
        for parent in ast.walk(tree):
            if isinstance(parent, ast.BoolOp) and isinstance(parent.op, ast.Or):
                for v in parent.values:
                    guarded_nodes.add(id(v))
            elif isinstance(parent, (ast.If, ast.IfExp)):
                for sub in ast.walk(parent.test):
                    guarded_nodes.add(id(sub))
            if isinstance(parent, ast.Compare) and isinstance(parent.left, ast.Name) and parent.left.id in ("op", "operation", "mode", "action"):
                for comp in parent.comparators:
                    if isinstance(comp, ast.Constant) and isinstance(comp.value, str):
                        val = comp.value.strip()
                        if 2 <= len(val) <= 64 and re.fullmatch(r"[A-Za-z0-9_.-]+", val):
                            dispatch_ops.add(val)
                    elif isinstance(comp, (ast.Tuple, ast.List, ast.Set)):
                        for elt in comp.elts:
                            if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                                val = elt.value.strip()
                                if 2 <= len(val) <= 64 and re.fullmatch(r"[A-Za-z0-9_.-]+", val):
                                    dispatch_ops.add(val)

        found_defaults: dict[str, str] = {}
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args):
                continue
            owner = node.func.value
            if not (isinstance(owner, ast.Name) and owner.id == "args"):
                continue
            key = node.args[0]
            if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
                continue
            guarded = len(node.args) >= 2 or (id(node) in guarded_nodes)
            low = key.value.lower()
            if guarded and key.value in _AST_CONFIG_SLOTS and not any(w in low for w in ("output", "result", "report")):
                found_defaults.setdefault(key.value, f"{rel}:{node.lineno}")

        phrases = sorted({op.replace("_", " ").replace("-", " ").lower() for op in dispatch_ops if "_" in op or "-" in op})
        decl_dump = "\n".join(
            ast.dump(n, include_attributes=False)
            for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        )
        decl_sha = digest_bytes(decl_dump.encode("utf-8"))
        entry_val = {
            "sha256": sha,
            "decl_sha256": decl_sha,
            "defaulted_keys": dict(sorted(found_defaults.items())),
            "dispatch_ops": sorted(dispatch_ops),
            "dispatch_phrases": phrases,
        }
        index[rel] = entry_val
        if cache is not None and cache.enabled and st_ast is not None:
            cache.put("adapter_ast", rel, st_ast, entry_val)
    return dict(sorted(index.items()))
def _theory_block() -> dict[str, Any]:
    return {
        "effective_intelligence": (
            "BRAIN_OWNED_CAPABILITY_MECHANISMS + EXTERNAL_JIT_KNOWLEDGE + "
            "GENERAL_COMPUTATION_SUBSTRATE"
        ),
        "knowledge_policy": "EXTERNAL_JUST_IN_TIME__NEVER_COUNTED_AS_CAPABILITY",
        "capability_policy": "MUST_RUN_WITH_EVERY_OUTSIDE_MODEL_DELETED",
        "producer_cognition_model_dependency_count": 0,
    }



ANATOMY_PATH = "canonical/unified_model/DOMAIN_ATLAS_V1.json"


def _anatomy_block(root: Path) -> dict[str, Any]:
    """The five frontier functions, projected into the model as *navigation*.

    Measured before this block existed: the model could point at the machinery for
    instant learning (``find_source`` recall 1.00, 13x chance) and could not route to it
    (``route`` recall 0.00) even when asked in the repository's own vocabulary. The
    modules were in the tree and in ``source_index``; what was missing was a
    function-first view of them.

    This block is that view. It is a projection of ``DOMAIN_ATLAS_V1.json``, which is
    itself a projection of the tree -- so it is reproducible, and it is rebuilt when the
    tree changes. Every row stays ``capability: false``: a module that scores as "this is
    the memory subsystem" has not been executed, so it has not been admitted, and the
    model must not pretend otherwise.
    """
    path = root / ANATOMY_PATH
    if not path.is_file():
        return {
            "schema": "BRAIN_MODEL_ANATOMY_V1",
            "source": ANATOMY_PATH,
            "present": False,
            "reason": "ATLAS_NOT_COMPILED__RUN_canonical/tools/domain_atlas_v1.py",
            "domains": {},
        }
    atlas = json.loads(path.read_text(encoding="utf-8"))
    domains: dict[str, Any] = {}
    for name, row in sorted((atlas.get("domains") or {}).items()):
        domains[name] = {
            "frontier_function": row.get("frontier_function"),
            "candidates": row.get("candidates"),
            "indexed_all": row.get("indexed_all"),
            "harvested_all": row.get("harvested_all"),
            "hidden_share_all": row.get("hidden_share_all"),
            "top": [
                {
                    "path": item.get("path"),
                    "score": item.get("score"),
                    "summary": item.get("summary"),
                    "executable_surface": bool(item.get("harvested")),
                    "indexed_as_source": bool(item.get("source_index")),
                    "capability": False,
                }
                for item in (row.get("top") or [])[:12]
            ],
        }
    reach = atlas.get("reachability") or {}
    return {
        "schema": "BRAIN_MODEL_ANATOMY_V1",
        "source": ANATOMY_PATH,
        "source_sha256": digest_file(path),
        "present": True,
        "domains": domains,
        "reachability": {
            name: {
                key: value
                for key, value in (row or {}).items()
                if key in ("frontier_source_hit_recall", "native_route_hit_recall",
                           "chance_source_recall", "chance_route_recall")
            }
            for name, row in sorted(reach.items())
        },
        "claim_limit": atlas.get("claim_limit"),
    }


LEDGER_PATH = "canonical/verification/PROMOTION_LEDGER_20261127_V1.json"


def _promotion_block(root: Path) -> dict[str, Any]:
    """What stands between the tree's frontier-function code and a call from ``solve()``.

    The anatomy block answers *where* the five functions live. It does not answer why a
    module that implements one of them still cannot be called. Measured on 849 classified
    modules: 31 are callable and receipted, 36 are callable with no receipt, 641 are indexed
    source with no adapter, and 137 are not indexed at all. Three quarters of the machinery
    is one thin adapter away from the runtime, which is a different job from writing
    capability -- and until the number was written down, every round guessed at it.

    The block is a projection of the ledger, so it is rebuilt when the ledger is, and every
    count in it is a row of that artifact. It admits nothing: a ``ROUTED`` row has a receipt,
    not a proof of correctness.
    """
    path = root / LEDGER_PATH
    if not path.is_file():
        return {
            "schema": "BRAIN_MODEL_PROMOTION_V1",
            "source": LEDGER_PATH,
            "present": False,
            "reason": "LEDGER_NOT_COMPILED__RUN_canonical/tools/promotion_ledger_v1.py",
        }
    ledger = json.loads(path.read_text(encoding="utf-8"))
    totals = ledger.get("totals") or {}
    play_b_info: dict[str, Any] = {}
    try:
        from canonical.runtime.play_b_call_frame_bridge_v1 import audit_domain_callability

        pb = audit_domain_callability(root)
        play_b_info = {
            "play_b_callable_total": pb.get("play_b_callable_total"),
            "play_b_callable_share": pb.get("play_b_callable_share"),
            "source_only_unlocked": pb.get("source_only_unlocked"),
        }
    except Exception:
        pass
    census_path = root / "canonical" / "verification" / "EXECUTION_TRACED_CALLABLE_CENSUS_20261126_V1.json"
    if census_path.is_file():
        try:
            cen = json.loads(census_path.read_text(encoding="utf-8"))
            play_b_info["traced_callable_total"] = cen.get("survived_two_run_and_sha256_guard_count")
            play_b_info["traced_survival_rate"] = cen.get("survival_rate")
        except Exception:
            pass
    auto_adapter_info: dict[str, Any] = {}
    aa_path = root / "canonical" / "state" / "AUTO_ADAPTER_REGISTRY_V1.json"
    if aa_path.is_file():
        try:
            aad = json.loads(aa_path.read_text(encoding="utf-8"))
            adapters_list = list(aad.get("adapters") or [])
            zero_arg_adapters = 0
            contract_verified_adapters = 0
            for arow in adapters_list:
                if not isinstance(arow, Mapping):
                    continue
                syms = list(arow.get("symbols") or [])
                has_za = any(isinstance(s, Mapping) and not s.get("args") for s in syms)
                if has_za:
                    zero_arg_adapters += 1
                rel_p = str(arow.get("path") or "")
                pref = str(arow.get("preferred_symbol") or "")
                if rel_p and pref and syms and (root / rel_p).is_file():
                    contract_verified_adapters += 1
            auto_adapter_info = {
                "auto_adapted_callable_total": int(aad.get("total_adapters") or len(adapters_list)),
                "auto_adapter_zero_arg_callable": zero_arg_adapters,
                "auto_adapter_contract_verified": contract_verified_adapters,
                "auto_adapter_oidc_admitted": 0,
                "auto_adapter_source_only_covered": int(aad.get("source_only_covered") or 0),
                "auto_adapter_harvested_covered": int(aad.get("harvested_covered") or 0),
                "auto_adapter_registry_path": "canonical/state/AUTO_ADAPTER_REGISTRY_V1.json",
            }
        except Exception:
            pass
    return {
        "schema": "BRAIN_MODEL_PROMOTION_V1",
        "source": LEDGER_PATH,
        "source_sha256": digest_file(path),
        "present": True,
        "candidates": ledger.get("candidates"),
        "callable_now": ledger.get("callable_now"),
        "callable_share": ledger.get("callable_share"),
        **play_b_info,
        **auto_adapter_info,
        "by_missing_attribute": totals,
        "promotable_without_new_code": int(totals.get("RECEIPTED_UNBOUND") or 0) + int(
            totals.get("ADAPTER_UNRECEIPTED") or 0
        ),
        "needs_a_thin_adapter": int(totals.get("SOURCE_ONLY") or 0),
        "not_indexed": int(totals.get("INVISIBLE") or 0),
        "per_domain_callable": ledger.get("domain_executable_now") or {},
        "next_actions": ledger.get("next_actions") or [],
        "claim_limit": ledger.get("claim_limit"),
    }


def compile_model(root: str | Path | None = None, *, kb_pack: str | Path | None = None) -> dict[str, Any]:
    """Compile the model in memory. The caller decides whether to persist it."""
    base = Path(root or ROOT).resolve()
    cache = _DBSPCompileCache(base)
    snapshot = _RepoTreeSnapshot(str(base))
    registry = _live_registry(base, cache=cache, snapshot=snapshot)
    capabilities = [
        _capability_row(cid, registry[cid], base, cache=cache, snapshot=snapshot) for cid in sorted(registry)
    ]
    engines = _engine_rows(base)
    skills = _skill_rows(base)
    knowledge = _knowledge_rows(base, cache=cache, snapshot=snapshot)
    if kb_pack:
        kp = Path(kb_pack)
        if kp.is_file():
            try:
                raw_txt = kp.read_text(encoding="utf-8", errors="replace")
                pack_rows: list[dict[str, Any]] = []
                if kp.suffix == ".jsonl":
                    for ln in raw_txt.splitlines():
                        if ln.strip():
                            obj = json.loads(ln)
                            if isinstance(obj, dict):
                                pack_rows.append(obj)
                else:
                    loaded_k = json.loads(raw_txt)
                    if isinstance(loaded_k, list):
                        pack_rows = [r for r in loaded_k if isinstance(r, dict)]
                for idx_k, row_k in enumerate(pack_rows):
                    title_k = str(row_k.get("title") or row_k.get("id") or f"kb_pack_{idx_k}")
                    text_k = str(row_k.get("text") or row_k.get("content") or row_k.get("abstract") or "")
                    if not text_k:
                        continue
                    knowledge.append({
                        "id": f"kb_pack.{idx_k}.{title_k[:48]}",
                        "path": f"kb_pack/{kp.name}#{idx_k}",
                        "sha256": hashlib.sha256(text_k.encode("utf-8", errors="replace")).hexdigest(),
                        "title": title_k,
                        "summary": text_k[:240],
                        "tokens": sorted({w.lower() for w in text_k.split() if len(w) >= 3})[:32],
                    })
            except Exception:
                pass

    # Modules the model can address but not execute. Kept out of `capabilities`
    # on purpose: see _source_index_rows.
    #
    # The exclusion set must be derived from the capability *ids*, not from
    # provenance.source_path. A file-backed capability's id is its source path
    # plus ".auto.v1", and only 158 of the 291 such rows carry a source_path at
    # all -- excluding by provenance left 133 modules that are already
    # capabilities also indexed as "addressable but not executable", which is a
    # contradiction on its face.
    covered_paths = {
        cid[: -len(".auto.v1")] for cid in registry if cid.endswith(".auto.v1")
    }
    covered_paths.update(
        str(row["provenance"].get("source_path"))
        for row in capabilities
        if row["provenance"].get("source_path")
    )
    source_index = _source_index_rows(base, covered_paths, cache=cache, snapshot=snapshot)
    admitted_paths: set[str] = set()
    for row in capabilities:
        for key in ("source_path", "adapter_path"):
            value = row["provenance"].get(key)
            if isinstance(value, str):
                admitted_paths.add(value)
    harvested = _harvested_rows(base, admitted_paths, cache=cache, snapshot=snapshot)
    # `source_index` now scans `canonical/swe_kernel` as well as `canonical/runtime`,
    # so some harvested rows are already findable there.  Say so on the row instead
    # of hiding the executable half: findable and callable are different facts.
    indexed_paths = {row["path"] for row in source_index}
    for row in harvested:
        row["also_in_source_index"] = row["path"] in indexed_paths

    from canonical.runtime.unified_hidden_capability_federation_v1 import (
        CARRIER_REL_PATH as FEDERATED_CARRIER_PATH,
        compile_extended_source_index_rows,
    )

    extended_source_index = compile_extended_source_index_rows(
        base, covered_paths | indexed_paths, cache=cache, snapshot=snapshot
    )

    # The research record behind the capabilities: governance decisions,
    # verification receipts, action intents. Records, not capabilities -- see
    # _research_rows.
    covered_docs = {str(row.get("path")) for row in knowledge + skills if row.get("path")}
    research_index = _research_rows(base, covered_docs, cache=cache, snapshot=snapshot)

    for row in capabilities:
        if not row["triggers"]:
            raise UnifiedModelCompileError("CAPABILITY_WITHOUT_TRIGGERS:" + row["id"])

    anatomy = _anatomy_block(base)
    promotion = _promotion_block(base)
    grammar = _build_grammar(capabilities, engines)
    grammar["adapter_ast_index"] = _extract_adapter_ast_index(base, capabilities, cache=cache)

    included_sources: list[tuple[str, str]] = []
    for row in capabilities:
        source_path = row["provenance"].get("source_path")
        source_sha = row["provenance"].get("source_sha256")
        if isinstance(source_path, str) and isinstance(source_sha, str):
            included_sources.append((source_path, source_sha))
        evidence_path = row["verification"].get("evidence_path")
        evidence_sha = row["verification"].get("evidence_sha256")
        if isinstance(evidence_path, str) and isinstance(evidence_sha, str):
            included_sources.append((evidence_path, evidence_sha))
    for erow in engines:
        eroute = erow.get("route") if isinstance(erow.get("route"), Mapping) else {}
        esrc_path = eroute.get("source_path")
        esrc_sha = eroute.get("source_sha256")
        if isinstance(esrc_path, str) and isinstance(esrc_sha, str):
            included_sources.append((esrc_path, esrc_sha))
    for row in knowledge + skills:
        included_sources.append((str(row["path"]), str(row["sha256"])))
    for row in harvested:
        included_sources.append((row["path"], row["sha256"]))
    for rel in (FABRIC_PATH, REGISTRY_PATH, FEDERATED_CARRIER_PATH):
        path = base / rel
        if path.is_file():
            included_sources.append((rel, _cached_digest_file(path, base, cache, snapshot=snapshot, rel_hint=rel)))

    model: dict[str, Any] = {
        "schema": SCHEMA,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "objective": _objective_block(base),
        "theory": _theory_block(),
        "capabilities": capabilities,
        "engines": engines,
        "skills": skills,
        "knowledge": knowledge,
        "source_index": source_index,
        "extended_source_index": extended_source_index,
        "harvested_capabilities": harvested,
        "research_index": research_index,
        "grammar": grammar,
        "anatomy": anatomy,
        "promotion": promotion,
        "counts": {
            "capabilities": len(capabilities),
            "bound_capabilities": sum(
                1 for row in capabilities if row["kind"] == "BOUND_CAPABILITY"
            ),
            "receipt_backed_capabilities": sum(
                1 for row in capabilities if row["kind"] == "RECEIPT_BACKED_CAPABILITY"
            ),
            "engines": len(engines),
            "federated_kernel_engines": sum(
                1 for row in engines if row.get("kind") == "FEDERATED_KERNEL_ENGINE"
            ),
            "skills": len(skills),
            "knowledge_documents": len(knowledge),
            "source_index_modules": len(source_index),
            "harvested_capabilities": len(harvested),
            "harvested_contract_surfaces": sum(
                1 for row in harvested if row["invocation"] == "contract"
            ),
            "harvested_program_surfaces": sum(
                1 for row in harvested if row["invocation"] == "cli"
            ),
            "harvested_admitted": sum(1 for row in harvested if row["admitted"]),
            "source_index_entry_points": sum(
                1 for row in source_index if row["classification"] == "ENTRY_POINT"
            ),
            "extended_source_index_modules": len(extended_source_index),
            "research_index_records": len(research_index),
            "routing_tokens": len(grammar["index"]),
            "anatomy_domains": len(anatomy.get("domains") or {}),
            "anatomy_modules": sum(len(row.get("top") or []) for row in
                                   (anatomy.get("domains") or {}).values()),
            "promotion_candidates": promotion.get("candidates") or 0,
            "promotion_callable": promotion.get("callable_now") or 0,
            "promotion_auto_adapters": promotion.get("auto_adapted_callable_total") or 0,
            "promotion_contract_verified": promotion.get("auto_adapter_contract_verified") or 0,
        },
        "provenance": {
            "compiler": "canonical/runtime/compile_brain_unified_model_v1.py",
            "compiler_sha256": digest_file(
                base / "canonical/runtime/compile_brain_unified_model_v1.py"
            ),
            "source_tree_digest": digest_value(
                sorted(included_sources)
            ),
            "included_source_count": len(included_sources),
            "external_model_calls": 0,
            "network_calls": 0,
            "incremental_spend_usd": 0,
            "deterministic": True,
            "generated_from": "REPOSITORY_TREE_AT_COMPILE_TIME",
        },
        "non_claims": [
            "NOT_A_TRAINED_NEURAL_NETWORK__CONTAINS_NO_WEIGHTS",
            "NOT_AN_INDEPENDENT_VERIFICATION__SANDBOX_MEASUREMENT_ONLY",
            "NOT_TERMINAL_AUTHORITY__ZERO_CAPABILITY_AND_TERMINAL_CREDIT",
            "NOT_A_REPLACEMENT_FOR_THE_LIVE_REGISTRY_OR_LAWS",
            "KNOWLEDGE_IS_INDEXED_NOT_EMBEDDED__RETRIEVED_JUST_IN_TIME",
            "COVERAGE_IS_NOT_CAPABILITY__EXECUTION_STILL_REQUIRES_DECLARED_SUBSTRATE",
            "SOURCE_INDEX_IS_ADDRESSABLE_NOT_EXECUTABLE__NOT_REACHABLE_THROUGH_SOLVE",
            "RESEARCH_INDEX_IS_EVIDENCE_ABOUT_CAPABILITIES__NOT_A_CAPABILITY_ITSELF",
            "HARVESTED_SURFACE_IS_DISCOVERED_NOT_ADMITTED__EXECUTION_ISSUES_A_RECEIPT_AND_PROMOTES_NOTHING",
        ],
    }
    model["digest"] = {
        "algorithm": "sha256",
        "scope": "CANONICAL_JSON_OF_THIS_OBJECT_WITHOUT_THE_DIGEST_BLOCK",
        "value": artifact_digest(model),
    }
    cache.save()
    return model


def _zset_default_cache_path(base: Path) -> Path:
    return base / "canonical" / "astra_runtime" / "tmp" / "unified_model_zset_delta_v1.marshal"


def delta_compile_model(
    root: str | Path | None = None,
    *,
    state_cache_path: str | Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """DBSP Z-set incremental delta compiler over the repository tree.

    Tracks `(st_size, st_mtime_ns)` per indexed artifact across `research_index`,
    `knowledge`, `source_index`, and `extended_source_index`, computing exact
    Z-set deltas (`+1` added/modified, `-1` deleted, `0` unchanged) and producing
    a model dictionary 100% digest-identical to `compile_model(root)`.
    """
    t0 = time.perf_counter()
    base = Path(root or ROOT).resolve()
    cpath = Path(state_cache_path) if state_cache_path else _zset_default_cache_path(base)

    state: dict[str, Any] = {}
    if cpath.is_file():
        try:
            loaded = marshal.loads(cpath.read_bytes())
            if isinstance(loaded, dict) and loaded.get("zset_format_v") == 1:
                state = loaded
        except Exception:
            state = {}

    res_cache: dict[str, tuple[int, int, dict[str, Any]]] = dict(state.get("research") or {})
    knw_cache: dict[str, tuple[int, int, dict[str, Any]]] = dict(state.get("knowledge") or {})
    imp_cache: dict[str, tuple[int, int, tuple[str, ...]]] = dict(state.get("importers") or {})
    src_cache: dict[str, tuple[int, int, int, dict[str, Any]]] = dict(state.get("source") or {})
    ext_cache: dict[str, tuple[int, int, dict[str, Any]]] = dict(state.get("ext_source") or {})
    py_bundle_cache: dict[str, Any] = dict(state.get("py_bundle") or {})

    delta_added_or_modified = 0
    delta_reused = 0

    # Fast Z-set stat fingerprint over `.py` files + registry + evidence receipts
    astra_tmp = base / "canonical" / "astra_runtime" / "tmp"
    ev_dir = base / "canonical" / "astra_runtime" / "evidence"
    h_py = hashlib.sha256()
    for name in ("canonical", "tests"):
        bdir = base / name
        if not bdir.is_dir():
            continue
        for p in sorted(bdir.rglob("*.py")):
            if ".git" in p.parts or "__pycache__" in p.parts or p.is_relative_to(astra_tmp):
                continue
            st = p.stat()
            h_py.update(f"{p.as_posix()}:{st.st_size}:{st.st_mtime_ns}\n".encode("utf-8"))
    if ev_dir.is_dir():
        for ep in sorted(ev_dir.glob("*.json")):
            est = ep.stat()
            h_py.update(f"{ep.name}:{est.st_size}:{est.st_mtime_ns}\n".encode("utf-8"))
    reg_file = base / REGISTRY_PATH
    if reg_file.is_file():
        rst = reg_file.stat()
        h_py.update(f"REG:{rst.st_size}:{rst.st_mtime_ns}\n".encode("utf-8"))
    py_state_sig = h_py.hexdigest()

    if py_bundle_cache.get("sig") == py_state_sig:
        registry_keys = set(py_bundle_cache["registry_keys"])
        capabilities = [dict(r) for r in py_bundle_cache["capabilities"]]
        engines = [dict(r) for r in py_bundle_cache["engines"]]
        skills = [dict(r) for r in py_bundle_cache["skills"]]
        cached_harvested = [dict(r) for r in py_bundle_cache["harvested"]]
        cached_adapter_ast = dict(py_bundle_cache["adapter_ast"])
        delta_reused += len(capabilities) + len(cached_harvested)
    else:
        registry = _live_registry(base)
        registry_keys = set(registry.keys())
        capabilities = [_capability_row(cid, registry[cid], base) for cid in sorted(registry)]
        engines = _engine_rows(base)
        skills = _skill_rows(base)
        cached_harvested = None
        cached_adapter_ast = None
        delta_added_or_modified += len(capabilities)

    # 1. Incremental Z-set Knowledge rows
    k_paths: list[Path] = []
    for pattern in KNOWLEDGE_GLOBS:
        k_paths.extend(p for p in base.glob(pattern) if p.is_file())
    for pattern in STRUCTURED_KNOWLEDGE_GLOBS:
        k_paths.extend(p for p in base.glob(pattern) if p.is_file())
    for rel in STRUCTURED_KNOWLEDGE_PATHS:
        p = base / rel
        if p.is_file():
            k_paths.append(p)
    seen_k: set[str] = set()
    unique_k: list[tuple[str, Path]] = []
    for p in sorted(k_paths, key=lambda x: x.relative_to(base).as_posix()):
        rel = p.relative_to(base).as_posix()
        if any(rel.startswith(pref) for pref in KNOWLEDGE_EXCLUDE_PREFIXES) or rel in seen_k:
            continue
        seen_k.add(rel)
        unique_k.append((rel, p))

    laws = [p for r, p in unique_k if r.startswith("canonical/laws/")]
    authority = law_authority_map(laws)
    new_knw_cache: dict[str, tuple[int, int, dict[str, Any]]] = {}
    knowledge: list[dict[str, Any]] = []
    for rel, p in unique_k:
        st = p.stat()
        auth_val = authority.get(rel, "NOT_A_LAW")
        prev = knw_cache.get(rel)
        if prev is not None and prev[0] == st.st_size and prev[1] == st.st_mtime_ns and prev[2].get("authority") == auth_val:
            row = dict(prev[2])
            delta_reused += 1
        else:
            delta_added_or_modified += 1
            raw = p.read_bytes()
            if rel.endswith(".json"):
                try:
                    doc = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    doc = None
                text = json.dumps(doc, sort_keys=True, ensure_ascii=False) if doc is not None else raw.decode("utf-8", errors="replace")
                title = ""
                if isinstance(doc, Mapping):
                    for key in ("capability_id", "action_id", "schema", "objective", "title"):
                        val = doc.get(key)
                        if isinstance(val, str) and val.strip():
                            title = val.strip()
                            break
                headings: list[str] = []
                summary = text[:400]
                kind = "STRUCTURED_RECORD"
            else:
                text = raw.decode("utf-8", errors="replace")
                headings = _headings(text)
                title = headings[0] if headings else p.stem.replace("_", " ")
                summary = _first_paragraph(text)
                kind = "LAW" if rel.startswith("canonical/laws/") else "DOCUMENT"
            row = {
                "path": rel,
                "kind": kind,
                "title": title[:240],
                "title_terms": sorted(set(tokenize(title))),
                "headings": headings,
                "summary": summary,
                "bytes": len(raw),
                "sha256": digest_bytes(raw),
                "terms": _term_counts(text),
                "authority": auth_val,
            }
        new_knw_cache[rel] = (st.st_size, st.st_mtime_ns, row)
        knowledge.append(row)

    covered_paths = {cid[: -len(".auto.v1")] for cid in registry_keys if cid.endswith(".auto.v1")}
    covered_paths.update(
        str(row["provenance"].get("source_path"))
        for row in capabilities
        if row["provenance"].get("source_path")
    )

    # 2. Incremental Z-set Source Index + Reverse Import Graph
    new_imp_cache: dict[str, tuple[int, int, tuple[str, ...]]] = {}
    importers: dict[str, set[str]] = {}
    astra_tmp = base / "canonical" / "astra_runtime" / "tmp"
    for name in ("canonical", "tests"):
        bdir = base / name
        if not bdir.is_dir():
            continue
        for p in sorted(bdir.rglob("*.py")):
            if ".git" in p.parts or "__pycache__" in p.parts or p.is_relative_to(astra_tmp):
                continue
            p_key = p.as_posix()
            st = p.stat()
            prev_i = imp_cache.get(p_key)
            if prev_i is not None and prev_i[0] == st.st_size and prev_i[1] == st.st_mtime_ns:
                mods = prev_i[2]
                delta_reused += 1
            else:
                delta_added_or_modified += 1
                try:
                    txt = p.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                mods = _imported_module_stems(txt)
            new_imp_cache[p_key] = (st.st_size, st.st_mtime_ns, mods)
            for m0 in mods:
                importers.setdefault(m0, set()).add(p_key)

    src_candidates: list[tuple[str, Path, int, int, int]] = []
    seen_s: set[str] = set()
    for sroot in _SOURCE_ROOTS:
        bdir = base / sroot
        if not bdir.is_dir():
            continue
        for p in sorted(bdir.rglob("*.py")):
            if ".git" in p.parts or "__pycache__" in p.parts:
                continue
            rel = p.relative_to(base).as_posix()
            if rel in covered_paths or rel in seen_s:
                continue
            seen_s.add(rel)
            st = p.stat()
            n_imp = len(importers.get(p.stem, set()) - {rel})
            src_candidates.append((rel, p, st.st_size, st.st_mtime_ns, n_imp))

    new_src_cache: dict[str, tuple[int, int, int, dict[str, Any]]] = {}
    if src_candidates and len(src_candidates) == len(src_cache) and all(
        rel in src_cache
        and src_cache[rel][0] == sz
        and src_cache[rel][1] == mt
        and src_cache[rel][2] == n_imp
        for rel, _p, sz, mt, n_imp in src_candidates
    ):
        source_index = [dict(src_cache[rel][3]) for rel, *_ in src_candidates]
        new_src_cache = dict(src_cache)
        delta_reused += len(src_candidates)
    else:
        source_index = _source_index_rows(base, covered_paths)
        s_map = {r["path"]: r for r in source_index}
        for rel, _p, sz, mt, n_imp in src_candidates:
            if rel in s_map:
                new_src_cache[rel] = (sz, mt, n_imp, s_map[rel])
        delta_added_or_modified += len(src_candidates)

    indexed_paths = {row["path"] for row in source_index}
    if cached_harvested is not None:
        harvested = cached_harvested
    else:
        admitted_paths: set[str] = set()
        for row in capabilities:
            for key in ("source_path", "adapter_path"):
                val = row["provenance"].get(key)
                if isinstance(val, str):
                    admitted_paths.add(val)
        harvested = _harvested_rows(base, admitted_paths)
    for row in harvested:
        row["also_in_source_index"] = row["path"] in indexed_paths

    from canonical.runtime.unified_hidden_capability_federation_v1 import (
        CARRIER_REL_PATH as FEDERATED_CARRIER_PATH,
        _EXTENDED_SOURCE_TREES,
        compile_extended_source_index_rows,
    )

    excl_ext = covered_paths | indexed_paths
    ext_files: list[tuple[str, int, int]] = []
    for eroot in _EXTENDED_SOURCE_TREES:
        eb = base / eroot
        if not eb.is_dir():
            continue
        for p in sorted(eb.rglob("*.py")):
            if ".git" in p.parts or "__pycache__" in p.parts or p.is_relative_to(astra_tmp):
                continue
            rel = p.relative_to(base).as_posix()
            if rel in excl_ext:
                continue
            st = p.stat()
            ext_files.append((rel, st.st_size, st.st_mtime_ns))

    new_ext_cache: dict[str, tuple[int, int, dict[str, Any]]] = {}
    if py_bundle_cache.get("sig") == py_state_sig and ext_files and len(ext_files) == len(ext_cache) and all(
        rel in ext_cache and ext_cache[rel][0] == sz and ext_cache[rel][1] == mt
        for rel, sz, mt in ext_files
    ):
        extended_source_index = [dict(ext_cache[rel][2]) for rel, _, _ in ext_files]
        new_ext_cache = dict(ext_cache)
        delta_reused += len(ext_files)
    else:
        extended_source_index = compile_extended_source_index_rows(base, excl_ext)
        emap = {r["path"]: r for r in extended_source_index}
        for rel, sz, mt in ext_files:
            if rel in emap:
                new_ext_cache[rel] = (sz, mt, emap[rel])
        delta_added_or_modified += len(ext_files)

    # 3. Incremental Z-set Research Index (`7,400+` files!)
    covered_docs = {str(row.get("path")) for row in knowledge + skills if row.get("path")}
    new_res_cache: dict[str, tuple[int, int, dict[str, Any]]] = {}
    research_index: list[dict[str, Any]] = []
    for rel_root in _RESEARCH_ROOTS:
        rb = base / rel_root
        if not rb.is_dir():
            continue
        for path in sorted(rb.rglob("*")):
            if not path.is_file() or any(part in _NON_SOURCE_DIRS for part in path.parts):
                continue
            rel = path.relative_to(base).as_posix()
            if rel in covered_docs or rel in _GENERATED_OUTPUTS:
                continue
            try:
                st = path.stat()
            except OSError:
                continue
            prev_r = res_cache.get(rel)
            if prev_r is not None and prev_r[0] == st.st_size and prev_r[1] == st.st_mtime_ns:
                r_row = dict(prev_r[2])
                delta_reused += 1
            else:
                delta_added_or_modified += 1
                try:
                    raw = path.read_bytes()
                except OSError:
                    continue
                text = raw.decode("utf-8", errors="replace")
                schema_s = ""
                status_s = ""
                date_s = ""
                action_id = ""
                parts: list[str] = []
                if path.suffix == ".json":
                    try:
                        doc = json.loads(text)
                    except ValueError:
                        doc = None
                    if isinstance(doc, Mapping):
                        schema_s = str(doc.get("schema") or "")
                        status_s = str(doc.get("status") or "")
                        date_s = str(doc.get("date") or "")
                        action_id = str(doc.get("action_id") or "")
                        for fld in _RESEARCH_TEXT_FIELDS:
                            val = doc.get(fld)
                            if isinstance(val, str) and val:
                                parts.append(val)
                haystack = " ".join(parts) + " " + path.stem.replace("_", " ").replace("-", " ")
                r_row = {
                    "id": "research:" + rel,
                    "kind": "RESEARCH_RECORD",
                    "path": rel,
                    "sha256": digest_bytes(raw),
                    "schema": schema_s[:160],
                    "status": status_s[:80],
                    "date": date_s[:32],
                    "action_id": action_id[:160],
                    "capability": False,
                    "terms": _term_counts(haystack, limit=32),
                }
            new_res_cache[rel] = (st.st_size, st.st_mtime_ns, r_row)
            research_index.append(r_row)

    for row in capabilities:
        if not row["triggers"]:
            raise UnifiedModelCompileError("CAPABILITY_WITHOUT_TRIGGERS:" + row["id"])

    anatomy = _anatomy_block(base)
    promotion = _promotion_block(base)
    grammar = _build_grammar(capabilities, engines)
    if cached_adapter_ast is not None:
        grammar["adapter_ast_index"] = cached_adapter_ast
    else:
        grammar["adapter_ast_index"] = _extract_adapter_ast_index(base, capabilities)

    included_sources: list[tuple[str, str]] = []
    for row in capabilities:
        source_path = row["provenance"].get("source_path")
        source_sha = row["provenance"].get("source_sha256")
        if isinstance(source_path, str) and isinstance(source_sha, str):
            included_sources.append((source_path, source_sha))
        evidence_path = row["verification"].get("evidence_path")
        evidence_sha = row["verification"].get("evidence_sha256")
        if isinstance(evidence_path, str) and isinstance(evidence_sha, str):
            included_sources.append((evidence_path, evidence_sha))
    for erow in engines:
        eroute = erow.get("route") if isinstance(erow.get("route"), Mapping) else {}
        esrc_path = eroute.get("source_path")
        esrc_sha = eroute.get("source_sha256")
        if isinstance(esrc_path, str) and isinstance(esrc_sha, str):
            included_sources.append((esrc_path, esrc_sha))
    for row in knowledge + skills:
        included_sources.append((str(row["path"]), str(row["sha256"])))
    for row in harvested:
        included_sources.append((row["path"], row["sha256"]))
    for rel in (FABRIC_PATH, REGISTRY_PATH, FEDERATED_CARRIER_PATH):
        path = base / rel
        if path.is_file():
            included_sources.append((rel, digest_file(path)))

    model: dict[str, Any] = {
        "schema": SCHEMA,
        "model_id": MODEL_ID,
        "model_version": MODEL_VERSION,
        "objective": _objective_block(base),
        "theory": _theory_block(),
        "capabilities": capabilities,
        "engines": engines,
        "skills": skills,
        "knowledge": knowledge,
        "source_index": source_index,
        "extended_source_index": extended_source_index,
        "harvested_capabilities": harvested,
        "research_index": research_index,
        "grammar": grammar,
        "anatomy": anatomy,
        "promotion": promotion,
        "counts": {
            "capabilities": len(capabilities),
            "bound_capabilities": sum(1 for row in capabilities if row["kind"] == "BOUND_CAPABILITY"),
            "receipt_backed_capabilities": sum(
                1 for row in capabilities if row["kind"] == "RECEIPT_BACKED_CAPABILITY"
            ),
            "engines": len(engines),
            "federated_kernel_engines": sum(
                1 for row in engines if row.get("kind") == "FEDERATED_KERNEL_ENGINE"
            ),
            "skills": len(skills),
            "knowledge_documents": len(knowledge),
            "source_index_modules": len(source_index),
            "harvested_capabilities": len(harvested),
            "harvested_contract_surfaces": sum(1 for row in harvested if row["invocation"] == "contract"),
            "harvested_program_surfaces": sum(1 for row in harvested if row["invocation"] == "cli"),
            "harvested_admitted": sum(1 for row in harvested if row["admitted"]),
            "source_index_entry_points": sum(
                1 for row in source_index if row["classification"] == "ENTRY_POINT"
            ),
            "extended_source_index_modules": len(extended_source_index),
            "research_index_records": len(research_index),
            "routing_tokens": len(grammar["index"]),
            "anatomy_domains": len(anatomy.get("domains") or {}),
            "anatomy_modules": sum(
                len(row.get("top") or []) for row in (anatomy.get("domains") or {}).values()
            ),
            "promotion_candidates": promotion.get("candidates") or 0,
            "promotion_callable": promotion.get("callable_now") or 0,
            "promotion_auto_adapters": promotion.get("auto_adapted_callable_total") or 0,
            "promotion_contract_verified": promotion.get("auto_adapter_contract_verified") or 0,
        },
        "provenance": {
            "compiler": "canonical/runtime/compile_brain_unified_model_v1.py",
            "compiler_sha256": digest_file(base / "canonical/runtime/compile_brain_unified_model_v1.py"),
            "source_tree_digest": digest_value(sorted(included_sources)),
            "included_source_count": len(included_sources),
            "external_model_calls": 0,
            "network_calls": 0,
            "incremental_spend_usd": 0,
            "deterministic": True,
            "generated_from": "REPOSITORY_TREE_AT_COMPILE_TIME",
        },
        "non_claims": [
            "NOT_A_TRAINED_NEURAL_NETWORK__CONTAINS_NO_WEIGHTS",
            "NOT_AN_INDEPENDENT_VERIFICATION__SANDBOX_MEASUREMENT_ONLY",
            "NOT_TERMINAL_AUTHORITY__ZERO_CAPABILITY_AND_TERMINAL_CREDIT",
            "NOT_A_REPLACEMENT_FOR_THE_LIVE_REGISTRY_OR_LAWS",
            "KNOWLEDGE_IS_INDEXED_NOT_EMBEDDED__RETRIEVED_JUST_IN_TIME",
            "COVERAGE_IS_NOT_CAPABILITY__EXECUTION_STILL_REQUIRES_DECLARED_SUBSTRATE",
            "SOURCE_INDEX_IS_ADDRESSABLE_NOT_EXECUTABLE__NOT_REACHABLE_THROUGH_SOLVE",
            "RESEARCH_INDEX_IS_EVIDENCE_ABOUT_CAPABILITIES__NOT_A_CAPABILITY_ITSELF",
            "HARVESTED_SURFACE_IS_DISCOVERED_NOT_ADMITTED__EXECUTION_ISSUES_A_RECEIPT_AND_PROMOTES_NOTHING",
        ],
    }
    model["digest"] = {
        "algorithm": "sha256",
        "scope": "CANONICAL_JSON_OF_THIS_OBJECT_WITHOUT_THE_DIGEST_BLOCK",
        "value": artifact_digest(model),
    }

    deleted_count = (
        len(set(res_cache) - set(new_res_cache))
        + len(set(knw_cache) - set(new_knw_cache))
        + len(set(imp_cache) - set(new_imp_cache))
    )
    try:
        cpath.parent.mkdir(parents=True, exist_ok=True)
        cpath.write_bytes(
            marshal.dumps({
                "zset_format_v": 1,
                "research": new_res_cache,
                "knowledge": new_knw_cache,
                "importers": new_imp_cache,
                "source": new_src_cache,
                "ext_source": new_ext_cache,
                "py_bundle": {
                    "sig": py_state_sig,
                    "registry_keys": sorted(registry_keys),
                    "capabilities": capabilities,
                    "engines": engines,
                    "skills": skills,
                    "harvested": harvested,
                    "adapter_ast": grammar["adapter_ast_index"],
                },
            })
        )
    except OSError:
        pass

    stats = {
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "zset_reused_entries": delta_reused,
        "zset_recomputed_entries": delta_added_or_modified,
        "zset_deleted_entries": deleted_count,
        "digest": model["digest"]["value"],
    }
    return model, stats


_COLD_SECTION_KEYS: tuple[str, ...] = (
    "source_index",
    "extended_source_index",
    "knowledge",
    "research_index",
    "harvested_capabilities",
)


def _compute_section_byte_spans(raw_bytes: bytes) -> dict[str, list[int]]:
    """Compute exact UTF-8 `[start, end]` byte spans for top-level JSON array sections (`indent=1`)."""
    spans: dict[str, list[int]] = {}
    for sec in _COLD_SECTION_KEYS:
        header = f'\n "{sec}": ['.encode("ascii")
        h_pos = raw_bytes.find(header)
        if h_pos < 0:
            continue
        arr_start = h_pos + len(header) - 1  # points to `[`
        # Empty array fast check `[]`
        if raw_bytes[arr_start : arr_start + 2] == b"[]":
            spans[sec] = [arr_start, arr_start + 2]
            continue
        # At `indent=1`, top-level array closes with `\n ]` followed by `,` or `\n`
        close_pos = raw_bytes.find(b"\n ]", arr_start)
        if close_pos > arr_start:
            spans[sec] = [arr_start, close_pos + 3]
    return spans


def _build_hot_core_payload(model: Mapping[str, Any], raw_bytes: bytes) -> dict[str, Any]:
    """Extract the compact hot executable core (evicting 11.48 MB passive cold arrays)."""
    from canonical.runtime.brain_unified_model_v1 import _extract_routing_core

    raw_sha = hashlib.sha256(raw_bytes).hexdigest()
    core = _extract_routing_core(model, raw_sha)
    digest_val = str((model.get("digest") or {}).get("value") or "")
    needle = f'"value": "{digest_val}"'.encode("ascii")
    schema_needle = f'"schema": "{SCHEMA}"'.encode("ascii")
    core["artifact_bytes"] = len(raw_bytes)
    core["digest_needle_offset"] = raw_bytes.find(needle)
    core["schema_needle_offset"] = raw_bytes.find(schema_needle)
    core["section_byte_spans"] = _compute_section_byte_spans(raw_bytes)
    return core


def write_model(
    model: Mapping[str, Any],
    path: str | Path | None = None,
    *,
    root: str | Path | None = None,
) -> Path:
    base = Path(root or ROOT).resolve()
    target = Path(path) if path else base / DEFAULT_OUTPUT
    if not target.is_absolute():
        target = base / target
    target.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(model, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    raw_bytes = text.encode("utf-8")
    target.write_bytes(raw_bytes)

    # When writing the canonical artifact, also write the compact `<700 KB` hot core sidecar
    # and prewarm sidecar caches!
    if target.resolve() == (base / DEFAULT_OUTPUT).resolve():
        core_path = base / DEFAULT_CORE_OUTPUT
        core_payload = _build_hot_core_payload(model, raw_bytes)
        core_json = json.dumps(core_payload, separators=(",", ":"), sort_keys=True, ensure_ascii=False) + "\n"
        core_path.write_text(core_json, encoding="utf-8")
        if target.resolve() == (ROOT / DEFAULT_OUTPUT).resolve():
            from canonical.runtime.brain_unified_model_v1 import prewarm_sidecar_caches, _core_cache_dir

            prewarm_sidecar_caches(model, target)
            _prune_stale_untracked_sidecar_caches(
                _core_cache_dir(),
                hashlib.sha256(raw_bytes).hexdigest()[:24],
                ROOT,
            )
    return target


def _prune_stale_untracked_sidecar_caches(
    cache_dir: Path,
    active_sha_prefix: str,
    repo_root: Path,
) -> dict[str, int]:
    """Phase AT5: Remove stale *untracked* `unified_model_*` sidecar caches after prewarm.

    Never deletes git-tracked files, never touches the freshly prewarmed digest
    (`active_sha_prefix`), and never alters `BRAIN_UNIFIED_MODEL_V1.json` schema.
    """
    if not cache_dir.is_dir() or len(active_sha_prefix) < 16:
        return {"removed_files": 0, "reclaimed_bytes": 0}
    tracked: set[str] = set()
    try:
        import subprocess as _sp
        rel_dir = cache_dir.resolve().relative_to(repo_root.resolve()).as_posix()
        proc = _sp.run(
            ["git", "ls-files", "-z", "--", rel_dir],
            cwd=str(repo_root),
            capture_output=True,
            timeout=10,
            check=False,
        )
        if proc.returncode != 0:
            return {"removed_files": 0, "reclaimed_bytes": 0}
        for raw_p in proc.stdout.split(b"\0"):
            if raw_p:
                tracked.add(raw_p.decode("utf-8", errors="replace"))
    except Exception:
        return {"removed_files": 0, "reclaimed_bytes": 0}

    _prefixes = (
        "unified_model_core_",
        "unified_model_sec_",
        "unified_model_csr_",
        "unified_model_fts5_",
        "unified_model_hot_",
        ".unified_model_",
    )
    removed = 0
    reclaimed = 0
    for entry in sorted(cache_dir.iterdir()):
        if not entry.is_file():
            continue
        name = entry.name
        if not name.startswith(_prefixes):
            continue
        if active_sha_prefix in name:
            continue
        try:
            rel_entry = entry.resolve().relative_to(repo_root.resolve()).as_posix()
        except Exception:
            continue
        if rel_entry in tracked:
            continue
        try:
            sz = entry.stat().st_size
            entry.unlink()
            removed += 1
            reclaimed += sz
        except OSError:
            pass
    return {"removed_files": removed, "reclaimed_bytes": reclaimed}


def main(argv: list[str] | None = None) -> int:
    import argparse as _ap_cb
    parser = _ap_cb.ArgumentParser(description="Compile BRAIN_UNIFIED_MODEL_V1.json")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--kb-pack", default=None, help="Optional JSON/JSONL external knowledge pack to mount")
    parsed, unknown = parser.parse_known_args(argv)
    if unknown:
        print("usage: compile_brain_unified_model_v1.py [--output PATH] [--kb-pack PATH]", file=sys.stderr)
        return 2
    model = compile_model(kb_pack=parsed.kb_pack)
    target = write_model(model, parsed.output)
    reloaded = json.loads(target.read_text(encoding="utf-8"))
    recomputed = artifact_digest(reloaded)
    if recomputed != model["digest"]["value"]:
        raise SystemExit("MODEL_DIGEST_DOES_NOT_RELOAD")
    print("WROTE", target.relative_to(ROOT).as_posix())
    print("DIGEST", recomputed)
    for key, value in model["counts"].items():
        print(f"{key.upper()} {value}")
    print("BYTES", target.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
