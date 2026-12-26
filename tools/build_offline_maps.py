#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build GPS Studio's offline basemap pack from Natural Earth (public domain) data.

The output is a plain XYZ raster tile pyramid + ``manifest.json`` that GPS Studio
reads from ``<app>/maps``.  Everything here is reproducible from public-domain
sources (naturalearthdata.com), so the generated pack can be redistributed freely.

Usage (from the repository root)::

    python tools/build_offline_maps.py --out G:/GPSStudio/maps

    # quick preview of the two styles (no tiles written)
    python tools/build_offline_maps.py --out G:/GPSStudio/maps --previews-dir docs/images --preview-only

    # add a custom region on top of the default ones
    python tools/build_offline_maps.py --out G:/GPSStudio/maps --region "tokyo:139.3,35.4,140.2,36.0:z11"

Design notes
------------
* Global overview: z0-z6 rendered from Natural Earth 1:50m layers.
* Regional detail: z6-z12 rendered from 1:10m layers for each bbox in
  ``tools/offline_regions.json`` (default: Kuala Lumpur / Selangor, Malaysia,
  where the sample overseas tracks are located).
* Mainland-China frames are intentionally *not* served from this pack by the app:
  Chinese map display must go through the licensed AMap service.
* Labels are baked into the tiles on a single canvas per zoom window, so text is
  never cut at tile borders (adjacent tiles are slices of the same canvas).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
NE_BASE = "https://naturalearth.s3.amazonaws.com/"
TILE = 256
PACK_VERSION = 1
DEFAULT_REGIONS = ROOT / "tools" / "offline_regions.json"

# dataset key -> (zip path on naturalearth.s3.amazonaws.com, layer group)
DATASETS = {
    # 1:50m — global overview
    "50m_land": ("50m_physical/ne_50m_land.zip", "50m"),
    "50m_lakes": ("50m_physical/ne_50m_lakes.zip", "50m"),
    "50m_rivers": ("50m_physical/ne_50m_rivers_lake_centerlines.zip", "50m"),
    "50m_borders": ("50m_cultural/ne_50m_admin_0_boundary_lines_land.zip", "50m"),
    "50m_places": ("50m_cultural/ne_50m_populated_places_simple.zip", "50m"),
    # 1:10m — regional detail
    "10m_land": ("10m_physical/ne_10m_land.zip", "10m"),
    "10m_lakes": ("10m_physical/ne_10m_lakes.zip", "10m"),
    "10m_rivers": ("10m_physical/ne_10m_rivers_lake_centerlines.zip", "10m"),
    "10m_borders": ("10m_cultural/ne_10m_admin_0_boundary_lines_land.zip", "10m"),
    "10m_admin1": ("10m_cultural/ne_10m_admin_1_states_provinces_lines.zip", "10m"),
    "10m_roads": ("10m_cultural/ne_10m_roads.zip", "10m"),
    "10m_places": ("10m_cultural/ne_10m_populated_places.zip", "10m"),
    "10m_urban": ("10m_cultural/ne_10m_urban_areas.zip", "10m"),
}

# Japanese teal × orange palette shared with the app's UI theme
C_OCEAN = (207, 231, 230)
C_LAND = (250, 246, 236)
C_URBAN = (239, 230, 214)
C_LAKE = (190, 224, 224)
C_RIVER = (150, 207, 208)
C_BORDER = (193, 178, 158)
C_ADMIN1 = (220, 209, 192)
C_ROAD_MAJOR = (240, 138, 75)
C_ROAD_MINOR = (246, 192, 138)
C_LABEL = (47, 58, 54)
C_HALO = (255, 253, 247)
C_DOT = (226, 102, 42)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyh.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
]

MEDIANCUT = getattr(getattr(Image, "Quantize", None), "MEDIANCUT", getattr(Image, "MEDIANCUT", 2))
DITHER_NONE = getattr(getattr(Image, "Dither", None), "NONE", getattr(Image, "NONE", 0))


