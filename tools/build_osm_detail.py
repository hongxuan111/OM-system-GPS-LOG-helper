#!/usr/bin/env python3
"""Build high-detail offline raster tiles (z7-z15) from OpenStreetMap vector tiles.

Data source: OpenFreeMap public planet vector tiles (OpenStreetMap data, ODbL 1.0),
downloaded with plain HTTP range/tile requests and decoded by tools/mvt.py.
Every output tile is rendered locally by our own Pillow renderer in GPS Studio's
teal-orange style, so the tiles are original artwork derived from ODbL data:

    * output PNG 256x256, XYZ scheme, 128-colour palette (same layout as the
      Natural Earth tiles under maps/tiles/<z>/<x>/<y>.png)
    * z <= 14: each tile is rendered from the vector tile of the same zoom
    * z == 15: rendered from the parent z14 vector tile at 4x resolution and
      sliced into its four children (genuine z15 crispness, no upscaling)
    * tiles are merged into maps/manifest.json (coverage, maxzoom, attribution)

Usage:
    python tools/build_osm_detail.py                       # all regions
    python tools/build_osm_detail.py --only kuala-lumpur-detail --preview
    python tools/build_osm_detail.py --download-only --jobs 12
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import mvt  # noqa: E402

MAPS_DIR = ROOT / "maps"
TILES_DIR = MAPS_DIR / "tiles"
CACHE_DIR = ROOT / ".cache_osm"
REGIONS_FILE = HERE / "osm_regions.json"
SOURCE_TILEJSON = "https://tiles.openfreemap.org/planet/latest.pmtiles"
SOURCE_MAXZOOM = 14
OUTPUT_MAXZOOM = 15
UA = "GPSStudio-offline-builder/1.0 (+https://github.com/; OSM ODbL tiles)"


# --------------------------------------------------------------------------- #
#  Style (Japanese teal-orange palette, consistent with the Natural Earth pack)
# --------------------------------------------------------------------------- #
LAND = (244, 239, 229)
WATER = (169, 211, 229)
WATER_LINE = (146, 198, 223)
BUILDING = (233, 216, 197)
BUILDING_LINE = (211, 188, 165)
CASING = (214, 196, 173)

ORANGE = (242, 163, 92)
ORANGE_D = (217, 133, 63)
ORANGE_L = (246, 179, 107)
PEACH = (253, 207, 154)
SECONDARY = (252, 224, 186)

LANDCOVER_COLORS = {
    "wood": (201, 224, 202), "forest": (197, 222, 199),
    "grass": (214, 232, 207), "park": (212, 231, 206), "garden": (218, 235, 211),
    "golf_course": (209, 230, 203), "recreation_ground": (215, 233, 208),
    "farmland": (236, 235, 206), "orchard": (232, 234, 207), "plant_nursery": (232, 234, 207),
    "wetland": (207, 227, 218), "sand": (242, 231, 205), "beach": (242, 231, 205),
    "rock": (228, 223, 214), "bare_rock": (228, 223, 214), "ice": (236, 241, 243),
}

LANDUSE_COLORS = {
    "residential": (246, 238, 226), "neighbourhood": (246, 238, 226),
    "suburb": (246, 238, 226), "quarter": (246, 238, 226),
    "commercial": (249, 228, 214), "retail": (251, 224, 208),
    "industrial": (235, 227, 222), "railway": (230, 222, 217), "military": (232, 222, 217),
    "school": (243, 235, 214), "university": (243, 235, 214), "college": (243, 235, 214),
    "kindergarten": (243, 235, 214), "hospital": (250, 226, 220),
    "cemetery": (214, 229, 216), "pitch": (205, 228, 200), "playground": (220, 235, 211),
    "stadium": (244, 224, 210), "track": (231, 220, 206), "quarry": (228, 219, 212),
    "zoo": (212, 231, 206), "theme_park": (212, 231, 206), "park": (214, 232, 208),
    "grass": (214, 232, 208), "garden": (214, 232, 208), "dam": (191, 219, 232),
    "library": (243, 235, 214), "civic_admin": (241, 232, 221), "bus_station": (235, 227, 222),
}

# class: (fill, casing, width@z14, casing_width@z14, minzoom)
ROAD_STYLE = {
    "motorway": (ORANGE, ORANGE_D, 4.6, 6.8, 7),
    "trunk": (ORANGE_L, ORANGE_D, 4.1, 6.0, 7),
    "primary": (PEACH, (214, 150, 92), 3.7, 5.4, 7),
    "secondary": (SECONDARY, (217, 184, 140), 3.1, 4.6, 8),
    "tertiary": ((255, 253, 249), CASING, 2.5, 3.9, 9),
    "minor": ((255, 253, 249), (218, 203, 184), 1.9, 3.0, 11),
    "service": ((250, 245, 236), (224, 211, 194), 1.3, 2.2, 13),
}
ROAD_ORDER = ["service", "minor", "tertiary", "secondary", "primary", "trunk", "motorway"]
ROAD_LABEL = {  # class: (minzoom, size@minzoom, size growth/zoom, priority, colour)
    "motorway": (10, 8.6, 0.55, 88, (156, 82, 28)),
    "trunk": (10, 8.6, 0.55, 84, (156, 82, 28)),
    "primary": (11, 8.4, 0.5, 80, (150, 88, 40)),
    "secondary": (12, 8.2, 0.45, 70, (112, 96, 82)),
    "tertiary": (13, 8.0, 0.4, 62, (104, 96, 88)),
    "minor": (15, 7.4, 0.25, 30, (108, 108, 108)),
}
# class: (minzoom, size@minzoom, growth, priority)
PLACE_STYLE = {
    "country": (7, 12.0, 0.45, 100),
    "state": (7, 10.5, 0.4, 95),
    "city": (8, 11.0, 0.5, 90),
    "town": (10, 10.0, 0.45, 80),
    "suburb": (12, 9.5, 0.45, 72),
    "village": (12, 9.0, 0.4, 64),
    "quarter": (13, 9.0, 0.4, 56),
    "neighbourhood": (13, 8.5, 0.4, 50),
    "hamlet": (14, 8.4, 0.35, 38),
    "isolated_dwelling": (15, 8.0, 0.2, 20),
}
FONT_LATIN_B = "C:/Windows/Fonts/arialbd.ttf"
FONT_LATIN = "C:/Windows/Fonts/arial.ttf"
FONT_CJK_B = "C:/Windows/Fonts/msyhbd.ttc"
FONT_CJK = "C:/Windows/Fonts/msyh.ttc"
FONT_KR_B = "C:/Windows/Fonts/malgunbd.ttf"
FONT_KR = "C:/Windows/Fonts/malgun.ttf"

_FONT_CACHE: dict = {}


def get_font(px: int, cjk: bool = False, bold: bool = True, kr: bool = False):
    px = max(6, int(round(px)))
    key = (px, cjk, bold, kr)
    f = _FONT_CACHE.get(key)
    if f is not None:
        return f
    if kr:
        path = FONT_KR_B if bold else FONT_KR
        if not os.path.exists(path):
            path = FONT_KR if bold and os.path.exists(FONT_KR) else FONT_KR_B
        if not os.path.exists(path):
            path = FONT_CJK_B if bold else FONT_CJK
    elif cjk:
        path = FONT_CJK_B if bold else FONT_CJK
        if not os.path.exists(path):
            path = FONT_CJK if bold and os.path.exists(FONT_CJK) else FONT_CJK_B
    else:
        path = FONT_LATIN_B if bold else FONT_LATIN
    try:
        f = ImageFont.truetype(path, px)
    except Exception:
        try:
            f = ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", px)
        except Exception:
            f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def _has_hangul(text: str) -> bool:
    return any(0xAC00 <= ord(ch) <= 0xD7AF or 0x1100 <= ord(ch) <= 0x11FF
               or 0x3130 <= ord(ch) <= 0x318F for ch in text)


def font_for(name: str, px: float, bold: bool = True):
    """Pick a font that can actually draw the label (Malgun for Hangul, YaHei for CJK)."""
    if _has_hangul(name):
        return get_font(px, bold=bold, kr=True)
    return get_font(px, cjk=not is_ascii(name), bold=bold)


def is_ascii(text: str) -> bool:
    try:
        text.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


# --------------------------------------------------------------------------- #
#  Tile math
# --------------------------------------------------------------------------- #
def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    lat = max(-85.05112878, min(85.05112878, lat))
    n = 1 << z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return max(0, min(n - 1, x)), max(0, min(n - 1, y))


def region_tile_range(bbox, z: int):
    w, s, e, n = bbox
    x0, y0 = lonlat_to_tile(w, n, z)
    x1, y1 = lonlat_to_tile(e, s, z)
    return x0, x1, min(x0, x1), max(y0, y1) if y0 <= y1 else y1


def bbox_tiles(bbox, z: int):
    w, s, e, n = bbox
    x0, y0 = lonlat_to_tile(w, n, z)
    x1, y1 = lonlat_to_tile(e, s, z)
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    return [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


# --------------------------------------------------------------------------- #
#  Download (cached, resumable, multi-threaded)
# --------------------------------------------------------------------------- #
def _http_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": UA})
    return s


def resolve_template(session: requests.Session, source: str) -> tuple[str, dict]:
    if "{z}" in source:
        return source, {"tiles": [source]}
    r = session.get(source, timeout=40)
    r.raise_for_status()
    tj = r.json()
    return tj["tiles"][0], tj


def _fetch_one(session: requests.Session, template: str, job, cache_dir: Path) -> bool:
    z, x, y = job
    d = cache_dir / str(z) / str(x)
    p = d / f"{y}.pbf"
    ok = d / f"{y}.ok"
    if ok.exists() and p.exists():
        return True
    url = template.format(z=z, x=x, y=y)
    last = ""
    for attempt in range(4):
        try:
            r = session.get(url, timeout=45)
            if r.status_code == 200:
                d.mkdir(parents=True, exist_ok=True)
                tmp = p.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
                tmp.write_bytes(r.content)
                os.replace(tmp, p)
                ok.write_text(str(len(r.content)), encoding="ascii")
                return True
            last = f"HTTP {r.status_code}"
        except Exception as exc:  # network hiccup -> retry
            last = repr(exc)
        time.sleep(0.4 * (attempt + 1))
    print(f"  [warn] failed {url}: {last}", flush=True)
    return False


def download_tiles(template: str, jobs: list, cache_dir: Path, workers: int) -> tuple[int, int]:
    todo = []
    for z, x, y in sorted(jobs):
        d = cache_dir / str(z) / str(x)
        if not ((d / f"{y}.ok").exists() and (d / f"{y}.pbf").exists()):
            todo.append((z, x, y))
    total = len(todo)
    print(f"  cache: {len(jobs) - total} tiles present, {total} to download", flush=True)
    if not todo:
        return 0, 0
    done = failed = 0
    t0 = time.time()
    local = threading.local()

    def task(job):
        nonlocal done, failed
        sess = getattr(local, "sess", None)
        if sess is None:
            sess = local.sess = _http_session()
        ok = _fetch_one(sess, template, job, cache_dir)
        with lock:
            if ok:
                done += 1
                if done % 100 == 0 or done == total:
                    print(f"  downloaded {done}/{total} ({time.time() - t0:.0f}s)", flush=True)
            else:
                failed += 1

    lock = threading.Lock()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(task, j) for j in todo]
        for f in as_completed(futs):
            f.result()
    return done, failed


# --------------------------------------------------------------------------- #
#  Drawing helpers
# --------------------------------------------------------------------------- #
def polygons_of(feat):
    t = feat["type"]
    if t == "Polygon":
        return feat["coords"]
    if t == "MultiPolygon":
        return feat["coords"]
    return []


def lines_of(feat):
    t = feat["type"]
    if t == "LineString":
        return [feat["coords"]]
    if t == "MultiLineString":
        return feat["coords"]
    return []


def points_of(feat):
    if feat["type"] == "Point":
        return feat["coords"]
    return []


def _ring_area(ring) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        s += x1 * y2 - x2 * y1
    return s / 2.0


def draw_dashed(draw, pts, fill, width, dash, gap):
    """Draw a simple dashed polyline; lengths in canvas pixels."""
    if len(pts) < 2:
        return
    on = True
    remain = dash
    cur = [pts[0]]
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        seg = math.hypot(x2 - x1, y2 - y1)
        if seg <= 1e-6:
            continue
        t = 0.0
        while t < seg:
            step = min(remain, seg - t)
            t2 = t + step
            px = x1 + (x2 - x1) * (t2 / seg)
            py = y1 + (y2 - y1) * (t2 / seg)
            if on:
                cur.append((px, py))
            t = t2
            remain -= step
            if remain <= 1e-6:
                if on and len(cur) >= 2:
                    draw.line(cur, fill=fill, width=width, joint="curve")
                on = not on
                remain = dash if on else gap
                cur = [(px, py)] if on else []
    if on and len(cur) >= 2:
        draw.line(cur, fill=fill, width=width, joint="curve")


_HANGUL_FONT_OK = os.path.exists(FONT_KR_B) or os.path.exists(FONT_KR)


def _text_supported(text: str) -> bool:
    """True when our Windows fonts (Arial / Microsoft YaHei / Malgun Gothic) can draw every character.

    Latin (ASCII + Latin-1/Extended-A/B), Greek, Cyrillic, CJK punctuation, kana, Han,
    full-width forms and (when Malgun Gothic exists) Hangul are fine.  Other scripts
    (Thai, Arabic, Hebrew, Devanagari, ...) would render as tofu boxes or need complex
    shaping, so labels in those scripts fall back to ``name_en`` / ``name_int`` or are skipped.
    """
    for ch in text:
        o = ord(ch)
        if (o < 0x250 or 0x0370 <= o <= 0x052F or 0x2000 <= o <= 0x206F
                or 0x3000 <= o <= 0x30FF or 0x3400 <= o <= 0x9FFF
                or 0xF900 <= o <= 0xFAFF or 0xFF00 <= o <= 0xFFEF):
            continue
        if _HANGUL_FONT_OK and (0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F):
            continue
        return False
    return True


def _pick_name(props: dict, prefer_zh: bool = False) -> str | None:
    keys = ("name_zh", "name_en", "name_int", "name") if prefer_zh else ("name_en", "name_int", "name")
    for k in keys:
        v = props.get(k)
        if isinstance(v, str) and v.strip() and _text_supported(v.strip()):
            return v.strip()
    return None


# --------------------------------------------------------------------------- #
#  Renderer
# --------------------------------------------------------------------------- #
def render_tile(z_target: int, layers: dict, S: int = 512, split: bool = False) -> Image.Image:
    """Render one tile (or a parent tile for z15 slice) at S x S pixels.

    S=512 is a 2x supersampled 256 tile.  When split=True the canvas is meant
    to be cut into 2x2 children, label placement keeps text inside quadrants.
    """
    K = S / 256.0
    img = Image.new("RGB", (S, S), LAND)
    d = ImageDraw.Draw(img)

    def ext_of(name):
        return float(layers.get(name, {}).get("extent", 4096) or 4096)

    # ---- 1. landcover -----------------------------------------------------
    for name in ("landcover",):
        lv = layers.get(name)
        if not lv:
            continue
        sc = S / ext_of(name)
        for f in lv["features"]:
            if f["type"] not in ("Polygon", "MultiPolygon"):
                continue
            pr = f["properties"]
            col = LANDCOVER_COLORS.get(pr.get("subclass")) or LANDCOVER_COLORS.get(pr.get("class"))
            if not col:
                continue
            for poly in polygons_of(f):
                if poly and len(poly[0]) >= 3:
                    d.polygon([(x * sc, y * sc) for x, y in poly[0]], fill=col)

    # ---- 2. landuse -------------------------------------------------------
    lv = layers.get("landuse")
    if lv:
        sc = S / ext_of("landuse")
        for f in lv["features"]:
            if f["type"] not in ("Polygon", "MultiPolygon"):
                continue
            pr = f["properties"]
            col = LANDUSE_COLORS.get(pr.get("class"))
            if not col:
                continue
            for poly in polygons_of(f):
                if poly and len(poly[0]) >= 3:
                    d.polygon([(x * sc, y * sc) for x, y in poly[0]], fill=col)

    # ---- 3. water polygons (mask keeps holes such as lake islands) --------
    lv = layers.get("water")
    if lv:
        sc = S / ext_of("water")
        mask = Image.new("L", (S, S), 0)
        md = ImageDraw.Draw(mask)
        any_water = False
        for f in lv["features"]:
            for poly in polygons_of(f):
                for i, ring in enumerate(poly):
                    if len(ring) < 3:
                        continue
                    # MVT: exterior rings have positive area in tile coordinates
                    val = 255 if (i == 0 or _ring_area(ring) > 0) else 0
                    md.polygon([(x * sc, y * sc) for x, y in ring], fill=val)
                    any_water = True
        if any_water:
            img.paste(WATER, (0, 0), mask)
            d = ImageDraw.Draw(img)

    # ---- 4. waterways -----------------------------------------------------
    lv = layers.get("waterway")
    if lv:
        sc = S / ext_of("waterway")
        for f in lv["features"]:
            pr = f["properties"]
            cls = pr.get("subclass") or pr.get("class") or "stream"
            w = {"river": 2.2, "canal": 1.5, "drain": 1.0, "stream": 0.9, "ditch": 0.7}.get(cls, 0.8)
            w = max(1, int(round(w * K * max(0.5, min(1.3, 2 ** ((z_target - 14) * 0.35))))))
            for line in lines_of(f):
                if len(line) >= 2:
                    d.line([(x * sc, y * sc) for x, y in line], fill=WATER_LINE, width=w, joint="curve")

    # ---- 5. aeroway -------------------------------------------------------
    lv = layers.get("aeroway")
    if lv:
        sc = S / ext_of("aeroway")
        for f in lv["features"]:
            pr = f["properties"]
            cls = pr.get("class")
            if f["type"] in ("Polygon", "MultiPolygon"):
                col = (229, 223, 216) if cls in ("runway", "taxiway", "apron") else (234, 228, 222)
                for poly in polygons_of(f):
                    if poly and len(poly[0]) >= 3:
                        d.polygon([(x * sc, y * sc) for x, y in poly[0]], fill=col)
                        if cls in ("runway", "taxiway"):
                            d.line([(x * sc, y * sc) for x, y in poly[0]],
                                   fill=(205, 197, 190), width=max(1, int(round(0.8 * K))))
            elif cls == "runway":
                for line in lines_of(f):
                    if len(line) >= 2:
                        d.line([(x * sc, y * sc) for x, y in line], fill=(214, 206, 198),
                               width=max(1, int(round(3.0 * K))), joint="curve")

    # ---- 6. transportation (group features once) --------------------------
    roads: dict[str, list] = defaultdict(list)
    rails: list = []
    trans = layers.get("transportation")
    if trans:
        sc = S / ext_of("transportation")
        for f in trans["features"]:
            pr = f["properties"]
            cls = str(pr.get("class") or "")
            sub = str(pr.get("subclass") or "")
            if f["type"] in ("Polygon", "MultiPolygon"):
                # pedestrian plazas, station platforms, piers ...
                col = {"pedestrian": (246, 232, 216), "platform": (228, 220, 211),
                       "pier": (230, 220, 208), "parking": (240, 234, 226)}.get(sub, (244, 236, 225))
                for poly in polygons_of(f):
                    if poly and len(poly[0]) >= 3:
                        d.polygon([(x * sc, y * sc) for x, y in poly[0]], fill=col)
                continue
            if not lines_of(f):
                continue
            if cls in ("rail", "transit", "ferry", "aerialway") or sub in (
                    "rail", "subway", "light_rail", "monorail", "tram", "narrow_gauge", "funicular"):
                if cls != "ferry" and cls != "aerialway":
                    rails.append(f)
                continue
            base = cls.replace("_construction", "")
            if base not in ROAD_STYLE:
                base = "service"
            roads[base].append(f)

    # ---- 7. rail / transit (dashed, under roads) --------------------------
    if rails and z_target >= 9:
        sc = S / ext_of("transportation")
        rw = max(1, int(round(1.5 * K * max(0.5, min(1.6, 2 ** ((z_target - 14) * 0.55))))))
        for f in rails:
            for line in lines_of(f):
                pts = [(x * sc, y * sc) for x, y in line]
                draw_dashed(d, pts, (126, 140, 150), rw, 7.0 * K, 5.0 * K)

    # ---- 8. paths, tracks (dashed) ----------------------------------------
    wf = max(0.30, min(2.0, 2.0 ** ((z_target - 14) * 0.8)))
    if z_target >= 13:
        sc = S / ext_of("transportation")
        for cls, col, base_w in (("track", (196, 170, 144), 1.2), ("path", (190, 176, 160), 1.0)):
            if z_target < 13 and cls == "path":
                continue
            pw = max(1, int(round(max(0.8, base_w * wf) * K)))
            for f in roads.pop(cls, []):
                for line in lines_of(f):
                    draw_dashed(d, [(x * sc, y * sc) for x, y in line], col, pw, 5.0 * K, 4.0 * K)

    # ---- 9. roads: casing pass then fill pass for each class --------------
    sc = S / ext_of("transportation")
    for cls in ROAD_ORDER:
        feats = roads.get(cls)
        if not feats:
            continue
        fill, casing, w14, c14, minz = ROAD_STYLE[cls]
        if z_target < minz:
            continue
        w = max(0.75, w14 * wf)
        cw = max(w + 0.7, c14 * wf)
        wi = max(1, int(round(w * K)))
        ci = max(wi + 1, int(round(cw * K)))
        for f in feats:
            for line in lines_of(f):
                if len(line) >= 2:
                    d.line([(x * sc, y * sc) for x, y in line], fill=casing, width=ci, joint="curve")
        for f in feats:
            for line in lines_of(f):
                if len(line) >= 2:
                    d.line([(x * sc, y * sc) for x, y in line], fill=fill, width=wi, joint="curve")

    # ---- 10. boundaries ---------------------------------------------------
    lv = layers.get("boundary")
    if lv:
        sc = S / ext_of("boundary")
        for f in lv["features"]:
            pr = f["properties"]
            lvl = int(pr.get("admin_level") or 0)
            if lvl == 0 and pr.get("maritime"):
                continue
            if lvl == 2:
                bw, col, dash, gap = 1.6, (130, 144, 152), 9.0, 5.0
            elif lvl == 4 or pr.get("subclass") in ("state", "province"):
                bw, col, dash, gap = 1.1, (158, 170, 176), 7.0, 5.0
            else:
                bw, col, dash, gap = 0.9, (172, 182, 187), 5.0, 5.0
            if z_target < 9 and lvl != 2:
                continue
            for line in lines_of(f):
                pts = [(x * sc, y * sc) for x, y in line]
                draw_dashed(d, pts, col, max(1, int(round(bw * K))), dash * K, gap * K)

    # ---- 11. buildings ----------------------------------------------------
    lv = layers.get("building")
    if lv and z_target >= 13:
        sc = S / ext_of("building")
        mask = Image.new("L", (S, S), 0)
        md = ImageDraw.Draw(mask)
        outlines = []
        any_b = False
        for f in lv["features"]:
            pr = f["properties"]
            h = pr.get("render_height") or 0
            col = BUILDING
            try:
                if float(h) >= 40:
                    col = (226, 205, 183)
                elif float(h) >= 14:
                    col = (230, 210, 189)
            except Exception:
                pass
            # bucket by colour: draw simple two-tone via separate masks
            for poly in polygons_of(f):
                for i, ring in enumerate(poly):
                    if len(ring) < 3:
                        continue
                    val = 255 if (i == 0 or _ring_area(ring) > 0) else 0
                    md.polygon([(x * sc, y * sc) for x, y in ring], fill=val)
                    any_b = True
                    if i == 0:
                        outlines.append(ring)
        if any_b:
            img.paste(BUILDING, (0, 0), mask)
            d = ImageDraw.Draw(img)
            ow = max(1, int(round(0.75 * K)))
            for ring in outlines:
                d.line([(x * sc, y * sc) for x, y in ring], fill=BUILDING_LINE, width=ow, joint="curve")

    # ---- 12. labels -------------------------------------------------------
    lab = _draw_labels(z_target, layers, S, K, split)
    if lab is not None:
        img = Image.alpha_composite(img.convert("RGBA"), lab).convert("RGB")
    return img


def _draw_labels(z: int, layers: dict, S: int, K: float, split: bool) -> Image.Image | None:
    lab = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lab)
    placed: list[tuple[float, float, float, float]] = []

    def allowed_box(cx, cy, w, h):
        if split:
            half = S / 2.0
            qx = 0 if cx < half else 1
            qy = 0 if cy < half else 1
            m = 3.0 * K
            x0, y0 = qx * half + m, qy * half + m
            x1, y1 = (qx + 1) * half - m, (qy + 1) * half - m
        else:
            m = 3.0 * K
            x0, y0, x1, y1 = m, m, S - m, S - m
            half = None
        if w / 2.0 > (x1 - x0) / 2.0 or h / 2.0 > (y1 - y0) / 2.0:
            return None
        if cx - w / 2.0 < x0 or cx + w / 2.0 > x1 or cy - h / 2.0 < y0 or cy + h / 2.0 > y1:
            return None
        return (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)

    def overlaps(box):
        for px0, py0, px1, py1 in placed:
            if box[0] < px1 + 1.5 * K and box[2] > px0 - 1.5 * K and box[1] < py1 + 1.5 * K and box[3] > py0 - 1.5 * K:
                return True
        return False

    def emit_point(text, font, fill, cx, cy, stroke, priority, italic=False):
        if not text:
            return
        bb = ld.textbbox((0, 0), text, font=font, anchor="mm", stroke_width=stroke)
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        box = allowed_box(cx, cy, w, h)
        if box is None or overlaps(box):
            return
        ld.text((cx, cy), text, font=font, fill=fill, anchor="mm",
                stroke_width=stroke, stroke_fill=(255, 251, 244, 225))
        placed.append(box)

    # ---------------- place names (highest priority first) -----------------
    lv = layers.get("place")
    cands = []
    if lv:
        sc = S / float(lv.get("extent", 4096) or 4096)
        for f in lv["features"]:
            props = f["properties"]
            cls = str(props.get("class") or "")
            st = PLACE_STYLE.get(cls)
            if not st or z < st[0]:
                continue
            pts = points_of(f)
            if not pts:
                continue
            x, y = pts[0]
            if x < 0 or y < 0 or x >= lv.get("extent", 4096) or y >= lv.get("extent", 4096):
                continue  # buffered copy from a neighbouring tile
            name = _pick_name(props, prefer_zh=cls in ("country", "state"))
            if not name:
                continue
            minz, base, grow, prio = st
            size = min(20.0 if cls not in ("country", "state") else 17.0, base + grow * (z - minz))
            rank = props.get("rank")
            try:
                rank = float(rank) if rank is not None else 10.0
            except Exception:
                rank = 10.0
            cands.append((prio - min(rank, 10) * 0.4, cls, name, size, x * sc, y * sc, rank))
    cands.sort(key=lambda c: -c[0])
    seen_place = set()
    n_place = 0
    for prio, cls, name, size, cx, cy, rank in cands:
        key = (name, int(cx // (60 * K)), int(cy // (60 * K)))
        if key in seen_place:
            continue
        fpx = font_for(name, size * K, bold=cls in ("country", "state", "city", "town"))
        col = {"country": (47, 62, 70, 255), "state": (62, 78, 86, 255),
               "city": (44, 58, 66, 255), "town": (52, 68, 76, 255)}.get(cls, (76, 92, 100, 245))
        if cls in ("village", "hamlet", "isolated_dwelling"):
            col = (88, 100, 106, 235)
        before = len(placed)
        emit_point(name, fpx, col, cx, cy, max(1, int(round(1.1 * K))), prio)
        if len(placed) > before:
            seen_place.add(key)
            n_place += 1
        if n_place >= 34:
            break

    # ---------------- road names (rotated along the road) ------------------
    lv = layers.get("transportation_name")
    rcands = []
    if lv:
        E = float(lv.get("extent", 4096) or 4096)
        sc = S / E
        for f in lv["features"]:
            props = f["properties"]
            cls = str(props.get("class") or "")
            sub = str(props.get("subclass") or "")
            st = ROAD_LABEL.get(cls)
            if not st or z < st[0] or sub == "junction":
                continue
            lines = lines_of(f)
            if not lines:
                continue
            name = _pick_name(props)
            if not name or len(name) > 30:
                continue
            minz, base, grow, prio, col = st
            size = min(12.5, base + grow * (z - minz))
            # choose the longest line and its arc-midpoint
            best = None
            for line in lines:
                pts = [(x * sc, y * sc) for x, y in line]
                # keep only parts near this tile
                length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
                if length > 0 and (best is None or length > best[0]):
                    best = (length, pts)
            if not best:
                continue
            rcands.append((prio, name, cls, size, best[1], best[0], col))
    rcands.sort(key=lambda c: -c[0])
    seen_road = set()
    n_road = 0
    for prio, name, cls, size, pts, length, col in rcands:
        if name in seen_road:
            continue
        # arc midpoint
        half = length / 2.0
        acc = 0.0
        mid = None
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            seg = math.hypot(x2 - x1, y2 - y1)
            if acc + seg >= half and seg > 1e-6:
                t = (half - acc) / seg
                mid = (x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
                ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
                break
            acc += seg
        if mid is None:
            continue
        cx, cy = mid
        ang = (-ang) % 360  # PIL rotates counter-clockwise; canvas y is down
        if ang > 90 and ang < 270:
            ang -= 180
        fpx = font_for(name, size * K, bold=cls in ("motorway", "trunk", "primary"))
        sw = max(1, int(round(1.0 * K)))
        # quick size estimate before creating the rotated bitmap
        bb = ld.textbbox((0, 0), name, font=fpx, anchor="mm", stroke_width=sw)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if length < max(tw * 1.15, 20 * K):
            continue
        if split:
            half_s = S / 2.0
            qx, qy = (0 if cx < half_s else 1), (0 if cy < half_s else 1)
            m = 3.0 * K
            # rough pre-check
            if (cx - tw * 0.55 < qx * half_s + m or cx + tw * 0.55 > (qx + 1) * half_s - m or
                    cy - tw * 0.55 < qy * half_s + m or cy + tw * 0.55 > (qy + 1) * half_s - m):
                continue
        elif (cx - tw * 0.55 < 3 * K or cx + tw * 0.55 > S - 3 * K or
              cy - tw * 0.55 < 3 * K or cy + tw * 0.55 > S - 3 * K):
            continue
        # render horizontal label, then rotate
        pad = 4
        tmp = Image.new("RGBA", (int(tw) + pad * 2, int(th) + pad * 2), (0, 0, 0, 0))
        td = ImageDraw.Draw(tmp)
        td.text((tmp.width / 2.0, tmp.height / 2.0), name, font=fpx, fill=col + (250,), anchor="mm",
                stroke_width=sw, stroke_fill=(255, 252, 246, 232))
        if abs(ang) > 0.5:
            tmp = tmp.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
        w, h = tmp.size
        # real bbox must satisfy the allowed quadrant/tile
        if split:
            half_s = S / 2.0
            qx, qy = (0 if cx < half_s else 1), (0 if cy < half_s else 1)
            m = 2.0 * K
            if (cx - w / 2.0 < qx * half_s + m or cx + w / 2.0 > (qx + 1) * half_s - m or
                    cy - h / 2.0 < qy * half_s + m or cy + h / 2.0 > (qy + 1) * half_s - m):
                continue
        box = (cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0)
        if box[0] < 0 or box[1] < 0 or box[2] > S or box[3] > S:
            continue
        if overlaps(box):
            continue
        lab.alpha_composite(tmp, (int(round(box[0])), int(round(box[1]))))
        placed.append(box)
        seen_road.add(name)
        n_road += 1
        if n_road >= 16:
            break

    # ---------------- lake names -------------------------------------------
    lv = layers.get("water_name")
    if lv and z >= 13:
        sc = S / float(lv.get("extent", 4096) or 4096)
        for f in lv["features"]:
            pts = points_of(f)
            if not pts:
                continue
            props = f["properties"]
            cls = str(props.get("class") or "")
            if cls not in ("lake", "reservoir", "pond"):
                continue
            name = _pick_name(props)
            if not name:
                continue
            size = min(12.0, 8.2 + 0.5 * (z - 13))
            fpx = font_for(name, size * K, bold=False)
            x, y = pts[0]
            emit_point(name, fpx, (64, 118, 142, 240), x * sc, y * sc,
                       max(1, int(round(0.9 * K))), 20)
    return lab


# --------------------------------------------------------------------------- #
#  Worker entry points
# --------------------------------------------------------------------------- #
def _decode_cached(cache_dir_str: str, z: int, x: int, y: int) -> dict:
    p = Path(cache_dir_str) / str(z) / str(x) / f"{y}.pbf"
    raw = p.read_bytes()
    if not raw:
        return {}
    return mvt.decode_tile(raw)


def _save_tile(img256: Image.Image, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    q = img256.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    q.save(path, optimize=True)


def worker_job(job):
    """job = (kind, z, x, y, children_or_none, maps_dir_str, cache_dir_str)"""
    kind, z, x, y, children, maps_dir_s, cache_s = job
    maps_dir = Path(maps_dir_s)
    t0 = time.time()
    try:
        if kind == "single":
            layers = _decode_cached(cache_s, z, x, y)
            img = render_tile(z, layers, S=512, split=False).resize((256, 256), Image.Resampling.LANCZOS)
            _save_tile(img, maps_dir / "tiles" / str(z) / str(x) / f"{y}.png")
            return ("ok", 1, 1)
        else:  # parent of z15 children
            layers = _decode_cached(cache_s, z, x, y)
            big = render_tile(z + 1, layers, S=1024, split=True)
            saved = 0
            for cx, cy in children:
                qx, qy = cx % 2, cy % 2
                crop = big.crop((qx * 512, qy * 512, (qx + 1) * 512, (qy + 1) * 512))
                _save_tile(crop.resize((256, 256), Image.Resampling.LANCZOS),
                           maps_dir / "tiles" / str(z + 1) / str(cx) / f"{cy}.png")
                saved += 1
            return ("ok", saved, 1)
    except Exception as exc:  # report and continue
        import traceback
        return ("err", f"{kind} z{z}/{x}/{y}: {exc}\n{traceback.format_exc()}", 1)


# --------------------------------------------------------------------------- #
#  Manifest
# --------------------------------------------------------------------------- #
def update_manifest(regions: list, source_template: str, tilejson: dict | None, merged_z_step=1):
    man_path = MAPS_DIR / "manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8")) if man_path.exists() else {}
    man.setdefault("name", "GPS Studio Offline Basemap")
    man["version"] = 2
    man["tile_size"] = 256
    man["format"] = "png"
    man["scheme"] = "xyz"

    # drop coverage previously contributed by the OSM regions (and any z15 leftovers),
    # so removed / edited regions never leave stale rectangles behind
    prev_osm = set()
    for c in (man.get("detail") or {}).get("coverage", []):
        try:
            prev_osm.add((int(c["z"]), int(c["x0"]), int(c["x1"]), int(c["y0"]), int(c["y1"])))
        except Exception:
            continue
    cov = []
    for c in man.get("coverage", []):
        rec = (int(c["z"]), int(c["x0"]), int(c["x1"]), int(c["y0"]), int(c["y1"]))
        if rec[0] > SOURCE_MAXZOOM or rec in prev_osm:
            continue
        cov.append(list(rec))
    cset = {tuple(c) for c in cov}

    # regions metadata: keep Natural Earth regions, replace osm ones by name
    old_regions = [r for r in (man.get("regions") or []) if isinstance(r, dict)]
    osm_names = {r["name"] for r in regions}
    out_regions = [r for r in old_regions if r.get("name") not in osm_names]
    for r in regions:
        out_regions.append({
            "name": r["name"], "label": r.get("label", r["name"]), "bbox": r["bbox"],
            "minzoom": r["minzoom"], "maxzoom": r["maxzoom"], "source": "osm-vector",
        })
        for z in range(int(r["minzoom"]), int(r["maxzoom"]) + 1):
            if z <= SOURCE_MAXZOOM:
                tiles = bbox_tiles(r["bbox"], z)
                rect = (z, min(t[1] for t in tiles), max(t[1] for t in tiles),
                        min(t[2] for t in tiles), max(t[2] for t in tiles))
            else:
                # z > source_maxzoom: children of the z14 parent rectangle (2x2 per parent)
                par = bbox_tiles(r["bbox"], SOURCE_MAXZOOM)
                rect = (z, min(t[1] for t in par) * 2, max(t[1] for t in par) * 2 + 1,
                        min(t[2] for t in par) * 2, max(t[2] for t in par) * 2 + 1)
            if rect not in cset:
                cov.append(list(rect))
                cset.add(rect)

    # count tiles & bytes actually on disk
    n_tiles = 0
    total_bytes = 0
    max_z = 0
    for zdir in sorted(TILES_DIR.iterdir()):
        if not zdir.is_dir() or not zdir.name.isdigit():
            continue
        z = int(zdir.name)
        for xdir in zdir.iterdir():
            if xdir.is_dir():
                for f in xdir.iterdir():
                    if f.suffix == ".png":
                        n_tiles += 1
                        total_bytes += f.stat().st_size
                        if z > max_z:
                            max_z = z
    man["coverage"] = [{"z": z, "x0": x0, "x1": x1, "y0": y0, "y1": y1} for z, x0, x1, y0, y1 in sorted(cset)]
    man["minzoom"] = min(c["z"] for c in man["coverage"])
    man["maxzoom"] = max(max(c["z"] for c in man["coverage"]), max_z)
    man["regions"] = out_regions
    man["tiles"] = n_tiles
    man["bytes"] = total_bytes
    man["generated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # merged data-source metadata
    detail = man.get("detail") or {}
    detail.update({
        "source": "OpenStreetMap contributors via OpenFreeMap planet vector tiles",
        "url": source_template,
        "license": "ODbL 1.0 (OpenStreetMap data); rendered tiles by GPS Studio",
        "attribution": "© OpenStreetMap contributors",
        "style": "GPS Studio teal-orange renderer (tools/build_osm_detail.py)",
        "source_maxzoom": SOURCE_MAXZOOM,
        "output_maxzoom": max_z,
    })
    if tilejson:
        detail["tiles_url"] = tilejson.get("tiles", [source_template])[0]
    detail["updated"] = man["generated"]
    # remember the rectangles added by OSM regions so the next update can replace them cleanly
    new_osm = []
    for r in regions:
        for z in range(int(r["minzoom"]), int(r["maxzoom"]) + 1):
            if z <= SOURCE_MAXZOOM:
                tiles = bbox_tiles(r["bbox"], z)
                rect = (z, min(t[1] for t in tiles), max(t[1] for t in tiles),
                        min(t[2] for t in tiles), max(t[2] for t in tiles))
            else:
                par = bbox_tiles(r["bbox"], SOURCE_MAXZOOM)
                rect = (z, min(t[1] for t in par) * 2, max(t[1] for t in par) * 2 + 1,
                        min(t[2] for t in par) * 2, max(t[2] for t in par) * 2 + 1)
            new_osm.append({"z": rect[0], "x0": rect[1], "x1": rect[2], "y0": rect[3], "y1": rect[4]})
    detail["coverage"] = new_osm
    man["detail"] = detail
    src = man.get("source", "")
    man["source"] = ("Natural Earth (public domain) for the global overview z0–z6; "
                     "OpenStreetMap contributors (ODbL) via OpenFreeMap vector tiles for high-detail regions")
    man["attribution"] = ("全球概览 © Natural Earth（公有领域）· 高细节区域 © OpenStreetMap contributors（ODbL）")
    man["license"] = ("Natural Earth: public domain · OpenStreetMap data: ODbL 1.0 · "
                      "rendered tiles & pack scripts: MIT")
    man["name"] = "GPS Studio Offline Basemap (Natural Earth + OpenStreetMap)"
    man_path.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    attr = MAPS_DIR / "ATTRIBUTION.txt"
    attr.write_text(
        "GPS Studio Offline Basemap Pack\n"
        "================================\n\n"
        "1) Global overview (z0-z6) and regional Natural Earth layers:\n"
        "   Natural Earth (public domain) - https://www.naturalearthdata.com/\n"
        "   Rendered by tools/build_offline_maps.py (MIT License).\n\n"
        "2) High-detail regions (z7-z15):\n"
        "   Map data (c) OpenStreetMap contributors - https://www.openstreetmap.org/copyright\n"
        "   Licensed under the Open Database License (ODbL) 1.0 - https://opendatacommons.org/licenses/odbl/\n"
        "   Vector tiles delivered by OpenFreeMap (https://openfreemap.org/),\n"
        "   rendered into original PNG tiles by tools/build_osm_detail.py (MIT License).\n"
        "   Derived from OSM data; any public redistribution of these tiles must keep this attribution\n"
        "   and the ODbL share-alike terms for the underlying data.\n\n"
        "High-detail regions:\n"
        + "".join(f"  - {r.get('label', r.get('name'))}  bbox={r.get('bbox')}  z{r.get('minzoom')}-z{r.get('maxzoom')}\n"
                  for r in regions)
        + "\nGenerated: " + man["generated"] + "\n"
          f"Tiles: {n_tiles} ({total_bytes / 1048576.0:.1f} MiB)\n",
        encoding="utf-8",
    )
    return man


# --------------------------------------------------------------------------- #
#  Main
# --------------------------------------------------------------------------- #
def main(argv=None):
    global MAPS_DIR, TILES_DIR, CACHE_DIR, REGIONS_FILE
    ap = argparse.ArgumentParser(description="Render high-detail OSM offline tiles (z7-z15)")
    ap.add_argument("--only", default="", help="comma separated region names from tools/osm_regions.json")
    ap.add_argument("--regions-file", default=str(REGIONS_FILE),
                    help="regions JSON file (default: tools/osm_regions.json; use tools/osm_regions_cn.json for China cities)")
    ap.add_argument("--maps-dir", default=str(MAPS_DIR),
                    help="output maps directory (default: <root>/maps; set to the copy's maps dir for portable builds)")
    ap.add_argument("--cache-dir", default=str(CACHE_DIR), help="tile download cache directory")
    ap.add_argument("--jobs", type=int, default=min(12, os.cpu_count() or 4))
    ap.add_argument("--download-workers", type=int, default=12)
    ap.add_argument("--source", default=SOURCE_TILEJSON, help="TileJSON URL or tile URL template containing {z}{x}{y}")
    ap.add_argument("--preview", default="", help="render preview images for center tiles into this directory instead of full build")
    ap.add_argument("--preview-zooms", default="10,12,13,14,15")
    ap.add_argument("--no-manifest", action="store_true")
    ap.add_argument("--download-only", action="store_true")
    args = ap.parse_args(argv)

    MAPS_DIR = Path(args.maps_dir)
    TILES_DIR = MAPS_DIR / "tiles"
    CACHE_DIR = Path(args.cache_dir)
    REGIONS_FILE = Path(args.regions_file)

    cfg = json.loads(REGIONS_FILE.read_text(encoding="utf-8"))
    regions = cfg["regions"]
    if args.only:
        want = {s.strip() for s in args.only.split(",") if s.strip()}
        regions = [r for r in regions if r["name"] in want]
        if not regions:
            ap.error(f"no region matched --only {args.only}")

    sess = _http_session()
    template, tilejson = resolve_template(sess, args.source)
    print(f"source template: {template}", flush=True)

    # -------- preview mode --------------------------------------------------
    if args.preview:
        outdir = Path(args.preview)
        outdir.mkdir(parents=True, exist_ok=True)
        zooms = [int(z) for z in args.preview_zooms.split(",") if z.strip()]
        r = regions[0]
        w, s, e, n = r["bbox"]
        lon, lat = (w + e) / 2.0, (s + n) / 2.0
        jobs = []
        for z in zooms:
            x, y = lonlat_to_tile(lon, lat, z)
            jobs.append((z, x, y))
        # download source tiles (z15 uses z14 parent)
        src = set()
        for z, x, y in jobs:
            if z <= SOURCE_MAXZOOM:
                src.add((z, x, y))
            else:
                src.add((SOURCE_MAXZOOM, x // 2, y // 2))
        download_tiles(template, sorted(src), CACHE_DIR / "tiles", args.download_workers)
        for z, x, y in jobs:
            t0 = time.time()
            if z <= SOURCE_MAXZOOM:
                layers = _decode_cached(str(CACHE_DIR / "tiles"), z, x, y)
                img = render_tile(z, layers, S=512, split=False).resize((256, 256), Image.Resampling.LANCZOS)
            else:
                layers = _decode_cached(str(CACHE_DIR / "tiles"), SOURCE_MAXZOOM, x // 2, y // 2)
                big = render_tile(z, layers, S=1024, split=True)
                qx, qy = x % 2, y % 2
                img = big.crop((qx * 512, qy * 512, (qx + 1) * 512, (qy + 1) * 512)).resize((256, 256), Image.Resampling.LANCZOS)
            img.convert("RGB").save(outdir / f"{r['name']}_z{z}.png")
            img.resize((768, 768), Image.Resampling.LANCZOS).convert("RGB").save(outdir / f"{r['name']}_z{z}_3x.png")
            print(f"preview z{z} ({x},{y}) {time.time() - t0:.2f}s", flush=True)
        return 0

    # -------- collect needed source + output tiles --------------------------
    outputs = set()
    for r in regions:
        for z in range(int(r["minzoom"]), int(r["maxzoom"]) + 1):
            if z <= SOURCE_MAXZOOM:
                outputs.update(bbox_tiles(r["bbox"], z))
            else:
                for pz, px, py in bbox_tiles(r["bbox"], SOURCE_MAXZOOM):
                    for dx in (0, 1):
                        for dy in (0, 1):
                            outputs.add((z, px * 2 + dx, py * 2 + dy))
    src_tiles = set()
    for z, x, y in outputs:
        if z <= SOURCE_MAXZOOM:
            src_tiles.add((z, x, y))
        else:
            src_tiles.add((SOURCE_MAXZOOM, x // 2, y // 2))

    print(f"regions: {', '.join(r['name'] for r in regions)}")
    print(f"source tiles needed: {len(src_tiles)}  output tiles: {len(outputs)}", flush=True)
    done, failed = download_tiles(template, sorted(src_tiles), CACHE_DIR / "tiles", args.download_workers)
    if failed:
        print(f"WARNING: {failed} source tiles failed to download", flush=True)
    if args.download_only:
        return 0

    # -------- build jobs ----------------------------------------------------
    jobs = []
    children_by_parent: dict = defaultdict(list)
    for z, x, y in sorted(outputs):
        if z <= SOURCE_MAXZOOM:
            jobs.append(("single", z, x, y, None, str(MAPS_DIR), str(CACHE_DIR / "tiles")))
        else:
            children_by_parent[(SOURCE_MAXZOOM, x // 2, y // 2)].append((x, y))
    for (pz, px, py), ch in sorted(children_by_parent.items()):
        jobs.append(("parent", pz, px, py, ch, str(MAPS_DIR), str(CACHE_DIR / "tiles")))
    # largest/slowest first for better load balancing
    jobs.sort(key=lambda j: (0 if j[0] == "parent" else 1, j[1] if j[0] == "parent" else j[1]), reverse=True)

    t0 = time.time()
    ok_tiles = err_tiles = 0
    with ProcessPoolExecutor(max_workers=args.jobs) as ex:
        for i, res in enumerate(ex.map(worker_job, jobs, chunksize=4), 1):
            if res[0] == "ok":
                ok_tiles += res[1]
            else:
                err_tiles += 1
                print("  [error]", res[1], flush=True)
            if i % 100 == 0 or i == len(jobs):
                print(f"  rendered {i}/{len(jobs)} jobs, {ok_tiles} tiles, {time.time() - t0:.0f}s", flush=True)

    if not args.no_manifest:
        man = update_manifest(regions, template, tilejson)
        print(f"manifest: maxzoom={man['maxzoom']} tiles={man['tiles']} bytes={man['bytes'] / 1048576.0:.1f}MiB")
    print(f"done: {ok_tiles} tiles saved, {err_tiles} jobs failed, {time.time() - t0:.0f}s")
    return 1 if err_tiles else 0


if __name__ == "__main__":
    sys.exit(main())
