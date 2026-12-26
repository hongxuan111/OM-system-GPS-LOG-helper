#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Grab offline detail packs (GitHub Releases style) into maps/ and update the manifest.

The index (packs/index.json) lists each city pack with file name, size, SHA-256 and
bbox.  Packs can be fetched from:

  * a local folder:               --index G:/GPSStudio/packs/index.json
  * any GitHub repository release: --repo OWNER/REPO   (uses
    https://github.com/OWNER/REPO/releases/latest/download/index.json)
  * an explicit index URL:         --index https://.../index.json

Every pack zip is cached under .cache_packs/, checked against its SHA-256, unpacked
safely into maps/tiles/, then the cache is deleted before exit unless --keep-cache
is given.  maps/manifest.json is rebuilt from the installed OSM regions so the app
recognises the new tiles immediately.

Usage:
    python tools/fetch_packs.py --list
    python tools/fetch_packs.py --repo OWNER/REPO --all
    python tools/fetch_packs.py --repo OWNER/REPO --city seoul,osaka,rome
    python tools/fetch_packs.py --index G:/GPSStudio/packs/index.json --city tokyo
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".cache_packs"
UA = {"User-Agent": "GPSStudio-pack-fetcher/1.0"}


def load_index(src: str, repo: str) -> tuple[dict, str]:
    """Return (index dict, index base location)."""
    if repo:
        base = f"https://github.com/{repo}/releases/latest/download/"
        r = requests.get(base + "index.json", timeout=60, headers=UA)
        r.raise_for_status()
        return r.json(), base
    if src.startswith("http://") or src.startswith("https://"):
        r = requests.get(src, timeout=60, headers=UA)
        r.raise_for_status()
        return r.json(), src.rsplit("/", 1)[0] + "/"
    p = Path(src).expanduser()
    if not p.exists():
        cand = ROOT / "packs" / "index.json"
        if cand.exists():
            p = cand
        else:
            raise SystemExit(f"index not found: {src} (and {cand} missing)")
    p = p.resolve()
    return json.loads(p.read_text(encoding="utf-8")), p.parent.as_uri() + "/"


def pack_url(index: dict, base: str, file: str, repo: str) -> str:
    if file.startswith(("http://", "https://", "file://")):
        return file
    if repo:
        return f"https://github.com/{repo}/releases/latest/download/{file}"
    base_url = index.get("base_url", "")
    if base_url and "OWNER/REPO" not in base_url and base_url.startswith(("http://", "https://")):
        return base_url.rstrip("/") + "/" + file
    return base + file


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if url.startswith("file://") or "://" not in url:
        if url.startswith("file://"):
            from urllib.parse import unquote, urlparse
            from urllib.request import url2pathname
            src = Path(url2pathname(unquote(urlparse(url).path)))
        else:
            src = Path(url)
        if not src.exists():
            raise SystemExit(f"pack file not found: {src}")
        shutil.copyfile(src, dest)
        return
    with requests.get(url, stream=True, timeout=120, headers=UA) as r:
        r.raise_for_status()
        with open(dest, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                if chunk:
                    fh.write(chunk)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_region_meta(zip_path: Path) -> dict:
    try:
        with zipfile.ZipFile(zip_path) as zf:
            if "region.json" in zf.namelist():
                return json.loads(zf.read("region.json").decode("utf-8"))
    except Exception:
        pass
    return {}


def safe_extract_tiles(zip_path: Path, dest: Path) -> int:
    """Extract only tiles/**/*.png from a pack, rejecting unsafe paths."""
    dest = dest.resolve()
    count = 0
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if not name.startswith("tiles/"):
                continue  # region.json / ATTRIBUTION.txt handled separately
            if name.startswith("/") or ".." in Path(name).parts:
                raise SystemExit(f"unsafe path in pack: {name!r}")
            target = (dest / name).resolve()
            try:
                target.relative_to(dest)
            except ValueError:
                raise SystemExit(f"unsafe path in pack: {name!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            if name.endswith(".png"):
                count += 1
    return count


def install_pack(pack: dict, url: str, dest: Path, keep_cache: bool) -> dict:
    name = pack["name"]
    file = pack["file"]
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = CACHE_DIR / file
    print(f"  fetching {name}: {url}", flush=True)
    download(url, cache_file)
    digest = sha256_file(cache_file)
    want = str(pack.get("sha256") or "").lower()
    if want and digest.lower() != want:
        cache_file.unlink(missing_ok=True)
        raise SystemExit(f"sha256 mismatch for {name}: got {digest}, want {want}")
    meta = read_region_meta(cache_file)
    n_png = safe_extract_tiles(cache_file, dest)
    expect = int(pack.get("tiles") or 0)
    if expect and n_png != expect:
        raise SystemExit(f"pack {name} tile count mismatch: unpacked {n_png}, index says {expect}")
    if not keep_cache:
        cache_file.unlink(missing_ok=True)
    region = {
        "name": name,
        "label": meta.get("label") or pack.get("label", name),
        "bbox": meta.get("bbox") or pack["bbox"],
        "minzoom": int(meta.get("minzoom") or pack["minzoom"]),
        "maxzoom": int(meta.get("maxzoom") or pack["maxzoom"]),
        "source": "osm-vector",
    }
    print(f"  installed {name}: {n_png} tiles -> {dest / 'tiles'}", flush=True)
    return region


def refresh_manifest(dest: Path, installed: list[dict]) -> None:
    man_path = dest / "manifest.json"
    if not man_path.exists():
        print("  note: manifest.json missing; skipping manifest update", flush=True)
        return
    man = json.loads(man_path.read_text(encoding="utf-8"))
    osm = {r["name"]: r for r in man.get("regions", [])
           if isinstance(r, dict) and r.get("source") == "osm-vector"}
    for r in installed:
        osm[r["name"]] = r
    regions = sorted(osm.values(), key=lambda r: r["name"])
    tools_dir = str(Path(__file__).resolve().parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    import build_osm_detail as bod  # noqa: E402
    bod.MAPS_DIR = dest
    bod.TILES_DIR = dest / "tiles"
    detail = man.get("detail") or {}
    tmpl = detail.get("tiles_url") or "https://tiles.openfreemap.org/planet/latest.pmtiles"
    m = bod.update_manifest(regions, tmpl, None)
    print(f"  manifest updated: regions={len(regions)} maxzoom={m['maxzoom']} "
          f"tiles={m['tiles']} bytes={m['bytes'] / 1048576.0:.1f} MiB", flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fetch GitHub-hosted offline detail packs into maps/")
    ap.add_argument("--index", default=str(ROOT / "packs" / "index.json"),
                    help="index.json path/URL (default: packs/index.json)")
    ap.add_argument("--repo", default="", help="GitHub repo OWNER/REPO; uses releases/latest/download/index.json")
    ap.add_argument("--city", default="", help="comma separated pack names")
    ap.add_argument("--all", action="store_true", help="fetch every pack in the index")
    ap.add_argument("--list", action="store_true", help="list packs in the index and exit")
    ap.add_argument("--dest", default=str(ROOT / "maps"), help="maps folder to unpack into")
    ap.add_argument("--keep-cache", action="store_true", help="keep downloaded zip packs in .cache_packs/")
    args = ap.parse_args(argv)

    index, base = load_index(args.index, args.repo)
    packs = index.get("packs", [])
    if args.list:
        print(f"index: {index.get('name')}  packs={len(packs)}  "
              f"total={index.get('total_bytes', 0) / 1048576.0:.1f} MiB  base={base}")
        for p in packs:
            print(f"  {p['name']:24s} z{p['minzoom']}-z{p['maxzoom']}  "
                  f"{p.get('tiles', 0):5d} tiles  {p.get('bytes', 0) / 1048576.0:6.2f} MiB  {p.get('label', '')}")
        return 0
    if args.all:
        chosen = list(packs)
    elif args.city:
        want = {s.strip() for s in args.city.split(",") if s.strip()}
        chosen = [p for p in packs if p["name"] in want]
        missing = want - {p["name"] for p in chosen}
        if missing:
            raise SystemExit("unknown pack(s): %s" % ", ".join(sorted(missing)))
    else:
        ap.error("specify --list, --all or --city")

    print(f"fetching {len(chosen)} pack(s) into {args.dest}", flush=True)
    dest = Path(args.dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    installed = []
    try:
        for p in chosen:
            url = pack_url(index, base, p["file"], args.repo)
            installed.append(install_pack(p, url, dest, args.keep_cache))
    finally:
        if not args.keep_cache and CACHE_DIR.exists():
            shutil.rmtree(CACHE_DIR, ignore_errors=True)
    if installed:
        refresh_manifest(dest, installed)
    print(f"done: {len(installed)} pack(s) installed; cache "
          f"{'kept in ' + str(CACHE_DIR) if args.keep_cache else 'cleaned'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
