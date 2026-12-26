#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Draw GPS Studio's brand mark (teal × orange, Japanese travel-poster style).

Generates:
  assets/logo.png       512x512 master (RGBA)
  assets/logo_256.png   256x256 for in-app header
  assets/icon.ico       multi-size Windows icon (16..256) embedded into the exe

Everything is drawn procedurally with Pillow (no external artwork), so the asset
script doubles as the source of truth for the logo.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

TEAL_DARK = (11, 95, 89, 255)     # #0b5f59
TEAL = (15, 118, 110, 255)        # #0f766e
TEAL_LIGHT = (95, 181, 172, 255)  # #5fb5ac
ORANGE = (249, 115, 22, 255)      # #f97316
ORANGE_DEEP = (234, 88, 12, 255)  # #ea580c
IVORY = (251, 245, 233, 255)      # #fbf5e9
PAPER_TOP = (250, 242, 227)
PAPER_BOTTOM = (240, 227, 205)


def bezier(p0, p1, p2, n=64):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return out


def draw_logo(size=1024, ss=2):
    """Draw at `size * ss` then downsample to `size`; all coordinates are in 0..1024 space."""
    S = ss
    N = 1024 * S
    base = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    mask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, N - 1, N - 1), radius=228 * S, fill=255)

    # warm paper background with a gentle vertical gradient
    grad = Image.new("RGB", (1, N))
    gd = ImageDraw.Draw(grad)
    for y in range(N):
        t = y / (N - 1.0)
        c = tuple(int(round(PAPER_TOP[i] + (PAPER_BOTTOM[i] - PAPER_TOP[i]) * t)) for i in range(3))
        gd.point((0, y), fill=c)
    grad = grad.resize((N, N), Image.NEAREST).convert("RGBA")
    base.paste(grad, (0, 0), mask)

    d = ImageDraw.Draw(base)
    # rounded frame — teal outer rule + thin orange inner rule (Japanese postcard vibe)
    d.rounded_rectangle((26 * S, 26 * S, (1024 - 26) * S, (1024 - 26) * S), radius=206 * S,
                        outline=TEAL, width=int(30 * S))
    d.rounded_rectangle((74 * S, 74 * S, (1024 - 74) * S, (1024 - 74) * S), radius=168 * S,
                        outline=(234, 88, 12, 150), width=int(6 * S))

    # rising sun (persimmon orange) behind the mountain, upper right
    sun_c, sun_r = (690, 338), 118
    d.ellipse(((sun_c[0] - sun_r) * S, (sun_c[1] - sun_r) * S,
               (sun_c[0] + sun_r) * S, (sun_c[1] + sun_r) * S), fill=ORANGE)

    # Mt. Fuji-like silhouette: concave slopes from a curved base to the peak
    peak = (414, 388)
    left = bezier((86, 826), (318, 700), peak, 72)
    right = bezier(peak, (520, 700), (842, 826), 72)
    mountain = [(x * S, y * S) for x, y in left + right[1:]]
    d.polygon(mountain, fill=TEAL)

    # subtle lighter right flank for a woodblock-print feel (clipped to mountain)
    ridge = bezier(peak, (470, 548), (566, 826), 48)
    facet = ridge + list(reversed(right))
    mmask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(mmask).polygon(mountain, fill=255)
    fmask = Image.new("L", (N, N), 0)
    ImageDraw.Draw(fmask).polygon([(x * S, y * S) for x, y in facet], fill=90)
    from PIL import ImageChops
    base.paste((95, 181, 172), (0, 0), ImageChops.multiply(mmask, fmask))
    d = ImageDraw.Draw(base)

    # snow cap with zig-zag hem: right slope down -> hem right-to-left -> left slope up
    snow_y = 560
    lpart = [p for p in left if p[1] <= snow_y]     # snowline -> peak
    rpart = [p for p in right if p[1] <= snow_y]    # peak -> snowline
    lx, rx = lpart[0][0], rpart[-1][0]
    hem = []
    teeth = 5
    for i in range(teeth + 1):
        x = rx + (lx - rx) * i / teeth
        y = snow_y + (46 if i % 2 == 1 else 0)
        hem.append((x, y))
    cap_pts = rpart + hem + list(reversed(lpart))[1:]
    d.polygon([(x * S, y * S) for x, y in cap_pts], fill=(255, 255, 255, 255))

    # a winding route climbing the left flank (casing + orange line + waypoints)
    route = [(148, 792), (244, 754), (198, 692), (296, 650), (268, 596), (360, 560)]
    rpts_px = [(x * S, y * S) for x, y in route]

    def stroke(points, color, width, dots=True):
        d.line(points, fill=color, width=int(width * S), joint="curve")
        r = width * S / 2.0
        for (x, y) in points:
            d.ellipse((x - r, y - r, x + r, y + r), fill=color)

    stroke(rpts_px, IVORY, 62)
    stroke(rpts_px, ORANGE_DEEP, 36)
    for (x, y) in rpts_px[1:-1]:
        r = 11 * S
        d.ellipse((x - r, y - r, x + r, y + r), fill=IVORY)

    # start waypoint: small ivory ring
    sx, sy = rpts_px[0]
    for r, col in ((24 * S, IVORY), (13 * S, TEAL)):
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=col)

    # destination: classic map pin (orange body, ivory dot)
    px, py = rpts_px[-1]
    head_cy = py - 52 * S
    hr = 54 * S
    d.polygon([(px - 38 * S, head_cy + 30 * S), (px + 38 * S, head_cy + 30 * S), (px, py + 6 * S)],
              fill=ORANGE_DEEP)
    d.ellipse((px - hr, head_cy - hr, px + hr, head_cy + hr), fill=ORANGE_DEEP)
    d.ellipse((px - 21 * S, head_cy - 21 * S, px + 21 * S, head_cy + 21 * S), fill=IVORY)

    # tiny sparkle / north star above the sun? keep clean: a small ivory dot in the sky
    d.ellipse((178 * S, 210 * S, 214 * S, 246 * S), fill=(15, 118, 110, 255))
    d.ellipse((232 * S, 286 * S, 252 * S, 306 * S), fill=(249, 115, 22, 255))

    return base.resize((size, size), Image.LANCZOS)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    master = draw_logo(1024, ss=2)
    master.resize((512, 512), Image.LANCZOS).save(OUT / "logo.png", optimize=True)
    master.resize((256, 256), Image.LANCZOS).save(OUT / "logo_256.png", optimize=True)
    ico_base = draw_logo(256, ss=4)
    ico_base.save(OUT / "icon.ico", format="ICO",
                  sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (24, 24), (16, 16)])
    print("assets written to", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
