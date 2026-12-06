#!/usr/bin/env python3
"""
Streamer Calyx - Linux Fedora Release Builder
Builds the PyInstaller onedir bundle (dist/StreamerCalyx_app) and packages a
distributable .tar.gz archive with desktop integration files.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from datetime import date

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(REPO_ROOT, "dist")
BUILD_META_PATH = os.path.join(REPO_ROOT, "build_meta.json")


def write_build_metadata() -> str:
    commit = ""
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        commit = "fedora"
    today = date.today().isoformat()
    with open(BUILD_META_PATH, "w", encoding="utf-8") as f:
        json.dump({"commit": commit, "date": today}, f, indent=2)
    return commit


def main() -> int:
    if not sys.platform.startswith("linux"):
        print("[WARN] build_linux.py is intended to run on Linux (Fedora) to produce ELF binaries.")

    write_build_metadata()
    try:
        res = subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "main.spec"], cwd=REPO_ROOT)
        if res.returncode != 0:
            return res.returncode
    finally:
        if os.path.exists(BUILD_META_PATH):
            try:
                os.remove(BUILD_META_PATH)
            except OSError:
                pass

    app_dir = os.path.join(DIST_DIR, "StreamerCalyx_app")
    if not os.path.isdir(app_dir):
        print(f"[ERROR] Missing PyInstaller output at {app_dir}")
        return 1

    for asset in ("icon.png",):
        src = os.path.join(REPO_ROOT, asset)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(app_dir, asset))

    desktop_src = os.path.join(REPO_ROOT, "packaging", "linux", "streamercalyx.desktop")
    if os.path.exists(desktop_src):
        with open(desktop_src, "r", encoding="utf-8") as df:
            desktop_txt = df.read()
        desktop_txt = desktop_txt.replace("Exec=streamercalyx", "Exec=./StreamerCalyx")
        with open(os.path.join(app_dir, "streamercalyx.desktop"), "w", encoding="utf-8", newline="\n") as df:
            df.write(desktop_txt)

    arch = platform.machine() or "x86_64"
    archive_path = os.path.join(DIST_DIR, f"StreamerCalyx-Linux-{arch}.tar.gz")
    with tarfile.open(archive_path, "w:gz") as tf:
        tf.add(app_dir, arcname="StreamerCalyx")
    print(f"[OK] Created Linux release bundle: {archive_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
