#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build src/china_guard.py: an O(1) bitmap of China's official territory.

The boundary comes from AMap (Gaode) District API, keywords=中国, extensions=all.
AMap's country polygon covers mainland China, Hainan, Taiwan, Hong Kong, Macao
and the South China Sea islands (including Sansha), and is respectively the
same service whose basemap the app must use inside Chinese territory.  Using
AMap's own boundary as the guard keeps the China-vs-overseas routing aligned
with the licensed basemap provider.

The polygon is rasterised at 0.02 degrees (~2 km) and dilated by one cell so
border towns are never missed; the packed 1-bit mask is stored zlib+base85
inside src/china_guard.py (no runtime dependency on the network).

Usage:
    python tools/build_china_guard.py            # reads amap_rest_key from config.json
    python tools/build_china_guard.py --key KEY
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import zlib
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "china_guard.py"

STEP = 0.02
LON0 = 70.0
LAT1 = 56.0
W = 3500   # (140 - 70) / 0.02
H = 2800   # (56 - 0) / 0.02
STRIDE = (W + 7) // 8
DILATE = 1  # cells (~2 km) around the official border/coastline


def fetch_polyline(key: str) -> str:
    r = requests.get(
        "https://restapi.amap.com/v3/config/district",
        params={"keywords": "中国", "subdistrict": 0, "extensions": "all", "key": key},
        timeout=60,
    )
    r.raise_for_status()
    d = r.json()
    if str(d.get("status")) != "1" or not d.get("districts"):
        raise SystemExit("AMap district API failed: %s" % d.get("info"))
    return d["districts"][0].get("polyline", "")


def parse_rings(poly: str):
    rings = []
    for part in poly.split("|"):
        pts = []
        for item in part.split(";"):
            if "," not in item:
                continue
            lon_s, lat_s = item.split(",", 1)
            try:
                pts.append((float(lon_s), float(lat_s)))
            except ValueError:
                continue
        if len(pts) >= 3:
            rings.append(pts)
    return rings


def rasterize(rings) -> Image.Image:
    img = Image.new("L", (W, H), 0)
    draw = ImageDraw.Draw(img)
    for ring in rings:
        pts = []
        for lon, lat in ring:
            x = (lon - LON0) / STEP
            y = (LAT1 - lat) / STEP
            pts.append((int(round(x)), int(round(y))))
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if max(xs) - min(xs) < 1 and max(ys) - min(ys) < 1:
            cx, cy = int(round(sum(xs) / len(xs))), int(round(sum(ys) / len(ys)))
            if 0 <= cx < W and 0 <= cy < H:
                draw.point((cx, cy), fill=255)
            continue
        draw.polygon(pts, fill=255)
    if DILATE > 0:
        size = DILATE * 2 + 1
        img = img.filter(ImageFilter.MaxFilter(size))
    return img.point(lambda v: 255 if v > 0 else 0).convert("1")


