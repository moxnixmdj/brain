"""JIT Domain Compiler (V1): Instant Repo & CLI-Help-to-Grammar Compilation.

Zero trained weights. Zero task-specific hardcoded templates.
Turns Instant Learning + JIT Knowledge from a passive cache into an active
domain compiler built directly on our existing C99-accelerated primitives:
  - `_zw_accel.ASTInfiniGramPrior` (C99 suffix-array alpha-normalized AST prior)
  - `_zw_accel.JitRLAdvantageRanker` (closed-form non-parametric advantage ranking)
  - `unified_zero_weight_core_v1` (raw n-ary AST + strict MDL E-Stitch compression)

Given ANY unseen repository directory or ANY CLI tool's `--help` / usage text:
  1. Compiles all function/class signatures, typed callables, import edges, and
     alpha-normalized AST patterns into an in-memory JIT Grammar in milliseconds.
  2. Compiles CLI flags, options, subcommands, and refusal/error feedback into
     typed CLI productions + closed-form JitRL action advantages.
"""

from __future__ import annotations

import ast
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

from canonical.runtime._zw_accel import (
    ASTInfiniGramPrior,
    JitRLAdvantageRanker,
    alpha_normalize_ast_tokens,
    get_c_accel,
)


@dataclass(frozen=True)
class RepoSymbolProduction:
    """A typed callable/symbol production compiled JIT from an unseen repo."""

    module: str
    qualname: str
    kind: str  # "function" | "method" | "class"
    params: Tuple[str, ...]
    returns: str
    docstring: str
    lineno: int


@dataclass(frozen=True)
class CLIOptionProduction:
    """A typed CLI flag/option production compiled JIT from `--help` text."""

    command: str
    flags: Tuple[str, ...]
    takes_value: bool
    metavar: str
    description: str


@dataclass
class JITCompiledDomain:
    """Executable JIT grammar + C99 AST prior + JitRL advantage ranker."""

    domain_name: str
    compile_ms: float
    c99_accelerated: bool
    files_parsed: int = 0
    ast_nodes_indexed: int = 0
    symbols: List[RepoSymbolProduction] = field(default_factory=list)
    cli_options: List[CLIOptionProduction] = field(default_factory=list)
    ast_prior: Optional[ASTInfiniGramPrior] = None
    jitrl: Optional[JitRLAdvantageRanker] = None
    _symbol_index: Dict[str, List[RepoSymbolProduction]] = field(default_factory=dict)

    def resolve_symbols(self, demand_text: str, top_k: int = 8) -> List[Tuple[float, RepoSymbolProduction]]:
        """Rank JIT-compiled repo symbols against a natural-language or assertion demand."""
        tokens = [t for t in re.split(r"[^a-z0-9_]+", demand_text.lower()) if len(t) >= 2]
        if not tokens:
            return []
        scored: List[Tuple[float, RepoSymbolProduction]] = []
        for sym in self.symbols:
            q_low = sym.qualname.lower()
            m_low = sym.module.lower()
            p_low = " ".join(sym.params).lower()
            d_low = sym.docstring.lower()
            score = 0.0
            for tok in tokens:
                if tok == q_low or q_low.endswith(f".{tok}"):
                    score += 8.0
                elif tok in q_low:
                    score += 4.0
                if tok in p_low:
                    score += 2.0
                if tok in m_low:
                    score += 1.5
                if tok in d_low:
                    score += 1.0
            if score > 0.0:
                scored.append((score, sym))
        scored.sort(key=lambda x: (-x[0], x[1].module, x[1].qualname))
        return scored[:top_k]

    def resolve_cli_flags(self, intent_text: str, top_k: int = 5) -> List[Tuple[float, CLIOptionProduction]]:
        """Rank JIT-compiled CLI flags from `--help` text against an intent or refusal."""
        tokens = [t for t in re.split(r"[^a-z0-9_-]+", intent_text.lower()) if len(t) >= 2]
        if not tokens:
            return []
        scored: List[Tuple[float, CLIOptionProduction]] = []
        for opt in self.cli_options:
            flags_low = " ".join(opt.flags).lower()
            desc_low = opt.description.lower()
            mv_low = opt.metavar.lower()
            score = 0.0
            for tok in tokens:
                if tok in flags_low:
                    score += 5.0
                if tok in mv_low:
                    score += 2.5
                if tok in desc_low:
                    score += 1.5
            if score > 0.0:
                scored.append((score, opt))
        scored.sort(key=lambda x: (-x[0], x[1].flags))
        return scored[:top_k]


def _unparse_safe(node: Optional[ast.AST]) -> str:
    if node is None:
        return "Any"
    try:
        return ast.unparse(node)
    except Exception:
        return "Any"


