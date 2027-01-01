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
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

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
    seen_flags: set[Tuple[str, ...]] = set()
    for line in help_text.splitlines():
        m = _CLI_OPT_RE.match(line)
        if not m:
            continue
        raw_flags, metavar, desc = m.group(1), m.group(2) or "", m.group(3).strip()
        flags = tuple(f.strip().rstrip(",") for f in re.split(r"[,\s]+", raw_flags) if f.startswith("-"))
        if not flags:
            continue
        seen_flags.add(flags)
        options.append(
            CLIOptionProduction(
                command=command,
                flags=flags,
                takes_value=bool(metavar),
                metavar=metavar,
                description=desc[:200],
            )
        )
    # Fallback / augmentation via `tool_census_v1.parse_flags` for diverse GNU/BSD help layouts
    try:
        from canonical.runtime.tool_census_v1 import parse_flags as _tc_parse_flags

        for row in _tc_parse_flags(help_text):
            raw_fl = row.get("flags") or ([row["flag"]] if row.get("flag") else [])
            flags_t = tuple(str(x).strip() for x in raw_fl if str(x).strip().startswith("-"))
            if not flags_t or any(f in sf for f in flags_t for sf in seen_flags):
                continue
            seen_flags.add(flags_t)
            ph = str(row.get("placeholder") or row.get("metavar") or "").strip()
            options.append(
                CLIOptionProduction(
                    command=command,
                    flags=flags_t,
                    takes_value=bool(ph),
                    metavar=ph,
                    description=str(row.get("description") or "")[:200],
                )
            )
    except Exception:
        pass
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
    cwd: Optional[Union[str, Path]] = None,
) -> Dict[str, object]:
    """Compile `<command> --help` JIT on refusal and propose a repaired CLI invocation."""
    import subprocess

    t0 = time.perf_counter()
    if help_text is None:
        try:
            proc = subprocess.run(
                [command, "--help"],
                cwd=str(cwd) if cwd is not None else None,
                capture_output=True,
                text=True,
                check=False,
            )
            help_text = (proc.stdout or "") + "\n" + (proc.stderr or "")
        except OSError:
            help_text = ""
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
    env_overrides: Optional[Dict[str, str]] = None,
    max_repairs: int = 3,
) -> Dict[str, object]:
    """Execute a CLI command; on multi-step stateful refusals, repair and retry closed-loop.

    Handles:
      1. `PermissionError` / `Permission denied` on executable path -> `chmod +x` + retry
      2. Missing env var refusal (`MY_TOKEN not set` / `KeyError: 'MY_TOKEN'`) -> inject from `env_overrides` + retry
      3. Unknown/invalid CLI flag -> JIT-compile `<cmd> --help` + rewrite argv + retry
    """
    import os
    import subprocess

    if not argv:
        return {"ok": False, "returncode": -1, "attempts": 0, "argv": [], "weights": 0}
    cur_argv = list(argv)
    cur_env = dict(os.environ)
    history: List[Dict[str, object]] = []
    repairs_applied: List[str] = []
    _env_re = re.compile(r"(?:KeyError:\s*['\"]|missing\s+(?:env(?:ironment)?\s+)?(?:var(?:iable)?\s+)?|unset\s+)([A-Z][A-Z0-9_]{2,})|\b([A-Z][A-Z0-9_]{2,})\s+(?:is\s+not\s+set|not\s+set|required)|\b([A-Z][A-Z0-9_]{2,}):\s*(?:unset|not\s+set|unbound\s+variable|parameter\s+null\s+or\s+not\s+set)", re.I)

    for attempt in range(1, max_repairs + 2):
        try:
            proc = subprocess.run(
                cur_argv,
                input=stdin_text,
                cwd=str(cwd) if cwd is not None else None,
                env=cur_env,
                capture_output=True,
                text=True,
                check=False,
            )
            rc, out, err = proc.returncode, proc.stdout, proc.stderr
        except PermissionError as exc:
            rc, out, err = 126, "", f"Permission denied: {exc}"
        except FileNotFoundError as exc:
            rc, out, err = 127, "", f"No such file or directory: {exc}"

        history.append({"attempt": attempt, "argv": list(cur_argv), "returncode": rc})
        if rc == 0:
            return {
                "ok": True,
                "returncode": 0,
                "stdout": out,
                "stderr": err,
                "argv": cur_argv,
                "attempts": attempt,
                "repaired": attempt > 1,
                "repairs_applied": repairs_applied,
                "history": history,
                "weights": 0,
            }
        if attempt > max_repairs:
            return {
                "ok": False,
                "returncode": rc,
                "stdout": out,
                "stderr": err,
                "argv": cur_argv,
                "attempts": attempt,
                "repaired": False,
                "repairs_applied": repairs_applied,
                "history": history,
                "weights": 0,
            }

        combined_err = f"{err}\n{out}"
        # Stateful Repair 1: Permission denied -> chmod +x
        if "permission denied" in combined_err.lower() or rc == 126:
            target = Path(cwd) / cur_argv[0] if cwd and not Path(cur_argv[0]).is_absolute() else Path(cur_argv[0])
            if target.exists():
                os.chmod(target, target.stat().st_mode | 0o111)
                repairs_applied.append(f"chmod+x:{target.name}")
                continue

        # Stateful Repair 2: Missing env var -> inject from env_overrides
        env_m = _env_re.search(combined_err)
        if env_m and env_overrides:
            var_name = env_m.group(1) or env_m.group(2) or env_m.group(3)
            if var_name and var_name in env_overrides and cur_env.get(var_name) != env_overrides[var_name]:
                cur_env[var_name] = env_overrides[var_name]
                repairs_applied.append(f"env:{var_name}")
                continue

        # Stateful Repair 3: Unknown CLI flag -> JIT `--help` compilation
        rep = jit_repair_cli_from_refusal(cur_argv[0], cur_argv[1:], err or "", intent_text=intent_text, cwd=cwd)
        next_argv = list(rep["repaired_argv"])
        if next_argv == cur_argv:
            return {
                "ok": False,
                "returncode": rc,
                "stdout": out,
                "stderr": err,
                "argv": cur_argv,
                "attempts": attempt,
                "repaired": False,
                "repairs_applied": repairs_applied,
                "history": history,
                "weights": 0,
            }
        repairs_applied.append(f"cli_flag:{rep.get('bad_flag')}->{rep.get('replacement_flag')}")
        cur_argv = next_argv
    return {"ok": False, "returncode": -1, "argv": cur_argv, "attempts": len(history), "repairs_applied": repairs_applied, "history": history, "weights": 0}


def jit_compile_and_solve_math_prose(prose: str) -> Dict[str, object]:
    """Compile raw English math/science prose into our zero-weight exact CAS."""
    from canonical.runtime._zw_symbolic_math import solve_math_prose_v2

    t0 = time.perf_counter()
    res = solve_math_prose_v2(prose)
    if isinstance(res, dict) and "solved" in res:
        out = dict(res)
    else:
        out = {"solved": res is not None, "answer": res}
    out["jit_elapsed_ms"] = round((time.perf_counter() - t0) * 1000.0, 3)
    out["weights"] = 0
    return out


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


# ---------------------------------------------------------------------------
# Universal JIT Environment Compiler 2: DOM / Accessibility-Tree (OSWorld)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class UIActionProduction:
    """A typed UI interaction production compiled JIT from a live DOM/A11y tree."""

    node_id: str
    role: str
    name: str
    action_kind: str  # "click" | "type" | "toggle" | "select"
    bounds: Tuple[int, int, int, int]  # (x, y, w, h)
    path: str


_ROLE_TO_ACTION = {
    "button": "click",
    "link": "click",
    "menuitem": "click",
    "tab": "click",
    "textbox": "type",
    "input": "type",
    "searchbox": "type",
    "textarea": "type",
    "checkbox": "toggle",
    "switch": "toggle",
    "radio": "toggle",
    "combobox": "select",
    "listbox": "select",
}


def compile_a11y_tree_jit(a11y_root: Dict[str, Any], *, domain_name: str = "ui:a11y") -> Dict[str, object]:
    """Compile any unseen nested DOM/Accessibility tree into typed UIActionProductions."""
    t0 = time.perf_counter()
    productions: List[UIActionProduction] = []

    def _walk(node: Any, prefix: str, idx: int) -> None:
        if not isinstance(node, dict):
            return
        role = str(node.get("role", "")).lower().strip()
        name = str(node.get("name") or node.get("text") or node.get("label") or "").strip()
        nid = str(node.get("id") or f"{prefix}/{role or 'node'}[{idx}]")
        raw_b = node.get("bounds") or (0, 0, 0, 0)
        bounds = (
            int(raw_b[0]), int(raw_b[1]), int(raw_b[2]), int(raw_b[3])
        ) if isinstance(raw_b, (list, tuple)) and len(raw_b) == 4 else (0, 0, 0, 0)
        cur_path = f"{prefix}/{role or 'node'}[{idx}]"
        if role in _ROLE_TO_ACTION or node.get("clickable") or node.get("editable"):
            act = _ROLE_TO_ACTION.get(role, "type" if node.get("editable") else "click")
            productions.append(
                UIActionProduction(
                    node_id=nid,
                    role=role or "element",
                    name=name,
                    action_kind=act,
                    bounds=bounds,
                    path=cur_path,
                )
            )
        for ci, child in enumerate(node.get("children") or ()):
            _walk(child, cur_path, ci)

    _walk(a11y_root, "", 0)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "domain_name": domain_name,
        "compile_ms": round(elapsed_ms, 3),
        "productions": productions,
        "count": len(productions),
        "weights": 0,
    }