# ---------------------------------------------------------------- data download
def download_file(url: str, dest: Path, timeout: float = 180.0) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "GPSStudio-offline-pack-builder"})
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
    tmp.replace(dest)


def ensure_dataset(key: str, cache: Path, allow_download: bool = True):
    """Return the path of the .shp for a Natural Earth dataset (downloads if needed)."""
    url_path, _ = DATASETS[key]
    cache = cache if cache.is_absolute() else (ROOT / cache)
    zpath = cache / (key + ".zip")
    ddir = cache / key
    shp = next(iter(sorted(ddir.glob("*.shp"))), None) if ddir.exists() else None
    if shp is None:
        if not zpath.exists():
            if not allow_download:
                raise FileNotFoundError(f"缺少数据缓存 {zpath}（去掉 --no-download 以自动下载）")
            print(f"[download] {key}: {NE_BASE}{url_path}", flush=True)
            download_file(NE_BASE + url_path, zpath)
        ddir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zpath) as zf:
            zf.extractall(ddir)
        shp = next(iter(sorted(ddir.glob("*.shp"))), None)
    if shp is None:
        raise RuntimeError(f"压缩包中找不到 .shp：{zpath}")
    return shp


# ---------------------------------------------------------------- geometry loading
def _lower_record(rec) -> dict:
    return {str(k).lower(): v for k, v in rec.as_dict().items()}


def _bbox_overlap(a, b, pad: float = 0.0) -> bool:
    if not a or len(a) < 4:
        return True
    return not (a[2] < b[0] - pad or a[0] > b[2] + pad or a[3] < b[1] - pad or a[1] > b[3] + pad)


def load_polygons(key: str, cache: Path, clip_bbox=None, allow_download=True):
    """[(bbox, [ring, ...])] where ring = [(lon, lat), ...]"""
    import shapefile

    shp = ensure_dataset(key, cache, allow_download)
    sf = shapefile.Reader(str(shp), encoding="utf-8", encodingErrors="replace")
    out = []
    for shape in sf.iterShapes():
        if clip_bbox is not None and not _bbox_overlap(getattr(shape, "bbox", None), clip_bbox):
            continue
        pts, parts = shape.points, list(shape.parts) + [len(shape.points)]
        rings = []
        for a, b in zip(parts[:-1], parts[1:]):
            ring = pts[a:b]
            if len(ring) >= 3:
                rings.append([(float(p[0]), float(p[1])) for p in ring])
        if rings:
            out.append((tuple(shape.bbox[:4]), rings))
    return out


def load_lines(key: str, cache: Path, clip_bbox=None, allow_download=True, keep=None):
    """[(bbox, [(lon, lat), ...], attrs)] split by shapefile parts."""
    import shapefile

    shp = ensure_dataset(key, cache, allow_download)
    sf = shapefile.Reader(str(shp), encoding="utf-8", encodingErrors="replace")
    fields = [f[0].lower() for f in sf.fields[1:]]
    out = []
    for sr in sf.iterShapeRecords():
        shape = sr.shape
        if clip_bbox is not None and not _bbox_overlap(getattr(shape, "bbox", None), clip_bbox):
            continue
        attrs = dict(zip(fields, sr.record))
        if keep is not None and not keep(attrs):
            continue
        pts, parts = shape.points, list(shape.parts) + [len(shape.points)]
        for a, b in zip(parts[:-1], parts[1:]):
            seg = pts[a:b]
            if len(seg) >= 2:
                out.append((tuple(shape.bbox[:4]), [(float(p[0]), float(p[1])) for p in seg], attrs))
    return out