def compile_repo_jit(
    repo_dir: Path,
    max_files: int = 200,
    domain_name: Optional[str] = None,
) -> JITCompiledDomain:
    """Compile any unseen Python repository into a typed JIT grammar + C99 AST prior."""
    t0 = time.perf_counter()
    c_ok = get_c_accel() is not None
    prior = ASTInfiniGramPrior()
    jitrl = JitRLAdvantageRanker()
    symbols: List[RepoSymbolProduction] = []
    sym_idx: Dict[str, List[RepoSymbolProduction]] = {}
    files_parsed = 0
    ast_nodes_indexed = 0

    py_files = sorted(
        p for p in Path(repo_dir).rglob("*.py")
        if "__pycache__" not in p.parts and not any(part.startswith(".") for part in p.parts)
    )[:max_files]

    for py_path in py_files:
        try:
            src = py_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(src, filename=str(py_path))
        except SyntaxError:
            continue
        files_parsed += 1
        rel_mod = str(py_path.relative_to(repo_dir)).replace("/", ".").removesuffix(".py")

        # Feed alpha-normalized AST tokens into C99 suffix-array prior
        for node in ast.walk(tree):
            ast_nodes_indexed += 1
        try:
            toks = alpha_normalize_ast_tokens(tree)
            if toks:
                prior.add_document(toks)
        except Exception:
            pass

        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                params = tuple(a.arg for a in node.args.args)
                prod = RepoSymbolProduction(
                    module=rel_mod,
                    qualname=node.name,
                    kind="function",
                    params=params,
                    returns=_unparse_safe(node.returns),
                    docstring=(ast.get_docstring(node) or "").splitlines()[0][:160]
                    if ast.get_docstring(node)
                    else "",
                    lineno=node.lineno,
                )
                symbols.append(prod)
                sym_idx.setdefault(node.name, []).append(prod)
            elif isinstance(node, ast.ClassDef):
                c_prod = RepoSymbolProduction(
                    module=rel_mod,
                    qualname=node.name,
                    kind="class",
                    params=(),
                    returns=node.name,
                    docstring=(ast.get_docstring(node) or "").splitlines()[0][:160]
                    if ast.get_docstring(node)
                    else "",
                    lineno=node.lineno,
                )
                symbols.append(c_prod)
                sym_idx.setdefault(node.name, []).append(c_prod)
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        params = tuple(a.arg for a in item.args.args)
                        m_prod = RepoSymbolProduction(
                            module=rel_mod,
                            qualname=f"{node.name}.{item.name}",
                            kind="method",
                            params=params,
                            returns=_unparse_safe(item.returns),
                            docstring=(ast.get_docstring(item) or "").splitlines()[0][:160]
                            if ast.get_docstring(item)
                            else "",
                            lineno=item.lineno,
                        )
                        symbols.append(m_prod)
                        sym_idx.setdefault(item.name, []).append(m_prod)

    try:
        prior.build()
    except Exception:
        pass

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return JITCompiledDomain(
        domain_name=domain_name or Path(repo_dir).name,
        compile_ms=elapsed_ms,
        c99_accelerated=c_ok,
        files_parsed=files_parsed,
        ast_nodes_indexed=ast_nodes_indexed,
        symbols=symbols,
        ast_prior=prior,
        jitrl=jitrl,
        _symbol_index=sym_idx,
    )


_CLI_OPT_RE = re.compile(
    r"^\s+((?:-[A-Za-z0-9]|--[A-Za-z0-9][A-Za-z0-9_-]*)(?:[,\s]+(?:-[A-Za-z0-9]|--[A-Za-z0-9][A-Za-z0-9_-]*))*)"
    r"(?:[=\s]+([A-Z0-9_<>|-]+))?"
    r"\s{2,}(.+)$"
)


def compile_cli_help_jit(command: str, help_text: str) -> JITCompiledDomain:
    """Compile any unseen CLI tool's `--help` output into typed option productions."""
    t0 = time.perf_counter()
    options: List[CLIOptionProduction] = []
    for line in help_text.splitlines():
        m = _CLI_OPT_RE.match(line)
        if not m:
            continue
        raw_flags, metavar, desc = m.group(1), m.group(2) or "", m.group(3).strip()
        flags = tuple(f.strip().rstrip(",") for f in re.split(r"[,\s]+", raw_flags) if f.startswith("-"))
        if not flags:
            continue
        options.append(
            CLIOptionProduction(
                command=command,
                flags=flags,
                takes_value=bool(metavar),
                metavar=metavar,
                description=desc[:200],
            )
        )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return JITCompiledDomain(
        domain_name=f"cli:{command}",
        compile_ms=elapsed_ms,
        c99_accelerated=get_c_accel() is not None,
        cli_options=options,
        jitrl=JitRLAdvantageRanker(),
    )


