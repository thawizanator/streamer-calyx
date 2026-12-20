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


class TestRemoteLanStartupAndReconnect(unittest.TestCase):
    def test_resolve_director_api_key_and_apply_role_daemons_token(self):
        import director_tab
        import main
        import streamlabs_client

        secret = "slobs-lan-secret-987"
        obf = director_tab.obfuscate_str(secret)

        self.assertEqual(director_tab.resolve_director_api_key({"api_key_obf": obf}), secret)
        self.assertEqual(director_tab.resolve_director_api_key({"api_key": "plain-tok", "api_key_obf": obf}), "plain-tok")
        self.assertEqual(director_tab.resolve_director_api_key({}), "")

        for role, sub in (("director", "lan"), ("streamer", "p2p")):
            slobs_mock = MagicMock()
            slobs_mock.is_connected.return_value = True
            ov = SimpleNamespace(
                role_profile=role,
                director_subrole=sub,
                director_settings={
                    "conn_mode": "remote",
                    "remote_host": "192.168.4.119",
                    "remote_port": "59650",
                    "api_key_obf": obf,
                },
            )
            with patch.object(streamlabs_client, "get_streamlabs_client", return_value=slobs_mock):
                main.RedBorderOverlay.apply_role_daemons(ov)
            slobs_mock.configure_connection.assert_called_once_with(
                mode="remote",
                host="192.168.4.119",
                port=59650,
                token=secret,
            )

        # Plaintext fallback (e.g., immediately after SetupWizard writes api_key)
        slobs_plain = MagicMock()
        slobs_plain.is_connected.return_value = True
        ov_plain = SimpleNamespace(
            role_profile="director",
            director_subrole="lan",
            director_settings={
                "conn_mode": "remote",
                "remote_host": "192.168.4.119",
                "remote_port": "59650",
                "api_key": "wizard-token",
            },
        )
        with patch.object(streamlabs_client, "get_streamlabs_client", return_value=slobs_plain):
            main.RedBorderOverlay.apply_role_daemons(ov_plain)
        slobs_plain.configure_connection.assert_called_once_with(
            mode="remote",
            host="192.168.4.119",
            port=59650,
            token="wizard-token",
        )

    def test_director_tab_load_from_settings_remote_populates_host_before_soundboard_connect(self):
        import director_tab

        slobs_mock = MagicMock()
        slobs_mock.is_connected.return_value = True
        slobs_mock.get_cached_audio_sources.return_value = []
        connect_calls = []

        def fake_connect_to_host(_self, host, port=59651):
            connect_calls.append((host, port))

        with patch.object(director_tab, "get_streamlabs_client", return_value=slobs_mock), \
             patch.object(director_tab.SoundboardLANClient, "connect_to_host", fake_connect_to_host), \
             patch.object(director_tab.QTimer, "singleShot"):
            tab = director_tab.DirectorTab(main_win=None)
            try:
                connect_calls.clear()
                slobs_mock.configure_connection.reset_mock()

                secret = "slobs-lan-secret-987"
                tab.load_from_settings({
                    "conn_mode": "remote",
                    "remote_host": "192.168.4.119",
                    "remote_port": "59650",
                    "api_key_obf": director_tab.obfuscate_str(secret),
                })

                self.assertEqual(tab.edit_remote_host.text(), "192.168.4.119")
                self.assertEqual(tab.edit_remote_port.text(), "59650")
                self.assertEqual(tab.edit_api_key.text(), secret)
                self.assertEqual(connect_calls, [("192.168.4.119", 59651)])
                slobs_mock.configure_connection.assert_called_with(
                    mode="remote",
                    host="192.168.4.119",
                    port="59650",
                    token=secret,
                )

                # Calling set_role_profile("director", "lan") when combo_conn_mode is already "remote"
                # must still connect SoundboardLANClient using the configured LAN host/port.
                connect_calls.clear()
                self.assertEqual(tab.combo_conn_mode.currentData(), "remote")
                tab.set_role_profile("director", "lan")
                self.assertEqual(connect_calls, [("192.168.4.119", 59651)])
            finally:
                if getattr(tab, "soundboard_lan_client", None):
                    tab.soundboard_lan_client.disconnect_client()
                tab.deleteLater()