def load_places(key: str, cache: Path, clip_bbox=None, allow_download=True, zh: bool = False):
    """[(lon, lat, name, pop, capital)] filtered to major places."""
    import shapefile

    shp = ensure_dataset(key, cache, allow_download)
    sf = shapefile.Reader(str(shp), encoding="utf-8", encodingErrors="replace")
    out = []
    for sr in sf.iterShapeRecords():
        r = _lower_record(sr.record)
        if not sr.shape.points:
            continue
        lon, lat = float(sr.shape.points[0][0]), float(sr.shape.points[0][1])
        if clip_bbox is not None and not (clip_bbox[0] <= lon <= clip_bbox[2] and clip_bbox[1] <= lat <= clip_bbox[3]):
            continue
        if zh:
            name = str(r.get("name_zh") or r.get("name_en") or r.get("name") or "").strip()
        else:
            name = str(r.get("name") or r.get("name_en") or "").strip()
        if not name:
            continue
        pop = int(r.get("pop_max") or 0)
        feat = str(r.get("featurecla") or "").lower()
        cap = bool(r.get("adm0cap")) or "capital" in feat
        rank = int(r.get("scalerank") or 99)
        out.append((lon, lat, name, pop, cap, rank))
    return out


class Data:
    """All Natural Earth layers needed for rendering (50m global + 10m regions)."""

    def __init__(self, cache: Path, region_bboxes, allow_download=True):
        t0 = time.perf_counter()
        self.land50 = load_polygons("50m_land", cache, allow_download=allow_download)
        self.lakes50 = load_polygons("50m_lakes", cache, allow_download=allow_download)
        self.rivers50 = load_lines("50m_rivers", cache, allow_download=allow_download)
        self.borders50 = load_lines("50m_borders", cache, allow_download=allow_download)
        self.places50 = load_places("50m_places", cache, allow_download=allow_download, zh=False)

        if region_bboxes:
            box = [min(b[0] for b in region_bboxes), min(b[1] for b in region_bboxes),
                   max(b[2] for b in region_bboxes), max(b[3] for b in region_bboxes)]
            pad_box = [box[0] - 0.6, box[1] - 0.6, box[2] + 0.6, box[3] + 0.6]
            self.land10 = load_polygons("10m_land", cache, pad_box, allow_download)
            self.lakes10 = load_polygons("10m_lakes", cache, pad_box, allow_download)
            self.rivers10 = load_lines("10m_rivers", cache, pad_box, allow_download)
            self.borders10 = load_lines("10m_borders", cache, pad_box, allow_download)
            self.admin1 = load_lines("10m_admin1", cache, pad_box, allow_download)
            self.roads = load_lines("10m_roads", cache, pad_box, allow_download)
            self.places10 = load_places("10m_places", cache, pad_box, allow_download, zh=True)
            self.urban10 = load_polygons("10m_urban", cache, pad_box, allow_download)
        else:
            self.land10 = self.lakes10 = self.rivers10 = self.borders10 = []
            self.admin1 = self.roads = self.places10 = self.urban10 = []
        print(f"[data] loaded in {time.perf_counter() - t0:.1f}s "
              f"(50m land={len(self.land50)} lakes={len(self.lakes50)} rivers={len(self.rivers50)} "
              f"borders={len(self.borders50)} places={len(self.places50)}; "
              f"10m land={len(self.land10)} urban={len(self.urban10)} roads={len(self.roads)} "
              f"places={len(self.places10)})", flush=True)


# ---------------------------------------------------------------- projection helpers
def merc_x(lon: float, W: float) -> float:
    return (lon + 180.0) / 360.0 * W


