#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate a synthetic NMEA 0183 .LOG file for demos and smoke tests.

The route is a made-up sightseeing loop around central Kuala Lumpur (no real
person's location data). Output format matches the OM Digital Solutions GPS
loggers used by GPS Studio: $GPGGA + $GPRMC pairs, one fix every 30 seconds.

Usage:
    python tools/make_demo_log.py [output_path]
"""
from __future__ import annotations

import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def checksum(body: str) -> str:
    x = 0
    for ch in body:
        x ^= ord(ch)
    return "%02X" % x


def nmea(body: str) -> str:
    return "$%s*%s" % (body, checksum(body))


def dm(lat: float, lon: float, ns: str, ew: str):
    def conv(v):
        v = abs(v)
        d = int(v)
        m = (v - d) * 60.0
        return "%d%07.4f" % (d, m)
    return conv(lat), ns, conv(lon), ew


def build_route():
    """~190 synthetic fixes: city-centre loop (walk) + drive out and back."""
    pts = []
    # 1) park loop around KLCC (slow walk, 55 fixes)
    clat, clon = 3.1565, 101.7125
    for i in range(55):
        a = 2 * math.pi * i / 55.0
        pts.append((clat + 0.0032 * math.sin(a), clon + 0.0042 * math.cos(a) * (1.0 + 0.18 * math.sin(2 * a)),
                    48.0 + 3.0 * math.sin(a * 3)))
    # 2) drive out to Shah Alam / Putrajaya and loop back (synthetic highway loop)
    way_a = (clat, clon)
    way_b = (3.0750, 101.5450)
    way_c = (2.9580, 101.6900)
    way_d = (3.1000, 101.7850)

    def seg(p, q, n, base_alt, bend=0.0):
        out = []
        nx, ny = -(q[1] - p[1]), (q[0] - p[0])
        for i in range(n):
            t = i / float(n)
            b = bend * math.sin(math.pi * t)
            out.append((p[0] + (q[0] - p[0]) * t + ny * b,
                        p[1] + (q[1] - p[1]) * t + nx * b,
                        base_alt + 10.0 * math.sin(math.pi * t) + 2.0 * math.cos(t * 40)))
        return out

    pts += seg(way_a, way_b, 90, 55.0, bend=0.018)
    pts += seg(way_b, way_c, 75, 62.0, bend=-0.012)
    pts += seg(way_c, way_d, 75, 58.0, bend=0.010)
    pts += seg(way_d, way_a, 80, 52.0, bend=0.006)
    return pts


def make_log(out_path: Path) -> Path:
    pts = build_route()
    t = datetime(2026, 8, 3, 0, 0, 0, tzinfo=timezone.utc)
    lines = []
    for i, (lat, lon, alt) in enumerate(pts):
        ts = t + timedelta(seconds=30 * i)
        hhmmss = ts.strftime("%H%M%S")
        date = ts.strftime("%d%m%y")
        la, ns, lo, ew = dm(lat, lon, "N" if lat >= 0 else "S", "E" if lon >= 0 else "W")
        gga = "GPGGA,%s,%s,%s,%s,%s,1,08,0.9,%.1f,M,0.0,M,," % (hhmmss, la, ns, lo, ew, alt)
        spd = 0.0
        cog = 0.0
        if i > 0:
            p = pts[i - 1]
            dlat = (lat - p[0]) * 111320.0
            dlon = (lon - p[1]) * 111320.0 * math.cos(math.radians(lat))
            dist = math.hypot(dlat, dlon)
            spd = dist / 30.0  # m/s
            cog = (math.degrees(math.atan2(dlon, dlat)) + 360.0) % 360.0
        rmc = "GPRMC,%s,A,%s,%s,%s,%s,%.1f,%.1f,%s,0.0,E,A" % (hhmmss, la, ns, lo, ew, spd, cog, date)
        lines.append(nmea(gga))
        lines.append(nmea(rmc))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\r\n".join(lines) + "\r\n", encoding="ascii")
    return out_path


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    out = Path(argv[0]) if argv else (ROOT / "examples" / "demo-kl.LOG")
    make_log(out)
    print("demo log written to", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
