"""Fast AST Capability Index over ACTIVE_ZERO_WEIGHT_KERNEL_MANIFEST_V1.

Eliminates the 1.21M LOC discovery tax by indexing all active runtime modules
and wired zero-regex organs (classes, functions, docstrings, exports) so any
agent or runtime can locate existing capabilities in milliseconds.
"""

from __future__ import annotations

import ast
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

MANIFEST_PATH = (
    Path(__file__).resolve().parent.parent
    / "runtime"
    / "ACTIVE_ZERO_WEIGHT_KERNEL_MANIFEST_V1.json"
)
REPO_ROOT = Path(__file__).resolve().parent.parent.parent


@dataclass(frozen=True)
class CapabilityEntry:
    module_path: str
    role: str  # "active_runtime" | "wired_organ"
    symbol: str
    kind: str  # "module" | "class" | "function"
    lineno: int
    signature: str
    doc_summary: str


def _first_line(doc: Optional[str]) -> str:
    if not doc:
        return ""
    for line in doc.splitlines():
        s = line.strip()
        if s:
            return s[:160]
    return ""


def _format_args(args: ast.arguments) -> str:
    names = [a.arg for a in args.posonlyargs]
    if args.posonlyargs:
        names.append("/")
    names.extend(a.arg for a in args.args)
    if args.vararg:
        names.append(f"*{args.vararg.arg}")
    elif args.kwonlyargs:
        names.append("*")
    names.extend(a.arg for a in args.kwonlyargs)
    if args.kwarg:
        names.append(f"**{args.kwarg.arg}")
    return f"({', '.join(names[:8])}{', ...' if len(names) > 8 else ''})"


def build_capability_index(
    manifest_path: Path = MANIFEST_PATH,
    repo_root: Path = REPO_ROOT,
) -> Tuple[List[CapabilityEntry], float]:
    """Parse all Python modules in the active zero-weight manifest into an index."""
    t0 = time.perf_counter()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    targets: List[Tuple[str, str]] = [
        (p, "active_runtime") for p in manifest.get("active_runtime_modules", [])
    ] + [
        (p, "wired_organ") for p in manifest.get("wired_repo_zero_regex_organs", [])
    ]

    entries: List[CapabilityEntry] = []
    seen_paths = set()
    for rel_path, role in targets:
        if not rel_path.endswith(".py") or rel_path in seen_paths:
            continue
        seen_paths.add(rel_path)
        full = repo_root / rel_path
        if not full.exists():
            continue
        try:
            tree = ast.parse(full.read_text(encoding="utf-8", errors="replace"), filename=rel_path)
        except SyntaxError:
            continue

        entries.append(
            CapabilityEntry(
                module_path=rel_path,
                role=role,
                symbol=Path(rel_path).stem,
                kind="module",
                lineno=1,
                signature="",
                doc_summary=_first_line(ast.get_docstring(tree)),
            )
        )
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                entries.append(
                    CapabilityEntry(
                        module_path=rel_path,
                        role=role,
                        symbol=node.name,
                        kind="class",
                        lineno=node.lineno,
                        signature="",
                        doc_summary=_first_line(ast.get_docstring(node)),
                    )
                )
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                entries.append(
                    CapabilityEntry(
                        module_path=rel_path,
                        role=role,
                        symbol=node.name,
                        kind="function",
                        lineno=node.lineno,
                        signature=_format_args(node.args),
                        doc_summary=_first_line(ast.get_docstring(node)),
                    )
                )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return entries, elapsed_ms


def query_capabilities(
    entries: Sequence[CapabilityEntry],
    query: str,
    top_k: int = 10,
) -> List[Tuple[float, CapabilityEntry]]:
    """Rank indexed capabilities by token overlap across symbol, path, and docstring."""
    tokens = [t for t in re.split(r"[^a-z0-9]+", query.lower()) if len(t) >= 2]
    if not tokens:
        return []
    scored: List[Tuple[float, CapabilityEntry]] = []
    for e in entries:
        sym_low = e.symbol.lower()
        path_low = e.module_path.lower()
        doc_low = e.doc_summary.lower()
        score = 0.0
        for tok in tokens:
            if tok in sym_low:
                score += 4.0
            if tok in path_low:
                score += 2.0
            if tok in doc_low:
                score += 1.0
        if score > 0.0:
            if e.role == "active_runtime":
                score += 0.5
            scored.append((score, e))
    scored.sort(key=lambda x: (-x[0], x[1].module_path, x[1].lineno))
    return scored[:top_k]


if __name__ == "__main__":
    import sys

    idx, ms = build_capability_index()
    print(f"Indexed {len(idx)} capabilities across active/wired manifest in {ms:.1f} ms")
    if len(sys.argv) > 1:
        q = " ".join(sys.argv[1:])
        for score, entry in query_capabilities(idx, q, top_k=10):
            print(f"  [{score:4.1f}] {entry.module_path}:{entry.lineno} {entry.kind} {entry.symbol}{entry.signature} — {entry.doc_summary}")
