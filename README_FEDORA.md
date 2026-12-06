# Streamer Calyx — Cross-Platform (Windows + Fedora Linux)

This repository contains the cross-platform port of **Streamer Calyx** targeting **Fedora Linux** (GNOME / KDE Plasma, X11 & Wayland) alongside **Windows 10/11**.

## Key Cross-Platform Changes
- **`platform_utils.py`**: Unified OS abstraction for configuration directories (`~/.config/StreamerCalyx` via `$XDG_CONFIG_HOME` on Linux vs `%APPDATA%\StreamerCalyx` on Windows), file manager opening (`xdg-open`, `gdbus` `FileManager1`, `nautilus`, `dolphin`), XDG autostart (`~/.config/autostart/streamercalyx.desktop`), POSIX PID/zombie & `fcntl.flock` single-instance locking, Chromium browser discovery (RPM + Flatpak), and GNOME/KDE theme detection.
- **`input_manager.py`**:
  - **Global Hotkeys**: Native Win32 `RegisterHotKey` on Windows; native X11 `XGrabKey` (`libX11.so.6`, no root required) on Linux X11/XWayland.
  - **Gamepads**: Native XInput on Windows; Linux kernel Joystick API (`/dev/input/js0..3`) on Fedora without external dependencies.
- **`main.py`**: Guards `QT_QPA_PLATFORM=windows:dpiawareness=-1` strictly to `win32` so PyQt6 initializes natively on Fedora Wayland and XCB.
- **`streamlabs_client.py`**: Falls back cleanly to local WebSocket (`127.0.0.1:59650`) on Linux where Windows named pipes (`\\.\pipe\slobs`) do not exist.
- **`requirements.txt` & `main.spec`**: Conditional `pywin32` (`sys_platform == "win32"`) and cross-platform PyInstaller spec (`icon.png` on Linux, `icon.ico` + `version_info.txt` on Windows).

## Quick Start on Fedora Linux
```bash
chmod +x install_fedora.sh start_calyx.sh
./install_fedora.sh
./start_calyx.sh
```

## Notes for Fedora Wayland Users
- **Global Hotkeys**: On Fedora X11 (`Xorg`) sessions, `XGrabKey` captures global shortcuts across all windows automatically. On pure Wayland sessions where the compositor restricts global key grabs, launch with `QT_QPA_PLATFORM=xcb ./start_calyx.sh` (XWayland) or bind via your desktop shortcut settings if needed.
- **Audio / Auto-Clip & Soundboard**: Fedora uses **PipeWire** (`pipewire-alsa` / `pulseaudio-libs`), which PyQt6 `QAudioSource` / `QMediaDevices` reads directly.

## Building a Standalone Linux Bundle on Fedora
```bash
source .venv/bin/activate
python3 build_linux.py
```
Outputs `dist/StreamerCalyx_app/` and `dist/StreamerCalyx-Linux-<arch>.tar.gz`.
