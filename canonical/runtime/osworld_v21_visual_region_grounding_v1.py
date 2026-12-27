"""Deterministic visual-region grounding for explicit color/geometry targets."""
from __future__ import annotations

from collections import deque
import hashlib
import io
import math
from typing import Any, Mapping

try:
    from PIL import Image
except Exception:
    Image = None  # type: ignore[assignment]

MAX_PIXELS=2_500_000
GRID_MAX_W=480
GRID_MAX_H=270
MIN_COMPONENT_PIXELS=8

COLORS={
    "red":(220,45,45),
    "green":(45,170,75),
    "blue":(50,100,220),
    "yellow":(225,200,45),
    "orange":(230,130,40),
    "purple":(145,75,190),
    "pink":(225,105,160),
    "black":(25,25,25),
    "white":(235,235,235),
    "gray":(130,130,130),
    "grey":(130,130,130),
}

class VisualGroundingError(ValueError):
    pass

def _distance(p,anchor):
    return math.sqrt(sum((int(p[i])-anchor[i])**2 for i in range(3)))

def _matches(pixel,color):
    r,g,b=pixel
    if color=="black": return max(r,g,b)<=70
    if color=="white": return min(r,g,b)>=205
    if color in {"gray","grey"}:
        return max(r,g,b)-min(r,g,b)<=28 and 65<=sum((r,g,b))/3<=195
    return _distance(pixel,COLORS[color])<=105 and max(r,g,b)-min(r,g,b)>=55