def merc_y(lat: float, W: float) -> float:
    lat = max(-85.05112878, min(85.05112878, lat))
    s = math.sin(math.radians(lat))
    return (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * W


def lat_at_px(y: float, W: float) -> float:
    return math.degrees(math.atan(math.sinh(math.pi * (1.0 - 2.0 * y / W))))


def lon_at_px(x: float, W: float) -> float:
    return x / W * 360.0 - 180.0


def window_lonlat(z: int, tx0: int, ty0: int, nx: int, ny: int):
    W = TILE * (1 << z)
    return (lon_at_px(tx0 * TILE, W), lat_at_px((ty0 + ny) * TILE, W),
            lon_at_px((tx0 + nx) * TILE, W), lat_at_px(ty0 * TILE, W))


def tile_range_for_bbox(bbox, z: int):
    west, south, east, north = bbox
    n = 1 << z
    W = TILE * n

    def tx(lon):
        return int(math.floor(merc_x(lon, W) / TILE))

    def ty(lat):
        return int(math.floor(merc_y(lat, W) / TILE))

    x0, x1 = tx(west), tx(east)
    y0, y1 = ty(north), ty(south)
    x0, x1 = max(0, min(n - 1, x0)), max(0, min(n - 1, x1))
    y0, y1 = max(0, min(n - 1, y0)), max(0, min(n - 1, y1))
    return x0, y0, x1 - x0 + 1, y1 - y0 + 1


# ---------------------------------------------------------------- drawing
def _project_ring(ring, W, ox, oy, ss):
    out, prev, off = [], None, 0.0
    for lon, lat in ring:
        if prev is not None:
            d = lon - prev
            if d > 180.0:
                off -= 360.0
            elif d < -180.0:
                off += 360.0
        prev = lon
        out.append(((merc_x(lon + off, W) - ox) * ss, (merc_y(lat, W) - oy) * ss))
    return out


def _project_line(pts, W, ox, oy, ss):
    return _project_ring(pts, W, ox, oy, ss)


def draw_polygons(draw, geoms, fill, *, W, ox, oy, ss, cw, ch, lonlat_win):
    """Fill polygons; each ring is drawn as a filled polygon (holes are covered by lakes later)."""
    x_lo, y_lo, x_hi, y_hi = lonlat_win
    for bbox, rings in geoms:
        if bbox[2] < x_lo or bbox[0] > x_hi or bbox[3] < y_lo or bbox[1] > y_hi:
            continue
        for ring in rings:
            base = _project_ring(ring, W, ox, oy, ss)
            if len(base) < 3:
                continue
            xs = [p[0] for p in base]
            ys = [p[1] for p in base]
            if max(xs) < -2 or min(xs) > cw + 2 or max(ys) < -2 or min(ys) > ch + 2:
                continue
            for shift in (-W * ss, 0.0, W * ss):
                if shift == 0.0:
                    pts = base
                else:
                    pts = [(x + shift, y) for x, y in base]
                    if max(p[0] for p in pts) < -2 or min(p[0] for p in pts) > cw + 2:
                        continue
                draw.polygon(pts, fill=fill)


def draw_lines(draw, geoms, color, width, *, W, ox, oy, ss, cw, ch, lonlat_win):
    x_lo, y_lo, x_hi, y_hi = lonlat_win
    wpx = max(1, int(round(width * ss)))
    for bbox, pts, _attrs in geoms:
        if bbox[2] < x_lo or bbox[0] > x_hi or bbox[3] < y_lo or bbox[1] > y_hi:
            continue
        base = _project_line(pts, W, ox, oy, ss)
        xs = [p[0] for p in base]
        if max(xs) < -40 or min(xs) > cw + 40:
            continue
        for shift in (-W * ss, 0.0, W * ss):
            if shift == 0.0:
                line = base
            else:
                line = [(x + shift, y) for x, y in base]
                lx = [p[0] for p in line]
                if max(lx) < -20 or min(lx) > cw + 20:
                    continue
            draw.line(line, fill=color, width=wpx, joint="curve")


_FONT_CACHE = {}


def load_font(px: int):
    px = max(6, int(round(px)))
    if px in _FONT_CACHE:
        return _FONT_CACHE[px]
    font = None
    for cand in FONT_CANDIDATES:
        try:
            if Path(cand).exists():
                font = ImageFont.truetype(cand, px)
                break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default(size=px)
        except Exception:
            font = ImageFont.load_default()
    _FONT_CACHE[px] = font
    return font


def label_font_px(z: int) -> int:
    return {0: 9, 1: 9, 2: 9, 3: 10, 4: 10, 5: 11, 6: 11, 7: 11, 8: 12,
            9: 12, 10: 13, 11: 13, 12: 14, 13: 14, 14: 15}.get(z, 15)


def pop_threshold(z: int) -> int:
    return {0: 10 ** 12, 1: 10 ** 12, 2: 6_000_000, 3: 2_500_000, 4: 1_100_000,
            5: 450_000, 6: 220_000, 7: 120_000, 8: 60_000, 9: 45_000,
            10: 35_000, 11: 25_000, 12: 18_000, 13: 12_000, 14: 8_000}.get(z, 8_000)


def draw_places(draw, places, z, *, W, ox, oy, ss, cw, ch, lonlat_win):
    """Greedy label placement with halo; labels are drawn on the zoom-window canvas
    so adjacent tiles share the same text run (no cut letters at tile borders)."""
    x_lo, y_lo, x_hi, y_hi = lonlat_win
    thr = pop_threshold(z)
    cands = []
    for lon, lat, name, pop, cap, rank in places:
        if not (x_lo - 2 <= lon <= x_hi + 2 and y_lo - 2 <= lat <= y_hi + 2):
            continue
        if not (pop >= thr or (cap and pop >= thr * 0.18) or (cap and z >= 2 and pop >= 250_000)):
            continue
        cands.append((0 if cap else 1, -pop, rank, lon, lat, name, cap))
    cands.sort(key=lambda c: (c[0], c[1], c[2]))

    base_px = label_font_px(z)
    font = load_font(base_px * ss)
    halo = max(2, int(round(base_px * 0.22 * ss)))
    placed = []
    max_labels = 150
    margin = 2 * ss

    def hits(rect):
        x0, y0, x1, y1 = rect
        if x0 < margin or y0 < margin or x1 > cw - margin or y1 > ch - margin:
            return True
        for a0, b0, a1, b1 in placed:
            if not (x1 < a0 or x0 > a1 or y1 < b0 or y0 > b1):
                return True
        return False

    for _cap_rank, _negpop, _rank, lon, lat, name, cap in cands:
        if len(placed) >= max_labels:
            break
        px = (merc_x(lon, W) - ox) * ss
        py = (merc_y(lat, W) - oy) * ss
        if px < 0 or px > cw or py < 0 or py > ch:
            continue
        dot_r = (2.2 if z >= 4 else 1.5) * ss
        text_x, anchor = px + (dot_r + 3.0 * ss), "lm"
        tb = draw.textbbox((text_x, py), name, font=font, anchor=anchor, stroke_width=halo)
        rect = (tb[0] - 2 * ss, tb[1] - 1 * ss, tb[2] + 2 * ss, tb[3] + 1 * ss)
        if hits(rect):
            text_x, anchor = px - (dot_r + 3.0 * ss), "rm"
            tb = draw.textbbox((text_x, py), name, font=font, anchor=anchor, stroke_width=halo)
            rect = (tb[0] - 2 * ss, tb[1] - 1 * ss, tb[2] + 2 * ss, tb[3] + 1 * ss)
            if hits(rect):
                continue
        placed.append(rect)
        # city marker
        if cap and z >= 4:
            r = dot_r + 1.0 * ss
            draw.ellipse((px - r, py - r, px + r, py + r), fill=(255, 255, 255), outline=C_DOT,
                         width=max(1, int(ss * 1.2)))
        else:
            draw.ellipse((px - dot_r, py - dot_r, px + dot_r, py + dot_r), fill=C_DOT)
        draw.text((text_x, py), name, font=font, fill=C_LABEL, anchor=anchor,
                  stroke_width=halo, stroke_fill=C_HALO)


# ---------------------------------------------------------------- canvas renderer
def render_canvas(data: Data, z: int, tx0: int, ty0: int, nx: int, ny: int, ss: int, regional: bool) -> Image.Image:
    """Render [tx0..tx0+nx) x [ty0..ty0+ny) tiles of zoom z into one RGB canvas."""
    n = 1 << z
    W = TILE * n
    ow, oh = nx * TILE, ny * TILE
    cw, ch = ow * ss, oh * ss
    ox, oy = tx0 * TILE, ty0 * TILE
    lonlat_win = window_lonlat(z, tx0, ty0, nx, ny)
    img = Image.new("RGB", (cw, ch), C_OCEAN)
    d = ImageDraw.Draw(img)
    kw = dict(W=W, ox=ox, oy=oy, ss=ss, cw=cw, ch=ch, lonlat_win=lonlat_win)

    if regional:
        draw_polygons(d, data.land10, C_LAND, **kw)
        draw_polygons(d, data.urban10, C_URBAN, **kw)
        draw_polygons(d, data.lakes10, C_LAKE, **kw)
        draw_lines(d, data.rivers10, C_RIVER, 0.8, **kw)
        draw_lines(d, data.admin1, C_ADMIN1, 0.7, **kw)
        draw_lines(d, data.borders10, C_BORDER, 1.1, **kw)
        # roads: minor first, then major/expressway on top
        minor, major = [], []
        for item in data.roads:
            attrs = item[2]
            typ = str(attrs.get("type") or "").lower()
            major_road = bool(attrs.get("expressway")) or "highway" in typ or "beltway" in typ
            (major if major_road else minor).append(item)
        draw_lines(d, minor, C_ROAD_MINOR, 0.8, **kw)
        draw_lines(d, major, C_ROAD_MAJOR, 1.3, **kw)
        draw_places(d, data.places10, z, **kw)
    else:
        draw_polygons(d, data.land50, C_LAND, **kw)
        draw_polygons(d, data.lakes50, C_LAKE, **kw)
        draw_lines(d, data.rivers50, C_RIVER, 0.7, **kw)
        draw_lines(d, data.borders50, C_BORDER, 1.0, **kw)
        draw_places(d, data.places50, z, **kw)

    if ss != 1:
        img = img.resize((ow, oh), Image.LANCZOS)
    return img


# ---------------------------------------------------------------- tile output
def write_tile(canvas: Image.Image, z: int, tx: int, ty: int, i: int, j: int, out_dir: Path) -> int:
    tile = canvas.crop((i * TILE, j * TILE, (i + 1) * TILE, (j + 1) * TILE))
    q = tile.quantize(colors=128, method=MEDIANCUT, dither=DITHER_NONE)
    p = out_dir / "tiles" / str(z) / str(tx)
    p.mkdir(parents=True, exist_ok=True)
    fp = p / f"{ty}.png"
    q.save(fp, optimize=True)
    return fp.stat().st_size


def save_preview(canvas: Image.Image, path: Path, max_w: int = 1600) -> None:
    im = canvas
    if im.width > max_w:
        h = int(round(im.height * max_w / float(im.width)))
        im = im.resize((max_w, h), Image.LANCZOS)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True)


