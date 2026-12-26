#!/usr/bin/env python3
"""Upload built GPS Studio release zips to GitHub Releases and publish (English notes).

Resume-safe: skips assets already uploaded with identical size and sha256 digest.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE_DIR = ROOT / "output" / "github_release"
REPO = "hongxuan111/OM-system-GPS-LOG-helper"
TAG = "v3.0.0-offline-packs"

EXPECTED = [
    "GPSStudio-Core-win64.zip",
    "GPSStudio-Pack-Asia.zip",
    "GPSStudio-Pack-Europe.zip",
    "GPSStudio-Pack-North-America.zip",
    "GPSStudio-Pack-South-America.zip",
    "GPSStudio-Pack-Oceania.zip",
    "GPSStudio-Pack-Africa.zip",
]


def load_token() -> str:
    import os
    if os.environ.get("GH_TOKEN"):
        return os.environ["GH_TOKEN"].strip()
    tok_file = ROOT / ".cache_osm" / "_gh_user_token"
    return tok_file.read_text(encoding="utf-8").strip()


TOK = load_token()
HEADERS = {
    "Authorization": "Bearer " + TOK,
    "User-Agent": "GPSStudio-Release-Bot",
    "Accept": "application/vnd.github+json",
}


def api(method: str, url: str, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    hd = dict(HEADERS)
    if data is not None:
        hd["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=hd)
    with urllib.request.urlopen(req, timeout=90) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_or_create_release() -> dict:
    rels = api("GET", f"https://api.github.com/repos/{REPO}/releases?per_page=100")
    for r in rels:
        if r.get("tag_name") == TAG:
            return r
    return api("POST", f"https://api.github.com/repos/{REPO}/releases", {
        "tag_name": TAG,
        "name": "GPS Studio v3.0 — Offline Continent Packs",
        "draft": True,
        "prerelease": False,
        "body": "GPS Studio offline map packs release.",
    })


def upload_asset(rel_id: int, zp: Path, existing: dict | None) -> dict:
    if existing and int(existing.get("size", -1)) == zp.stat().st_size:
        want_sha = "sha256:" + sha256_file(zp)
        if existing.get("digest") == want_sha:
            print(f"  SKIP (already on GitHub, sha256 match): {zp.name}", flush=True)
            return existing
        print(f"  replacing mismatched asset: {zp.name}", flush=True)
        api("DELETE", f"https://api.github.com/repos/{REPO}/releases/assets/{existing['id']}")
        existing = None

    # Remove stale draft asset name conflicts before re-upload
    assets = api("GET", f"https://api.github.com/repos/{REPO}/releases/{rel_id}/assets?per_page=100")
    for a in assets:
        if a.get("name") == zp.name:
            api("DELETE", f"https://api.github.com/repos/{REPO}/releases/assets/{a['id']}")

    url = f"https://uploads.github.com/repos/{REPO}/releases/{rel_id}/assets?name={zp.name}"
    for attempt in range(1, 6):
        t0 = time.time()
        print(f"  uploading {zp.name} ({zp.stat().st_size / 1048576:.1f} MB) attempt {attempt}...", flush=True)
        out = subprocess.run([
            "curl.exe", "-sS", "--ssl-no-revoke", "--retry", "5", "--retry-all-errors", "--retry-delay", "5",
            "-H", f"Authorization: Bearer {TOK}",
            "-H", "Content-Type: application/zip",
            "-H", "User-Agent: GPSStudio-Release-Bot",
            "-T", str(zp), "-X", "POST", url, "-w", "\nHTTP:%{http_code}",
        ], capture_output=True, text=True, timeout=3600)
        txt = out.stdout
        idx = txt.rfind("HTTP:")
        code = txt[idx + 5:].strip() if idx >= 0 else "ERR"
        if code == "201":
            aj = json.loads(txt[:idx])
            local_sha = "sha256:" + sha256_file(zp)
            assert int(aj["size"]) == zp.stat().st_size, f"size mismatch for {zp.name}"
            assert aj.get("digest") in (None, local_sha), f"digest mismatch for {zp.name}: {aj.get('digest')} != {local_sha}"
            print(f"    OK uploaded+verified ({time.time() - t0:.0f}s): {zp.name}", flush=True)
            return aj
        print(f"    attempt {attempt} failed HTTP={code} out={txt[:200]!r} err={out.stderr[:200]!r}", flush=True)
        time.sleep(10)
    raise RuntimeError(f"Failed to upload {zp.name} after 5 attempts")


def main() -> int:
    for name in EXPECTED:
        p = RELEASE_DIR / name
        assert p.is_file(), f"missing {p}"
        assert p.stat().st_size < 2_000_000_000, f"{name} exceeds GitHub 2GB asset limit"

    rel = get_or_create_release()
    # Ensure tag exists on release (it was created via git ref API)
    print(f"Using release id={rel['id']} tag={rel['tag_name']} draft={rel['draft']}", flush=True)
    assets = api("GET", f"https://api.github.com/repos/{REPO}/releases/{rel['id']}/assets?per_page=100")
    by_name = {a["name"]: a for a in assets}

    uploaded = []
    for name in EXPECTED:
        uploaded.append(upload_asset(rel["id"], RELEASE_DIR / name, by_name.get(name)))

    notes_path = RELEASE_DIR / "RELEASE_NOTES.md"
    body = notes_path.read_text(encoding="utf-8") if notes_path.exists() else "See attached packages."
    pub = api("PATCH", f"https://api.github.com/repos/{REPO}/releases/{rel['id']}", {
        "name": "GPS Studio v3.0 — Offline Continent Packs",
        "body": body,
        "draft": False,
        "prerelease": False,
    })
    manifest = {
        "tag_name": pub["tag_name"],
        "html_url": pub["html_url"],
        "assets": [{"name": a["name"], "size": a["size"], "digest": a.get("digest"),
                    "url": a["browser_download_url"]} for a in uploaded],
    }
    (RELEASE_DIR / "upload_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print("RELEASE PUBLISHED:", pub["html_url"], "assets:", len(uploaded), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
