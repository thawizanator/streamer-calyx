"""
Cross-Platform OS Abstraction Layer for Streamer Calyx (Windows & Linux Fedora).
Centralizes paths (APPDATA vs XDG_CONFIG_HOME), file/folder opening,
autostart integration (Registry vs XDG ~/.config/autostart), PID liveness,
active window inspection, browser discovery, and desktop environment helpers.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any


def is_windows() -> bool:
    return sys.platform == "win32"


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def is_macos() -> bool:
    return sys.platform == "darwin"


def get_linux_session_type() -> str:
    """Returns 'wayland', 'x11', or 'unknown' for Linux desktop sessions."""
    if not is_linux():
        return "n/a"
    stype = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    if stype in ("wayland", "x11", "tty"):
        return stype
    if os.environ.get("WAYLAND_DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def get_linux_distro_info() -> str:
    """Reads /etc/os-release PRETTY_NAME on Linux (e.g., Fedora Linux)."""
    if not is_linux():
        return ""
    try:
        if os.path.exists("/etc/os-release"):
            with open("/etc/os-release", "r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    if line.startswith("PRETTY_NAME="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "Linux"


def get_app_data_dir(app_name: str = "StreamerCalyx", migrate_legacy: bool = True) -> str:
    """
    Returns the persistent per-user configuration/data directory:
      - Windows: %APPDATA%\\StreamerCalyx
      - Linux:   $XDG_CONFIG_HOME/StreamerCalyx (defaults to ~/.config/StreamerCalyx)
      - macOS:   ~/Library/Application Support/StreamerCalyx
    """
    if is_windows():
        base_root = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif is_macos():
        base_root = os.path.expanduser("~/Library/Application Support")
    else:
        base_root = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")

    target_dir = os.path.join(base_root, app_name)
    if migrate_legacy and app_name == "StreamerCalyx":
        legacy_dir = os.path.join(base_root, "ThaWizanator_Overlay")
        if not os.path.exists(target_dir) and os.path.exists(legacy_dir):
            try:
                shutil.copytree(legacy_dir, target_dir)
            except Exception:
                pass

    try:
        os.makedirs(target_dir, exist_ok=True)
    except Exception:
        pass
    return target_dir


def get_app_data_display_path(app_name: str = "StreamerCalyx") -> str:
    """Human-readable label for UI tooltips and diagnostics."""
    if is_windows():
        return f"%APPDATA%\\{app_name}"
    if is_macos():
        return f"~/Library/Application Support/{app_name}"
    return f"~/.config/{app_name}"


def subprocess_no_window_kwargs() -> dict[str, Any]:
    """Returns platform-safe Popen kwargs to suppress console windows on Windows."""
    if is_windows():
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def open_path_in_os(path: str) -> bool:
    """Opens a file or folder with the OS default handler (Explorer/xdg-open)."""
    if not path:
        return False
    norm = os.path.normpath(path)
    try:
        if is_windows():
            os.startfile(norm)  # type: ignore[attr-defined]
            return True
        if is_macos():
            subprocess.Popen(["open", norm], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        for opener in ("xdg-open", "gio"):
            exe = shutil.which(opener)
            if exe:
                cmd = [exe, "open", norm] if opener == "gio" else [exe, norm]
                subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
    except Exception:
        pass
    return False


def reveal_file_in_file_manager(filepath: str) -> bool:
    """Opens the OS file manager with the target file selected when supported."""
    if not filepath:
        return False
    norm = os.path.normpath(os.path.abspath(filepath))
    try:
        if is_windows():
            subprocess.Popen(["explorer", "/select,", norm])
            return True
        if is_macos():
            subprocess.Popen(["open", "-R", norm], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True

        # Linux (Fedora GNOME Files / KDE Dolphin / XFCE / Freedesktop FileManager1)
        gdbus = shutil.which("gdbus")
        if gdbus:
            uri = "file://" + norm
            res = subprocess.run(
                [
                    gdbus,
                    "call",
                    "--session",
                    "--dest",
                    "org.freedesktop.FileManager1",
                    "--object-path",
                    "/org/freedesktop/FileManager1",
                    "--method",
                    "org.freedesktop.FileManager1.ShowItems",
                    f"['{uri}']",
                    "",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.5,
            )
            if res.returncode == 0:
                return True

        for fm, flag in (("nautilus", "--select"), ("dolphin", "--select"), ("nemo", "")):
            exe = shutil.which(fm)
            if exe:
                cmd = [exe, flag, norm] if flag else [exe, norm]
                subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return True
    except Exception:
        pass
    return open_path_in_os(os.path.dirname(norm))


def is_pid_running(pid: int) -> bool:
    """Cross-platform check whether a process ID is actively running (not a zombie)."""
    if pid <= 0:
        return False
    if is_windows():
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
            SYNCHRONIZE = 0x00100000
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = kernel32.OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not handle:
                return False
            exit_code = ctypes.c_ulong()
            is_running = False
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                STILL_ACTIVE = 259
                is_running = exit_code.value == STILL_ACTIVE
            kernel32.CloseHandle(handle)
            return is_running
        except Exception:
            return False

    # POSIX / Linux
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except Exception:
        return False

    # Exclude zombie ('Z') processes on Linux /proc
    stat_path = f"/proc/{int(pid)}/stat"
    if os.path.exists(stat_path):
        try:
            with open(stat_path, "r", encoding="utf-8", errors="replace") as f:
                stat_txt = f.read()
            rparen = stat_txt.rfind(")")
            if rparen != -1:
                state_char = stat_txt[rparen + 2 : rparen + 3]
                if state_char == "Z":
                    return False
        except Exception:
            pass
    return True


def get_active_window_title() -> str:
    """Returns the foreground window title across Windows and Linux (X11/Wayland)."""
    if is_windows():
        try:
            import ctypes

            user32 = ctypes.windll.user32  # type: ignore[attr-defined]
            hwnd = user32.GetForegroundWindow()
            if not hwnd:
                return "Desktop"
            length = user32.GetWindowTextLengthW(hwnd)
            if length <= 0:
                return "Desktop"
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value.strip()
            return title if title else "Desktop"
        except Exception:
            return "Desktop"

    if is_linux():
        try:
            xdotool = shutil.which("xdotool")
            if xdotool and os.environ.get("DISPLAY"):
                res = subprocess.run(
                    [xdotool, "getactivewindow", "getwindowname"],
                    capture_output=True,
                    text=True,
                    timeout=0.4,
                )
                if res.returncode == 0 and res.stdout.strip():
                    return res.stdout.strip()
        except Exception:
            pass
    return "Desktop"


def _linux_autostart_desktop_path(app_name: str = "StreamerCalyx") -> str:
    xdg_cfg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    autostart_dir = os.path.join(xdg_cfg, "autostart")
    slug = app_name.lower().replace(" ", "")
    return os.path.join(autostart_dir, f"{slug}.desktop")


def set_autostart(enable: bool, app_name: str = "StreamerCalyx", script_path: str | None = None) -> bool:
    """Enables or disables OS login autostart (Registry on Windows, XDG .desktop on Linux)."""
    if is_windows():
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE,
            )
            try:
                winreg.DeleteValue(key, "HotKeyOverlayAlert")
            except FileNotFoundError:
                pass

            if enable:
                if getattr(sys, "frozen", False):
                    exe_cmd = f'"{sys.executable}"'
                else:
                    target = os.path.abspath(script_path or sys.argv[0])
                    exe_cmd = f'"{sys.executable}" "{target}"'
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, exe_cmd)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
            winreg.CloseKey(key)
            return True
        except Exception:
            return False

    if is_linux():
        desktop_path = _linux_autostart_desktop_path(app_name)
        try:
            if enable:
                os.makedirs(os.path.dirname(desktop_path), exist_ok=True)
                if getattr(sys, "frozen", False):
                    exec_cmd = f'"{sys.executable}"'
                    icon_dir = os.path.dirname(sys.executable)
                else:
                    target = os.path.abspath(script_path or sys.argv[0])
                    exec_cmd = f'"{sys.executable}" "{target}"'
                    icon_dir = os.path.dirname(target)
                icon_png = os.path.join(icon_dir, "icon.png")
                icon_val = icon_png if os.path.exists(icon_png) else "streamercalyx"
                content = (
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    "Name=Streamer Calyx\n"
                    "Comment=Broadcast companion, hotkeys, and Stream Director\n"
                    f"Exec={exec_cmd}\n"
                    f"Icon={icon_val}\n"
                    "Terminal=false\n"
                    "Categories=AudioVideo;Video;Utility;\n"
                    "X-GNOME-Autostart-enabled=true\n"
                )
                with open(desktop_path, "w", encoding="utf-8") as f:
                    f.write(content)
            else:
                if os.path.exists(desktop_path):
                    os.remove(desktop_path)
            return True
        except Exception:
            return False

    return False


def is_autostart_enabled(app_name: str = "StreamerCalyx") -> bool:
    if is_windows():
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_QUERY_VALUE,
            )
            try:
                val, _ = winreg.QueryValueEx(key, app_name)
            except FileNotFoundError:
                val, _ = winreg.QueryValueEx(key, "HotKeyOverlayAlert")
            winreg.CloseKey(key)
            return bool(val)
        except Exception:
            return False

    if is_linux():
        return os.path.exists(_linux_autostart_desktop_path(app_name))

    return False


def find_chromium_browser() -> str | None:
    """Locates Chrome, Chromium, Brave, or Edge across Windows and Linux Fedora."""
    if is_windows():
        try:
            import winreg

            for app in ("chrome.exe", "msedge.exe", "brave.exe"):
                try:
                    with winreg.OpenKey(
                        winreg.HKEY_LOCAL_MACHINE,
                        rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{app}",
                    ) as k:
                        val, _ = winreg.QueryValueEx(k, "")
                        if val and os.path.exists(val):
                            return val
                except Exception:
                    pass
        except Exception:
            pass
        win_candidates = [
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        ]
        for c in win_candidates:
            if c and os.path.exists(c):
                return c
        return None

    # Linux (Fedora RPMs & Flatpaks)
    for binary in (
        "google-chrome",
        "google-chrome-stable",
        "chromium",
        "chromium-browser",
        "brave-browser",
        "microsoft-edge",
        "microsoft-edge-stable",
    ):
        found = shutil.which(binary)
        if found:
            return found

    flatpak_candidates = [
        "/var/lib/flatpak/exports/bin/com.google.Chrome",
        "/var/lib/flatpak/exports/bin/org.chromium.Chromium",
        "/var/lib/flatpak/exports/bin/com.brave.Browser",
        os.path.expanduser("~/.local/share/flatpak/exports/bin/com.google.Chrome"),
        os.path.expanduser("~/.local/share/flatpak/exports/bin/org.chromium.Chromium"),
        os.path.expanduser("~/.local/share/flatpak/exports/bin/com.brave.Browser"),
    ]
    for fp in flatpak_candidates:
        if os.path.exists(fp):
            return fp
    return None


def detect_linux_theme() -> str:
    """Detects dark/light desktop theme on Fedora GNOME/KDE via gsettings or kdeglobals."""
    if not is_linux():
        return "dark"
    try:
        gsettings = shutil.which("gsettings")
        if gsettings:
            res = subprocess.run(
                [gsettings, "get", "org.gnome.desktop.interface", "color-scheme"],
                capture_output=True,
                text=True,
                timeout=0.5,
            )
            out = (res.stdout or "").strip().lower()
            if "prefer-light" in out or "'default'" in out:
                if "prefer-dark" not in out:
                    return "light" if "prefer-light" in out else "dark"
            if "prefer-dark" in out:
                return "dark"
    except Exception:
        pass
    try:
        kde_cfg = os.path.expanduser("~/.config/kdeglobals")
        if os.path.exists(kde_cfg):
            with open(kde_cfg, "r", encoding="utf-8", errors="replace") as f:
                txt = f.read().lower()
            if "breezedark" in txt or "dark" in txt:
                return "dark"
            if "breezelight" in txt:
                return "light"
    except Exception:
        pass
    return "dark"
