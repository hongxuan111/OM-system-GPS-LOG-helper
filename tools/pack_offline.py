#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Package the rendered OSM detail tiles into per-city zip packs for GitHub Releases.

Each pack is a self-contained archive:

    gpsstudio-pack-<name>.zip
      tiles/<z>/<x>/<y>.png   (256x256 PNG, XYZ, teal-orange style)
      region.json             (name, label, bbox, minzoom, maxzoom, attribution)
      ATTRIBUTION.txt

Every pack is listed in packs/index.json with its bbox, tile count, byte size and
SHA-256 so tools/fetch_packs.py can grab packs from a GitHub Release and verify
them before unpacking into maps/.

Usage:
    python tools/pack_offline.py                       # all OSM regions, base_url placeholder
    python tools/pack_offline.py --only tokyo,seoul
    python tools/pack_offline.py --base-url https://github.com/OWNER/REPO/releases/latest/download/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAPS_DIR = ROOT / "maps"
DEFAULT_OUT = ROOT / "packs"
DEFAULT_BASE_URL = "https://github.com/OWNER/REPO/releases/latest/download/"


def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    lat = max(-85.05112878, min(85.05112878, lat))
    n = 1 << z
    x = int((lon + 180.0) / 360.0 * n)
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return max(0, min(n - 1, x)), max(0, min(n - 1, y))


def bbox_tiles(bbox, z: int):
    w, s, e, n = bbox
    x0, y0 = lonlat_to_tile(w, n, z)
    x1, y1 = lonlat_to_tile(e, s, z)
    if x1 < x0:
        x0, x1 = x1, x0
    if y1 < y0:
        y0, y1 = y1, y0
    return [(z, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def region_tiles(region: dict) -> list[tuple[int, int, int]]:
    out = set()
    zmax = int(region["maxzoom"])
    for z in range(int(region["minzoom"]), zmax + 1):
        if z <= 14:
            out.update(bbox_tiles(region["bbox"], z))
        else:
            for _pz, px, py in bbox_tiles(region["bbox"], 14):
                for dx in (0, 1):
                    for dy in (0, 1):
                        out.add((z, px * 2 + dx, py * 2 + dy))
    return sorted(out)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_pack(region: dict, tiles_dir: Path, out_dir: Path) -> dict:
    name = region["name"]
    tiles = region_tiles(region)
    missing = [t for t in tiles if not (tiles_dir / str(t[0]) / str(t[1]) / f"{t[2]}.png").exists()]
    out_file = out_dir / f"gpsstudio-pack-{name}.zip"
    region_meta = {
        "name": name,
        "label": region.get("label", name),
        "bbox": region["bbox"],
        "minzoom": int(region["minzoom"]),
        "maxzoom": int(region["maxzoom"]),
        "source": "osm-vector",
        "attribution": "© OpenStreetMap contributors (ODbL 1.0)",
    }
    attribution = (
        "GPS Studio Offline Detail Pack: %s\n"
        "Map data © OpenStreetMap contributors — https://www.openstreetmap.org/copyright\n"
        "Licensed under the Open Database License (ODbL) 1.0 — https://opendatacommons.org/licenses/odbl/\n"
        "Vector tiles delivered by OpenFreeMap; rendered into original PNG tiles by GPS Studio\n"
        "(tools/build_osm_detail.py, MIT). Public redistribution of these tiles must keep this\n"
        "attribution and the ODbL share-alike terms for the underlying data.\n" % region.get("label", name)
    )
    count = 0
    with zipfile.ZipFile(out_file, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
        for z, x, y in tiles:
            p = tiles_dir / str(z) / str(x) / f"{y}.png"
            if not p.exists():
                continue
            zf.write(p, f"tiles/{z}/{x}/{y}.png")
            count += 1
        zf.writestr("region.json", json.dumps(region_meta, ensure_ascii=False, indent=2) + "\n")
        zf.writestr("ATTRIBUTION.txt", attribution)
    digest = sha256_file(out_file)
    size = out_file.stat().st_size
    print(f"  {name:24s} tiles={count:5d} zip={size / 1048576.0:6.2f} MiB missing={len(missing)}", flush=True)
    return {
        "name": name,
        "label": region.get("label", name),
        "bbox": region["bbox"],
        "minzoom": int(region["minzoom"]),
        "maxzoom": int(region["maxzoom"]),
        "file": out_file.name,
        "bytes": size,
        "tiles": count,
        "sha256": digest,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Package offline detail tiles into per-city zip packs")
    ap.add_argument("--maps", default=str(MAPS_DIR), help="maps folder containing manifest.json and tiles/")
    ap.add_argument("--out", default=str(DEFAULT_OUT), help="output folder for zip packs and index.json")
    ap.add_argument("--only", default="", help="comma separated region names")
    ap.add_argument("--base-url", default=DEFAULT_BASE_URL,
                    help="where index.json and pack zips will be hosted (GitHub Releases latest/download URL)")
    args = ap.parse_args(argv)

    maps = Path(args.maps).resolve()
    man = json.loads((maps / "manifest.json").read_text(encoding="utf-8"))
    regions = [r for r in man.get("regions", []) if isinstance(r, dict) and r.get("source") == "osm-vector"]
    if args.only:
        want = {s.strip() for s in args.only.split(",") if s.strip()}
        regions = [r for r in regions if r.get("name") in want]
        if not regions:
            ap.error("no matching osm-vector region in manifest")
    regions.sort(key=lambda r: r["name"])
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"packing {len(regions)} regions from {maps} -> {out_dir}", flush=True)
    packs = []
    t0 = time.time()
    for i, r in enumerate(regions, 1):
        packs.append(build_pack(r, maps / "tiles", out_dir))
        if i % 10 == 0 or i == len(regions):
            print(f"  ... {i}/{len(regions)} done in {time.time() - t0:.0f}s", flush=True)

    index = {
        "schema": 1,
        "name": "GPS Studio Offline Detail Packs",
        "description": "Per-city street-level (z10-z15) teal-orange PNG tile packs rendered from "
                       "OpenStreetMap data (ODbL 1.0). Unpack with tools/fetch_packs.py.",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base_url": args.base_url,
        "source": "OpenStreetMap contributors via OpenFreeMap planet vector tiles",
        "attribution": "© OpenStreetMap contributors (ODbL 1.0)",
        "license": "ODbL 1.0 (data); MIT (rendering scripts)",
        "pack_count": len(packs),
        "total_tiles": sum(p["tiles"] for p in packs),
        "total_bytes": sum(p["bytes"] for p in packs),
        "packs": packs,
    }
    idx_path = out_dir / "index.json"
    idx_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"index -> {idx_path}  packs={len(packs)} tiles={index['total_tiles']} "
          f"bytes={index['total_bytes'] / 1048576.0:.1f} MiB", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
