"""Zero-Model OSWorld 2.1 Policy Provider for BrainOSWorldAgentV8 (0 Neural Weights, 0 VLMs).

Wires Project Brain's pure-canvas framebuffer perception (`extract_canvas_regions` /
`diff_framebuffers`), accessibility-tree parsing, and persistent `ExternalCausalLawStore`
directly into `BrainOSWorldAgentV8`:
  1. Pure-stdlib PNG RGB/RGBA decoder (zero PIL/numpy/torch dependency) with stride
     downsampling + exact screen-coordinate rescaling;
  2. Multi-modal deterministic targeting: External L2 memory recall -> A11y tree -> pure-canvas
     foreground widget tomography (works even when `accessibility_tree` is completely absent!);
  3. Live differential visual tomography: compares consecutive screenshots to learn causal
     GUI transitions into `ExternalCausalLawStore` and prune no-op coordinates;
  4. Strict `PROJECT_BRAIN_OSWORLD_V21_GUI_GOAL_EVIDENCE_V1` receipt generation so
     `BrainOSWorldAgentV8` ONLY accepts `DONE` on independently verified current-state evidence.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import struct
import xml.etree.ElementTree as ET
import zlib
from typing import Any, Callable, Mapping, Sequence

from canonical.swe_kernel import universal_computer_agent_v1 as uca

SCHEMA = "PROJECT_BRAIN_OSWORLD_V21_ZERO_MODEL_POLICY_V1"
GOAL_EVIDENCE_SCHEMA = "PROJECT_BRAIN_OSWORLD_V21_GUI_GOAL_EVIDENCE_V1"
PRODUCER_MODEL_CALLS = 0


def encode_rgb_to_png(rgb_grid: Sequence[Sequence[tuple[int, int, int]]]) -> bytes:
    """Pure-stdlib 8-bit RGB PNG encoder (for deterministic synthetic screenshots & testing)."""
    height = len(rgb_grid)
    width = len(rgb_grid[0]) if height else 0

    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw_rows = bytearray()
    for row in rgb_grid:
        raw_rows.append(0)  # Filter type 0 (None)
        for r, g, b in row:
            raw_rows.extend((int(r) & 0xFF, int(g) & 0xFF, int(b) & 0xFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(bytes(raw_rows), level=6))
        + _chunk(b"IEND", b"")
    )


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png_to_rgb(
    png_bytes: bytes, *, max_dim: int = 160
) -> tuple[list[list[tuple[int, int, int]]], int, int, float, float]:
    """Pure-stdlib 8-bit RGB/RGBA/Grayscale PNG decoder with optional stride downsampling.

    Returns `(rgb_grid, orig_width, orig_height, scale_x, scale_y)` where screen coordinate
    `(x_screen, y_screen) = (int(cx * scale_x), int(cy * scale_y))`.
    """
    if len(png_bytes) < 24 or not png_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return [], 0, 0, 1.0, 1.0
    pos = 8
    width = height = bit_depth = color_type = 0
    idat_parts: list[bytes] = []
    while pos + 8 <= len(png_bytes):
        length, ctype = struct.unpack(">I4s", png_bytes[pos : pos + 8])
        data = png_bytes[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR" and len(data) >= 13:
            width, height, bit_depth, color_type = struct.unpack(">IIBB", data[:10])
        elif ctype == b"IDAT":
            idat_parts.append(data)
        elif ctype == b"IEND":
            break

    if width <= 0 or height <= 0 or bit_depth != 8 or color_type not in (0, 2, 6):
        return [], width, height, 1.0, 1.0

    bpp = {0: 1, 2: 3, 6: 4}[color_type]
    stride = width * bpp
    raw = zlib.decompress(b"".join(idat_parts))
    if len(raw) < height * (1 + stride):
        return [], width, height, 1.0, 1.0

    # Reconstruct scanlines (PNG filters 0..4)
    recon = bytearray(height * stride)
    for y in range(height):
        f_type = raw[y * (1 + stride)]
        row_in = raw[y * (1 + stride) + 1 : (y + 1) * (1 + stride)]
        row_off = y * stride
        prev_off = (y - 1) * stride
        for i in range(stride):
            x_val = row_in[i]
            a = recon[row_off + i - bpp] if i >= bpp else 0
            b = recon[prev_off + i] if y > 0 else 0
            c = recon[prev_off + i - bpp] if (y > 0 and i >= bpp) else 0
            if f_type == 0:
                v = x_val
            elif f_type == 1:
                v = (x_val + a) & 0xFF
            elif f_type == 2:
                v = (x_val + b) & 0xFF
            elif f_type == 3:
                v = (x_val + ((a + b) >> 1)) & 0xFF
            elif f_type == 4:
                v = (x_val + _paeth(a, b, c)) & 0xFF
            else:
                v = x_val
            recon[row_off + i] = v

    step_x = max(1, (width + max_dim - 1) // max_dim)
    step_y = max(1, (height + max_dim - 1) // max_dim)
    grid: list[list[tuple[int, int, int]]] = []
    for y in range(0, height, step_y):
        row_off = y * stride
        row_rgb: list[tuple[int, int, int]] = []
        for x in range(0, width, step_x):
            off = row_off + x * bpp
            if bpp == 1:
                g = recon[off]
                row_rgb.append((g, g, g))
            else:
                row_rgb.append((recon[off], recon[off + 1], recon[off + 2]))
        grid.append(row_rgb)

    scale_x = width / max(1, len(grid[0])) if grid else 1.0
    scale_y = height / max(1, len(grid)) if grid else 1.0
    return grid, width, height, scale_x, scale_y


def parse_a11y_nodes(a11y_tree: Any) -> list[dict[str, Any]]:
    """Parse XML, JSON dict, or list-of-dicts OSWorld accessibility tree into clickable node dicts."""
    nodes: list[dict[str, Any]] = []
    if not a11y_tree:
        return nodes
    if isinstance(a11y_tree, (list, tuple, Mapping)):
        raw_list = list(a11y_tree) if isinstance(a11y_tree, (list, tuple)) else list(a11y_tree.get("nodes") or [])
        if isinstance(a11y_tree, Mapping) and not raw_list and any(k in a11y_tree for k in ("name", "text", "bbox", "x")):
            raw_list = [a11y_tree]
        for nd in raw_list:
            if not isinstance(nd, Mapping):
                continue
            bbox = nd.get("bbox")
            if isinstance(bbox, (list, tuple)) and len(bbox) == 4:
                x0, y0, x1, y1 = (int(v) for v in bbox)
                cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            elif all(k in nd for k in ("x", "y", "w", "h")):
                x0, y0, w, h = int(nd["x"]), int(nd["y"]), int(nd["w"]), int(nd["h"])
                x1, y1 = x0 + max(1, w), y0 + max(1, h)
                cx, cy = x0 + max(0, w) // 2, y0 + max(0, h) // 2
            elif "x" in nd and "y" in nd:
                cx, cy = int(nd["x"]), int(nd["y"])
                x0, y0, x1, y1 = cx - 10, cy - 10, cx + 10, cy + 10
            else:
                continue
            nodes.append(
                {
                    "name": str(nd.get("name") or ""),
                    "role": str(nd.get("role") or ""),
                    "text": str(nd.get("text") or ""),
                    "bbox": (x0, y0, x1, y1),
                    "cx": cx,
                    "cy": cy,
                }
            )
        return nodes

    if isinstance(a11y_tree, str) and "<" in a11y_tree:
        try:
            root = ET.fromstring(a11y_tree)
        except ET.ParseError:
            return nodes
        for el in root.iter():
            attrs = el.attrib
            # Support both `screencoord="(x, y)" size="(w, h)"` (AT-SPI Linux) and `bbox="x0,y0,x1,y1"`
            cx = cy = -1
            bbox_t: tuple[int, int, int, int] | None = None
            sc = next((v for k, v in attrs.items() if k.endswith("screencoord")), "")
            sz = next((v for k, v in attrs.items() if k.endswith("size")), "")
            if sc and sz:
                ms = re.findall(r"-?\d+", sc)
                mz = re.findall(r"-?\d+", sz)
                if len(ms) >= 2 and len(mz) >= 2:
                    x0, y0, w, h = int(ms[0]), int(ms[1]), int(mz[0]), int(mz[1])
                    if w > 0 and h > 0:
                        bbox_t = (x0, y0, x0 + w, y0 + h)
                        cx, cy = x0 + w // 2, y0 + h // 2
            elif "bbox" in attrs:
                mb = re.findall(r"-?\d+", attrs["bbox"])
                if len(mb) >= 4:
                    x0, y0, x1, y1 = (int(v) for v in mb[:4])
                    bbox_t = (x0, y0, x1, y1)
                    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
            elif all(k in attrs for k in ("x", "y", "w", "h")):
                x0, y0, w, h = int(attrs["x"]), int(attrs["y"]), int(attrs["w"]), int(attrs["h"])
                if w > 0 and h > 0:
                    bbox_t = (x0, y0, x0 + w, y0 + h)
                    cx, cy = x0 + w // 2, y0 + h // 2
            name = str(attrs.get("name") or "").strip()
            text = str(el.text or attrs.get("text") or "").strip()
            if bbox_t and cx >= 0 and cy >= 0 and (name or text):
                nodes.append(
                    {
                        "name": name,
                        "role": str(el.tag.split("}")[-1]),
                        "text": text,
                        "bbox": bbox_t,
                        "cx": cx,
                        "cy": cy,
                    }
                )
    return nodes


class ZeroModelOSWorldPolicy:
    """Zero-model, state-conditioned OSWorld 2.1 policy provider for `BrainOSWorldAgentV8`.

    Strictly 0 external model calls (`PRODUCER_MODEL_CALLS = 0`).
    Combines:
      - External L2 persistent GUI transition memory (`ExternalCausalLawStore`)
      - Accessibility-tree deterministic targeting (`parse_a11y_nodes`)
      - Pure-canvas RGB widget segmentation & differential tomography (`extract_canvas_regions`, `diff_framebuffers`)
      - Explicit deterministic current-state goal verification (`PROJECT_BRAIN_OSWORLD_V21_GUI_GOAL_EVIDENCE_V1`)
    """

    def __init__(
        self,
        *,
        law_store_path: str | pathlib.Path | None = None,
        visual_goal_verifier: Callable[[Sequence[Sequence[tuple[int, int, int]]]], bool] | None = None,
        a11y_goal_verifier: Callable[[Sequence[Mapping[str, Any]]], bool] | None = None,
    ) -> None:
        self.store = uca.ExternalCausalLawStore(law_store_path)
        self.visual_goal_verifier = visual_goal_verifier
        self.a11y_goal_verifier = a11y_goal_verifier
        self._prev_rgb: list[list[tuple[int, int, int]]] | None = None
        self._prev_frame_hash: str = ""
        self._prev_action: dict[str, Any] | None = None
        self._prev_instruction_sig: str = ""
        self._tried_actions_by_frame: dict[str, set[str]] = {}
        self._noop_actions_by_frame: dict[str, set[str]] = {}
        self._typed_payloads: set[str] = set()
        self._focused_input_coord: tuple[int, int] | None = None
        self.memory_recall_hits: int = 0
        self.visual_transitions_learned: int = 0
        self.noop_actions_pruned: int = 0

    def reset_episode(self) -> None:
        self._prev_rgb = None
        self._prev_frame_hash = ""
        self._prev_action = None
        self._prev_instruction_sig = ""
        self._tried_actions_by_frame = {}
        self._noop_actions_by_frame = {}
        self._typed_payloads = set()
        self._focused_input_coord = None

    @staticmethod
    def _action_key(act: Mapping[str, Any]) -> str:
        t = str(act.get("type") or "").upper()
        if t in ("CLICK", "DOUBLE_CLICK", "RIGHT_CLICK"):
            return f"{t}:{int(act.get('x') or 0)}:{int(act.get('y') or 0)}"
        if t == "TYPE":
            return f"TYPE:{act.get('text') or ''}"
        if t == "HOTKEY":
            return "HOTKEY:" + "+".join(str(k).lower() for k in (act.get("keys") or ()))
        if t == "PRESS":
            return f"PRESS:{str(act.get('key') or '').lower()}"
        return json.dumps(dict(act), sort_keys=True)

    @staticmethod
    def _extract_instruction_intents(instruction: str) -> dict[str, Any]:
        """Zero-model compositional extraction of TYPE payloads and HOTKEY/PRESS intents."""
        inst = instruction or ""
        type_texts: list[str] = []
        # Match quoted payloads following typing/entry/search verbs (or standalone quotes with type/enter/write/search)
        for m in re.finditer(
            r"""(?:type|enter|write|input|fill|search|rename|set\s+to|name\s+it)\s+(?:in\s+|into\s+)?['"]([^'"]{1,160})['"]""",
            inst,
            re.I,
        ):
            val = m.group(1)
            if val not in type_texts:
                type_texts.append(val)
        hotkeys: list[list[str]] = []
        for m in re.finditer(
            r"\b((?:ctrl|control|alt|shift|super|cmd|meta)(?:\s*\+\s*[a-z0-9_]+)+)\b",
            inst,
            re.I,
        ):
            parts = [p.strip().lower() for p in re.split(r"\s*\+\s*", m.group(1)) if p.strip()]
            norm = ["ctrl" if p == "control" else ("win" if p in ("super", "meta") else p) for p in parts]
            if len(norm) >= 2 and norm not in hotkeys:
                hotkeys.append(norm)
        press_keys: list[str] = []
        for m in re.finditer(r"\bpress\s+(enter|return|tab|escape|esc|backspace|delete|space)\b", inst, re.I):
            k = m.group(1).lower()
            k = "enter" if k == "return" else ("esc" if k == "escape" else k)
            if k not in press_keys:
                press_keys.append(k)
        return {"type_texts": type_texts, "hotkeys": hotkeys, "press_keys": press_keys}

    def _goal_sig(self, instruction: str) -> str:
        norm = " ".join(re.findall(r"[a-z0-9]+", (instruction or "").lower()))
        return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]

    def _record_visual_transition(
        self,
        curr_rgb: list[list[tuple[int, int, int]]],
        curr_hash: str,
        *,
        goal_reached: bool,
    ) -> None:
        if self._prev_rgb is None or self._prev_action is None or not self._prev_frame_hash:
            return
        if not curr_rgb or len(curr_rgb) != len(self._prev_rgb):
            return
        diff = uca.diff_framebuffers(self._prev_rgb, curr_rgb)
        changed = int(diff.get("changed_pixels") or 0)
        act_key = self._action_key(self._prev_action)
        if changed > 0 or goal_reached:
            act_type = str(self._prev_action.get("type") or "CLICK").upper()
            act_json = json.dumps(self._prev_action, sort_keys=True)
            lid = f"osw_gui::{hashlib.sha256(f'{self._prev_instruction_sig}:{self._prev_frame_hash}:{act_key}'.encode()).hexdigest()[:10]}"
            cmd_tmpl = (
                [act_type, str(int(self._prev_action.get("x") or 0)), str(int(self._prev_action.get("y") or 0))]
                if act_type in ("CLICK", "DOUBLE_CLICK", "RIGHT_CLICK")
                else [act_type, act_json]
            )
            law = uca.ParameterizedCausalLaw(
                law_id=lid,
                domain="osworld_gui",
                tool_or_action=act_type,
                command_template=cmd_tmpl,
                preconditions={
                    "goal_sig": self._prev_instruction_sig,
                    "frame_hash": self._prev_frame_hash,
                },
                effects={
                    "after_frame_hash": curr_hash,
                    "changed_pixels": changed,
                    "goal_reached": bool(goal_reached),
                    "action_payload": dict(self._prev_action),
                },
                provenance={"action_key": act_key, "changed_pixels": changed},
                generalized=True,
            )
            self.store.admit(law)
            self.visual_transitions_learned += 1
        elif curr_hash == self._prev_frame_hash:
            # Record L3 local no-op coordinate/action pruning so we never repeat dead elements on this frame!
            self._noop_actions_by_frame.setdefault(self._prev_frame_hash, set()).add(act_key)
            self.noop_actions_pruned += 1

    def _recall_l2_gui_action(self, goal_sig: str, frame_hash: str) -> dict[str, Any] | None:
        """Query ExternalCausalLawStore for a verified GUI transition on `(goal_sig, frame_hash)`."""
        best: uca.ParameterizedCausalLaw | None = None
        for law in self.store.active_laws(domain="osworld_gui"):
            pre = law.preconditions or {}
            if pre.get("goal_sig") == goal_sig and pre.get("frame_hash") == frame_hash:
                if (law.effects or {}).get("goal_reached"):
                    best = law
                    break
                if best is None:
                    best = law
        if best is None:
            return None
        payload = (best.effects or {}).get("action_payload")
        if isinstance(payload, Mapping) and payload.get("type"):
            recalled = dict(payload)
        elif len(best.command_template) >= 3 and best.command_template[0] in ("CLICK", "DOUBLE_CLICK", "RIGHT_CLICK"):
            recalled = {
                "type": best.command_template[0],
                "x": int(best.command_template[1]),
                "y": int(best.command_template[2]),
            }
        elif len(best.command_template) >= 2:
            try:
                recalled = json.loads(best.command_template[1])
            except Exception:
                return None
        else:
            return None
        self.memory_recall_hits += 1
        recalled["_recalled_law_id"] = best.law_id
        return recalled

    def __call__(self, state: Mapping[str, Any]) -> Mapping[str, Any]:
        instruction = str(state.get("instruction") or "")
        shot_bytes = bytes(state.get("screenshot_bytes") or b"")
        shot_sha = str(state.get("screenshot_sha256") or hashlib.sha256(shot_bytes).hexdigest())
        goal_sig = self._goal_sig(instruction)

        rgb_grid, orig_w, orig_h, scale_x, scale_y = decode_png_to_rgb(shot_bytes)
        frame_hash = uca.hash_framebuffer(rgb_grid) if rgb_grid else shot_sha[:16]
        a11y_nodes = parse_a11y_nodes(state.get("a11y_tree"))

        # 1. Explicit Current-State Deterministic Goal Verification
        goal_pass = False
        evidence_basis = ""
        if self.a11y_goal_verifier is not None and a11y_nodes:
            try:
                if bool(self.a11y_goal_verifier(a11y_nodes)):
                    goal_pass = True
                    evidence_basis = "EXPLICIT_CURRENT_A11Y_PREDICATE"
            except Exception:
                goal_pass = False
        if not goal_pass and self.visual_goal_verifier is not None and rgb_grid:
            try:
                if bool(self.visual_goal_verifier(rgb_grid)):
                    goal_pass = True
                    evidence_basis = "EXPLICIT_CURRENT_VISUAL_PREDICATE"
            except Exception:
                goal_pass = False

        # 2. Record differential visual transition from previous action -> ExternalCausalLawStore!
        self._record_visual_transition(rgb_grid, frame_hash, goal_reached=goal_pass)

        if goal_pass:
            pred_sha = hashlib.sha256(f"{evidence_basis}:{goal_sig}:{shot_sha}".encode("utf-8")).hexdigest()
            return {
                "response": f"Verified goal completion via {evidence_basis} (0 model calls).",
                "actions": [{"type": "DONE"}],
                "_goal_evidence": {
                    "schema": GOAL_EVIDENCE_SCHEMA,
                    "pass": True,
                    "basis": evidence_basis,
                    "current_screenshot_sha256": shot_sha,
                    "predicate_sha256": pred_sha,
                    "task_specific_policy_data": False,
                    "external_model_dependency": False,
                },
                "_policy_receipt": {
                    "schema": SCHEMA,
                    "model_calls": 0,
                    "memory_recall_hits": self.memory_recall_hits,
                    "visual_transitions_learned": self.visual_transitions_learned,
                },
            }

        tried = self._tried_actions_by_frame.setdefault(frame_hash, set())
        noops = self._noop_actions_by_frame.get(frame_hash, set())
        intents = self._extract_instruction_intents(instruction)

        def _commit(act_dict: dict[str, Any], resp_txt: str, receipt: dict[str, Any]) -> Mapping[str, Any]:
            akey = self._action_key(act_dict)
            tried.add(akey)
            if act_dict.get("type") == "TYPE":
                self._typed_payloads.add(str(act_dict.get("text") or ""))
            self._prev_rgb = rgb_grid
            self._prev_frame_hash = frame_hash
            self._prev_action = dict(act_dict)
            self._prev_instruction_sig = goal_sig
            return {
                "response": resp_txt,
                "actions": [act_dict],
                "_policy_receipt": receipt,
            }

        # 3. 1-Shot L2 Memory Recall from ExternalCausalLawStore (supports CLICK/TYPE/HOTKEY/PRESS!)
        recalled = self._recall_l2_gui_action(goal_sig, frame_hash)
        if recalled is not None:
            law_id = str(recalled.pop("_recalled_law_id", ""))
            akey = self._action_key(recalled)
            if akey not in tried and akey not in noops:
                return _commit(
                    recalled,
                    f"Replaying verified L2 GUI law {law_id} ({akey}).",
                    {"schema": SCHEMA, "source": "L2_GUI_MEMORY_1SHOT", "law_id": law_id, "model_calls": 0},
                )

        # 4. Channel 1: Compositional Multi-Step Intent + Accessibility-Tree Targeting
        input_roles = {"entry", "text", "textbox", "input", "searchbox", "combobox", "password-text"}
        inst_tokens = {t.lower() for t in re.findall(r"[a-zA-Z0-9_]{3,}", instruction)}
        pending_texts = [t for t in intents["type_texts"] if t not in self._typed_payloads]

        # 4a. If a text payload is pending AND an input field was just clicked (focused), emit TYPE!
        if pending_texts and self._focused_input_coord is not None:
            act_type = {"type": "TYPE", "text": pending_texts[0]}
            if self._action_key(act_type) not in tried:
                self._focused_input_coord = None
                return _commit(
                    act_type,
                    f"Typing instruction payload '{pending_texts[0]}' into focused field.",
                    {"schema": SCHEMA, "source": "MULTI_STEP_TYPE_INTENT", "model_calls": 0},
                )

        # 4b. If a text payload is pending and an A11y input/entry field is visible, focus it first!
        if pending_texts and a11y_nodes:
            best_inp: tuple[int, dict[str, Any]] | None = None
            for nd in a11y_nodes:
                if str(nd.get("role") or "").lower() not in input_roles:
                    continue
                act_c = {"type": "CLICK", "x": int(nd["cx"]), "y": int(nd["cy"])}
                akey = self._action_key(act_c)
                if akey in tried or akey in noops:
                    continue
                nd_tokens = {t.lower() for t in re.findall(r"[a-zA-Z0-9_]{3,}", f"{nd['name']} {nd['text']}")}
                score = 10 + len(inst_tokens & nd_tokens)
                if best_inp is None or score > best_inp[0]:
                    best_inp = (score, nd)
            if best_inp is not None:
                nd = best_inp[1]
                cx, cy = int(nd["cx"]), int(nd["cy"])
                self._focused_input_coord = (cx, cy)
                return _commit(
                    {"type": "CLICK", "x": cx, "y": cy},
                    f"Focusing A11y input field '{nd['name'] or nd['role']}' at ({cx}, {cy}) before typing.",
                    {"schema": SCHEMA, "source": "A11Y_INPUT_FOCUS", "model_calls": 0},
                )

        # 4c. If all text payloads are typed (or none requested), check explicit HOTKEY / PRESS intents!
        if not pending_texts:
            for hk in intents["hotkeys"]:
                act_hk = {"type": "HOTKEY", "keys": list(hk)}
                akey = self._action_key(act_hk)
                if akey not in tried and akey not in noops:
                    return _commit(
                        act_hk,
                        f"Executing instruction hotkey {'+'.join(hk)}.",
                        {"schema": SCHEMA, "source": "MULTI_STEP_HOTKEY_INTENT", "model_calls": 0},
                    )
            for pk in intents["press_keys"]:
                act_pk = {"type": "PRESS", "key": pk}
                akey = self._action_key(act_pk)
                if akey not in tried and akey not in noops:
                    return _commit(
                        act_pk,
                        f"Pressing instruction key '{pk}'.",
                        {"schema": SCHEMA, "source": "MULTI_STEP_PRESS_INTENT", "model_calls": 0},
                    )

        # 4d. General Accessibility-Tree deterministic node matching (buttons, menus, tabs, checkboxes)
        best_a11y: tuple[int, dict[str, Any]] | None = None
        for nd in a11y_nodes:
            act_c = {"type": "CLICK", "x": int(nd["cx"]), "y": int(nd["cy"])}
            akey = self._action_key(act_c)
            if akey in tried or akey in noops:
                continue
            nd_tokens = {t.lower() for t in re.findall(r"[a-zA-Z0-9_]{3,}", f"{nd['name']} {nd['text']}")}
            ov = len(inst_tokens & nd_tokens)
            if ov > 0 and (best_a11y is None or ov > best_a11y[0]):
                best_a11y = (ov, nd)
        if best_a11y is not None:
            nd = best_a11y[1]
            cx, cy = int(nd["cx"]), int(nd["cy"])
            return _commit(
                {"type": "CLICK", "x": cx, "y": cy},
                f"Clicking A11y target '{nd['name'] or nd['text']}' at ({cx}, {cy}).",
                {"schema": SCHEMA, "source": "A11Y_TREE_MATCH", "model_calls": 0},
            )

        # 4e. Channel 1.5: Deterministic 5x7 Pixel Glyph OCR (works with 0 A11y tree!)
        if rgb_grid:
            try:
                from canonical.runtime.fast_substrate_v1 import osworld_match_text_regions

                quoted = re.findall(r"['\"]([A-Za-z0-9 ]{2,24})['\"]", instruction)
                action_objs = re.findall(
                    r"\b(?:click|press|select|open|hit|choose|tap|button)\s+(?:the\s+)?([A-Za-z0-9]{2,16})\b",
                    instruction,
                    re.I,
                )
                _ocr_stop = {"click", "press", "select", "open", "hit", "choose", "tap", "button", "icon", "close", "search", "menu", "play", "back", "next", "with", "from", "into", "that", "this"}
                ocr_queries = list(dict.fromkeys([
                    *quoted,
                    *action_objs,
                    *[t for t in sorted(inst_tokens, key=len, reverse=True) if t.lower() not in _ocr_stop][:4],
                ]))
                ocr_hits = osworld_match_text_regions(rgb_grid, ocr_queries, scale_x=scale_x, scale_y=scale_y, top_k=4)
                for hit in ocr_hits:
                    if float(hit.get("score", 0.0)) < 0.78:
                        continue
                    sx = max(0, min(1919, int(hit["screen_x"])))
                    sy = max(0, min(1079, int(hit["screen_y"])))
                    act_c = {"type": "CLICK", "x": sx, "y": sy}
                    akey = self._action_key(act_c)
                    if akey not in tried and akey not in noops:
                        return _commit(
                            act_c,
                            f"Pixel glyph OCR matched '{hit['token']}' (score={hit['score']}) at ({sx}, {sy}).",
                            {
                                "schema": SCHEMA,
                                "source": "PIXEL_GLYPH_OCR_MATCH",
                                "token": hit["token"],
                                "score": hit["score"],
                                "model_calls": 0,
                            },
                        )
            except Exception:
                pass

        # 4f. Channel 1.75: Sobel Edge-Magnitude Icon Template Grounder (label-free GUI icons!)
        if rgb_grid:
            try:
                from canonical.runtime.fast_substrate_v1 import osworld_match_icon_regions

                icon_hits = osworld_match_icon_regions(rgb_grid, instruction, scale_x=scale_x, scale_y=scale_y, top_k=3)
                for hit in icon_hits:
                    sx = max(0, min(1919, int(hit["screen_x"])))
                    sy = max(0, min(1079, int(hit["screen_y"])))
                    act_c = {"type": "CLICK", "x": sx, "y": sy}
                    akey = self._action_key(act_c)
                    if akey not in tried and akey not in noops:
                        return _commit(
                            act_c,
                            f"Sobel edge icon matcher grounded '{hit['icon']}' (score={hit['score']}) at ({sx}, {sy}).",
                            {
                                "schema": SCHEMA,
                                "source": "PIXEL_ICON_EDGE_MATCH",
                                "icon": hit["icon"],
                                "score": hit["score"],
                                "model_calls": 0,
                            },
                        )
            except Exception:
                pass

        # 5. Channel 2: Pure-Canvas RGB Framebuffer Widget Segmentation (`extract_canvas_regions`)
        if rgb_grid:
            regions = uca.extract_canvas_regions(rgb_grid, min_area=4)
            for reg in regions:
                sx = max(0, min(1919, int(round(reg.cx * scale_x))))
                sy = max(0, min(1079, int(round(reg.cy * scale_y))))
                act_c = {"type": "CLICK", "x": sx, "y": sy}
                akey = self._action_key(act_c)
                if akey in tried or akey in noops:
                    continue
                return _commit(
                    act_c,
                    f"Pure-canvas tomography probing foreground region #{reg.region_id} at ({sx}, {sy}).",
                    {
                        "schema": SCHEMA,
                        "source": "PURE_CANVAS_TOMOGRAPHY",
                        "region_id": reg.region_id,
                        "regions_detected": len(regions),
                        "model_calls": 0,
                    },
                )

        return {
            "response": "No unprobed interactive target remaining; emitting WAIT.",
            "actions": [{"type": "WAIT"}],
            "_policy_receipt": {"schema": SCHEMA, "source": "EXHAUSTED_WAIT", "model_calls": 0},
        }


class HybridComputerUseController:
    """3-Channel Hybrid Computer Use (`HCU` + `OpenGCUA`, `0` neural weights):
    Channel 1: Programmatic CLI / file-op shortcut (1 step vs 8 clicks).
    Channel 2: Batched Semantic AX-Diff with pre-input staleness guard.
    Channel 3: Pure-Canvas RGB + Pixel OCR + Sobel Icon Tomography fallback (`ZeroModelOSWorldPolicy`).
    """

    def __init__(self, *, law_store_path: Any = None) -> None:
        self.visual_policy = ZeroModelOSWorldPolicy(law_store_path=law_store_path)
        self._petri = None
        self._prev_obs: Optional[Mapping[str, Any]] = None
        self._last_action: Optional[Dict[str, Any]] = None
        self._suppressed_ui_actions: set[str] = set()
        self._snapshot_seq: int = 0
        try:
            from canonical.runtime.futamura_leapfrog_kernel_v1 import HybridComputerUsePetriSupervisor

            self._petri = HybridComputerUsePetriSupervisor()
        except Exception:
            pass

    @staticmethod
    def _a11y_digest(a11y_xml: str) -> str:
        return hashlib.sha256((a11y_xml or "").encode("utf-8", errors="replace")).hexdigest()[:16]

    @staticmethod
    def _match_cli_anything_bypass(instruction: str, obs: Mapping[str, Any]) -> Optional[str]:
        """CLI-Anything (`HKUDS/CLI-Anything`): convert common GUI app tasks into 1-step native CLI commands."""
        import shlex as _shlex

        low = instruction.lower()
        files_in = list(obs.get("files") or ())
        m_conv = re.search(
            r"\b(?:convert|export|save)\s+([^\s,;]+?\.(?:docx?|xlsx?|pptx?|odt|ods|odp|md|html))\s+(?:to|as)\s+(pdf|docx|xlsx|csv|html|txt)\b",
            instruction,
            re.I,
        )
        if m_conv:
            src_f, dst_ext = m_conv.group(1), m_conv.group(2).lower()
            if dst_ext in ("html", "docx", "txt") and src_f.lower().endswith((".md", ".html")):
                out_f = re.sub(r"\.[^.]+$", f".{dst_ext}", src_f)
                return f"pandoc {_shlex.quote(src_f)} -o {_shlex.quote(out_f)}"
            return f"libreoffice --headless --convert-to {dst_ext} {_shlex.quote(src_f)}"
        m_img = re.search(
            r"\b(?:resize|scale)\s+([^\s,;]+?\.(?:png|jpe?g|webp|bmp))\s+to\s+(\d+\s*x\s*\d+)\b",
            instruction,
            re.I,
        )
        if m_img:
            img_f, dims = m_img.group(1), m_img.group(2).replace(" ", "")
            return f"convert {_shlex.quote(img_f)} -resize {dims} {_shlex.quote(img_f)}"
        m_rot = re.search(r"\brotate\s+([^\s,;]+?\.(?:png|jpe?g|webp))\s+(?:by\s+)?(-?\d+)\s*(?:deg|degrees)?\b", instruction, re.I)
        if m_rot:
            img_f, deg = m_rot.group(1), m_rot.group(2)
            return f"convert {_shlex.quote(img_f)} -rotate {deg} {_shlex.quote(img_f)}"
        if ("libreoffice" in low or "calc" in low or "writer" in low) and files_in and "pdf" in low:
            return f"libreoffice --headless --convert-to pdf {_shlex.quote(str(files_in[0]))}"
        return None

    @staticmethod
    def _decide_page_agent_dom(instruction: str, obs: Mapping[str, Any], cur_digest: str) -> Optional[dict[str, Any]]:
        """alibaba/page-agent style zero-WebDriver in-page DOM/JS selector grounding."""
        dom_nodes = list(obs.get("dom_nodes") or ())
        if not dom_nodes and obs.get("page_html"):
            html = str(obs["page_html"])
            for m in re.finditer(
                r"<(button|a|input|textarea|select)\b([^>]*)>(.*?)</\1>|<(input)\b([^>]*)/?>",
                html,
                re.I | re.S,
            ):
                tag = (m.group(1) or m.group(4) or "el").lower()
                attrs = m.group(2) or m.group(5) or ""
                inner = re.sub(r"<[^>]+>", " ", m.group(3) or "").strip()
                m_id = re.search(r'\bid\s*=\s*["\']([^"\']+)["\']', attrs, re.I)
                m_ar = re.search(r'\b(?:aria-label|placeholder|name|title)\s*=\s*["\']([^"\']+)["\']', attrs, re.I)
                dom_nodes.append({
                    "tag": tag,
                    "id": m_id.group(1) if m_id else "",
                    "label": (m_ar.group(1) if m_ar else "") + (" " + inner if inner else ""),
                    "selector": f"#{m_id.group(1)}" if m_id else tag,
                })
        if not dom_nodes:
            return None
        q_toks = {t.lower() for t in re.findall(r"[A-Za-z0-9_]{2,}", instruction)}
        intents = ZeroModelOSWorldPolicy._extract_instruction_intents(instruction)
        actions: list[dict[str, Any]] = []
        if intents["type_texts"]:
            payload_txt = intents["type_texts"][0]
            inp_nodes = [n for n in dom_nodes if str(n.get("tag") or "").lower() in ("input", "textarea") or "input" in str(n.get("role") or "").lower()]
            if inp_nodes:
                best_in = max(
                    inp_nodes,
                    key=lambda n: len(q_toks & {t.lower() for t in re.findall(r"[A-Za-z0-9_]{2,}", f"{n.get('id', '')} {n.get('label', '')} {n.get('text', '')}")}),
                )
                sel = str(best_in.get("selector") or (f"#{best_in['id']}" if best_in.get("id") else best_in.get("tag") or "input"))
                actions.append({"type": "TYPE_DOM", "selector": sel, "text": payload_txt, "js": f"document.querySelector({sel!r}).value = {payload_txt!r}"})
        best_clk: Optional[tuple[int, Mapping[str, Any]]] = None
        for n in dom_nodes:
            if str(n.get("tag") or "").lower() in ("input", "textarea") and intents["type_texts"]:
                continue
            ntoks = {t.lower() for t in re.findall(r"[A-Za-z0-9_]{2,}", f"{n.get('id', '')} {n.get('label', '')} {n.get('text', '')}")}
            ov = len(q_toks & ntoks)
            if ov > 0 and (best_clk is None or ov > best_clk[0]):
                best_clk = (ov, n)
        if best_clk is not None:
            nd = best_clk[1]
            sel = str(nd.get("selector") or (f"#{nd['id']}" if nd.get("id") else nd.get("tag") or "button"))
            actions.append({"type": "CLICK_DOM", "selector": sel, "js": f"document.querySelector({sel!r}).click()"})
        if not actions:
            return None
        return {
            "channel": "PAGE_AGENT_DOM_JS",
            "stale": False,
            "a11y_digest": cur_digest,
            "actions": actions,
            "weights": 0,
        }

    def decide_hybrid(self, obs: Mapping[str, Any]) -> dict[str, Any]:
        instruction = str(obs.get("instruction") or obs.get("goal") or "").strip()
        raw_a11y = obs.get("accessibility_tree")
        if raw_a11y is None:
            raw_a11y = obs.get("a11y_tree")
        if raw_a11y is None:
            raw_a11y = obs.get("a11y")
        if isinstance(raw_a11y, str):
            a11y_xml = raw_a11y
        elif raw_a11y is not None:
            a11y_xml = json.dumps(raw_a11y, sort_keys=True, default=str)
        else:
            a11y_xml = ""
        expected_digest = str(obs.get("expected_a11y_digest") or "")
        cur_digest = self._a11y_digest(a11y_xml)
        self._snapshot_seq += 1
        snapshot_id = f"s{self._snapshot_seq:08x}:{cur_digest[:8]}"
        expected_snap = str(obs.get("expected_snapshot_id") or "")
        ui_jepa: Dict[str, Any] = {"noop_stagnation": False, "suppressed_count": len(self._suppressed_ui_actions), "weights": 0}
        try:
            from canonical.runtime.symbolic_hjepa_v1 import score_ui_transition_jepa

            ui_jepa = score_ui_transition_jepa(self._prev_obs, obs, self._last_action, self._suppressed_ui_actions)
        except Exception:
            pass

        def _finalize(res: dict[str, Any]) -> dict[str, Any]:
            acts = res.get("actions") or []
            if acts and isinstance(acts[0], dict):
                self._last_action = dict(acts[0])
            self._prev_obs = dict(obs)
            res.setdefault("ui_jepa", ui_jepa)
            res.setdefault("snapshot_id", snapshot_id)
            res.setdefault("action_ladder", ["CLI_BYPASS", "A11Y_ARIA", "VISUAL_OCR_REGION", "KEYBOARD_FALLBACK"])
            return res

        # syscity contract: never double-fire an Unverifiable action; stop and reobserve
        if str(obs.get("last_action_effect") or "").upper() == "UNVERIFIABLE":
            return _finalize({
                "channel": "STOP_UNVERIFIABLE",
                "stale": False,
                "a11y_digest": cur_digest,
                "actions": [{"type": "WAIT"}],
                "weights": 0,
            })

        # Pre-input staleness guard: if caller supplied expected_a11y_digest / expected_snapshot_id and UI shifted, abort batch!
        if (expected_digest and expected_digest != cur_digest) or (expected_snap and expected_snap != snapshot_id):
            return {
                "channel": "STALENESS_GUARD_REOBSERVE",
                "stale": True,
                "snapshot_id": snapshot_id,
                "a11y_digest": cur_digest,
                "actions": [{"type": "WAIT"}],
                "weights": 0,
            }

        # Channel 1: Programmatic CLI / File Shortcut via Tura command DAG
        if bool(obs.get("allow_programmatic", True)) and not obs.get("require_gui_click", False):
            m_shell = re.search(
                r"(?:run|execute)\s+(?:command\s+)?`([^`]+)`|create\s+file\s+([^\s,;]+)\s+with\s+['\"]([^'\"]+)['\"]",
                instruction,
                re.I,
            )
            if m_shell:
                if m_shell.group(1):
                    cmd = m_shell.group(1).strip()
                else:
                    path_s, body_s = m_shell.group(2), m_shell.group(3)
                    cmd = f"printf '%s' {body_s!r} > {path_s}"
                try:
                    from canonical.runtime._zw_repograph_and_jit_kb_v1 import compile_tura_command_dag

                    dag = compile_tura_command_dag([p.strip() for p in cmd.split("&&") if p.strip()])
                except Exception:
                    dag = {"steps": [cmd]}
                return {
                    "channel": "PROGRAMMATIC_CLI",
                    "stale": False,
                    "a11y_digest": cur_digest,
                    "actions": [{"type": "SHELL", "command": cmd, "tura_dag": dag}],
                    "weights": 0,
                }

        # Channel 1a: CLI-Anything deterministic app-to-CLI bypass (LibreOffice/GIMP/ImageMagick/Pandoc/FFmpeg)
        if bool(obs.get("allow_programmatic", True)) and not obs.get("require_gui_click", False):
            cli_cmd = self._match_cli_anything_bypass(instruction, obs)
            if cli_cmd is not None:
                return _finalize({
                    "channel": "CLI_ANYTHING_BYPASS",
                    "stale": False,
                    "a11y_digest": cur_digest,
                    "actions": [{"type": "SHELL", "command": cli_cmd}],
                    "weights": 0,
                })

        # Channel 1b: BrowserCDP direct DOM/CDP grounding (`osworld_v21_browser_cdp_v1`)
        if obs.get("cdp_endpoint") or obs.get("cdp_targets"):
            try:
                from canonical.runtime.osworld_v21_browser_cdp_v1 import BrowserCDP

                cdp = BrowserCDP()
                targets = list(obs.get("cdp_targets") or ())
                low_i = instruction.lower()
                hit = next(
                    (t for t in targets if str(t.get("label") or t.get("text") or "").strip().lower() in low_i),
                    None,
                )
                if hit is not None:
                    return _finalize({
                        "channel": "BROWSER_CDP",
                        "stale": False,
                        "a11y_digest": cur_digest,
                        "petri_guarded": self._petri is not None,
                        "cdp_ready": hasattr(cdp, "act"),
                        "actions": [{"type": "CLICK", "x": int(hit.get("x", 0)), "y": int(hit.get("y", 0)), "selector": hit.get("selector")}],
                        "weights": 0,
                    })
            except Exception:
                pass

        # Channel 1c: page-agent pure-JS/DOM grounding (0 WebDriver latency, works on dom_nodes/page_html)
        if obs.get("dom_nodes") or obs.get("page_html"):
            pa_res = self._decide_page_agent_dom(instruction, obs, cur_digest)
            if pa_res is not None:
                return _finalize(pa_res)

        # Channel 2: Batched Semantic AX-Diff (fill + submit in 1 turn with guard)
        if raw_a11y:
            from canonical.runtime.osworld_v21_generic_policy_v1 import parse_a11y

            norm_elems: list[dict[str, Any]] = []
            for nd in parse_a11y_nodes(raw_a11y):
                role_s = str(nd.get("role") or "").lower()
                norm_elems.append({
                    "label": f"{nd.get('name', '')} {nd.get('text', '')}".strip(),
                    "cx": int(nd.get("cx", 0)),
                    "cy": int(nd.get("cy", 0)),
                    "editable": any(s in role_s for s in ("text", "entry", "edit", "input")),
                })
            if not norm_elems and isinstance(raw_a11y, str):
                for ue in parse_a11y(raw_a11y):
                    norm_elems.append({
                        "label": str(ue.label or "").strip(),
                        "cx": int(ue.x),
                        "cy": int(ue.y),
                        "editable": bool(ue.editable),
                    })

            batched: list[dict[str, Any]] = []
            # Pattern: fill <field> with '<val>' / type '<val>' into <field> and click <btn>
            fill_m = re.findall(
                r"(?:fill|type|enter)\s+['\"]([^'\"]+)['\"]\s+(?:in|into)\s+(?:the\s+)?([A-Za-z0-9 _-]{2,32}?)(?=\s+(?:and|then|,|$))",
                instruction,
                re.I,
            )
            for val, target_lbl in fill_m:
                tl = target_lbl.strip().lower()
                hit = next(
                    (e for e in norm_elems if e["editable"] and tl in e["label"].lower()),
                    None,
                )
                if hit is not None:
                    batched.append({"type": "CLICK", "x": hit["cx"], "y": hit["cy"], "guard_a11y_digest": cur_digest})
                    batched.append({"type": "TYPE", "text": val, "guard_a11y_digest": cur_digest})
            btn_m = re.search(r"\b(?:click|press|submit)\s+(?:the\s+)?['\"]?([A-Za-z0-9 _-]{2,28}?)['\"]?(?:\s+button)?$", instruction, re.I)
            if btn_m:
                bl = btn_m.group(1).strip().lower()
                bhit = next(
                    (e for e in norm_elems if not e["editable"] and bl in e["label"].lower()),
                    None,
                )
                if bhit is not None:
                    batched.append({"type": "CLICK", "x": bhit["cx"], "y": bhit["cy"], "guard_a11y_digest": cur_digest})
            if not batched and norm_elems and instruction:
                low_inst = instruction.lower()
                scored_ax = [
                    (len(e["label"]), e)
                    for e in norm_elems
                    if e["label"] and e["label"].lower() in low_inst
                ]
                if scored_ax:
                    scored_ax.sort(key=lambda item: item[0], reverse=True)
                    top_e = scored_ax[0][1]
                    batched.append({"type": "CLICK", "x": top_e["cx"], "y": top_e["cy"], "guard_a11y_digest": cur_digest})
            if batched:
                return {
                    "channel": "BATCHED_AX_DIFF",
                    "stale": False,
                    "a11y_digest": cur_digest,
                    "petri_guarded": self._petri is not None,
                    "actions": batched,
                    "weights": 0,
                }

            # Channel 2b: One-shot demonstration_version_space_v1 slot extraction over UI tree
            try:
                from canonical.runtime.demonstration_version_space_v1 import extract as _vs_extract

                slots = [nd["label"] for nd in norm_elems if nd["label"]]
                slot_hit = _vs_extract(slots, instruction) if slots else None
                if slot_hit:
                    hit = next((nd for nd in norm_elems if nd["label"] == slot_hit), None)
                    if hit is not None:
                        return {
                            "channel": "VERSION_SPACE_AX",
                            "stale": False,
                            "a11y_digest": cur_digest,
                            "petri_guarded": self._petri is not None,
                            "actions": [{"type": "CLICK", "x": hit["cx"], "y": hit["cy"], "guard_a11y_digest": cur_digest}],
                            "weights": 0,
                        }
            except Exception:
                pass

        # Channel 3a: Zero-weight Color/Shape Canvas Blob Grounding (`rgb_grid` / `screen_grid` / `canvas_blobs`)
        rgb_src = obs.get("rgb_grid") or obs.get("screen_grid")
        blobs = list(obs.get("canvas_blobs") or ())
        if not blobs and isinstance(rgb_src, list) and rgb_src and isinstance(rgb_src[0], list):
            # Extract connected non-background color regions from RGB or palette grid
            h_g, w_g = len(rgb_src), len(rgb_src[0])
            bg_px = rgb_src[0][0]
            seen_px: set[tuple[int, int]] = set()
            for rr in range(h_g):
                for cc in range(w_g):
                    px = rgb_src[rr][cc]
                    if (rr, cc) in seen_px or px == bg_px:
                        continue
                    q_px = [(rr, cc)]
                    seen_px.add((rr, cc))
                    cells: list[tuple[int, int]] = []
                    while q_px:
                        cr, c0 = q_px.pop()
                        cells.append((cr, c0))
                        for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                            nr, nc = cr + dr, c0 + dc
                            if 0 <= nr < h_g and 0 <= nc < w_g and (nr, nc) not in seen_px and rgb_src[nr][nc] == px:
                                seen_px.add((nr, nc))
                                q_px.append((nr, nc))
                    if len(cells) >= 2:
                        cx_b = int(round(sum(c for _, c in cells) / len(cells)))
                        cy_b = int(round(sum(r for r, _ in cells) / len(cells)))
                        cname = ""
                        if isinstance(px, (list, tuple)) and len(px) >= 3:
                            r_v, g_v, b_v = int(px[0]), int(px[1]), int(px[2])
                            if r_v > 160 and g_v < 90 and b_v < 90:
                                cname = "red"
                            elif g_v > 160 and r_v < 100 and b_v < 100:
                                cname = "green"
                            elif b_v > 160 and r_v < 100 and g_v < 100:
                                cname = "blue"
                            elif r_v > 180 and g_v > 180 and b_v < 100:
                                cname = "yellow"
                        blobs.append({"cx": cx_b, "cy": cy_b, "area": len(cells), "color": cname, "label": str(px)})
        if blobs:
            low_i = instruction.lower()
            best_b = None
            best_sc = -1.0
            for b in blobs:
                sc = 0.0
                col_s = str(b.get("color") or "").lower()
                lbl_s = str(b.get("label") or "").lower()
                shp_s = str(b.get("shape") or "").lower()
                if col_s and col_s in low_i:
                    sc += 2.0
                if shp_s and shp_s in low_i:
                    sc += 2.0
                if lbl_s and any(tok in low_i for tok in lbl_s.split() if len(tok) >= 3):
                    sc += 1.5
                if sc > best_sc:
                    best_sc = sc
                    best_b = b
            if best_b is not None and best_sc > 0:
                return {
                    "channel": "CANVAS_VISUAL_BLOB",
                    "stale": False,
                    "a11y_digest": cur_digest,
                    "petri_guarded": self._petri is not None,
                    "actions": [{"type": "CLICK", "x": int(best_b["cx"]), "y": int(best_b["cy"])}],
                    "weights": 0,
                }

        # Channel 3b: Comparative Visual Region + Relational Grounding + Positioned OCR / Screenshot Text Fallback
        try:
            from canonical.runtime.osworld_v21_visual_relational_grounding_v1 import route_relational_visual

            rel_res = route_relational_visual(obs)
            if rel_res and rel_res.get("actions") and rel_res["actions"][0].get("type") != "WAIT":
                return {
                    **rel_res,
                    "channel": "VISUAL_RELATIONAL_GROUNDING",
                    "stale": False,
                    "petri_guarded": self._petri is not None,
                    "a11y_digest": cur_digest,
                    "weights": 0,
                }
        except Exception:
            pass

        shot_bytes = obs.get("screenshot_bytes") or obs.get("screenshot_png")
        if isinstance(shot_bytes, (bytes, bytearray)) and shot_bytes:
            try:
                from canonical.runtime.osworld_v21_positioned_ocr_observer_v1 import observe_screenshot

                ocr_out = observe_screenshot(bytes(shot_bytes))
                tokens_ocr = list(ocr_out.get("words") or ocr_out.get("tokens") or ())
                low_inst = instruction.lower()
                for tk in tokens_ocr:
                    txt_tk = str(tk.get("text") or "").strip().lower()
                    if len(txt_tk) >= 2 and txt_tk in low_inst and "x" in tk and "y" in tk:
                        return {
                            "channel": "POSITIONED_OCR_CLICK",
                            "stale": False,
                            "petri_guarded": self._petri is not None,
                            "a11y_digest": cur_digest,
                            "actions": [{"type": "CLICK", "x": int(tk["x"]), "y": int(tk["y"]), "text": tk.get("text")}],
                            "weights": 0,
                        }
            except Exception:
                pass
            # Channel 3c: PIL-free pure-RGB color/shape/spatial visual-region grounding
            try:
                from canonical.runtime.osworld_v21_visual_region_grounding_v1 import COLORS as _V_COLORS, ground_visual_region

                low_inst = instruction.lower()
                v_color = next((c for c in _V_COLORS if re.search(rf"\b{c}\b", low_inst)), None)
                v_shape = next((sh for sh in ("circle", "square", "rectangle") if re.search(rf"\b{sh}\b", low_inst)), None)
                v_spatial = next(
                    (sp for sp in ("top-left", "top-right", "bottom-left", "bottom-right", "left", "right", "top", "bottom", "center") if sp in low_inst),
                    None,
                )
                if v_color is not None:
                    vr = ground_visual_region(bytes(shot_bytes), color=v_color, shape=v_shape, spatial=v_spatial)
                    if vr.get("pass") and isinstance(vr.get("click_point"), dict):
                        cp = vr["click_point"]
                        return {
                            "channel": "VISUAL_REGION_GROUNDING",
                            "stale": False,
                            "petri_guarded": self._petri is not None,
                            "a11y_digest": cur_digest,
                            "actions": [{"type": "CLICK", "x": int(cp["x"]), "y": int(cp["y"]), "color": v_color, "shape": v_shape}],
                            "weights": 0,
                        }
            except Exception:
                pass

        shot_txt = str(obs.get("screenshot_text") or "")
        if shot_txt.strip():
            # Parse bracketed / labeled UI affordances `[Submit]`, `[OK]`, `Username [ ]` cleanly with deterministic coordinates
            low_inst = instruction.lower()
            cand_btns = re.findall(r"\[([^\[\]]+)\]", shot_txt)
            for idx_b, btxt in enumerate(cand_btns):
                bclean = btxt.strip()
                if bclean and bclean.lower() in low_inst:
                    pos_idx = shot_txt.find(f"[{btxt}]")
                    cx_est = 40 + (pos_idx % 80) * 10
                    cy_est = 40 + shot_txt[:pos_idx].count("\n") * 28
                    act_st = {"type": "CLICK", "x": cx_est, "y": cy_est, "label": bclean}
                    sig_st = repr(sorted((str(k), repr(v)) for k, v in act_st.items()))
                    if sig_st not in self._suppressed_ui_actions:
                        return _finalize({
                            "channel": "SCREENSHOT_TEXT_AFFORDANCE",
                            "stale": False,
                            "petri_guarded": self._petri is not None,
                            "a11y_digest": cur_digest,
                            "actions": [act_st],
                            "weights": 0,
                        })

        # Channel 2b: FoveaFocus + `ground_ui_action_v2` over A11y nodes before pixel fallback
        if a11y_xml:
            try:
                from canonical.runtime._zw_swe_terminal_ui import foveafocus_crop_and_rank, ground_ui_action_v2

                a11y_list = parse_a11y_nodes(a11y_xml)
                if a11y_list:
                    cropped = foveafocus_crop_and_rank(instruction, a11y_list, max_candidates=16) or a11y_list
                    g2 = ground_ui_action_v2(instruction, cropped)
                    if isinstance(g2, Mapping) and g2.get("action"):
                        act2 = dict(g2["action"])
                        sig2 = repr(sorted((str(k), repr(v)) for k, v in act2.items()))
                        if "x" in act2 and "y" in act2 and sig2 not in self._suppressed_ui_actions:
                            return _finalize({
                                "channel": "FOVEAFOCUS_GROUND_V2",
                                "stale": False,
                                "petri_guarded": self._petri is not None,
                                "a11y_digest": cur_digest,
                                "actions": [act2],
                                "weights": 0,
                            })
            except Exception:
                pass

        # Channel 3: Pure-Canvas Visual / OCR / Sobel Icon / A11y Fallback (always used when AX tree is thin <8)
        vis = dict(self.visual_policy(obs))
        return _finalize({
            **vis,
            "channel": f"VISUAL_FALLBACK:{(vis.get('_policy_receipt') or {}).get('source', 'UNKNOWN')}",
            "stale": False,
            "petri_guarded": self._petri is not None,
            "a11y_digest": cur_digest,
            "weights": 0,
        })

