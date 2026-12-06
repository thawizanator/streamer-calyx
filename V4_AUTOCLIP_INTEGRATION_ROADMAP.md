# Streamer Calyx V4 Development Roadmap 🗺️
## Native Acoustic Auto-Clip & Stream Marker System Integration

**Target Release**: Streamer Calyx V4 (Production Desktop Application Install)  
**Status**: Ready for Integration (Prototype Validated in Test Harness)  
**Core Objective**: Transition the validated acoustic prosody engine from the standalone prototype into Streamer Calyx V4 as a built-in, native backstage streaming tool with full installer packaging.

---

## 🏗️ Architecture Overview

In Streamer Calyx V4, the Auto-Clip system will operate as a native core service alongside the Chronos Timers, Trivia Cycler, Stream Director, and Soundboard:

```
Streamer Calyx V4 Application Architecture
┌────────────────────────────────────────────────────────────────────────┐
│                        Streamer Calyx V4 GUI                           │
│  (Left Sidebar Shell • Theme Manager • Multi-Monitor DPI Aware)        │
│                                                                        │
│  ┌───────────────────────┐  ┌───────────────────────────────────────┐  │
│  │   Navigation Sidebar  │  │        Auto-Clip Tab (V4 View)        │  │
│  │  • Main Overlay       │  │  ┌─────────────────────────────────┐  │  │
│  │  • Stream Director    │  │  │ Live Prosody Meters (20 Hz)     │  │  │
│  │  • Chronos Timers     │  │  │ [Vol] [VAD] [Pitch] [Laugh]     │  │  │
│  │  • Trivia Cycler      │  │  ├─────────────────────────────────┤  │  │
│  │  • Hotkeys & Gamepad  │  │  │ Basic Tuning vs Advanced DSP    │  │  │
│  │  • Auto-Clip (V4) ◄───┼──┤  ├─────────────────────────────────┤  │  │
│  │  • Soundboard Deck    │  │  │ Clip Vault & Replay History     │  │  │
│  │  • System & Logs      │  │  └─────────────────────────────────┘  │  │
│  └───────────────────────┘  └───────────────────────────────────────┘  │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ Qt Signals / Worker Thread
┌────────────────────────────────────▼───────────────────────────────────┐
│                    Auto-Clip Core Engine (V4)                          │
│                                                                        │
│  ┌─────────────────────────┐       ┌────────────────────────────────┐  │
│  │ WASAPI Audio Ingestion  │       │ Real-Time Prosody DSP Pipeline │  │
│  │ (VoiceMeeter B3 / Mic)  │──────▶│ • Stevens' Power Law Loudness  │  │
│  │ Stereo De-interleaving  │       │ • Sub-Bass Thump Filter (<70Hz)│  │
│  └─────────────────────────┘       │ • Vocal Tract VAD (80-3500Hz)  │  │
│                                    │ • Autocorrelation Pitch (F0)   │  │
│                                    │ • 4-6 Hz Laughter Modulation   │  │
│                                    │ • 8-Zone Vocal Classifier      │  │
│                                    └────────────────┬───────────────┘  │
│                                                     │                  │
│                                                     ▼                  │
│                                    ┌────────────────────────────────┐  │
│                                    │ Dispatcher & Automation Hub    │  │
│                                    │ • 60s Anti-Spam Cooldown       │  │
│                                    │ • Async Twitch Helix Markers   │  │
│                                    │ • OBS WebSocket Replay Buffer  │  │
│                                    │ • SLOBS Named Pipe Replay      │  │
│                                    │ • Monitor Border Alert Flash   │  │
│                                    └────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 📅 Phased Implementation Plan

### Phase 1: Core Engine Integration (`auto_clip_engine.py`)
*Migrate the tested pure NumPy/SciPy prosody engine into Calyx's core backend.*

- [ ] **1.1 WASAPI Stereo De-Interleaving**:
  - Implement dynamic multi-channel float32 / int16 sample extraction in `AutoClipEngine`.
  - Automatically isolate active voice channels for VoiceMeeter Output B3 and dual-channel USB interfaces, eliminating frequency aliasing and volume loss.
- [ ] **1.2 Vectorized Acoustic Prosody Pipeline**:
  - Integrate `ProsodyAnalyzer` algorithms running at 50ms (20 Hz):
    - **Loudness**: Stevens' power-law perceptual expansion ($RMS^{0.5} + Peak^{0.5}$).
    - **Desk Thump Rejection**: Sub-bass spectral energy ratio filter ($<70	ext{ Hz}$).
    - **Human Vocal Tract VAD**: Spectral band energy mask ($80	ext{ Hz} - 3500	ext{ Hz}$) with zero-crossing rate validation.
    - **Autocorrelation Pitch Tracking ($F_0$)**: Harmonic peak estimation ($80	ext{ Hz} - 550	ext{ Hz}$) and sudden inflection detection ($>1.35	imes$ baseline).
    - **Laughter Cadence**: Envelope oscillation tracking in the human laughter frequency band ($4	ext{ Hz} - 6	ext{ Hz}$).
- [ ] **1.3 Dual-Baseline & Dynamic Voice Anchor**:
  - Retain Calyx's rolling 10-second baseline buffer while integrating the long-term session voice anchor ($25\% - 55\%$) for seamless adaptation between calm dialogue and high-energy gameplay.
- [ ] **1.4 8-Zone Vocal Reaction Classifier**:
  - Classify every audio frame into:
    1. 🔥 *Pure Hype Explosion*
    2. 😂 *Hysterical Laughter Fit*
    3. 😱 *High-Pitched Scream / Shriek*
    4. 📢 *Victory Shout / Callout*
    5. 😆 *Hyped Laughing Burst*
    6. 🗣️ *Intense Rapid Banter*
    7. 😮 *Loud Gasp / Shock*
    8. 💬 *Elevated Excitement*
- [ ] **1.5 Zero-Overhead Performance Verification**:
  - Benchmark DSP execution to guarantee $<0.5\%$ CPU utilization on mid-range gaming rigs during simultaneous 1080p60 OBS streaming.

---

### Phase 2: UI & Tab Modernization (`autoclip_tab.py`)
*Update the Calyx Auto-Clip view to match the left sidebar shell and theme manager.*

- [ ] **2.1 Theme & DPI Integration**:
  - Bind all new widgets to `theme_manager` for automatic Dark/Light mode color switching (`#18181b` surface, `#27272a` borders, `#0284c7` accent).
  - Enforce responsive scaling for compact/portrait displays and 1366x768 streamer laptop monitors.
