#!/usr/bin/env python3
"""Iter AD Slice 3: Non-AX Visual Widget Segmentation, CoAct-1 Code-First CUA + StepLearn,
and External JIT Knowledge Pack + Zero-Mem PPR Retrieval (`0` weights).
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union


def segment_ui_widgets_2d(
    canvas_2d: Sequence[Sequence[Any]],
    *,
    min_w: int = 2,
    min_h: int = 2,
    bg: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Deterministic 2D connected-component UI widget / icon extractor (C++17 fast path, `0` weights)."""
    h = len(canvas_2d)
    w = len(canvas_2d[0]) if h else 0
    if h == 0 or w == 0:
        return []
    if bg is None:
        try:
            from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_segment_ui_widgets_2d
            c_res = cpp_segment_ui_widgets_2d(canvas_2d, min_w=min_w, min_h=min_h)
            if c_res is not None:
                return c_res
        except Exception:
            pass
    if bg is None:
        counts: Dict[str, int] = {}
        for r in range(h):
            for c in range(w):
                k = str(canvas_2d[r][c])
                counts[k] = counts.get(k, 0) + 1
        bg_key = max(counts.items(), key=lambda kv: kv[1])[0]
    else:
        bg_key = str(bg)

    vis = [[False] * w for _ in range(h)]
    widgets: List[Dict[str, Any]] = []
    for sr in range(h):
        for sc in range(w):
            if vis[sr][sc] or str(canvas_2d[sr][sc]) == bg_key:
                continue
            stack = [(sr, sc)]
            vis[sr][sc] = True
            cells: List[Tuple[int, int]] = []
            r0 = r1 = sr
            c0 = c1 = sc
            while stack:
                r, c = stack.pop()
                cells.append((r, c))
                if r < r0: r0 = r
                if r > r1: r1 = r
                if c < c0: c0 = c
                if c > c1: c1 = c
                for dr in (-1, 0, 1):
                    for dc in (-1, 0, 1):
                        if dr == 0 and dc == 0:
                            continue
                        nr, nc = r + dr, c + dc
                        if 0 <= nr < h and 0 <= nc < w and not vis[nr][nc] and str(canvas_2d[nr][nc]) != bg_key:
                            vis[nr][nc] = True
                            stack.append((nr, nc))
            bw = c1 - c0 + 1
            bh = r1 - r0 + 1
            if bw < min_w or bh < min_h:
                continue
            crop = [[canvas_2d[rr][cc] for cc in range(c0, c1 + 1)] for rr in range(r0, r1 + 1)]
            widgets.append({
                "bbox": [c0, r0, c1 + 1, r1 + 1],
                "centroid": [round((c0 + c1 + 1) * 0.5, 2), round((r0 + r1 + 1) * 0.5, 2)],
                "width": bw,
                "height": bh,
                "area": len(cells),
                "crop": crop,
            })
    widgets.sort(key=lambda x: (x["bbox"][1], x["bbox"][0]))
    return widgets


def _decode_raw_pixels(screenshot_bytes: bytes) -> Tuple[int, int, int, List[bytes]]:
    """Pure-stdlib PNG/PPM raw pixel decoder -> `(w, h, bpp, rows)` (`0` weights, `0` PIL)."""
    import struct
    import zlib

    if not screenshot_bytes:
        return 0, 0, 0, []
    w = h = 0
    rgb_rows: List[bytes] = []
    bpp = 3
    if screenshot_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        pos = 8
        idat = bytearray()
        color_type = 2
        bit_depth = 8
        while pos + 8 <= len(screenshot_bytes):
            length, ctype = struct.unpack(">I4s", screenshot_bytes[pos : pos + 8])
            chunk = screenshot_bytes[pos + 8 : pos + 8 + length]
            pos += 12 + length
            if ctype == b"IHDR" and len(chunk) >= 13:
                w, h, bit_depth, color_type = struct.unpack(">IIBB", chunk[:10])
            elif ctype == b"IDAT":
                idat.extend(chunk)
            elif ctype == b"IEND":
                break
        if w <= 0 or h <= 0 or bit_depth != 8 or not idat:
            return 0, 0, 0, []
        bpp = {0: 1, 2: 3, 4: 2, 6: 4}.get(color_type, 0)
        if bpp == 0:
            return 0, 0, 0, []
        raw = zlib.decompress(bytes(idat))
        stride = w * bpp
        if len(raw) < h * (stride + 1):
            return 0, 0, 0, []
        prev = bytearray(stride)
        for r in range(h):
            off = r * (stride + 1)
            filt = raw[off]
            scan = bytearray(raw[off + 1 : off + 1 + stride])
            if filt == 1:
                for i in range(bpp, stride):
                    scan[i] = (scan[i] + scan[i - bpp]) & 0xFF
            elif filt == 2:
                for i in range(stride):
                    scan[i] = (scan[i] + prev[i]) & 0xFF
            elif filt == 3:
                for i in range(stride):
                    a = scan[i - bpp] if i >= bpp else 0
                    scan[i] = (scan[i] + ((a + prev[i]) >> 1)) & 0xFF
            elif filt == 4:
                for i in range(stride):
                    a = scan[i - bpp] if i >= bpp else 0
                    b = prev[i]
                    c = prev[i - bpp] if i >= bpp else 0
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                    scan[i] = (scan[i] + pr) & 0xFF
            rgb_rows.append(bytes(scan))
            prev = scan
    elif screenshot_bytes.startswith(b"P6"):
        m_ppm = re.match(rb"P6\s+(\d+)\s+(\d+)\s+(\d+)\s", screenshot_bytes)
        if not m_ppm:
            return 0, 0, 0, []
        w, h = int(m_ppm.group(1)), int(m_ppm.group(2))
        bpp = 3
        pix = screenshot_bytes[m_ppm.end() :]
        if len(pix) < w * h * 3:
            return 0, 0, 0, []
        for r in range(h):
            rgb_rows.append(pix[r * w * 3 : (r + 1) * w * 3])
    else:
        return 0, 0, 0, []
    return w, h, bpp, rgb_rows