def main(argv=None) -> int:
    global STEP, W, H, STRIDE
    ap = argparse.ArgumentParser(description="Build China guard bitmap from AMap district boundary")
    ap.add_argument("--key", default="", help="AMap REST key (default: config.json amap_rest_key)")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--step", type=float, default=0.02)
    args = ap.parse_args(argv)
    if args.step != STEP:
        STEP = args.step
        W = int(round((140.0 - LON0) / STEP))
        H = int(round((LAT1 - 0.0) / STEP))
        STRIDE = (W + 7) // 8

    key = args.key
    if not key:
        # 优先读 DPAPI 加密存储 config.secret，回退明文 config.json
        sec_path = ROOT / "config.secret"
        if sec_path.exists() and os.name == "nt":
            try:
                import ctypes
                from ctypes import wintypes

                class _BLOB(ctypes.Structure):
                    _fields_ = [("cbData", wintypes.DWORD),
                                ("pbData", ctypes.POINTER(ctypes.c_char))]

                def _blob(b):
                    return _BLOB(len(b), ctypes.cast(
                        ctypes.create_string_buffer(b, len(b)),
                        ctypes.POINTER(ctypes.c_char)))

                raw = json.loads(sec_path.read_text(encoding="utf-8"))
                cin = _blob(base64.b64decode(raw["blob"]))
                cout, ent = _BLOB(), _blob(b"GPSStudio.SecretStore.v1")
                if ctypes.windll.crypt32.CryptUnprotectData(
                        ctypes.byref(cin), None, ctypes.byref(ent), None, None,
                        0x1, ctypes.byref(cout)):
                    try:
                        data = ctypes.string_at(cout.pbData, cout.cbData)
                        key = json.loads(data.decode("utf-8")).get("amap_rest_key", "")
                    finally:
                        k32 = ctypes.windll.kernel32
                        k32.LocalFree.argtypes = [ctypes.c_void_p]
                        k32.LocalFree.restype = ctypes.c_void_p
                        h = ctypes.cast(cout.pbData, ctypes.c_void_p)
                        if h.value:
                            k32.LocalFree(h)
            except Exception as e:
                print("config.secret 解密失败:", e)
        if not key:
            cfg_path = ROOT / "config.json"
            if cfg_path.exists():
                key = json.loads(cfg_path.read_text(encoding="utf-8")).get("amap_rest_key", "")
    if not key:
        raise SystemExit("missing AMap REST key")

    poly = fetch_polyline(key)
    rings = parse_rings(poly)
    if not rings:
        raise SystemExit("no polygon rings returned")
    img = rasterize(rings)
    raw = img.tobytes()
    if len(raw) != H * STRIDE:
        raise SystemExit("mask size mismatch: %d != %d" % (len(raw), H * STRIDE))
    comp = zlib.compress(raw, 9)
    b85 = base64.b85encode(comp).decode("ascii")
    wrapped = "\n".join(b85[i:i + 110] for i in range(0, len(b85), 110))

    src = f'''# -*- coding: utf-8 -*-
"""China territory guard bitmap — GENERATED by tools/build_china_guard.py.

Source: AMap (Gaode) District API, keywords=中国, extensions=all.
The official country polygon includes mainland China, Hainan, Taiwan, Hong Kong,
Macao and the South China Sea islands.  Rasterised at {STEP} degrees and dilated by
{DILATE} cell(s) so border towns stay inside.  Do not edit by hand; regenerate with
`python tools/build_china_guard.py`.

Used by GPSStudio.is_china(): inside this mask the licensed AMap online basemap is
always used; outside it the offline Natural Earth / OpenStreetMap pack serves frames.
"""
from __future__ import annotations

import base64
import functools
import zlib

STEP = {STEP}
LON0 = {LON0}
LAT1 = {LAT1}
W = {W}
H = {H}
STRIDE = {STRIDE}

_DATA = """
{wrapped}
"""
_MASK = zlib.decompress(base64.b85decode(_DATA.replace("\\n", "")))
assert len(_MASK) == H * STRIDE


@functools.lru_cache(maxsize=1024)
def _inside(lat_q: float, lon_q: float) -> bool:
    col = int((lon_q - LON0) / STEP)
    row = int((LAT1 - lat_q) / STEP)
    if not (0 <= col < W and 0 <= row < H):
        return False
    byte = _MASK[row * STRIDE + (col >> 3)]
    return bool(byte & (0x80 >> (col & 7)))


def is_china(lat: float, lon: float) -> bool:
    """True when (lat, lon) lies in Chinese territory (AMap official boundary)."""
    if not (LON0 <= lon <= 140.0 and 0.0 <= lat <= LAT1):
        return False
    # quantise to the raster resolution so repeated frames hit the cache
    return _inside(round(lat / STEP) * STEP, round(lon / STEP) * STEP)
'''
    out = Path(args.out)
    out.write_text(src, encoding="utf-8", newline="\n")
    print("china guard -> %s  rings=%d  raw=%d B  compressed=%d B  grid=%dx%d @%s deg" % (
        out, len(rings), len(raw), len(comp), W, H, STEP))
    return 0


if __name__ == "__main__":
    sys.exit(main())
