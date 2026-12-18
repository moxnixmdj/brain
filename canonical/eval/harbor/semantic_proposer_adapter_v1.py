"""Zero-dependency OpenAI-compatible semantic proposer adapter for Brain's CoW/Container verifier.

Plug into ``solve_with_verified_proposer`` or Harbor ``CausalEngineAgent`` via:
    export BRAIN_PROPOSER_SPEC="canonical.eval.harbor.semantic_proposer_adapter_v1:propose_from_env"
    export BRAIN_LLM_BASE_URL="http://127.0.0.1:8000/v1"   # or OpenAI / OpenRouter / Ollama / vLLM
    export BRAIN_LLM_MODEL="qwen2.5-coder:32b"
    export BRAIN_LLM_API_KEY="..."                          # optional for local endpoints

Supports bounded multi-turn refinement (`round`, `attempt_history`, `inspected_files`,
`grep_results`) while keeping every edit strictly untrusted until verified by
``UnifiedFastSpine.solve_with_verified_proposer`` (CoW / ContainerExecBridge + neighbor gate).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any, Mapping, Sequence


SCHEMA = "BRAIN_SEMANTIC_PROPOSER_ADAPTER_V1"

_SYSTEM_PROMPT = (
    "You are a surgical software repair proposer inside a verified fail-closed CoW/Container loop. "
    "Given an issue description, localized source excerpts, test excerpts, failing probe output, "
    "and any prior-round verification feedback, emit 1 to 3 minimal repair candidates in JSON.\n"
    "Required JSON schema (no prose outside JSON):\n"
    "{\n"
    '  "inspect_files": ["optional/rel/path.py"],\n'
    '  "grep_query": "optional symbol or pattern to search before/while editing",\n'
    '  "candidates": [\n'
    "    {\n"
    '      "search_replace": [{"file": "rel/path.ext", "old": "exact existing lines", "new": "fixed lines"}],\n'
    '      "repro_test": "optional standalone test code that fails before and passes after"\n'
    "    }\n"
    "  ]\n"
    "}\n"
    "Alternatively each candidate may use `unified_diff` (standard unified diff string) or `patched_files`. "
    "If you only need more context before editing, you may return `inspect_files` / `grep_query` with an empty `candidates` list."
)


def build_prompt_messages(ctx: Mapping[str, Any], *, max_candidates: int = 3) -> list[dict[str, str]]:
    issue_text = str(ctx.get("issue_text") or "")[:4000]
    language = str(ctx.get("language") or "unknown")
    loc_files = list(ctx.get("localized_files") or ())[:6]
    test_files = list(ctx.get("test_files") or ())[:6]
    loc_funcs = list(ctx.get("localized_functions") or ())[:6]
    file_excerpts = ctx.get("file_excerpts") or {}
    test_excerpts = ctx.get("test_excerpts") or {}
    inspected_files = ctx.get("inspected_files") or {}
    grep_results = list(ctx.get("grep_results") or ())[:20]
    attempt_history = list(ctx.get("attempt_history") or ())[-6:]
    failure_probe = str(ctx.get("failure_probe") or "")[:3000]
    repograph_slice = ctx.get("repograph_slice") or {}
    jit_symbols = list(ctx.get("jit_symbols") or ())[:8]
    ast_idioms = list(ctx.get("ast_idioms") or ())[:8]
    recalled_skills = list(ctx.get("recalled_skills") or ())[:6]
    round_num = int(ctx.get("round") or 1)
    max_rounds = int(ctx.get("max_rounds") or 1)

    parts = [
        f"Language: {language} | Round: {round_num}/{max_rounds}",
        f"Candidate budget: up to {max(1, min(6, int(max_candidates)))} distinct minimal patches.",
        f"Localized files: {json.dumps(loc_files)}",
        f"Localized functions/symbols: {json.dumps(loc_funcs)}",
        f"Test files: {json.dumps(test_files)}",
        "",
        "## Issue Description",
        issue_text,
    ]
    if isinstance(repograph_slice, Mapping) and (repograph_slice.get("ego_nodes") or repograph_slice.get("def_use_lines")):
        parts.append("")
        parts.append("## RepoGraph Causal Ego-Slice & Def-Use Lines")
        for _nd in list(repograph_slice.get("ego_nodes") or ())[:12]:
            if isinstance(_nd, Mapping):
                parts.append(
                    f"- [hop={_nd.get('hop', 0)}] {_nd.get('file')}:{_nd.get('lineno')}-{_nd.get('end_lineno')} "
                    f"{_nd.get('kind')} {_nd.get('name')} {_nd.get('signature', '')}"
                )
        _du_map = repograph_slice.get("def_use_lines") or {}
        if isinstance(_du_map, Mapping) and _du_map:
            parts.append(f"Def-Use active lines: {json.dumps(dict(_du_map))}")
    if jit_symbols:
        parts.append("")
        parts.append("## JIT Repo Grammar Symbols")
        for _js in jit_symbols:
            if isinstance(_js, Mapping):
                parts.append(f"- {_js.get('module')}.{_js.get('qualname')}({_js.get('params', [])}) line {_js.get('lineno')}")
    if ast_idioms:
        parts.append("")
        parts.append("## Repo-Local AST Idioms")
        parts.extend(f"- {str(id_s)[:120]}" for id_s in ast_idioms)
    if recalled_skills:
        parts.append("")
        parts.append("## Recalled Episodic & Distilled Skills (MemRL)")
        for _sk in recalled_skills:
            if isinstance(_sk, Mapping):
                parts.append(f"- [q={_sk.get('q', 0)}] {str(_sk.get('experience') or '')[:180]}")
    if failure_probe:
        parts.extend(["", "## Observed Failing Probe", failure_probe])
    if attempt_history:
        parts.append("")
        parts.append("## Prior Attempt Verification Feedback (Fix These Failure Causes)")
        for idx, att in enumerate(attempt_history, 1):
            if isinstance(att, Mapping):
                bucket = str(att.get("loss_bucket") or "FAILED")
                detail = str(att.get("detail") or "")[:1200]
                files = list(att.get("files") or ())
                parts.append(f"Attempt {idx} [{bucket}] files={json.dumps(files)}: {detail}")
    if isinstance(file_excerpts, Mapping) and file_excerpts:
        parts.append("")
        parts.append("## Source File Excerpts")
        for path, snippet in list(file_excerpts.items())[:4]:
            parts.append(f"### {path}\n```\n{str(snippet)[:4500]}\n```")
    if isinstance(inspected_files, Mapping) and inspected_files:
        parts.append("")
        parts.append("## Requested Inspected Files")
        for path, snippet in list(inspected_files.items())[:4]:
            parts.append(f"### {path}\n```\n{str(snippet)[:4500]}\n```")
    if grep_results:
        parts.append("")
        parts.append("## Repo Grep Results")
        parts.extend(str(line)[:240] for line in grep_results[:20])
    if isinstance(test_excerpts, Mapping) and test_excerpts:
        parts.append("")
        parts.append("## Test Excerpts")
        for path, snippet in list(test_excerpts.items())[:2]:
            parts.append(f"### {path}\n```\n{str(snippet)[:3000]}\n```")
    return [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(parts)},
    ]


def parse_proposer_response(raw_text: str) -> list[dict[str, Any]]:
    """Parse model output into candidate dicts compatible with ``solve_with_verified_proposer``."""
    text = str(raw_text or "").strip()
    if not text:
        return []

    json_candidates: list[str] = [text]
    for m in re.finditer(r"```(?:json)?\s*([\s\S]*?)```", text, flags=re.IGNORECASE):
        json_candidates.insert(0, m.group(1).strip())

    for blob in json_candidates:
        try:
            obj = json.loads(blob)
        except Exception:
            continue
        top_inspect: list[str] = []
        top_grep = ""
        items: Sequence[Any]
        if isinstance(obj, Mapping):
            if isinstance(obj.get("inspect_files"), Sequence) and not isinstance(obj.get("inspect_files"), (str, bytes)):
                top_inspect = [str(x).strip() for x in obj["inspect_files"] if str(x).strip()][:4]
            if isinstance(obj.get("grep_query"), str) and obj["grep_query"].strip():
                top_grep = obj["grep_query"].strip()[:120]
            if isinstance(obj.get("candidates"), Sequence):
                items = obj["candidates"]
            else:
                items = [obj]
        elif isinstance(obj, Sequence) and not isinstance(obj, (str, bytes)):
            items = obj
        else:
            continue
        out: list[dict[str, Any]] = []
        for it in items:
            if not isinstance(it, Mapping):
                continue
            cand: dict[str, Any] = {}
            if isinstance(it.get("patched_files"), Mapping) and it["patched_files"]:
                cand["patched_files"] = {str(k): str(v) for k, v in it["patched_files"].items()}
            if isinstance(it.get("search_replace"), Sequence) and not isinstance(it.get("search_replace"), (str, bytes)):
                cand["search_replace"] = [dict(sr) for sr in it["search_replace"] if isinstance(sr, Mapping)]
            if isinstance(it.get("unified_diff"), str) and "@@" in it["unified_diff"]:
                cand["unified_diff"] = it["unified_diff"]
            elif isinstance(it.get("patch"), str) and "@@" in it["patch"]:
                cand["unified_diff"] = it["patch"]
            if it.get("repro_test"):
                cand["repro_test"] = str(it["repro_test"])
            if isinstance(it.get("inspect_files"), Sequence) and not isinstance(it.get("inspect_files"), (str, bytes)):
                cand["inspect_files"] = [str(x).strip() for x in it["inspect_files"] if str(x).strip()][:4]
            if isinstance(it.get("grep_query"), str) and it["grep_query"].strip():
                cand["grep_query"] = it["grep_query"].strip()[:120]
            if any(k in cand for k in ("patched_files", "search_replace", "unified_diff", "inspect_files", "grep_query")):
                out.append(cand)
        if not out and (top_inspect or top_grep):
            req: dict[str, Any] = {}
            if top_inspect:
                req["inspect_files"] = top_inspect
            if top_grep:
                req["grep_query"] = top_grep
            return [req]
        if out:
            if top_inspect and "inspect_files" not in out[0]:
                out[0]["inspect_files"] = top_inspect
            if top_grep and "grep_query" not in out[0]:
                out[0]["grep_query"] = top_grep
            return out

    # Fallback: extract ```diff fenced blocks or raw unified diff
    diffs = [m.group(1).strip() for m in re.finditer(r"```(?:diff|patch)\s*([\s\S]*?)```", text, flags=re.IGNORECASE)]
    if not diffs and "@@" in text and "+++" in text:
        diffs = [text]
    return [{"unified_diff": d} for d in diffs if "@@" in d and "+++" in d]


def call_openai_compatible_proposer(
    ctx: Mapping[str, Any],
    *,
    base_url: str,
    model: str,
    api_key: str = "",
    timeout_s: float = 45.0,
    temperature: float = 0.2,
    max_candidates: int = 3,
) -> list[dict[str, Any]]:
    endpoint = base_url.rstrip("/")
    if not endpoint.endswith("/chat/completions"):
        endpoint = f"{endpoint}/chat/completions"
    payload = {
        "model": model,
        "messages": build_prompt_messages(ctx, max_candidates=max_candidates),
        "temperature": float(temperature),
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=float(timeout_s)) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return []
    choices = body.get("choices") if isinstance(body, Mapping) else None
    if not isinstance(choices, Sequence) or not choices:
        return []
    msg = choices[0].get("message") if isinstance(choices[0], Mapping) else None
    content = str((msg or {}).get("content") or "") if isinstance(msg, Mapping) else ""
    return parse_proposer_response(content)[: max(1, int(max_candidates))]


def propose_from_env(ctx: Mapping[str, Any]) -> list[dict[str, Any]]:
    """Standard ``BRAIN_PROPOSER_SPEC`` entry point configured via environment variables."""
    model = (os.environ.get("BRAIN_LLM_MODEL") or os.environ.get("OPENAI_MODEL") or "").strip()
    if not model:
        return []
    base_url = (
        os.environ.get("BRAIN_LLM_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "http://127.0.0.1:8000/v1"
    ).strip()
    api_key = (
        os.environ.get("BRAIN_LLM_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
        or ""
    ).strip()
    try:
        timeout_s = float(os.environ.get("BRAIN_LLM_TIMEOUT_S", "45"))
    except ValueError:
        timeout_s = 45.0
    try:
        temperature = float(os.environ.get("BRAIN_LLM_TEMPERATURE", "0.2"))
    except ValueError:
        temperature = 0.2
    try:
        max_candidates = int(os.environ.get("BRAIN_LLM_CANDIDATES", "3"))
    except ValueError:
        max_candidates = 3
    return call_openai_compatible_proposer(
        ctx,
        base_url=base_url,
        model=model,
        api_key=api_key,
        timeout_s=timeout_s,
        temperature=temperature,
        max_candidates=max_candidates,
    )
