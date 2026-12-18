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