# ---------------------------------------------------------------- manifest
def write_manifest(out_dir: Path, coverage, tile_count: int, total_bytes: int, regions) -> None:
    zs = sorted({c["z"] for c in coverage})
    manifest = {
        "name": "GPS Studio Offline Basemap (Natural Earth)",
        "version": PACK_VERSION,
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "Natural Earth (public domain) — https://www.naturalearthdata.com/",
        "attribution": "底图数据 © Natural Earth（公有领域）· naturalearthdata.com",
        "license": "Public domain (Natural Earth); pack scripts MIT",
        "tile_size": TILE,
        "format": "png",
        "scheme": "xyz",
        "minzoom": zs[0] if zs else 0,
        "maxzoom": zs[-1] if zs else 0,
        "coverage": sorted(coverage, key=lambda c: (c["z"], c["y0"], c["x0"])),
        "regions": regions,
        "tiles": tile_count,
        "bytes": total_bytes,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "ATTRIBUTION.txt").write_text(
        "GPS Studio Offline Basemap Pack\n"
        "================================\n\n"
        "Map data: Natural Earth (public domain)\n"
        "  https://www.naturalearthdata.com/\n"
        "  1:50m layers for the global overview (z0-z6)\n"
        "  1:10m layers for regional detail (z6-z12)\n\n"
        "Rendering & tile generation: tools/build_offline_maps.py (MIT License)\n"
        "This pack may be freely copied, modified and redistributed.\n\n"
        f"Generated: {manifest['generated']}\n"
        f"Tiles: {tile_count} ({total_bytes / 1048576.0:.1f} MiB)\n",
        encoding="utf-8",
    )


