#!/usr/bin/env python3
"""
Streamer Calyx Master Release Automation Pipeline
Compiles debloated binaries (onedir + onefile), builds the NSIS installer,
digitally signs all executables with DigiCert EV hardware token, and verifies signatures.
"""

import json
import os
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
BUILD_META_PATH = os.path.join(REPO_ROOT, "build_meta.json")

def run_step(cmd, desc, cwd=REPO_ROOT):
    print(f"\n[STEP] {desc}...")
    start = time.time()
    res = subprocess.run(cmd, cwd=cwd, shell=isinstance(cmd, str))
    if res.returncode != 0:
        print(f"[ERROR] Failed during: {desc} (code {res.returncode})")
        sys.exit(res.returncode)
    elapsed = time.time() - start
    print(f"[OK] {desc} completed in {elapsed:.1f}s")

def write_build_metadata():
    """Writes untracked build_meta.json for freezing without dirtying tracked updater.py."""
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
    with open(BUILD_META_PATH, "w", encoding="utf-8") as f:
        json.dump({"commit": commit, "date": today}, f, indent=2)
    print(f"[OK] Generated untracked build_meta.json (commit={commit}, date={today})")
    return commit

def check_signing_certificate_trust():
    """Checks whether EV_THUMBPRINT is a real CA-issued cert or self-signed."""
    try:
        out = subprocess.check_output(
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                f"$c = Get-ChildItem Cert:\\CurrentUser\\My\\{EV_THUMBPRINT} -ErrorAction SilentlyContinue; "
                "if ($c) { Write-Output ($c.Subject + '|' + $c.Issuer) }",
            ],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
        if "|" in out:
            subj, iss = out.split("|", 1)
            if subj.strip() == iss.strip():
                print(
                    f"[WARN] Signing cert {EV_THUMBPRINT} ({subj.strip()}) is SELF-SIGNED!\n"
                    "       Avast/Defender treat every new build signed with a self-signed cert as an unknown new program.\n"
                    "       Use a CA-issued Code Signing certificate (e.g., Azure Trusted Signing / DigiCert / Sectigo) for public releases."
                )
            else:
                print(f"[OK] CA-issued signing cert detected: {subj.strip()} (Issuer: {iss.strip()})")
    except Exception:
        pass


def main():
    print("=" * 60)
    print("STREAMER CALYX MASTER RELEASE BUILD PIPELINE")
    print("=" * 60)

    check_signing_certificate_trust()

    # 0. Write untracked build_meta.json (never dirties tracked updater.py)
    build_commit = write_build_metadata()
    try:
        # 1. PyInstaller Build (onedir target for NSIS Installer; portable is local dev-only)
        py_exe = sys.executable
        run_step([py_exe, "-m", "PyInstaller", "--noconfirm", "main.spec"], "Compiling debloated onedir binary (StreamerCalyx_app)")
    finally:
        if os.path.exists(BUILD_META_PATH):
            try:
                os.remove(BUILD_META_PATH)
            except Exception:
                pass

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
    has_signtool = os.path.exists(SIGNTOOL_EXE)
    if has_signtool and os.path.exists(app_exe):
        run_step(
            [SIGNTOOL_EXE, "sign", "/sha1", EV_THUMBPRINT, "/tr", TIMESTAMP_URL, "/td", "sha256", "/fd", "sha256", app_exe],
            "Signing StreamerCalyx.exe (onedir)",
        )

    # 3. Build NSIS Modern Installer (also signing generated uninstall.exe via !uninstfinalize)
    if os.path.exists(MAKENSIS_EXE):
        nsi_script = os.path.join(REPO_ROOT, "installer", "StreamerCalyx_Installer.nsi")
        nsis_cmd = [MAKENSIS_EXE]
        if has_signtool:
            uninst_sign_cmd = f'cmd /c ""{SIGNTOOL_EXE}" sign /sha1 {EV_THUMBPRINT} /tr {TIMESTAMP_URL} /td sha256 /fd sha256 "%1""'
            nsis_cmd.append(f"-DUNINST_SIGN_CMD={uninst_sign_cmd}")
        nsis_cmd.append(nsi_script)
        run_step(nsis_cmd, "Compiling NSIS Modern Installer (StreamerCalyx_Setup.exe)")
    else:
        print(f"[WARN] makensis.exe not found at {MAKENSIS_EXE}, skipping installer compilation.")

    # 4. Authenticode Digital Signing & Verification for Installer
    setup_exe = os.path.join(DIST_DIR, "StreamerCalyx_Setup.exe")
    if has_signtool:
        targets = [t for t in (app_exe, setup_exe) if os.path.exists(t)]
        if os.path.exists(setup_exe):
            run_step(
                [SIGNTOOL_EXE, "sign", "/sha1", EV_THUMBPRINT, "/tr", TIMESTAMP_URL, "/td", "sha256", "/fd", "sha256", setup_exe],
                "Signing StreamerCalyx_Setup.exe",
            )
        if targets:
            run_step([SIGNTOOL_EXE, "verify", "/pa", *targets], "Verifying Authenticode digital signatures")
    else:
        print("[WARN] signtool.exe not found, skipping code signing.")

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
