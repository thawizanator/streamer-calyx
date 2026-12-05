"""
QA Verification & Bug Reproduction Suite for Streamer Calyx
Covers:
  1. NSIS Installer / Uninstaller running-process check, prompt, & compilability.
  2. Runtime single-instance lock, Win32 RegisterHotKey migration, and frozen write isolation.
  3. Remaining Avast false-positive / release pipeline blockers (self-signed cert,
     unsigned uninstall.exe, stale/unsigned dist artifacts, remaining `keyboard` imports,
     and build_release.py dirtying tracked updater.py).
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from cryptography import x509
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QApplication

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))
NSI_PATH = os.path.join(REPO_ROOT, "installer", "StreamerCalyx_Installer.nsi")
MAKENSIS_EXE = os.path.join(REPO_ROOT, "tools", "nsis", "makensis.exe")
BUILD_RELEASE_PATH = os.path.join(REPO_ROOT, "build_release.py")
VERSION_INFO_PATH = os.path.join(REPO_ROOT, "version_info.txt")
CERT_PATH = os.path.join(REPO_ROOT, "ThaWizanator_CodeSigning.cer")

_APP = QApplication.instance() or QApplication([])


def _read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def _strip_nsis_comments(src: str) -> str:
    lines = []
    for raw in src.splitlines():
        stripped = re.split(r"(?:^|\s)[;#]", raw, maxsplit=1)[0]
        if stripped.strip():
            lines.append(stripped)
    return "\n".join(lines)


def _extract_nsis_block(cleaned_src: str, header_regex: str, end_token: str) -> str:
    end_prefix = r"(?:^|\s)" if not end_token[0].isalnum() else r"\b"
    pattern = rf"(?is){header_regex}(.*?){end_prefix}{re.escape(end_token)}\b"
    m = re.search(pattern, cleaned_src)
    return m.group(1) if m else ""


def _resolve_nsis_func_body(cleaned_src: str, func_name: str) -> str:
    """Extracts a Function body and inlines any referenced helper functions/macros."""
    body = _extract_nsis_block(cleaned_src, rf"\bFunction\s+{re.escape(func_name)}\b", "FunctionEnd")
    if not body:
        return ""
    resolved = [body]
    for called in re.findall(r"(?im)^\s*Call\s+([.\w]+)", body):
        helper = _extract_nsis_block(cleaned_src, rf"\bFunction\s+{re.escape(called)}\b", "FunctionEnd")
        if helper:
            resolved.append(helper)
            continue
        # Handle macro-defined functions such as DEFINE_RUNNING_APP_CHECK
        macro_body = _extract_nsis_block(cleaned_src, r"!macro\s+DEFINE_RUNNING_APP_CHECK\b[^\n]*", "!macroend")
        if macro_body and ("CheckAndCloseRunningApp" in called):
            resolved.append(macro_body)
    return "\n".join(resolved)


def _authenticode_info(paths: list[str]) -> list[dict]:
    existing = [p for p in paths if os.path.exists(p)]
    if not existing:
        return []
    ps_paths = ", ".join("'" + p.replace("'", "''") + "'" for p in existing)
    ps_cmd = (
        f"Get-AuthenticodeSignature {ps_paths} | "
        "Select-Object Path, @{N='Status';E={$_.Status.ToString()}}, "
        "@{N='Subject';E={if($_.SignerCertificate){$_.SignerCertificate.Subject}else{''}}}, "
        "@{N='Issuer';E={if($_.SignerCertificate){$_.SignerCertificate.Issuer}else{''}}}, "
        "@{N='Thumbprint';E={if($_.SignerCertificate){$_.SignerCertificate.Thumbprint}else{''}}} | "
        "ConvertTo-Json -Compress"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(f"PowerShell Authenticode check failed: {res.stderr}")
    data = json.loads(res.stdout)
    return data if isinstance(data, list) else [data]


class TestInstallerRunningAppCheck(unittest.TestCase):
    """Verifies installer and uninstaller running-process detection and user prompt."""

    def test_nsis_script_compiles_cleanly_in_isolation(self):
        self.assertTrue(os.path.exists(MAKENSIS_EXE), f"Missing makensis.exe at {MAKENSIS_EXE}")
        self.assertTrue(os.path.exists(NSI_PATH), f"Missing NSIS script at {NSI_PATH}")

        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "installer")
            dist_app = os.path.join(tmp, "dist", "StreamerCalyx_app")
            os.makedirs(inst_dir, exist_ok=True)
            os.makedirs(dist_app, exist_ok=True)

            shutil.copy2(NSI_PATH, os.path.join(inst_dir, "StreamerCalyx_Installer.nsi"))
            for asset in ("icon.ico", "icon.png"):
                shutil.copy2(os.path.join(REPO_ROOT, asset), os.path.join(tmp, asset))
            with open(os.path.join(dist_app, "StreamerCalyx.exe"), "wb") as f:
                f.write(b"MZ" + b"\x00" * 128)

            res = subprocess.run(
                [MAKENSIS_EXE, "/V2", os.path.join(inst_dir, "StreamerCalyx_Installer.nsi")],
                capture_output=True,
                text=True,
                timeout=60,
            )
            out_exe = os.path.join(tmp, "dist", "StreamerCalyx_Setup.exe")
            self.assertEqual(res.returncode, 0, f"makensis failed:\n{res.stdout}\n{res.stderr}")
            self.assertTrue(os.path.exists(out_exe), "Compiled installer executable was not produced")

    def test_installer_oninit_and_pre_instfiles_check_running_calyx_process(self):
        cleaned = _strip_nsis_comments(_read_text(NSI_PATH))
        on_init = _resolve_nsis_func_body(cleaned, ".onInit")
        self.assertTrue(on_init, "StreamerCalyx_Installer.nsi must define Function .onInit.")

        detect_pattern = re.compile(
            r"(nsProcess|FindProcDLL|Processes::|CreateToolhelp32Snapshot|Process32|"
            r"tasklist|Get-Process|OpenMutex|FindWindow|app\.lock)",
            re.IGNORECASE,
        )
        self.assertRegex(on_init, detect_pattern)
        self.assertRegex(on_init, r"(StreamerCalyx\.exe|PRODUCT_EXE)")

        # Also check pre-install page guard so user launching Calyx mid-wizard is caught
        self.assertRegex(cleaned, r"!define\s+MUI_PAGE_CUSTOMFUNCTION_PRE\s+(\w+)")
        pre_fn = re.search(r"!define\s+MUI_PAGE_CUSTOMFUNCTION_PRE\s+(\w+)", cleaned).group(1)
        pre_body = _resolve_nsis_func_body(cleaned, pre_fn)
        self.assertRegex(pre_body, detect_pattern)

    def test_installer_prompts_user_to_close_or_offers_auto_close_and_aborts_if_running(self):
        cleaned = _strip_nsis_comments(_read_text(NSI_PATH))
        on_init = _resolve_nsis_func_body(cleaned, ".onInit")
        self.assertTrue(on_init, "Missing Function .onInit in StreamerCalyx_Installer.nsi")

        self.assertRegex(
            on_init,
            r"\bMessageBox\b[^\n]*\b(MB_YESNO|MB_YESNOCANCEL|MB_RETRYCANCEL|MB_OKCANCEL)\b",
        )
        self.assertRegex(on_init, r"\b(Abort|Quit)\b")
        self.assertRegex(on_init, r"(taskkill|TerminateProcess|KillProcess|SendMessage|WM_CLOSE|Stop-Process)")

    def test_uninstaller_oninit_checks_for_running_calyx_process(self):
        cleaned = _strip_nsis_comments(_read_text(NSI_PATH))
        un_on_init = _resolve_nsis_func_body(cleaned, "un.onInit")
        self.assertTrue(un_on_init, "StreamerCalyx_Installer.nsi must define Function un.onInit.")
        self.assertRegex(un_on_init, r"(StreamerCalyx\.exe|PRODUCT_EXE)")
        self.assertRegex(un_on_init, r"\bMessageBox\b")
        self.assertRegex(un_on_init, r"\b(Abort|Quit)\b")

    def test_main_single_instance_lock_blocks_duplicate_and_recovers_stale_pid(self):
        with tempfile.TemporaryDirectory() as tmp_appdata:
            with (
                patch.dict(os.environ, {"APPDATA": tmp_appdata}),
                patch("debug_logger.install_crash_handler"),
            ):
                spec = importlib.util.spec_from_file_location(
                    "calyx_main_qa", os.path.join(REPO_ROOT, "main.py")
                )
                calyx_main = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(calyx_main)

                lock_path = os.path.join(tmp_appdata, "StreamerCalyx", "app.lock")
                os.makedirs(os.path.dirname(lock_path), exist_ok=True)
                calyx_main.LOCK_FILE = lock_path
                calyx_main.lock_file_handle = None

                try:
                    with open(lock_path, "w", encoding="utf-8") as f:
                        f.write("99999999")
                    self.assertTrue(calyx_main.check_single_instance())
                    with open(lock_path, "r", encoding="utf-8") as f:
                        self.assertEqual(int(f.read().strip()), os.getpid())

                    self.assertTrue(calyx_main.is_pid_running(os.getpid()))
                    self.assertFalse(calyx_main.check_single_instance())
                finally:
                    if calyx_main.lock_file_handle:
                        calyx_main.lock_file_handle.close()
                        calyx_main.lock_file_handle = None
                    if os.path.exists(lock_path):
                        os.remove(lock_path)


class TestAvastFalsePositiveRootCauses(unittest.TestCase):
    """Verifies fixes and reproduces remaining Avast trust / release blockers."""

    def test_nsis_avoids_solid_lzma_header_signature_trigger(self):
        cleaned = _strip_nsis_comments(_read_text(NSI_PATH))
        self.assertNotRegex(cleaned, r"(?im)^\s*SetCompressor\s+/SOLID\s+lzma\b")

    def test_version_info_matches_updater_and_installer(self):
        import updater

        nsi_src = _read_text(NSI_PATH)
        ver_info = _read_text(VERSION_INFO_PATH)

        m_nsi = re.search(r'!define\s+PRODUCT_VERSION\s+"([^"]+)"', nsi_src)
        self.assertIsNotNone(m_nsi)
        self.assertEqual(m_nsi.group(1), updater.CURRENT_VERSION)

        m_prod = re.search(r"StringStruct\('ProductVersion',\s*'([^']+)'\)", ver_info)
        self.assertIsNotNone(m_prod)
        self.assertEqual(m_prod.group(1), updater.CURRENT_VERSION)

    def test_frozen_runtime_saves_never_write_into_install_directory(self):
        """Frozen builds must write runtime JSON only to %APPDATA%\\StreamerCalyx, never _internal."""
        with tempfile.TemporaryDirectory() as tmp_root:
            tmp_appdata = os.path.join(tmp_root, "appdata")
            tmp_install_internal = os.path.join(tmp_root, "install_dir", "_internal")
            os.makedirs(tmp_appdata, exist_ok=True)
            os.makedirs(tmp_install_internal, exist_ok=True)

            with (
                patch.dict(os.environ, {"APPDATA": tmp_appdata}),
                patch("debug_logger.install_crash_handler"),
                patch.object(sys, "frozen", True, create=True),
            ):
                spec_main = importlib.util.spec_from_file_location(
                    "calyx_main_save_qa", os.path.join(REPO_ROOT, "main.py")
                )
                calyx_main = importlib.util.module_from_spec(spec_main)
                spec_main.loader.exec_module(calyx_main)

                calyx_main.CONFIG_FILE = os.path.join(tmp_appdata, "StreamerCalyx", "config.json")
                calyx_main.LOCAL_CONFIG_FILE = os.path.join(tmp_install_internal, "config.json")
                os.makedirs(os.path.dirname(calyx_main.CONFIG_FILE), exist_ok=True)

                dummy_overlay = types.SimpleNamespace(
                    target_monitor_index=0,
                    border_thickness=10,
                    border_color=QColor("#ff0000"),
                    border_opacity=1.0,
                    is_flashing=False,
                    flash_speed_name="Squirrel",
                    activation_hotkey="ctrl+add",
                    primary_hotkey_enabled=False,
                    start_on_boot=False,
                    streamer_mode=True,
                    content_creator_mode=True,
                    debug_mode=False,
                    check_updates_on_startup=True,
                    auto_update_enabled=False,
                    update_channel="beta",
                    theme_preference="dark",
                    sidebar_collapsed=False,
                    collapsed_categories=[],
                    setup_wizard_completed=True,
                    dpi_mode="system",
                    twitch_channel="",
                    twitch_login="",
                    twitch_client_id="",
                    twitch_redirect_uri="",
                    twitch_user_id="",
                    twitch_display_name="",
                    twitch_broadcaster_type="",
                    twitch_token="",
                    twitch_macros=[],
                    beta_telemetry_acknowledged=True,
                    launch_checklist=[],
                    launch_start_chrono=True,
                    launch_start_trivia=True,
                    role_profile="streamer",
                    director_subrole="p2p",
                    unlocked_tab_overrides=[],
                    creator_socials={},
                    _export_discord_go_live=lambda: {},
                )
                calyx_main.RedBorderOverlay.save_settings(dummy_overlay)

                import soundboard_engine

                sb_engine = soundboard_engine.SoundboardEngine.__new__(soundboard_engine.SoundboardEngine)
                sb_engine.master_volume = 1.0
                sb_engine.exclusive_mode = False
                sb_engine.selected_device_name = ""
                sb_engine.clips = []
                sb_engine._bound_hotkeys = {}
                with (
                    patch.object(
                        soundboard_engine,
                        "CONFIG_PATH",
                        os.path.join(tmp_appdata, "StreamerCalyx", "soundboard_config.json"),
                    ),
                    patch.object(
                        soundboard_engine,
                        "LOCAL_CONFIG_PATH",
                        os.path.join(tmp_install_internal, "soundboard_config.json"),
                    ),
                    patch.object(sb_engine, "sync_keyboard_hooks", lambda: None),
                ):
                    sb_engine.save_config()

                import director_tab

                dt = types.SimpleNamespace(user_permissions={"host": {"can_switch": True}})
                fake_dt_file = os.path.join(tmp_install_internal, "director_tab.py")
                with patch.object(director_tab, "__file__", fake_dt_file):
                    director_tab.DirectorTab._sync_permissions_file(dt)

            self.assertEqual(sorted(os.listdir(tmp_install_internal)), [])
            self.assertTrue(os.path.exists(os.path.join(tmp_appdata, "StreamerCalyx", "config.json")))
            self.assertTrue(os.path.exists(os.path.join(tmp_appdata, "StreamerCalyx", "soundboard_config.json")))
            self.assertTrue(os.path.exists(os.path.join(tmp_appdata, "StreamerCalyx", "director_permissions.json")))

    def test_updater_no_longer_uses_hidden_powershell_bypass(self):
        updater_src = _read_text(os.path.join(REPO_ROOT, "updater.py"))
        self.assertNotIn("-WindowStyle", updater_src)
        self.assertNotIn("apply_update.ps1", updater_src)

    def test_signing_certificate_is_trusted_ca_not_self_signed(self):
        self.assertTrue(os.path.exists(CERT_PATH), f"Missing certificate file {CERT_PATH}")
        with open(CERT_PATH, "rb") as f:
            raw = f.read()
        cert = (
            x509.load_pem_x509_certificate(raw)
            if b"-----BEGIN CERTIFICATE-----" in raw
            else x509.load_der_x509_certificate(raw)
        )
        self.assertNotEqual(
            cert.issuer,
            cert.subject,
            f"Code-signing cert {CERT_PATH} is self-signed (Issuer == Subject == {cert.subject.rfc4514_string()}); "
            "Avast FileRep/CyberCapture treats every rebuild signed with a self-signed cert as an unknown untrusted binary.",
        )

        built_bins = [
            os.path.join(REPO_ROOT, "dist", "StreamerCalyx_Setup.exe"),
            os.path.join(REPO_ROOT, "dist", "StreamerCalyx_app", "StreamerCalyx.exe"),
        ]
        for info in _authenticode_info(built_bins):
            self.assertEqual(info["Status"], "Valid", f"Signature status on {info['Path']} is {info['Status']}")
            self.assertNotEqual(
                info["Issuer"],
                info["Subject"],
                f"{info['Path']} is signed by self-signed certificate ({info['Subject']}), not a public CA.",
            )

    def test_uninstaller_signing_configured_and_installed_uninstaller_signed(self):
        cleaned = _strip_nsis_comments(_read_text(NSI_PATH))
        has_uninst_finalize = bool(re.search(r"(?im)^\s*!uninstfinalize\b", cleaned))
        self.assertTrue(
            has_uninst_finalize,
            "StreamerCalyx_Installer.nsi does not configure !uninstfinalize to sign uninstall.exe; "
            "unsigned uninstall.exe in the install folder is flagged by Avast CyberCapture/autosandbox.",
        )

        installed_uninst = r"E:\StreamerCalyx\uninstall.exe"
        if os.path.exists(installed_uninst):
            info = _authenticode_info([installed_uninst])[0]
            self.assertEqual(
                info["Status"],
                "Valid",
                f"{installed_uninst} Authenticode status is {info['Status']} (expected Valid).",
            )

    def test_dist_artifacts_are_up_to_date_and_signed(self):
        setup_exe = os.path.join(REPO_ROOT, "dist", "StreamerCalyx_Setup.exe")
        app_exe = os.path.join(REPO_ROOT, "dist", "StreamerCalyx_app", "StreamerCalyx.exe")
        self.assertTrue(os.path.exists(setup_exe), f"Missing {setup_exe}")
        self.assertTrue(os.path.exists(app_exe), f"Missing {app_exe}")

        latest_src_mtime = max(
            os.path.getmtime(os.path.join(REPO_ROOT, p))
            for p in ("main.py", "input_manager.py", "updater.py", "soundboard_engine.py", "director_tab.py", "version_info.txt")
        )
        self.assertGreaterEqual(
            os.path.getmtime(app_exe),
            latest_src_mtime,
            "dist/StreamerCalyx_app/StreamerCalyx.exe is stale relative to modified Python sources; rebuild via build_release.py.",
        )
        self.assertGreaterEqual(
            os.path.getmtime(setup_exe),
            os.path.getmtime(app_exe),
            "dist/StreamerCalyx_Setup.exe is older than dist/StreamerCalyx_app/StreamerCalyx.exe.",
        )
        for info in _authenticode_info([app_exe, setup_exe]):
            self.assertEqual(
                info["Status"],
                "Valid",
                f"Dist artifact {info['Path']} Authenticode status is {info['Status']} (expected Valid).",
            )

    def test_no_keyboard_module_imported_anywhere_in_runtime(self):
        runtime_modules = [
            "input_manager.py",
            "main.py",
            "soundboard_engine.py",
            "plugin_engine.py",
            "director_panel.py",
        ]
        remaining = []
        for mod_name in runtime_modules:
            src = _read_text(os.path.join(REPO_ROOT, mod_name))
            if re.search(r"\bimport\s+keyboard\b", src):
                remaining.append(mod_name)
        self.assertEqual(
            remaining,
            [],
            f"Runtime modules still retain `import keyboard` (causing PyInstaller to bundle WH_KEYBOARD_LL hook library): {remaining}",
        )

    def test_build_release_does_not_dirty_tracked_updater_py(self):
        build_src = _read_text(BUILD_RELEASE_PATH)
        mutates_updater = 'with open(updater_path, "w"' in build_src
        self.assertFalse(
            mutates_updater,
            "build_release.py mutates tracked updater.py on every build, altering bytecode/hash even when code is unchanged.",
        )
        res = subprocess.run(
            ["git", "diff", "--name-only", "--", "updater.py"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(
            res.stdout.strip(),
            "",
            "updater.py has uncommitted modifications in git working tree.",
        )


if __name__ == "__main__":
    unittest.main()