- [ ] **2.2 Multi-Segment LED Prosody Visualizer**:
  - Expand the single VU meter into a dedicated prosody dashboard with 5 segmented LED gauges:
    1. Loudness Meter (Yellow)
    2. Voice Activity VAD Meter (Green)
    3. Pitch $F_0$ Meter with Spike Indicator (Purple)
    4. Laughter Cadence Meter (Orange)
    5. Master Hype Meter with threshold cut line (Red)
- [ ] **2.3 Dual-Tab Configuration Architecture**:
  - **Tab A (🎛️ Basic Tuning)**:
    - Master Trigger Threshold slider (40% - 95%).
    - Minimum Peak Duration slider (100ms - 800ms) for click/cough suppression.
    - Anti-Spam Cooldown Duration slider (15s - 120s).
    - Monitor Alert Flash & Audio Chime toggles.
    - Scene Scoping whitelist (pause on BRB scenes, active on gameplay scenes).
  - **Tab B (⚙️ Advanced DSP)**:
    - Voice Profile Selector (`Deep Voice`, `Mid / Conversational`, `High / Expressive`, `Dynamic Auto-Adapt`).
    - Desk Thump Filter Aggressiveness (`Mild`, `Standard`, `Aggressive`).
    - Metric Weight Sliders ($W_{vol}$, $W_{vad}$, $W_{pitch}$, $W_{laugh}$).
    - 1-Click Genre Presets: `Default`, `😱 Horror`, `😂 Comedy`, `📢 FPS Shout`.
- [ ] **2.4 Dynamic Twitch Marker Template Customizer**:
  - In-app template input field supporting format tags: `{icon} {tag} [{game}]`.
  - Real-time live preview label reflecting current game metadata.
- [ ] **2.5 Live Reaction Badge & Test Fire Tools**:
  - Real-time header badge showing active vocal state (`🎙️ Classified Reaction: [Icon] [Tag]`).
  - Manual peak simulation dropdown for testing Twitch markers and alerts silently.

---

### Phase 3: Automation & Multi-Platform Dispatcher
*Unify Twitch Helix, OBS Studio, and Streamlabs Desktop event execution.*

