# Streamer Calyx — Fedora Linux Tester Checklist & Feature Guide

Welcome! Thanks for helping test the **Fedora Linux** port of **Streamer Calyx**.

---

## 1. Quick Start & Self-Test

1. Extract the zip archive anywhere convenient (for example, `~/Apps/`):
   ```bash
   unzip StreamerCalyx-Fedora-Test.zip
   cd StreamerCalyx-Fedora
   ```
2. Run the Fedora installer script (sets up `dnf` dependencies, `.venv`, `pip` packages, and desktop launcher):
   ```bash
   chmod +x install_fedora.sh start_calyx.sh
   ./install_fedora.sh
   ```
3. Launch the app:
   ```bash
   ./start_calyx.sh
   ```
   > **Wayland Note (Fedora GNOME/KDE default)**: Wayland blocks X11 global key grabs for native Wayland windows. If global hotkeys do not fire while another app/game has focus, launch with XWayland:
   > ```bash
   > QT_QPA_PLATFORM=xcb ./start_calyx.sh
   > ```
4. *(Optional but super helpful)* Run the cross-platform automated test suite inside `.venv`:
   ```bash
   source .venv/bin/activate
   python3 -m unittest test_crossplatform_fedora.py -v
   ```

---

## 2. Fedora Testing Checklist

Please check off what works and note anything broken, sluggish, or weird:

### Install & Dependencies
- [ ] `./install_fedora.sh` completed cleanly (`dnf` packages + `.venv` + `pip install -r requirements.txt`)
- [ ] *(If `pip` failed on `aiortc` / `av` / `pylibsrtp`, please copy the exact error and your `python3 --version`)*
- [ ] `python3 -m unittest test_crossplatform_fedora.py -v` passed all tests

### Startup, UI & Theming
- [ ] Splash screen appears cleanly and app boots to the Setup Wizard / main window
- [ ] UI scaling, fonts, icons, and dark/light **System** theme match your Fedora GNOME/KDE theme
- [ ] Launching `./start_calyx.sh` a second time does not open a duplicate instance (single-instance lock works)

### Linux OS Integration
- [ ] Config/data files are created under `~/.config/StreamerCalyx`
- [ ] **Open Logs** / **Reveal in File Manager** buttons open files/folders in `nautilus` / `dolphin` without errors
- [ ] **Start with System** toggle creates `~/.config/autostart/streamercalyx.desktop` when enabled and removes it when disabled

### Monitor Highlight Overlay
- [ ] Turning on Monitor Highlight aligns edge-to-edge on your chosen monitor
- [ ] Overlay is **click-through** (does not steal clicks or focus from apps/games underneath)
- [ ] Color, border thickness, opacity, and flash speeds (*Snail* through *Lightning* / *Static*) update smoothly

### Hotkeys & Gamepad
- [ ] Global keyboard hotkeys trigger while another window has focus (note whether tested on X11, default Wayland, or `QT_QPA_PLATFORM=xcb`)
- [ ] USB/Bluetooth gamepad detected via `/dev/input/js0` (live HUD feedback + button chords & hold delays trigger reliably)

### PipeWire Audio (Soundboard & Auto-Clip)
- [ ] Soundboard plays audio clips cleanly via PipeWire with low latency
- [ ] **Mobile LAN Bridge** QR/URL works from a phone/tablet on your local Wi-Fi (if tested)
- [ ] **Auto-Clip Engine** reads your mic input device and animates the 40-segment LED VU meter
- [ ] **Audio Diagnostics** opens cleanly and accurately lists/tests audio devices

### Broadcast & Remote Control
- [ ] **Stream Director** connects to OBS Studio WebSocket (`ws://localhost:4455`) — scenes & audio faders sync both ways
- [ ] Streamlabs Desktop WebSocket fallback works (if using Streamlabs)
- [ ] Twitch OAuth login and custom macros (`/marker`, `/announce`, `/shoutout`) work (if tested)

### Stream Tools & Plugins
- [ ] **Chronos Timers** count down/up and write text output files cleanly
- [ ] **Cycler** rotates text / trivia Q&A output files cleanly
- [ ] **Plugins** tab lists, enables, and loads the bundled `.calyxplugin` modules without crashes

### Bug Report Info (If Something Breaks)
Please include:
1. Fedora release: `cat /etc/fedora-release`
2. Desktop & session type: `echo "$XDG_CURRENT_DESKTOP | $XDG_SESSION_TYPE"`
3. Python version: `python3 --version`
4. Relevant lines from `~/.config/StreamerCalyx/debug.log` and/or `~/.config/StreamerCalyx/crash_report.txt`

---

## 3. How to Use the App Features (Tips for Testing)

- **Monitor Highlight Border (Mic Mute / Recording Indicator)**:
  Bind the highlight toggle to the same hotkey you use to mute your mic in Discord/OBS (or toggle recording). Because it stays click-through and spans the monitor bezel, it acts as a peripheral-vision safety alert so you never talk on mute or forget you're live.
- **Gamepad & Keyboard Chords with Hold Delays**:
  In **Hotkeys**, pair two buttons (like `LB + Y` or `LT + LS Click`) and set a **Hold Delay** (`0.3s`–`0.5s`) to prevent accidental triggers during gameplay. The peak chord accumulator waits until you release cleanly rather than misfiring single-button actions.
- **Soundboard + Mobile LAN Bridge + Anti-Spam Shield**:
  Drop WAV/MP3/OGG clips onto the **Soundboard** deck, then open the **LAN Bridge** URL on a phone or tablet on the same Wi-Fi to turn your phone into a touchscreen Stream Deck. If letting friends/co-hosts trigger sounds, enable the anti-spam guard to rate-limit rapid triggers.
- **Voice-Anchored Auto-Clip & Clip Vault**:
  Calibrate your normal speaking baseline vs background game/music in **Auto-Clip** so only genuine hype peaks trigger markers/clip logs (`40s` pre-peak + `20s` post-peak). Use **Moments / Clip Vault** afterward to review timestamped hype moments for highlights or Shorts.
- **Stream Director & Co-Host Dock**:
  Connect OBS Studio (`ws://localhost:4455`) for a clean floating scene grid + 5-fader audio mixer. You can also pair a remote trusted moderator/co-host over encrypted **WebRTC P2P** with per-scene and per-audio-source permissions (no router port-forwarding needed).
- **Chronos Timers & Trivia Cycler in OBS**:
  Point an OBS **Text (FreeType 2)** source (`Read from file`) at the `.txt` output file generated by **Chronos** (countdowns/stopwatches/intervals) or **Cycler** (rotating sponsor banners, social links, or automated countdown Trivia Q&A during BRB screens).
- **Stream Launchpad ("Go for Launch")**:
  Set up your pre-flight checklist and start OBS stream + Chronos timers + Trivia Cycler from one launch button before going live.
- **Bundled Plugins (Plugins Tab)**:
  Try out **Ending Credits** (rolling credits scroller + OBS Browser Source HTML export), **Backstage Teleprompter** (smooth-scrolling script viewer with mirror/fullscreen modes), **Unified Multi-Stream Chat**, **Encrypted Peer Chat**, **StreamElements**, and **Streamlabs** integrations.