class TestLinuxBroadcastAndMultichat(unittest.TestCase):
    def test_find_broadcast_app_executable_linux(self):
        import stream_launch_tab

        dummy_tab = SimpleNamespace()
        # 1. Finds obs-studio via PATH (shutil.which)
        with patch.object(stream_launch_tab.sys, "platform", "linux"), \
             patch.object(stream_launch_tab.shutil, "which", side_effect=lambda c: "/usr/bin/obs-studio" if c == "obs-studio" else None), \
             patch.object(stream_launch_tab.os.path, "isfile", side_effect=lambda p: p == "/usr/bin/obs-studio"):
            found = stream_launch_tab.StreamLaunchTab._find_broadcast_app_executable(dummy_tab)
            self.assertEqual(found, "/usr/bin/obs-studio")

        # 2. Falls back to Flatpak OBS export when PATH has nothing
        flatpak_sys = "/var/lib/flatpak/exports/bin/com.obsproject.Studio"
        with patch.object(stream_launch_tab.sys, "platform", "linux"), \
             patch.object(stream_launch_tab.shutil, "which", return_value=None), \
             patch.object(stream_launch_tab.os.path, "isfile", side_effect=lambda p: p == flatpak_sys):
            found_fp = stream_launch_tab.StreamLaunchTab._find_broadcast_app_executable(dummy_tab)
            self.assertEqual(found_fp, flatpak_sys)

    def test_is_broadcast_process_running_linux_proc_scan(self):
        import builtins
        import io
        import stream_launch_tab

        dummy_tab = SimpleNamespace()

        def _make_fake_open(proc_files: dict):
            real_open = builtins.open

            def fake_open(path, mode="r", *args, **kwargs):
                norm = str(path).replace("\\", "/")
                if norm in proc_files:
                    data = proc_files[norm]
                    if "b" in mode:
                        return io.BytesIO(data if isinstance(data, bytes) else data.encode("utf-8"))
                    return io.StringIO(data.decode("utf-8") if isinstance(data, bytes) else data)
                if norm.startswith("/proc/"):
                    raise OSError("No such proc file")
                return real_open(path, mode, *args, **kwargs)

            return fake_open

        # Unrelated bash command + own pid should NOT trigger; obs-studio should trigger
        own_pid = str(os.getpid())
        with patch.object(stream_launch_tab.sys, "platform", "linux"), \
             patch.object(stream_launch_tab.os.path, "isdir", side_effect=lambda p: p == "/proc"), \
             patch.object(stream_launch_tab.os, "listdir", return_value=[own_pid, "101", "202"]):
            # Case A: only own PID and unrelated bash command
            files_neg = {
                f"/proc/{own_pid}/comm": "obs\n",
                "/proc/101/comm": "bash\n",
                "/proc/101/cmdline": b"/bin/bash\x00-c\x00echo obs\x00",
            }
            with patch("builtins.open", side_effect=_make_fake_open(files_neg)):
                self.assertFalse(stream_launch_tab.StreamLaunchTab._is_broadcast_process_running(dummy_tab))

            # Case B: /proc/<pid>/cmdline has /usr/bin/streamlabs-desktop
            files_sl = {
                "/proc/101/comm": "bash\n",
                "/proc/202/comm": "streamlabs-desk\n",
                "/proc/202/cmdline": b"/usr/bin/streamlabs-desktop\x00--no-sandbox\x00",
            }
            with patch("builtins.open", side_effect=_make_fake_open(files_sl)):
                self.assertTrue(stream_launch_tab.StreamLaunchTab._is_broadcast_process_running(dummy_tab))

            # Case C: Flatpak OBS via wrapper
            files_fp = {
                "/proc/202/comm": "flatpak\n",
                "/proc/202/cmdline": b"/usr/bin/flatpak\x00run\x00com.obsproject.Studio\x00",
            }
            with patch("builtins.open", side_effect=_make_fake_open(files_fp)):
                self.assertTrue(stream_launch_tab.StreamLaunchTab._is_broadcast_process_running(dummy_tab))

    def test_multichat_plugin_v105_integrity_and_fedora_fonts(self):
        import hashlib
        import json
        import zipfile

        pkg_path = os.path.join(REPO_ROOT, "plugins", "calyx.multichat.calyxplugin")
        self.assertTrue(os.path.isfile(pkg_path))
        with zipfile.ZipFile(pkg_path, "r") as zf:
            names = set(zf.namelist())
            self.assertIn("MANIFEST.sha256", names)
            self.assertIn("plugin.json", names)
            self.assertIn("main.py", names)

            pjson = json.loads(zf.read("plugin.json").decode("utf-8"))
            self.assertEqual(pjson.get("version"), "1.0.5")

            manifest = json.loads(zf.read("MANIFEST.sha256").decode("utf-8"))
            for fname in ("main.py", "plugin.json", "README.md"):
                self.assertIn(fname, manifest)
                actual = hashlib.sha256(zf.read(fname)).hexdigest()
                self.assertEqual(actual, manifest[fname], f"SHA256 mismatch for {fname}")

            main_src = zf.read("main.py").decode("utf-8")
            self.assertIn("def _default_font_family()", main_src)
            self.assertIn("Cantarell", main_src)
            self.assertIn("disable_all_toasts", main_src)
            self.assertIn("watched_users", main_src)


if __name__ == "__main__":
    unittest.main()
