# 🌿 Streamer Calyx — Linux Edition

[![Branch: linux](https://img.shields.io/badge/branch-linux-10b981.svg)](https://github.com/thawizanator/streamer-calyx/tree/linux)
[![Version](https://img.shields.io/badge/version-v4.0.0--beta.2-9146ff.svg)](https://github.com/thawizanator/streamer-calyx/tree/linux)
[![Platform](https://img.shields.io/badge/platform-Linux%20(Fedora%20%7C%20X11%20%26%20Wayland)-3b82f6.svg)](README_FEDORA.md)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Streamer Calyx** is a cross-platform PyQt6 backstage broadcast command center and creator multitool suite for live streamers, offline content creators, and remote stream directors.

In botany, the *calyx* is the protective outer whorl of sepals that encloses and supports a developing flower. In the same spirit, **Streamer Calyx** unifies your broadcast utilities—monitor border alerts, PipeWire-backed Soundboard & LAN Bridge, 20 Hz vocal-prosody Auto-Clip & Clip Vault, Chronos timers, Trivia/Text cycler, Stream Director & encrypted WebRTC P2P co-host dock, Twitch/YouTube/Kick gateway, and modular `.calyxplugin` add-ons—into one lightweight application.

> **Branch Scope (`linux`):** This `linux` branch adapts Streamer Calyx (`v4.0.0-beta.2`) for **Fedora Linux** (GNOME / KDE Plasma, X11 & Wayland) while keeping Windows 10/11 compatibility intact via `platform_utils.py`.

---

## Table of Contents

- [1. Getting the Code (Clone or Copy)](#1-getting-the-code-clone-or-copy)
- [2. Prerequisites & Dependencies](#2-prerequisites--dependencies)
- [3. Quick Start: Install & Run from Source](#3-quick-start-install--run-from-source)
- [4. Wayland vs. X11 (XWayland) Display Notes](#4-wayland-vs-x11-xwayland-display-notes)
- [5. Compiling Standalone Linux Binaries](#5-compiling-standalone-linux-binaries)
- [6. Running Automated Tests](#6-running-automated-tests)
- [7. Feature Suite & Linux Compatibility](#7-feature-suite--linux-compatibility)
- [8. Bundled Core Plugins (`.calyxplugin`)](#8-bundled-core-plugins-calyxplugin)
- [9. Linux Configuration, Data Paths & Ports](#9-linux-configuration-data-paths--ports)
- [10. Companion Docs & Troubleshooting](#10-companion-docs--troubleshooting)
- [11. Author, Support & License](#11-author-support--license)

---

## 1. Getting the Code (Clone or Copy)

### Option A: Git Clone Only the `linux` Branch (Recommended)
```bash
git clone -b linux --single-branch https://github.com/thawizanator/streamer-calyx.git streamer-calyx-linux
cd streamer-calyx-linux
```

### Option B: Full Repository Clone + Branch Checkout
```bash
git clone https://github.com/thawizanator/streamer-calyx.git
cd streamer-calyx
git checkout linux
```

### Option C: Download or Copy a Source Archive (No Git Required)
Download the `linux` branch ZIP directly from GitHub:
```bash
curl -L -o streamer-calyx-linux.zip https://github.com/thawizanator/streamer-calyx/archive/refs/heads/linux.zip
unzip streamer-calyx-linux.zip
cd streamer-calyx-linux
```
*(If extracting a pre-packaged tester archive such as `StreamerCalyx-Fedora-Test.zip`, `unzip` it and `cd` into the extracted directory.)*

### Copying Manually Between Machines
If copying a local working folder to another Linux machine, **exclude** local caches, build outputs, and personal runtime config files (matching `.gitignore`):
- `__pycache__/`, `*.pyc`, `.venv/`, `venv/`, `build/`, `dist/`, `build_meta.json`
- `config.json`, `director_permissions.json`, `soundboard_config.json`, `app.lock`, `*.lock`

> **Note on Windows Packaging Files:** You may see Windows-specific files in the repository (`build_release.py`, `installer/`, `icon.ico`, `version_info.txt`, `test_installer_and_avast_qa.py`). They are retained for cross-platform branch parity and are ignored by Linux setup and build scripts.

---

## 2. Prerequisites & Dependencies

### System Packages (Fedora Linux)
`install_fedora.sh` automatically installs the required Fedora RPM dependencies via `dnf`:
- **Python & Native Build Toolchain:** `python3`, `python3-pip`, `python3-devel`, `gcc`, `pkgconf-pkg-config`, `ffmpeg-free-devel`, `openssl-devel`, `libffi-devel` *(ensures `aiortc` / `av` / `pylibsrtp` can compile cleanly if prebuilt wheels are unavailable for your Python release)*
- **Qt6 Multimedia & PipeWire Audio:** `qt6-qtmultimedia`, `pipewire-alsa`, `pulseaudio-libs`
- **X11 / XCB & Desktop Integration:** `libxcb`, `xcb-util-cursor`, `libxkbcommon-x11`, `libX11`, `xdg-utils`, `xdotool`

> **Using another Linux distribution?** Install the equivalent packages for Python `3.10+` (`venv` + `pip` + dev headers), C compiler + FFmpeg/OpenSSL/libffi dev headers (for `aiortc`), Qt6 Multimedia + XCB/X11 client libraries (`libX11.so.6`), PipeWire/PulseAudio ALSA/Pulse compatibility libraries, `xdg-utils`, and `xdotool`, then follow the manual setup steps below.

### Python Packages (`requirements.txt`)
| Package | Constraint | Purpose |
|---|---|---|
| `PyQt6` | `>=6.6.0` | Desktop GUI, Multimedia (`QAudioSource`/`QMediaPlayer`), `QWebSockets` |
| `numpy` | `>=1.26.0` | Vectorized 20 Hz acoustic prosody FFT & Auto-Clip DSP |
| `aiortc` | `>=1.8.0` | Encrypted WebRTC DataChannel P2P for Stream Director |
| `python-socketio[client]` | `>=5.11.0` | Live Socket.IO transport for StreamElements & Streamlabs plugins |
| `websocket-client` | `>=1.7.0` | WebSocket transport backing `python-socketio` |
| `pyinstaller` | `>=6.5.0` | Standalone Linux ELF binary packaging (`build_linux.py`) |
| `pywin32` | `>=306; sys_platform == "win32"` | Skipped automatically on Linux |

---

## 3. Quick Start: Install & Run from Source

### Fedora Automated Setup (Recommended)
1. Make the setup and launch scripts executable and run the installer:
   ```bash
   chmod +x install_fedora.sh start_calyx.sh
   ./install_fedora.sh
   ```
   `install_fedora.sh` performs four steps:
   1. Installs Fedora system packages via `sudo dnf install -y ...`.
   2. Creates an isolated virtual environment at `.venv/`.
   3. Upgrades `pip` and installs `requirements.txt`.
   4. Installs `icon.png` (`~/.local/share/icons/hicolor/256x256/apps/streamercalyx.png`) and registers a desktop launcher at `~/.local/share/applications/streamercalyx.desktop`.

2. Launch Streamer Calyx:
   ```bash
   ./start_calyx.sh
   ```
   Or launch **Streamer Calyx** from your Fedora application menu.

### Manual Virtual Environment Setup (Without `install_fedora.sh`)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python3 main.py
```

### Useful Launch Options
```bash
./start_calyx.sh --settings          # Open the Settings Hub immediately on launch (after setup wizard)
./start_calyx.sh --hotkeys           # Open directly to Hotkeys & Peripherals (after setup wizard)
QT_QPA_PLATFORM=xcb ./start_calyx.sh # Force XWayland/X11 backend (recommended for global hotkeys on Wayland)
```

On first run, the interactive **Role-Branching Setup Wizard** (`setup_wizard.py`) walks you through selecting a role profile (**Live Streamer**, **Content Creator**, **Director / Producer / Mod**, or **Hybrid**), configuring monitors/audio, and installing starter plugins. You can re-run the wizard anytime from **System & Settings**.

---

## 4. Wayland vs. X11 (XWayland) Display Notes

Fedora Workstation (GNOME) and KDE Plasma default to **Wayland**, which restricts cross-window keyboard grabs and client-controlled absolute window positioning.

| Capability | X11 (`Xorg`) / XWayland (`QT_QPA_PLATFORM=xcb`) | Native Wayland | Notes |
|---|---|---|---|
| **Main Hub UI & Theme Sync** | Full support | Full support | `platform_utils.detect_linux_theme()` reads GNOME `gsettings` and KDE `kdeglobals` |
| **Global Keyboard Hotkeys** | Full support (`XGrabKey` via `libX11.so.6`) | Restricted by compositor | Run `QT_QPA_PLATFORM=xcb ./start_calyx.sh` if global shortcuts do not trigger while games/OBS are focused |
| **Monitor Highlight Border** | Edge-to-edge placement + click-through | Compositor may block absolute screen placement | `WindowTransparentForInput` + `WA_TranslucentBackground` in `main.py` |
| **Active Window Title (`MomentsLogger`)** | Full support via `xdotool` | Falls back to `"Desktop"` | Requires `DISPLAY` and `xdotool` for X11/XWayland window titles |
| **Gamepad Chords (`/dev/input/js0..3`)** | Full support | Full support | Uses Linux kernel Joystick API directly; independent of X11/Wayland |
| **Global Mouse Buttons (`Mouse 3/4/5`)** | Not supported on Linux | Not supported on Linux | Mouse polling uses Win32 `GetAsyncKeyState`; bind keyboard or gamepad chords on Linux |

---

## 5. Compiling Standalone Linux Binaries

You can compile Streamer Calyx into a standalone PyInstaller **onedir** ELF bundle and distributable `.tar.gz` archive using `build_linux.py` and `main.spec`.

### Build the Onedir Bundle & `.tar.gz` Archive
1. Ensure dependencies (including `pyinstaller>=6.5.0`) are installed in `.venv`:
   ```bash
   source .venv/bin/activate
   ```
2. Run the Linux release builder:
   ```bash
   python3 build_linux.py
   ```
3. Outputs are written to `dist/`:
   - `dist/StreamerCalyx_app/` — Unpacked onedir ELF directory (`StreamerCalyx`, `icon.png`, `streamercalyx.desktop`, and `_internal/` containing `plugins/`, `context_help.json`, `config.example.json`, and `aiortc` data)
   - `dist/StreamerCalyx-Linux-<arch>.tar.gz` — Compressed tarball (e.g., `StreamerCalyx-Linux-x86_64.tar.gz`) containing a top-level `StreamerCalyx/` directory

### Run or Distribute the Compiled Build
```bash
tar -xzf dist/StreamerCalyx-Linux-$(uname -m).tar.gz
cd StreamerCalyx
./StreamerCalyx
```

### Optional: Onefile Portable Binary
`main.spec` also defines an optional single-file build target gated by `CALYX_BUILD_PORTABLE=1`:
```bash
source .venv/bin/activate
CALYX_BUILD_PORTABLE=1 python3 -m PyInstaller --noconfirm main.spec
```
This outputs `dist/StreamerCalyx_Portable` (note that `build_linux.py` packages the onedir `StreamerCalyx_app` target, not `StreamerCalyx_Portable`).

### Important Build & Packaging Caveats
- **Installing the Compiled `.desktop` File:** `build_linux.py` copies `packaging/linux/streamercalyx.desktop` into `dist/StreamerCalyx_app/streamercalyx.desktop` with `Exec=./StreamerCalyx` and `Icon=streamercalyx`. If you copy that `.desktop` file into `~/.local/share/applications/`, update `Exec=` and `Icon=` to absolute paths (e.g. `Exec=/opt/StreamerCalyx/StreamerCalyx` and `Icon=/opt/StreamerCalyx/icon.png`).
- **`python-socketio` in Frozen Builds:** `main.spec` does not currently list `socketio`, `engineio`, or `websocket` in `hidden_imports`. Those packages are imported dynamically by the `calyx.streamelements` and `calyx.streamlabs` plugins for live Socket.IO alerts. Running from source (`./start_calyx.sh`) works out of the box; if you need live Socket.IO inside a compiled binary, add `'socketio'`, `'engineio'`, and `'websocket'` to `hidden_imports` in `main.spec` before running `python3 build_linux.py`.
- **Commit Metadata in ZIP Builds:** `build_linux.py` runs `git rev-parse --short HEAD` into `build_meta.json`. When compiling from a downloaded ZIP without `.git/`, it stamps `"fedora"` as the build commit hash.

---

## 6. Running Automated Tests

Run the automated test suites inside `.venv` with offscreen Qt rendering:

```bash
source .venv/bin/activate

# Cross-platform & Fedora Linux unit + static portability suite (11 tests)
QT_QPA_PLATFORM=offscreen python3 -m unittest test_crossplatform_fedora.py -v

# Core v4.0.0-beta.2 UI, Setup Wizard, Role Profiles & Director suite
QT_QPA_PLATFORM=offscreen python3 -m unittest test_v4_beta2.py -v

# Phase 13 (Multi-Platform Gateway) & Phase 14 (Plugin Engine / Service Bus)
QT_QPA_PLATFORM=offscreen python3 test_phase13.py
QT_QPA_PLATFORM=offscreen python3 test_phase14.py
```

> **Note:** `test_installer_and_avast_qa.py` validates Windows NSIS installers and Authenticode EV signatures and is **Windows-only**.

---

## 7. Feature Suite & Linux Compatibility

Streamer Calyx organizes its modules into a collapsible left-sidebar hub (`SettingsWindow`) tailored by your active **Role Profile** (`streamer`, `content_creator`, `director`, or `hybrid`):

1. **Stream Launchpad & De-Orbit (`stream_launch_tab.py`, `deorbit_engine.py`, `discord_webhook.py`)**
   - Pre-flight readiness checklist, 1-click "GO FOR LAUNCH" broadcast ignition, IFTTT automation rules, Discord Going-Live webhook announcements, and an automated **De-Orbit** outro shutdown sequence with a safety abort button.
2. **Monitor Highlight Border (`main.py` — `RedBorderOverlay`)**
   - Click-through edge-to-edge monitor frame with customizable RGB color, thickness, opacity, and animation speeds (*Snail*, *Turtle*, *Squirrel*, *Cheetah*, *Lightning*, *Always On*), plus temporary flash alerts for markers and moments.
3. **Audio Routing, Soundboard & Auto-Clip DSP (`audio_tab.py`, `soundboard_engine.py`, `auto_clip_engine.py`, `clip_vault.py`, `audio_diagnostics.py`)**
   - Native PipeWire / PulseAudio device selection via `PyQt6.QtMultimedia` (`QMediaDevices` / `QAudioSource` / `QMediaPlayer`).
   - Polyphonic Soundboard with 5 synthesized starter `.wav` cues, anti-spam troll guard (`SoundboardSpamGuard`), and **Soundboard LAN Bridge** (`ws://<host>:59651`).
   - Vectorized 20 Hz vocal-prosody Auto-Clip engine (sub-70 Hz desk-thump rejection, VAD, pitch inflection, 4–6 Hz laugh cadence, 8 reaction zones, 10s rolling baseline), Replay Buffer watcher (`ClipVaultManager`), and exports to YouTube chapters, SMPTE EDL, and CSV.
   - *(Minor note: `AudioTab._play_test_chime()` uses a `winsound` fallback that is silent on Linux; Soundboard playback and Setup Wizard chimes work cross-platform via `SoundboardEngine`.)*
4. **Stream Director & Encrypted WebRTC P2P (`director_tab.py`, `director_panel.py`, `director_security.py`, `streamlabs_client.py`, `webrtc_p2p.py`, `lan_video_bridge.py`)**
   - Remote co-host / producer dock over encrypted `aiortc` DTLS-SRTP DataChannels (STUN + HTTPS `ntfy` relays; zero router port forwarding) protected by salted SHA-256 `DIR-XXXX-XXXX` passkeys and `BouncerValidator` per-scene/per-fader permissions.
   - Configurable 1–15 FPS LAN JPEG preview feed (`LANVideoServer` on port `59652`) and Chromium/Chrome/Brave/Edge `--app` stream monitor launcher (`find_chromium_browser()` supports Fedora RPMs and Flatpaks).
   - **Broadcast Software Integration Caveats on Linux:**
     - `StreamlabsClient` targets **Streamlabs Desktop (SLOBS) JSON-RPC 2.0** on port `59650` (`ws://<host>:59650/api/websocket`). When using SLOBS on Linux or across a LAN, choose **Remote WebSocket** mode (`127.0.0.1:59650` or your Windows host LAN IP + API token)—selecting `local` mode on Linux currently hits a known pipe-check fallback bug in `_call_rpc()` / `_check_watchdog()`.
     - Direct **OBS Studio `obs-websocket` v5 (`:4455`)** control is not implemented in the Python backend; OBS Studio integrates via file outputs (`obs_timer.txt`, `obs_text_cycler.txt`), Replay Buffer folder watching, and HTML Browser Source exports from plugins.
     - Per-scene hotkey buttons inside `DirectorPanelWindow` currently synthesize keystrokes via Win32 `keybd_event` and are no-ops on Linux (SLOBS scene switches, source toggles, audio mutes, and faders work over WebSocket/WebRTC).
5. **Chronos Timers & Rotating Text / Trivia Cycler (`chronos_engine.py`, `cycler_engine.py`)**
   - Count-down, count-up, date milestone timers (`obs_timer.txt`) and sequential/shuffle/Trivia Q&A line rotators (`obs_text_cycler.txt`) ready for OBS **Text (FreeType 2)** `Read from file` sources.
6. **Multi-Platform Gateway & Twitch Macros (`platform_gateway.py`, `twitch_worker.py`, `twitch_eventsub.py`)**
   - Twitch OAuth (`localhost:17563`) + EventSub WebSocket, YouTube Live PKCE (`127.0.0.1:17564`), and Kick PKCE / webhook bridge (`127.0.0.1:17565`) for concurrent stream markers, chat announcements, shoutouts, and metadata updates.
7. **Unified Hotkeys & Linux Gamepad Center (`input_manager.py`, `hotkey_tab.py`)**
   - Two-way central binding broker supporting X11 `XGrabKey` keyboard shortcuts and native Linux `/dev/input/js0`..`/dev/input/js3` gamepad button/trigger/D-Pad chords with configurable hold delays.
8. **Offline Moments Logger, Diagnostics & Auto-Updater (`moments_logger.py`, `debug_logger.py`, `diagnostics.py`, `bug_report_dialog.py`, `updater.py`)**
   - Timestamped session bookmarks (`moments_logs/`), 7-day rolling daily debug logs, crash tracebacks, one-click sanitized `bug_report_bundle.txt` + `telemetry_report.json` export, and GitHub Release checks.
   - *(Note on Updates: `updater.py` selects `.appimage` / `.rpm` / `.tar.gz` / `.deb` assets on Linux, though `main.py` / `settings_ui.py` currently pass a `.exe` temporary filename when auto-downloading; updating via `git pull` on the `linux` branch is recommended when running from source.)*

---

## 8. Bundled Core Plugins (`.calyxplugin`)

All 7 official Linux-ported `.calyxplugin` archives are bundled under `plugins/` with embedded `MANIFEST.sha256` integrity verification (`plugin_engine.py` automatically falls back to these local archives if GitHub is unreachable):

| Plugin ID | Name | Version | Category | Key Features |
|---|---|---|---|---|
| `calyx.ending_credits` | Ending Credits | `1.0.0` | `OVERLAY & DISPLAY` | Rolling credits scroller + OBS Browser Source HTML export (`end_credits.html`) |
| `calyx.teleprompter` | Backstage Teleprompter | `1.1.0` | `STREAM TOOLS` | Smooth-scrolling script viewer, mirror mode, Linux fonts & HTML export (`teleprompter.html`) |
| `calyx.backstage_chat` | Encrypted Peer Chat | `1.0.0` | `PLUGINS` | End-to-end encrypted backstage chat with connected remote directors |
| `calyx.streamelements` | StreamElements | `1.0.1` | `STREAM TOOLS` | Loyalty Points Service Bus provider, real-time Socket.IO alerts, activity feed & bot chat |
| `calyx.streamlabs` | Streamlabs | `1.0.0` | `STREAM TOOLS` | Loyalty Points Service Bus provider, Socket API alerts & custom alerts |
| `calyx.multichat` | Unified Multi-Stream Chat | `1.0.4` | `PLUGINS` | Combined Twitch/YouTube/Kick chat window & OBS overlay with spam/emote filters |
| `calyx.higher_lower` | Higher or Lower Card Game | `1.1.0` | `PLUGINS` | Viewer vs. viewer/bot card game overlay with StreamElements/Streamlabs points wagering |

> **Catalog URL Note:** `plugins/catalog.json` points to `develop/plugins/*.calyxplugin` and `plugin_engine.py` defaults `CORE_PLUGIN_BASE_URL` to `main/plugins`, falling back locally to `plugins/<id>.calyxplugin` in this branch when offline or when a remote archive is unavailable.

---

## 9. Linux Configuration, Data Paths & Ports

### User Data & Config Directory
Resolved via `platform_utils.get_app_data_dir("StreamerCalyx")` -> **`$XDG_CONFIG_HOME/StreamerCalyx/`** (defaults to **`~/.config/StreamerCalyx/`**):

```text
~/.config/StreamerCalyx/
├── config.json                     # Main app settings, hotkeys, role profile, gateway & engine configs
├── soundboard_config.json          # Soundboard slot definitions & audio paths
├── sounds/                         # Auto-generated starter .wav audio cues
├── director_permissions.json       # Co-host permissions matrix & allowed scenes/audio
├── app.lock                        # POSIX fcntl.flock + PID single-instance lock
├── debug.txt                       # Mirror debug log file (beta builds enable debug logging)
├── crash_log.txt                   # Unhandled exception & faulthandler crash tracebacks
├── logs/
│   └── debug_YYYYMMDD.txt          # Daily rolling debug logs (7-day retention)
├── obs_timer.txt                   # Chronos timer live text output for OBS/SLOBS
├── obs_text_cycler.txt             # Rotating text / Trivia Q&A output for OBS/SLOBS
├── moments_logs/
│   └── moments_YYYY-MM-DD_HH-MM-SS.{txt,json}
├── clip_logs/
│   └── stream_clips_YYYY-MM-DD_HH-MM-SS*.{txt,json}
├── reaction_history.json           # Historical Auto-Clip vocal reaction events
├── youtube_markers.json            # Local YouTube Live marker log
├── bug_report_bundle.txt           # Sanitized diagnostic bundle for GitHub issues
├── telemetry_report.json           # Structured v4.0 telemetry snapshot
└── plugins/
    ├── plugin_state.json           # Enabled/disabled state per plugin ID
    └── <plugin_id>/                # Extracted plugin files + per-plugin config.json
```

### Desktop Integration Paths
- **Application Launcher (`install_fedora.sh`):** `~/.local/share/applications/streamercalyx.desktop`
- **Application Icon (`install_fedora.sh`):** `~/.local/share/icons/hicolor/256x256/apps/streamercalyx.png`
- **Login Autostart (`Start with System` toggle):** `$XDG_CONFIG_HOME/autostart/streamercalyx.desktop` (`~/.config/autostart/streamercalyx.desktop`)

### Local & LAN Network Ports
| Port | Protocol / Bind | Purpose | Module |
|---|---|---|---|
| `17563` | HTTP (`0.0.0.0`, redirect URI `http://localhost:17563`) | Twitch OAuth 2.0 redirect listener | `settings_ui.py` |
| `17564` | HTTP Loopback (`127.0.0.1`) | YouTube / Google OAuth 2.0 PKCE listener | `platform_gateway.py` |
| `17565` | HTTP Loopback (`127.0.0.1`) | Kick OAuth 2.0 PKCE listener | `platform_gateway.py` |
| `59650` | WebSocket (`ws://<host>:59650/api/websocket`) | Streamlabs Desktop JSON-RPC 2.0 bridge | `streamlabs_client.py` |
| `59651` | WebSocket (`AnyIPv4`, `ws://`) | Soundboard LAN Bridge (`remote_port + 1`) | `soundboard_lan_bridge.py` |
| `59652` | WebSocket (`AnyIPv4`, `ws://`) | LAN low-latency JPEG video preview bridge | `lan_video_bridge.py` |

*(Remote WAN Stream Director uses `aiortc` WebRTC over Google STUN servers and `ntfy` HTTPS signaling relays—no router port forwarding required.)*

---

## 10. Companion Docs & Troubleshooting

### Documentation Index
- **[README_FEDORA.md](README_FEDORA.md)** — Condensed Fedora Linux quick-reference and build summary
- **[FEDORA_TESTER_CHECKLIST.md](FEDORA_TESTER_CHECKLIST.md)** — Manual QA verification checklist and feature tips for Fedora testers *(note: actual log paths are `debug.txt` / `logs/debug_YYYYMMDD.txt` and `crash_log.txt`, and 7 core plugins are bundled)*
- **[ROADMAP.md](ROADMAP.md)** — Phase 1–15 feature history and v5.0 backlog
- **[docs/DEVELOPER_KIT.md](docs/DEVELOPER_KIT.md)** — `.calyxplugin` SDK, `CalyxAPI`, permissions, and 3-tier Service Bus guide *(authored at `v4.0.0-beta.1`)*
- **[docs/API_DOCS.md](docs/API_DOCS.md)** — Internal module & protocol reference *(authored at `v4.0.0-beta.1`)*
- **[docs/API_GUIDE_B.md](docs/API_GUIDE_B.md)** — Companion Support Bot FastAPI bridge reference
- **[docs/adr/README.md](docs/adr/README.md)** — Architecture Decision Records index *(stored under `docs/adr/`)*

### Common Linux Troubleshooting
- **Global hotkeys do not trigger outside the app:** You are likely on a native Wayland session. Launch with `QT_QPA_PLATFORM=xcb ./start_calyx.sh`.
- **`pip install -r requirements.txt` fails building `aiortc` / `av` / `pylibsrtp`:** Confirm native headers are installed (`python3-devel`, `gcc`, `ffmpeg-free-devel`, `pkgconf-pkg-config`, `openssl-devel`, `libffi-devel` on Fedora) and check your `python3 --version`.
- **No audio devices or Soundboard silence:** Verify `qt6-qtmultimedia`, `pipewire-alsa`, and `pulseaudio-libs` are installed, then run **Audio & Routing -> Audio Input Diagnostics**.
- **"Application is already running" after a crash:** Remove stale `~/.config/StreamerCalyx/app.lock` if no `main.py` / `StreamerCalyx` process is running.
- **Sharing logs in a bug report:** Check `~/.config/StreamerCalyx/debug.txt`, `~/.config/StreamerCalyx/logs/debug_YYYYMMDD.txt`, and `~/.config/StreamerCalyx/crash_log.txt`, or click **Submit Bug Report** to generate `bug_report_bundle.txt`.

---

## 11. Author, Support & License

- **Created by:** ThaWizanator
- **Twitch:** [twitch.tv/thawizanator](https://www.twitch.tv/thawizanator)
- **YouTube:** [youtube.com/@thawizanator](https://www.youtube.com/@thawizanator)
- **GitHub:** [github.com/thawizanator/streamer-calyx](https://github.com/thawizanator/streamer-calyx/tree/linux)
- **Version:** `v4.0.0-beta.2` (`linux` branch)
- **License:** Licensed under the MIT License — see [LICENSE](LICENSE).
