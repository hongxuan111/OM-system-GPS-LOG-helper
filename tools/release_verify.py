#!/usr/bin/env python3
"""Download published release zips from GitHub and verify extracted installations.

Tests per user requirements:
1. Every published zip is downloaded fresh from GitHub (public browser_download_url).
2. SHA-256 of downloaded files matches local build output byte-for-byte.
3. Manual unzip flow: Core alone + Core merged with EACH continent zip in turn, running the
   frozen EXE (--verify-pack, --packstest) and GUI screenshot smoke tests.
4. In-app installer flow: install_map_pack_zip extracts every downloaded zip cleanly and
   the resulting installation passes the same EXE verification.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE_DIR = ROOT / "output" / "github_release"
VERIFY_ROOT = ROOT / ".verify_release"

CONTINENTS = ["Asia", "Europe", "North-America", "South-America", "Oceania", "Africa"]
CORE_NAME = "GPSStudio-Core-win64.zip"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(4 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def archive_dir(p: Path, tag: str) -> None:
    if p.exists():
        dst = ROOT / ".cache_osm" / f"{tag}_{int(time.time())}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(str(p), str(dst))


def copy_tree_linked(src: Path, dst: Path) -> None:
    """Hardlink-copy files (fast, no extra disk) so each test case is an isolated tree."""
    for dp, dns, fns in os.walk(src):
        rel = Path(dp).relative_to(src)
        (dst / rel).mkdir(parents=True, exist_ok=True)
        for fn in fns:
            s = Path(dp) / fn
            d = dst / rel / fn
            try:
                os.link(s, d)
            except OSError:
                shutil.copy2(s, d)


def extract_zip(zp: Path, dest: Path) -> int:
    with zipfile.ZipFile(zp) as zf:
        assert zf.testzip() is None, f"corrupt zip: {zp.name}"
        zf.extractall(dest)
        return len(zf.infolist())


def run_exe(exe: Path, args: list[str], env_extra: dict | None = None, timeout=300) -> str:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", **(env_extra or {}))
    proc = subprocess.run([str(exe)] + args, cwd=str(exe.parent), env=env,
                          capture_output=True, text=True, timeout=timeout)
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        raise AssertionError(f"EXE failed ({proc.returncode}): {exe} {args}\n{out[-2500:]}")
    return out


def main() -> int:
    manifest = json.loads((RELEASE_DIR / "upload_manifest.json").read_text(encoding="utf-8"))
    archive_dir(VERIFY_ROOT, "verify_release_prev")
    dl_dir = VERIFY_ROOT / "downloads"
    dl_dir.mkdir(parents=True, exist_ok=True)

    local_hashes = {p.name: sha256_file(p) for p in (RELEASE_DIR / n for n in [CORE_NAME] + [f"GPSStudio-Pack-{c}.zip" for c in CONTINENTS])}
    for asset in manifest["assets"]:
        name = asset["name"]
        dst = dl_dir / name
        print(f"[download] {name} ({asset['size'] / 1048576:.1f} MB)...", flush=True)
        t0 = time.time()
        out = subprocess.run([
            "curl.exe", "-fS", "--ssl-no-revoke", "-L", "--retry", "8", "--retry-all-errors",
            "--retry-delay", "5", "-o", str(dst), asset["url"], "-w", "%{http_code}",
        ], capture_output=True, text=True, timeout=3600)
        assert out.returncode == 0 and out.stdout.strip().endswith("200"), f"download failed {name}: {out.stdout} {out.stderr}"
        got_sha = sha256_file(dst)
        assert got_sha == local_hashes[name], f"downloaded sha256 mismatch for {name}: {got_sha} != {local_hashes[name]}"
        print(f"  OK sha256 verified ({time.time() - t0:.0f}s)", flush=True)

    results = []

    # 1) Core alone extraction + manual unzip checks
    core_case = VERIFY_ROOT / "case_core"
    core_case.mkdir(parents=True, exist_ok=True)
    n_core = extract_zip(dl_dir / CORE_NAME, core_case)
    core_app = core_case / "GPSStudio"
    assert (core_app / "GPSStudio.exe").is_file(), "Core zip missing GPSStudio/GPSStudio.exe"
    assert not (core_app / "config.json").exists() and not (core_app / "config.secret").exists(), "Core zip leaked config/key!"
    template_app = VERIFY_ROOT / "template_core" / "GPSStudio"
    copy_tree_linked(core_app, template_app)
    exe = core_app / "GPSStudio.exe"
    print(f"[core] extracted {n_core} entries; running --verify-pack=core and --packstest...", flush=True)
    print(run_exe(exe, ["--verify-pack=core"]), flush=True)
    print(run_exe(exe, ["--packstest"]), flush=True)
    shot_core = str(core_app / "core_gui.png")
    run_exe(exe, ["--guitest", "--wait=1500", f"--shot={shot_core}"], timeout=300)
    assert Path(shot_core).stat().st_size > 20_000, "Core GUI screenshot looks blank"
    print("[core] Core-only EXE + GUI OK", flush=True)
    results.append("Core standalone: OK")

    # 2) Core + each continent pack via manual unzip into GPSStudio.exe folder
    for c in CONTINENTS:
        case_dir = VERIFY_ROOT / f"case_{c}"
        copy_tree_linked(template_app, case_dir / "GPSStudio")
        target = case_dir / "GPSStudio"
        pack_zip = dl_dir / f"GPSStudio-Pack-{c}.zip"
        n_ext = extract_zip(pack_zip, target)
        # clean test-only artifacts written inside core folder? (Core was separate; case dirs are isolated)
        cexe = target / "GPSStudio.exe"
        print(f"[pack:{c}] extracted {n_ext} entries into app folder; running --verify-pack={c}...", flush=True)
        out = run_exe(cexe, [f"--verify-pack={c}"])
        print(out, flush=True)
        results.append(f"Core + {c} (manual unzip): OK")

    # 3) In-app installer flow: install each downloaded zip with the app's own installer into fresh Core copies
    # Load source module to exercise the exact install_map_pack_zip implementation shipped in EXE.
    import importlib.util
    spec = importlib.util.spec_from_file_location("gs_verify_src", ROOT / "src" / "GPSStudio.pyw")
    gs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gs)
    for c in CONTINENTS:
        app_dir = VERIFY_ROOT / f"case_inapp_{c}" / "GPSStudio"
        copy_tree_linked(template_app, app_dir)
        pack_zip = dl_dir / f"GPSStudio-Pack-{c}.zip"
        n_written = gs.install_map_pack_zip(str(pack_zip), str(app_dir))
        assert n_written > 100, f"in-app installer wrote suspiciously few files for {c}: {n_written}"
        # Remove in-app downloader temp artifacts if any and run EXE verification
        cexe = app_dir / "GPSStudio.exe"
        out = run_exe(cexe, [f"--verify-pack={c}"])
        assert f"VERIFY-PACK OK" in out, f"{c} in-app verify missing OK marker"
        print(f"[in-app:{c}] installer wrote {n_written} files -> EXE verify OK", flush=True)
        results.append(f"Core + {c} (in-app install_map_pack_zip): OK")

    (VERIFY_ROOT / "VERIFICATION_REPORT.json").write_text(
        json.dumps({"ok": True, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results}, indent=2),
        encoding="utf-8")
    print("ALL RELEASE VERIFICATIONS PASSED:", len(results), "checks", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
