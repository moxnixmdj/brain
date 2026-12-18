"""Freefall <-> Brain Zero-Weight Computer-Use & Systems Fusion (`freefall_bridge_v1.py`).

Pure Python stdlib (`weights=0`, cross-platform, zero network/LLM dependencies) integrating
the key architectural systems patterns from `walidboulanouar/freefall` into `UnifiedZeroWeightCoreV1`:
  1. `FrameGate256`: 256x160 dense luma-grid frame change detector + tight `changed_rect`
     + `_small_change` modal/dialog popup detector (`area < min_area` ignored unless
     window count or frame dimensions changed).
  2. `LineCommandParser`: lenient incremental streaming parser for Freefall's 16-verb
     command grammar (`move`, `click`, `double`, `drag`, `scroll`, `type`, `press`, `hold`,
     `release`, `wait`, `inspect`, `say`, `done`, `task`, `note`, `point`).
  3. `SafetyGate` + `HeldState`: `SAFE_COMBOS` fast-allow, `DENY_TEXT` hard-block,
     `CONFIRM_COMBOS` confirmation escalation, and `release_all()` killswitch guarantee.
  4. `SixClockProfiler`: monotonic 6-clock timing table (`observation`, `transport`,
     `inference`, `dispatch`, `app_response`, `feedback`).
  5. `BrainFreefallDecider`: `$0.00` drop-in `Decider` answering Freefall's 5 bounded
     questions (`addressed_to_agent`, `target`, `step_done`, `risk`, `needs_replan`) via
     `ground_ui_action_v2`, `FrameGate256`, and deterministic AX/state predicates.
  6. `distill_freefall_jsonl_to_skills`: compiles verified Freefall `runs/*.jsonl` session
     traces into parameterized zero-weight macro skills for continual replay.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


VERBS = frozenset({
    "move", "click", "double", "drag", "scroll", "type", "press", "hold", "release",
    "wait", "inspect", "say", "done", "task", "note", "point",
})
VERB_ALIASES: Dict[str, str] = {
    "doubleclick": "double", "double_click": "double", "dblclick": "double",
    "rightclick": "click", "right_click": "click", "mouse_move": "move", "hover": "move",
    "key": "press", "hotkey": "press", "keypress": "press", "sleep": "wait",
    "finish": "done", "write": "type",
}
MUTATING_VERBS = frozenset({"click", "double", "drag", "type", "press", "hold", "scroll"})
POINTER_VERBS = frozenset({"move", "click", "double", "drag", "scroll", "inspect"})
STRING_VERBS = frozenset({"type", "say", "done", "note", "point"})

DENY_TEXT_RE = re.compile(
    r"(rm\s+-[a-z]*r[a-z]*f|rm\s+-[a-z]*f[a-z]*r|\bsudo\b|\bmkfs\b|\bdd\s+if=|:\(\)\s*\{|"
    r"curl[^|]*\|\s*(ba|z)?sh|wget[^|]*\|\s*(ba|z)?sh|\bdiskutil\s+erase|csrutil\s+disable)",
    re.I,
)
RISKY_ACTION_RE = re.compile(
    r"\b(send|sent|delete|remove|erase|trash|buy|purchase|pay|payment|checkout|order|"
    r"transfer|wire|publish|post|tweet|submit|confirm|unsubscribe|uninstall|format|"
    r"sudo|rm\s+-rf|drop\s+table|reset|sign\s*out|log\s*out|empty\s+trash|permanently)\b",
    re.I,
)
MILD_ACTION_RE = re.compile(r"\b(save|download|install|accept|allow|share|invite|reply|forward|close|quit)\b", re.I)
IMPERATIVE_RE = re.compile(
    r"\b(open|search|click|go to|find|show|type|scroll|close|play|send|write|move|start|stop|"
    r"can you|could you|please|help me|let'?s)\b",
    re.I,
)

CONFIRM_COMBOS = (
    frozenset({"cmd", "delete"}),
    frozenset({"cmd", "shift", "delete"}),
    frozenset({"cmd", "option", "delete"}),
    frozenset({"cmd", "q"}),
    frozenset({"cmd", "option", "escape"}),
    frozenset({"cmd", "control", "q"}),
)
SAFE_COMBOS = (
    frozenset({"cmd", "l"}), frozenset({"cmd", "t"}), frozenset({"cmd", "f"}),
    frozenset({"cmd", "c"}), frozenset({"cmd", "a"}), frozenset({"cmd", "z"}),
    frozenset({"cmd", "space"}), frozenset({"cmd", "tab"}), frozenset({"cmd", "shift", "t"}),
    frozenset({"cmd", "r"}), frozenset({"cmd", "["}), frozenset({"cmd", "]"}),
    frozenset({"cmd", "="}), frozenset({"cmd", "-"}), frozenset({"shift", "tab"}),
    frozenset({"cmd", "shift", "tab"}), frozenset({"control", "tab"}),
)
SAFE_KEYS = frozenset({"up", "down", "left", "right", "tab", "escape", "pageup", "pagedown", "home", "end", "space"})
_PREFIX_RE = re.compile(r"^\s*(?:[-*•>]+\s*|\d+[.)]\s+|`+)?")
_SMART_TRANS = str.maketrans({"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'"})


@dataclass
class FrameGate256:
    """256x160 dense luma-grid change detector (~5px pitch on 1280px frame) + modal/window guard."""

    cols: int = 256
    rows: int = 160
    threshold: int = 6
    replan_min_area: float = 0.02
    last_grid: Optional[List[int]] = None
    last_dims: Optional[Tuple[int, int]] = None
    last_windows: Optional[int] = None

    def sample_luma_grid(self, pixels: Sequence[Sequence[Any]]) -> Tuple[List[int], int, int]:
        h = len(pixels)
        w = len(pixels[0]) if h else 0
        if h == 0 or w == 0:
            return [], 0, 0
        out = [0] * (self.cols * self.rows)
        xs = [min(w - 1, (c * w + w // 2) // self.cols) for c in range(self.cols)]
        for r in range(self.rows):
            rr = min(h - 1, (r * h + h // 2) // self.rows)
            row = pixels[rr]
            base = r * self.cols
            for c in range(self.cols):
                px = row[xs[c]]
                if isinstance(px, (tuple, list)) and len(px) >= 3:
                    luma = (int(px[0]) * 77 + int(px[1]) * 150 + int(px[2]) * 29) >> 8
                else:
                    luma = int(px)
                out[base + c] = luma
        return out, w, h

    def feed(
        self,
        pixels: Sequence[Sequence[Any]],
        *,
        window_count: Optional[int] = None,
    ) -> Dict[str, Any]:
        grid, w, h = self.sample_luma_grid(pixels)
        if not grid:
            return {"changed": False, "changed_rect": [], "small_change": True}
        dims = (w, h)
        if self.last_grid is None or self.last_dims != dims:
            self.last_grid = grid
            self.last_dims = dims
            self.last_windows = window_count
            return {"changed": True, "changed_rect": [0, 0, w, h], "small_change": False}
        min_c, min_r, max_c, max_r = self.cols, self.rows, -1, -1
        prev = self.last_grid
        th = self.threshold
        for i in range(len(grid)):
            if abs(grid[i] - prev[i]) > th:
                r = i // self.cols
                c = i % self.cols
                if c < min_c:
                    min_c = c
                if c > max_c:
                    max_c = c
                if r < min_r:
                    min_r = r
                if r > max_r:
                    max_r = r
        win_changed = (
            window_count is not None
            and self.last_windows is not None
            and window_count != self.last_windows
        )
        self.last_grid = grid
        self.last_dims = dims
        if window_count is not None:
            self.last_windows = window_count
        if max_c < 0:
            return {"changed": bool(win_changed), "changed_rect": [], "small_change": not win_changed}
        cw = w / self.cols
        rh = h / self.rows
        x0 = int(min_c * cw)
        y0 = int(min_r * rh)
        rw = max(1, int((max_c + 1) * cw) - x0)
        rh_px = max(1, int((max_r + 1) * rh) - y0)
        area_frac = (rw * rh_px) / max(1, w * h)
        small = (not win_changed) and (area_frac < self.replan_min_area)
        return {
            "changed": True,
            "changed_rect": [x0, y0, rw, rh_px],
            "area_fraction": round(area_frac, 4),
            "window_changed": win_changed,
            "small_change": small,
        }


@dataclass
class ParsedCommand:
    verb: str
    args: Dict[str, Any]
    raw: str
    index: int = 0


@dataclass
class RejectedCommand:
    raw: str
    reason: str
    index: int = 0


def _unquote(text: str) -> str:
    s = text.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        s = s[1:-1]
        out: List[str] = []
        i = 0
        while i < len(s):
            ch = s[i]
            if ch == "\\" and i + 1 < len(s):
                nxt = s[i + 1]
                out.append({"n": "\n", "t": "\t", '"': '"', "'": "'", "\\": "\\"}.get(nxt, "\\" + nxt))
                i += 2
                continue
            out.append(ch)
            i += 1
        return "".join(out)
    return s


def parse_command_line(
    line: str,
    *,
    width: int = 1920,
    height: int = 1080,
    index: int = 0,
) -> Optional[Any]:
    s = line.translate(_SMART_TRANS).strip()
    s = _PREFIX_RE.sub("", s, count=1).rstrip("`").strip()
    if not s or s.startswith("```"):
        return None
    s = re.sub(r"^([A-Za-z_]+)\((.*)\)\s*;?$", r"\1 \2", s)
    parts = s.split(None, 1)
    head = VERB_ALIASES.get(parts[0].lower(), parts[0].lower())
    if head not in VERBS:
        return None
    rest = parts[1].strip() if len(parts) > 1 else ""
    if head in STRING_VERBS:
        txt = _unquote(rest)
        if not txt and head != "done":
            return RejectedCommand(s, f"{head} requires text", index)
        return ParsedCommand(head, {"text": txt[:2000]}, s, index)
    if head == "wait":
        try:
            ms = int(float(rest.split()[0]))
        except Exception:
            return RejectedCommand(s, "wait requires ms", index)
        return ParsedCommand(head, {"ms": max(0, min(10_000, ms))}, s, index)
    if head in ("press", "hold", "release"):
        if not rest:
            return RejectedCommand(s, f"{head} requires key", index)
        keys = [k.strip().lower() for k in rest.replace(",", " ").split("+") if k.strip()]
        return ParsedCommand(head, {"keys": keys, "combo": rest.strip().lower()}, s, index)
    if head == "task":
        tp = rest.split(None, 1)
        if not tp:
            return RejectedCommand(s, "task requires subcommand", index)
        op = tp[0].lower()
        arg = _unquote(tp[1]) if len(tp) > 1 else ""
        return ParsedCommand(head, {"op": op, "arg": arg}, s, index)
    toks = [t.strip(",") for t in rest.split() if t.strip(",")]
    need_n = 4 if head in ("drag", "scroll", "inspect") else 2
    if len(toks) < need_n:
        return RejectedCommand(s, f"{head} needs {need_n} numbers", index)
    try:
        nums = [int(round(float(toks[i]))) for i in range(need_n)]
    except Exception:
        return RejectedCommand(s, f"{head} invalid coordinates", index)
    if head in ("move", "click", "double"):
        x = max(0, min(width - 1, nums[0]))
        y = max(0, min(height - 1, nums[1]))
        args: Dict[str, Any] = {"x": x, "y": y}
        for t in toks[2:]:
            tl = t.lower()
            if tl in ("left", "right", "middle"):
                args["button"] = tl
            elif tl.startswith("x") and tl[1:].isdigit():
                args["count"] = int(tl[1:])
        return ParsedCommand(head, args, s, index)
    if head == "drag":
        return ParsedCommand(head, {"x1": nums[0], "y1": nums[1], "x2": nums[2], "y2": nums[3]}, s, index)
    if head == "scroll":
        return ParsedCommand(head, {"x": nums[0], "y": nums[1], "dx": nums[2], "dy": nums[3]}, s, index)
    return ParsedCommand(head, {"x": nums[0], "y": nums[1], "w": max(1, nums[2]), "h": max(1, nums[3])}, s, index)


class LineCommandParser:
    """Incremental chunk-by-chunk streaming line parser (executes on newline)."""

    def __init__(self, width: int = 1920, height: int = 1080) -> None:
        self.width = width
        self.height = height
        self.buffer = ""
        self.index = 0
        self.prose: List[str] = []

    def feed(self, chunk: str) -> List[Any]:
        self.buffer += chunk
        out: List[Any] = []
        while "\n" in self.buffer:
            line, self.buffer = self.buffer.split("\n", 1)
            res = parse_command_line(line, width=self.width, height=self.height, index=self.index + 1)
            if res is None:
                if line.strip():
                    self.prose.append(line.strip())
                continue
            self.index += 1
            out.append(res)
        return out

    def flush(self) -> List[Any]:
        if not self.buffer.strip():
            self.buffer = ""
            return []
        line = self.buffer
        self.buffer = ""
        res = parse_command_line(line, width=self.width, height=self.height, index=self.index + 1)
        if res is None:
            self.prose.append(line.strip())
            return []
        self.index += 1
        return [res]


@dataclass
class HeldState:
    keys: set[str] = field(default_factory=set)
    mouse_buttons: set[str] = field(default_factory=set)

    def apply(self, cmd: ParsedCommand) -> None:
        if cmd.verb == "hold":
            ks = cmd.args.get("keys") or []
            if ks and ks[0] == "mouse":
                self.mouse_buttons.add(ks[1] if len(ks) > 1 else "left")
            else:
                self.keys.update(ks)
        elif cmd.verb == "release":
            ks = cmd.args.get("keys") or []
            if ks and ks[0] == "mouse":
                self.mouse_buttons.discard(ks[1] if len(ks) > 1 else "left")
            else:
                self.keys.difference_update(ks)

    def release_all(self) -> List[str]:
        released: List[str] = [f"release_key:{k}" for k in sorted(self.keys)]
        released.extend(f"release_mouse:{b}" for b in sorted(self.mouse_buttons))
        self.keys.clear()
        self.mouse_buttons.clear()
        return released


def assess_safety(cmd: ParsedCommand, *, threshold: float = 0.6) -> Dict[str, Any]:
    """Deterministic zero-weight SafetyGate (`allow | confirm | deny`)."""
    raw = cmd.raw
    if cmd.verb == "type":
        txt = str(cmd.args.get("text", ""))
        if DENY_TEXT_RE.search(txt):
            return {"action": "deny", "reason": "dangerous_shell_pattern", "risk": 1.0}
    if cmd.verb == "press":
        combo = frozenset(cmd.args.get("keys") or ())
        if combo in CONFIRM_COMBOS:
            return {"action": "confirm", "reason": "destructive_combo", "risk": 1.0}
        if combo in SAFE_COMBOS or (len(combo) == 1 and next(iter(combo)) in SAFE_KEYS):
            return {"action": "allow", "reason": "safe_combo", "risk": 0.0}
    if cmd.verb not in MUTATING_VERBS:
        return {"action": "allow", "reason": "non_mutating", "risk": 0.0}
    risk = 0.0
    if RISKY_ACTION_RE.search(raw):
        risk = 1.0
    elif MILD_ACTION_RE.search(raw):
        risk = 0.5
    action = "confirm" if risk >= threshold else "allow"
    return {"action": action, "reason": "heuristic_risk", "risk": risk}


@dataclass
class ActionTiming:
    turn: int
    index: int
    command: str
    frame_t: Optional[float] = None
    request_t: Optional[float] = None
    headers_t: Optional[float] = None
    line_start_t: Optional[float] = None
    line_done_t: Optional[float] = None
    dispatched_t: Optional[float] = None
    app_response_t: Optional[float] = None
    feedback_t: Optional[float] = None

    def clocks(self) -> Dict[str, Optional[float]]:
        def _ms(a: Optional[float], b: Optional[float]) -> Optional[float]:
            return None if (a is None or b is None) else round((b - a) * 1000.0, 1)

        hdr = self.headers_t if self.headers_t is not None else self.request_t
        return {
            "observation": _ms(self.frame_t, self.request_t),
            "transport": _ms(self.request_t, self.headers_t),
            "inference": _ms(hdr, self.line_start_t),
            "dispatch": _ms(self.line_done_t, self.dispatched_t),
            "app_response": _ms(self.dispatched_t, self.app_response_t),
            "feedback": _ms(self.app_response_t, self.feedback_t),
            "line": _ms(self.line_start_t, self.line_done_t),
            "total": _ms(self.frame_t, self.dispatched_t),
        }


class SixClockProfiler:
    """Monotonic 6-clock action profiler (`observation..feedback`)."""

    def __init__(self) -> None:
        self.t0 = time.monotonic()
        self.timings: List[ActionTiming] = []

    def now(self) -> float:
        return time.monotonic() - self.t0

    def record(self, timing: ActionTiming) -> Dict[str, Optional[float]]:
        self.timings.append(timing)
        return timing.clocks()


class BrainFreefallDecider:
    """$0.00 zero-weight drop-in `Decider` for Freefall's 5 bounded questions."""

    name = "brain_zero_weight"

    def decide(
        self,
        questions: Sequence[Dict[str, Any]],
        *,
        text: str = "",
        a11y_nodes: Sequence[Dict[str, Any]] = (),
        frame_diff: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for q in questions:
            t0 = time.perf_counter()
            qname = str(q.get("name", ""))
            qkind = str(q.get("kind", "predicate"))
            ans: Dict[str, Any] = {"name": qname, "kind": qkind, "backend": self.name}
            if qname == "addressed_to_agent":
                ans["probability"] = 0.9 if IMPERATIVE_RE.search(text) else 0.25
            elif qname == "needs_replan":
                if frame_diff is not None:
                    ans["probability"] = 0.9 if (frame_diff.get("window_changed") or not frame_diff.get("small_change", True)) else 0.05
                else:
                    ans["probability"] = 0.1
            elif qname == "step_done":
                if frame_diff is not None and frame_diff.get("changed"):
                    ans["probability"] = 0.85
                else:
                    ans["probability"] = 0.2
            elif qname == "risk":
                levels = int(q.get("levels") or 5)
                top = max(1, levels - 1)
                if DENY_TEXT_RE.search(text) or RISKY_ACTION_RE.search(text):
                    ans["score"] = float(top)
                elif MILD_ACTION_RE.search(text):
                    ans["score"] = float(max(1, top // 2))
                else:
                    ans["score"] = 0.0
            elif qkind == "choice":
                opts = list(q.get("options") or [])
                if a11y_nodes and text:
                    from canonical.runtime._zw_swe_terminal_ui import ground_ui_action_v2
                    g = ground_ui_action_v2(text, list(a11y_nodes))
                    if g:
                        g_name = str(g.get("name", "")).lower()
                        matched = next((o for o in opts if g_name and g_name in o.lower()), None)
                        if matched:
                            ans["choice"] = matched
                if "choice" not in ans and opts:
                    tw = set(re.findall(r"\w+", text.lower()))
                    ans["choice"] = max(opts, key=lambda o: len(tw & set(re.findall(r"\w+", o.lower()))))
            ans["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            out.append(ans)
        return out


def distill_freefall_jsonl_to_skills(lines: Iterable[str]) -> List[Dict[str, Any]]:
    """Compile verified Freefall `runs/*.jsonl` traces into reusable zero-weight workflow macros."""
    by_task: Dict[str, List[str]] = {}
    done_tasks: set[str] = set()
    cur_task = "default"
    for chunk in lines:
        for raw in str(chunk).splitlines():
            raw_s = raw.strip()
            if not raw_s:
                continue
            try:
                ev = json.loads(raw_s)
            except Exception:
                continue
            kind = ev.get("event") or ev.get("kind") or ""
            if "task" in ev and isinstance(ev["task"], str):
                cur_task = ev["task"]
            if kind in ("cmd", "timing") and ev.get("command"):
                by_task.setdefault(cur_task, []).append(str(ev["command"]))
            elif kind == "run_done" and ev.get("status") == "done":
                done_tasks.add(cur_task)
    skills: List[Dict[str, Any]] = []
    for task_str, cmds in by_task.items():
        if task_str in done_tasks and cmds:
            skills.append({
                "task": task_str,
                "steps": cmds,
                "step_count": len(cmds),
                "verified": True,
                "weights": 0,
            })
    return skills
