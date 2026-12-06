"""
Cross-Platform & Fedora Linux Readiness Test Suite for Streamer Calyx.
Simulates Linux (Wayland/X11, XDG_CONFIG_HOME, /dev/input/js*, libX11 XGrabKey,
xdg-open, gdbus/nautilus, systemd/XDG autostart) and validates static portability.
"""

from __future__ import annotations

import ast
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication

_APP = QApplication.instance() or QApplication([])

REPO_ROOT = os.path.dirname(os.path.abspath(__file__))


class TestPlatformUtilsLinux(unittest.TestCase):
    def test_xdg_config_dir_and_display_label(self):
        import platform_utils

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(platform_utils.sys, "platform", "linux"), \
                 patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                d = platform_utils.get_app_data_dir("StreamerCalyx", migrate_legacy=False)
                self.assertEqual(d, os.path.join(tmp, "StreamerCalyx"))
                self.assertTrue(os.path.isdir(d))
                self.assertEqual(platform_utils.get_app_data_display_path(), "~/.config/StreamerCalyx")
                self.assertEqual(platform_utils.subprocess_no_window_kwargs(), {})

    def test_linux_autostart_desktop_entry_create_and_remove(self):
        import platform_utils

        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(platform_utils.sys, "platform", "linux"), \
                 patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}, clear=False):
                self.assertFalse(platform_utils.is_autostart_enabled("StreamerCalyx"))
                ok = platform_utils.set_autostart(True, "StreamerCalyx", script_path=os.path.join(REPO_ROOT, "main.py"))
                self.assertTrue(ok)
                self.assertTrue(platform_utils.is_autostart_enabled("StreamerCalyx"))

                desktop_file = os.path.join(tmp, "autostart", "streamercalyx.desktop")
                self.assertTrue(os.path.exists(desktop_file))
                with open(desktop_file, "r", encoding="utf-8") as f:
                    content = f.read()
                self.assertIn("[Desktop Entry]", content)
                self.assertIn("X-GNOME-Autostart-enabled=true", content)

                ok_off = platform_utils.set_autostart(False, "StreamerCalyx")
                self.assertTrue(ok_off)
                self.assertFalse(platform_utils.is_autostart_enabled("StreamerCalyx"))

    def test_linux_open_and_reveal_use_xdg_and_filemanager(self):
        import platform_utils

        with patch.object(platform_utils.sys, "platform", "linux"), \
             patch("platform_utils.shutil.which", side_effect=lambda cmd: f"/usr/bin/{cmd}" if cmd in ("xdg-open", "gdbus") else None), \
             patch("platform_utils.subprocess.Popen") as popen_mock, \
             patch("platform_utils.subprocess.run", return_value=SimpleNamespace(returncode=0)) as run_mock:
            self.assertTrue(platform_utils.open_path_in_os("/tmp/test_log.txt"))
            self.assertEqual(popen_mock.call_args[0][0][0], "/usr/bin/xdg-open")

            self.assertTrue(platform_utils.reveal_file_in_file_manager("/tmp/bundle.txt"))
            self.assertEqual(run_mock.call_args[0][0][0], "/usr/bin/gdbus")
            self.assertIn("org.freedesktop.FileManager1.ShowItems", run_mock.call_args[0][0])

    def test_linux_chromium_browser_discovery(self):
        import platform_utils

        with patch.object(platform_utils.sys, "platform", "linux"), \
             patch("platform_utils.shutil.which", side_effect=lambda b: "/usr/bin/chromium-browser" if b == "chromium-browser" else None):
            found = platform_utils.find_chromium_browser()
            self.assertEqual(found, "/usr/bin/chromium-browser")

    def test_linux_theme_detection_gsettings(self):
        import platform_utils

        with patch.object(platform_utils.sys, "platform", "linux"), \
             patch("platform_utils.shutil.which", return_value="/usr/bin/gsettings"), \
             patch("platform_utils.subprocess.run", return_value=SimpleNamespace(stdout="'prefer-dark'\n", returncode=0)):
            self.assertEqual(platform_utils.detect_linux_theme(), "dark")

        with patch.object(platform_utils.sys, "platform", "linux"), \
             patch("platform_utils.shutil.which", return_value="/usr/bin/gsettings"), \
             patch("platform_utils.subprocess.run", return_value=SimpleNamespace(stdout="'prefer-light'\n", returncode=0)):
            self.assertEqual(platform_utils.detect_linux_theme(), "light")