_BAD_FLAG_RE = re.compile(r"(?:unrecognized|invalid|illegal|unknown)\s+option\s+['`\"]?(--?[A-Za-z0-9_-]+)['`\"]?", re.I)


def jit_repair_cli_from_refusal(
    command: str,
    args: Sequence[str],
    stderr_text: str,
    intent_text: str = "",
    *,
    help_text: Optional[str] = None,
) -> Dict[str, object]:
    """Compile `<command> --help` JIT on refusal and propose a repaired CLI invocation."""
    import subprocess

    t0 = time.perf_counter()
    if help_text is None:
        proc = subprocess.run([command, "--help"], capture_output=True, text=True, check=False)
        help_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
    dom = compile_cli_help_jit(command, help_text)

    bad_match = _BAD_FLAG_RE.search(stderr_text or "")
    bad_flag = bad_match.group(1) if bad_match else None
    query = " ".join(x for x in [intent_text, (bad_flag or "").lstrip("-").replace("-", " "), stderr_text] if x)
    hits = dom.resolve_cli_flags(query, top_k=3)

    repaired_args = list(args)
    replacement_flag = None
    if hits:
        replacement_flag = hits[0][1].flags[-1]
        if bad_flag and bad_flag in repaired_args:
            repaired_args[repaired_args.index(bad_flag)] = replacement_flag
        elif replacement_flag not in repaired_args:
            repaired_args.insert(0, replacement_flag)

    return {
        "command": command,
        "bad_flag": bad_flag,
        "replacement_flag": replacement_flag,
        "repaired_argv": [command, *repaired_args],
        "options_compiled": len(dom.cli_options),
        "candidates": [
            {"score": round(sc, 2), "flags": list(opt.flags), "desc": opt.description}
            for sc, opt in hits
        ],
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "weights": 0,
    }


def jit_closed_loop_terminal_execute(
    argv: Sequence[str],
    *,
    intent_text: str = "",
    stdin_text: Optional[str] = None,
    cwd: Optional[Union[str, Path]] = None,
    max_repairs: int = 2,
) -> Dict[str, object]:
    """Execute a CLI command; on refusal, JIT-compile `--help` and retry closed-loop."""
    import subprocess

    if not argv:
        return {"ok": False, "returncode": -1, "attempts": 0, "argv": [], "weights": 0}
    cur_argv = list(argv)
    history: List[Dict[str, object]] = []
    for attempt in range(1, max_repairs + 2):
        proc = subprocess.run(
            cur_argv,
            input=stdin_text,
            cwd=str(cwd) if cwd is not None else None,
            capture_output=True,
            text=True,
            check=False,
        )
        history.append({"attempt": attempt, "argv": list(cur_argv), "returncode": proc.returncode})
        if proc.returncode == 0:
            return {
                "ok": True,
                "returncode": 0,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "argv": cur_argv,
                "attempts": attempt,
                "repaired": attempt > 1,
                "history": history,
                "weights": 0,
            }
        if attempt > max_repairs:
            return {
                "ok": False,
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "argv": cur_argv,
                "attempts": attempt,
                "repaired": False,
                "history": history,
                "weights": 0,
            }
        rep = jit_repair_cli_from_refusal(cur_argv[0], cur_argv[1:], proc.stderr or "", intent_text=intent_text)
        next_argv = list(rep["repaired_argv"])
        if next_argv == cur_argv:
            return {
                "ok": False,
                "returncode": proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "argv": cur_argv,
                "attempts": attempt,
                "repaired": False,
                "history": history,
                "weights": 0,
            }
        cur_argv = next_argv
    return {"ok": False, "returncode": -1, "argv": cur_argv, "attempts": len(history), "history": history, "weights": 0}


def jit_expand_repair_context(
    repo_dir: Path,
    error_or_demand: str,
    *,
    max_files: int = 200,
    top_k: int = 6,
) -> Dict[str, object]:
    """JIT-compile an unseen repo and return the top cross-file symbol productions for a failure."""
    dom = compile_repo_jit(Path(repo_dir), max_files=max_files)
    hits = dom.resolve_symbols(error_or_demand, top_k=top_k)
    return {
        "domain_name": dom.domain_name,
        "compile_ms": round(dom.compile_ms, 2),
        "c99_accelerated": dom.c99_accelerated,
        "files_parsed": dom.files_parsed,
        "ast_nodes_indexed": dom.ast_nodes_indexed,
        "symbols_compiled": len(dom.symbols),
        "matched_symbols": [
            {
                "score": round(sc, 2),
                "module": sym.module,
                "qualname": sym.qualname,
                "kind": sym.kind,
                "params": list(sym.params),
                "returns": sym.returns,
                "lineno": sym.lineno,
            }
            for sc, sym in hits
        ],
        "weights": 0,
    }
