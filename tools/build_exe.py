#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build GPSStudio.exe (PyInstaller one-file, windowed) and optionally deploy a full copy.

Examples:
    python tools/build_exe.py
    python tools/build_exe.py --out G:/GPSStudio/GPSStudio.exe --deploy G:/GPSStudio

Deployment copies the executable, assets, docs, sources and tools, but never touches
existing user data in the target folder (config.json, library/, output/, maps/).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE_NAME = "GPSStudio.exe" if os.name == "nt" else "GPSStudio"

DEPLOY_FILES = [
    "README.md", "LICENSE", "CHANGELOG.md", "CONTRIBUTING.md", "使用说明.txt",
    "requirements.txt", "requirements-dev.txt", "config.example.json", ".gitignore",
]
DEPLOY_DIRS = ["assets", "docs", "examples", "src", "tests", "tools", "web"]


def build(out_exe: Path) -> Path:
    try:
        import tkinter  # noqa: F401
    except Exception:
        raise SystemExit("This Python has no tkinter; build with the system Python 3.15 "
                         "(e.g. C:/Users/<you>/AppData/Local/Python/pythoncore-3.15-64/python.exe tools/build_exe.py ...)")
    asset_dir = (ROOT / "assets").resolve()
    icon = asset_dir / "icon.ico"
    build_root = (ROOT / "_build").resolve()
    if build_root.exists():
        shutil.rmtree(build_root)
    (build_root / "dist").mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", "GPSStudio",
        "--icon", str(icon),
        "--add-data", "%s%sassets" % (asset_dir, os.pathsep),
        "--distpath", str(build_root / "dist"),
        "--workpath", str(build_root / "build"),
        "--specpath", str(build_root),
        str((ROOT / "src" / "GPSStudio.pyw").resolve()),
    ]
    print("[build]", " ".join(cmd), flush=True)
    subprocess.check_call(cmd, cwd=str(ROOT))
    built = build_root / "dist" / EXE_NAME
    if not built.exists():
        raise SystemExit("PyInstaller did not produce %s" % built)
    out_exe = out_exe.resolve()
    out_exe.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built, out_exe)
    print("[build] -> %s (%.1f MiB)" % (out_exe, out_exe.stat().st_size / 1048576.0), flush=True)
    return out_exe


def _ignore(dirpath, names):
    return [n for n in names if n in ("__pycache__", ".cache", ".pytest_cache") or n.endswith(".pyc")]


def deploy(target: Path) -> None:
    target = target.resolve()
    target.mkdir(parents=True, exist_ok=True)
    for fn in DEPLOY_FILES:
        src = (ROOT / fn).resolve()
        dst = (target / fn).resolve()
        if src.exists() and src != dst:
            shutil.copy2(src, dst)
    for dn in DEPLOY_DIRS:
        src = (ROOT / dn).resolve()
        dst = (target / dn).resolve()
        if not src.exists() or src == dst:
            continue  # building in place: sources and deployment folder are the same
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst, ignore=_ignore)
    print("[deploy] project files -> %s" % target, flush=True)
    if not (target / "maps" / "manifest.json").exists():
        print("[deploy] note: maps/manifest.json missing; run tools/build_offline_maps.py --out \"%s\"" % (target / "maps"))
    if not (target / "config.json").exists() and (target / "config.example.json").exists():
        shutil.copy2(target / "config.example.json", target / "config.json")
        print("[deploy] config.json created from config.example.json (fill in your AMap keys)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Build GPS Studio executable")
    ap.add_argument("--out", default=str(ROOT / "dist" / EXE_NAME), help="output executable path")
    ap.add_argument("--deploy", default="", help="target folder to receive a full project copy")
    args = ap.parse_args(argv)
    exe = build(Path(args.out))
    if args.deploy:
        target = Path(args.deploy)
        if exe.parent.resolve() != target.resolve():
            shutil.copy2(exe, target / EXE_NAME if target.exists() else target)
        deploy(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
