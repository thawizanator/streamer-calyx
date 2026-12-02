#!/usr/bin/env python3
"""
Streamer Calyx Master Release Automation Pipeline
Compiles debloated binaries (onedir + onefile), builds the NSIS installer,
digitally signs all executables with DigiCert EV hardware token, and verifies signatures.
"""

import os
import re
import sys
import shutil
import subprocess
import time
from datetime import date

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(REPO_ROOT, "dist")
TOOLS_DIR = os.path.join(REPO_ROOT, "tools")
MAKENSIS_EXE = os.path.join(TOOLS_DIR, "nsis", "makensis.exe")
SIGNTOOL_EXE = r"C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\signtool.exe"
EV_THUMBPRINT = "4F0585B9717223435582D1F916E17759F2B51496"
TIMESTAMP_URL = "http://timestamp.digicert.com"

def run_step(cmd, desc, cwd=REPO_ROOT):
    print(f"\n[STEP] {desc}...")
    start = time.time()
    res = subprocess.run(cmd, cwd=cwd, shell=True)
    if res.returncode != 0:
        print(f"[ERROR] Failed during: {desc} (code {res.returncode})")
        sys.exit(res.returncode)
    elapsed = time.time() - start
    print(f"[OK] {desc} completed in {elapsed:.1f}s")

def stamp_build_metadata():
    """Syncs BUILD_COMMIT and BUILD_DATE in updater.py with the current Git HEAD before freezing."""
    updater_path = os.path.join(REPO_ROOT, "updater.py")
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
    except Exception:
        commit = ""
    if not commit:
        return ""
    today = date.today().isoformat()
    if os.path.exists(updater_path):
        with open(updater_path, "r", encoding="utf-8") as f:
            src = f.read()
        new_src = re.sub(r'^BUILD_COMMIT\s*=\s*"[^"]*"', f'BUILD_COMMIT = "{commit}"', src, flags=re.MULTILINE)
        new_src = re.sub(r'^BUILD_DATE\s*=\s*"[^"]*"', f'BUILD_DATE = "{today}"', new_src, flags=re.MULTILINE)
        if new_src != src:
            with open(updater_path, "w", encoding="utf-8") as f:
                f.write(new_src)
        print(f"[OK] Stamped updater.py with BUILD_COMMIT={commit}, BUILD_DATE={today}")
    return commit

def main():
    print("=" * 60)
    print("STREAMER CALYX MASTER RELEASE BUILD PIPELINE")
    print("=" * 60)

    # 0. Stamp current git commit hash & date into updater.py
    build_commit = stamp_build_metadata()

    # 1. PyInstaller Build (onedir target for NSIS Installer; portable is local dev-only)
    py_exe = sys.executable
    run_step(f'"{py_exe}" -m PyInstaller --noconfirm main.spec', "Compiling debloated onedir binary (StreamerCalyx_app)")

    # Copy root icon files & ledger into StreamerCalyx_app
    app_dir = os.path.join(DIST_DIR, "StreamerCalyx_app")
    if os.path.exists(app_dir):
        for icon_file in ["icon.ico", "icon.png"]:
            src_icon = os.path.join(REPO_ROOT, icon_file)
            if os.path.exists(src_icon):
                shutil.copy2(src_icon, os.path.join(app_dir, icon_file))
        ledger_html = os.path.join(DIST_DIR, "StreamerCalyx_Ledger.html")
        if os.path.exists(ledger_html):
            shutil.copy2(ledger_html, os.path.join(app_dir, "StreamerCalyx_Ledger.html"))

    # 2. Sign onedir StreamerCalyx.exe BEFORE NSIS packages it
    app_exe = os.path.join(app_dir, "StreamerCalyx.exe")
    if os.path.exists(SIGNTOOL_EXE) and os.path.exists(app_exe):
        sign_app_cmd = f'"{SIGNTOOL_EXE}" sign /sha1 {EV_THUMBPRINT} /tr {TIMESTAMP_URL} /td sha256 /fd sha256 "{app_exe}"'
        run_step(sign_app_cmd, "Signing StreamerCalyx.exe (onedir) with EV certificate")

    # 3. Build NSIS Modern Installer
    if os.path.exists(MAKENSIS_EXE):
        nsi_script = os.path.join(REPO_ROOT, "installer", "StreamerCalyx_Installer.nsi")
        run_step(f'"{MAKENSIS_EXE}" "{nsi_script}"', "Compiling NSIS Modern Installer (StreamerCalyx_Setup.exe)")
    else:
        print(f"[WARN] makensis.exe not found at {MAKENSIS_EXE}, skipping installer compilation.")

    # 4. Authenticode EV Digital Signing & Verification for Installer
    setup_exe = os.path.join(DIST_DIR, "StreamerCalyx_Setup.exe")
    if os.path.exists(SIGNTOOL_EXE):
        targets = [app_exe, setup_exe]
        valid_targets = [f'"{t}"' for t in targets if os.path.exists(t)]
        if os.path.exists(setup_exe):
            sign_cmd = f'"{SIGNTOOL_EXE}" sign /sha1 {EV_THUMBPRINT} /tr {TIMESTAMP_URL} /td sha256 /fd sha256 "{setup_exe}"'
            run_step(sign_cmd, "Signing StreamerCalyx_Setup.exe with EV certificate")
        if valid_targets:
            targets_str = " ".join(valid_targets)
            verify_cmd = f'"{SIGNTOOL_EXE}" verify /pa {targets_str}'
            run_step(verify_cmd, "Verifying Authenticode EV digital signatures")
    else:
        print("[WARN] signtool.exe not found, skipping EV code signing.")

    # 5. Deploy Installer (with build number) to Desktop
    desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.exists(desktop_dir) and os.path.exists(setup_exe):
        desktop_name = f"StreamerCalyx_Setup_{build_commit}.exe" if build_commit else "StreamerCalyx_Setup.exe"
        try:
            shutil.copy2(setup_exe, os.path.join(desktop_dir, desktop_name))
            print(f"[OK] Deployed {desktop_name} to Desktop")
        except Exception as e:
            print(f"[WARN] Could not update Desktop {desktop_name}: {e}")

    print("\n" + "=" * 60)
    print("[SUCCESS] ALL RELEASE ARTIFACTS BUILT, SIGNED & DEPLOYED!")
    print("=" * 60)

if __name__ == "__main__":
    main()
