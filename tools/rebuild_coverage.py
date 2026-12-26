#!/usr/bin/env python3
"""Rebuild maps/manifest.json "coverage" from the tiles actually on disk.

The region-based coverage rects written by build_osm_detail.py only describe the
current regions file; tiles left behind by earlier builds (wider bboxes, older
city sets, Natural Earth regional layers) are invisible to it. This tool scans
the tiles tree and converts the tile bitmap into 2D rectangles (rows merged
into rects when the same x-run continues on consecutive rows), so coverage
always matches disk truth. local_covers() still verifies files, so coverage is
a pure optimisation hint.

Usage:
    python tools/rebuild_coverage.py --maps-dir G:/GPSStudio/maps
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path


def rects_for_zoom(cells: set, z: int) -> list:
    """把某一级的 (x, y) 瓦片集合合并成 2D 矩形（行游程 + 跨行同游程合并）。"""
    rows = defaultdict(set)
    for x, y in cells:
        rows[y].add(x)
    rects = []
    open_rects = {}
    for y in sorted(rows):
        xs = sorted(rows[y])
        runs = []
        s = p = xs[0]
        for x in xs[1:]:
            if x == p + 1:
                p = x
            else:
                runs.append((s, p))
                s = p = x
        runs.append((s, p))
        cur = set(runs)
        for key in list(open_rects):
            if key not in cur:
                rects.append(open_rects.pop(key))
        for (x0, x1) in runs:
            if (x0, x1) in open_rects:
                open_rects[(x0, x1)][3] = y
            else:
                open_rects[(x0, x1)] = [x0, x1, y, y]
    rects.extend(open_rects.values())
    return [{"z": z, "x0": r[0], "x1": r[1], "y0": r[2], "y1": r[3]} for r in rects]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Rebuild manifest coverage from tiles on disk")
    ap.add_argument("--maps-dir", required=True)
    args = ap.parse_args(argv)

    tiles_dir = Path(args.maps_dir) / "tiles"
    man_path = Path(args.maps_dir) / "manifest.json"
    if not man_path.exists():
        raise SystemExit("manifest.json not found")
    man = json.loads(man_path.read_text(encoding="utf-8"))

    coverage = []
    n_tiles = 0
    total = 0
    max_z = 0
    for zdir in sorted(tiles_dir.iterdir()):
        if not zdir.is_dir() or not zdir.name.isdigit():
            continue
        z = int(zdir.name)
        cells = set()
        for xdir in zdir.iterdir():
            if not xdir.is_dir() or not xdir.name.isdigit():
                continue
            x = int(xdir.name)
            for f in xdir.iterdir():
                if f.suffix == ".png" and f.stem.isdigit():
                    cells.add((x, int(f.stem)))
                    n_tiles += 1
                    total += f.stat().st_size
                    max_z = max(max_z, z)
        if cells:
            rs = rects_for_zoom(cells, z)
            print(f"  z{z}: {len(cells)} tiles -> {len(rs)} rects")
            coverage.extend(rs)

    man["coverage"] = coverage
    man["minzoom"] = min(c["z"] for c in coverage)
    man["maxzoom"] = max(max(c["z"] for c in coverage), max_z)
    man["tiles"] = n_tiles
    man["bytes"] = total
    man["coverage_rebuilt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    man_path.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"manifest: minzoom={man['minzoom']} maxzoom={man['maxzoom']} tiles={n_tiles} "
          f"bytes={total / 1048576.0:.1f}MiB coverage_rects={len(coverage)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