def _sample_rows_to_canvas(
    w: int,
    h: int,
    bpp: int,
    rgb_rows: Sequence[bytes],
    gw: int,
    gh: int,
) -> Tuple[List[List[str]], float, float]:
    sx = w / float(gw)
    sy = h / float(gh)
    canvas: List[List[str]] = []
    for gr in range(gh):
        sr = min(h - 1, int(gr * sy)) if sx == 1.0 and sy == 1.0 else min(h - 1, int((gr + 0.5) * sy))
        row_b = rgb_rows[sr]
        row_out: List[str] = []
        for gc in range(gw):
            sc = min(w - 1, int(gc * sx)) if sx == 1.0 and sy == 1.0 else min(w - 1, int((gc + 0.5) * sx))
            idx = sc * bpp
            if bpp >= 3:
                rv, gv, bv = row_b[idx] >> 5, row_b[idx + 1] >> 5, row_b[idx + 2] >> 5
            else:
                v = row_b[idx] >> 5
                rv = gv = bv = v
            row_out.append(f"{rv}{gv}{bv}")
        canvas.append(row_out)
    return canvas, sx, sy


def decode_screenshot_native_2d(
    screenshot_bytes: bytes,
    *,
    max_dim: int = 1024,
) -> Tuple[List[List[str]], float, float]:
    """Decode PNG/PPM at 1:1 native pixel resolution (`max_dim` cap) so glyphs are never smeared (`0` weights)."""
    w, h, bpp, rgb_rows = _decode_raw_pixels(screenshot_bytes)
    if w <= 0 or h <= 0 or not rgb_rows:
        return [], 1.0, 1.0
    stride = 1
    while max(w // stride, h // stride) > max_dim:
        stride += 1
    gw = max(4, w // stride)
    gh = max(4, h // stride)
    return _sample_rows_to_canvas(w, h, bpp, rgb_rows, gw, gh)


def decode_screenshot_to_canvas_2d(
    screenshot_bytes: bytes,
    *,
    grid_w: int = 32,
    grid_h: int = 24,
) -> Tuple[List[List[str]], float, float]:
    """Pure-stdlib PNG/PPM screenshot decoder -> quantized 2D palette grid (`0` weights, `0` PIL).

    Returns `(canvas_2d, scale_x, scale_y)` where `(col * scale_x, row * scale_y)` maps back to native pixels.
    """
    w, h, bpp, rgb_rows = _decode_raw_pixels(screenshot_bytes)
    if w <= 0 or h <= 0 or not rgb_rows:
        return [], 1.0, 1.0
    gw = max(4, min(grid_w, w))
    gh = max(4, min(grid_h, h))
    return _sample_rows_to_canvas(w, h, bpp, rgb_rows, gw, gh)


def build_som_ui_graph(
    widgets: Sequence[Mapping[str, Any]],
    *,
    sx: float = 1.0,
    sy: float = 1.0,
) -> List[Dict[str, Any]]:
    """ShowUI/OmniParser Set-of-Marks graph pruning: collapse nested identical-centroid widgets."""
    marks: List[Dict[str, Any]] = []
    seen_cells: List[Tuple[float, float]] = []
    for idx, wd in enumerate(widgets):
        cx, cy = wd["centroid"]
        nx, ny = round(cx * sx, 2), round(cy * sy, 2)
        if any(abs(nx - px) < 2.0 * sx and abs(ny - py) < 2.0 * sy for px, py in seen_cells):
            continue
        seen_cells.append((nx, ny))
        bx0, by0, bx1, by1 = wd["bbox"]
        marks.append({
            "mark": f"S{len(marks)}",
            "widget_idx": idx,
            "bbox": [round(bx0 * sx, 1), round(by0 * sy, 1), round(bx1 * sx, 1), round(by1 * sy, 1)],
            "centroid": [nx, ny],
            "area": wd["area"],
        })
    return marks


def ground_non_ax_canvas_step(
    core: Any,
    instruction: str,
    canvas_2d: Optional[Sequence[Sequence[Any]]] = None,
    *,
    atlas: Optional[Mapping[str, Sequence[Sequence[Any]]]] = None,
    ocr_tokens: Sequence[Mapping[str, Any]] = (),
    screenshot_bytes: Optional[bytes] = None,
) -> Dict[str, Any]:
    """Ground a GUI instruction directly onto segmented 2D widgets or raw PNG/PPM screenshots (`0` weights)."""
    toks = list(ocr_tokens)
    sx = sy = 1.0
    raw_pix_cache: Optional[Tuple[int, int, int, List[bytes]]] = None
    if canvas_2d is None and screenshot_bytes:
        rw, rh, rbpp, rrows = _decode_raw_pixels(screenshot_bytes)
        if rw > 0 and rh > 0 and rrows:
            raw_pix_cache = (rw, rh, rbpp, rrows)
            stride = 1
            while max(rw // stride, rh // stride) > 1024:
                stride += 1
            gw = max(4, rw // stride)
            gh = max(4, rh // stride)
            canvas_2d, sx, sy = _sample_rows_to_canvas(rw, rh, rbpp, rrows, gw, gh)
    if canvas_2d is None:
        canvas_2d = []
    widgets = segment_ui_widgets_2d(canvas_2d)
    if screenshot_bytes and not toks:
        try:
            from canonical.runtime.osworld_v21_positioned_ocr_observer_v1 import observe_screenshot
            obs = observe_screenshot(screenshot_bytes)
            for it in obs.get("text_items") or ():
                if isinstance(it, Mapping):
                    toks.append({
                        "text": it.get("text", ""),
                        "left": it.get("left", it.get("x", 0)),
                        "top": it.get("top", it.get("y", 0)),
                        "width": it.get("width", it.get("w", 10)),
                        "height": it.get("height", it.get("h", 10)),
                    })
        except Exception:
            pass
    if canvas_2d and not toks:
        try:
            from canonical.swe_kernel.cpp_egraph_ppr_v1 import cpp_ocr_widgets_5x7
            ocr_hits = cpp_ocr_widgets_5x7(canvas_2d) or []
            for oh in ocr_hits:
                toks.append({
                    "text": oh.get("text", ""),
                    "left": float(oh.get("left", 0)) * sx,
                    "top": float(oh.get("top", 0)) * sy,
                    "width": float(oh.get("width", 0)) * sx,
                    "height": float(oh.get("height", 0)) * sy,
                    "backend": "cpp17_ocr_5x7",
                })
            # Zoom-to-Essence: 1:1 native pixel sub-crop (even on >1024px 1080p/4K screens) & multi-scale integer OCR
            for wd in widgets:
                bx0, by0, bx1, by1 = wd["bbox"]
                if wd["width"] < 6 or wd["height"] < 5:
                    continue
                nbx0, nby0, nbx1, nby1 = bx0 * sx, by0 * sy, bx1 * sx, by1 * sy
                has_hit = any(
                    nbx0 <= float(tk.get("left", 0)) + float(tk.get("width", 0)) * 0.5 <= nbx1
                    and nby0 <= float(tk.get("top", 0)) + float(tk.get("height", 0)) * 0.5 <= nby1
                    for tk in toks
                )
                if has_hit:
                    continue
                if raw_pix_cache is not None and (sx > 1.0 or sy > 1.0):
                    rw, rh, rbpp, rrows = raw_pix_cache
                    rx0 = max(0, int(nbx0) - 2)
                    ry0 = max(0, int(nby0) - 2)
                    rx1 = min(rw, int(nbx1 + 0.99) + 2)
                    ry1 = min(rh, int(nby1 + 0.99) + 2)
                    native_sub_rows = [rrows[r][rx0 * rbpp : rx1 * rbpp] for r in range(ry0, ry1)]
                    crop, _, _ = _sample_rows_to_canvas(rx1 - rx0, ry1 - ry0, rbpp, native_sub_rows, rx1 - rx0, ry1 - ry0)
                    crop_origin_x, crop_origin_y = float(rx0), float(ry0)
                    crop_sx = crop_sy = 1.0
                else:
                    crop = wd["crop"]
                    crop_origin_x, crop_origin_y = float(bx0) * sx, float(by0) * sy
                    crop_sx, crop_sy = sx, sy
                ch_h = len(crop)
                ch_w = len(crop[0]) if ch_h else 0
                if ch_h < 5 or ch_w < 3:
                    continue
                crop_variants = [(crop, 0, 0)]
                if ch_h >= 12 and ch_w >= 16:
                    crop_variants.append(([row[1:-1] for row in crop[1:-1]], 1, 1))
                found_sub = False
                scales = (1, 2, 3) if ch_h >= 14 else (1,)
                for base_crop, off_x, off_y in crop_variants:
                    for k in scales:
                        sub_crop = base_crop if k == 1 else [row[::k] for row in base_crop[::k]]
                        if len(sub_crop) < 5 or (len(sub_crop[0]) if sub_crop else 0) < 3:
                            continue
                        sub_hits = cpp_ocr_widgets_5x7(sub_crop) or []
                        if sub_hits:
                            for oh in sub_hits:
                                toks.append({
                                    "text": oh.get("text", ""),
                                    "left": crop_origin_x + (off_x + float(oh.get("left", 0)) * k) * crop_sx,
                                    "top": crop_origin_y + (off_y + float(oh.get("top", 0)) * k) * crop_sy,
                                    "width": float(oh.get("width", 0)) * k * crop_sx,
                                    "height": float(oh.get("height", 0)) * k * crop_sy,
                                    "backend": f"cpp17_zoom_ocr_5x7_x{k}",
                                })
                            found_sub = True
                            break
                    if found_sub:
                        break
        except Exception:
            pass
    som_marks = build_som_ui_graph(widgets, sx=sx, sy=sy)
    canvas_h = len(canvas_2d)
    canvas_w = len(canvas_2d[0]) if canvas_h else 0

    def _classify_crop_colors(crop: Sequence[Sequence[Any]]) -> set[str]:
        cols: set[str] = set()
        for row in crop:
            for px in row:
                s = str(px).strip()
                r = g_c = b = None
                if isinstance(px, (tuple, list)) and len(px) >= 3:
                    r, g_c, b = int(px[0]), int(px[1]), int(px[2])
                elif len(s) == 3 and s.isdigit() and all(ch <= "7" for ch in s):
                    r, g_c, b = int(s[0]) * 36, int(s[1]) * 36, int(s[2]) * 36
                elif s.startswith("#") and len(s) == 7:
                    try:
                        r, g_c, b = int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16)
                    except ValueError:
                        r = None
                elif s.startswith("rgb(") and s.endswith(")"):
                    parts = [p.strip() for p in s[4:-1].split(",")]
                    if len(parts) >= 3:
                        try:
                            r, g_c, b = int(parts[0]), int(parts[1]), int(parts[2])
                        except ValueError:
                            r = None
                if r is None:
                    continue
                if r >= 170 and g_c < 110 and b < 110:
                    cols.add("red")
                elif g_c >= 160 and r < 120 and b < 120:
                    cols.add("green")
                elif b >= 160 and r < 120 and g_c < 160:
                    cols.add("blue")
                elif r >= 180 and g_c >= 180 and b < 110:
                    cols.add("yellow")
                elif r >= 180 and 90 <= g_c <= 175 and b < 90:
                    cols.add("orange")
                elif r >= 140 and b >= 140 and g_c < 110:
                    cols.add("purple")
                elif g_c >= 160 and b >= 160 and r < 110:
                    cols.add("cyan")
                elif r >= 220 and g_c >= 220 and b >= 220:
                    cols.add("white")
                elif r <= 45 and g_c <= 45 and b <= 45:
                    cols.add("black")
                elif abs(r - g_c) <= 25 and abs(g_c - b) <= 25:
                    cols.update(("gray", "grey"))
        return cols

    _COLOR_WORDS = {"red", "green", "blue", "yellow", "orange", "purple", "cyan", "white", "black", "gray", "grey"}
    _POS_WORDS = {"top", "bottom", "left", "right", "center"}
    _ICON_SYNONYMS = {
        "icon_close": {"close", "dismiss", "cancel", "exit", "x"},
        "icon_menu": {"menu", "drawer", "hamburger", "nav", "navigation"},
        "icon_search": {"search", "find", "lookup", "query", "magnifier"},
        "icon_plus": {"add", "new", "create", "plus"},
        "icon_check": {"check", "confirm", "done", "ok", "accept", "apply"},
        "icon_back": {"back", "prev", "previous", "return"},
        "icon_forward": {"forward", "next", "continue"},
        "icon_play": {"play", "start", "run"},
    }

    def _tok_set(raw_text: str) -> set[str]:
        base = set(re.findall(r"[a-z0-9_]+", str(raw_text or "").lower()))
        expanded = set(base)
        for bt in base:
            if bt in _ICON_SYNONYMS:
                expanded |= _ICON_SYNONYMS[bt]
        return expanded

    q_toks = {
        t for t in re.findall(r"[a-z0-9_]+", str(instruction or "").lower())
        if t not in {"click", "press", "open", "select", "tap", "the", "a", "an", "on", "icon", "button"}
    }
    q_colors = q_toks & _COLOR_WORDS
    q_pos = q_toks & _POS_WORDS
    best: Optional[Dict[str, Any]] = None
    best_sc = -1.0
    for idx, wd in enumerate(widgets):
        bx0, by0, bx1, by1 = wd["bbox"]
        nbx0, nby0, nbx1, nby1 = bx0 * sx, by0 * sy, bx1 * sx, by1 * sy
        sc = 0.0
        matched_icon = None
        if atlas:
            m = core.match_ui_icon_atlas(wd["crop"], atlas)
            if m.get("matched") and m.get("icon"):
                matched_icon = str(m["icon"])
                itoks = set(re.findall(r"[a-z0-9_]+", matched_icon.lower().replace("-", "_")))
                if q_toks & itoks:
                    sc += 2.0 * float(m.get("score", 0.7))
                elif not q_toks:
                    sc += float(m.get("score", 0.7))
        for tk in toks:
            tx = float(tk.get("left", tk.get("x", 0))) + float(tk.get("width", tk.get("w", 0))) * 0.5
            ty = float(tk.get("top", tk.get("y", 0))) + float(tk.get("height", tk.get("h", 0))) * 0.5
            if nbx0 <= tx <= nbx1 and nby0 <= ty <= nby1:
                ttoks = _tok_set(str(tk.get("text") or ""))
                ov = len(q_toks & ttoks)
                if ov > 0:
                    sc += 1.5 * ov
        if q_colors:
            w_colors = _classify_crop_colors(wd["crop"])
            cov = len(q_colors & w_colors)
            if cov > 0:
                sc += 1.5 * cov
        if (q_pos or q_toks & {"close", "dismiss", "x", "corner", "menu", "back"}) and canvas_w > 0 and canvas_h > 0:
            cx_rel = wd["centroid"][0] / canvas_w
            cy_rel = wd["centroid"][1] / canvas_h
            w_pos: set[str] = set()
            if cy_rel <= 0.45: w_pos.add("top")
            if cy_rel >= 0.55: w_pos.add("bottom")
            if cx_rel <= 0.45: w_pos.add("left")
            if cx_rel >= 0.55: w_pos.add("right")
            if 0.25 <= cx_rel <= 0.75 and 0.25 <= cy_rel <= 0.75: w_pos.add("center")
            pov = len(q_pos & w_pos)
            if pov > 0:
                sc += 1.0 * pov
            bw_w, bh_w = max(1, bx1 - bx0), max(1, by1 - by0)
            is_compact_sq = (0.55 <= (bw_w / bh_w) <= 1.8) and (bw_w <= canvas_w * 0.20) and (bh_w <= canvas_h * 0.25)
            if (q_toks & {"close", "dismiss", "x"}) and is_compact_sq and cy_rel <= 0.35 and cx_rel >= 0.65:
                sc += 1.25
            elif ("corner" in q_toks) and (cy_rel <= 0.25 or cy_rel >= 0.75) and (cx_rel <= 0.25 or cx_rel >= 0.75):
                sc += 0.9
            elif (q_toks & {"menu", "back"}) and is_compact_sq and cy_rel <= 0.35 and cx_rel <= 0.35:
                sc += 1.1
        if sc > best_sc:
            best_sc = sc
            nx, ny = round(wd["centroid"][0] * sx, 2), round(wd["centroid"][1] * sy, 2)
            best = {
                "widget_idx": idx,
                "bbox": [round(nbx0, 1), round(nby0, 1), round(nbx1, 1), round(nby1, 1)],
                "centroid": [nx, ny],
                "x": nx,
                "y": ny,
                "icon": matched_icon,
                "score": round(sc, 4),
            }
    # Direct borderless OCR-word grounding (handles multi-glyph words not enclosed by a border container)
    for tidx, tk in enumerate(toks):
        ttoks = _tok_set(str(tk.get("text") or ""))
        ov = len(q_toks & ttoks)
        if ov > 0:
            sc_tok = 1.6 * ov
            if sc_tok > best_sc:
                tx0 = float(tk.get("left", tk.get("x", 0)))
                ty0 = float(tk.get("top", tk.get("y", 0)))
                tw = float(tk.get("width", tk.get("w", 0)))
                th = float(tk.get("height", tk.get("h", 0)))
                nx, ny = round(tx0 + tw * 0.5, 2), round(ty0 + th * 0.5, 2)
                best_sc = sc_tok
                best = {
                    "widget_idx": -1 - tidx,
                    "bbox": [round(tx0, 1), round(ty0, 1), round(tx0 + tw, 1), round(ty0 + th, 1)],
                    "centroid": [nx, ny],
                    "x": nx,
                    "y": ny,
                    "text": str(tk.get("text") or ""),
                    "icon": None,
                    "score": round(sc_tok, 4),
                }
    if (best is None or best_sc <= 0.0) and widgets and not q_toks and not atlas and not toks:
        salient_idx, salient_wd = max(enumerate(widgets), key=lambda kv: (kv[1]["area"], -kv[0]))
        nx, ny = round(salient_wd["centroid"][0] * sx, 2), round(salient_wd["centroid"][1] * sy, 2)
        bx0, by0, bx1, by1 = salient_wd["bbox"]
        return {
            "grounded": True,
            "mode": "canvas_layout_fallback",
            "widget_count": len(widgets),
            "som_marks": som_marks,
            "target": {
                "widget_idx": salient_idx,
                "bbox": [round(bx0 * sx, 1), round(by0 * sy, 1), round(bx1 * sx, 1), round(by1 * sy, 1)],
                "centroid": [nx, ny],
                "x": nx,
                "y": ny,
                "area": salient_wd["area"],
                "score": 0.5,
            },
            "weights": 0,
        }
    return {
        "grounded": best is not None and best_sc > 0.0,
        "mode": "non_ax_widget_segment" if (best is not None and best_sc > 0.0) else "non_ax_unmatched",
        "widget_count": len(widgets),
        "som_marks": som_marks,
        "target": best if (best is not None and best_sc > 0.0) else None,
        "weights": 0,
    }


def execute_cua_coact_steplearn(
    core: Any,
    goal: str,
    actions: Sequence[Mapping[str, Any]],
    a11y_nodes_seq: Sequence[Sequence[Mapping[str, Any]]] = (),
    *,
    canvas_seq: Sequence[Sequence[Sequence[Any]]] = (),
    atlas: Optional[Mapping[str, Sequence[Sequence[Any]]]] = None,
    ocr_tokens_seq: Sequence[Sequence[Mapping[str, Any]]] = (),
    episode_id: str = "cua_ep",
    prefer_code_first: bool = True,
) -> Dict[str, Any]:
    """`CoAct-1` code-first + `StepLearn` (`R_t`) + Non-AX Widget Grounder (`0` weights)."""
    kb = getattr(core, "world_kb", None)
    if kb is None:
        from canonical.runtime._zw_world_kb import get_default_world_kb
        kb = get_default_world_kb()
        core.world_kb = kb

    # 1. CoAct-1 Code-First Routing: programmatic shell/script route when no GUI click is strictly needed
    low = str(goal or "").lower()
    if prefer_code_first and not actions and any(k in low for k in ("chmod", "python", "mkdir", "grep", "curl", "pytest", "bash", "file", "json", "csv")):
        from canonical.runtime._zw_repograph_and_jit_kb_v1 import compile_tura_command_dag

        dag = compile_tura_command_dag(goal)
        if dag.get("nodes") or dag.get("steps") or dag.get("commands"):
            hyp = kb.steplearn_record_runtime(episode_id, f"cua:{low[:60]}", "coact_code_first", "dag_compiled")
            return {
                "ok": True,
                "mode": "coact_code_first",
                "dag": dag,
                "steplearn_hypothesis": hyp,
                "executed": int(dag.get("step_count") or len(dag.get("nodes") or ())),
                "weights": 0,
            }

    # 2. GUI execution with hybrid A11y -> Non-AX 2D widget fallback -> StepLearn R_t runtime update
    steps_out: List[Dict[str, Any]] = []
    prev_names: set[str] = set()
    halted_reason: Optional[str] = None
    for idx, act in enumerate(list(actions)[:64]):
        instr = str(act.get("instruction") or goal or "")
        nodes = a11y_nodes_seq[idx] if idx < len(a11y_nodes_seq) else ()
        ocrs = ocr_tokens_seq[idx] if idx < len(ocr_tokens_seq) else ()
        canvas = canvas_seq[idx] if idx < len(canvas_seq) else None

        # Check runtime StepLearn R_t hints from earlier steps in this same episode
        sl_hints = kb.steplearn_query(episode_id, instr, limit=2)
        g = core.ground_ui_hybrid(
            instr,
            nodes,
            ocr_tokens=ocrs,
            canvas_2d=canvas,
            icon_atlas=atlas,
            expected_bbox=act.get("expected_bbox"),
            max_layout_shift_px=float(act.get("max_layout_shift_px", 24.0)),
        )
        if not g.get("grounded") and g.get("mode") != "stale_layout_rejected" and canvas is not None:
            g_vis = ground_non_ax_canvas_step(core, instr, canvas, atlas=atlas, ocr_tokens=ocrs)
            if g_vis.get("grounded"):
                g = g_vis

        cur_names = {
            str(n.get("name") or n.get("label") or "")
            for n in nodes
            if isinstance(n, Mapping) and str(n.get("name") or n.get("label") or "").strip()
        }
        added = sorted(cur_names - prev_names) if idx > 0 else sorted(cur_names)
        removed = sorted(prev_names - cur_names) if idx > 0 else []
        prev_names = cur_names

        if g.get("grounded"):
            kb.steplearn_record_runtime(
                episode_id,
                f"ui:{instr[:60]}",
                str(g.get("mode") or "ui_act"),
                "grounded_ok",
                payload={"target": g.get("target")},
            )
        else:
            kb.record_negative_attempt(f"ui:{instr[:60]}", str(g.get("mode") or "failed"), reason="GROUNDING_FAILED")
            halted_reason = str(g.get("mode") or "ungrounded")

        steps_out.append({
            "step": idx,
            "grounded": bool(g.get("grounded")),
            "mode": g.get("mode"),
            "target": g.get("target"),
            "ax_added": added,
            "ax_removed": removed,
            "steplearn_hints_used": len(sl_hints),
        })
        if not g.get("grounded"):
            break

    return {
        "ok": halted_reason is None,
        "mode": "coact_gui_steplearn",
        "executed": len(steps_out),
        "halted_reason": halted_reason,
        "steps": steps_out,
        "weights": 0,
    }


def solve_knowledge_query_ppr_jit(
    core: Any,
    query: str,
    *,
    extra_packs: Sequence[Union[str, Path]] = (),
    extra_docs: Sequence[Mapping[str, Any]] = (),
    limit: int = 5,
) -> Dict[str, Any]:
    """Mount external JIT packs + Zero-Mem PPR + EverMemOS sufficiency check + ReMeFS demand-driven JIT (`0` weights)."""
    import importlib.util as _ilu_kb
    from canonical.runtime._zw_world_kb import mount_kb_pack, solve_science_prose

    core.auto_mount_zero_weight_knowledge(".")
    kb = core.world_kb
    mounted_records = 0
    for kp in extra_packs:
        p = Path(kp)
        if p.is_file():
            mounted_records += int(mount_kb_pack(p, kb=kb))

    pack_hits = kb.query_kb_pack_fts(query, limit=max(5, int(limit)))
    docs_to_index: List[Dict[str, Any]] = [
        {"id": f"pack:{h.get('domain')}:{h.get('title')}", "title": str(h.get("title") or ""), "text": str(h.get("body") or ""), "meta": {"source": "kb_pack", "domain": h.get("domain", "")}}
        for h in pack_hits
    ]
    for i, d in enumerate(extra_docs):
        docs_to_index.append({
            "id": str(d.get("id") or f"ext_{i}"),
            "title": str(d.get("title") or f"ext_{i}"),
            "text": str(d.get("text") or d.get("body") or ""),
            "meta": dict(d.get("meta") or {"source": "external_jit"}),
        })
    if docs_to_index:
        kb.zero_mem_index_docs(docs_to_index)

    stop_toks = {
        "what", "which", "who", "where", "when", "why", "how", "is", "are", "was",
        "were", "the", "of", "in", "on", "to", "a", "an", "for", "with", "that",
        "does", "do", "module", "python", "stdlib", "function", "class", "implements",
        "provides", "explain", "find", "return", "returns", "use", "used", "using",
        "work", "works", "working",
    }
    q_toks = list(dict.fromkeys(
        t for t in re.findall(r"[a-z0-9_]+", str(query or "").lower())
        if len(t) >= 3 and t not in stop_toks
    ))
    raw_ident_toks = list(dict.fromkeys(
        t for t in re.findall(r"[A-Za-z0-9_]+", str(query or ""))
        if len(t) >= 3 and t.lower() not in stop_toks
    ))

    def _eval_sufficiency(hits: Sequence[Mapping[str, Any]], sci_res: Optional[Mapping[str, Any]]) -> Tuple[bool, List[str]]:
        if isinstance(sci_res, Mapping) and sci_res.get("solved"):
            return True, list(q_toks)
        if not hits or not q_toks:
            return bool(hits), []
        best_cov: set[str] = set()
        for h in list(hits)[:3]:
            blob = f"{h.get('title', '')} {h.get('text', '')} {' '.join(h.get('matched_entities') or ())}".lower()
            cov = {qt for qt in q_toks if qt in blob}
            if len(cov) > len(best_cov):
                best_cov = cov
        need = min(len(q_toks), max(1, (len(q_toks) + 1) // 2))
        if len(q_toks) >= 2:
            need = max(need, 2)
        top_id = str(hits[0].get("id") or "")
        if top_id.startswith("pack:") and len(best_cov) < len(q_toks):
            return False, sorted(best_cov)
        return len(best_cov) >= need and float(hits[0].get("ppr_score") or 0.0) > 0.0, sorted(best_cov)

    ppr_res = kb.zero_mem_ppr_retrieve(query, limit=limit)
    sci = solve_science_prose(query)
    sufficient, covered_toks = _eval_sufficiency(ppr_res.get("hits", []), sci)

    demand_jit_triggered = False
    bridge_expanded = False
    if not sufficient and q_toks:
        # 1. Auto-compile any named Python modules (including CamelCase -> stdlib lookup),
        #    CLI tools (`shutil.which`), or workspace `.md` docs on demand
        import shutil as _sh_kb

        dyn_mods: List[str] = []
        dyn_clis: List[List[str]] = []
        dyn_md_recs: List[Dict[str, Any]] = []
        ws_root = Path(".")
        dotted_mods = re.findall(r"[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+", str(query or ""))
        cand_mod_names = list(dict.fromkeys(
            q_toks[:8]
            + [re.sub(r"[^a-z0-9_]", "", rt.lower()) for rt in raw_ident_toks[:8]]
            + [dm.rsplit(".", 1)[0] for dm in dotted_mods[:6]]
            + dotted_mods[:6]
        ))
        zdocs = kb.__dict__.get("_zero_mem_docs", {})
        for qt in cand_mod_names:
            if not qt:
                continue
            try:
                if _ilu_kb.find_spec(qt) is not None:
                    existing_mod = zdocs.get(f"stdlib:{qt}", {})
                    if "Classes:" not in str(existing_mod.get("text") or "") and qt not in dyn_mods:
                        dyn_mods.append(qt)
            except Exception:
                pass
            if len(qt) >= 3 and _sh_kb.which(qt) is not None and f"cli:{qt} --help:0" not in zdocs:
                dyn_clis.append([qt, "--help"])
        md_pool = list(ws_root.glob("*.md")) + list((ws_root / "canonical").glob("*.md"))
        for mdf in md_pool[:32]:
            low_m = mdf.stem.lower()
            if any(qt in low_m for qt in q_toks[:6]):
                try:
                    mtxt = mdf.read_text(encoding="utf-8", errors="ignore").strip()
                    if mtxt:
                        dyn_md_recs.append({
                            "id": f"md_jit:{mdf.name}",
                            "title": mdf.stem,
                            "text": mtxt[:3000],
                            "meta": {"kind": "markdown_jit", "path": str(mdf)},
                        })
                except OSError:
                    pass
        jit_sources: List[Dict[str, Any]] = []
        if dyn_mods:
            jit_sources.append({"kind": "stdlib_modules", "modules": dyn_mods})
        if dyn_clis:
            jit_sources.append({"kind": "cli_help", "commands": dyn_clis[:3]})
        if dyn_md_recs:
            jit_sources.append({"kind": "records", "docs": dyn_md_recs[:4]})
        if jit_sources:
            kb.jit_compile_knowledge_stream(jit_sources, max_docs_per_source=32)
            demand_jit_triggered = True
        elif hasattr(kb, "ingest_workspace_and_stdlib_jit"):
            ws_res = kb.ingest_workspace_and_stdlib_jit(max_repo_files=80)
            if not ws_res.get("cached"):
                demand_jit_triggered = True

        # 2. EverMemOS bridge-entity round-2 query expansion
        bridges: List[str] = []
        for h in (ppr_res.get("hits") or [])[:2]:
            for be in (h.get("bridge_entities") or [])[:2]:
                if str(be) not in q_toks:
                    bridges.append(str(be))
        expanded_q = f"{query} {' '.join(bridges[:4])}".strip() if bridges else query
        bridge_expanded = bool(bridges)
        ppr_res = kb.zero_mem_ppr_retrieve(expanded_q, limit=limit)
        sufficient, covered_toks = _eval_sufficiency(ppr_res.get("hits", []), sci)

    return {
        "query": str(query),
        "science_solved": sci,
        "mounted_external_records": mounted_records,
        "fts_hits": pack_hits,
        "ppr_hits": ppr_res.get("hits", []),
        "seed_entities": ppr_res.get("seed_entities", []),
        "ppr_backend": ppr_res.get("backend", "python_ppr"),
        "sufficiency": {
            "sufficient": sufficient,
            "demand_jit_triggered": demand_jit_triggered,
            "bridge_expanded": bridge_expanded,
            "covered_tokens": covered_toks,
        },
        "weights": 0,
    }


def probe_arc3_dynamics_o1(
    step_fn: Any,
    initial_grid: Sequence[Sequence[int]],
    actions: Sequence[Any] = ("up", "down", "left", "right"),
) -> Dict[str, Any]:
    """`CosmoLang` + `arcpilot`-inspired O(1) active transition prober with `(grid_sig, action)` loop-avoidance (`0` weights)."""
    def _grid_sig(grid: Sequence[Sequence[int]]) -> Tuple[Tuple[int, ...], ...]:
        return tuple(tuple(int(v) for v in row) for row in grid)

    def _find_non_bg_centroids(grid: Sequence[Sequence[int]]) -> Dict[int, Tuple[float, float, int]]:
        counts: Dict[int, int] = {}
        for row in grid:
            for v in row:
                counts[int(v)] = counts.get(int(v), 0) + 1
        if not counts:
            return {}
        bg = max(counts.items(), key=lambda kv: kv[1])[0]
        sums: Dict[int, List[float]] = {}
        for r, row in enumerate(grid):
            for c, v in enumerate(row):
                iv = int(v)
                if iv == bg:
                    continue
                ent = sums.setdefault(iv, [0.0, 0.0, 0])
                ent[0] += r
                ent[1] += c
                ent[2] += 1
        return {k: (round(v[0] / v[2], 3), round(v[1] / v[2], 3), int(v[2])) for k, v in sums.items()}

    cur_grid = initial_grid
    base_c = _find_non_bg_centroids(cur_grid)
    action_effects: Dict[str, Dict[str, Any]] = {}
    seen_pairs: set[Tuple[Tuple[Tuple[int, ...], ...], str]] = set()
    noop_pairs_skipped = 0
    probes = 0
    for act in actions:
        pair_key = (_grid_sig(cur_grid), str(act))
        if pair_key in seen_pairs:
            noop_pairs_skipped += 1
            continue
        seen_pairs.add(pair_key)
        probes += 1
        out = step_fn(act)
        nxt_grid = out[0] if isinstance(out, tuple) else out
        nxt_c = _find_non_bg_centroids(nxt_grid)
        deltas: Dict[int, Tuple[float, float]] = {}
        recolored: List[int] = []
        for col, (r0, c0, n0) in base_c.items():
            if col in nxt_c:
                r1, c1, _ = nxt_c[col]
                if r1 != r0 or c1 != c0:
                    deltas[col] = (round(r1 - r0, 3), round(c1 - c0, 3))
            else:
                recolored.append(col)
        action_effects[str(act)] = {
            "entity_deltas": deltas,
            "disappeared_colors": recolored,
            "appeared_colors": sorted(set(nxt_c) - set(base_c)),
        }
        cur_grid = nxt_grid
        base_c = nxt_c
    # Close ARC-3 dynamics loop into SlottedVersionedEGraph (`DeltaObjects` invariant law)
    egraph_rules_learned = 0
    egraph_eclasses = 0
    try:
        from canonical.swe_kernel.slotted_versioned_egraph_v1 import SlottedVersionedEGraph
        seg = SlottedVersionedEGraph()
        for act_name, eff in action_effects.items():
            for col, (dr, dc) in (eff.get("entity_deltas") or {}).items():
                lhs = f"step(obj(color={col}), {act_name})"
                rhs = f"shift(obj(color={col}), dr={dr}, dc={dc})"
                seg.learn_pair(lhs, rhs, repo="arc3_dynamics")
                egraph_rules_learned += 1
        egraph_eclasses = len(getattr(seg, "rules", ())) or egraph_rules_learned
    except Exception:
        pass
    return {
        "probes": probes,
        "noop_pairs_skipped": noop_pairs_skipped,
        "action_effects": action_effects,
        "egraph_rules_learned": egraph_rules_learned,
        "egraph_eclasses": egraph_eclasses,
        "weights": 0,
    }


def plan_epistemic_world_model(
    adapter: Any,
    instruction: str,
    *,
    field_values: Optional[Mapping[str, Any]] = None,
    memory: Optional[Dict[str, Any]] = None,
    max_steps: int = 32,
) -> Dict[str, Any]:
    """Delegate A11y/HTTP world planning to `epistemic_world_model_planner_v1` (`0` weights)."""
    from canonical.runtime.epistemic_world_model_planner_v1 import solve_with_epistemic_world_model

    out = dict(solve_with_epistemic_world_model(
        adapter,
        instruction,
        field_values=field_values,
        memory=memory,
        max_steps=max_steps,
    ))
    out["weights"] = 0
    return out


class ArcPilotController:
    """`Zhiyilang/arcpilot`-style hypothesize -> discriminating probe -> confirm -> exploit controller (`0` weights)."""

    def __init__(
        self,
        actions: Sequence[Any] = ("up", "down", "left", "right"),
        *,
        total_budget: int = 60,
        tail_reserve: int = 12,
        confirm_threshold: int = 2,
    ) -> None:
        self.actions = list(actions)
        self.total_budget = max(1, int(total_budget))
        self.tail_reserve = max(0, min(self.total_budget - 1, int(tail_reserve)))
        self.confirm_threshold = max(1, int(confirm_threshold))
        self.seen_noop_pairs: set[Tuple[Tuple[Tuple[int, ...], ...], str]] = set()
        self.hypotheses: Dict[str, Dict[str, Any]] = {
            str(a): {"consistent_hits": 0, "delta": None, "refuted": False, "attempts": 0}
            for a in self.actions
        }
        self.steps_used = 0
        self.stall_count = 0

    @staticmethod
    def grid_sig(grid: Sequence[Sequence[int]]) -> Tuple[Tuple[int, ...], ...]:
        return tuple(tuple(int(v) for v in row) for row in grid)

    @staticmethod
    def _agent_centroid(grid: Sequence[Sequence[int]], agent_color: Optional[int] = None) -> Optional[Tuple[float, float]]:
        counts: Dict[int, int] = {}
        for row in grid:
            for v in row:
                iv = int(v)
                counts[iv] = counts.get(iv, 0) + 1
        if not counts:
            return None
        bg = max(counts.items(), key=lambda kv: kv[1])[0]
        target = agent_color
        if target is None:
            non_bg = [(cnt, col) for col, cnt in counts.items() if col != bg]
            if not non_bg:
                return None
            non_bg.sort()
            target = non_bg[0][1]
        pts = [(r, c) for r, row in enumerate(grid) for c, v in enumerate(row) if int(v) == target]
        if not pts:
            return None
        return (sum(r for r, _ in pts) / len(pts), sum(c for _, c in pts) / len(pts))

    def select_action(
        self,
        grid: Sequence[Sequence[int]],
        *,
        goal_pos: Optional[Tuple[float, float]] = None,
        agent_color: Optional[int] = None,
    ) -> Dict[str, Any]:
        sig = self.grid_sig(grid)
        remaining = max(0, self.total_budget - self.steps_used)
        in_tail_reserve = remaining <= self.tail_reserve

        # 1. Test-first: pick an untested or unconfirmed action not in seen_noop_pairs (unless in tail reserve)
        if not in_tail_reserve and self.stall_count < 3:
            for a in self.actions:
                sa = str(a)
                h = self.hypotheses[sa]
                if (sig, sa) in self.seen_noop_pairs:
                    continue
                if h["consistent_hits"] < self.confirm_threshold and not h["refuted"]:
                    return {"action": a, "phase": "probe", "remaining_budget": remaining}

        # 2. Exploit confirmed hypotheses (score toward goal_pos when provided)
        pos = self._agent_centroid(grid, agent_color=agent_color)
        best_action = None
        best_score = -1e18
        for a in self.actions:
            sa = str(a)
            if (sig, sa) in self.seen_noop_pairs:
                continue
            h = self.hypotheses[sa]
            if h["delta"] is not None:
                dr, dc = h["delta"]
                if goal_pos is not None and pos is not None:
                    nr, nc = pos[0] + dr, pos[1] + dc
                    dist = abs(goal_pos[0] - nr) + abs(goal_pos[1] - nc)
                    sc = -dist + (2.0 if h["consistent_hits"] >= self.confirm_threshold else 0.0)
                else:
                    sc = float(h["consistent_hits"])
                if sc > best_score:
                    best_score = sc
                    best_action = a
        if best_action is not None:
            return {"action": best_action, "phase": "exploit" if not in_tail_reserve else "tail_exploit", "remaining_budget": remaining}

        # 3. Explore fallback (never repeat known no-op pair if any fresh pair exists)
        for a in self.actions:
            if (sig, str(a)) not in self.seen_noop_pairs:
                return {"action": a, "phase": "explore", "remaining_budget": remaining}
        return {"action": self.actions[0], "phase": "fallback", "remaining_budget": remaining}

    def observe(
        self,
        prev_grid: Sequence[Sequence[int]],
        action: Any,
        next_grid: Sequence[Sequence[int]],
        *,
        agent_color: Optional[int] = None,
    ) -> Dict[str, Any]:
        self.steps_used += 1
        sa = str(action)
        sig_prev = self.grid_sig(prev_grid)
        sig_next = self.grid_sig(next_grid)
        h = self.hypotheses.setdefault(sa, {"consistent_hits": 0, "delta": None, "refuted": False, "attempts": 0})
        h["attempts"] += 1
        if sig_prev == sig_next:
            self.seen_noop_pairs.add((sig_prev, sa))
            self.stall_count += 1
            return {"changed": False, "stall_count": self.stall_count, "hypothesis": dict(h)}

        self.stall_count = 0
        p0 = self._agent_centroid(prev_grid, agent_color=agent_color)
        p1 = self._agent_centroid(next_grid, agent_color=agent_color)
        if p0 is not None and p1 is not None:
            delta = (round(p1[0] - p0[0], 3), round(p1[1] - p0[1], 3))
            if h["delta"] is None:
                h["delta"] = delta
                h["consistent_hits"] = 1
            elif h["delta"] == delta:
                h["consistent_hits"] += 1
            else:
                h["delta"] = delta
                h["consistent_hits"] = 1
                h["refuted"] = False
        return {"changed": True, "stall_count": self.stall_count, "hypothesis": dict(h)}

    def run_episode(
        self,
        step_fn: Any,
        initial_grid: Sequence[Sequence[int]],
        *,
        goal_pos: Optional[Tuple[float, float]] = None,
        agent_color: Optional[int] = None,
        success_fn: Optional[Any] = None,
        max_steps: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Execute a complete live interactive episode (probe -> confirm -> exploit -> tail_reserve)."""
        cur = initial_grid
        cap = int(max_steps) if max_steps is not None else self.total_budget
        trace: List[Dict[str, Any]] = []
        solved = False
        for _ in range(max(1, min(cap, self.total_budget))):
            if success_fn is not None and bool(success_fn(cur)):
                solved = True
                break
            sel = self.select_action(cur, goal_pos=goal_pos, agent_color=agent_color)
            act = sel["action"]
            out = step_fn(act)
            if isinstance(out, tuple) and len(out) >= 2:
                nxt, done = out[0], bool(out[1])
            else:
                nxt, done = out, False
            obs = self.observe(cur, act, nxt, agent_color=agent_color)
            trace.append({"action": act, "phase": sel["phase"], "changed": obs["changed"]})
            cur = nxt
            if done or (success_fn is not None and bool(success_fn(cur))):
                solved = True
                break
        return {
            "solved": solved,
            "steps_used": self.steps_used,
            "noop_pairs_suppressed": len(self.seen_noop_pairs),
            "trace": trace,
            "final_grid": cur,
            "weights": 0,
        }