- [ ] **3.1 100% Non-Blocking Async Metadata Resolver**:
  - Move Twitch Helix API channel queries into background daemon threads.
  - Zero UI freezing during startup, network latency spikes, or Twitch 500 errors.
- [ ] **3.2 Dual Streaming Software Replay Buffer Integration**:
  - **OBS Studio**: Dispatch `SaveReplayBuffer` via OBS-WebSocket v5 protocol (`ws://localhost:4455`).
  - **Streamlabs Desktop**: Dispatch `replayBufferService.save` via named pipe (`\\.\pipe\slobs`).
  - Automatic fallback or dual-dispatch based on active connection.
- [ ] **3.3 Anti-Spam Cooldown & Secondary Peak Logging**:
  - Save video and create Twitch marker on primary peak.
  - Suppress duplicate video file saves during active cooldown while recording secondary peak reactions in the session history.
- [ ] **3.4 Visual & Audio Stream Alerts**:
  - Monitor border flashing overlay with user-selected color (`#f59e0b` default).
  - Synthesized audio chime notification playback through monitoring channel.

---

### Phase 4: In-App Clip Vault & Highlight Browser (V4 Feature)
*A native backstage clip review tool directly inside Streamer Calyx V4.*

- [ ] **4.1 Replay Folder Watcher**:
  - Auto-detect and monitor configured OBS/SLOBS replay output folders (`E:\Videos\Replays`).
- [ ] **4.2 Automatic Event-to-Video Matching**:
  - Correlate saved `.mp4` file creation timestamps with Auto-Clip event timestamps.
  - Automatically tag video files with reaction metadata (e.g. `2026-11-15_21-40-48_😱_High-Pitched_Scream.mp4`).
- [ ] **4.3 Integrated Quick Preview Player**:
  - Embedded lightweight video player with timeline scrubber inside the Auto-Clip tab.
  - Review clips immediately after matches without opening Windows Explorer or VLC.
- [ ] **4.4 Content Creator Export Assistant**:
  - One-click copy of Twitch Marker timestamps formatted for YouTube video descriptions.
  - Export marker EDL / CSV for instant timeline import into DaVinci Resolve, Adobe Premiere Pro, and CapCut for TikTok/Shorts editing.

---

### Phase 5: Packaging, Installer & Distribution (Application Install)
*Package Streamer Calyx V4 into a robust, single-file Windows installer.*

- [ ] **5.1 PyInstaller Spec Upgrade (`main.spec`)**:
  - Bundle optimized `numpy`, `scipy.signal`, and `soundfile` binaries.
  - Exclude bloatware DLLs to maintain a lean binary footprint (~55–65 MB).
  - Embed Qt Multimedia FFmpeg audio backends.
- [ ] **5.2 NSIS Modern Installer Pipeline (`StreamerCalyx_v4_Setup.exe`)**:
  - Non-elevated per-user installation targeting `%LOCALAPPDATA%\Programs\StreamerCalyx`.
  - Zero-downtime automated migration of existing `%APPDATA%\StreamerCalyx\config.json`.
  - Windows Start Menu shortcuts, desktop icon, and clean Add/Remove Programs uninstaller.
  - Instant sub-second launch architecture (onedir execution avoiding `%TEMP%` extraction delays).
- [ ] **5.3 Dual Authenticode EV Code Signing**:
  - Cryptographically sign `StreamerCalyx.exe` and `StreamerCalyx_Setup.exe` with hardware EV token and RFC 3161 timestamps.
  - Ensure zero Windows SmartScreen warnings on install.
- [ ] **5.4 Seamless Auto-Updater (`updater.py`)**:
  - Integrated GitHub Releases update check on startup with automatic delta download and restart.
- [ ] **5.5 Antivirus Whitelisting & Quality Assurance**:
  - Automated heuristic testing across Windows Defender, Malwarebytes, and Avast to ensure 100% false-positive-free releases.

---

## 🎯 Verification & Acceptance Criteria

1. **Acoustic Accuracy**: Replay buffer saves trigger on screaming, hysterical laughter, victory callouts, and jump-scare gasps; desk bumps, keyboard clatter, and game explosion bass are 100% rejected.
2. **System Overhead**: Less than 0.5% CPU and <80 MB RAM added to Calyx's runtime footprint.
3. **Streamer Experience**: 1-click install (`.exe`), zero command-line interaction, instant plug-and-play with VoiceMeeter B3.