class TestLinuxInputAndEngines(unittest.TestCase):
    def test_x11_hotkey_parser(self):
        import input_manager

        parsed = input_manager.parse_x11_hotkey("ctrl+add")
        self.assertIsNotNone(parsed)
        mods, ksyms = parsed
        self.assertEqual(mods, 0x0004)
        self.assertIn(0xFFAB, ksyms)

        parsed_slash = input_manager.parse_x11_hotkey("ctrl+shift+/")
        self.assertIsNotNone(parsed_slash)
        mods2, ksyms2 = parsed_slash
        self.assertEqual(mods2, 0x0004 | 0x0001)
        self.assertIn(0x002F, ksyms2)

        self.assertIsNone(input_manager.parse_x11_hotkey("a+b"))
        self.assertIsNone(input_manager.parse_x11_hotkey(""))

    def test_linux_gamepad_js_event_decoding(self):
        import input_manager

        worker = input_manager.PeripheralWorker()
        captured = []
        worker.action_triggered_signal.connect(captured.append)
        worker.update_bindings({
            "test_pad": {"device": "gamepad", "binding": "LB+A", "hold": 0.0, "enabled": True}
        })

        # Simulate /dev/input/js0 packets: LB pressed (btn 4 = 1), A pressed (btn 0 = 1)
        pkt_lb = struct.pack("IhBB", 10, 1, 1, 4)
        pkt_a = struct.pack("IhBB", 20, 1, 1, 0)
        read_queue = [pkt_lb, pkt_a, BlockingIOError()]

        def fake_read(_fd, _n):
            nxt = read_queue.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt

        with patch.object(input_manager.os.path, "exists", side_effect=lambda p: p == "/dev/input/js0"), \
             patch.object(input_manager.os, "open", return_value=99), \
             patch.object(input_manager.os, "read", side_effect=fake_read), \
             patch.object(input_manager.os, "close"):
            worker._poll_linux_gamepads(100.0)
            worker.stop()

        self.assertEqual(captured, ["test_pad"])

    def test_streamlabs_local_falls_back_to_ws_on_linux(self):
        import streamlabs_client

        client = streamlabs_client.StreamlabsClient()
        try:
            with patch.object(streamlabs_client.sys, "platform", "linux"), \
                 patch.object(client, "_connect_websocket", return_value=True) as ws_mock, \
                 patch.object(client, "_connect_named_pipe") as pipe_mock:
                ok = client.connect_client()
                self.assertTrue(ok)
                ws_mock.assert_called_once()
                pipe_mock.assert_not_called()
        finally:
            client._watchdog.stop()

    def test_updater_selects_linux_assets_and_handles_packages(self):
        import updater

        assets = [
            {"name": "StreamerCalyx_Setup.exe", "browser_download_url": "https://example/setup.exe"},
            {"name": "StreamerCalyx-Linux-x86_64.AppImage", "browser_download_url": "https://example/calyx.AppImage"},
        ]
        with patch.object(updater.sys, "platform", "linux"):
            self.assertEqual(updater._select_release_asset_url(assets), "https://example/calyx.AppImage")
        with patch.object(updater.sys, "platform", "win32"):
            self.assertEqual(updater._select_release_asset_url(assets), "https://example/setup.exe")


class TestCrossPlatformStaticSafety(unittest.TestCase):
    def test_no_unguarded_os_startfile_and_valid_requirements_markers(self):
        with open(os.path.join(REPO_ROOT, "requirements.txt"), "r", encoding="utf-8") as f:
            req_txt = f.read()
        self.assertIn("sys_platform == \"win32\"", req_txt)

        with open(os.path.join(REPO_ROOT, "main.py"), "r", encoding="utf-8") as f:
            main_src = f.read()
        # QT_QPA_PLATFORM windows override must not be top-level unconditional
        for idx, line in enumerate(main_src.splitlines(), 1):
            if 'QT_QPA_PLATFORM"] = "windows:' in line:
                self.assertTrue(line.startswith("    "), f"main.py:{idx} sets windows QT_QPA_PLATFORM unguarded")

        for fname in os.listdir(REPO_ROOT):
            if not fname.endswith(".py") or fname.startswith("test_"):
                continue
            fpath = os.path.join(REPO_ROOT, fname)
            with open(fpath, "r", encoding="utf-8", errors="replace") as f:
                src = f.read()
            ast.parse(src, filename=fpath)
            if fname != "platform_utils.py":
                self.assertNotIn("os.startfile(", src, f"{fname} still calls os.startfile directly")

    def test_all_modules_import_without_win32_ctypes(self):
        probe = "\n".join([
            "import ctypes, glob, importlib, os, platform, subprocess, sys",
            "import PyQt6.QtWidgets, PyQt6.QtCore, PyQt6.QtGui, PyQt6.QtMultimedia, PyQt6.QtNetwork, numpy, aiortc",
            "sys.platform = 'linux'",
            "for attr in ('WINFUNCTYPE', 'wintypes', 'windll', 'WinDLL', 'oledll', 'OleDLL', 'WinError', 'FormatError'):",
            "    if hasattr(ctypes, attr):",
            "        delattr(ctypes, attr)",
            "for mod in ('ctypes.wintypes', 'winreg', 'msvcrt', 'winsound', 'win32api', 'win32con', 'win32gui', 'win32file', 'pywintypes'):",
            "    sys.modules[mod] = None",
            "for fn in sorted(glob.glob('*.py')):",
            "    if fn.startswith('test_') or fn.startswith('build_'):",
            "        continue",
            "    importlib.import_module(fn[:-3])",
        ])
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["QT_QPA_PLATFORM"] = "offscreen"
        res = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(res.returncode, 0, f"Linux import simulation failed:\n{res.stderr}\n{res.stdout}")


if __name__ == "__main__":
    unittest.main()