def _components(mask,w,h):
    seen=bytearray(w*h); out=[]
    for idx,val in enumerate(mask):
        if not val or seen[idx]: continue
        q=deque([idx]); seen[idx]=1; pts=[]
        while q:
            n=q.popleft(); pts.append(n); x=n%w; y=n//w
            for nn in (n-1,n+1,n-w,n+w):
                if nn<0 or nn>=w*h or seen[nn] or not mask[nn]: continue
                nx=nn%w; ny=nn//w
                if abs(nx-x)+abs(ny-y)!=1: continue
                seen[nn]=1; q.append(nn)
        if len(pts)<MIN_COMPONENT_PIXELS: continue
        xs=[p%w for p in pts]; ys=[p//w for p in pts]
        x0,x1=min(xs),max(xs)+1; y0,y1=min(ys),max(ys)+1
        bw=x1-x0; bh=y1-y0
        fill=len(pts)/(bw*bh)
        out.append({"area":len(pts),"x0":x0,"y0":y0,"x1":x1,"y1":y1,"fill":fill})
    return out

def _shape_ok(c,shape):
    if not shape: return True
    w=c["x1"]-c["x0"]; h=c["y1"]-c["y0"]
    ratio=w/h if h else 99
    fill=c["fill"]
    if shape=="circle": return 0.72<=ratio<=1.38 and 0.48<=fill<=0.92
    if shape=="square": return 0.78<=ratio<=1.28 and fill>=0.68
    if shape=="rectangle": return fill>=0.60
    return True

def _spatial_ok(cx,cy,w,h,spatial):
    if not spatial: return True
    if spatial=="left": return cx<w*0.5
    if spatial=="right": return cx>w*0.5
    if spatial=="top": return cy<h*0.5
    if spatial=="bottom": return cy>h*0.5
    if spatial=="top-left": return cx<w*0.5 and cy<h*0.5
    if spatial=="top-right": return cx>w*0.5 and cy<h*0.5
    if spatial=="bottom-left": return cx<w*0.5 and cy>h*0.5
    if spatial=="bottom-right": return cx>w*0.5 and cy>h*0.5
    if spatial=="center": return w*0.25<=cx<=w*0.75 and h*0.25<=cy<=h*0.75
    raise VisualGroundingError("SPATIAL_INVALID")

def ground_visual_region(
    screenshot:bytes,*,color:str,shape:str|None=None,spatial:str|None=None
)->dict[str,Any]:
    if not isinstance(screenshot,(bytes,bytearray)) or not screenshot:
        raise VisualGroundingError("SCREENSHOT_REQUIRED")
    data=bytes(screenshot)
    if color not in COLORS: raise VisualGroundingError("COLOR_UNSUPPORTED")
    if shape not in {None,"circle","square","rectangle"}:
        raise VisualGroundingError("SHAPE_UNSUPPORTED")
    if Image is not None:
        try:
            im=Image.open(io.BytesIO(data)).convert("RGB")
        except Exception as exc:
            raise VisualGroundingError("SCREENSHOT_DECODE_FAILED") from exc
        ow,oh=im.size
        if ow<=0 or oh<=0 or ow*oh>MAX_PIXELS:
            raise VisualGroundingError("SCREENSHOT_EXTENT_UNSUPPORTED")
        scale=min(1.0,GRID_MAX_W/ow,GRID_MAX_H/oh)
        if scale<1:
            w=max(1,int(round(ow*scale))); h=max(1,int(round(oh*scale)))
            im=im.resize((w,h),Image.Resampling.BILINEAR)
        else:
            w,h=ow,oh
        pixels=list(im.getdata())
    else:
        try:
            from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb
            rgb, ow, oh, _, _ = decode_png_to_rgb(data, max_dim=max(GRID_MAX_W, GRID_MAX_H))
        except Exception as exc:
            raise VisualGroundingError("SCREENSHOT_DECODE_FAILED") from exc
        h=len(rgb); w=len(rgb[0]) if h else 0
        if ow<=0 or oh<=0 or w<=0 or h<=0 or ow*oh>MAX_PIXELS:
            raise VisualGroundingError("SCREENSHOT_EXTENT_UNSUPPORTED")
        pixels=[px for row in rgb for px in row]
    mask=bytearray(1 if _matches(p,color) else 0 for p in pixels)
    rows=[]
    for c in _components(mask,w,h):
        cx=(c["x0"]+c["x1"]-1)/2; cy=(c["y0"]+c["y1"]-1)/2
        if not _shape_ok(c,shape) or not _spatial_ok(cx,cy,w,h,spatial): continue
        sx=ow/w; sy=oh/h
        rows.append({
            "box":{
                "x0":int(c["x0"]*sx),"y0":int(c["y0"]*sy),
                "x1_exclusive":min(ow,int(math.ceil(c["x1"]*sx))),
                "y1_exclusive":min(oh,int(math.ceil(c["y1"]*sy))),
            },
            "fill_ratio":round(c["fill"],4),
            "grid_area":c["area"],
            "center":{"x":min(ow-1,int(round(cx*sx))),"y":min(oh-1,int(round(cy*sy)))},
        })
    base={
        "schema":"PROJECT_BRAIN_OSWORLD_V21_VISUAL_REGION_GROUNDING_V1",
        "source_sha256":hashlib.sha256(data).hexdigest(),
        "target":{"color":color,"shape":shape,"spatial":spatial},
        "candidate_count":len(rows),
        "candidates":rows,
        "semantic_authority":False,
        "task_specific_policy_data":False,
    }
    if len(rows)!=1:
        return {**base,"pass":False,"reason":"NO_MATCH" if not rows else "AMBIGUOUS_MATCH"}
    return {**base,"pass":True,"reason":"UNIQUE_EXPLICIT_VISUAL_REGION","selected":rows[0],"click_point":rows[0]["center"]}


# ---------------------------------------------------------------------------
# Hybrid Zero-Weight Grounding Extensions (MarkForge SoM + fastparse + UI-Zoomer + GPA SMC)
# ---------------------------------------------------------------------------

def detect_som_elements(screenshot: bytes, *, max_elements: int = 40) -> dict[str, Any]:
    """MarkForge-style deterministic Set-of-Mark candidate extraction without neural weights."""
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb

    data = bytes(screenshot)
    rgb, ow, oh, _, _ = decode_png_to_rgb(data, max_dim=max(GRID_MAX_W, GRID_MAX_H))
    h = len(rgb)
    w = len(rgb[0]) if h else 0
    if ow <= 0 or oh <= 0 or w <= 0 or h <= 0:
        return {"pass": False, "elements": [], "reason": "SCREENSHOT_DECODE_FAILED", "weights": 0}
    sx, sy = ow / w, oh / h
    elements: list[dict[str, Any]] = []
    pixels = [px for row in rgb for px in row]
    badge_idx = 1
    for cname in ("blue", "green", "red", "orange", "yellow", "purple", "pink", "gray"):
        mask = bytearray(1 if _matches(p, cname) else 0 for p in pixels)
        for comp in _components(mask, w, h):
            area_frac = comp["area"] / max(1, w * h)
            if area_frac > 0.25:
                continue  # Banner/background filter
            cx = min(ow - 1, int(round(((comp["x0"] + comp["x1"] - 1) / 2) * sx)))
            cy = min(oh - 1, int(round(((comp["y0"] + comp["y1"] - 1) / 2) * sy)))
            elements.append({
                "badge_id": f"#{badge_idx}",
                "color": cname,
                "bbox": (int(comp["x0"] * sx), int(comp["y0"] * sy), min(ow, int(math.ceil(comp["x1"] * sx))), min(oh, int(math.ceil(comp["y1"] * sy)))),
                "center": (cx, cy),
                "fill_ratio": round(comp["fill"], 3),
                "area": comp["area"],
            })
            badge_idx += 1
            if len(elements) >= max_elements:
                break
        if len(elements) >= max_elements:
            break
    return {"pass": bool(elements), "elements": elements, "orig_size": (ow, oh), "weights": 0}


class FastSplitOCRCache:
    """fastparse-style quad-cached OCR split: caches text quads per image-region hash."""

    def __init__(self) -> None:
        self._quad_cache: dict[str, list[dict[str, Any]]] = {}

    def get_or_extract(self, frame_bytes: bytes, *, extractor: Any = None) -> list[dict[str, Any]]:
        key = hashlib.blake2b(frame_bytes, digest_size=12).hexdigest()
        if key in self._quad_cache:
            return self._quad_cache[key]
        res = extractor(frame_bytes) if callable(extractor) else detect_som_elements(frame_bytes).get("elements", [])
        self._quad_cache[key] = list(res)
        return self._quad_cache[key]


def adaptive_uncertainty_zoom(
    candidates: list[tuple[int, int]],
    orig_w: int,
    orig_h: int,
    *,
    spread_threshold: float = 24.0,
    min_crop: int = 128,
) -> dict[str, Any]:
    """UI-Zoomer-style uncertainty-gated adaptive crop radius via spatial variance."""
    if not candidates:
        return {"zoom_needed": False, "crop": (0, 0, orig_w, orig_h), "center": None, "weights": 0}
    mx = sum(p[0] for p in candidates) / len(candidates)
    my = sum(p[1] for p in candidates) / len(candidates)
    var_x = sum((p[0] - mx) ** 2 for p in candidates) / len(candidates)
    var_y = sum((p[1] - my) ** 2 for p in candidates) / len(candidates)
    spread = math.sqrt(var_x + var_y)
    if spread <= spread_threshold:
        return {"zoom_needed": False, "spread": round(spread, 2), "center": (int(round(mx)), int(round(my))), "crop": (0, 0, orig_w, orig_h), "weights": 0}
    rad = max(min_crop // 2, int(math.ceil(spread * 2.5)))
    x0 = max(0, min(orig_w - 2 * rad, int(round(mx - rad))))
    y0 = max(0, min(orig_h - 2 * rad, int(round(my - rad))))
    return {"zoom_needed": True, "spread": round(spread, 2), "center": (int(round(mx)), int(round(my))), "crop": (x0, y0, min(orig_w, x0 + 2 * rad), min(orig_h, y0 + 2 * rad)), "weights": 0}


class SMCVisualDemoTracker:
    """GPA-style 1-demonstration Sequential Monte Carlo rescaling & readiness calibration."""

    def __init__(self, demo_box: tuple[int, int, int, int], demo_size: tuple[int, int], *, particles: int = 16) -> None:
        self.demo_box = demo_box
        self.demo_size = demo_size
        self.particles = particles

    def localize(self, curr_elements: list[dict[str, Any]], curr_size: tuple[int, int]) -> dict[str, Any]:
        dw, dh = max(1, self.demo_size[0]), max(1, self.demo_size[1])
        cw, ch = max(1, curr_size[0]), max(1, curr_size[1])
        rx, ry = cw / dw, ch / dh
        tx = ((self.demo_box[0] + self.demo_box[2]) * 0.5) * rx
        ty = ((self.demo_box[1] + self.demo_box[3]) * 0.5) * ry
        best = None
        best_dist = float("inf")
        for el in curr_elements:
            cx, cy = el["center"]
            d = math.hypot(cx - tx, cy - ty)
            if d < best_dist:
                best_dist = d
                best = el
        ready = best is not None and best_dist <= max(cw, ch) * 0.15
        return {"ready": ready, "selected": best, "residual_px": round(best_dist, 2), "weights": 0}


def detect_layout_tables_and_text_bands(screenshot: bytes, *, max_bands: int = 40) -> dict[str, Any]:
    """Zero-weight bitmap table grid-line & UI text-band detector (no neural OCR weights)."""
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb

    data = bytes(screenshot)
    rgb, ow, oh, _, _ = decode_png_to_rgb(data, max_dim=max(GRID_MAX_W, GRID_MAX_H))
    h = len(rgb)
    w = len(rgb[0]) if h else 0
    if ow <= 0 or oh <= 0 or w <= 0 or h <= 0:
        return {"pass": False, "grid_rows": [], "grid_cols": [], "text_bands": [], "weights": 0}
    sx, sy = ow / w, oh / h

    # 1. Detect horizontal & vertical uniform divider lines (table / card borders)
    grid_rows: list[int] = []
    for y in range(1, h - 1):
        row = rgb[y]
        mean_diff = sum(abs(row[x][0] - row[0][0]) + abs(row[x][1] - row[0][1]) + abs(row[x][2] - row[0][2]) for x in range(w)) / max(1, w)
        row_up = rgb[y - 1][0]
        if mean_diff < 12.0 and (abs(row[0][0] - row_up[0]) + abs(row[0][1] - row_up[1]) + abs(row[0][2] - row_up[2])) > 25:
            grid_rows.append(int(round(y * sy)))

    grid_cols: list[int] = []
    for x in range(1, w - 1):
        col0 = rgb[0][x]
        mean_diff = sum(abs(rgb[y][x][0] - col0[0]) + abs(rgb[y][x][1] - col0[1]) + abs(rgb[y][x][2] - col0[2]) for y in range(h)) / max(1, h)
        col_lt = rgb[0][x - 1]
        if mean_diff < 12.0 and (abs(col0[0] - col_lt[0]) + abs(col0[1] - col_lt[1]) + abs(col0[2] - col_lt[2])) > 25:
            grid_cols.append(int(round(x * sx)))

    # 2. Detect horizontal contrast transition bands (bitmap glyph/text rows + solid UI element spans)
    active_rows: list[tuple[int, int, int, int]] = []
    for y in range(h):
        row = rgb[y]
        xs = []
        for x in range(1, w):
            d = abs(row[x][0] - row[x - 1][0]) + abs(row[x][1] - row[x - 1][1]) + abs(row[x][2] - row[x - 1][2])
            if d > 60:
                xs.append(x)
        if len(xs) >= 2:
            active_rows.append((y, xs[0], xs[-1], len(xs)))

    text_bands: list[dict[str, Any]] = []
    if active_rows:
        cur_y0, cur_x0, cur_x1, max_edges = active_rows[0]
        cur_y1 = cur_y0
        for y, x0, x1, edges in active_rows[1:]:
            if y <= cur_y1 + 2:
                cur_y1 = y
                cur_x0 = min(cur_x0, x0)
                cur_x1 = max(cur_x1, x1)
                max_edges = max(max_edges, edges)
            else:
                text_bands.append({
                    "kind": "glyph_row" if max_edges >= 6 else "ui_span",
                    "bbox": (int(cur_x0 * sx), int(cur_y0 * sy), min(ow, int(math.ceil((cur_x1 + 1) * sx))), min(oh, int(math.ceil((cur_y1 + 1) * sy)))),
                    "center": (int(round(((cur_x0 + cur_x1) * 0.5) * sx)), int(round(((cur_y0 + cur_y1) * 0.5) * sy))),
                })
                cur_y0, cur_y1, cur_x0, cur_x1, max_edges = y, y, x0, x1, edges
                if len(text_bands) >= max_bands:
                    break
        if len(text_bands) < max_bands:
            text_bands.append({
                "kind": "glyph_row" if max_edges >= 6 else "ui_span",
                "bbox": (int(cur_x0 * sx), int(cur_y0 * sy), min(ow, int(math.ceil((cur_x1 + 1) * sx))), min(oh, int(math.ceil((cur_y1 + 1) * sy)))),
                "center": (int(round(((cur_x0 + cur_x1) * 0.5) * sx)), int(round(((cur_y0 + cur_y1) * 0.5) * sy))),
            })

    return {
        "pass": bool(grid_rows or grid_cols or text_bands),
        "grid_rows": grid_rows,
        "grid_cols": grid_cols,
        "text_bands": text_bands,
        "orig_size": (ow, oh),
        "weights": 0,
    }


def detect_ui_contours_and_buttons(screenshot: bytes, *, max_widgets: int = 40) -> dict[str, Any]:
    """Zero-weight edge-contour rectangular UI widget detector (works on neutral/greyscale UIs)."""
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb

    data = bytes(screenshot)
    rgb, ow, oh, _, _ = decode_png_to_rgb(data, max_dim=max(GRID_MAX_W, GRID_MAX_H))
    h = len(rgb)
    w = len(rgb[0]) if h else 0
    if ow <= 0 or oh <= 0 or w <= 0 or h <= 0:
        return {"pass": False, "widgets": [], "weights": 0}
    sx, sy = ow / w, oh / h

    # Build binary edge mask via 4-neighbor RGB L1 contrast jump > 36
    edge_mask = bytearray(w * h)
    for y in range(1, h - 1):
        row = rgb[y]
        up = rgb[y - 1]
        for x in range(1, w - 1):
            px = row[x]
            lt = row[x - 1]
            u = up[x]
            dx = abs(px[0] - lt[0]) + abs(px[1] - lt[1]) + abs(px[2] - lt[2])
            dy = abs(px[0] - u[0]) + abs(px[1] - u[1]) + abs(px[2] - u[2])
            if dx > 36 or dy > 36:
                edge_mask[y * w + x] = 1

    widgets: list[dict[str, Any]] = []
    for comp in _components(edge_mask, w, h):
        bw = comp["x1"] - comp["x0"]
        bh = comp["y1"] - comp["y0"]
        if bw < 6 or bh < 4 or (bw * bh) > 0.40 * w * h:
            continue
        bx0, by0 = int(comp["x0"] * sx), int(comp["y0"] * sy)
        bx1, by1 = min(ow, int(math.ceil(comp["x1"] * sx))), min(oh, int(math.ceil(comp["y1"] * sy)))
        widgets.append({
            "kind": "ui_widget",
            "bbox": (bx0, by0, bx1, by1),
            "center": (int(round((bx0 + bx1) * 0.5)), int(round((by0 + by1) * 0.5))),
            "aspect": round(bw / max(1, bh), 3),
            "edge_area": comp["area"],
        })
        if len(widgets) >= max_widgets:
            break
    widgets.sort(key=lambda wg: (wg["bbox"][1], wg["bbox"][0]))
    return {"pass": bool(widgets), "widgets": widgets, "orig_size": (ow, oh), "weights": 0}


def ground_relative_target(
    candidates: list[dict[str, Any]],
    anchor_center: tuple[int, int],
    relation: str,
) -> dict[str, Any] | None:
    """Resolve a target element spatially relative to an anchor (`above`, `below`, `left_of`, `right_of`, `nearest`)."""
    ax, ay = anchor_center
    rel = str(relation or "nearest").strip().lower()
    filtered: list[tuple[float, dict[str, Any]]] = []
    for c in candidates:
        cx, cy = c["center"]
        dist = math.hypot(cx - ax, cy - ay)
        if rel == "above" and cy < ay:
            filtered.append((dist, c))
        elif rel == "below" and cy > ay:
            filtered.append((dist, c))
        elif rel == "left_of" and cx < ax:
            filtered.append((dist, c))
        elif rel == "right_of" and cx > ax:
            filtered.append((dist, c))
        elif rel == "nearest":
            filtered.append((dist, c))
    if not filtered:
        return None
    filtered.sort(key=lambda item: item[0])
    return filtered[0][1]


def extract_som_and_glyph_targets(screenshot: bytes, *, max_items: int = 50) -> dict[str, Any]:
    """Zero-weight Set-of-Mark (SoM) grid-tag + bitmap glyph/widget fusion for desktop screenshots."""
    layout = detect_layout_tables_and_text_bands(screenshot, max_bands=max_items)
    contours = detect_ui_contours_and_buttons(screenshot, max_widgets=max_items)
    raw_items: list[dict[str, Any]] = []
    raw_items.extend(contours.get("widgets") or [])
    raw_items.extend(layout.get("text_bands") or [])

    def _iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
        ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
        ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
        if ix1 <= ix0 or iy1 <= iy0:
            return 0.0
        inter = (ix1 - ix0) * (iy1 - iy0)
        ua = max(1, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)
        return inter / ua

    merged: list[dict[str, Any]] = []
    for it in sorted(raw_items, key=lambda x: (x["bbox"][1], x["bbox"][0])):
        bb = tuple(int(v) for v in it["bbox"])
        if any(_iou(bb, tuple(int(v) for v in m["bbox"])) > 0.65 for m in merged):
            continue
        cp = dict(it)
        cp["som_id"] = f"M{len(merged) + 1}"
        merged.append(cp)
        if len(merged) >= max_items:
            break
    return {
        "pass": bool(merged),
        "targets": merged,
        "grid_rows": layout.get("grid_rows") or [],
        "grid_cols": layout.get("grid_cols") or [],
        "orig_size": layout.get("orig_size") or contours.get("orig_size") or (0, 0),
        "weights": 0,
    }


def extract_bitmap_glyph_signature(screenshot: bytes, bbox: tuple[int, int, int, int]) -> dict[str, Any]:
    """Zero-weight 4-quadrant edge/contrast density signature for scale/theme-invariant UI icon/label matching."""
    from canonical.runtime.osworld_v21_zero_model_policy_v1 import decode_png_to_rgb

    rgb, ow, oh, _, _ = decode_png_to_rgb(bytes(screenshot), max_dim=max(GRID_MAX_W, GRID_MAX_H))
    h = len(rgb)
    w = len(rgb[0]) if h else 0
    if ow <= 0 or oh <= 0 or w <= 0 or h <= 0:
        return {"ok": False, "quads": (0.0, 0.0, 0.0, 0.0), "weights": 0}
    sx, sy = w / ow, h / oh
    x0 = max(0, min(w - 1, int(bbox[0] * sx)))
    y0 = max(0, min(h - 1, int(bbox[1] * sy)))
    x1 = max(x0 + 1, min(w, int(math.ceil(bbox[2] * sx))))
    y1 = max(y0 + 1, min(h, int(math.ceil(bbox[3] * sy))))
    mx, my = (x0 + x1) // 2, (y0 + y1) // 2
    q_edge = [0, 0, 0, 0]
    q_tot = [0, 0, 0, 0]
    for y in range(max(1, y0), min(h - 1, y1)):
        for x in range(max(1, x0), min(w - 1, x1)):
            qi = (2 if y >= my else 0) + (1 if x >= mx else 0)
            q_tot[qi] += 1
            px, lt, up = rgb[y][x], rgb[y][x - 1], rgb[y - 1][x]
            if (abs(px[0] - lt[0]) + abs(px[1] - lt[1]) + abs(px[2] - lt[2]) > 36) or (
                abs(px[0] - up[0]) + abs(px[1] - up[1]) + abs(px[2] - up[2]) > 36
            ):
                q_edge[qi] += 1
    quads = tuple(round(q_edge[i] / max(1, q_tot[i]), 4) for i in range(4))
    return {"ok": True, "quads": quads, "aspect": round((x1 - x0) / max(1, y1 - y0), 3), "weights": 0}


def match_bitmap_glyph_targets(
    screenshot: bytes,
    reference_sig: Mapping[str, Any],
    *,
    max_distance: float = 0.25,
    kind_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Zero-weight scale/theme-invariant UI icon/label matching via 4-quadrant edge signatures."""
    ref_q = tuple(float(v) for v in (reference_sig.get("quads") or ()))
    if len(ref_q) != 4:
        return []
    ref_asp = float(reference_sig.get("aspect", 1.0) or 1.0)
    som = extract_som_and_glyph_targets(screenshot)
    matches: list[dict[str, Any]] = []
    for t in som.get("targets") or []:
        if kind_filter is not None and t.get("kind") != kind_filter:
            continue
        sig = extract_bitmap_glyph_signature(screenshot, tuple(int(v) for v in t["bbox"]))
        if not sig.get("ok"):
            continue
        q = sig["quads"]
        q_dist = math.sqrt(sum((q[i] - ref_q[i]) ** 2 for i in range(4)))
        asp_pen = abs(math.log(max(0.1, sig["aspect"]) / max(0.1, ref_asp))) * 0.2
        score = round(q_dist + asp_pen, 4)
        if score <= max_distance:
            item = dict(t)
            item["glyph_sig"] = sig
            item["sig_distance"] = score
            matches.append(item)
    matches.sort(key=lambda m: float(m["sig_distance"]))
    return matches


def ground_by_som_or_relation(
    screenshot: bytes,
    *,
    som_id: str | None = None,
    anchor_center: tuple[int, int] | None = None,
    relation: str = "nearest",
    kind_filter: str | None = None,
) -> dict[str, Any] | None:
    """Resolve a UI target deterministically via SoM tag (`M1..Mk`) or spatial anchor relation."""
    res = extract_som_and_glyph_targets(screenshot)
    targets = res.get("targets") or []
    if som_id:
        sid = str(som_id).strip().upper()
        for t in targets:
            if str(t.get("som_id", "")).upper() == sid:
                return t
    cands = [t for t in targets if (kind_filter is None or t.get("kind") == kind_filter)]
    if anchor_center is not None and cands:
        return ground_relative_target(cands, anchor_center, relation)
    return cands[0] if cands else None


def ground_visual_layout_action(
    instruction: str,
    *,
    screenshot: bytes | None = None,
    ocr_spans: Sequence[Mapping[str, Any]] = (),
    regions: Sequence[Mapping[str, Any]] = (),
) -> dict[str, Any]:
    """Zero-weight Non-DOM Pixel + OCR + Icon Layout Graph Grounder (OSWorld 2.0).

    Fuses pixel SoM contours (`extract_som_and_glyph_targets`), OCR text spans, and
    color/shape region detectors into a unified 2D layout graph with spatial edges
    (`left_of`, `right_of`, `above`, `below`, `inside`) and deterministic grounding.
    """
    import re as _re

    instr = str(instruction or "").strip()
    low = instr.lower()
    nodes: list[dict[str, Any]] = []

    # 1. Collect explicit regions & OCR spans
    for i, sp in enumerate(ocr_spans or ()):
        if not isinstance(sp, Mapping):
            continue
        bb = sp.get("bbox")
        txt = str(sp.get("text") or sp.get("label") or "").strip()
        if isinstance(bb, (list, tuple)) and len(bb) == 4:
            x0, y0, x1, y1 = (int(v) for v in bb)
            nodes.append({
                "id": str(sp.get("id") or f"ocr_{i}"),
                "kind": "ocr",
                "text": txt,
                "bbox": (x0, y0, x1, y1),
                "center": ((x0 + x1) // 2, (y0 + y1) // 2),
                "interactive": True,
            })

    for i, rg in enumerate(regions or ()):
        if not isinstance(rg, Mapping):
            continue
        bb = rg.get("bbox")
        if isinstance(bb, (list, tuple)) and len(bb) == 4:
            x0, y0, x1, y1 = (int(v) for v in bb)
            nodes.append({
                "id": str(rg.get("id") or f"reg_{i}"),
                "kind": str(rg.get("kind") or "widget"),
                "text": str(rg.get("label") or rg.get("caption") or rg.get("color") or "").strip(),
                "color": str(rg.get("color") or ""),
                "shape": str(rg.get("shape") or ""),
                "bbox": (x0, y0, x1, y1),
                "center": ((x0 + x1) // 2, (y0 + y1) // 2),
                "interactive": True,
            })

    # 2. Extract SoM pixel contours + text bands + color/shape targets from PNG screenshot
    orig_size = (0, 0)
    if screenshot:
        try:
            som = extract_som_and_glyph_targets(bytes(screenshot))
            orig_size = tuple(int(v) for v in (som.get("orig_size") or (0, 0)))[:2]  # type: ignore[assignment]
            for it in som.get("targets") or ():
                bb = tuple(int(v) for v in it["bbox"])
                nodes.append({
                    "id": str(it.get("som_id") or f"som_{len(nodes)}"),
                    "kind": str(it.get("kind") or "widget"),
                    "text": str(it.get("som_id") or ""),
                    "bbox": bb,
                    "center": tuple(int(v) for v in it.get("center", ((bb[0] + bb[2]) // 2, (bb[1] + bb[3]) // 2))),
                    "interactive": True,
                })
        except Exception:
            pass

        # Color/shape direct pixel match when instruction mentions a color
        found_color = next((c for c in COLORS if _re.search(rf"\b{c}\b", low)), None)
        found_shape = next((s for s in ("circle", "square", "rectangle") if _re.search(rf"\b{s}\b", low)), None)
        found_spatial = next(
            (sp for sp in ("top-left", "top-right", "bottom-left", "bottom-right", "left", "right", "top", "bottom", "center")
             if sp.replace("-", " ") in low or sp in low),
            None,
        )
        if found_color:
            try:
                vr = ground_visual_region(bytes(screenshot), color=found_color, shape=found_shape, spatial=found_spatial)
                if vr.get("found") and isinstance(vr.get("bbox"), (list, tuple)):
                    bb = tuple(int(v) for v in vr["bbox"])
                    nodes.append({
                        "id": f"color_{found_color}",
                        "kind": "color_region",
                        "text": f"{found_color} {found_shape or ''}".strip(),
                        "color": found_color,
                        "shape": found_shape or "",
                        "bbox": bb,
                        "center": tuple(int(v) for v in vr["center"]),
                        "interactive": True,
                        "direct_score": 18.0,
                    })
            except Exception:
                pass

    if not nodes:
        return {"ok": False, "grounded": False, "reason": "no_visual_nodes", "weights": 0}

    # 3. Parse spatial relation + anchor + target tokens from instruction
    quoted = [q.strip().lower() for q in _re.findall(r"['\"]([^'\"]+)['\"]", instr) if q.strip()]
    rel_map = (
        ("left of ", "left_of"),
        ("to the left of ", "left_of"),
        ("right of ", "right_of"),
        ("to the right of ", "right_of"),
        ("next to ", "nearest"),
        ("beside ", "nearest"),
        ("above ", "above"),
        ("below ", "below"),
        ("under ", "below"),
    )
    rel_kind = None
    anchor_phrase = ""
    target_phrase = low
    for pat, rk in rel_map:
        idx = low.find(pat)
        if idx >= 0:
            rel_kind = rk
            target_phrase = low[:idx].strip()
            anchor_phrase = low[idx + len(pat) :].strip().strip("'\"")
            break

    # Resolve anchor node if spatial relation exists
    anchor_node = None
    if rel_kind and anchor_phrase:
        ap_toks = set(_re.findall(r"[a-z0-9_]+", anchor_phrase))
        best_a = None
        best_as = 0.0
        for nd in nodes:
            nt = str(nd.get("text") or "").lower()
            if not nt:
                continue
            sc = 12.0 if anchor_phrase == nt else (8.0 if anchor_phrase in nt else 0.0)
            nt_toks = set(_re.findall(r"[a-z0-9_]+", nt))
            if ap_toks and nt_toks:
                sc += 4.0 * len(ap_toks & nt_toks) / max(len(ap_toks), 1)
            if sc > best_as:
                best_as = sc
                best_a = nd
        if best_as > 0:
            anchor_node = best_a

    # Ordinal selector (first/second/third/last)
    ord_idx = None
    for ow, oi in (("first", 0), ("1st", 0), ("second", 1), ("2nd", 1), ("third", 2), ("3rd", 2), ("last", -1)):
        if _re.search(rf"\b{ow}\b", low):
            ord_idx = oi
            break

    # 4. Score candidate target nodes using fused OCR/text + color/shape + spatial edge + SoM tags
    t_toks = set(_re.findall(r"[a-z0-9_]+", target_phrase)) - {
        "click", "press", "tap", "select", "open", "the", "a", "an", "on", "button", "icon", "link", "box", "field",
        "first", "second", "third", "last", "1st", "2nd", "3rd",
    }
    scored: list[tuple[float, dict[str, Any]]] = []
    for nd in nodes:
        if anchor_node is not None and nd is anchor_node:
            continue
        sc = float(nd.get("direct_score", 0.0))
        nt = str(nd.get("text") or "").strip().lower()
        for q in quoted:
            if not rel_kind or q in target_phrase:
                if nt == q:
                    sc += 22.0
                elif q in nt:
                    sc += 14.0
        nt_toks = set(_re.findall(r"[a-z0-9_]+", nt))
        if t_toks and nt_toks:
            ov = t_toks & nt_toks
            if ov:
                sc += 10.0 * len(ov) / len(t_toks) + 4.0 * len(ov) / len(nt_toks)
        if nd.get("color") and _re.search(rf"\b{nd['color']}\b", target_phrase):
            sc += 8.0
        if nd.get("shape") and _re.search(rf"\b{nd['shape']}\b", target_phrase):
            sc += 6.0
        if anchor_node is not None and rel_kind:
            ax, ay = anchor_node["center"]
            cx, cy = nd["center"]
            dist = math.hypot(cx - ax, cy - ay)
            ok_dir = (
                (rel_kind == "left_of" and cx < ax)
                or (rel_kind == "right_of" and cx > ax)
                or (rel_kind == "above" and cy < ay)
                or (rel_kind == "below" and cy > ay)
                or rel_kind == "nearest"
            )
            if not ok_dir:
                continue
            sc += 12.0 / (1.0 + dist / 80.0)
        # Prefer compact widget/OCR targets over huge background panels
        bw = max(1, nd["bbox"][2] - nd["bbox"][0])
        bh = max(1, nd["bbox"][3] - nd["bbox"][1])
        if bw * bh < 40000:
            sc += 1.0
        scored.append((sc, nd))

    if not scored:
        return {"ok": False, "grounded": False, "reason": "no_spatial_match", "nodes_count": len(nodes), "weights": 0}

    scored.sort(key=lambda item: (-item[0], item[1]["bbox"][1], item[1]["bbox"][0]))
    if ord_idx is not None and len(scored) > 1:
        top_score = scored[0][0]
        near_top = [nd for sc, nd in scored if sc >= top_score - 1.5]
        near_top.sort(key=lambda nd: (nd["bbox"][1], nd["bbox"][0]))
        picked = near_top[ord_idx] if (-len(near_top) <= ord_idx < len(near_top)) else scored[0][1]
    else:
        picked = scored[0][1]

    return {
        "ok": True,
        "grounded": True,
        "action": "click",
        "node_id": picked["id"],
        "kind": picked["kind"],
        "text": picked.get("text", ""),
        "bbox": list(picked["bbox"]),
        "x": int(picked["center"][0]),
        "y": int(picked["center"][1]),
        "anchor_id": anchor_node["id"] if anchor_node else None,
        "relation": rel_kind,
        "layout_nodes": len(nodes),
        "orig_size": orig_size,
        "weights": 0,
    }


def verify_visual_action_delta(
    before_image: bytes,
    after_image: bytes,
    target_bbox: list[int] | tuple[int, int, int, int] | None = None,
) -> dict[str, Any]:
    """Deterministic zero-weight state-transition verifier for GUI/desktop actions.

    Detects no-op clicks vs localized widget updates vs global screen transitions
    without neural models (inspired by UI-TARS state-transition verification).
    """
    if before_image == after_image:
        return {"changed": False, "outcome": "noop", "changed_ratio": 0.0, "local_ratio": 0.0, "weights": 0}
    if Image is None:
        return {"changed": True, "outcome": "hash_changed", "changed_ratio": 1.0, "local_ratio": 1.0, "weights": 0}
    try:
        im_a = Image.open(io.BytesIO(before_image)).convert("RGB")
        im_b = Image.open(io.BytesIO(after_image)).convert("RGB")
        if im_a.size != im_b.size:
            return {"changed": True, "outcome": "resize_transition", "changed_ratio": 1.0, "local_ratio": 1.0, "weights": 0}
        w, h = im_a.size
        pa = im_a.tobytes()
        pb = im_b.tobytes()
        total_px = max(1, w * h)
        changed_px = 0
        local_px = 0
        local_total = 0
        bx0, by0, bx1, by1 = (int(target_bbox[0]), int(target_bbox[1]), int(target_bbox[2]), int(target_bbox[3])) if target_bbox and len(target_bbox) == 4 else (0, 0, 0, 0)
        has_box = target_bbox is not None and bx1 > bx0 and by1 > by0
        for idx in range(total_px):
            off = idx * 3
            diff = abs(pa[off] - pb[off]) + abs(pa[off + 1] - pb[off + 1]) + abs(pa[off + 2] - pb[off + 2])
            x = idx % w
            y = idx // w
            in_box = has_box and bx0 <= x < bx1 and by0 <= y < by1
            if in_box:
                local_total += 1
            if diff > 24:
                changed_px += 1
                if in_box:
                    local_px += 1
        cr = changed_px / total_px
        lr = (local_px / local_total) if local_total > 0 else cr
        if changed_px == 0:
            outcome = "noop"
        elif cr >= 0.12:
            outcome = "global_transition"
        elif lr > 0.0:
            outcome = "local_widget_update"
        else:
            outcome = "remote_effect"
        return {
            "changed": changed_px > 0,
            "outcome": outcome,
            "changed_pixels": changed_px,
            "changed_ratio": round(cr, 5),
            "local_ratio": round(lr, 5),
            "weights": 0,
        }
    except Exception:
        return {"changed": True, "outcome": "byte_changed", "changed_ratio": 1.0, "local_ratio": 1.0, "weights": 0}


def classify_ui_widget_archetype(
    bbox: list[int] | tuple[int, int, int, int],
    *,
    text: str = "",
    screen_w: int = 1920,
    screen_h: int = 1080,
) -> dict[str, Any]:
    """Zero-weight deterministic geometric UI widget/icon archetype classifier for unlabelled visual regions."""
    x0, y0, x1, y1 = (int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3]))
    w = max(1, x1 - x0)
    h = max(1, y1 - y0)
    aspect = w / float(h)
    area = w * h
    t_low = str(text or "").strip().lower()
    in_top_bar = y1 <= int(0.12 * max(1, screen_h))
    in_right_edge = x0 >= int(0.88 * max(1, screen_w))
    in_left_edge = x1 <= int(0.15 * max(1, screen_w))
    in_bottom_bar = y0 >= int(0.88 * max(1, screen_h))

    if w <= 36 and h <= 36 and 0.7 <= aspect <= 1.4:
        if t_low in ("x", "×", "✕", "close") or (in_top_bar and in_right_edge):
            arch = "close_btn"
        elif in_top_bar and in_left_edge:
            arch = "menu_hamburger"
        elif area <= 484:
            arch = "checkbox"
        else:
            arch = "toolbar_icon"
    elif aspect >= 4.5 and 18 <= h <= 56 and w >= 120:
        if "search" in t_low or "find" in t_low or (in_top_bar and w >= 180):
            arch = "search_bar"
        else:
            arch = "text_input"
    elif aspect >= 6.0 and h <= 22:
        arch = "scrollbar_h" if in_bottom_bar else "slider"
    elif aspect <= 0.18 and w <= 24 and h >= 80 and in_right_edge:
        arch = "scrollbar_v"
    elif 1.4 <= aspect <= 5.0 and 20 <= h <= 56 and w <= 260:
        arch = "dialog_button"
    else:
        arch = "panel_region"
    return {
        "archetype": arch,
        "aspect": round(aspect, 3),
        "area": area,
        "in_top_bar": in_top_bar,
        "weights": 0,
    }




