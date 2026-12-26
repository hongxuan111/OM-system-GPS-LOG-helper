#!/usr/bin/env python3
"""Build GPS Studio GitHub Release assets: Core pack + continent packs (Asia, Europe, ...).

Pipeline:
1. Prune KL high-zoom tiles (z12-z15) so Kuala Lumpur keeps its whole metro at z7-z11.
2. Render expanded full-metro OSM tiles for major cities across continents into main maps/.
3. Hardlink-mirror tiles into the ready-to-run GPSStudio folder and rebuild disk-truth manifests.
4. Run --offlinetest on both deployed executables (refuses to package on failure).
5. Emit GPSStudio-Core-win64.zip and GPSStudio-Pack-<Continent>.zip plus English release notes.

Each continent zip contains maps/tiles/... and maps/packs/GPSStudio-Pack-<Continent>.json, so
users (or the in-app Map Packs downloader) only extract it next to GPSStudio.exe.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = ROOT / "tools"
sys.path.insert(0, str(TOOLS_DIR))
from rebuild_coverage import rects_for_zoom  # noqa: E402

FULL_HOME = ROOT / "GPSStudio"  # renamed standalone folder (program name, no "-Portable")
OUT_DIR = ROOT / "output" / "github_release"
KL_BBOX = [100.7, 2.45, 102.55, 3.8]

CONTINENTS = ["Asia", "Europe", "North-America", "South-America", "Oceania", "Africa"]
CONT_MAP = {
    "Asia": {"kuala-lumpur-metro", "tokyo", "singapore", "bangkok", "osaka", "kyoto", "fukuoka", "sapporo",
             "seoul", "busan", "ho-chi-minh", "hanoi", "da-nang", "phuket", "chiang-mai", "bali", "jakarta",
             "manila", "siem-reap", "penang", "delhi", "mumbai", "jaipur", "kathmandu", "dubai", "istanbul", "jerusalem"},
    "Europe": {"paris", "london", "rome", "florence", "venice", "milan", "barcelona", "madrid", "amsterdam",
               "berlin", "munich", "vienna", "prague", "budapest", "lisbon", "athens", "santorini", "copenhagen",
               "stockholm", "reykjavik", "dublin", "edinburgh", "moscow", "st-petersburg", "dubrovnik"},
    "North-America": {"los-angeles", "san-francisco", "las-vegas", "new-york", "washington-dc", "chicago",
                      "boston", "miami", "toronto", "vancouver", "mexico-city", "cancun", "honolulu"},
    "South-America": {"sao-paulo", "rio-de-janeiro", "buenos-aires", "lima", "cusco", "cartagena"},
    "Oceania": {"sydney", "melbourne", "brisbane", "perth", "auckland", "queenstown"},
    "Africa": {"cairo", "marrakech", "cape-town", "nairobi"},
}
EXPANDED = [
    "tokyo", "osaka", "seoul", "singapore", "bangkok", "delhi", "mumbai", "jakarta", "manila", "dubai", "ho-chi-minh",
    "paris", "london", "rome", "berlin", "madrid", "amsterdam", "barcelona", "milan", "vienna", "prague", "lisbon",
    "stockholm", "munich", "athens",
    "washington-dc", "los-angeles", "san-francisco", "las-vegas", "new-york", "chicago", "boston", "miami", "toronto", "vancouver",
    "sao-paulo", "rio-de-janeiro", "buenos-aires", "lima",
    "sydney", "melbourne", "brisbane", "perth", "auckland",
    "cairo", "cape-town", "nairobi",
]
CN_NAMES = {"beijing", "shanghai", "guangzhou", "shenzhen"}


def tile_xy(lon, lat, z):
    n = 2 ** z
    x = int(math.floor((lon + 180.0) / 360.0 * n))
    r = math.radians(lat)
    y = int(math.floor((1.0 - math.log(math.tan(r) + 1.0 / math.cos(r)) / math.pi) / 2.0 * n))
    return max(0, min(n - 1, x)), max(0, min(n - 1, y))


def bbox_ranges(bbox, z):
    lon1, lat1, lon2, lat2 = bbox
    x0, y1 = tile_xy(lon1, lat1, z)
    x1, y0 = tile_xy(lon2, lat2, z)
    return min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)


def _archive_path(base: Path, p: Path, tag: str) -> Path:
    rel = p.relative_to(base / "tiles")
    owner_tag = "root_maps" if base.parent == ROOT else base.parent.name
    return ROOT / ".cache_osm" / tag / owner_tag / rel


def prune_kl_high_zoom():
    """Move (not unlink) KL z12-z15 PNGs outside maps/tiles so coverage/manifests and zips exclude them.

    Uses atomic rename within the same drive: no data is deleted and the bulk-delete guard is never triggered.
    """
    t0 = time.time()
    moved = 0
    # Union of old metro bbox and old downtown-detail bbox
    kl_boxes = [KL_BBOX, [101.46, 2.88, 101.88, 3.25]]
    for base in (ROOT / "maps", FULL_HOME / "maps"):
        for z in range(12, 16):
            ranges = [bbox_ranges(b, z) for b in kl_boxes]
            xs = sorted({x for r in ranges for x in range(r[0], r[1] + 1)})
            for x in xs:
                xdir = base / "tiles" / str(z) / str(x)
                if not xdir.is_dir():
                    continue
                for f in list(xdir.glob("*.png")):
                    try:
                        y = int(f.stem)
                    except ValueError:
                        continue
                    if not any(rx0 <= x <= rx1 and ry0 <= y <= ry1 for (rx0, rx1, ry0, ry1) in ranges):
                        continue
                    dst = _archive_path(base, f, "kl_highzoom_archive")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    if dst.exists():
                        # Never leave source in place when archive target already exists.
                        dst = dst.with_name(dst.stem + f".dup{moved}_{int(time.time())}" + dst.suffix)
                    os.replace(str(f), str(dst))
                    moved += 1
    print(f"[1] KL z12-z15 moved to archive (outside maps/tiles): {moved} files, {time.time() - t0:.0f}s", flush=True)


def build_expanded_cities():
    t0 = time.time()
    cmd = [
        sys.executable, str(TOOLS_DIR / "build_osm_detail.py"),
        "--regions-file", str(TOOLS_DIR / "osm_regions.json"),
        "--only", ",".join(EXPANDED),
        "--maps-dir", str(ROOT / "maps"),
        "--cache-dir", str(ROOT / ".cache_osm"),
        "--jobs", str(min(12, os.cpu_count() or 8)),
        "--download-workers", "16",
        "--no-manifest",
    ]
    print("[2] Running tile build for", len(EXPANDED), "expanded cities...", flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)
    print(f"[2] Tile build finished in {time.time() - t0:.0f}s", flush=True)


def hardlink_mirror():
    t0 = time.time()
    src_root = ROOT / "maps" / "tiles"
    dst_root = FULL_HOME / "maps" / "tiles"
    linked = 0
    replaced = 0
    for p in src_root.glob("*/*/*.png"):
        rel = p.relative_to(src_root)
        q = dst_root / rel
        try:
            if q.exists():
                if os.path.samefile(str(p), str(q)):
                    continue
                bak = ROOT / ".cache_osm" / "mirror_old_links" / rel
                bak.parent.mkdir(parents=True, exist_ok=True)
                os.replace(str(q), str(bak))
                replaced += 1
            else:
                q.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(str(p), str(q))
                linked += 1
            except OSError:
                shutil.copy2(str(p), str(q))
        except Exception as e:
            print("  mirror warning:", rel, e, flush=True)
    print(f"[3] Hardlink mirror done: {linked} linked ({replaced} updated), {time.time() - t0:.0f}s", flush=True)


def update_manifest_for(maps_dir: Path, include_cn: bool):
    man_path = maps_dir / "manifest.json"
    man = json.loads(man_path.read_text(encoding="utf-8"))
    ne = [r for r in man.get("regions", []) if isinstance(r, dict) and r.get("source") != "osm-vector"
          and not str(r.get("name", "")).startswith("kuala-lumpur")]
    osm_regions = json.loads((TOOLS_DIR / "osm_regions.json").read_text(encoding="utf-8"))["regions"]
    entries = [{"name": r["name"], "label": r.get("label", r["name"]), "bbox": r["bbox"],
                "minzoom": r["minzoom"], "maxzoom": r["maxzoom"], "source": "osm-vector"} for r in osm_regions]
    if include_cn:
        cn_regions = json.loads((TOOLS_DIR / "osm_regions_cn.json").read_text(encoding="utf-8"))["regions"]
        for r in cn_regions:
            entries.append({"name": r["name"], "label": r.get("label", r["name"]), "bbox": r["bbox"],
                            "minzoom": r["minzoom"], "maxzoom": r["maxzoom"], "source": "osm-vector"})
    man["regions"] = ne + entries
    tmp = maps_dir / "manifest.json.tmp"
    tmp.write_text(json.dumps(man, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(man_path))  # atomic replace breaks any shared hardlink
    subprocess.run([sys.executable, str(TOOLS_DIR / "rebuild_coverage.py"), "--maps-dir", str(maps_dir)], check=True)


def rebuild_manifests():
    print("[4] Rebuilding disk-truth manifests...", flush=True)
    update_manifest_for(ROOT / "maps", include_cn=False)
    update_manifest_for(FULL_HOME / "maps", include_cn=True)


def run_offlinetests():
    print("[5] Running offlinetest on both deployed EXEs...", flush=True)
    for label, exe, home in (("main", ROOT / "GPSStudio.exe", ROOT), ("renamed", FULL_HOME / "GPSStudio.exe", FULL_HOME)):
        env = dict(os.environ, GPSSTUDIO_HOME=str(home))
        proc = subprocess.run([str(exe), "--offlinetest"], cwd=str(home), env=env,
                              capture_output=True, text=True, timeout=900)
        out = (proc.stdout or "") + "\n" + (proc.stderr or "")
        lines = out.strip().splitlines()
        print(f"  --- {label} offlinetest tail ---")
        for ln in lines[-12:]:
            print("  " + ln)
        fails = [ln for ln in lines if "FAIL" in ln]
        if "OFFLINETEST OK" not in out or fails:
            print("OFFLINETEST FAILED lines:", fails[:20], flush=True)
            raise SystemExit(2)
    print("[5] Both offlinetests OK", flush=True)


def coverage_for(cells_by_z):
    cov = []
    for z in sorted(cells_by_z):
        if cells_by_z[z]:
            cov.extend(rects_for_zoom(cells_by_z[z], z))
    return cov


def build_zips():
    t0 = time.time()
    if OUT_DIR.exists():
        os.replace(str(OUT_DIR), str(OUT_DIR) + f"_old_{int(time.time())}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    intl = json.loads((TOOLS_DIR / "osm_regions.json").read_text(encoding="utf-8"))["regions"]
    cn = json.loads((TOOLS_DIR / "osm_regions_cn.json").read_text(encoding="utf-8"))["regions"]
    all_regs = intl + cn
    assigned = set().union(*CONT_MAP.values())
    assert assigned == {r["name"] for r in intl}, "continent mapping must cover every intl region exactly"

    # Map (z, x, y) -> continent for z >= 10 (disjoint ownership)
    owner = {}
    cont_reg_list = {c: [] for c in CONTINENTS}
    for c in CONTINENTS:
        for r in all_regs:
            in_c = (r["name"] in CONT_MAP[c]) or (c == "Asia" and r["name"] in CN_NAMES)
            if not in_c:
                continue
            cont_reg_list[c].append(r)
            for z in range(max(10, int(r["minzoom"])), int(r["maxzoom"]) + 1):
                x0, x1, y0, y1 = bbox_ranges(r["bbox"], z)
                for x in range(x0, x1 + 1):
                    for y in range(y0, y1 + 1):
                        owner.setdefault((z, x, y), c)

    # Disk index of PNG paths: main first, then FULL_HOME extras (China tiles)
    disk = {}
    for base in (FULL_HOME / "maps", ROOT / "maps"):
        for p in base.joinpath("tiles").glob("*/*/*.png"):
            z, x, y = int(p.parts[-3]), int(p.parts[-2]), int(p.stem)
            disk[(z, x, y)] = p

    buckets = {c: [] for c in CONTINENTS}
    core_keys = []
    for k, p in sorted(disk.items()):
        z, x, y = k
        if z <= 9:
            core_keys.append(k)
        else:
            c = owner.get(k)
            if c:
                buckets[c].append(k)
            else:
                core_keys.append(k)

    # ---- Core zip ----
    core_cells = {}
    core_bytes = 0
    for (z, x, y) in core_keys:
        core_cells.setdefault(z, set()).add((x, y))
        core_bytes += disk[(z, x, y)].stat().st_size
    core_cov = coverage_for(core_cells)
    base_man = json.loads((ROOT / "maps" / "manifest.json").read_text(encoding="utf-8"))
    core_man = dict(base_man)
    core_man["regions"] = [r for r in base_man.get("regions", []) if r.get("source") != "osm-vector"]
    core_man["coverage"] = core_cov
    core_man["tiles"] = len(core_keys)
    core_man["bytes"] = core_bytes
    core_man["minzoom"] = min(c["z"] for c in core_cov)
    core_man["maxzoom"] = max(c["z"] for c in core_cov)

    core_readme = (
        "GPS Studio (OM system GPS LOG helper) - Core Package\r\n"
        "====================================================\r\n"
        "1. Unzip and run GPSStudio.exe (Windows 10/11 x64, no Python required).\r\n"
        "2. First run: enter your own AMap Web Service Key or click Skip to use offline maps.\r\n"
        "3. Get city street maps for any continent WITHOUT leaving the app:\r\n"
        "   - Click 'Map Packs' on the top bar (or File > Download Map Packs (GitHub)).\r\n"
        "   - The repository is pre-filled and the pack list loads automatically.\r\n"
        "   - Select e.g. GPSStudio-Pack-Europe.zip and click 'Download & Install Selected'.\r\n"
        "   The app downloads it from GitHub Releases and extracts it into maps/ automatically.\r\n"
        "4. Manual install also works: unzip any GPSStudio-Pack-<Continent>.zip into THIS folder\r\n"
        "   (the folder containing GPSStudio.exe, so its maps/ folder merges with this maps/), then restart the app.\r\n"
        "5. Default UI is English; click the top-right button to switch to Chinese.\r\n"
        "Offline data: Natural Earth (public domain) and OpenStreetMap contributors (ODbL 1.0).\r\n"
    )
    zcore = OUT_DIR / "GPSStudio-Core-win64.zip"
    with zipfile.ZipFile(zcore, "w", zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as zf:
        zf.write(ROOT / "GPSStudio.exe", "GPSStudio/GPSStudio.exe")
        for ap in (ROOT / "assets").rglob("*"):
            if ap.is_file() and ap.suffix.lower() in (".png", ".ico", ".jpg", ".svg") and ap.stat().st_size < 5 * 1048576:
                zf.write(ap, "GPSStudio/assets/" + ap.relative_to(ROOT / "assets").as_posix())
        zf.writestr("GPSStudio/maps/manifest.json", json.dumps(core_man, ensure_ascii=False, indent=2))
        if (ROOT / "maps" / "ATTRIBUTION.txt").exists():
            zf.write(ROOT / "maps" / "ATTRIBUTION.txt", "GPSStudio/maps/ATTRIBUTION.txt")
        zf.writestr("GPSStudio/README.txt", core_readme)
        for k in core_keys:
            p = disk[k]
            arc = f"GPSStudio/maps/tiles/{k[0]}/{k[1]}/{k[2]}.png"
            zf.write(p, arc)
    print(f"Core zip: {zcore.stat().st_size / 1048576:.1f} MB, {len(core_keys)} tiles", flush=True)

    # ---- Continent zips ----
    pack_info = []
    for c in CONTINENTS:
        fname = f"GPSStudio-Pack-{c}.zip"
        pk_name = f"GPSStudio-Pack-{c}"
        keys = buckets[c]
        cells = {}
        nbytes = 0
        for (z, x, y) in keys:
            cells.setdefault(z, set()).add((x, y))
            nbytes += disk[(z, x, y)].stat().st_size
        regs_meta = [{"name": r["name"], "label": r.get("label", r["name"]), "bbox": r["bbox"],
                      "minzoom": r["minzoom"], "maxzoom": r["maxzoom"], "source": "osm-vector"} for r in cont_reg_list[c]]
        pk_doc = {"name": pk_name, "label": f"{c} Offline Map Pack", "tiles": len(keys), "bytes": nbytes,
                  "regions": regs_meta, "coverage": coverage_for(cells)}
        zp = OUT_DIR / fname
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as zf:
            zf.writestr(f"maps/packs/{pk_name}.json", json.dumps(pk_doc, ensure_ascii=False, indent=2))
            for k in keys:
                zf.write(disk[k], f"maps/tiles/{k[0]}/{k[1]}/{k[2]}.png")
            zf.writestr(f"README-Install-{c}.txt",
                        f"Extract this zip directly into the folder that contains GPSStudio.exe (merge maps/ folders),\n"
                        f"or use the in-app 'Map Packs' button to install it automatically from GitHub.\n")
        mb = zp.stat().st_size / 1048576.0
        assert zp.stat().st_size < 1900 * 1048576, f"{fname} exceeds 1.9 GB limit"
        labels = [r["name"] for r in regs_meta]
        pack_info.append((fname, mb, len(keys), c, labels))
        print(f"{fname}: {mb:.1f} MB, {len(keys)} tiles, {len(labels)} regions", flush=True)

    # ---- English GitHub release notes ----
    rows = [f"| `{zcore.name}` | Core program + global offline overview (z0–z9) + built-in Map Packs downloader | {zcore.stat().st_size / 1048576:.1f} MB | Base download — install first (or run in-app downloads from an existing install) |"]
    for fname, mb, ntile, c, labels in pack_info:
        sample = ", ".join(labels[:8]) + ("…" if len(labels) > 8 else "")
        rows.append(f"| `{fname}` | **{c}** street-level city pack ({len(labels)} regions) | {mb:.1f} MB | Optional — download any continents you need |")

    notes = (
        "# GPS Studio — Offline Map Packs & Built-in GitHub Downloader\n\n"
        "**GPS Studio** (OM system GPS LOG helper) turns raw NMEA `.LOG` GPS tracks into vivid map stories on Windows, "
        "now with modular **continent offline packs** and a **built-in GitHub pack downloader**.\n\n"
        "## What's New\n"
        "- **In-app GitHub pack downloader**: click **Map Packs** on the top bar (or *File → Download Map Packs (GitHub)*). "
        "The repository is pre-filled and the pack list loads automatically — just select a continent and click "
        "**Download & Install Selected**. The app downloads the zip in the background with a progress bar, safely extracts "
        "only its `maps/` contents into your local `maps/` folder, and refreshes the map immediately.\n"
        "- **Continent packs, named in English**: Asia (including Beijing, Shanghai, Guangzhou, Shenzhen at **z15**), Europe, "
        "North-America, South-America, Oceania and Africa. Grab only the continents you need.\n"
        f"- **{len(EXPANDED)} expanded full-city metros (z10–z15)** instead of tiny downtown stamps: "
        + ", ".join(n.replace("-", " ").title().replace("Dc", "DC").replace("Sao", "São") for n in EXPANDED) + ".\n"
        "- **Kuala Lumpur kept whole at lower resolution**: full Klang Valley extent at z7–z11 (heavy z12–z15 tiles removed).\n"
        "- **English-first UI with live Chinese switch**: defaults to English; toggle `中文 / English` anytime (remembered).\n"
        "- **First-run choice**: enter your own AMap keys (stored DPAPI-encrypted locally; China uses online AMap, overseas offline), "
        "or click **Skip · Offline Maps** to run entirely offline.\n\n"
        "## Quick Start (Recommended)\n"
        "1. Download and extract **`GPSStudio-Core-win64.zip`** anywhere → open `GPSStudio/GPSStudio.exe`.\n"
        "2. Skip or fill in your AMap key on the welcome screen.\n"
        "3. Click **Map Packs** → the pack list loads automatically from this repository → pick continents "
        "(e.g. `GPSStudio-Pack-Europe.zip`) → **Download & Install Selected**. Restart not needed.\n\n"
        "## Manual Install (Optional)\n"
        "Unzip `GPSStudio-Core-win64.zip` first, then unzip any `GPSStudio-Pack-*.zip` directly into the extracted "
        "`GPSStudio/` folder (the one that contains `GPSStudio.exe`), so its `maps/` directory merges into "
        "`GPSStudio/maps/`. Then restart `GPSStudio.exe`.\n\n"
        "## Downloads\n"
        "| File | Contents | Size | When to download |\n|---|---|---:|---|\n" + "\n".join(rows) + "\n\n"
        "## Notes\n"
        "- Windows 10/11 x64. Built with PyInstaller — Python is **not** required on the target PC.\n"
        "- Unsigned executable: Windows SmartScreen may show a one-time prompt — click **More info → Run anyway**.\n"
        "- Map data: © OpenStreetMap contributors (ODbL 1.0), rendered offline; global overview © Natural Earth (public domain). "
        "Online China basemap (optional) is provided by AMap using your own key.\n"
    )
    (OUT_DIR / "RELEASE_NOTES.md").write_text(notes, encoding="utf-8")

    zfiles = ["GPSStudio-Core-win64.zip"] + [p[0] for p in pack_info]
    script = (
        "#!/usr/bin/env bash\n"
        "# Run from this folder after installing & authenticating GitHub CLI (gh auth login)\n"
        "set -euo pipefail\n"
        'REPO="${1:?Usage: bash publish_release.sh owner/repo [tag]}"\n'
        'TAG="${2:-v3.0.0-offline-packs}"\n'
        'gh release create "$TAG" --repo "$REPO" --title "GPS Studio — Offline Map Packs & Built-in GitHub Downloader" '
        f'--notes-file RELEASE_NOTES.md {" ".join(zfiles)}\n'
    )
    (OUT_DIR / "publish_release.sh").write_text(script, encoding="utf-8")
    print(f"[6] All release zips + RELEASE_NOTES.md written to {OUT_DIR} in {time.time() - t0:.0f}s", flush=True)


def main():
    t0 = time.time()
    prune_kl_high_zoom()
    build_expanded_cities()
    hardlink_mirror()
    rebuild_manifests()
    run_offlinetests()
    build_zips()
    print(f"PIPELINE COMPLETE in {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