def _region_from_arg(spec: str):
    """name:west,south,east,north[:minzoom-maxzoom]"""
    parts = spec.split(":")
    if len(parts) < 2:
        raise ValueError("--region 需要 name:west,south,east,north[:min-max]")
    name = parts[0].strip() or "region"
    bbox = [float(v) for v in parts[1].split(",")]
    if len(bbox) != 4:
        raise ValueError("bbox 需要 4 个值：west,south,east,north")
    zmin, zmax = 6, 12
    if len(parts) >= 3 and parts[2]:
        rng = parts[2].lower().lstrip("z")
        if "-" in rng:
            a, b = rng.split("-", 1)
            zmin, zmax = int(a), int(b)
        else:
            zmax = int(rng)
    return {"name": name, "bbox": bbox, "minzoom": zmin, "maxzoom": zmax}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build GPS Studio offline basemap tiles from Natural Earth data")
    ap.add_argument("--out", default=str(ROOT / "maps"), help="output pack directory (default: ./maps)")
    ap.add_argument("--cache", default=str(ROOT / "tools" / ".cache" / "ne"), help="Natural Earth download cache")
    ap.add_argument("--regions", default=str(DEFAULT_REGIONS), help="JSON file with regional bbox definitions")
    ap.add_argument("--region", action="append", default=[], help="extra region: name:w,s,e,n[:zmin-zmax]")
    ap.add_argument("--world-minzoom", type=int, default=0)
    ap.add_argument("--world-maxzoom", type=int, default=5)
    ap.add_argument("--no-world", action="store_true", help="skip global overview tiles")
    ap.add_argument("--previews-dir", default="", help="write style preview images into this directory")
    ap.add_argument("--preview-only", action="store_true", help="render previews only; do not write tiles")
    ap.add_argument("--no-download", action="store_true", help="fail instead of downloading missing datasets")
    ap.add_argument("--merge", action="store_true", help="merge into an existing pack: keep other zoom levels' coverage and regions")
    args = ap.parse_args(argv)

    regions = []
    rp = Path(args.regions)
    if not rp.is_absolute():
        rp = ROOT / rp
    if rp.exists():
        raw = json.loads(rp.read_text(encoding="utf-8"))
        for r in raw.get("regions", []):
            if all(k in r for k in ("name", "bbox")):
                regions.append({"name": r["name"], "bbox": [float(v) for v in r["bbox"]],
                                "minzoom": int(r.get("minzoom", 6)), "maxzoom": int(r.get("maxzoom", 12))})
    for spec in args.region:
        regions.append(_region_from_arg(spec))

    for r in regions:
        w, s, e, n = r["bbox"]
        if not (-180 <= w < e <= 180 and -85 <= s < n <= 85):
            raise SystemExit(f"非法 bbox：{r['name']} {r['bbox']}")
        if e - w > 180:
            raise SystemExit(f"区域过宽（>180°）：{r['name']}")

    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    if out_dir.exists() and any(out_dir.iterdir()) and not args.preview_only:
        print(f"[warn] output directory not empty, existing tiles will be overwritten: {out_dir}", flush=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    data = Data(Path(args.cache), [r["bbox"] for r in regions], allow_download=not args.no_download)

    previews = Path(args.previews_dir) if args.previews_dir else None
    if previews and not previews.is_absolute():
        previews = ROOT / previews

    coverage, tile_count, total_bytes = [], 0, 0
    t_start = time.perf_counter()

    # ---- global overview
    old_cov, old_regions = [], []
    if args.merge and (out_dir / "manifest.json").exists():
        try:
            prev = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
            rebuilt = set(range(args.world_minzoom, args.world_maxzoom + 1))
            old_cov = [c for c in prev.get("coverage", []) if int(c.get("z", -1)) not in rebuilt]
            old_regions = prev.get("regions", []) or []
        except Exception as ex:
            print(f"[warn] merge manifest failed: {ex}", flush=True)

    if not args.no_world:
        for z in range(args.world_minzoom, args.world_maxzoom + 1):
            n = 1 << z
            ss = 2 if z <= 3 else 1
            t0 = time.perf_counter()
            if n * TILE <= 8192:
                canvas = render_canvas(data, z, 0, 0, n, n, ss, regional=False)
                if previews and z == 3:
                    save_preview(canvas, previews / "offline_world.png")
                if not args.preview_only:
                    for i in range(n):
                        for j in range(n):
                            total_bytes += write_tile(canvas, z, i, j, i, j, out_dir)
                            tile_count += 1
                    coverage.append({"z": z, "x0": 0, "x1": n - 1, "y0": 0, "y1": n - 1})
                print(f"[world] z{z}: {n}x{n} tiles, ss={ss}, {time.perf_counter() - t0:.1f}s", flush=True)
                del canvas
            else:
                # Large zoom levels: render horizontal strips with one-tile vertical overlap so
                # labels near row boundaries are never cut, then crop the inner rows.
                rows_per = 4
                for r0 in range(0, n, rows_per):
                    nr = min(rows_per, n - r0)
                    ty0 = max(0, r0 - 1)
                    ty1 = min(n, r0 + nr + 1)
                    ny = ty1 - ty0
                    canvas = render_canvas(data, z, 0, ty0, n, ny, ss, regional=False)
                    if not args.preview_only:
                        oy = (r0 - ty0) * TILE
                        for j in range(nr):
                            trow = out_dir / "tiles" / str(z)
                            for i in range(n):
                                tile = canvas.crop((i * TILE, oy + j * TILE,
                                                    (i + 1) * TILE, oy + (j + 1) * TILE))
                                q = tile.quantize(colors=128, method=MEDIANCUT, dither=DITHER_NONE)
                                fp = trow / str(i) / f"{r0 + j}.png"
                                fp.parent.mkdir(parents=True, exist_ok=True)
                                q.save(fp, optimize=True)
                                total_bytes += fp.stat().st_size
                                tile_count += 1
                    del canvas
                if not args.preview_only:
                    coverage.append({"z": z, "x0": 0, "x1": n - 1, "y0": 0, "y1": n - 1})
                print(f"[world] z{z}: {n}x{n} tiles (strips of {rows_per}), ss={ss}, "
                      f"{time.perf_counter() - t0:.1f}s", flush=True)

    # ---- regional detail
    for r in regions:
        for z in range(max(1, r["minzoom"]), min(19, r["maxzoom"]) + 1):
            x0, y0, nx, ny = tile_range_for_bbox(r["bbox"], z)
            ss = 2 if z <= 11 else 1
            t0 = time.perf_counter()
            canvas = render_canvas(data, z, x0, y0, nx, ny, ss, regional=True)
            if previews and z == min(10, r["maxzoom"]):
                save_preview(canvas, previews / f"offline_{r['name']}.png", max_w=1400)
            if not args.preview_only:
                for i in range(nx):
                    for j in range(ny):
                        total_bytes += write_tile(canvas, z, x0 + i, y0 + j, i, j, out_dir)
                        tile_count += 1
                coverage.append({"z": z, "x0": x0, "x1": x0 + nx - 1, "y0": y0, "y1": y0 + ny - 1})
            print(f"[region:{r['name']}] z{z}: {nx}x{ny} tiles at ({x0},{y0}), ss={ss}, "
                  f"{time.perf_counter() - t0:.1f}s", flush=True)
            del canvas

    if not args.preview_only:
        if args.merge:
            coverage = old_cov + coverage
            regions = regions or old_regions
            tile_count = total_bytes = 0
            for fp in (out_dir / "tiles").rglob("*.png"):
                tile_count += 1
                total_bytes += fp.stat().st_size
        write_manifest(out_dir, coverage, tile_count, total_bytes, regions)
        print(f"[done] {tile_count} tiles, {total_bytes / 1048576.0:.1f} MiB -> {out_dir} "
              f"in {time.perf_counter() - t_start:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