def resolve_ui_action_jit(
    compiled_ui: Dict[str, object],
    intent_text: str,
    *,
    top_k: int = 3,
) -> List[Dict[str, object]]:
    """Ground a natural-language UI intent against JIT-compiled A11y productions."""
    prods: Sequence[UIActionProduction] = compiled_ui.get("productions", ())  # type: ignore[assignment]
    tokens = [t for t in re.split(r"[^a-z0-9_]+", intent_text.lower()) if len(t) >= 2]
    if not tokens:
        return []
    scored: List[Tuple[float, UIActionProduction]] = []
    for p in prods:
        n_low = p.name.lower()
        r_low = p.role.lower()
        a_low = p.action_kind.lower()
        score = 0.0
        for tok in tokens:
            if tok == n_low:
                score += 8.0
            elif tok in n_low:
                score += 4.5
            if tok == a_low or tok in a_low:
                score += 2.5
            if tok == r_low or tok in r_low:
                score += 2.0
        if score > 0.0:
            scored.append((score, p))
    scored.sort(key=lambda x: (-x[0], x[1].node_id))
    return [
        {
            "score": round(sc, 2),
            "node_id": p.node_id,
            "action_kind": p.action_kind,
            "role": p.role,
            "name": p.name,
            "center": (p.bounds[0] + p.bounds[2] // 2, p.bounds[1] + p.bounds[3] // 2),
        }
        for sc, p in scored[:top_k]
    ]


# ---------------------------------------------------------------------------
# Universal JIT Environment Compiler 3: Oracle-Free Relational World Model
# + O(1) Bounded Recurrent Summary Memory (RSM) for Interactive Worlds (ARC-3)
# ---------------------------------------------------------------------------


def _extract_grid_objects(grid: Sequence[Sequence[int]], bg: int = 0) -> Dict[int, Tuple[int, int]]:
    """Extract per-color object anchor (min_r, min_c) from a raw 2D integer grid."""
    anchors: Dict[int, List[Tuple[int, int]]] = {}
    for r, row in enumerate(grid):
        for c, val in enumerate(row):
            if val != bg:
                anchors.setdefault(int(val), []).append((r, c))
    return {
        color: (min(p[0] for p in pts), min(p[1] for p in pts))
        for color, pts in anchors.items()
    }


class JITRelationalWorldModel:
    """Oracle-free relational transition inducer with O(1) bounded RSM summary.

    Observes raw `(grid_before, action, grid_after)` transitions and induces:
      1. Ego kinematic deltas: `action -> (ego_color, dr, dc)`
      2. Multi-object push/collision laws: `(action, pushed_color) -> (dr, dc)`
         when ego moves onto an adjacent object's cell.
      3. Bounded O(1) summary memory (`max_laws`) + nogood blocked transitions.
    """

    def __init__(self, *, bg: int = 0, max_laws: int = 64) -> None:
        self.bg = bg
        self.max_laws = max_laws
        self.ego_laws: Dict[str, Tuple[int, int, int]] = {}  # action -> (ego_color, dr, dc)
        self.push_laws: Dict[Tuple[str, int], Tuple[int, int]] = {}  # (action, obj_color) -> (dr, dc)
        self.nogoods: set[Tuple[Tuple[Tuple[int, Tuple[int, int]], ...], str]] = set()
        self.observations: int = 0

    def observe(
        self,
        grid_before: Sequence[Sequence[int]],
        action: str,
        grid_after: Sequence[Sequence[int]],
    ) -> Dict[str, object]:
        """Induce relational laws from a single raw-grid transition (no oracle)."""
        self.observations += 1
        obj_b = _extract_grid_objects(grid_before, self.bg)
        obj_a = _extract_grid_objects(grid_after, self.bg)
        moved: Dict[int, Tuple[int, int]] = {}
        for color, pos_b in obj_b.items():
            if color in obj_a and obj_a[color] != pos_b:
                moved[color] = (obj_a[color][0] - pos_b[0], obj_a[color][1] - pos_b[1])

        if not moved:
            state_sig = tuple(sorted(obj_b.items()))
            if len(self.nogoods) < self.max_laws * 4:
                self.nogoods.add((state_sig, action))
            return {"induced": False, "moved": {}, "nogood_recorded": True}

        # Single-object move -> ego kinematic law
        if len(moved) == 1:
            ego_c, (dr, dc) = next(iter(moved.items()))
            if len(self.ego_laws) < self.max_laws:
                self.ego_laws[action] = (ego_c, dr, dc)
        else:
            # Multi-object move -> identify ego (moved into another object's previous cell) + pushed object
            ego_c = None
            for c1, (dr1, dc1) in moved.items():
                dest1 = (obj_b[c1][0] + dr1, obj_b[c1][1] + dc1)
                if any(c2 != c1 and obj_b[c2] == dest1 for c2 in moved):
                    ego_c = c1
                    break
            if ego_c is not None:
                edr, edc = moved[ego_c]
                if len(self.ego_laws) < self.max_laws:
                    self.ego_laws[action] = (ego_c, edr, edc)
                for c2, (dr2, dc2) in moved.items():
                    if c2 != ego_c and len(self.push_laws) < self.max_laws:
                        self.push_laws[(action, c2)] = (dr2, dc2)
        return {"induced": True, "moved": moved, "ego_laws": len(self.ego_laws), "push_laws": len(self.push_laws)}

    def predict(
        self,
        state: Dict[int, Tuple[int, int]],
        action: str,
        *,
        rows: int,
        cols: int,
    ) -> Optional[Dict[int, Tuple[int, int]]]:
        """Predict next relational object state under the induced O(1) RSM laws."""
        if action not in self.ego_laws:
            return None
        ego_c, dr, dc = self.ego_laws[action]
        if ego_c not in state:
            return None
        er, ec = state[ego_c]
        nr, nc = er + dr, ec + dc
        if not (0 <= nr < rows and 0 <= nc < cols):
            return None
        nxt = dict(state)
        # Check collision with another object
        occupant = next((c for c, pos in state.items() if c != ego_c and pos == (nr, nc)), None)
        if occupant is not None:
            push_delta = self.push_laws.get((action, occupant))
            if push_delta is None:
                return None
            pr, pc = nr + push_delta[0], nc + push_delta[1]
            if not (0 <= pr < rows and 0 <= pc < cols) or any(pos == (pr, pc) for pos in state.values()):
                return None
            nxt[occupant] = (pr, pc)
        nxt[ego_c] = (nr, nc)
        return nxt

    def plan_to_target(
        self,
        start_grid: Sequence[Sequence[int]],
        target_positions: Dict[int, Tuple[int, int]],
        *,
        max_steps: int = 20,
    ) -> Optional[List[str]]:
        """BFS/A* plan over the induced symbolic relational model to reach target_positions."""
        rows, cols = len(start_grid), len(start_grid[0]) if start_grid else 0
        start_state = _extract_grid_objects(start_grid, self.bg)
        start_key = tuple(sorted(start_state.items()))
        q: deque[Tuple[Dict[int, Tuple[int, int]], List[str]]] = deque([(start_state, [])])
        visited = {start_key}
        while q:
            cur, path = q.popleft()
            if all(cur.get(c) == pos for c, pos in target_positions.items()):
                return path
            if len(path) >= max_steps:
                continue
            for act in sorted(self.ego_laws.keys()):
                nxt = self.predict(cur, act, rows=rows, cols=cols)
                if nxt is None:
                    continue
                k = tuple(sorted(nxt.items()))
                if k not in visited:
                    visited.add(k)
                    q.append((nxt, path + [act]))
        return None

    def observe_rgb(
        self,
        rgb_before: Sequence[Sequence[Tuple[int, int, int]]],
        action: str,
        rgb_after: Sequence[Sequence[Tuple[int, int, int]]],
        *,
        quant_step: int = 32,
    ) -> Dict[str, object]:
        """Quantize raw RGB pixel frames into canonical integer grids and induce relational laws."""
        palette: Dict[Tuple[int, int, int], int] = {}

        def _quantize(frame: Sequence[Sequence[Tuple[int, int, int]]]) -> List[List[int]]:
            # Dominant corner pixel is background (0)
            bg_q = (
                frame[0][0][0] // quant_step,
                frame[0][0][1] // quant_step,
                frame[0][0][2] // quant_step,
            )
            palette.setdefault(bg_q, 0)
            out: List[List[int]] = []
            for row in frame:
                r_out: List[int] = []
                for px in row:
                    q = (px[0] // quant_step, px[1] // quant_step, px[2] // quant_step)
                    if q not in palette:
                        palette[q] = len(palette)
                    r_out.append(palette[q])
                out.append(r_out)
            return out

        gb = _quantize(rgb_before)
        ga = _quantize(rgb_after)
        res = self.observe(gb, action, ga)
        res["palette_colors"] = len(palette)
        return res


def jit_compile_and_compress_repo(
    repo_dir: Path,
    *,
    max_files: int = 100,
    max_functions: int = 40,
    rounds: int = 3,
) -> Dict[str, object]:
    """One-shot JIT Repo Compilation + babble equational normalization + N-ary & MDL-gated E-Stitch."""
    from canonical.runtime.nary_estitch_v1 import compress_ast_nodes as _nary_compress
    from canonical.runtime.unified_zero_weight_core_v1 import (
        babble_canonicalize_ast,
        estitch_compress_hierarchical,
        python_ast_to_term,
    )

    dom = compile_repo_jit(Path(repo_dir), max_files=max_files)
    fn_nodes: List[ast.AST] = []
    terms = []
    for py in sorted(Path(repo_dir).rglob("*.py"))[:max_files]:
        if "__pycache__" in py.parts:
            continue
        try:
            tree = babble_canonicalize_ast(ast.parse(py.read_text(encoding="utf-8", errors="replace")))
        except SyntaxError:
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                fn_nodes.append(node)
                terms.append(python_ast_to_term(node))
                if len(terms) >= max_functions:
                    break
        if len(terms) >= max_functions:
            break

    comp = (
        estitch_compress_hierarchical(
            terms,
            rounds=rounds,
            max_macros_per_round=12,
            min_pattern_nodes=4,
            min_occurrences=2,
            mdl_gated=True,
        )
        if terms
        else {"raw_ast_depth_collapse_k": 1.0, "mdl_compression_ratio": 1.0, "total_macros": 0, "roundtrip_verified": True}
    )
    nary_rep = _nary_compress(fn_nodes, max_macros=16, min_pattern_nodes=3) if fn_nodes else None
    return {
        "domain_name": dom.domain_name,
        "compile_ms": round(dom.compile_ms, 2),
        "files_parsed": dom.files_parsed,
        "symbols_compiled": len(dom.symbols),
        "functions_compressed": len(terms),
        "raw_ast_depth_collapse_k": comp.get("raw_ast_depth_collapse_k", 1.0),
        "node_compression_ratio": comp.get("node_compression_ratio", 1.0),
        "mdl_compression_ratio": comp.get("mdl_compression_ratio", 1.0),
        "total_macros": comp.get("total_macros", 0),
        "nary_macros": len(nary_rep.macros) if nary_rep is not None else 0,
        "nary_node_ratio": nary_rep.node_compression_ratio if nary_rep is not None else 1.0,
        "roundtrip_verified": comp.get("roundtrip_verified", False),
        "c99_accelerated": dom.c99_accelerated,
        "weights": 0,
    }


# ---------------------------------------------------------------------------
# Iteration 7: First-Order Universal Quantifier AGM Belief Revision (MEME)
# ---------------------------------------------------------------------------


class JITFirstOrderAGMMemory:
    """Zero-weight First-Order AGM Belief Revision with universal quantifier propagation.

    Supports ground facts `(entity, rel, val)` and universal constraints:
      - `forall(group_rel=group_val) -> (rel=val)`
      - `none(group_rel=group_val)   -> NOT (rel=val)` (retracts all violating ground facts)
    """

    def __init__(self) -> None:
        self.facts: set[Tuple[str, str, str]] = set()
        self.universal_bans: List[Tuple[str, str, str, str]] = []  # (g_rel, g_val, t_rel, t_val)
        self.universal_entails: List[Tuple[str, str, str, str]] = []  # (g_rel, g_val, t_rel, t_val)
        self.retracted_log: List[Tuple[str, str, str]] = []

    def assert_fact(self, entity: str, rel: str, val: str) -> bool:
        e, r, v = entity.strip(), rel.strip().lower(), val.strip()
        # Check if banned by any active universal quantifier over this entity's groups
        entity_groups = {(gr, gv) for (ee, gr, gv) in self.facts if ee == e}
        for g_rel, g_val, t_rel, t_val in self.universal_bans:
            if (g_rel, g_val) in entity_groups and r == t_rel and v.lower() == t_val.lower():
                return False
        self.facts.add((e, r, v))
        # Propagate universal entailments when entity joins a group
        for g_rel, g_val, t_rel, t_val in self.universal_entails:
            if r == g_rel and v.lower() == g_val.lower():
                self.facts.add((e, t_rel, t_val))
        # Retract any existing facts if entity just joined a banned group
        for g_rel, g_val, t_rel, t_val in self.universal_bans:
            if r == g_rel and v.lower() == g_val.lower():
                to_drop = [f for f in self.facts if f[0] == e and f[1] == t_rel and f[2].lower() == t_val.lower()]
                for f in to_drop:
                    self.facts.discard(f)
                    self.retracted_log.append(f)
        return True

    def assert_universal_ban(self, group_rel: str, group_val: str, target_rel: str, target_val: str) -> int:
        """Retract `(e, target_rel, target_val)` for ALL entities `e` in `(group_rel, group_val)`."""
        gr, gv, tr, tv = group_rel.strip().lower(), group_val.strip(), target_rel.strip().lower(), target_val.strip()
        self.universal_bans.append((gr, gv, tr, tv))
        members = {e for (e, r, v) in self.facts if r == gr and v.lower() == gv.lower()}
        to_drop = [f for f in self.facts if f[0] in members and f[1] == tr and f[2].lower() == tv.lower()]
        for f in to_drop:
            self.facts.discard(f)
            self.retracted_log.append(f)
        return len(to_drop)

    def assert_universal_entailment(self, group_rel: str, group_val: str, target_rel: str, target_val: str) -> int:
        """Assert `(e, target_rel, target_val)` for ALL entities `e` in `(group_rel, group_val)`."""
        gr, gv, tr, tv = group_rel.strip().lower(), group_val.strip(), target_rel.strip().lower(), target_val.strip()
        self.universal_entails.append((gr, gv, tr, tv))
        members = {e for (e, r, v) in self.facts if r == gr and v.lower() == gv.lower()}
        added = 0
        for e in members:
            if (e, tr, tv) not in self.facts:
                self.facts.add((e, tr, tv))
                added += 1
        return added

    def query(self, entity: str, rel: str, val: Optional[str] = None) -> List[str]:
        r = rel.strip().lower()
        hits = [v for (e, rr, v) in self.facts if e == entity.strip() and rr == r]
        if val is not None:
            return [v for v in hits if v.lower() == val.strip().lower()]
        return sorted(hits)

    def ingest_english(self, sentence: str) -> Dict[str, object]:
        """Parse compositional ground & universal English statements into AGM updates."""
        s = sentence.strip().rstrip(".")
        m_none = re.match(r"^(?:nobody|no one)\s+(?:on|in)\s+the\s+([A-Za-z0-9_-]+)\s+team\s+([A-Za-z_]+)\s+(.+)$", s, re.I)
        if m_none:
            n = self.assert_universal_ban("team", m_none.group(1), m_none.group(2), m_none.group(3))
            return {"kind": "universal_ban", "retracted": n}
        m_all = re.match(r"^(?:everyone|everybody)\s+(?:on|in)\s+the\s+([A-Za-z0-9_-]+)\s+team\s+([A-Za-z_]+)\s+(.+)$", s, re.I)
        if m_all:
            n = self.assert_universal_entailment("team", m_all.group(1), m_all.group(2), m_all.group(3))
            return {"kind": "universal_entailment", "added": n}
        m_team = re.match(r"^([A-Za-z0-9_-]+)\s+is\s+(?:on|in)\s+the\s+([A-Za-z0-9_-]+)\s+team$", s, re.I)
        if m_team:
            ok = self.assert_fact(m_team.group(1), "team", m_team.group(2))
            return {"kind": "ground_fact", "accepted": ok}
        m_rel = re.match(r"^([A-Za-z0-9_-]+)\s+([A-Za-z_]+)\s+(.+)$", s, re.I)
        if m_rel:
            ok = self.assert_fact(m_rel.group(1), m_rel.group(2), m_rel.group(3))
            return {"kind": "ground_fact", "accepted": ok}
        return {"kind": "unparsed"}


def jit_wake_sleep_compound_repos(
    repo_dirs: Sequence[Union[str, Path]],
    *,
    max_functions_per_repo: int = 30,
    rounds: int = 3,
) -> Dict[str, object]:
    """Wake-sleep cross-repo raw-AST E-Stitch compounding across multiple unseen repos."""
    from canonical.runtime.unified_zero_weight_core_v1 import (
        estitch_compress_hierarchical,
        python_ast_to_term,
    )

    t0 = time.perf_counter()
    all_terms = []
    per_repo_counts: Dict[str, int] = {}
    for rd in repo_dirs:
        p = Path(rd)
        cnt = 0
        for py in sorted(p.rglob("*.py")):
            if "__pycache__" in py.parts:
                continue
            try:
                tree = ast.parse(py.read_text(encoding="utf-8", errors="replace"))
            except SyntaxError:
                continue
            for node in tree.body:
                if isinstance(node, ast.FunctionDef):
                    all_terms.append(python_ast_to_term(node))
                    cnt += 1
                    if cnt >= max_functions_per_repo:
                        break
            if cnt >= max_functions_per_repo:
                break
        per_repo_counts[p.name] = cnt

    comp = (
        estitch_compress_hierarchical(all_terms, rounds=rounds, max_macros_per_round=16, min_pattern_nodes=4, min_occurrences=2)
        if all_terms
        else {"raw_ast_depth_collapse_k": 1.0, "mdl_compression_ratio": 1.0, "total_macros": 0, "roundtrip_verified": True}
    )
    return {
        "repos": per_repo_counts,
        "total_functions": len(all_terms),
        "raw_ast_depth_collapse_k": comp.get("raw_ast_depth_collapse_k", 1.0),
        "mdl_compression_ratio": comp.get("mdl_compression_ratio", 1.0),
        "total_macros": comp.get("total_macros", 0),
        "roundtrip_verified": comp.get("roundtrip_verified", False),
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        "weights": 0,
    }


# ---------------------------------------------------------------------------
# Iteration 8: Compositional ObsEquiv Bottom-Up Synthesizer & CoW Verifier
# ---------------------------------------------------------------------------


def jit_synthesize_from_examples(
    examples: Sequence[Tuple[Any, Any]],
    *,
    max_depth: int = 2,
) -> Dict[str, object]:
    """Zero-weight Observational-Equivalence bottom-up synthesizer (COGS ObsEGraph).

    Deduplicates candidate expressions by their observational signature across
    all input examples, expanding compositionally over general algebraic primitives
    with zero task-specific templates.
    """
    t0 = time.perf_counter()
    if not examples:
        return {"solved": False, "expr": None, "obs_classes": 0, "elapsed_ms": 0.0, "weights": 0}

    inputs = [ex[0] for ex in examples]
    obs_bank: Dict[Any, Tuple[str, Any]] = {}

    def _sig(fn: Any) -> Optional[Tuple[Any, ...]]:
        out = []
        for x in inputs:
            try:
                v = fn(x)
                if isinstance(v, list):
                    out.append(("__list__", tuple(v)))
                elif isinstance(v, dict):
                    out.append(("__dict__", tuple(sorted(v.items()))))
                elif isinstance(v, set):
                    out.append(("__set__", tuple(sorted(v))))
                else:
                    hash(v)
                    out.append(v)
            except Exception:
                return None
        return tuple(out)

    def _check_target(fn: Any) -> bool:
        try:
            return all(fn(x) == y for x, y in examples)
        except Exception:
            return False

    seeds: List[Tuple[str, Any]] = [
        ("x", lambda x: x),
        ("0", lambda x: 0),
        ("1", lambda x: 1),
        ("2", lambda x: 2),
    ]
    for name, fn in seeds:
        if _check_target(fn):
            return {"solved": True, "expr": name, "obs_classes": len(obs_bank) + 1, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
        s = _sig(fn)
        if s is not None and s not in obs_bank:
            obs_bank[s] = (name, fn)

    unary_ops: List[Tuple[str, Any]] = [
        ("abs({})", lambda f: (lambda x: abs(f(x)))),
        ("-({})", lambda f: (lambda x: -f(x))),
        ("len({})", lambda f: (lambda x: len(f(x)))),
        ("sum({})", lambda f: (lambda x: sum(f(x)))),
        ("min({})", lambda f: (lambda x: min(f(x)))),
        ("max({})", lambda f: (lambda x: max(f(x)))),
        ("sorted({})", lambda f: (lambda x: sorted(f(x)))),
        ("list(reversed({}))", lambda f: (lambda x: list(reversed(f(x))))),
        ("list(set({}))", lambda f: (lambda x: list(set(f(x))))),
        ("({}).strip()", lambda f: (lambda x: f(x).strip())),
        ("({}).lower()", lambda f: (lambda x: f(x).lower())),
        ("({}).upper()", lambda f: (lambda x: f(x).upper())),
        ("({}).split()", lambda f: (lambda x: f(x).split())),
        ("({})[::-1]", lambda f: (lambda x: f(x)[::-1])),
    ]
    binary_ops: List[Tuple[str, Any]] = [
        ("({} + {})", lambda f1, f2: (lambda x: f1(x) + f2(x))),
        ("({} - {})", lambda f1, f2: (lambda x: f1(x) - f2(x))),
        ("({} * {})", lambda f1, f2: (lambda x: f1(x) * f2(x))),
        ("({} // {})", lambda f1, f2: (lambda x: f1(x) // f2(x))),
        ("({} % {})", lambda f1, f2: (lambda x: f1(x) % f2(x))),
    ]

    for _depth in range(1, max_depth + 1):
        snapshot = list(obs_bank.values())
        for expr, fn in snapshot:
            for tmpl, op in unary_ops:
                cand_fn = op(fn)
                cand_expr = tmpl.format(expr)
                if _check_target(cand_fn):
                    return {"solved": True, "expr": cand_expr, "obs_classes": len(obs_bank), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
                s = _sig(cand_fn)
                if s is not None and s not in obs_bank and len(obs_bank) < 400:
                    obs_bank[s] = (cand_expr, cand_fn)
        bin_pool = snapshot[:18]
        for e1, f1 in bin_pool:
            for e2, f2 in bin_pool:
                for tmpl, op in binary_ops:
                    cand_fn = op(f1, f2)
                    cand_expr = tmpl.format(e1, e2)
                    if _check_target(cand_fn):
                        return {"solved": True, "expr": cand_expr, "obs_classes": len(obs_bank), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}
                    s = _sig(cand_fn)
                    if s is not None and s not in obs_bank and len(obs_bank) < 400:
                        obs_bank[s] = (cand_expr, cand_fn)

    return {"solved": False, "expr": None, "obs_classes": len(obs_bank), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3), "weights": 0}


def jit_verify_candidates_cow(
    candidates: Sequence[Any],
    verifier_fn: Any,
) -> Dict[str, object]:
    """Verify candidate solutions in isolated POSIX `os.fork()` Copy-on-Write children."""
    import os

    t0 = time.perf_counter()
    passing: List[int] = []
    use_fork = hasattr(os, "fork") and len(candidates) <= 32
    for idx, cand in enumerate(candidates):
        if use_fork:
            pid = os.fork()
            if pid == 0:
                try:
                    ok = bool(verifier_fn(cand))
                except Exception:
                    ok = False
                os._exit(0 if ok else 1)
            _, status = os.waitpid(pid, 0)
            if os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0:
                passing.append(idx)
        else:
            try:
                if bool(verifier_fn(cand)):
                    passing.append(idx)
            except Exception:
                pass
    return {
        "total": len(candidates),
        "passing_indices": passing,
        "cow_forked": use_fork,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 3),
        "weights": 0,
    }


# ---------------------------------------------------------------------------
# Iteration 9 (P5): Embedding-Free Datalog+PageIndex KB, Exact CSP/Linear
#                 Reasoner, and EvoLib IG/Future-IG Skill Consolidator
# ---------------------------------------------------------------------------


class DatalogProvenanceKB:
    """Embedding-free structural PageIndex + semi-naive Datalog engine with provenance (`0` weights)."""

    def __init__(self) -> None:
        self.facts: set[Tuple[str, ...]] = set()
        self.rules: List[Tuple[Tuple[str, ...], List[Tuple[str, ...]]]] = []
        self.provenance: Dict[Tuple[str, ...], Tuple[str, Tuple[Tuple[str, ...], ...]]] = {}
        self.pages: Dict[str, List[Tuple[str, str]]] = {}  # doc_id -> [(section_path, text)]
        self.viking_l0: Dict[str, str] = {}  # doc_id -> <=256 char abstract
        self.viking_l1: Dict[str, str] = {}  # doc_id -> <=4000 char structured overview
        self.doc_uris: Dict[str, str] = {}  # doc_id -> viking:// directory URI (TrieHI)
        self._retrieval_traces: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}  # VikingRAG trace cache
        self.universal_bans: List[Tuple[str, str, str, str]] = []  # (g_rel, g_val, t_rel, t_val_or_star)
        self.retracted_facts: List[Tuple[str, ...]] = []
        self._chunk_entities: Dict[Tuple[str, int], set[str]] = {}
        self._entity_chunks: Dict[str, set[Tuple[str, int]]] = {}
        self._chunks: Dict[Tuple[str, int], Tuple[str, str]] = {}
        # DeepSeek Engram O(1) 4-head deterministic N-gram hash conditional memory + EverMemOS MemScenes
        self.engram_tables: Tuple[Dict[int, set[str]], Dict[int, set[str]], Dict[int, set[str]], Dict[int, set[str]]] = ({}, {}, {}, {})
        self.memscenes: Dict[str, Dict[str, Any]] = {}

    _FUNCTIONAL_ATTRS = frozenset({
        "version", "price", "port", "status", "count", "value", "owner", "role", "state", "team", "in_team",
    })

    def add_fact(self, rel: str, *args: str) -> bool:
        tup = (str(rel), *(str(a) for a in args))
        # Enforce active AGM universal bans before asserting
        ent = tup[1] if len(tup) >= 2 else ""
        for g_rel, g_val, t_rel, t_val in self.universal_bans:
            if tup[0] == t_rel and ent and self._in_group(ent, g_rel, g_val):
                if t_val == "*" or (len(tup) >= 3 and tup[2].lower() == t_val.lower()):
                    return False
        # IronEngine-style contradiction invalidation on functional 2-arg attributes `(rel, entity, val)`
        if len(tup) == 3 and tup[0].lower() in self._FUNCTIONAL_ATTRS:
            stale = [f for f in list(self.facts) if len(f) == 3 and f[0] == tup[0] and f[1] == tup[1] and f[2] != tup[2]]
            for sf in stale:
                self.facts.discard(sf)
                self.retracted_facts.append(sf)
        if tup in self.facts:
            return False
        self.facts.add(tup)
        self.provenance.setdefault(tup, ("base", ()))
        return True

    def _in_group(self, entity: str, g_rel: str, g_val: str) -> bool:
        gv = g_val.lower()
        for f in self.facts:
            if len(f) >= 3 and f[1] == entity and f[2].lower() == gv and (
                f[0].lower() == g_rel.lower() or f[0].lower() == f"in_{g_rel.lower()}"
            ):
                return True
        return False

    def apply_universal_english_update(self, sentence: str) -> Dict[str, Any]:
        """First-Order AGM universal quantifier revision over Datalog facts (e.g. 'Nobody on the berlin team has_badge anymore')."""
        s = str(sentence or "").strip().rstrip(".!?")
        m_none = re.match(
            r"^(?:nobody|no\s+one)\s+(?:on|in)\s+(?:the\s+)?([A-Za-z0-9_-]+)\s+(team|group|dept|department)\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(?:anymore|any\s+longer|now))?$",
            s,
            re.I,
        )
        if m_none:
            g_val, g_rel, t_rel = m_none.group(1), m_none.group(2).lower(), m_none.group(3)
            self.universal_bans.append((g_rel, g_val, t_rel, "*"))
            members = {f[1] for f in self.facts if len(f) >= 3 and f[2].lower() == g_val.lower() and (f[0].lower() == g_rel or f[0].lower() == f"in_{g_rel}")}
            dropped = [f for f in list(self.facts) if f[0] == t_rel and len(f) >= 2 and f[1] in members]
            for f in dropped:
                self.facts.discard(f)
                self.retracted_facts.append(f)
            return {"kind": "universal_ban", "group": (g_rel, g_val), "target_rel": t_rel, "retracted": len(dropped)}
        m_none_val = re.match(
            r"^(?:nobody|no\s+one)\s+(?:on|in)\s+(?:the\s+)?([A-Za-z0-9_-]+)\s+(team|group)\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z0-9_-]+)(?:\s+anymore)?$",
            s,
            re.I,
        )
        if m_none_val:
            g_val, g_rel, t_rel, t_val = m_none_val.group(1), m_none_val.group(2).lower(), m_none_val.group(3), m_none_val.group(4)
            self.universal_bans.append((g_rel, g_val, t_rel, t_val))
            members = {f[1] for f in self.facts if len(f) >= 3 and f[2].lower() == g_val.lower() and (f[0].lower() == g_rel or f[0].lower() == f"in_{g_rel}")}
            dropped = [f for f in list(self.facts) if f[0] == t_rel and len(f) >= 3 and f[1] in members and f[2].lower() == t_val.lower()]
            for f in dropped:
                self.facts.discard(f)
                self.retracted_facts.append(f)
            return {"kind": "universal_ban", "group": (g_rel, g_val), "target_rel": t_rel, "retracted": len(dropped)}
        m_all = re.match(
            r"^(?:everyone|everybody)\s+(?:on|in)\s+(?:the\s+)?([A-Za-z0-9_-]+)\s+(team|group|dept|department)\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(?:now))?$",
            s,
            re.I,
        )
        if m_all:
            g_val, g_rel, t_rel = m_all.group(1), m_all.group(2).lower(), m_all.group(3)
            members = {f[1] for f in self.facts if len(f) >= 3 and f[2].lower() == g_val.lower() and (f[0].lower() == g_rel or f[0].lower() == f"in_{g_rel}")}
            added = sum(1 for m in sorted(members) if self.add_fact(t_rel, m))
            return {"kind": "universal_entailment", "group": (g_rel, g_val), "target_rel": t_rel, "added": added}
        return {"kind": "none", "retracted": 0, "added": 0}

    def add_rule(self, head: Tuple[str, ...], body: Sequence[Tuple[str, ...]]) -> None:
        self.rules.append((tuple(head), [tuple(b) for b in body]))

    def index_document_tree(self, doc_id: str, markdown_or_text: str, *, directory_uri: Optional[str] = None) -> int:
        """Structural PageIndex + OpenViking TrieHI URI mapping (zero embeddings)."""
        uri = str(directory_uri or f"viking://resources/{doc_id}")
        self.doc_uris[str(doc_id)] = uri
        self._retrieval_traces.clear()  # invalidate trace cache on KB update
        sections: List[Tuple[str, str]] = []
        cur_path = ["root"]
        buf: List[str] = []
        for raw_ln in str(markdown_or_text).splitlines():
            s = raw_ln.strip()
            if s.startswith("#"):
                if buf:
                    sections.append((" > ".join(cur_path), "\n".join(buf)))
                    buf = []
                lvl = len(s) - len(s.lstrip("#"))
                title = s[lvl:].strip() or "section"
                cur_path = cur_path[: max(1, lvl)]
                while len(cur_path) < lvl:
                    cur_path.append("section")
                if lvl == 1:
                    cur_path = [title]
                else:
                    cur_path[lvl - 1] = title
            elif s:
                buf.append(s)
        if buf:
            sections.append((" > ".join(cur_path), "\n".join(buf)))
        self.pages[str(doc_id)] = sections
        for idx, (sp, body) in enumerate(sections):
            self.add_fact("page_section", str(doc_id), f"sec_{idx}", sp)
        # OpenViking L0/L1 tiered context summaries (zero embeddings)
        flat = " ".join(body.strip() for _, body in sections if body.strip())
        self.viking_l0[str(doc_id)] = flat[:256]
        l1_parts = [f"[{sp}] {body[:320]}" for sp, body in sections[:12]]
        self.viking_l1[str(doc_id)] = "\n".join(l1_parts)[:4000]
        # MiniRAG heterogeneous chunk-entity graph indexing (zero vector store)
        for idx, (sp, body) in enumerate(sections):
            ck = (str(doc_id), idx)
            self._chunks[ck] = (sp, body)
            ents = {
                t.lower()
                for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", f"{sp} {body}")
                if t.lower() not in {"the", "and", "for", "with", "that", "this", "from", "into"}
            }
            self._chunk_entities[ck] = ents
            for e in ents:
                self._entity_chunks.setdefault(e, set()).add(ck)
            self._index_engram_text(str(doc_id), f"{sp} {body}")
            # Panini (ICML 2026) write-time GSW entity-property-value triple indexing
            for _sent_gsw in re.split(r"\.(?=\s+[A-Z])|[;\n]+", body):
                _sent_gsw = _sent_gsw.strip().rstrip(".")
                for _m_gsw in re.finditer(r"([A-Za-z][A-Za-z0-9_ -]{1,36}?)\s+(?:has|=|is|equals)\s+([^\n;]{1,80})", _sent_gsw):
                    _subj_g = _m_gsw.group(1).strip().lower()
                    _val_g = _m_gsw.group(2).strip().rstrip(".")
                    if _subj_g not in {"this", "that", "there", "which", "where", "when", "it", "the"} and _val_g:
                        self.add_fact("gsw_qa", _subj_g, str(doc_id), _val_g)
        return len(sections)

    @staticmethod
    def _engram_hashes(tokens: Sequence[str]) -> List[Tuple[int, int]]:
        """DeepSeek Engram (arXiv:2601.07372) deterministic 4-head bigram/trigram hashes for O(1) lookup."""
        out: List[Tuple[int, int]] = []
        n = len(tokens)
        primes = (1315423911, 2654435761, 2246822519, 3266489917)
        for i in range(n):
            for span in (2, 3):
                if i + span <= n:
                    gram = " ".join(tokens[i : i + span])
                    base = hash(gram)
                    for h_idx, pm in enumerate(primes):
                        out.append((h_idx, (base ^ (pm * (h_idx + 1))) & 0xFFFFFFFF))
        return out

    def _index_engram_text(self, doc_id: str, text: str) -> None:
        toks = [t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) >= 2]
        if len(toks) < 2:
            return
        for h_idx, h_val in self._engram_hashes(toks[:240]):
            self.engram_tables[h_idx].setdefault(h_val, set()).add(doc_id)

    def retrieve_engram_o1(self, query: str, *, top_k: int = 4, scope_prefix: Optional[str] = None) -> List[Tuple[str, float]]:
        """O(1) multi-head N-gram hash lookup across arbitrarily many documents (zero weights)."""
        toks = [t for t in re.findall(r"[a-z0-9_]+", query.lower()) if len(t) >= 2]
        if len(toks) < 2:
            return []
        scope = str(scope_prefix or "")
        doc_votes: Dict[str, int] = {}
        for h_idx, h_val in self._engram_hashes(toks):
            for doc_id in self.engram_tables[h_idx].get(h_val, ()):
                if scope:
                    uri = self.doc_uris.get(doc_id, f"viking://resources/{doc_id}")
                    if not (uri.startswith(scope) or doc_id.startswith(scope)):
                        continue
                doc_votes[doc_id] = doc_votes.get(doc_id, 0) + 1
        ranked = sorted(doc_votes.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
        denom = float(max(1, len(toks) * 4))
        return [(d, round(v / denom, 4)) for d, v in ranked]

    def consolidate_memscene(self, cell_text: str, *, facts: Sequence[str] = (), scope: str = "general") -> Dict[str, Any]:
        """EverMemOS (arXiv:2601.02163) incremental MemCell -> MemScene semantic consolidation."""
        toks = {t for t in re.findall(r"[a-z0-9_]{3,}", cell_text.lower()) if t not in {"the", "and", "for", "with", "that", "this", "from", "into"}}
        best_sid, best_ov = None, 0
        for sid, sc in self.memscenes.items():
            if sc.get("scope") != scope:
                continue
            ov = len(toks & sc.get("tokens", set()))
            if ov >= 2 and ov > best_ov:
                best_sid, best_ov = sid, ov
        if best_sid is None:
            best_sid = f"{scope}_{len(self.memscenes)}"
            self.memscenes[best_sid] = {"scope": scope, "tokens": set(toks), "cells": [], "facts": []}
        scene = self.memscenes[best_sid]
        scene["tokens"].update(toks)
        scene["cells"].append(str(cell_text))
        for f in facts:
            if str(f) not in scene["facts"]:
                scene["facts"].append(str(f))
        scene_doc = f"# MemScene {best_sid}\n" + "\n".join(scene["cells"][-16:])
        if scene["facts"]:
            scene_doc += "\n## Consolidated Facts\n" + "\n".join(scene["facts"][-16:])
        self.index_document_tree(f"memscene:{best_sid}", scene_doc, directory_uri=f"viking://scenes/{scope}/{best_sid}")
        return {"scene_id": best_sid, "cell_count": len(scene["cells"]), "merged": best_ov >= 2, "weights": 0}

    def retrieve_minirag(self, query: str, *, top_k: int = 4) -> List[Dict[str, Any]]:
        """MiniRAG-style 2-hop heterogeneous entity-chunk graph retrieval (zero embeddings)."""
        q_ents = [
            t.lower()
            for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", query)
            if t.lower() not in {"the", "and", "for", "with", "that", "this", "what", "which"}
        ]
        if not q_ents:
            return []
        chunk_scores: Dict[Tuple[str, int], float] = {}
        # 1-hop: query entity -> chunks
        for qe in q_ents:
            for ck in self._entity_chunks.get(qe, ()):
                chunk_scores[ck] = chunk_scores.get(ck, 0.0) + 1.0
        # 2-hop topology expansion via shared entities across top seed chunks
        seed_chunks = sorted(chunk_scores.items(), key=lambda kv: -kv[1])[:3]
        for sck, base_sc in seed_chunks:
            for shared_e in list(self._chunk_entities.get(sck, ()))[:12]:
                for nb_ck in self._entity_chunks.get(shared_e, ()):
                    if nb_ck != sck:
                        chunk_scores[nb_ck] = chunk_scores.get(nb_ck, 0.0) + 0.15 * base_sc
        ranked = sorted(chunk_scores.items(), key=lambda kv: -kv[1])[:top_k]
        out: List[Dict[str, Any]] = []
        for ck, sc in ranked:
            sp, body = self._chunks[ck]
            out.append({
                "doc_id": ck[0],
                "section_path": sp,
                "score": round(sc / max(1, len(q_ents)), 4),
                "snippet": body[:320],
                "retrieval": "minirag_heterogeneous_graph",
            })
        return out

    def retrieve_hipporag_ppr(self, query: str, *, top_k: int = 4, damping: float = 0.85, iters: int = 4) -> List[Dict[str, Any]]:
        """HippoRAG 2-style Personalized PageRank over bipartite entity-chunk graph (zero weights)."""
        q_ents = [
            t.lower()
            for t in re.findall(r"[A-Za-z0-9_][A-Za-z0-9_-]{1,}", query)
            if t.lower() not in {"the", "and", "for", "with", "that", "this", "what", "which", "are", "was", "from", "into"}
        ]
        if not q_ents or not self._chunks:
            return []
        seed_e = [e for e in q_ents if e in self._entity_chunks]
        if not seed_e:
            return []
        p_ent: Dict[str, float] = {e: 1.0 / len(seed_e) for e in seed_e}
        base_ent = dict(p_ent)
        p_chk: Dict[Tuple[str, int], float] = {}
        for _ in range(max(1, iters)):
            nxt_chk: Dict[Tuple[str, int], float] = {}
            for e, pe in p_ent.items():
                c_list = self._entity_chunks.get(e) or ()
                if not c_list:
                    continue
                share = damping * pe / len(c_list)
                for ck in c_list:
                    nxt_chk[ck] = nxt_chk.get(ck, 0.0) + share
            nxt_ent: Dict[str, float] = {e: (1.0 - damping) * w for e, w in base_ent.items()}
            for ck, pc in nxt_chk.items():
                e_list = self._chunk_entities.get(ck) or ()
                if not e_list:
                    continue
                share = damping * pc / len(e_list)
                for e in e_list:
                    nxt_ent[e] = nxt_ent.get(e, 0.0) + share
            p_chk = nxt_chk
            p_ent = nxt_ent
        ranked = sorted(p_chk.items(), key=lambda kv: -kv[1])[:top_k]
        out: List[Dict[str, Any]] = []
        for ck, sc in ranked:
            sp, body = self._chunks[ck]
            out.append({
                "doc_id": ck[0],
                "section_path": sp,
                "score": round(sc, 6),
                "snippet": body[:1200],
                "retrieval": "hipporag2_ppr",
            })
        return out

    def retrieve_viking_l0_l1_l2(self, query: str, *, top_k: int = 4, scope_prefix: Optional[str] = None) -> List[Dict[str, Any]]:
        """Hierarchical L0 -> L1 -> L2 + TrieHI directory scoping + VikingRAG retrieval-trace reuse."""
        _VIKING_STOP = {"what", "is", "are", "was", "were", "the", "and", "or", "for", "with", "from", "into", "to", "in", "of", "on", "at", "an", "as", "by", "its", "it", "this", "that", "how", "many", "which"}
        q_toks = {t for t in re.findall(r"[A-Za-z0-9_]+", query.lower()) if len(t) >= 2 and t not in _VIKING_STOP}
        if not q_toks:
            q_toks = {t for t in re.findall(r"[A-Za-z0-9_]+", query.lower()) if len(t) >= 2}
        if not q_toks:
            return []
        scope = str(scope_prefix or "")
        trace_key = (" ".join(sorted(q_toks)), scope)
        cached_trace = self._retrieval_traces.get(trace_key)
        if cached_trace is not None:
            return [dict(row, trace_reused=True) for row in cached_trace[:top_k]]
        engram_boost = dict(self.retrieve_engram_o1(query, top_k=max(6, top_k * 2), scope_prefix=scope_prefix))
        doc_scores: List[Tuple[float, str]] = []
        for doc_id in self.pages:
            if scope:
                uri = self.doc_uris.get(doc_id, f"viking://resources/{doc_id}")
                if not (uri.startswith(scope) or doc_id.startswith(scope)):
                    continue
            l0_toks = set(re.findall(r"[A-Za-z0-9_]+", self.viking_l0.get(doc_id, "").lower()))
            l1_toks = set(re.findall(r"[A-Za-z0-9_]+", self.viking_l1.get(doc_id, "").lower()))
            sc = 2.0 * len(q_toks & l0_toks) + 1.2 * len(q_toks & l1_toks) + 1.5 * engram_boost.get(doc_id, 0.0)
            if sc > 0:
                doc_scores.append((sc / len(q_toks), doc_id))
        doc_scores.sort(key=lambda x: -x[0])
        hits: List[Dict[str, Any]] = []
        for d_sc, doc_id in doc_scores[: max(2, top_k)]:
            for sp, body in self.pages.get(doc_id, ()):
                b_toks = set(re.findall(r"[A-Za-z0-9_]+", (sp + " " + body).lower()))
                s_sc = (2.0 * len(q_toks & set(re.findall(r"[A-Za-z0-9_]+", sp.lower()))) + len(q_toks & b_toks)) / len(q_toks)
                if s_sc > 0:
                    hits.append({
                        "doc_id": doc_id,
                        "directory_uri": self.doc_uris.get(doc_id, f"viking://resources/{doc_id}"),
                        "section_path": sp,
                        "l0_abstract": self.viking_l0.get(doc_id, ""),
                        "score": round(0.5 * d_sc + s_sc, 4),
                        "snippet": body[:1200],
                    })
        hits.sort(key=lambda r: -r["score"])
        res = hits[:top_k]
        if res and len(self._retrieval_traces) < 1024:
            self._retrieval_traces[trace_key] = [dict(r) for r in res]
        return res

    def index_ast_graph(self, files: Mapping[str, str]) -> Dict[str, Any]:
        """Graphify-style deterministic Python AST -> Datalog Knowledge Graph with EXTRACTED/INFERRED provenance."""
        deg: Dict[str, int] = {}
        edges = 0
        extracted_edges = 0
        inferred_edges = 0
        def_files: Dict[str, List[str]] = {}
        for fpath, src in files.items():
            mod = str(fpath)
            try:
                tree = ast.parse(str(src))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for al in node.names:
                        self.add_fact("imports", mod, al.name)
                        self.add_fact("graph_edge", mod, "imports", al.name, "EXTRACTED")
                        deg[mod] = deg.get(mod, 0) + 1
                        edges += 1
                        extracted_edges += 1
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.add_fact("imports", mod, node.module)
                    self.add_fact("graph_edge", mod, "imports", node.module, "EXTRACTED")
                    deg[mod] = deg.get(mod, 0) + 1
                    edges += 1
                    extracted_edges += 1
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    qfn = f"{mod}:{node.name}"
                    self.add_fact("defines", mod, node.name)
                    def_files.setdefault(node.name, []).append(mod)
                    deg[qfn] = deg.get(qfn, 0) + 1
                    for sub in ast.walk(node):
                        if isinstance(sub, ast.Call):
                            callee = sub.func.id if isinstance(sub.func, ast.Name) else (sub.func.attr if isinstance(sub.func, ast.Attribute) else None)
                            if callee:
                                self.add_fact("calls", qfn, callee)
                                tag = "EXTRACTED" if isinstance(sub.func, ast.Name) else "INFERRED"
                                self.add_fact("graph_edge", qfn, "calls", callee, tag)
                                deg[qfn] = deg.get(qfn, 0) + 1
                                deg[callee] = deg.get(callee, 0) + 1
                                edges += 1
                                if tag == "EXTRACTED":
                                    extracted_edges += 1
                                else:
                                    inferred_edges += 1
                elif isinstance(node, ast.ClassDef):
                    self.add_fact("defines", mod, node.name)
                    def_files.setdefault(node.name, []).append(mod)
                    for b in node.bases:
                        if isinstance(b, ast.Name):
                            self.add_fact("inherits", node.name, b.id)
                            self.add_fact("graph_edge", node.name, "inherits", b.id, "EXTRACTED")
                            deg[b.id] = deg.get(b.id, 0) + 1
                            edges += 1
                            extracted_edges += 1
        god_nodes = [k for k, _ in sorted(deg.items(), key=lambda kv: -kv[1])[:8]]
        return {
            "files_indexed": len(files),
            "edges": edges,
            "extracted_edges": extracted_edges,
            "inferred_edges": inferred_edges,
            "god_nodes": god_nodes,
        }

    def slice_neighbor_tests(self, target_symbols_or_files: Sequence[str], repo_files: Mapping[str, str]) -> List[str]:
        """Return impacted test files from `repo_files` referencing any modified file/symbol."""
        if not repo_files:
            return []
        self.index_ast_graph(repo_files)
        t_toks = {str(s).rsplit("/", 1)[-1].removesuffix(".py").lower() for s in target_symbols_or_files if s}
        impacted: List[str] = []
        for fpath, src in sorted(repo_files.items()):
            fn_l = str(fpath).lower()
            if "test" not in fn_l:
                continue
            low_src = str(src).lower()
            if any(tok and tok in low_src for tok in t_toks):
                impacted.append(str(fpath))
        return impacted

    def compile_cli_manual_kb(self, command: str, help_text: str) -> Dict[str, Any]:
        """ZCode-style deterministic CLI manual -> permission & capability KB compiler."""
        cmd = str(command or "").strip()
        dom = compile_cli_help_jit(cmd, help_text)
        self.index_document_tree(f"cli_manual:{cmd}", f"# {cmd}\n{help_text}")
        destructive_verbs = ("delete", "remove", "drop", "purge", "force", "reset", "kill", "overwrite", "destroy")
        flags_added = 0
        for opt in dom.cli_options:
            perm = "DESTRUCTIVE" if any(v in opt.description.lower() for v in destructive_verbs) else "READ_OR_SAFE"
            for fl in opt.flags:
                self.add_fact("cli_flag", cmd, fl, "ARG" if opt.takes_value else "BOOL", perm)
                flags_added += 1
        return {"command": cmd, "flags_compiled": flags_added, "compile_ms": round(dom.compile_ms, 3), "weights": 0}

    def retrieve_sections(self, query: str, *, top_k: int = 4) -> List[Dict[str, Any]]:
        q_toks = {t for t in re.findall(r"[A-Za-z0-9_]+", query.lower()) if len(t) >= 2}
        if not q_toks:
            return []
        scored: List[Tuple[float, str, str, str]] = []
        for doc_id, secs in self.pages.items():
            for sp, body in secs:
                sp_toks = set(re.findall(r"[A-Za-z0-9_]+", sp.lower()))
                b_toks = set(re.findall(r"[A-Za-z0-9_]+", body.lower()))
                ov = 2.0 * len(q_toks & sp_toks) + len(q_toks & b_toks)
                if ov > 0:
                    scored.append((ov / max(1.0, len(q_toks)), doc_id, sp, body))
        scored.sort(key=lambda x: -x[0])
        return [
            {"doc_id": d, "section_path": sp, "score": round(sc, 4), "snippet": body[:320]}
            for sc, d, sp, body in scored[:top_k]
        ]

    @staticmethod
    def _is_var(tok: str) -> bool:
        return tok.startswith("?") or (len(tok) >= 1 and tok[0].isupper() and tok.isidentifier())

    def saturate(self, *, max_rounds: int = 16) -> int:
        """Semi-naive bottom-up Datalog evaluation with provenance tracking."""
        total_added = 0
        delta: set[Tuple[str, ...]] = set(self.facts)
        for _ in range(max_rounds):
            if not delta:
                break
            next_delta: set[Tuple[str, ...]] = set()
            by_rel: Dict[str, List[Tuple[str, ...]]] = {}
            for f in self.facts:
                by_rel.setdefault(f[0], []).append(f)

            for head, body in self.rules:
                if not body:
                    continue

                def _match_body(bi: int, env: Dict[str, str], used: List[Tuple[str, ...]]) -> None:
                    nonlocal total_added
                    if bi == len(body):
                        inst = tuple(env.get(t, t) if self._is_var(t) else t for t in head)
                        if inst not in self.facts and inst not in next_delta:
                            next_delta.add(inst)
                            self.provenance[inst] = ("rule", tuple(used))
                        return
                    atom = body[bi]
                    rel = atom[0]
                    for cand in by_rel.get(rel, ()):
                        if len(cand) != len(atom):
                            continue
                        nenv = dict(env)
                        ok = True
                        for pat_t, val_t in zip(atom[1:], cand[1:]):
                            if self._is_var(pat_t):
                                prev = nenv.get(pat_t)
                                if prev is None:
                                    nenv[pat_t] = val_t
                                elif prev != val_t:
                                    ok = False
                                    break
                            elif pat_t != val_t:
                                ok = False
                                break
                        if ok:
                            _match_body(bi + 1, nenv, used + [cand])

                _match_body(0, {}, [])

            if not next_delta:
                break
            self.facts.update(next_delta)
            total_added += len(next_delta)
            delta = next_delta
        return total_added

    def query(self, rel: str, *pattern: Optional[str]) -> List[Tuple[Tuple[str, ...], Dict[str, Any]]]:
        out: List[Tuple[Tuple[str, ...], Dict[str, Any]]] = []
        for f in sorted(self.facts):
            if f[0] != rel:
                continue
            if pattern and len(f) - 1 != len(pattern):
                continue
            if all(p is None or self._is_var(p) or f[i + 1] == p for i, p in enumerate(pattern)):
                kind, parents = self.provenance.get(f, ("base", ()))
                out.append((f, {"kind": kind, "derived_from": list(parents)}))
        return out


class ExactConstraintReasoner:
    """Zero-weight exact rational linear + bounded integer/Boolean CSP solver."""

    @staticmethod
    def solve_linear_system(
        equations: Sequence[Tuple[Mapping[str, Union[int, float]], Union[int, float]]],
    ) -> Dict[str, Any]:
        """Exact Gaussian elimination over Q (`fractions.Fraction`)."""
        from fractions import Fraction

        vars_list = sorted({str(v) for lhs, _ in equations for v in lhs.keys()})
        n = len(vars_list)
        if n == 0 or len(equations) < n:
            return {"solved": False, "reason": "underdetermined_or_empty", "weights": 0}
        v_idx = {v: i for i, v in enumerate(vars_list)}
        mat: List[List[Fraction]] = []
        for lhs, rhs in equations:
            row = [Fraction(0)] * (n + 1)
            for k, coeff in lhs.items():
                row[v_idx[str(k)]] = Fraction(str(coeff))
            row[n] = Fraction(str(rhs))
            mat.append(row)

        r = 0
        pivots: List[int] = []
        for c in range(n):
            piv = next((rr for rr in range(r, len(mat)) if mat[rr][c] != 0), None)
            if piv is None:
                continue
            mat[r], mat[piv] = mat[piv], mat[r]
            pv = mat[r][c]
            mat[r] = [x / pv for x in mat[r]]
            for rr in range(len(mat)):
                if rr != r and mat[rr][c] != 0:
                    f = mat[rr][c]
                    mat[rr] = [mat[rr][j] - f * mat[r][j] for j in range(n + 1)]
            pivots.append(c)
            r += 1
        for rr in range(r, len(mat)):
            if mat[rr][n] != 0:
                return {"solved": False, "reason": "inconsistent", "weights": 0}
        if len(pivots) < n:
            return {"solved": False, "reason": "singular_underdetermined", "weights": 0}
        sol: Dict[str, Any] = {}
        for i, v in enumerate(vars_list):
            val = mat[i][n]
            sol[v] = int(val) if val.denominator == 1 else float(val)
        return {"solved": True, "solution": sol, "exact": {v: str(mat[i][n]) for i, v in enumerate(vars_list)}, "weights": 0}

    @staticmethod
    def solve_finite_csp(
        domains: Mapping[str, Sequence[Any]],
        predicates: Sequence[Tuple[Sequence[str], Any]],
    ) -> Dict[str, Any]:
        """Backtracking finite-domain CSP with eager partial-constraint checking."""
        vars_ord = sorted(domains.keys(), key=lambda k: len(domains[k]))
        assign: Dict[str, Any] = {}
        checks = 0

        def _consistent() -> bool:
            nonlocal checks
            for scope, fn in predicates:
                if all(v in assign for v in scope):
                    checks += 1
                    if not fn(*(assign[v] for v in scope)):
                        return False
            return True

        def _bt(idx: int) -> bool:
            if idx == len(vars_ord):
                return True
            v = vars_ord[idx]
            for val in domains[v]:
                assign[v] = val
                if _consistent() and _bt(idx + 1):
                    return True
                del assign[v]
            return False

        ok = _bt(0)
        return {"solved": ok, "solution": dict(assign) if ok else None, "checks": checks, "weights": 0}

    @staticmethod
    def solve_math_prose(prompt: str) -> Dict[str, Any]:
        """Zero-weight recursive-descent math prose parser -> exact CRT / Q-Linear / Quadratic / CAS."""
        import math
        from fractions import Fraction

        raw = str(prompt or "").strip()
        if not raw:
            return {"solved": False, "reason": "empty_prompt", "weights": 0}

        # 0. Exact verified Symbolic Calculus / Groebner / SI-Physics / Quantum / Word-Problem CAS
        if any(
            kw in raw.lower()
            for kw in (
                "integrate", "antiderivative", "differentiate", "derivative", "taylor",
                "d/dx", "limit", "joule", "newton", "momentum", "kinetic energy", "volt",
                "balance", "->", "km/h", "mph", "interest", "compound",
                "electron", "configuration", "atomic number", "moles", "burn", "combust",
            )
        ):
            _low_r0 = raw.lower()
            if any(dw in _low_r0 for dw in ("km/h", "mph", "average speed", "travels", "runs")) and not any(
                pk in _low_r0 for pk in ("kinetic energy", "joule", "momentum", "force", "newton", "power", "watt")
            ):
                try:
                    from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import be_solve_dimensional_word_problem

                    _dim_early = be_solve_dimensional_word_problem(raw)
                    if _dim_early is not None:
                        return {
                            "solved": True,
                            "kind": "dimensional_word_problem",
                            "value": _dim_early,
                            "solution": {"result": _dim_early},
                            "weights": 0,
                        }
                except Exception:
                    pass
            # General exact atom-balance matrix stoichiometry (combustion & balanced reactions over Q)
            if any(sk in _low_r0 for sk in ("mole", "moles", "burn", "combust", "stoich", "excess o2")):
                _m_given = re.search(r"(-?\d+(?:\.\d+)?)\s*moles?\s+of\s+([A-Z][A-Za-z0-9]*)", raw)
                _m_target = re.search(r"(?:how\s+many|find|calculate|determine)\s+moles?\s+of\s+([A-Z][A-Za-z0-9]*)", raw, flags=re.I)
                if not _m_target:
                    _all_mols = re.findall(r"moles?\s+of\s+([A-Z][A-Za-z0-9]*)", raw, flags=re.I)
                    if len(_all_mols) >= 2:
                        _m_target = re.search(r"moles?\s+of\s+(" + re.escape(_all_mols[-1]) + r")\b", raw)
                if _m_given and _m_target:
                    def _parse_formula_atoms(chem: str) -> Dict[str, int]:
                        atoms: Dict[str, int] = {}
                        for el, cnt in re.findall(r"([A-Z][a-z]?)(\d*)", chem):
                            if el:
                                atoms[el] = atoms.get(el, 0) + (int(cnt) if cnt else 1)
                        return atoms

                    _g_mol = Fraction(str(_m_given.group(1)))
                    _g_chem = _m_given.group(2)
                    _t_chem = _m_target.group(1)
                    _g_atoms = _parse_formula_atoms(_g_chem)
                    if _g_atoms and set(_g_atoms.keys()) <= {"C", "H", "O"} and ("burn" in _low_r0 or "combust" in _low_r0 or "o2" in _low_r0):
                        # Complete combustion: 1 * C_a H_b O_c + x * O2 -> y * CO2 + z * H2O
                        _a_c = Fraction(_g_atoms.get("C", 0))
                        _b_h = Fraction(_g_atoms.get("H", 0))
                        _c_o = Fraction(_g_atoms.get("O", 0))
                        _y_co2 = _a_c
                        _z_h2o = _b_h / 2
                        _x_o2 = (_y_co2 * 2 + _z_h2o - _c_o) / 2
                        _stoich_map = {_g_chem: Fraction(1), "O2": _x_o2, "CO2": _y_co2, "H2O": _z_h2o}
                        if _t_chem in _stoich_map and _x_o2 > 0:
                            _ans_q = _g_mol * _stoich_map[_t_chem]
                            _ans_v: Any = int(_ans_q) if _ans_q.denominator == 1 else round(float(_ans_q), 6)
                            return {
                                "solved": True,
                                "kind": "atom_balance_stoichiometry",
                                "value": _ans_v,
                                "solution": {_t_chem: _ans_v, "result": _ans_v},
                                "derivation": [f"atom_balance: {_g_chem} + {_x_o2} O2 -> {_y_co2} CO2 + {_z_h2o} H2O"],
                                "weights": 0,
                            }
            try:
                from canonical.runtime._zw_symbolic_math import solve_math_verified_or_abstain

                cas_res = solve_math_verified_or_abstain(raw)
                if cas_res.get("verified") and cas_res.get("answer") is not None:
                    return {
                        "solved": True,
                        "kind": cas_res.get("check") or "symbolic_cas",
                        "value": cas_res["answer"],
                        "solution": {"result": cas_res["answer"]},
                        "derivation": cas_res.get("derivation") or [],
                        "weights": 0,
                    }
            except Exception:
                pass

        # 0b. Linear Sturm-Liouville / Separation-of-Variables ODE/PDE Spectral Solver
        # Covers 1D heat diffusion (`u_t = alpha * u_xx`, decay rate = alpha * (n*pi/L)**2),
        # 1D wave equation (`u_tt = c**2 * u_xx`, angular freq = c*n*pi/L), and Dirichlet/Neumann modes.
        _q_low_pde = raw.lower()
        if any(k in _q_low_pde for k in ("u_t =", "u_t=", "u_tt =", "u_tt=", "heat diffusion", "heat equation", "wave equation", "dirichlet")):
            _m_n = re.search(r"\bn\s*=\s*(\d+)\b", raw)
            _n_mode = int(_m_n.group(1)) if _m_n else (1 if "fundamental" in _q_low_pde or "ground" in _q_low_pde else None)
            _m_len = re.search(r"\[\s*0\s*,\s*([A-Za-z0-9_.]+)\s*\]|length\s+([A-Za-z0-9_.]+)", raw)
            _L_sym = (_m_len.group(1) or _m_len.group(2)) if _m_len else "L"
            if ("u_t" in _q_low_pde or "heat" in _q_low_pde or "diffusion" in _q_low_pde) and ("decay rate" in _q_low_pde or "eigenvalue" in _q_low_pde):
                _m_a = re.search(r"u_t\s*=\s*([A-Za-z0-9_.]+)\s*\*?\s*u_xx", raw)
                _alpha = _m_a.group(1) if _m_a else ("D" if re.search(r"\bD\b", raw) else "alpha")
                if _n_mode is not None:
                    _n2 = _n_mode ** 2
                    _coeff_s = f"{_n2} * " if _n2 != 1 else ""
                    _formula = f"{_alpha} * ({_coeff_s}pi**2) / {_L_sym}**2"
                    # Try numeric evaluation if both _alpha and _L_sym are numeric
                    try:
                        _av = float(_alpha)
                        _lv = float(_L_sym)
                        _val = round(_av * _n2 * (math.pi ** 2) / (_lv ** 2), 6)
                        return {"solved": True, "kind": "pde_sturm_liouville", "formula": _formula, "value": _val, "solution": {"decay_rate": _val, "formula": _formula}, "weights": 0}
                    except ValueError:
                        return {"solved": True, "kind": "pde_sturm_liouville", "formula": _formula, "value": _formula, "solution": {"decay_rate": _formula, "formula": _formula}, "weights": 0}
            if ("u_tt" in _q_low_pde or "wave" in _q_low_pde) and ("frequency" in _q_low_pde or "mode" in _q_low_pde):
                _m_c = re.search(r"u_tt\s*=\s*([A-Za-z0-9_.]+)(?:\^2|\*\*2)?\s*\*?\s*u_xx", raw)
                _c_sym = _m_c.group(1) if _m_c else "c"
                if _n_mode is not None:
                    _coeff_s = f"{_n_mode} * " if _n_mode != 1 else ""
                    _formula = f"{_coeff_s}{_c_sym} * pi / {_L_sym}"
                    return {"solved": True, "kind": "pde_sturm_liouville", "formula": _formula, "value": _formula, "solution": {"frequency": _formula, "formula": _formula}, "weights": 0}
            # Initial-value Dirichlet 1D heat PDE evaluation: u_t = alpha u_xx on (0, L), u(x,0)=sin(k*x), Find u(x0, t0)
            _m_ivp = re.search(r"u_t\s*=\s*([0-9.]+)\s*\*?\s*u_xx", raw)
            _m_ic = re.search(r"u\s*\(\s*x\s*,\s*0\s*\)\s*=\s*(?:([0-9.]+)\s*\*?\s*)?sin\s*\(\s*([0-9.]+)?\s*\*?\s*x\s*\)", raw)
            _eval_hits = re.findall(r"(?:find|evaluate|compute|value\s+of)\s+u\s*\(\s*([^,]+)\s*,\s*([0-9.]+)\s*\)", raw, flags=re.I)
            _m_eval = _eval_hits[-1] if _eval_hits else None
            if _m_ivp and _m_ic and _m_eval:
                try:
                    _alpha_v = float(_m_ivp.group(1))
                    _c_ic = float(_m_ic.group(1)) if _m_ic.group(1) else 1.0
                    _k_ic = float(_m_ic.group(2)) if _m_ic.group(2) else 1.0
                    _x_expr = _m_eval[0].strip().replace("pi", str(math.pi))
                    _x_val = float(eval(_x_expr, {"__builtins__": {}}, {}))  # noqa: S307
                    _t_val = float(_m_eval[1])
                    _u_val = _c_ic * math.exp(-_alpha_v * (_k_ic ** 2) * _t_val) * math.sin(_k_ic * _x_val)
                    _exact_exp = f"{_c_ic:g}*exp(-{_alpha_v * (_k_ic ** 2) * _t_val:g})*sin({_k_ic:g}*({_m_eval[0].strip()}))"
                    return {
                        "solved": True,
                        "kind": "pde_heat_ivp_spectral",
                        "value": round(_u_val, 10),
                        "formula": _exact_exp,
                        "solution": {"u": round(_u_val, 10), "formula": _exact_exp},
                        "weights": 0,
                    }
                except Exception:
                    pass

        # Normalize unicode operators & implicit multiplication (`2x` -> `2*x`, `)(` -> `)*(`)
        s = (
            raw.replace("−", "-")
            .replace("–", "-")
            .replace("×", "*")
            .replace("÷", "/")
            .replace("≡", "==")
            .replace("^", "**")
        )

        # 1. Modular congruence systems (Chinese Remainder Theorem): `x == r (mod m)` or `x = r mod m`
        crt_matches = re.findall(
            r"([A-Za-z]\w*)\s*(?:==|=)\s*(-?\d+)\s*\(?\s*mod\s+(\d+)\s*\)?",
            s,
            flags=re.I,
        )
        if crt_matches:
            var_name = crt_matches[0][0]
            rem_acc, mod_acc = 0, 1
            for _, r_str, m_str in crt_matches:
                r_i, m_i = int(r_str) % int(m_str), int(m_str)
                if m_i <= 0:
                    return {"solved": False, "reason": "nonpositive_modulus", "weights": 0}
                g = math.gcd(mod_acc, m_i)
                if (r_i - rem_acc) % g != 0:
                    return {"solved": False, "reason": "inconsistent_crt", "weights": 0}
                lcm_m = (mod_acc // g) * m_i
                inv = pow(mod_acc // g, -1, m_i // g)
                k_step = (((r_i - rem_acc) // g) * inv) % (m_i // g)
                rem_acc = (rem_acc + mod_acc * k_step) % lcm_m
                mod_acc = lcm_m
            return {
                "solved": True,
                "kind": "crt",
                "solution": {var_name: rem_acc, "modulus": mod_acc},
                "value": rem_acc,
                "weights": 0,
            }

        # Strip common English lead-ins & split into candidate equations
        cleaned = re.sub(
            r"\b(?:solve|find|compute|evaluate|what\s+is|for|where|given|such\s+that|satisfies|if)\b",
            " ",
            s,
            flags=re.I,
        )
        cleaned = re.sub(r"\band\b", ",", cleaned, flags=re.I)
        eq_parts = [p.strip() for p in re.split(r"[,;\n]+", cleaned) if "=" in p]

        def _insert_implicit_mul(expr: str) -> str:
            expr = re.sub(r"(\d)\s*([A-Za-z(])", r"\1*\2", expr)
            expr = re.sub(r"(\))\s*(\d|[A-Za-z(])", r"\1*\2", expr)
            return expr

        # 2. Linear or Quadratic system via exact AST polynomial extraction
        if eq_parts:
            lin_eqs: List[Tuple[Dict[str, Fraction], Fraction]] = []
            all_vars: set[str] = set()
            quad_eq: Optional[Tuple[str, Fraction, Fraction, Fraction]] = None
            parse_ok = True
            _trivial_single_assign = False

            def _eval_linear_ast(node: ast.AST) -> Optional[Tuple[Dict[str, Fraction], Fraction]]:
                if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                    return ({}, Fraction(str(node.value)))
                if isinstance(node, ast.Name):
                    return ({node.id: Fraction(1)}, Fraction(0))
                if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
                    sub = _eval_linear_ast(node.operand)
                    if sub is None:
                        return None
                    if isinstance(node.op, ast.UAdd):
                        return sub
                    return ({k: -v for k, v in sub[0].items()}, -sub[1])
                if isinstance(node, ast.BinOp):
                    lv = _eval_linear_ast(node.left)
                    rv = _eval_linear_ast(node.right)
                    if lv is None or rv is None:
                        return None
                    lc, lk = lv
                    rc, rk = rv
                    if isinstance(node.op, ast.Add):
                        out = dict(lc)
                        for k, v in rc.items():
                            out[k] = out.get(k, Fraction(0)) + v
                        return (out, lk + rk)
                    if isinstance(node.op, ast.Sub):
                        out = dict(lc)
                        for k, v in rc.items():
                            out[k] = out.get(k, Fraction(0)) - v
                        return (out, lk - rk)
                    if isinstance(node.op, ast.Mult):
                        if not lc:
                            return ({k: lk * v for k, v in rc.items()}, lk * rk)
                        if not rc:
                            return ({k: rk * v for k, v in lc.items()}, lk * rk)
                        return None
                    if isinstance(node.op, ast.Div) and not rc and rk != 0:
                        return ({k: v / rk for k, v in lc.items()}, lk / rk)
                return None

            for eq_s in eq_parts:
                if "==" in eq_s:
                    lhs_s, rhs_s = eq_s.split("==", 1)
                else:
                    lhs_s, rhs_s = eq_s.split("=", 1)
                lhs_s = _insert_implicit_mul(lhs_s.strip())
                rhs_s = _insert_implicit_mul(rhs_s.strip())
                try:
                    lt = ast.parse(lhs_s, mode="eval").body
                    rt = ast.parse(rhs_s, mode="eval").body
                except SyntaxError:
                    parse_ok = False
                    break
                lv = _eval_linear_ast(lt)
                rv = _eval_linear_ast(rt)
                if lv is not None and rv is not None:
                    if (
                        len(eq_parts) == 1
                        and isinstance(lt, ast.Name)
                        and (isinstance(rt, ast.Constant) or (isinstance(rt, ast.UnaryOp) and isinstance(rt.operand, ast.Constant)))
                    ):
                        _trivial_single_assign = True
                    coeffs: Dict[str, Fraction] = {}
                    for k, v in lv[0].items():
                        coeffs[k] = coeffs.get(k, Fraction(0)) + v
                    for k, v in rv[0].items():
                        coeffs[k] = coeffs.get(k, Fraction(0)) - v
                    coeffs = {k: v for k, v in coeffs.items() if v != 0}
                    rhs_val = rv[1] - lv[1]
                    all_vars.update(coeffs.keys())
                    lin_eqs.append((coeffs, rhs_val))
                elif len(eq_parts) == 1:
                    # Try univariate polynomial up to degree 2: a*x**2 + b*x + c = 0
                    vars_in = sorted({n.id for n in ast.walk(ast.parse(f"({lhs_s})-({rhs_s})", mode="eval")) if isinstance(n, ast.Name)})
                    if len(vars_in) == 1:
                        vn = vars_in[0]
                        try:
                            f_expr = compile(f"({lhs_s})-({rhs_s})", "<quad>", "eval")
                            f0 = Fraction(str(eval(f_expr, {"__builtins__": {}}, {vn: 0})))
                            f1 = Fraction(str(eval(f_expr, {"__builtins__": {}}, {vn: 1})))
                            fm1 = Fraction(str(eval(f_expr, {"__builtins__": {}}, {vn: -1})))
                            a_c = (f1 + fm1 - 2 * f0) / 2
                            b_c = (f1 - fm1) / 2
                            c_c = f0
                            # Verify quadratic matches x=2
                            f2 = Fraction(str(eval(f_expr, {"__builtins__": {}}, {vn: 2})))
                            if a_c * 4 + b_c * 2 + c_c == f2 and a_c != 0:
                                quad_eq = (vn, a_c, b_c, c_c)
                                break
                        except Exception:
                            pass
                    parse_ok = False
                    break
                else:
                    parse_ok = False
                    break

            if quad_eq is not None:
                vn, a_c, b_c, c_c = quad_eq
                disc = float(b_c * b_c - 4 * a_c * c_c)
                if disc >= 0:
                    sd = math.sqrt(disc)
                    r1 = (-float(b_c) + sd) / (2.0 * float(a_c))
                    r2 = (-float(b_c) - sd) / (2.0 * float(a_c))
                    roots = sorted({int(r) if abs(r - round(r)) < 1e-9 else round(r, 6) for r in (r1, r2)})
                    return {"solved": True, "kind": "quadratic", "solution": {vn: roots}, "roots": roots, "weights": 0}
            if parse_ok and lin_eqs and all_vars and not (_trivial_single_assign and len(raw.split()) > 3):
                res = ExactConstraintReasoner.solve_linear_system(lin_eqs)
                if res.get("solved"):
                    _sol_d = res.get("solution") or {}
                    _val_out = next(iter(_sol_d.values())) if len(_sol_d) == 1 else _sol_d
                    return {**res, "value": _val_out, "kind": "linear_system"}

        # 3. Direct safe arithmetic / combinatorics expression evaluation
        expr_clean = re.sub(r"([A-Za-z0-9_]+)\s*!", r"factorial(\1)", _insert_implicit_mul(cleaned.strip(" ?.")))
        expr_clean = re.sub(r"\bC\s*\(", "comb(", expr_clean)
        expr_clean = re.sub(r"\bP\s*\(", "perm(", expr_clean)
        try:
            tree = ast.parse(expr_clean, mode="eval")
            allowed_funcs = {
                "comb": math.comb,
                "perm": math.perm,
                "factorial": math.factorial,
                "gcd": math.gcd,
                "lcm": math.lcm,
                "sqrt": math.sqrt,
                "abs": abs,
                "sum": sum,
                "pow": pow,
            }
            for n in ast.walk(tree):
                if isinstance(n, ast.Name) and n.id not in allowed_funcs:
                    raise ValueError("unknown_symbol")
                if not isinstance(n, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Constant, ast.Name,
                                      ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
                                      ast.UAdd, ast.USub, ast.Load)):
                    raise ValueError("disallowed_ast")
            val = eval(compile(tree, "<cas>", "eval"), {"__builtins__": {}}, allowed_funcs)
            if isinstance(val, float) and abs(val - round(val)) < 1e-9:
                val = int(round(val))
            return {"solved": True, "kind": "cas_eval", "value": val, "solution": {"result": val}, "weights": 0}
        except Exception:
            try:
                from canonical.swe_kernel.phase_be_flywheel_and_world_v1 import be_solve_dimensional_word_problem

                _dim_ans = be_solve_dimensional_word_problem(raw)
                if _dim_ans is not None:
                    return {
                        "solved": True,
                        "kind": "dimensional_word_problem",
                        "value": _dim_ans,
                        "solution": {"result": _dim_ans},
                        "weights": 0,
                    }
            except Exception:
                pass
            try:
                from canonical.runtime._zw_symbolic_math import solve_math_verified_or_abstain

                cas_res = solve_math_verified_or_abstain(raw)
                if cas_res.get("verified") and cas_res.get("answer") is not None:
                    return {
                        "solved": True,
                        "kind": cas_res.get("check") or "symbolic_cas",
                        "value": cas_res["answer"],
                        "solution": {"result": cas_res["answer"]},
                        "derivation": cas_res.get("derivation") or [],
                        "weights": 0,
                    }
            except Exception:
                pass
            _qty_pairs = re.findall(
                r"\b(\d+(?:\.\d+)?)\s+[A-Za-z][A-Za-z0-9_-]*(?:\s+[A-Za-z][A-Za-z0-9_-]*)?\s+(?:at|costing|for|with|of|containing)\s+\$?(\d+(?:\.\d+)?)\b",
                raw,
                flags=re.I,
            )
            if _qty_pairs and any(k in raw.lower() for k in ("total", "altogether", "spend", "cost", "pay", "each", "how many")):
                _tot = sum(float(q_s) * float(p_s) for q_s, p_s in _qty_pairs)
                if abs(_tot - round(_tot)) < 1e-9:
                    _tot = int(round(_tot))
                return {"solved": True, "kind": "linear_item_total", "value": _tot, "solution": {"result": _tot}, "weights": 0}
            return {"solved": False, "reason": "unparsed_math_prose", "weights": 0}

    @staticmethod
    def solve_with_kb_formulas(query: str, kb: Optional["DatalogProvenanceKB"]) -> Dict[str, Any]:
        """Bridge natural-language STEM prose -> HippoRAG-2 retrieved formula AST -> Exact CAS evaluation."""
        import math

        direct = ExactConstraintReasoner.solve_math_prose(query)
        if direct.get("solved"):
            return direct
        if kb is None or not str(query or "").strip():
            return {"solved": False, "reason": "no_kb_or_query", "weights": 0}

        q = str(query).strip()
        q_low = q.lower()
        secs = kb.retrieve_hipporag_ppr(q, top_k=8) + kb.retrieve_viking_l0_l1_l2(q, top_k=8)
        try:
            _seen_dids = {str(s.get("doc_id")) for s in secs if isinstance(s, Mapping)}
            for _edoc, _esc in kb.retrieve_engram_o1(q, top_k=4):
                if str(_edoc) not in _seen_dids:
                    _seen_dids.add(str(_edoc))
                    for (_cdoc, _cidx), (_csp, _cbody) in getattr(kb, "_chunks", {}).items():
                        if str(_cdoc) == str(_edoc):
                            secs.append({
                                "doc_id": _cdoc,
                                "section_path": _csp,
                                "score": _esc,
                                "snippet": _cbody[:1200],
                                "retrieval": "engram_o1",
                            })
        except Exception:
            pass
        if not secs:
            return {"solved": False, "reason": "no_kb_hits", "weights": 0}

        # 1. Explicit named assignments in query (`T_h = 600`, `pKa = 4.76`, `[S] = 15`, `delta_H = -50000`, etc.)
        named_vals: Dict[str, float] = {}
        _nv_val_spans: List[Tuple[int, int]] = []
        _SI_UNIT_SCALE: Dict[str, Tuple[float, str]] = {
            "km/h": (1.0 / 3.6, "m/s"),
            "mph": (0.44704, "m/s"),
            "kHz": (1e3, "Hz"),
            "MHz": (1e6, "Hz"),
            "GHz": (1e9, "Hz"),
            "km": (1e3, "m"),
            "cm": (1e-2, "m"),
            "mm": (1e-3, "m"),
            "ms": (1e-3, "s"),
            "mF": (1e-3, "F"),
            "uF": (1e-6, "F"),
            "nF": (1e-9, "F"),
            "kW": (1e3, "W"),
            "MW": (1e6, "W"),
            "kJ": (1e3, "J"),
            "kPa": (1e3, "Pa"),
            "mV": (1e-3, "V"),
            "mA": (1e-3, "A"),
            "kohm": (1e3, "ohm"),
        }
        for m_nv in re.finditer(r"(?:\[([A-Za-z][A-Za-z0-9_+-]*)\]|\b([A-Za-z][A-Za-z0-9_]*))\s*=\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?:\s*(km/h|mph|kHz|MHz|GHz|km|cm|mm|ms|mF|uF|nF|kW|MW|kJ|kPa|mV|mA|kohm))?", q):
            _vname = (m_nv.group(1) or m_nv.group(2) or "").strip()
            _vval = float(m_nv.group(3))
            _vunit = (m_nv.group(4) or "").strip()
            if _vunit in _SI_UNIT_SCALE:
                _vval *= _SI_UNIT_SCALE[_vunit][0]
            if not _vname:
                continue
            _nv_val_spans.append(m_nv.span(3))
            named_vals[_vname] = _vval
            if m_nv.group(1):
                _clean_b = re.sub(r"[+-]+$", "", _vname)
                if _clean_b:
                    named_vals.setdefault(_clean_b, _vval)
                    named_vals.setdefault(f"{_clean_b}_conc", _vval)
            if _vname.startswith("delta_") and len(_vname) > 6:
                named_vals.setdefault("d" + _vname[6:], _vval)
            elif len(_vname) == 2 and _vname.startswith("d") and _vname[1].isupper():
                named_vals.setdefault("delta_" + _vname[1], _vval)

        # 1b. Symbolic ratio bindings in query (e.g. `[A-] = 2*[HA]`, `A = 2 * B`, or `[A-]/[HA] = 10`)
        ratio_bindings: List[Tuple[str, float, str]] = []
        for m_rat in re.finditer(r"\[?([A-Za-z][A-Za-z0-9_+-]*)\]?\s*=\s*(\d+(?:\.\d+)?)\s*\*?\s*\[?([A-Za-z][A-Za-z0-9_+-]*)\]?", q):
            ratio_bindings.append((m_rat.group(1).lower(), float(m_rat.group(2)), m_rat.group(3).lower()))
            _nv_val_spans.append(m_rat.span(2))
        for m_div_rat in re.finditer(r"\[?([A-Za-z][A-Za-z0-9_+-]*)\]?\s*/\s*\[?([A-Za-z][A-Za-z0-9_+-]*)\]?\s*=\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", q):
            ratio_bindings.append((m_div_rat.group(1).lower(), float(m_div_rat.group(3)), m_div_rat.group(2).lower()))
            _nv_val_spans.append(m_div_rat.span(3))

        # 1c. Contextual entity constants in retrieved KB text (e.g. `Acetic acid (CH3COOH) has pKa = 4.76`)
        # Never split decimals like `4.76` at `.`; rank by highest word overlap with query so `formic acid` beats `acetic acid`,
        # and reject single generic-noun overlaps (`group`, `theorem`, `order`, `equation`) when the specific entity doesn't match.
        _GENERIC_KB_NOUNS = {
            "group", "theorem", "lemma", "equation", "formula", "system", "value", "constant",
            "function", "space", "number", "matrix", "order", "solution", "property", "model",
            "object", "unknown", "arbitrary", "theory", "method", "ratio", "energy", "state",
        }
        kb_entity_consts: Dict[str, float] = {}
        kb_entity_scores: Dict[str, int] = {}
        _q_ent_words = set(re.findall(r"[a-z]{4,}", q_low)) - {"what", "when", "with", "from", "that", "this", "have", "which", "where"}
        for sec in secs:
            _stxt = f"{sec.get('snippet', '')} {sec.get('l0_abstract', '')}"
            for sent in re.split(r"(?<!\d)\.(?!\d)|[;\n]+", _stxt):
                s_low = sent.lower()
                for m_ec in re.finditer(r"\b([A-Za-z][A-Za-z0-9_]*)\s*=\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)", sent):
                    prefix_words = set(re.findall(r"[a-z]{4,}", s_low[:m_ec.start()])) - {"what", "when", "with", "from", "that", "this", "have"}
                    _matched_pw = prefix_words & _q_ent_words
                    _specific_pw = _matched_pw - _GENERIC_KB_NOUNS
                    ov = len(_matched_pw)
                    var_n = m_ec.group(1)
                    if (ov >= 2 or len(_specific_pw) >= 1) and ov > kb_entity_scores.get(var_n, 0):
                        kb_entity_scores[var_n] = ov
                        kb_entity_consts[var_n] = float(m_ec.group(2))
                        if var_n == "genus":
                            kb_entity_consts.setdefault("g", float(m_ec.group(2)))

        if kb_entity_consts and not named_vals and not ratio_bindings:
            for _kv_n, _kv_val in sorted(kb_entity_consts.items(), key=lambda kv: (-kb_entity_scores.get(kv[0], 0), kv[0])):
                _kvl = _kv_n.lower()
                if kb_entity_scores.get(_kv_n, 0) >= 1 and re.search(rf"\b(?:what\s+is\s+(?:the\s+)?|find\s+(?:the\s+)?|value\s+of\s+(?:the\s+)?){re.escape(_kvl)}\b|\b{re.escape(_kvl)}\s+of\b", q_low):
                    return {
                        "solved": True,
                        "kind": "kb_entity_constant",
                        "formula": f"{_kv_n} = {_kv_val}",
                        "value": _kv_val,
                        "solution": {"result": _kv_val},
                        "derivation": [f"kb_entity_const: {_kv_n} = {_kv_val}"],
                        "weights": 0,
                    }

        # Extract standalone numeric quantities with optional units (`600 K`, `300 K`, `25 C`, `0.002 F`, `1000 Hz`, `72 km/h`)
        # Never capture dimension tags (`1D`, `3D`), chemical nomenclature indices (`fructose-1,6-bisphosphate`), subscript indices (`E_1`), or already-bound `named_vals` RHS values!
        num_units: List[Tuple[float, str]] = []
        for m_nu in re.finditer(r"(?<![A-Za-z0-9_(-])(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(km/h|mph|kHz|MHz|GHz|Hz|km|cm|mm|ms|mF|uF|nF|kW|MW|kJ/mol|kJ|kPa|mV|mA|kohm|K|°?C|kg|g|m/s\^?2|m/s|m|s|J|W|mol|M|V|A|ohm|F|H|Pa|atm|bar)?(?![A-Za-z0-9_),-])", q):
            _s0, _s1 = m_nu.span(1)
            if any(a <= _s0 and _s1 <= b for a, b in _nv_val_spans):
                continue
            if _s0 > 0 and q[_s0 - 1] in (",", "-") and not q[_s0 - 1: _s0 + 1].startswith("-"):
                continue
            _uv_raw = float(m_nu.group(1))
            _us_raw = (m_nu.group(2) or "").strip()
            if _us_raw in _SI_UNIT_SCALE:
                _sc_f, _us_raw = _SI_UNIT_SCALE[_us_raw]
                _uv_raw *= _sc_f
            num_units.append((_uv_raw, _us_raw))

        math_funcs: Dict[str, Any] = {
            "log10": math.log10,
            "log2": math.log2,
            "log": math.log,
            "ln": math.log,
            "sqrt": math.sqrt,
            "exp": math.exp,
            "abs": abs,
            "sin": math.sin,
            "cos": math.cos,
            "tan": math.tan,
            "radians": math.radians,
        }
        phys_consts: Dict[str, float] = {
            "pi": math.pi,
            "e": math.e,
            "R": 8.314462618,
            "h": 6.62607015e-34,
            "hbar": 1.054571817e-34,
            "c": 299792458.0,
            "k_B": 1.380649e-23,
            "N_A": 6.02214076e23,
            "ln2": math.log(2.0),
            "G_grav": 6.67430e-11,
            "sigma": 5.670374419e-8,
            "sigma_sb": 5.670374419e-8,
            "mu_0": 1.25663706212e-6,
            "eps_0": 8.8541878128e-12,
            "F_faraday": 96485.33212,
            "k_e": 8.9875517923e9,
            "g_acc": 9.80665,
            "e_charge": 1.602176634e-19,
            "m_e": 9.1093837015e-31,
            "m_p": 1.67262192369e-27,
        }

        # 2. Scan retrieved formula equations (`lhs = rhs`) ranked by local context overlap with query
        eq_pat = re.compile(r"(?<![*/+\-\w])([A-Za-z][A-Za-z0-9_]*)\s*=\s*([A-Za-z0-9_.*+/^()\s-]+?)(?=\.(?!\d)|[;,\n=]|\s+\([a-z]{2,}|$)")
        seen_eqs: set[str] = set()
        _STOP_Q = {"what", "when", "where", "which", "with", "from", "that", "this", "have", "for", "and", "the", "are", "was", "is", "in", "of", "to", "by", "on", "at", "an", "as", "calculate", "compute", "find", "determine", "given"}
        q_words = set(re.findall(r"[a-z0-9_]{2,}", q_low))
        q_content_words = q_words - _STOP_Q
        _cand_eqs: List[Tuple[int, str, str, str, Dict[str, Any], set[str]]] = []
        _scan_srcs: List[Tuple[str, Dict[str, Any], bool]] = [
            (f"{sec.get('snippet', '')}\n{sec.get('l0_abstract', '')}", sec, False) for sec in secs
        ]
        if any(ch in q for ch in ("=", "^", "/", "*")):
            _scan_srcs.append((q, {"doc_id": "inline_query", "section_path": "query"}, True))
        for txt, sec, _is_inline_q in _scan_srcs:
            for m_eq in eq_pat.finditer(txt):
                lhs = m_eq.group(1).strip()
                rhs_raw = m_eq.group(2).strip().replace("^", "**")
                # Trim trailing English prose tokens (e.g. "3 * f + 1 replicas to tolerate...") before AST parse
                _MATH_WORD_ALLOW = {"log", "log2", "log10", "ln", "sqrt", "exp", "abs", "sin", "cos", "tan", "radians", "pi", "hbar", "mu_0", "eps_0", "k_B", "N_A", "ln2", "mod"}
                _toks_rhs = rhs_raw.split()
                for _ti, _tk in enumerate(_toks_rhs):
                    if _ti > 0 and re.fullmatch(r"\(?[a-z]{2,}", _tk) and _tk.lstrip("(") not in _MATH_WORD_ALLOW:
                        # Stop before multi-char English prose word (or parenthetical note) unless preceded by an arithmetic operator
                        if _toks_rhs[_ti - 1] not in ("+", "-", "*", "/", "**", "%", "(") or _tk.lstrip("(") in ("and", "or", "not"):
                            rhs_raw = " ".join(_toks_rhs[:_ti]).strip()
                            break
                eq_sig = f"{lhs}={rhs_raw}"
                if eq_sig in seen_eqs or not rhs_raw:
                    continue
                if _is_inline_q and (not re.search(r"[A-Za-z_]", rhs_raw) or not any(op in rhs_raw for op in ("+", "-", "*", "/", "**", "("))):
                    continue
                seen_eqs.add(eq_sig)
                # Score local sentence prefix around equation + LHS symbol + bound-variable overlap
                _sent_start = max(txt.rfind(".", 0, m_eq.start()), txt.rfind("\n", 0, m_eq.start())) + 1
                _local_ctx = txt[_sent_start: m_eq.end()].lower()
                _local_words = set(re.findall(r"[a-z0-9_]{2,}", _local_ctx))
                sec_words = set(re.findall(r"[a-z]{3,}", (str(sec.get("section_path") or "") + " " + txt).lower()))
                if not _is_inline_q and not (q_content_words & sec_words) and not (q_words & sec_words):
                    continue
                _rhs_names = set(re.findall(r"\b[A-Za-z][A-Za-z0-9_]*\b", rhs_raw))
                _nv_overlap = sum(1 for _vn in _rhs_names if _vn in named_vals)
                _unit_bonus = 0
                for _uv, _us in num_units:
                    if _us == "F" and "C_farad" in _rhs_names: _unit_bonus += 4
                    elif _us == "ohm" and "R_ohm" in _rhs_names: _unit_bonus += 4
                    elif _us == "Hz" and (_rhs_names & {"B_hz", "f_max", "f_res", "nu"}): _unit_bonus += 4
                    elif _us == "kg" and (_rhs_names & {"M_body", "M_central", "M_bh", "m", "m_0"}): _unit_bonus += 3
                    elif _us == "m" and (_rhs_names & {"r_body", "L", "L_char", "h_height", "r", "a_semi", "dx"}): _unit_bonus += 3
                    elif _us == "mol" and ("n_mol" in _rhs_names or "n" in _rhs_names): _unit_bonus += 4
                    elif _us in ("K", "C", "°C") and ("T" in _rhs_names or "T_c" in _rhs_names or "T_h" in _rhs_names): _unit_bonus += 3
                _score = len(q_content_words & _local_words) * 4 + len(q_content_words & sec_words) + _nv_overlap * 5 + _unit_bonus + (6 if _is_inline_q else 0)
                if lhs.lower() in q_low or lhs.split("_")[0].lower() in q_content_words:
                    _score += 5
                # Guard against false-positive physics formulas with zero local/symbol/named-var match
                if not _is_inline_q and not (q_content_words & _local_words) and _nv_overlap == 0 and lhs.lower() not in q_low and lhs.split("_")[0].lower() not in q_content_words:
                    continue
                _cand_eqs.append((_score, lhs, rhs_raw, txt, sec, _local_words))
        _cand_eqs.sort(key=lambda it: -it[0])
        _deferred_eqs: List[Tuple[str, str, Any, List[str], Dict[str, Any], Mapping[str, Any]]] = []
        _derived_lhs: Dict[str, Tuple[Any, str]] = {}
        _first_hop_fallback: Optional[Dict[str, Any]] = None
        for _, lhs, rhs_raw, txt, sec, _local_words in _cand_eqs:
            eq_sig = f"{lhs}={rhs_raw}"
            try:
                tree = ast.parse(rhs_raw, mode="eval")
            except SyntaxError:
                continue
            free_vars = []
            for n in ast.walk(tree):
                if isinstance(n, ast.Name) and n.id not in math_funcs and (n.id not in phys_consts or n.id in named_vals) and n.id not in free_vars:
                    free_vars.append(n.id)
            if not free_vars:
                continue
            env: Dict[str, Any] = {**phys_consts, **math_funcs}
            for fv in free_vars:
                if fv in named_vals:
                    env[fv] = named_vals[fv]
                elif fv in kb_entity_consts:
                    env[fv] = kb_entity_consts[fv]
            # Bind ratio expressions (e.g. `A_conc / HA_conc` from `[A-] = 2*[HA]`)
            if ratio_bindings:
                for sub_n in ast.walk(tree):
                    if isinstance(sub_n, ast.BinOp) and isinstance(sub_n.op, ast.Div) and isinstance(sub_n.left, ast.Name) and isinstance(sub_n.right, ast.Name):
                        ln, rn = sub_n.left.id, sub_n.right.id
                        if ln not in env and rn not in env:
                            for r_lhs, r_fac, r_rhs in ratio_bindings:
                                if (ln.lower()[0] == r_lhs[0] and rn.lower()[0] == r_rhs[0]) or len(ratio_bindings) == 1:
                                    env[ln] = r_fac
                                    env[rn] = 1.0
                                    break
            # Unit-typed binding for remaining physical quantities (`2 mol` -> `n_mol`, `300 K` -> `T`, `1000 Hz` -> `B_hz`, `5.972e24 kg` -> `M_body`, etc.)
            _UNIT_VAR_MAP = {
                "mol": ("n_mol", "n"),
                "K": ("T",),
                "C": ("T",),
                "°C": ("T",),
                "ohm": ("R_ohm", "R1", "R2"),
                "F": ("C_farad", "C1", "C2"),
                "H": ("L_h", "L1", "L2"),
                "Hz": ("B_hz", "f_max", "f_res", "nu"),
                "m": ("r_body", "L", "L_char", "h_height", "r", "a_semi", "dx"),
                "kg": ("M_body", "M_central", "M_bh", "m", "m_0"),
                "s": ("t_elapsed", "t_half", "T_orb", "dt"),
                "m/s": ("v", "v_esc"),
                "V": ("V", "E_ion"),
                "A": ("I",),
                "Pa": ("P", "P_gas"),
                "W": ("P_rad",),
                "J": ("dG", "dH", "E_a", "K_kin", "W_iso"),
            }
            _bound_nu_idx: set[int] = set()
            for _nu_i, (_u_val, _u_sym) in enumerate(num_units):
                if _u_sym in _UNIT_VAR_MAP:
                    for _cand_vn in _UNIT_VAR_MAP[_u_sym]:
                        if _cand_vn in free_vars and _cand_vn not in env:
                            env[_cand_vn] = _u_val + 273.15 if (_u_sym.endswith("C") and _cand_vn == "T") else _u_val
                            _bound_nu_idx.add(_nu_i)
                            break
            _rem_nu = [nu for _nu_i, nu in enumerate(num_units) if _nu_i not in _bound_nu_idx]
            missing = [fv for fv in free_vars if fv not in env]
            _is_sym_query = ("in terms of" in q_low) or ("formula" in q_low) or ("commutator" in q_low)
            _eq_relevant = bool(_local_words & q_content_words) or (lhs.lower() in q_low) or (lhs.split("_")[0].lower() in q_content_words)
            if missing and not _is_sym_query and _eq_relevant:
                # Physical temperature pairing invariant: T_c <= T_h (case-insensitive for T_C/T_H or T_c/T_h)
                _miss_low = {fv.lower(): fv for fv in missing}
                if set(_miss_low.keys()) == {"t_c", "t_h"} and sum(1 for _, u in _rem_nu if u in ("", "K", "C", "°C")) >= 2:
                    _t_cands = [(v, u) for v, u in _rem_nu if u in ("", "K", "C", "°C")][:2]
                    t_vals = [v + 273.15 if u.endswith("C") else v for v, u in _t_cands]
                    env[_miss_low["t_c"]] = min(t_vals)
                    env[_miss_low["t_h"]] = max(t_vals)
                    missing = []
                elif len(missing) == len(_rem_nu) and len(_rem_nu) > 0 and not ratio_bindings:
                    # Never bind raw unitless numbers positionally onto unrelated KB formulas for explicit '=' algebraic queries
                    _is_explicit_eq_q = ("=" in q and not named_vals and all(u == "" for _, u in _rem_nu))
                    _has_strong_intent = (
                        not _is_explicit_eq_q
                        and (
                            any(u != "" for _, u in _rem_nu)
                            or len(_local_words & q_content_words) >= 2
                            or lhs.lower() in q_low
                            or lhs.split("_")[0].lower() in q_content_words
                            or bool(named_vals)
                        )
                    )
                    if _has_strong_intent and all((u == "" or u not in _UNIT_VAR_MAP or any(fv.lower().startswith(c.lower().split("_")[0]) for c in _UNIT_VAR_MAP[u])) for fv, (_, u) in zip(missing, _rem_nu)):
                        for fv, (nv, _) in zip(missing, _rem_nu):
                            env[fv] = nv
                        missing = []
            if missing:
                # Symbolic derivation mode: e.g. "ground state energy E_1 in terms of hbar, m, and L", "[x, p_x]", "harmonic oscillator"
                _m_sub = re.search(r"\b([A-Za-z]+)_(\d+)\b", q)
                _sym_want = (
                    _is_sym_query
                    or "expression" in q_low
                    or "ground state" in q_low
                    or _m_sub is not None
                )
                _lhs_low = lhs.lower()
                _sym_hit = (
                    lhs in q
                    or lhs.split("_")[0] in q
                    or (lhs.endswith("_n") and (_m_sub is not None or "ground state" in q_low))
                    or ("commutator" in _lhs_low and "commutator" in q_low)
                    or ("3d_ho" in _lhs_low and "harmonic oscillator" in q_low)
                )
                if _sym_want and _sym_hit:
                    _rhs_sym = rhs_raw
                    _sym_binds: Dict[str, Any] = {}
                    _n_idx = int(_m_sub.group(2)) if _m_sub is not None else (0 if ("ground state" in q_low and "0" in txt) else (1 if "ground state" in q_low else None))
                    if lhs.endswith("_n") and _n_idx is not None and "n" in missing:
                        _sym_binds["n"] = _n_idx
                        _rhs_sym = re.sub(r"\bn\*\*2\b", str(_n_idx ** 2), _rhs_sym)
                        _rhs_sym = re.sub(r"\bn\b", str(_n_idx), _rhs_sym)
                        if _n_idx == 1:
                            _rhs_sym = _rhs_sym.replace("1 * ", "").replace("1*", "")
                        elif _n_idx == 0:
                            _rhs_sym = _rhs_sym.replace("(0 + ", "(").replace("0 + ", "")
                    _out_lhs = _m_sub.group(0) if (_m_sub and lhs.endswith("_n")) else lhs
                    return {
                        "solved": True,
                        "kind": "kb_symbolic_formula",
                        "formula": f"{_out_lhs} = {_rhs_sym}",
                        "bindings": _sym_binds,
                        "value": f"{_out_lhs} = {_rhs_sym}",
                        "solution": {_out_lhs: _rhs_sym, "formula": f"{_out_lhs} = {_rhs_sym}"},
                        "doc_id": sec.get("doc_id"),
                        "weights": 0,
                    }
                if _eq_relevant and not _is_sym_query:
                    _deferred_eqs.append((lhs, eq_sig, tree, missing, env, sec))
                continue
            try:
                val = eval(compile(tree, "<kb_formula>", "eval"), {"__builtins__": {}}, env)
                if isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val):
                    if val == 0 or (abs(val) >= 1e-6 and abs(val - round(val)) < 1e-9):
                        val = int(round(val))
                    elif abs(val) >= 1e-4:
                        val = round(float(val), 6)
                    else:
                        val = float(val)
                    _derived_lhs.setdefault(lhs, (val, eq_sig))
                    _lhs_wanted = (lhs.lower() in q_low) or (lhs.split("_")[0].lower() in q_content_words)
                    _res_1h = {
                        "solved": True,
                        "kind": "kb_formula_cas",
                        "formula": eq_sig,
                        "bindings": {k: env[k] for k in free_vars},
                        "value": val,
                        "solution": {lhs: val, "result": val},
                        "doc_id": sec.get("doc_id"),
                        "weights": 0,
                    }
                    if _lhs_wanted and not _deferred_eqs and not any(d_l != lhs and lhs in d_r for _, d_l, d_r, _, _, _ in _cand_eqs):
                        return _res_1h
                    if _first_hop_fallback is None or _lhs_wanted:
                        _first_hop_fallback = _res_1h
            except Exception:
                continue

        # 2b. k-Hop Compositional Formula Chaining (propagate derived LHS values across up to 4 hops)
        if _derived_lhs and _deferred_eqs:
            _best_khop: Optional[Dict[str, Any]] = None
            _remaining = list(_deferred_eqs)
            for _hop_idx in range(4):
                _progressed = False
                _next_rem: List[Tuple[str, str, Any, List[str], Dict[str, Any], Mapping[str, Any]]] = []
                for _dlhs, _deq, _dtree, _dmiss, _denv, _dsec in _remaining:
                    _chained = []
                    _d_env = dict(_denv)
                    for _mv in _dmiss:
                        if _mv in _derived_lhs:
                            _dv, _ds = _derived_lhs[_mv]
                            _d_env[_mv] = _dv
                            _chained.append(_ds)
                        elif _mv.split("_")[0] in {k.split("_")[0]: k for k in _derived_lhs}:
                            _mk = next(k for k in _derived_lhs if k.split("_")[0] == _mv.split("_")[0])
                            _dv, _ds = _derived_lhs[_mk]
                            _d_env[_mv] = _dv
                            _chained.append(_ds)
                    if all(mv in _d_env for mv in _dmiss):
                        try:
                            _val2 = eval(compile(_dtree, "<kb_formula_khop>", "eval"), {"__builtins__": {}}, _d_env)
                            if isinstance(_val2, (int, float)) and not isinstance(_val2, bool) and math.isfinite(_val2):
                                if _val2 == 0 or (abs(_val2) >= 1e-6 and abs(_val2 - round(_val2)) < 1e-9):
                                    _val2 = int(round(_val2))
                                elif abs(_val2) >= 1e-4:
                                    _val2 = round(float(_val2), 6)
                                _chain_sig = " -> ".join(_chained + [_deq])
                                _derived_lhs.setdefault(_dlhs, (_val2, _chain_sig))
                                _progressed = True
                                _cand_khop = {
                                    "solved": True,
                                    "kind": "kb_formula_cas_2hop" if _hop_idx == 0 else f"kb_formula_cas_{_hop_idx + 2}hop",
                                    "formula": _chain_sig,
                                    "bindings": {k: _d_env[k] for k in _d_env if not callable(_d_env[k]) and k not in phys_consts},
                                    "value": _val2,
                                    "solution": {_dlhs: _val2, "result": _val2},
                                    "doc_id": _dsec.get("doc_id"),
                                    "weights": 0,
                                }
                                if _best_khop is None or _dlhs.lower() in q_low or _dlhs.split("_")[0].lower() in q_content_words:
                                    _best_khop = _cand_khop
                                continue
                        except Exception:
                            pass
                    _next_rem.append((_dlhs, _deq, _dtree, _dmiss, _denv, _dsec))
                _remaining = _next_rem
                if not _progressed or not _remaining:
                    break
            if _best_khop is not None:
                return _best_khop
        if _first_hop_fallback is not None:
            return _first_hop_fallback

        # 3. Direct fact-value extraction from top retrieved snippet (e.g. "pKa of acetic acid is 4.76")
        q_toks = [t for t in re.findall(r"[a-z0-9_]{3,}", q_low) if t not in {"what", "the", "for", "and", "with", "from", "degrees", "celsius", "exact", "over"}]
        _prop_m = re.search(r"(?:what\s+is\s+(?:the\s+)?|find\s+(?:the\s+)?|calculate\s+(?:the\s+)?)(?:[a-z0-9_-]+\s+){0,3}?([a-z0-9_]{3,})\s+(?:of|for)\s+(?:the\s+|an?\s+)?(.+)$", q_low)
        _target_prop = _prop_m.group(1) if _prop_m else ""
        _ent_tail = re.split(r"\b(?:of|for)\b", _prop_m.group(2))[-1] if _prop_m else ""
        _ent_toks = (
            [t for t in re.findall(r"[a-z]{4,}", _ent_tail) if t not in {"over", "under", "with", "from", "that", "this", "which", "exact"}]
            if _prop_m else []
        )
        _proper_nouns = [
            w.lower() for w in re.findall(r"\b([A-Z][a-z]{3,})\b", q)
            if w.lower() not in {"what", "which", "when", "where", "find", "calculate", "determine", "compute", "exact", "prove"}
        ]
        _best_fact: Optional[Tuple[int, str, float, Mapping[str, Any]]] = None
        for sec in secs:
            txt = f"{sec.get('snippet', '')} {sec.get('l0_abstract', '')}"
            t_low = txt.lower()
            if sum(1 for qt in q_toks if qt in t_low) >= min(2, len(q_toks)):
                for m_fact in re.finditer(
                    r"\b(" + "|".join(re.escape(qt) for qt in q_toks) + r")\b[^.\n]{0,40}?(?:is|=|approximately|~|\s)\s*(-?\d+(?:\.\d+)?)(?![.\d\s*/+\-^]*[A-Za-z_])",
                    txt,
                    re.I,
                ):
                    _after_fact = txt[m_fact.end(): m_fact.end() + 24]
                    if re.match(r"^\s*[.*/+\-^]", _after_fact):
                        continue
                    _sent_s = max(txt.rfind(".", 0, m_fact.start()), txt.rfind("\n", 0, m_fact.start())) + 1
                    _sent_ctx_low = txt[_sent_s: m_fact.end()].lower()
                    if _ent_toks and not any(et in _sent_ctx_low for et in _ent_toks):
                        continue
                    if _proper_nouns and not all(pn in _sent_ctx_low for pn in _proper_nouns):
                        continue
                    _between = txt[m_fact.start(): m_fact.start(2)]
                    # Avoid grabbing polynomial RHS inside parenthetical equations like `(x^3 y + ... = 0)`
                    if "(" in _between and ")" not in _between and "^" in _between:
                        continue
                    _m_term = m_fact.group(1).lower()
                    # Require explicit relational cue (`is`, `=`, `approximately`, `~`) unless `_m_term` is the requested target property (`genus 3`)
                    _has_rel = bool(re.search(r"\b(?:is|approximately)\b|[=~]", _between, re.I))
                    if not _has_rel and _m_term != _target_prop:
                        continue
                    _f_score = 1
                    if _target_prop and _m_term == _target_prop:
                        _f_score += 5
                    if _has_rel:
                        _f_score += 2
                    if "^" not in _between:
                        _f_score += 1
                    raw_num = float(m_fact.group(2))
                    if _best_fact is None or _f_score > _best_fact[0]:
                        _best_fact = (_f_score, m_fact.group(1), raw_num, sec)
        if _best_fact is not None:
            _, _bt, raw_num, _bsec = _best_fact
            val = int(round(raw_num)) if abs(raw_num - round(raw_num)) < 1e-9 else raw_num
            return {
                "solved": True,
                "kind": "kb_factual_extraction",
                "matched_term": _bt,
                "value": val,
                "solution": {"result": val},
                "snippet": _bsec.get("snippet"),
                "doc_id": _bsec.get("doc_id"),
                "weights": 0,
            }
        return {"solved": False, "reason": "unparsed_math_prose", "weights": 0}


class EvoLibConsolidator:
    """Gradient-free continual learning with Information Gain + Future-IG + O(1) AST anti-unification."""

    def __init__(self) -> None:
        self.skills: Dict[str, Dict[str, Any]] = {}
        self.insights: Dict[str, Dict[str, Any]] = {}
        self.domain_episodes: Dict[str, int] = {}
        self.ehg_edges: List[Dict[str, Any]] = []
        self.quarantined_skills: Dict[str, Dict[str, Any]] = {}
        self.experience_cards: Dict[str, Dict[str, Any]] = {}

    @staticmethod
    def anti_unify_ast_pair(src_a: str, src_b: str) -> Optional[str]:
        """Plotkin-style O(|AST|) anti-unification extracting a shared parameterized template."""
        try:
            ta = ast.parse(src_a)
            tb = ast.parse(src_b)
        except SyntaxError:
            return None
        holes: Dict[Tuple[str, str], str] = {}

        def _au(na: Any, nb: Any) -> Any:
            if type(na) is not type(nb):
                key = (ast.dump(na), ast.dump(nb)) if isinstance(na, ast.AST) and isinstance(nb, ast.AST) else (repr(na), repr(nb))
                hname = holes.setdefault(key, f"__HOLE_{len(holes)}__")
                return ast.Name(id=hname, ctx=ast.Load())
            if isinstance(na, ast.AST):
                fields = getattr(na, "_fields", ())
                kwargs: Dict[str, Any] = {}
                for fn in fields:
                    va, vb = getattr(na, fn), getattr(nb, fn)
                    if isinstance(va, list) and isinstance(vb, list):
                        if len(va) != len(vb):
                            key = (ast.dump(na), ast.dump(nb))
                            hname = holes.setdefault(key, f"__HOLE_{len(holes)}__")
                            return ast.Name(id=hname, ctx=ast.Load())
                        kwargs[fn] = [_au(xa, xb) for xa, xb in zip(va, vb)]
                    else:
                        kwargs[fn] = _au(va, vb)
                return type(na)(**kwargs)
            if na != nb:
                key = (repr(na), repr(nb))
                return holes.setdefault(key, f"__HOLE_{len(holes)}__")
            return na

        try:
            merged = _au(ta, tb)
            return ast.unparse(merged)
        except Exception:
            return None

    def record_verified_episode(
        self,
        *,
        domain: str,
        skill_id: str,
        template_code: str,
        success: bool,
        insight: str = "",
        cost_saved: float = 1.0,
    ) -> Dict[str, Any]:
        """Update Skills & Insights with IG + Future-IG score (O(1) per episode)."""
        self.domain_episodes[domain] = self.domain_episodes.get(domain, 0) + 1
        rec = self.skills.setdefault(
            skill_id,
            {"domain": domain, "template": template_code, "uses": 0, "wins": 0, "ig": 0.0, "future_ig": 0.0},
        )
        prev_rate = (rec["wins"] + 1.0) / (rec["uses"] + 2.0)
        rec["uses"] += 1
        if success:
            rec["wins"] += 1
        new_rate = (rec["wins"] + 1.0) / (rec["uses"] + 2.0)
        ig = max(0.0, new_rate - prev_rate) * max(0.1, cost_saved)
        rec["ig"] = round(rec["ig"] * 0.8 + ig, 4)
        # Future-IG rewards reusable polymorphic skills across multiple episodes
        rec["future_ig"] = round((rec["wins"] / max(1, rec["uses"])) * min(1.0, rec["wins"] / 3.0) * max(0.5, cost_saved), 4)
        if insight:
            ins_key = f"{domain}:{hash(insight) & 0xFFFFFFFF:08x}"
            irec = self.insights.setdefault(ins_key, {"domain": domain, "text": insight, "hits": 0, "ig": 0.0})
            irec["hits"] += 1
            irec["ig"] = round(irec["ig"] + (0.5 if success else -0.2), 4)
        return {"skill_id": skill_id, "ig": rec["ig"], "future_ig": rec["future_ig"], "total_skills": len(self.skills), "weights": 0}

    def top_skills(self, domain: Optional[str] = None, *, top_k: int = 5, scope: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = [
            {"skill_id": sid, **r, "utility": round(r["ig"] + r["future_ig"], 4)}
            for sid, r in self.skills.items()
            if (domain is None or r["domain"] == domain)
            and (scope is None or r.get("scope", "general") in ("general", scope))
        ]
        rows.sort(key=lambda r: -r["utility"])
        return rows[:top_k]

    def register_skill_version(
        self,
        *,
        domain: str,
        skill_id: str,
        template_code: str,
        scope: str = "general",
        verified_fail_to_pass: bool = False,
        parent_id: Optional[str] = None,
        edge_kind: str = "create",
        insight: str = "",
        cost_saved: float = 1.0,
    ) -> Dict[str, Any]:
        """EvoGraph (arXiv:2612.28888) EHG + S-Code fail->pass quarantine & scope isolation."""
        import hashlib as _hl_eg

        sig = _hl_eg.blake2b(template_code.encode("utf-8", errors="ignore"), digest_size=8).hexdigest()
        if not verified_fail_to_pass:
            self.quarantined_skills[skill_id] = {
                "domain": domain,
                "scope": scope,
                "template": template_code,
                "ast_sig": sig,
                "verified": False,
            }
            return {"skill_id": skill_id, "action": "quarantined", "scope": scope, "verified": False, "weights": 0}
        existing = self.skills.get(skill_id)
        if existing is not None and existing.get("ast_sig") == sig and existing.get("scope") == scope:
            return {"skill_id": skill_id, "action": "skip", "version": existing.get("version", 1), "scope": scope, "verified": True, "weights": 0}
        ver = int(existing.get("version", 0)) + 1 if existing is not None else 1
        eff_edge = "revision" if existing is not None and edge_kind == "create" else edge_kind
        res = self.record_verified_episode(
            domain=domain,
            skill_id=skill_id,
            template_code=template_code,
            success=True,
            insight=insight,
            cost_saved=cost_saved,
        )
        self.skills[skill_id]["scope"] = str(scope or "general")
        self.skills[skill_id]["version"] = ver
        self.skills[skill_id]["ast_sig"] = sig
        self.skills[skill_id]["verified"] = True
        self.ehg_edges.append({
            "src": parent_id or (f"{skill_id}@v{ver - 1}" if ver > 1 else None),
            "dst": f"{skill_id}@v{ver}",
            "edge_kind": eff_edge,
            "scope": str(scope or "general"),
        })
        return {**res, "action": "update" if ver > 1 else "create", "version": ver, "scope": str(scope or "general"), "verified": True}

    def retrieve_scoped_skills(self, *, domain: Optional[str] = None, scope: str = "general", top_k: int = 5) -> List[Dict[str, Any]]:
        """Retrieve only verified skills matching `general` or the exact `scope` (prevents cross-repo contamination)."""
        return [
            r for r in self.top_skills(domain=domain, top_k=top_k * 2, scope=scope)
            if r.get("verified", True)
        ][:top_k]

    def govern_experience_card(
        self,
        card_id: str,
        *,
        scope: str = "general",
        root_cause: str,
        edit_schema: str,
        validation_cue: str = "",
        symbols: Sequence[str] = (),
        verified_fail_to_pass: bool = True,
    ) -> Dict[str, Any]:
        """MemGovern (arXiv:2601.06789): standardize raw repair traces into governed Experience Cards."""
        if not verified_fail_to_pass:
            return {"card_id": card_id, "admitted": False, "reason": "unverified", "weights": 0}
        toks = sorted({t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,}", f"{root_cause} {edit_schema} {' '.join(str(s) for s in symbols)}")})
        card = {
            "card_id": str(card_id),
            "scope": str(scope or "general"),
            "root_cause": str(root_cause),
            "edit_schema": str(edit_schema),
            "validation_cue": str(validation_cue),
            "tokens": toks,
            "verified": True,
        }
        self.experience_cards[str(card_id)] = card
        return {**card, "admitted": True, "total_cards": len(self.experience_cards), "weights": 0}

    def retrieve_experience_cards(self, query: str, *, scope: str = "general", top_k: int = 5) -> List[Dict[str, Any]]:
        """Logic-driven retrieval of scope-constrained MemGovern Experience Cards."""
        q_toks = {t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,}", str(query or ""))}
        scored: List[Tuple[float, Dict[str, Any]]] = []
        for card in self.experience_cards.values():
            if card["scope"] not in ("general", scope):
                continue
            ov = len(q_toks & set(card["tokens"]))
            if ov > 0 or not q_toks:
                scored.append((ov + (0.5 if card["scope"] == scope else 0.0), card))
        scored.sort(key=lambda item: -item[0])
        return [c for _, c in scored[:top_k]]

