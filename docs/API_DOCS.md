# Streamer Calyx — Developer API Reference & Usage Guide

**Application Version:** `4.0.0-beta.1` (Build Commit `f4d05fb`, Build Date `2026-11-16`)  
**Document Scope:** All 49 Python modules directly inside `_monitior highlight/` and the SQLite schema of `calyx_bot.db`  
**Companion Documentation:** [API_GUIDE_B.md](API_GUIDE_B.md) | [Architecture Decision Records (ADR Index)](adr/README.md)

> **Note (Snapshot & Drift Status):** This reference was extracted directly from the 49 `.py` source files inside `_monitior highlight/` and `calyx_bot.db` at the workspace snapshot above. Because `.git/` history is excluded from inspection scope, commit-order drift relative to future edits cannot be determined (`can't tell` per `documentation-and-adrs` policy). Known code-vs-doc divergences observed in this snapshot (for example, desktop bug-report handoff vs. the companion Support Bot bridge API in [API_GUIDE_B.md](API_GUIDE_B.md)) are explicitly flagged throughout this guide.

---

## Table of Contents

- [1. Overview](#1-overview)
  - [1.1 Architecture and Component Topology](#11-architecture-and-component-topology)
  - [1.2 Base URLs, Loopback Ports and Transport Matrix](#12-base-urls-loopback-ports-and-transport-matrix)
  - [1.3 Using This Guide](#13-using-this-guide)
  - [1.4 Authentication, Authorization and Security](#14-authentication-authorization-and-security)
- [2. Tutorials (Getting Started)](#2-tutorials-getting-started)
  - [2.1 Tutorial 1: Authenticating with Twitch (OAuth 2.0 Loopback) and Triggering Stream Markers](#21-tutorial-1-authenticating-with-twitch-oauth-20-loopback-and-triggering-stream-markers)
  - [2.2 Tutorial 2: Calibrating Audio Diagnostics and Auto-Clip Trigger Thresholds](#22-tutorial-2-calibrating-audio-diagnostics-and-auto-clip-trigger-thresholds)
  - [2.3 Tutorial 3: Connecting the Multi-Platform Broadcast Gateway (YouTube Live and Kick PKCE OAuth)](#23-tutorial-3-connecting-the-multi-platform-broadcast-gateway-youtube-live-and-kick-pkce-oauth)
  - [2.4 Tutorial 4: Pairing a Stream Director Session Over LAN Bridges and WebRTC P2P](#24-tutorial-4-pairing-a-stream-director-session-over-lan-bridges-and-webrtc-p2p)
  - [2.5 Tutorial 5: Authoring, Packaging and Installing a Sandboxed .calyxplugin Add-on](#25-tutorial-5-authoring-packaging-and-installing-a-sandboxed-calyxplugin-add-on)
  - [2.6 Tutorial 6: Bundling Diagnostics and Tracking Issues in calyx_bot.db](#26-tutorial-6-bundling-diagnostics-and-tracking-issues-in-calyx_botdb)
- [3. Examples](#3-examples)
  - [3.1 Twitch Helix Commands and EventSub WebSocket Payloads](#31-twitch-helix-commands-and-eventsub-websocket-payloads)
  - [3.2 Audio Prosody Telemetry and Auto-Clip Peak Payloads](#32-audio-prosody-telemetry-and-auto-clip-peak-payloads)
  - [3.3 Multi-Platform Gateway PKCE Dispatch and Errors](#33-multi-platform-gateway-pkce-dispatch-and-errors)
  - [3.4 Streamlabs Desktop JSON-RPC 2.0 Requests and Errors](#34-streamlabs-desktop-json-rpc-20-requests-and-errors)
  - [3.5 Stream Director WebRTC, LAN Bridges, Bouncer and Spam Guard Payloads](#35-stream-director-webrtc-lan-bridges-bouncer-and-spam-guard-payloads)
  - [3.6 Plugin SDK (CalyxPluginBase, CalyxAPI and plugin.json)](#36-plugin-sdk-calyxpluginbase-calyxapi-and-pluginjson)
  - [3.7 Support Telemetry Bundle and Companion Bridge Submission](#37-support-telemetry-bundle-and-companion-bridge-submission)
- [4. Glossary](#4-glossary)
- [5. Itemized Guide (Class, Endpoint and Operation Index)](#5-itemized-guide-class-endpoint-and-operation-index)
  - [5.1 Core Lifecycle, Overlays, Diagnostics, Updater and Themes](#51-core-lifecycle-overlays-diagnostics-updater-and-themes)
  - [5.2 Audio Diagnostics, Auto-Clip Engine and Clip Vault](#52-audio-diagnostics-auto-clip-engine-and-clip-vault)
  - [5.3 Soundboard Engine, Spam Guard and LAN Bridge](#53-soundboard-engine-spam-guard-and-lan-bridge)
  - [5.4 Twitch, Multi-Platform Gateway and Streamlabs Desktop Protocols](#54-twitch-multi-platform-gateway-and-streamlabs-desktop-protocols)
  - [5.5 Settings Hub UI and OAuth Loopback Classes](#55-settings-hub-ui-and-oauth-loopback-classes)
  - [5.6 Stream Director, Security, LAN Video and WebRTC P2P](#56-stream-director-security-lan-video-and-webrtc-p2p)
  - [5.7 Input, Hotkeys, Chronos, Cycler, De-Orbit and Launchpad](#57-input-hotkeys-chronos-cycler-de-orbit-and-launchpad)
  - [5.8 Plugin Architecture, Built-in Plugins, Agent Dev, Build and Tests](#58-plugin-architecture-built-in-plugins-agent-dev-build-and-tests)
  - [5.9 External HTTP, OAuth, WebSocket and IPC Endpoints](#59-external-http-oauth-websocket-and-ipc-endpoints)
  - [5.10 Database Tables (calyx_bot.db)](#510-database-tables-calyx_botdb)
- [6. API Reference (Modules, Protocols and Field Reference)](#6-api-reference-modules-protocols-and-field-reference)
  - [6.1 Core Lifecycle, Overlays, Diagnostics, Telemetry, Updater and Themes](#61-core-lifecycle-overlays-diagnostics-telemetry-updater-and-themes)
  - [6.2 Audio Diagnostics, Auto-Clip Engine and Clip Vault](#62-audio-diagnostics-auto-clip-engine-and-clip-vault)
  - [6.3 Soundboard Engine, Spam Guard and LAN Bridge](#63-soundboard-engine-spam-guard-and-lan-bridge)
  - [6.4 Twitch Integration, Multi-Platform Gateway and Streamlabs Client](#64-twitch-integration-multi-platform-gateway-and-streamlabs-client)
  - [6.5 Settings UI, OAuth Loopback Server and General UI Tabs](#65-settings-ui-oauth-loopback-server-and-general-ui-tabs)
  - [6.6 Stream Director, Security, LAN Video and WebRTC P2P](#66-stream-director-security-lan-video-and-webrtc-p2p)
  - [6.7 Input, Hotkeys, Chronos, Cycler, De-Orbit and Stream Launch](#67-input-hotkeys-chronos-cycler-de-orbit-and-stream-launch)
  - [6.8 Plugin Engine, Built-in Plugins, Agent Dev Tools, Release and Tests](#68-plugin-engine-built-in-plugins-agent-dev-tools-release-and-tests)
  - [6.9 Field Reference (Data Models, Config Schemas and Database Schema)](#69-field-reference-data-models-config-schemas-and-database-schema)

---

## 1. Overview

**Streamer Calyx** is a Windows 10/11 PyQt6 desktop broadcast control suite (`RedBorderOverlay` + `SettingsWindow`) that unifies visual monitor highlights, real-time 20 Hz vocal-prosody Auto-Clip detection, Streamlabs Desktop (SLOBS) dual-transport automation, multi-platform live stream broadcasting (Twitch, YouTube Live, and Kick), zero-trust WebRTC P2P Stream Director delegation, a polyphonic LAN-bridged soundboard, a permission-gated `.calyxplugin` add-on runtime, and local diagnostic bundling paired with the companion Support Bot FastAPI service (`calyx_bot.db`).

### 1.1 Architecture and Component Topology

```mermaid
flowchart TD
    UI["SettingsWindow and RedBorderOverlay (PyQt6 GUI / Tray)"] -->|"Config & State"| CFG["%APPDATA%/StreamerCalyx/config.json"]
    UI --> INPUT["InputManager / PeripheralWorker (60 Hz XInput + Keyboard + Mouse)"]
    UI --> AUDIO["AutoClipEngine (20 Hz DSP) and ClipVaultManager"]
    UI --> SB["SoundboardEngine and SoundboardSpamGuard"]
    UI --> AUTO["ChronosEngine, CyclerEngine, IFTTTRuleEngine, DeOrbitSequenceEngine"]
    UI --> PLUG["PluginManager and CalyxAPI (12-Permission Sandbox)"]
    UI --> GW["MultiPlatformGateway"]
    UI --> DIR["DirectorTab and DirectorPanelWindow"]

    GW -->|"Helix REST / OAuth"| TW["Twitch API & EventSub WSS"]
    GW -->|"PKCE OAuth & YouTube v3"| YT["Google / YouTube Live API"]
    GW -->|"PKCE OAuth & Kick v1/v2 / Webhook"| KICK["Kick API & Webhook Bridge"]

    DIR -->|"Named Pipe \\.\pipe\slobs or WS :59650"| SLOBS["Streamlabs Desktop (SLOBS)"]
    DIR -->|"Passkey + Bouncer + DataChannel"| RTC["WebRTCManager (STUN + ntfy Relays)"]
    DIR -->|"QWebSocket :59652 (JPEG)"| VID["LANVideoServer / LANVideoClient"]
    SB -->|"QWebSocket :59651 (JSON)"| SBLAN["SoundboardLANServer / SoundboardLANClient"]

    UI -->|"telemetry_report.json & bug_report_bundle.txt"| DIAG["Diagnostics & BugReportDialog"]
    DIAG -.->|"GitHub Issue URL / Companion FastAPI :8000 (API_GUIDE_B.md)"| BOT["Support Bot Bridge & calyx_bot.db"]
```

### 1.2 Base URLs, Loopback Ports and Transport Matrix

| Subsystem | Base URL / Endpoint / Bind Address | Port / Pipe | Protocol / Auth | Source Module(s) |
|---|---|---|---|---|
| **Twitch OAuth 2.0 Loopback** | `http://localhost:17563` (`/callback`) | TCP `17563` | HTTP/1.1 Implicit Grant (`response_type=token`) | `settings_ui.py`, `main.py` |
| **Twitch Helix & Validation API** | `https://api.twitch.tv/helix/*`, `https://id.twitch.tv/oauth2/validate` | HTTPS `443` | `Client-ID` + `Authorization: Bearer` / `OAuth` | `twitch_worker.py`, `settings_ui.py`, `platform_gateway.py` |
| **Twitch EventSub WebSocket** | `wss://eventsub.wss.twitch.tv/ws` | WSS `443` | WebSocket + Helix `POST /eventsub/subscriptions` | `twitch_eventsub.py` |
| **YouTube OAuth 2.0 Loopback** | `http://127.0.0.1:17564/callback` | TCP `17564` | HTTP/1.1 Authorization Code + PKCE (`S256`) | `platform_gateway.py` |
| **Google OAuth & YouTube v3 API** | `https://accounts.google.com/o/oauth2/v2/auth`, `https://oauth2.googleapis.com/token`, `https://www.googleapis.com/youtube/v3/*` | HTTPS `443` | PKCE + `Authorization: Bearer` | `platform_gateway.py` |
| **Kick OAuth 2.0 Loopback** | `http://127.0.0.1:17565/callback` | TCP `17565` | HTTP/1.1 Authorization Code + PKCE (`S256`) | `platform_gateway.py` |
| **Kick Public v2, Official v1 & Webhook** | `https://id.kick.com/oauth/*`, `https://kick.com/api/v2/channels/{slug}`, `https://api.kick.com/public/v1/*` | HTTPS `443` | PKCE `Bearer` (v1), Public (v2), Custom Webhook URL | `platform_gateway.py` |
| **Streamlabs Desktop (Local)** | `\\.\pipe\slobs` | Windows Named Pipe | JSON-RPC 2.0 (unbuffered dual pipe) | `streamlabs_client.py` |
| **Streamlabs Desktop (LAN)** | `ws://{host}:59650/api/websocket` | TCP `59650` (configurable) | Raw WebSocket JSON-RPC 2.0 + `TcpServerService.auth` | `streamlabs_client.py`, `director_tab.py` |
| **Soundboard LAN Bridge** | `ws://{host}:59651` (`AnyIPv4`) | TCP `59651` (`base_port + 1`) | Unencrypted `QWebSocket` JSON (no auth handshake) | `soundboard_lan_bridge.py`, `director_tab.py` |
| **LAN Low-Latency Video Feed** | `ws://{host}:59652` (`AnyIPv4`) | TCP `59652` | Unencrypted `QWebSocket` raw binary JPEG (`640x360`, Q68) | `lan_video_bridge.py`, `director_tab.py` |
| **WebRTC P2P Signaling & ICE** | `https://ntfy.tedomum.fr`, `https://ntfy.adminforge.de`, `https://ntfy.sh` + `stun:stun[1,2].l.google.com:19302` | HTTPS `443` + UDP STUN | Non-trickle SDP over `ntfy` + DTLS-SRTP DataChannel (`stream-director`) | `webrtc_p2p.py` |
| **GitHub Releases & Issues** | `https://api.github.com/repos/thawizanator/streamer-calyx/releases*`, `https://github.com/thawizanator/streamer-calyx/issues/new` | HTTPS `443` | Public `GET` (`User-Agent: StreamerCalyx`) / Browser URL | `updater.py`, `bug_report_dialog.py` |
| **OBS / SLOBS Text File IPC** | `%APPDATA%\StreamerCalyx\obs_timer.txt`, `obs_text_cycler.txt`, `end_credits.html` | Local Filesystem | UTF-8 file polling / Browser Source | `chronos_engine.py`, `cycler_engine.py`, `builtin_plugins.py` |
| **Companion Support Bot Bridge** | `http://127.0.0.1:8000` (`/health`, `/api/submit-report`, `calyx_bot.db`) | TCP `8000` | Optional `X-Calyx-Secret` header (documented in [API_GUIDE_B.md](API_GUIDE_B.md)) | `calyx_bot.db` (companion bot) |

### 1.3 Using This Guide

- **1. Overview:** Summarizes system architecture, transport endpoints, authentication boundaries, and security assumptions.
- **2. Tutorials (Getting Started):** Provides step-by-step developer and operator walkthroughs with prerequisites, code/UI steps, and expected results.
- **3. Examples:** Supplies real-world, copy-pasteable HTTP, WebSocket, JSON-RPC, WebRTC DataChannel, plugin, and telemetry payloads alongside common error responses (`400`–`500`, cooldowns, permission denials).
- **4. Glossary:** Defines domain-specific terminology, audio DSP metrics, hardware input standards, and internal Streamer Calyx flags alphabetically.
- **5. Itemized Guide:** Indexes every Python module, public class, network/IPC endpoint, and `calyx_bot.db` table with anchor links jumping directly into Section 6.
- **6. API Reference:** Documents exact class constructors, Qt signals, public method signatures, top-level functions, audio trigger thresholds, OAuth flows, wire protocols, and complete 5-column Javadoc schema tables (including `calyx_bot.db` and `config.json`).

### 1.4 Authentication, Authorization and Security

1. **Twitch OAuth 2.0 Implicit Grant (`settings_ui.py`):**
   - Uses `response_type=token` against `https://id.twitch.tv/oauth2/authorize` with loopback redirect `http://localhost:17563` and scopes:
     `channel:manage:broadcast`, `moderator:manage:announcements`, `moderator:manage:shoutouts`, `user:write:chat`, `user:read:chat`, `channel:read:redemptions`, `channel:manage:redemptions`, `bits:read`.
   - `TwitchAuthHandler` serves a two-stage HTML/JS bridge that promotes the URL fragment (`#access_token=...`) into `/callback?...`.
   - **Security Caveat:** No OAuth `state` parameter is generated or verified in `TwitchAuthWorker` (unlike `YouTubeOAuthWorker` and `KickOAuthWorker`, which verify CSRF `state`).
2. **YouTube Live and Kick PKCE OAuth 2.0 (`platform_gateway.py`):**
   - Both generate a 32-byte URL-safe Base64 `code_verifier`, SHA-256 `S256` `code_challenge`, and 16-byte `secrets.token_urlsafe(16)` `state` value.
   - **YouTube Scopes:** `https://www.googleapis.com/auth/youtube`, `https://www.googleapis.com/auth/youtube.force-ssl` (`access_type=offline&prompt=consent`).
   - **Kick Scopes:** `user:read`, `channel:read`, `channel:write`, `chat:write`.
3. **Streamlabs Desktop Token (`streamlabs_client.py`, `director_tab.py`):**
   - Local Named Pipe mode (`\\.\pipe\slobs`) requires no token on the same Windows host.
   - Remote LAN WebSocket mode (`ws://{host}:{port}/api/websocket`) authenticates using `TcpServerService.auth` with the SLOBS API token (`api_key_obf`).
4. **Stream Director Passkey and `BouncerValidator` (`director_security.py`, `webrtc_p2p.py`):**
   - Host generates a pairing passkey (`DIR-XXXX-XXXX` over a 32-character unambiguous alphabet) salted with 16 random bytes (`secrets.token_hex(16)`) and hashed via `SHA-256("{salt}:{clean_key}")`, verified with `hmac.compare_digest`.
   - Every post-handshake WebRTC DataChannel command passes through `BouncerValidator.validate_command(peer_id, payload)` enforcing an allowlist of 10 actions, `35` req/s sliding-window rate limiting, global scene/audio whitelists, and per-user profiles in `director_permissions.json`.
   - **Trust Boundary Caveat:** `LANVideoServer` (`59652`) and `SoundboardLANServer` (`59651`) bind `AnyIPv4` in `NonSecureMode` (`ws://`) without an auth handshake and should only be exposed on trusted private LANs.
5. **Plugin Permission Sandbox (`plugin_engine.py`):**
   - `CalyxAPI` gates sensitive methods (`show_overlay_toast`, `get_config`, `save_config`, `on_event`, `on_command`, `send_chat_message`, `register_hotkey`, `get_slobs_client`) against 12 declared manifest permission strings and isolates exceptions via `try/except` + `PluginManager.plugin_error`.
   - Third-party `.calyxplugin` ZIP archives support optional `MANIFEST.sha256` verification and require explicit user approval in `PluginPermissionDialog`.
6. **Support Bridge Shared Secret (`ADR-004`, `API_GUIDE_B.md`):**
   - Companion FastAPI bridge (`calyx-support-bot`) centralizes GitHub/Gemini secrets server-side behind optional `X-Calyx-Secret` header validation (`POST /api/submit-report`) rather than embedding GitHub PATs in the desktop binary (see [ADR-004](adr/ADR-004-centralized-api-bridge-security.md)).
   - **Local Secret Storage Caveat:** `main.py` (`obfuscate` with XOR key `140`), `director_tab.py` (`obfuscate_str` with XOR key `140`), and `platform_gateway.py` (`_obfuscate_secret` with an 18-byte XOR mask + Base64) perform reversible obfuscation, not cryptographic encryption, on tokens stored in `%APPDATA%\StreamerCalyx\config.json`.

---

## 2. Tutorials (Getting Started)

### 2.1 Tutorial 1: Authenticating with Twitch (OAuth 2.0 Loopback) and Triggering Stream Markers

**Prerequisites:**
- A registered Twitch application Client ID (`YOUR_TWITCH_CLIENT_ID`) configured with redirect URI `http://localhost:17563`.
- Local TCP port `17563` available on `localhost`.
- Stream channel live on Twitch if calling `POST /helix/streams/markers` (offline channels return HTTP `404`).

**Steps:**
1. Start the loopback OAuth worker from `settings_ui.py` (or programmatically):
   ```python
   from settings_ui import TwitchAuthWorker, fetch_twitch_user_info, fetch_twitch_broadcaster_type

   worker = TwitchAuthWorker(
       client_id="YOUR_TWITCH_CLIENT_ID",
       port=17563,
       redirect_uri="http://localhost:17563",
   )
   worker.token_received.connect(lambda tok: print("OAuth token captured"))
   worker.auth_error.connect(lambda err: print(f"OAuth failed: {err}"))
   worker.start()
   ```
2. Complete authorization in the launched browser. `TwitchAuthHandler` extracts `#access_token` via `/callback` and emits `token_received(token)` within the 120-second timeout.
3. Validate the token and resolve user metadata + monetization tier (`affiliate` or `partner` for Channel Points/Bits):
   ```python
   login, user_id, display_name = fetch_twitch_user_info("YOUR_TWITCH_TOKEN", "YOUR_TWITCH_CLIENT_ID")
   btype = fetch_twitch_broadcaster_type("YOUR_TWITCH_TOKEN", "YOUR_TWITCH_CLIENT_ID", login or "")
   ```
4. Configure and start EventSub (`twitch_eventsub.py`), then trigger an asynchronous stream marker (`twitch_worker.py`):
   ```python
   from twitch_eventsub import TwitchEventSubClient
   from twitch_worker import TwitchCommandWorker

   eventsub = TwitchEventSubClient()
   eventsub.configure(
       token="YOUR_TWITCH_TOKEN",
       client_id="YOUR_TWITCH_CLIENT_ID",
       broadcaster_id=user_id,
       user_id=user_id,
       channel=login,
       broadcaster_type=btype,
   )
   eventsub.start()

   cmd_worker = TwitchCommandWorker(
       command="/marker [description]",
       argument="Boss phase 2 clutch!",
       token="YOUR_TWITCH_TOKEN",
       client_id="YOUR_TWITCH_CLIENT_ID",
       channel_name=login,
       user_id=user_id,
   )
   cmd_worker.result_signal.connect(lambda msg, ok: print(f"Marker ok={ok}: {msg}"))
   cmd_worker.start()
   ```

**Expected Outcome:**
- `fetch_twitch_user_info` returns `(login, user_id, display_name)`.
- `TwitchEventSubClient` connects to `wss://eventsub.wss.twitch.tv/ws`, subscribes to `channel.chat.message` (plus `channel.channel_points_custom_reward_redemption.add` and `channel.cheer` when `btype` is `"affiliate"` or `"partner"`), and emits `status_changed("connected", ...)`.
- `TwitchCommandWorker` resolves the broadcaster ID (cached in `BROADCASTER_ID_CACHE`), posts the marker (truncated to 140 chars), and emits `result_signal("Stream Marker created at ...s!", True)`.

---

### 2.2 Tutorial 2: Calibrating Audio Diagnostics and Auto-Clip Trigger Thresholds

**Prerequisites:**
- PyQt6 + NumPy installed and a working Windows audio input device (such as a microphone or VoiceMeeter B3 output).
- `AutoClipEngine` requires `set_streamer_mode(True)` (unlocked in UI when either Streamer Mode or Content Creator Mode is enabled).

**Steps:**
1. Initialize `AutoClipEngine` (`auto_clip_engine.py`), select an input device, and apply a voice profile and genre preset:
   ```python
   from auto_clip_engine import AutoClipEngine

   engine = AutoClipEngine()
   devices = engine.get_available_devices()
   if devices:
       engine.set_device_by_name(devices[0])

   engine.apply_voice_profile("mid")    # Dynamic=dynamic, deep, mid, high
   engine.apply_genre_preset("fps")     # default, horror, comedy, fps
   engine.auto_sensitivity = True       # Dual-baseline calibration
   engine.set_streamer_mode(True)
   engine.start_monitoring()
   ```
2. Optionally run the interactive 15s–5m calibration suite (`AudioDiagnosticsDialog(parent, overlay_app, engine)`) from **Audio & Routing** or **Logs** to measure ambient floor (`avg_amb`), spoken anchor (`avg_sp`), peak level, median `F0` Hz, and desk-thump rejections without saving any audio files.
3. Connect to engine signals and optionally pair `ClipVaultManager` (`clip_vault.py`) to auto-match OBS/SLOBS replay files:
   ```python
   from clip_vault import ClipVaultManager

   engine.marker_triggered.connect(lambda p: print(p["reaction_icon"], p["formatted_marker"]))
   vault = ClipVaultManager(engine=engine)
   vault.set_replay_dir(r"C:\Users\Streamer\Videos\Replays", auto_rename=True)
   ```

**Expected Outcome:**
- Every `50 ms` (`20 Hz`), `AutoClipEngine` emits `level_updated(level, zone, baseline, threshold)` and `dsp_telemetry_updated(dsp)`.
- Spoken energy in `[0.22, 0.55]` anchors `session_voice_anchor` in `[0.25, 0.52]` so quiet segments never cause false triggers.
- When `level >= red_thresh` continuously for `min_duration_ms` (`250 ms` default; `140 ms` in `horror`) and sub-bass ratio does not trip the desk-thump gate (`subbass_ratio > 0.72 - 0.35 * desk_thump_sensitivity` with `vocal_ratio < 0.35`), `marker_triggered` fires and `ClipVaultManager` matches replays saved within `±90.0 s` (`1200 ms` flush debounce).

---

### 2.3 Tutorial 3: Connecting the Multi-Platform Broadcast Gateway (YouTube Live and Kick PKCE OAuth)

**Prerequisites:**
- Registered Google OAuth Desktop Client ID (`YOUR_YT_CLIENT_ID`, optional `YOUR_YT_CLIENT_SECRET`) with `http://127.0.0.1:17564/callback`.
- Registered Kick OAuth App Client ID (`YOUR_KICK_CLIENT_ID`, optional `YOUR_KICK_CLIENT_SECRET`) with `http://127.0.0.1:17565/callback` and/or a custom `kick_webhook_url`.

**Steps:**
1. Run the PKCE OAuth workers (`platform_gateway.py`):
   ```python
   from platform_gateway import YouTubeOAuthWorker, KickOAuthWorker, MultiPlatformGateway

   gw = MultiPlatformGateway()
   yt_auth = YouTubeOAuthWorker(client_id="YOUR_YT_CLIENT_ID", client_secret="YOUR_YT_CLIENT_SECRET", port=17564)
   kick_auth = KickOAuthWorker(client_id="YOUR_KICK_CLIENT_ID", client_secret="YOUR_KICK_CLIENT_SECRET", port=17565)
   ```
2. Persist returned tokens into `MultiPlatformGateway`, enable desired destinations (`twitch_enabled`, `youtube_enabled`, `kick_enabled`), and start the 20-second YouTube health watchdog:
   ```python
   gw.youtube_enabled = True
   gw.yt_client_id = "YOUR_YT_CLIENT_ID"
   gw.yt_access_token = "YOUR_YT_ACCESS_TOKEN"
   gw.yt_refresh_token = "YOUR_YT_REFRESH_TOKEN"
   gw.kick_enabled = True
   gw.kick_channel_slug = "mychannel"
   gw.kick_access_token = "YOUR_KICK_ACCESS_TOKEN"
   gw.start_watchdog_if_ready()
   ```
3. Dispatch a unified stream marker or announcement across all active destinations:
   ```python
   gw.dispatch_logged.connect(lambda entry: print(entry["event_type"], entry["results"]))
   gw.dispatch_marker("Quadra kill highlight!")
   ```

**Expected Outcome:**
- Loopback servers accept authorization codes on `127.0.0.1:17564/callback` and `127.0.0.1:17565/callback`, verify CSRF `state`, and exchange PKCE `code_verifier`s for tokens.
- `dispatch_marker` runs enabled platform calls concurrently with a `12 s` join timeout, appends a timestamped offset entry to `%APPDATA%\StreamerCalyx\youtube_markers.json` (max `250` entries), and emits `dispatch_logged`. Enabling `gw.dry_run_mode = True` simulates responses without network mutations.

---

### 2.4 Tutorial 4: Pairing a Stream Director Session Over LAN Bridges and WebRTC P2P

**Prerequisites:**
- Streamlabs Desktop running locally on the Host PC (`\\.\pipe\slobs`) or reachable over LAN WebSocket (`ws://{host}:59650/api/websocket`).
- For LAN bridges: ports `59651` (Soundboard) and `59652` (Video) open on the private LAN.
- For internet P2P: outbound HTTPS (`443`) to `ntfy` relays and UDP STUN (`19302`), plus `aiortc` installed.

**Steps:**
1. On the **Host**, generate a salted passkey and initialize `BouncerValidator`, `WebRTCManager`, `SoundboardLANServer`, and `LANVideoServer`:
   ```python
   from director_security import PasskeyManager, BouncerValidator
   from webrtc_p2p import WebRTCManager
   from soundboard_lan_bridge import SoundboardLANServer
   from lan_video_bridge import LANVideoServer

   raw_key, salt, key_hash = PasskeyManager.generate_passkey()  # e.g. DIR-XXXX-XXXX
   bouncer = BouncerValidator(allowed_twitch_user="mod_user", rate_limit_per_sec=35)
   host_rtc = WebRTCManager(role="host", channel_name="mychannel", passkey=raw_key)
   sb_server = SoundboardLANServer(engine=soundboard_engine, port=59651)
   vid_server = LANVideoServer(port=59652, fps=5, capture_source="auto")

   sb_server.start()
   vid_server.start()
   host_rtc.start()
   ```
2. On the **Host** `command_received(client_id, payload)` handler, verify `HANDSHAKE` passkeys with `PasskeyManager.verify_passkey` and `bouncer.verify_identity`, then call `host_rtc.approve_peer_handshake(client_id, twitch_user, initial_state)`. For every subsequent command, validate with `bouncer.validate_command(client_id, payload)`.
3. On the **Director Client**, connect via `WebRTCManager(role="client", channel_name="mychannel", passkey=raw_key, twitch_user="mod_user")` and attach optional LAN bridges (`SoundboardLANClient` on `59651`, `LANVideoClient` on `59652`).

**Expected Outcome:**
- Both peers deterministically derive the same `"hk_" + sha256[:24]` signaling topic via `derive_signaling_room(channel_name, passkey)`, exchange SDP offers/answers across `ntfy` relays, open the DTLS-SRTP `"stream-director"` DataChannel, complete `HANDSHAKE` -> `HANDSHAKE_OK`, and keep SLOBS scenes/audio/soundboard synchronized with `5 s` `PING`/`PONG` heartbeats (`15 s` dead-peer timeout).

---

### 2.5 Tutorial 5: Authoring, Packaging and Installing a Sandboxed `.calyxplugin` Add-on

**Prerequisites:**
- Streamer Calyx `plugin_engine.py` available (or Plugins & Add-ons tab open in `SettingsWindow`).

**Steps:**
1. Scaffold a starter plugin directory (`create_plugin_template`):
   ```python
   from plugin_engine import create_plugin_template, export_folder_as_calyxplugin, inspect_calyxplugin_archive

   ok, msg = create_plugin_template(
       target_dir=r"C:\Temp\my_marker_plugin",
       plugin_id="dev.marker_notifier",
       name="Marker Notifier",
       author="Developer",
   )
   ```
2. Edit `plugin.json` to declare only required permissions from the 12 supported permissions (`overlay_toast`, `config_storage`, `hotkeys`, `broadcast_events`, `slobs_control`, `audio_ducking`, `peer_chat`, `network`, `chat_read`, `chat_send`, `channel_points`, `bits`) and implement `CalyxPluginBase.on_load(self, api)` / `create_widget(self, parent)` in `main.py`.
3. Package the folder into a SHA-256 checksummed `.calyxplugin` archive and inspect it:
   ```python
   ok, out_msg = export_folder_as_calyxplugin(
       r"C:\Temp\my_marker_plugin",
       r"C:\Temp\my_marker_plugin.calyxplugin",
   )
   valid, manifest, inspect_msg = inspect_calyxplugin_archive(r"C:\Temp\my_marker_plugin.calyxplugin")
   ```
4. Drag-and-drop `my_marker_plugin.calyxplugin` onto `SettingsWindow` (or click Install in `PluginsTab`), review requested permissions in `PluginPermissionDialog`, and approve installation.

**Expected Outcome:**
- `export_folder_as_calyxplugin` generates `MANIFEST.sha256` inside the ZIP archive.
- `PluginManager.install_calyxplugin` extracts files into `%APPDATA%\StreamerCalyx\plugins\dev.marker_notifier`, enables the plugin in `plugin_state.json`, mounts any returned `QWidget` in the sidebar, and isolates runtime exceptions through `PluginManager.plugin_error`.

---

### 2.6 Tutorial 6: Bundling Diagnostics and Tracking Issues in `calyx_bot.db`

**Prerequisites:**
- Access to `%APPDATA%\StreamerCalyx\` for desktop logs (`debug.txt`, `crash_log.txt`, `updater_log.txt`, `audio_diagnostic.txt`).
- Companion `calyx-support-bot` service initialized with `calyx_bot.db` (see [API_GUIDE_B.md](API_GUIDE_B.md)).

**Steps:**
1. Generate a sanitized diagnostic bundle and v4.0 telemetry snapshot from `diagnostics.py`:
   ```python
   from diagnostics import bundle_logs, build_support_bot_telemetry

   bundle_path, bundle_text = bundle_logs(overlay_app=overlay)
   telemetry = build_support_bot_telemetry(overlay_app=overlay)
   ```
2. Open `BugReportDialog` (from **System** or **Logs** tab) to compose title, description, and reproduction steps, or submit a structured payload to the companion Support Bot FastAPI bridge (`POST http://127.0.0.1:8000/api/submit-report`, documented in [API_GUIDE_B.md](API_GUIDE_B.md)).
3. Query `calyx_bot.db` in read-only mode to inspect tracked issue threads (`issue_threads`) and pattern-matching rules (`known_issues`):
   ```python
   import sqlite3

   conn = sqlite3.connect("file:calyx_bot.db?mode=ro", uri=True)
   threads = conn.execute("SELECT issue_number, title, status, last_comment_id FROM issue_threads").fetchall()
   patterns = conn.execute("SELECT title, error_pattern, target_version FROM known_issues").fetchall()
   ```

**Expected Outcome:**
- `bundle_logs` strips `%USERPROFILE%` paths (`C:\Users\<User>`) and redacts OAuth/token strings, producing `bug_report_bundle.txt` (up to trailing 200 lines per log) and `telemetry_report.json` (`schema_version: "4.0"`).
- `calyx_bot.db` maintains 1:1 mappings between GitHub issue numbers (`issue_threads.issue_number`) and Discord forum threads (`discord_thread_id`), using `last_comment_id` for outbound comment polling ([ADR-001](adr/ADR-001-outbound-polling-vs-webhooks.md)).

---

## 3. Examples

### 3.1 Twitch Helix Commands and EventSub WebSocket Payloads

#### Create Stream Marker (`POST https://api.twitch.tv/helix/streams/markers`)
```bash
curl -X POST "https://api.twitch.tv/helix/streams/markers" \
  -H "Client-ID: YOUR_TWITCH_CLIENT_ID" \
  -H "Authorization: Bearer YOUR_TWITCH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"user_id": "12345678", "description": "🔥 Pure Hype Explosion [VALORANT]"}'
```

**Success (`200 OK`):**
```json
{
  "data": [
    {
      "id": "marker_id_123",
      "created_at": "2026-11-23T20:15:30Z",
      "description": "🔥 Pure Hype Explosion [VALORANT]",
      "position_seconds": 4812
    }
  ]
}
```
*`TwitchCommandWorker.result_signal` emits:* `("Stream Marker created at 4812s!", True)`

**Error Responses Mapped by `TwitchCommandWorker`:**
- **`401 Unauthorized`** (expired token):
  ```json
  {"error": "Unauthorized", "status": 401, "message": "Invalid OAuth token"}
  ```
  *Emitted signal:* `("Twitch authorization token expired. Please re-link your Twitch account in Settings.", False)`
- **`403 Forbidden`** (account lacks Broadcaster/Moderator permissions):
  ```json
  {"error": "Forbidden", "status": 403, "message": "The user is not a moderator."}
  ```
  *Emitted signal:* `("Twitch permission denied (403): Your account must be a Moderator or Broadcaster in 'mychannel'.", False)`
- **`404 Not Found`** (stream offline during `/marker`):
  ```json
  {"error": "Not Found", "status": 404, "message": "The stream is not live."}
  ```
  *Emitted signal:* `("Cannot create marker: Stream is not currently live (broadcaster is offline).", False)`
- **`429 Too Many Requests`** (announcement/shoutout cooldown):
  ```json
  {"error": "Too Many Requests", "status": 429, "message": "You have sent too many requests."}
  ```
  *Emitted signal (for `/shoutout`):* `("Twitch Shoutout Cooldown (429): Twitch enforces a strict 2-minute cooldown between shoutouts (and 60 minutes for the same user).", False)`

#### EventSub WebSocket Reconnect + Normalized Chat Command (`twitch_eventsub.py`)
Incoming `session_reconnect` frame handled by `TwitchEventSubClient`:
```json
{
  "metadata": {
    "message_id": "84c1e79a-2a4b-4c13-ba0b-4312293e97bd",
    "message_type": "session_reconnect",
    "message_timestamp": "2026-11-23T20:20:00.123456Z"
  },
  "payload": {
    "session": {
      "id": "AQoQexAWVYKSTIu4ec_2VAxyuhAB",
      "status": "reconnecting",
      "reconnect_url": "wss://eventsub.wss.twitch.tv/ws?keepalive_timeout_seconds=10&..."
    }
  }
}
```

Normalized `chat_message_received` signal payload emitted by `TwitchEventSubClient`:
```json
{
  "platform": "twitch",
  "channel": "mychannel",
  "username": "vip_viewer",
  "display_name": "VIP_Viewer",
  "user_id": "99887766",
  "message": "!clip boss fight",
  "command": "!clip",
  "args": ["boss", "fight"],
  "raw_args": "boss fight",
  "is_broadcaster": false,
  "is_mod": false,
  "is_sub": true,
  "message_id": "msg-uuid-01",
  "timestamp": "2026-11-23T20:21:05Z"
}
```

---

### 3.2 Audio Prosody Telemetry and Auto-Clip Peak Payloads

#### `dsp_telemetry_updated` Signal Payload (`auto_clip_engine.py`)
```json
{
  "f0_hz": 248.5,
  "f0_ratio": 1.46,
  "pitch_baseline": 170.2,
  "laughter_cadence": 0.44,
  "banter_cadence": 0.12,
  "vocal_vad": true,
  "vocal_ratio": 0.71,
  "subbass_ratio": 0.18,
  "thump_rejected": false,
  "crest_factor": 4.2,
  "last_reaction": "😂 Hysterical Laughter Fit",
  "level": 0.84,
  "vad_confidence": 0.91,
  "composite_hype": 0.76
}
```

#### `marker_triggered` Signal Payload & `reaction_history.json` Entry
```json
{
  "position_seconds": 3624,
  "timestamp_str": "01:00:24",
  "created_at": "2026-11-23T20:30:12",
  "clip_range_str": "59:44 – 1:00:44 (40s pre / 20s post)",
  "clip_start_sec": 3584,
  "clip_end_sec": 3644,
  "level": 0.892,
  "baseline": 0.35,
  "threshold": 0.65,
  "description": "Auto-Clip/Markers",
  "reaction_icon": "😂",
  "reaction_label": "Hysterical Laughter Fit",
  "reaction_slug": "Hysterical_Laughter_Fit",
  "f0_hz": 248.5,
  "f0_ratio": 1.46,
  "laughter_cadence": 0.44,
  "formatted_marker": "😂 Hysterical_Laughter_Fit [Minecraft]"
}
```

---

### 3.3 Multi-Platform Gateway PKCE Dispatch and Errors

#### Kick OAuth Token Exchange (`POST https://id.kick.com/oauth/token`)
```bash
curl -X POST "https://id.kick.com/oauth/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "grant_type=authorization_code" \
  -d "client_id=YOUR_KICK_CLIENT_ID" \
  -d "client_secret=YOUR_KICK_CLIENT_SECRET" \
  -d "redirect_uri=http://127.0.0.1:17565/callback" \
  -d "code_verifier=YOUR_PKCE_VERIFIER" \
  -d "code=YOUR_AUTH_CODE"
```

#### `dispatch_logged` Signal Payload (Success + Partial Failure)
```json
{
  "timestamp": "20:35:10",
  "event_type": "marker",
  "summary": "Boss Phase 3 Clear",
  "results": {
    "twitch": {
      "ok": true,
      "message": "Dispatched /marker 'Boss Phase 3 Clear'"
    },
    "youtube": {
      "ok": true,
      "message": "Saved VOD marker @ 01:12:40 + posted Live Chat"
    },
    "kick": {
      "ok": false,
      "message": "Kick chat HTTP 401: Unauthorized"
    }
  }
}
```

#### YouTube Health Check Error (`check_youtube_health_sync`)
When `yt_access_token` is expired and refresh fails or YouTube returns HTTP `401`:
```json
{
  "ok": false,
  "status": "error",
  "message": "YouTube HTTP 401"
}
```

---

### 3.4 Streamlabs Desktop JSON-RPC 2.0 Requests and Errors

#### Request: Switch Active Scene (`ScenesService.makeSceneActive`)
```json
{
  "jsonrpc": "2.0",
  "id": 14,
  "method": "makeSceneActive",
  "params": {
    "resource": "ScenesService",
    "args": ["scene_a1b2c3d4"]
  }
}
```

**Success (`200` / JSON-RPC Result):**
```json
{
  "jsonrpc": "2.0",
  "id": 14,
  "result": true
}
```

#### Incoming Event Notification (`audioSourceUpdated`)
```json
{
  "jsonrpc": "2.0",
  "result": {
    "_type": "EVENT",
    "resourceId": "AudioService.audioSourceUpdated",
    "data": {
      "sourceId": "wasapi_input_capture_123",
      "name": "Mic/Aux",
      "muted": true,
      "fader": {
        "deflection": 0.78
      }
    }
  }
}
```

**JSON-RPC Error / Auth Rejection:**
```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "error": {
    "code": -32600,
    "message": "Invalid token"
  }
}
```
*Client behavior:* Logs error via `log_debug`, returns `None` from `_call_rpc_pipe` / `_call_rpc_ws`, and aborts `"remote"` WebSocket handshake if `TcpServerService.auth` does not return `True`.

---

### 3.5 Stream Director WebRTC, LAN Bridges, Bouncer and Spam Guard Payloads

#### WebRTC Client Handshake -> Host Approval (`webrtc_p2p.py`)
Client -> Host (`HANDSHAKE`):
```json
{
  "type": "HANDSHAKE",
  "passkey": "DIR-8K4P-2M9X",
  "twitch_user": "cohost_mod",
  "twitch_token": "YOUR_TWITCH_TOKEN"
}
```

Host -> Client (`HANDSHAKE_OK` vs. `HANDSHAKE_FAIL`):
```json
{
  "type": "HANDSHAKE_OK",
  "user": "cohost_mod",
  "state": {
    "active_scene": "In-Game",
    "recording_status": "offline",
    "permissions": {
      "full_control": false,
      "allowed_scenes": ["In-Game", "BRB"],
      "allowed_audio_mutes": ["Mic"],
      "allowed_audio_volume": ["Music"],
      "allow_soundboard": true,
      "allow_recording_control": false
    }
  }
}
```
```json
{
  "type": "HANDSHAKE_FAIL",
  "reason": "Invalid or expired Passkey"
}
```

#### `BouncerValidator.validate_command` Return Examples (`director_security.py`)
- **Valid `SET_VOLUME` command:** `(True, "OK", {"action": "SET_VOLUME", "target": "Music", "volume": 0.65})`
- **Blocked unauthorized action (`TOGGLE_RECORDING` without `allow_recording_control`):** `(False, "Denied: Recording control permission denied", None)`
- **Rate limit exceeded (`> 35` commands in `1.0 s`):** `(False, "Rate limit exceeded (35 req/sec)", None)`

#### Soundboard LAN Bridge Request & `SoundboardSpamGuard` Rejection (`soundboard_lan_bridge.py`, `soundboard_spam_guard.py`)
Client -> Server (`ws://192.168.1.50:59651`):
```json
{
  "action": "PLAY_SOUND",
  "clip_id": "cue-airhorn",
  "user": "director_dock"
}
```

Server -> Client (`SPAM_WARNING` on Strike 1 vs. Strike 3 Lockout):
```json
{
  "type": "SPAM_WARNING",
  "message": "⚠️ Anti-Spam Warning: Slow down! You're clicking too fast. (Cooldown: 5s)",
  "cooldown": 5.0,
  "strikes": 1
}
```
```json
{
  "type": "SPAM_WARNING",
  "message": "🚨 SPAM DETECTED: SandMan Troll Shield Activated! Loud Alarm Buzzer Sounded (Locked for 30s).",
  "cooldown": 30.0,
  "strikes": 3
}
```

---

### 3.6 Plugin SDK (`CalyxPluginBase`, `CalyxAPI` and `plugin.json`)

#### `plugin.json` Manifest
```json
{
  "id": "dev.marker_notifier",
  "name": "Marker Notifier",
  "version": "1.0.0",
  "author": "Developer",
  "description": "Echoes Auto-Clip markers to chat and persists marker count.",
  "category": "STREAM TOOLS",
  "icon": "📌",
  "permissions": ["overlay_toast", "config_storage", "broadcast_events", "chat_send"],
  "entry": "main.py"
}
```

#### `main.py` Implementation + Permission Denial Behavior
```python
from plugin_engine import CalyxPluginBase, CalyxAPI


class MarkerNotifierPlugin(CalyxPluginBase):
    def on_load(self, api: CalyxAPI) -> None:
        self.api = api
        cfg = api.get_config({"count": 0})

        # Attempting register_hotkey without "hotkeys" in permissions:
        # CalyxAPI does NOT raise PermissionError; it logs denial and returns False.
        hk_ok = api.register_hotkey("ctrl+shift+m", lambda: None)  # -> False

        def on_marker(payload: dict) -> None:
            cfg["count"] = cfg.get("count", 0) + 1
            api.save_config(cfg)
            api.show_overlay_toast(f"Marker #{cfg['count']}: {payload.get('label', '')}", True)
            api.send_chat_message(f"Clip marker logged: {payload.get('description', '')}", platform="twitch")

        api.on_event("marker_created", on_marker)
```

---

### 3.7 Support Telemetry Bundle and Companion Bridge Submission

#### `telemetry_report.json` Generated by `diagnostics.write_support_bot_telemetry`
```json
{
  "schema_version": "4.0",
  "generated_at": "2026-11-23T20:45:00",
  "app": {
    "version": "4.0.0-beta.1",
    "commit": "f4d05fb",
    "update_channel": "beta",
    "frozen": true
  },
  "environment": {
    "os": "Windows-11-10.0.26100-SP0",
    "python": "3.12.0",
    "pyqt6": "6.7.1",
    "vcredist": "Installed (msvcp140.dll present)"
  },
  "modes": {
    "streamer_mode": true,
    "dpi_mode": "system",
    "theme_preference": "dark",
    "setup_wizard_completed": true
  },
  "monitors": [
    {"index": 0, "width": 2560, "height": 1440, "x": 0, "y": 0, "dpr": 1.0, "primary": true}
  ],
  "audio": {
    "input_device": "VoiceMeeter Out B3 (VB-Audio VoiceMeeter VAIO)",
    "input_gain": 1.0,
    "output_device": "Speakers (Realtek High Definition Audio)",
    "master_volume": 0.85
  },
  "active_hotkeys_count": 4,
  "has_crash_log": false
}
```

#### Companion Support Bot Bridge Health Check (`GET /health` — [API_GUIDE_B.md](API_GUIDE_B.md))
```bash
curl -X GET "http://127.0.0.1:8000/health"
```
**Success (`200 OK`):**
```json
{
  "status": "healthy",
  "discord_ready": true,
  "github_configured": true,
  "gemini_configured": true,
  "repository": "thawizanator/streamer-calyx"
}
```

> **Note (Desktop Bug Submission Drift):** In this `4.0.0-beta.1` desktop snapshot, `BugReportDialog` (`bug_report_dialog.py`) generates `bug_report_bundle.txt` + `telemetry_report.json` locally and opens `https://github.com/thawizanator/streamer-calyx/issues/new` in the user's browser rather than sending an HTTP `POST /api/submit-report` request with `X-Calyx-Secret` directly. See [API_GUIDE_B.md](API_GUIDE_B.md) and [ADR-004](adr/ADR-004-centralized-api-bridge-security.md) for the companion FastAPI bridge service specification.

---

## 4. Glossary

| Term | Definition |
|---|---|
| **AppUserModelID** | Windows taskbar identity string (`thawizanator.streamercalyx.app.{CURRENT_VERSION}`) registered via `shell32.SetCurrentProcessExplicitAppUserModelID`. |
| **Auto-Clip** | `AutoClipEngine` 20 Hz vocal-prosody detector that triggers stream markers, replay buffer saves, overlay flashes, and audio chimes without saving raw audio files. |
| **Banter Cadence** | Envelope modulation energy measured across `6.0 < f <= 10.0 Hz` over a 2.0-second (`40`-frame) buffer to identify rapid conversational bursts. |
| **BouncerValidator** | Zero-trust command firewall (`director_security.py`) enforcing `35` req/s rate limits, a 10-action allowlist, global scene/audio whitelists, and per-user permissions. |
| **CalyxAPI** | Sandboxed capability facade passed into `CalyxPluginBase.on_load(api)` that checks the plugin's declared `permissions` before invoking host services. |
| **calyx_bot.db** | Root-folder SQLite 3 database storing `issue_threads` (GitHub–Discord sync state) and `known_issues` (automated diagnostic match rules). |
| **Chronos** | Live stream timer engine (`chronos_engine.py`) supporting `count_up`, `count_down`, `countdown_to_date`, and `countup_from_date` written to `obs_timer.txt`. |
| **Clip Vault** | `ClipVaultManager` (`clip_vault.py`) file watcher (`1200 ms` debounce) that matches saved `.mp4`/`.mkv`/`.mov`/`.flv` replays to `reaction_history.json` within `±90.0 s` and exports YouTube/EDL/CSV markers. |
| **Composite Hype** | Weighted `[0.0, 1.0]` hype score combining loudness (`w_vol`), VAD confidence (`w_vad`), pitch inflection (`w_pit`), and laughter cadence (`w_lgh`) during voiced non-thump frames. |
| **Crest Factor** | Ratio `peak_raw / max(rms_raw, 1e-5)` clamped to `[1.0, 12.0]`; values `>= 5.2` with `f0_ratio >= 1.35` classify sharp gasps/shocks. |
| **Cycler** | Rotating text and Trivia Q&A scheduler (`cycler_engine.py`) alternating Question and Answer phases in `obs_text_cycler.txt`. |
| **De-Orbit Sequence** | Automated end-of-stream shutdown countdown (`deorbit_engine.py`, `>= 5 s`) that switches to an outro scene, starts credits cycler, mutes mics, and stops SLOBS streaming unless aborted. |
| **Desk Thump Filter** | Spectral sub-bass gate in `AutoClipEngine` rejecting frames where `< 70 Hz` energy exceeds `0.72 - (0.35 * desk_thump_sensitivity)` while `80–3500 Hz` vocal ratio `< 0.35`. |
| **EventSub** | Twitch WebSocket push subscription transport (`wss://eventsub.wss.twitch.tv/ws`) for chat commands, Channel Points, and Bits. |
| **F0 (Fundamental Frequency)** | Vocal pitch in Hz (`80–550 Hz`) estimated via FFT autocorrelation in `AutoClipEngine` and normalized against `_pitch_baseline` (`f0_ratio`). |
| **IFTTT Rule Engine** | Event-action automation engine (`deorbit_engine.py`) linking 7 broadcast/audio triggers to 9 SLOBS, Twitch, overlay, soundboard, and moment actions. |
| **Laughter Cadence** | Envelope modulation energy measured across `4.2–6.0 Hz` over `16–40` frames to identify chuckles (`>= 0.20`) and hysterical laughter (`>= 0.38`). |
| **Moments Logger** | Offline production bookmark recorder (`moments_logger.py`) saving `T+HH:MM:SS` timestamps and active Win32 foreground window titles to `recording_moments.txt` / `.json`. |
| **Passkey** | Salted SHA-256 human-readable pairing credential (`DIR-XXXX-XXXX`, 32-char unambiguous alphabet) generated by `PasskeyManager`. |
| **PKCE (S256)** | Proof Key for Code Exchange (`code_verifier` + SHA-256 `code_challenge`) used by `YouTubeOAuthWorker` and `KickOAuthWorker` loopback servers. |
| **Prosody** | Acoustic vocal features (loudness, F0 pitch inflection, VAD confidence, laughter/banter cadence, crest factor) analyzed at 20 Hz without speech-to-text transcription. |
| **SandMan Spam Guard** | Progressive 3-strike rate limiter (`soundboard_spam_guard.py`) enforcing `5 s` -> `10 s` -> `30 s` cooldowns plus alarm buzzer triggers. |
| **Session Voice Anchor** | Persistent EMA vocal floor (`[0.25, 0.52]`, initial `0.35`) preventing quiet gameplay from lowering Auto-Clip thresholds into normal speech range. |
| **SLOBS Dual-Transport** | `StreamlabsClient` transport switching across Windows Named Pipe (`\\.\pipe\slobs`), LAN JSON-RPC WebSocket (`ws://{host}:59650/api/websocket`), and WebRTC P2P proxy. |
| **WebRTC Signaling Room** | Deterministic `ntfy` pub/sub topic `"hk_" + sha256("hk_director_sig:{channel}:{passkey}")[:24]` derived by `derive_signaling_room`. |
| **XInput Chord** | Canonicalized multi-button hotkey string sorted by `BUTTON_PRIORITY` (e.g., `"LB+RB+A"`) polled at ~60 Hz via Win32 XInput and `GetAsyncKeyState`. |

---

## 5. Itemized Guide (Class, Endpoint and Operation Index)

This Javadoc-style index maps every public module, class, top-level utility, network/IPC endpoint, and database table to its full specification in Section 6.

### 5.1 Core Lifecycle, Overlays, Diagnostics, Updater and Themes

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`RedBorderOverlay` + lifecycle helpers](#mainpy) | `main.py` | Local desktop / Windows HKCU | Primary overlay window, single-instance lock, DPI setup, tray menu, hotkey & engine orchestrator |
| [`HotkeySignaler`](#mainpy) | `main.py` | Local Qt signal bridge | Marshals global hotkey integer IDs onto the Qt main thread |
| [`HUDToastNotification`](#mainpy) | `main.py` | Local HUD (`streamer_mode`) | Translucent click-through alert toast with 4-second auto-fade |
| [`TextInputOverlay` / `StandardInputModal`](#mainpy) | `main.py` | Local UI prompt | In-game translucent input overlay and desktop modal for Twitch macro arguments |
| [`IdentificationOverlay`](#mainpy) | `main.py` | Local display ID | 3-second full-monitor overlay displaying `MONITOR #N` |
| [`UpdateCheckWorker` / `DownloadWorker` / version helpers](#updaterpy) | `updater.py` | Public GitHub API (`User-Agent: StreamerCalyx`) | Stable/Beta GitHub release checker, streaming `.exe` downloader, and detached PS1 updater |
| [`LoadingSplashScreen` / `LoadingSpinner`](#splash_screenpy) | `splash_screen.py` | Local Qt GUI | High-DPI frameless splash screen enforcing 5.0 s minimum display and 600 ms fade |
| [`SetupWizardDialog`](#setup_wizardpy) | `setup_wizard.py` | Local Qt GUI | 4-step first-run onboarding wizard (mode, monitor, audio devices, SLOBS check) |
| [Logging & crash handler APIs](#debug_loggerpy) | `debug_logger.py` | Local `%APPDATA%\StreamerCalyx\logs` | Daily log rotation, 7-day retention, `debug.txt` mirroring, and unhandled crash capture |
| [System telemetry & log bundler](#diagnosticspy) | `diagnostics.py` | Local sanitized output | VC++ runtime probe, path/token redaction, `bug_report_bundle.txt`, and v4.0 JSON telemetry |
| [`BugReportDialog` / `CollectedInfoDialog`](#bug_report_dialogpy) | `bug_report_dialog.py` | Local bundle + GitHub browser URL | Collects reproduction steps, previews telemetry, bundles logs, and opens GitHub New Issue |
| [`BetaTelemetryDialog` / `UIActionTelemetryFilter`](#beta_telemetry_dialogpy) | `beta_telemetry_dialog.py` | Local `UI_ACTION` log | Beta privacy disclosure gate and process-local button/combo click logger |
| [`MomentsLogger` / `get_active_window_title`](#moments_loggerpy) | `moments_logger.py` | Win32 foreground window title | Records `T+HH:MM:SS` production bookmarks to `recording_moments.txt` / `.json` |
| [`ContextHelpDialog` / `ContextHelpFilter` / `load_context_help_db`](#context_helppy) | `context_help.py` | Local `Shift + Right-Click` | Contextual help inspector walking widget hierarchies against `context_help.json` |
| [Theme & Windows DWM helpers](#theme_managerpy) | `theme_manager.py` | Windows `AppsUseLightTheme` + `dwmapi` | Light/Dark/System QPalette/QSS generator, icon synthesizer, and dark titlebar toggle |

### 5.2 Audio Diagnostics, Auto-Clip Engine and Clip Vault

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`AutoClipEngine`](#auto_clip_enginepy) | `auto_clip_engine.py` | Local audio input (`streamer_mode` / creator) | 20 Hz NumPy DSP prosody analyzer, dual-baseline calibration, 8-zone classifier, and trigger engine |
| [`AutoClipTab` / `EventLogFilterDialog` / meters](#autoclip_tabpy) | `autoclip_tab.py` | Local Qt GUI | Live 4-zone VU meter, 20 Hz prosody LED bars (`SegmentedBarWidget`, `DiscordVUMeterWidget`), history, and tuning UI |
| [`AudioDiagnosticsDialog` / `DiagSegmentedBar` / `MiniVUMeter`](#audio_diagnosticspy) | `audio_diagnostics.py` | Local audio tap / standalone | 15s–5m live calibration suite measuring ambient floor, speech anchor, `F0`, and thump rate |
| [`AudioTab`](#audio_tabpy) | `audio_tab.py` | Local Qt GUI | Master audio input/output device routing and gain/volume sync tab |
| [`ClipVaultManager` / `ClipPreviewWidget`](#clip_vaultpy) | `clip_vault.py` | Local replay directory | `QFileSystemWatcher` replay matcher (`±90 s`), auto-renamer, previewer, and YouTube/EDL/CSV exporter |

### 5.3 Soundboard Engine, Spam Guard and LAN Bridge

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`SoundboardEngine` / `SoundClip` / starter synthesizer](#soundboard_enginepy) | `soundboard_engine.py` | Local `QMediaPlayer` + `keyboard` | Thread-safe polyphonic/exclusive audio deck, hotkey hooks, and 44.1 kHz `.wav` starter synthesizer |
| [`SoundboardSpamGuard`](#soundboard_spam_guardpy) | `soundboard_spam_guard.py` | Per-user sliding window | 3-strike anti-spam shield (`5 s` -> `10 s` -> `30 s` lockout + alarm trigger) with 30 s strike decay |
| [`SoundboardLANServer` / `SoundboardLANClient`](#soundboard_lan_bridgepy) | `soundboard_lan_bridge.py` (`ws://*:59651`) | Unencrypted LAN WebSocket (no auth) | Real-time clip list and playback sync bridge between Streamer PC and Director PCs |
| [`SoundboardTab` / `SoundCardWidget` / `SoundClipDialog` / `HotkeyRecordLineEdit`](#soundboard_tabpy) | `soundboard_tab.py` | Local Qt GUI | 2-column soundboard deck UI, clip editor modal, live preview, and hotkey capture widget |

### 5.4 Twitch, Multi-Platform Gateway and Streamlabs Desktop Protocols

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`TwitchCommandWorker` / `safe_log`](#twitch_workerpy) | `twitch_worker.py` (HTTPS Helix) | `Bearer` + `Client-ID` | Async `QThread` worker dispatching Twitch markers, announcements, shoutouts, and chat messages |
| [`TwitchEventSubClient` / `is_monetized_broadcaster` / `parse_chat_command`](#twitch_eventsubpy) | `twitch_eventsub.py` (`wss://eventsub.wss.twitch.tv/ws`) | `Bearer` + `Client-ID` (tier-gated) | Persistent EventSub WebSocket client normalizing chat `!commands`, Channel Points, and Bits |
| [`MultiPlatformGateway` / `YouTubeOAuthWorker` / `KickOAuthWorker` / public helpers](#platform_gatewaypy) | `platform_gateway.py` | PKCE OAuth 2.0 (`17564`/`17565`) + Webhook | Concurrent Twitch/YouTube/Kick dispatcher, 20 s YouTube health watchdog, and VOD marker logger |
| [`MultiPlatformGatewayTab`](#gateway_tabpy) | `gateway_tab.py` | Local Qt GUI | Multi-platform OAuth, dry-run toggle, Kick metadata sync, and manual dispatch console |
| [`StreamlabsClient` / `get_streamlabs_client`](#streamlabs_clientpy) | `streamlabs_client.py` (Named Pipe / WS / WebRTC) | Local pipe or SLOBS API token | Singleton SLOBS client for scenes, source visibility, audio faders/mutes, streaming, recording, and replays |

### 5.5 Settings Hub UI and OAuth Loopback Classes

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`SettingsWindow` / `TabsAdapter` / core tabs (`MainTab`, `MonitorTab`, `AlertOverlayTab`, `TwitchTab`, `SystemTab`)](#settings_uipy) | `settings_ui.py` | Local Qt GUI + Twitch OAuth | 18-page sidebar Settings Hub, hotkey recorder, DPI clamping, and dynamic plugin page host |
| [`TwitchAuthHandler` / `ReusableHTTPServer` / `TwitchAuthWorker` / Helix user helpers](#settings_uipy) | `settings_ui.py` (`http://localhost:17563`) | Implicit Grant (`response_type=token`) | Two-stage HTML/JS fragment loopback server capturing Twitch OAuth tokens and resolving user/tier |
| [`AboutTab`](#about_tabpy) | `about_tab.py` | Local Qt GUI | Version specifications card, release ledger launcher, and community/tip links |
| [`LogsTab`](#logs_tabpy) | `logs_tab.py` | Local `%APPDATA%\StreamerCalyx\logs` | Trailing-600-line log viewer, clipboard exporter, 7-day pruner, and diagnostics modal launcher |

### 5.6 Stream Director, Security, LAN Video and WebRTC P2P

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`PasskeyManager` / `BouncerValidator`](#director_securitypy) | `director_security.py` | Salted SHA-256 + per-user profiles | `DIR-XXXX-XXXX` passkey crypto, 35 req/s rate limiter, action allowlist, and command sanitizer |
| [`LANVideoServer` / `LANVideoClient`](#lan_video_bridgepy) | `lan_video_bridge.py` (`ws://*:59652`) | Unencrypted LAN WebSocket (no auth) | Captures QCamera/SLOBS HWND/Monitor frames and streams binary `640x360` JPEGs |
| [`WebRTCManager` / `open_resilient` / `derive_signaling_room`](#webrtc_p2ppy) | `webrtc_p2p.py` (`ntfy` + Google STUN) | Passkey handshake + DTLS-SRTP | Non-trickle `aiortc` DataChannel (`stream-director`) host/client transport with 5 s heartbeats |
| [`DirectorPanelWindow` / deck widgets (`SceneCardButton`, `AudioMuteButton`, `ViewToggleButton`, `SmoothSlider`, `VolumeFaderWidget`, `DirectorSoundboardDeck`)](#director_panelpy) | `director_panel.py` | Local SLOBS or P2P WebRTC | Always-on-top horizontal/vertical floating director dock with scene-scoped audio/views |
| [`DirectorTab` / config dialogs (`NoScrollComboBox`, `SceneHotkeyEditDialog`, `GlobalSceneHotkeyEditDialog`, `SceneEditDialog`, `AudioEditDialog`) / helpers](#director_tabpy) | `director_tab.py` | Local `director_permissions.json` | Orchestrates Host vs. LAN vs. WebRTC Client director modes, pools, permission matrix, and Chromium preview |

### 5.7 Input, Hotkeys, Chronos, Cycler, De-Orbit and Launchpad

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`InputManager` / `PeripheralWorker` / `XINPUT_GAMEPAD` / `XINPUT_STATE` / `normalize_chord`](#input_managerpy) | `input_manager.py` | Win32 `XInput` + `GetAsyncKeyState` + `keyboard` | 60 Hz peripheral poller, 30 action definitions, chord priority sorting, and hold-threshold detection |
| [`HotkeysTab` / `ControllerVisualizerWidget` / `ShortcutRecordDialog` / `HotkeyCardWidget`](#hotkey_tabpy) | `hotkey_tab.py` | Local Qt GUI | Expandable hotkey accordion UI, live 4-slot XInput visualizer, and conflict-checked chord recorder |
| [`ChronosEngine` / `ChronosMode` / `ChronosState`](#chronos_enginepy) | `chronos_engine.py` | Local `obs_timer.txt` | 4-mode 1 Hz stream timer broadcasting formatted text to OBS/SLOBS Text sources |
| [`ChronosTab`](#chronos_tabpy) | `chronos_tab.py` | Local Qt GUI | Live timer HUD, stacked mode settings, quick time adjustment buttons, and file sync UI |
| [`CyclerEngine` / `CyclerMode` / `CyclerState`](#cycler_enginepy) | `cycler_engine.py` | Local `obs_text_cycler.txt` | Sequential, Shuffle, and 2-phase Trivia Q&A text rotator with OBS file output |
| [`CyclerTab` / `EditItemDialog`](#cycler_tabpy) | `cycler_tab.py` | Local Qt GUI | Live `[QUESTION]`/`[ANSWER]` deck, item editor, `.txt` import/export, and timing settings |
| [`IFTTTRuleEngine` / `DeOrbitSequenceEngine`](#deorbit_enginepy) | `deorbit_engine.py` | Local SLOBS + Twitch + Engines | 7-trigger/9-action IFTTT router and abortable end-of-stream De-Orbit shutdown countdown |
| [`StreamLaunchTab` / `IFTTTRulesDialog`](#stream_launch_tabpy) | `stream_launch_tab.py` | Local Qt GUI | Mission Control launchpad (4 s telemetry poll), pre-flight checklist, IFTTT editor, and De-Orbit abort bar |

### 5.8 Plugin Architecture, Built-in Plugins, Agent Dev, Build and Tests

| Component / Operation | Module / Transport | Auth / Scope / Permission | One-Line Description |
|---|---|---|---|
| [`CalyxPluginBase` / `CalyxAPI` / `PluginManager` / archive helpers](#plugin_enginepy) | `plugin_engine.py` | 12-permission sandbox + SHA-256 ZIP | Modular plugin lifecycle manager, `.calyxplugin` packager/validator, and event/command router |
| [6 Built-in Core Plugins (`EndingCreditsPlugin`, `TeleprompterPlugin`, `DevosSlotsPlugin`, `WebAlertsBridgePlugin`, `BackstagePeerChatPlugin`, `AudioDuckingPlugin`)](#builtin_pluginspy) | `builtin_plugins.py` | Declared per-plugin manifests | First-party plugins for rolling credits, teleprompter, slots, alert bridge, encrypted chat, and ducking |
| [`PluginsTab` / `PluginPermissionDialog`](#plugins_tabpy) | `plugins_tab.py` | Drag-and-drop + modal approval | 1-click plugin enable/uninstall manager, checksum/permission review dialog, and Dev Kit wizard |
| [`run_agent_dev` (Local Dev Launcher)](#agent_dev_launcherpy) | `agent_dev_launcher.py` | Local-only monkey-patcher | Injects `AgentDevJsonTab` and `AgentDevInspectorFilter` into `RedBorderOverlay` for live doc authoring |
| [`AgentDevWelcomeDialog` / `AgentDevTooltipModal` / `AgentDevInspectorFilter` / `AgentDevJsonTab` / helpers](#agent_dev_toolspy) | `agent_dev_tools.py` | `Ctrl+LShift+RightClick` | Local live editor syncing `context_help.json`, `tooltips_override.json`, and `help_docs.json` |
| [`run_step` / `main` (Master Release Pipeline)](#build_releasepy) | `build_release.py` | Local EV cert (`signtool.exe`) | 5-step PyInstaller (`onedir`+`onefile`), NSIS installer, DigiCert EV signing, and Desktop deploy script |
| [`run_tests` / `DummyOverlay` / `DummyMainWin` (Phase 13)](#test_phase13py) | `test_phase13.py` | Local `dry_run_mode = True` | Integration smoke test for `MultiPlatformGateway` obfuscation, health dry-run, and dispatches |
| [`run_tests` / `DummyOverlay` (Phase 14)](#test_phase14py) | `test_phase14.py` | Local `TemporaryDirectory` | Integration smoke test for 6 built-ins, chat crypto, `.calyxplugin` packaging, and crash isolation |

### 5.9 External HTTP, OAuth, WebSocket and IPC Endpoints

| Endpoint / Protocol Route | Direction / Transport | Auth / Scope Required | Source Module |
|---|---|---|---|
| `GET https://id.twitch.tv/oauth2/authorize` -> `http://localhost:17563/callback` | Browser OAuth Implicit Grant | `YOUR_TWITCH_CLIENT_ID` + 8 Twitch scopes | [`settings_ui.py`](#settings_uipy) |
| `GET https://id.twitch.tv/oauth2/validate` | Outbound HTTPS `GET` | `Authorization: OAuth <token>` | [`settings_ui.py`](#settings_uipy) |
| `GET https://api.twitch.tv/helix/users` | Outbound HTTPS `GET` | `Client-ID` + `Bearer` | [`settings_ui.py`](#settings_uipy), [`twitch_worker.py`](#twitch_workerpy) |
| `GET https://api.twitch.tv/helix/games` | Outbound HTTPS `GET` | `Client-ID` + `Bearer` | [`platform_gateway.py`](#platform_gatewaypy) |
| `PATCH https://api.twitch.tv/helix/channels` | Outbound HTTPS `PATCH` | `channel:manage:broadcast` | [`platform_gateway.py`](#platform_gatewaypy) |
| `POST https://api.twitch.tv/helix/streams/markers` | Outbound HTTPS `POST` | `channel:manage:broadcast` | [`twitch_worker.py`](#twitch_workerpy) |
| `POST https://api.twitch.tv/helix/chat/announcements` | Outbound HTTPS `POST` | `moderator:manage:announcements` | [`twitch_worker.py`](#twitch_workerpy) |
| `POST https://api.twitch.tv/helix/chat/shoutouts` | Outbound HTTPS `POST` | `moderator:manage:shoutouts` | [`twitch_worker.py`](#twitch_workerpy) |
| `POST https://api.twitch.tv/helix/chat/messages` | Outbound HTTPS `POST` | `user:write:chat` | [`twitch_worker.py`](#twitch_workerpy) |
| `POST https://api.twitch.tv/helix/eventsub/subscriptions` + `wss://eventsub.wss.twitch.tv/ws` | HTTPS + EventSub WebSocket | `user:read:chat` (+ `channel:read:redemptions`, `bits:read` if monetized) | [`twitch_eventsub.py`](#twitch_eventsubpy) |
| `GET https://accounts.google.com/o/oauth2/v2/auth` -> `POST https://oauth2.googleapis.com/token` | PKCE OAuth (`127.0.0.1:17564/callback`) | `youtube`, `youtube.force-ssl` | [`platform_gateway.py`](#platform_gatewaypy) |
| `GET/POST/PUT https://www.googleapis.com/youtube/v3/{channels,liveBroadcasts,liveStreams,liveChat/messages,videos}` | Outbound HTTPS REST | YouTube `Bearer` | [`platform_gateway.py`](#platform_gatewaypy) |
| `GET https://id.kick.com/oauth/authorize` -> `POST https://id.kick.com/oauth/token` | PKCE OAuth (`127.0.0.1:17565/callback`) | `user:read`, `channel:read`, `channel:write`, `chat:write` | [`platform_gateway.py`](#platform_gatewaypy) |
| `GET https://kick.com/api/v2/channels/{slug}` | Outbound HTTPS `GET` | Unauthenticated | [`platform_gateway.py`](#platform_gatewaypy) |
| `POST /api/v1/chat`, `PATCH /api/v1/channels` on `https://api.kick.com/public/v1/*` | Outbound HTTPS REST | Kick `Bearer` | [`platform_gateway.py`](#platform_gatewaypy) |
| `POST {kick_webhook_url}` | Outbound HTTPS Webhook | User-configured webhook URL | [`platform_gateway.py`](#platform_gatewaypy) |
| `\\.\pipe\slobs` & `ws://{host}:59650/api/websocket` | Named Pipe / WS JSON-RPC 2.0 | None (pipe) / `TcpServerService.auth` (WS) | [`streamlabs_client.py`](#streamlabs_clientpy) |
| `ws://{host}:59651` (`PLAY_SOUND`, `STOP_ALL`, `REQUEST_STATE`, `INIT_STATE`, `CLIPS_UPDATED`, `PLAYBACK_STATE`, `SPAM_WARNING`) | LAN `QWebSocket` | None (rate-limited by `SoundboardSpamGuard`) | [`soundboard_lan_bridge.py`](#soundboard_lan_bridgepy) |
| `ws://{host}:59652` (Binary JPEG frames) | LAN `QWebSocket` | None | [`lan_video_bridge.py`](#lan_video_bridgepy) |
| `POST`/`GET https://ntfy.{tedomum.fr,adminforge.de,sh}/{room}` + `stream-director` DataChannel | WebRTC P2P (`aiortc`) | `PasskeyManager` + `BouncerValidator` | [`webrtc_p2p.py`](#webrtc_p2ppy) |
| `GET https://api.github.com/repos/thawizanator/streamer-calyx/releases*` | Outbound HTTPS `GET` | Public (`User-Agent: StreamerCalyx`) | [`updater.py`](#updaterpy) |
| `GET http://127.0.0.1:8000/health` & `POST http://127.0.0.1:8000/api/submit-report` | Companion Support Bot API | Optional `X-Calyx-Secret` ([API_GUIDE_B.md](API_GUIDE_B.md)) | `calyx_bot.db` / [ADR-004](adr/ADR-004-centralized-api-bridge-security.md) |

### 5.10 Database Tables (`calyx_bot.db`)

| Table Name | Storage Engine | Primary Key | One-Line Description |
|---|---|---|---|
| [`issue_threads`](#691-sqlite-database-schema-calyx_botdb) | SQLite 3 (`calyx_bot.db`) | `issue_number` (`INTEGER`) | Maps GitHub issue numbers to Discord support threads, status, source, and `last_comment_id` sync cursor |
| [`known_issues`](#691-sqlite-database-schema-calyx_botdb) | SQLite 3 (`calyx_bot.db`) | `id` (`INTEGER AUTOINCREMENT`) | Automated diagnostic knowledge base matching log `error_pattern`s to root-cause `diagnosis` and `solution` |
| [`sqlite_sequence`](#691-sqlite-database-schema-calyx_botdb) | SQLite 3 (`calyx_bot.db`) | Internal (`name`) | SQLite system table tracking the `AUTOINCREMENT` sequence counter for `known_issues` |

---

## 6. API Reference (Modules, Protocols and Field Reference)

### 6.1 Core Lifecycle, Overlays, Diagnostics, Telemetry, Updater and Themes

#### main.py

**Purpose & Bootstrap Order:** Application entrypoint, Windows single-instance lock, DPI/AppUserModelID initialization, global hotkey/input orchestration, HUD overlays, system tray, and primary `RedBorderOverlay` window.
1. Reads `dpi_mode` via `get_initial_dpi_mode()` before Qt setup; on `win32` sets `SetProcessDpiAwarenessContext(c_void_p(-4))` (Per-Monitor V2) and `QT_QPA_PLATFORM="windows:dpiawareness=-1"`.
2. Sets Windows `AppUserModelID` (`thawizanator.streamercalyx.app.{CURRENT_VERSION}`).
3. Resolves `APP_DIR` (`%APPDATA%\StreamerCalyx`, auto-migrating legacy `%APPDATA%\ThaWizanator_Overlay`), calls `init_debug_logger(DEBUG_LOG_FILE, False)`, and installs `install_crash_handler()`.
4. `__main__` configures `PassThrough` DPI rounding, creates `QApplication`, installs `_SliderWheelGuard`, enforces `check_single_instance()`, shows `LoadingSplashScreen(splash_img, min_duration_sec=5.0)`, disables `quitOnLastWindowClosed`, and instantiates `RedBorderOverlay(app, splash=splash)`.

> **Note (Windows Autostart & `pythonw` Behavior):** `set_autostart_registry` writes `"StreamerCalyx"` in `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (removing legacy `"HotKeyOverlayAlert"`). Frozen executables register `"{sys.executable}"`, whereas source runs register `"{sys.executable}" "{os.path.abspath(sys.argv[0])}"` without rewriting to `pythonw.exe` (compare [ADR-002](adr/ADR-002-windowless-pythonw-stream-handling.md) for the companion bot).

- **Module Constants:** `APP_DIR`, `CONFIG_FILE` (`<APP_DIR>\config.json`), `DEBUG_LOG_FILE` (`<APP_DIR>\debug.txt`), `LOCAL_CONFIG_FILE`, `LOCK_FILE` (`<APP_DIR>\app.lock`); Win32 flags `SYNCHRONIZE = 0x00100000`, `PROCESS_QUERY_LIMITED_INFORMATION = 0x1000`, `STILL_ACTIVE = 259`, `HWND_TOPMOST = -1`, `SWP_NOACTIVATE = 0x0010`, `SWP_SHOWWINDOW = 0x0040`; default `twitch_client_id = "YOUR_TWITCH_CLIENT_ID"`, `twitch_redirect_uri = "http://localhost:17563"`; XOR cipher default `key = 140`; splash `min_duration_sec = 5.0`; `toggle_visibility` debounce `0.25 s`.
- **Classes & Signals:**
  - `HotkeySignaler(QObject)`: `trigger = pyqtSignal(int)`
  - `HUDToastNotification(QMainWindow)`: `__init__(self, message, is_success=True, target_screen=None)`, `start_fade_out(self)` (width `380–520 px`, `4000 ms` hold, `30 ms` fade steps `-0.08` down to `<= 0.05`).
  - `TextInputOverlay(QMainWindow)`: `__init__(self, command, parent_overlay)`, `showEvent(self, event)`, `submit(self)`, `mousePressEvent(self, event)`, `eventFilter(self, obj, event)`, `keyPressEvent(self, event)` (`maxLength = 140`, `500 px` card, `40 ms`/`120 ms` focus retries).
  - `StandardInputModal(QDialog)`: `__init__(self, command, parent_overlay)`, `showEvent(self, event)`, `submit(self)` (`450x200 px`, `maxLength = 140`).
  - `IdentificationOverlay(QMainWindow)`: `__init__(self, number, geometry, screen=None)` (auto-closes after `3000 ms`).
  - `RedBorderOverlay(QMainWindow)`: `__init__(self, app, splash=None)` — instantiates `ChronosEngine`, `CyclerEngine`, `SoundboardEngine`, `AutoClipEngine`, `MomentsLogger`, `IFTTTRuleEngine`, `DeOrbitSequenceEngine`, `MultiPlatformGateway`, `PluginManager`, `TwitchEventSubClient`, `InputManager`, `SettingsWindow`, and system tray.
    - Public methods: `show_beta_telemetry_dialog(self, force=False)`, `on_system_theme_changed(self)`, `load_settings(self)`, `save_settings(self)`, `set_streamer_mode(self, enabled)`, `set_content_creator_mode(self, enabled)`, `set_debug_mode(self, enabled)`, `set_update_settings(self, check_on_startup=None, auto_update=None, channel=None)`, `run_startup_update_check(self)`, `on_startup_update_found(self, latest_tag, release_url, download_url, notes)`, `on_bg_download_finished(self, downloaded_path, tag)`, `open_debug_log(self)`, `open_crash_log(self)`, `set_primary_hotkey_enabled(self, enabled)`, `set_start_on_boot(self, enabled)`, `rebind_activation_hotkey(self, new_hotkey=None)`, `rebind_twitch_macros(self)`, `log_manual_moment(self, description: str = "Manual Moment Bookmark", source: str = "Hotkey")`, `evaluate_macro_trigger(self, slot_index)`, `start_twitch_eventsub(self)`, `dispatch_twitch_call(self, command, argument)`, `show_hud_toast(self, message, is_success)`, `on_twitch_worker_result(self, message, is_success)`, `show_welcome_message(self)`, `update_flash_speed(self, name)`, `init_system_tray(self)`, `on_tray_activated(self, reason)`, `update_monitor_geometry(self, idx)`, `identify_monitors(self)`, `paintEvent(self, event)`, `toggle_visibility(self)`, `start_flash(self)`, `stop_flash(self)`, `process_flash_step(self)`, `flash_temporary_alert(self, duration_ms=1500, color=None)`, `open_settings(self)`, `close_application(self)`.
- **Top-Level Functions:** `get_initial_dpi_mode() -> str`, `get_app_directory() -> str`, `obfuscate(data_str, key=140) -> str`, `is_pid_running(pid: int) -> bool`, `check_single_instance() -> bool`, `set_autostart_registry(enable: bool) -> bool`, `is_autostart_registry_enabled() -> bool`.

#### updater.py

**Purpose & Protocol:** Checks GitHub Releases (`thawizanator/streamer-calyx`), compares prerelease-aware semantic versions, downloads `.exe` installers, and launches a hidden PowerShell replacement script (`apply_update.ps1`) for frozen PyInstaller builds.

- **Constants & URLs:** `CURRENT_VERSION = "4.0.0-beta.1"`, `BUILD_COMMIT = "f4d05fb"`, `BUILD_DATE = "2026-11-16"`, `GITHUB_REPO = "thawizanator/streamer-calyx"`, `API_URL = "https://api.github.com/repos/thawizanator/streamer-calyx/releases/latest"`, Beta URL `https://api.github.com/repos/thawizanator/streamer-calyx/releases?per_page=50`, `User-Agent: StreamerCalyx`, API timeout `10 s`, download timeout `30 s`, chunk `65536` bytes.
- **Classes & Signals:**
  - `UpdateCheckWorker(QThread)`: Signals `update_available(str, str, str, str)` `(latest_tag, release_url, download_url, release_notes)`, `up_to_date(str, str)` `(current_version, latest_channel_version)`, `check_error(str)`. `__init__(self, current_version=CURRENT_VERSION, channel="stable")`; `run(self)`.
  - `DownloadWorker(QThread)`: Signals `progress(int)`, `finished(str)`, `error(str)`. `__init__(self, download_url, target_path)`; `cancel(self)`, `run(self)`.
- **Top-Level Functions:** `get_build_commit() -> str`, `get_full_version_string() -> str`, `get_commit_url() -> str`, `get_clickable_version_html(color="#a1a1aa", underline=True) -> str`, `parse_version(v_str) -> tuple` (6-tuple where stable=`999`, `rc`=`3`, `beta`=`2`, `alpha`/`preview`/other=`1`, `dev`=`0`), `is_newer_version(latest_tag, current_ver=CURRENT_VERSION) -> bool`, `apply_update_and_restart(downloaded_exe, current_exe=None) -> tuple[bool, str]` (cleans `_PYI*`/`_MEI*`/`QT_*`/`QML2_*`/`PYTHONPATH`/`PYTHONHOME`, sets `PYINSTALLER_RESET_ENVIRONMENT=1`, deletes `app.lock`, retries `Move-Item` 15x1s; refuses source runs).

#### splash_screen.py

**Purpose:** High-DPI frameless startup splash screen with 60 FPS spinner, progress bar, minimum `5.0 s` display timer, and `600 ms` `OutCubic` fade-out.
- **Classes:**
  - `LoadingSpinner(QWidget)`: `__init__(self, size=20, parent=None)`, `paintEvent(self, event)` (`16 ms` tick, `+6°/tick`, `100°` arc).
  - `LoadingSplashScreen(QWidget)`: `__init__(self, image_path=None, min_duration_sec=5.0, target_width=680, target_height=425)`, `set_status(self, text: str, progress_pct: int = None)`, `finish_loading(self, callback=None)`, `paintEvent(self, event)` (`14.0 px` corner radius).
- **Top-Level Function:** `get_resource_path(relative_path: str) -> str`.

#### setup_wizard.py

**Purpose:** Phase 8.5 4-step First-Run Onboarding Wizard (`580x450`, min `540x420`) configuring `streamer_mode`, `target_monitor_index` (`2000 ms` flash test), audio input/output devices, and `StreamlabsClient` verification.
- **Class:** `SetupWizardDialog(QDialog)` — `__init__(self, settings_win, parent=None)`. Sets `overlay.setup_wizard_completed = True` and calls `overlay.save_settings()`.

#### debug_logger.py

**Purpose:** Daily rotating log subsystem (`%APPDATA%\StreamerCalyx\logs\debug_YYYYMMDD.txt`), 7-day pruning, `debug.txt` mirror, and unhandled exception/segfault capture (`crash_log.txt`).
- **Constants:** `max_days = 7`; always-logged categories `("SYSTEM", "DIRECTOR", "CRASH", "UPDATER", "HOTKEY", "LAN_SOUND_SERVER", "LAN_SOUND_CLIENT", "SOUNDBOARD", "WEBRTC", "HOST_BOUNCER", "BOUNCER", "AUTOCLIP", "UI_ACTION")`; Beta builds lock `DEBUG_MODE = True`; GUI crash dialogs suppressed when `STREAMER_CALYX_HEADLESS="1"` or `STREAMER_CALYX_TEST="1"`.
- **Top-Level Functions:** `is_beta_build() -> bool`, `get_logs_dir() -> str`, `prune_old_logs(max_days=7)`, `init_debug_logger(log_file_path, enabled=False)`, `set_debug_mode(enabled)`, `is_debug_mode() -> bool`, `get_debug_log_path()`, `get_mirror_log_path()`, `get_crash_log_path()`, `get_all_log_files() -> list[str]`, `log_debug(category, message)`, `write_crash_report(exctype, value, tb, thread_name=None)`, `install_crash_handler()`.

#### diagnostics.py

**Purpose:** Collects VC++ runtime (`msvcp140.dll`), monitor geometry, and audio device state; redacts `%USERPROFILE%` and OAuth/token strings; bundles trailing `200` lines of `crash_log.txt`, `debug.txt`, `updater_log.txt`, and `audio_diagnostic.txt` into `bug_report_bundle.txt`; and writes `telemetry_report.json` (`schema_version: "4.0"`).
- **Top-Level Functions:** `check_vcredist() -> str`, `get_system_info(overlay_app=None) -> dict`, `sanitize_text(text: str) -> str`, `bundle_logs(overlay_app=None, target_dir=None) -> tuple`, `build_support_bot_telemetry(overlay_app=None) -> dict`, `write_support_bot_telemetry(overlay_app=None, target_dir=None) -> str`.

#### bug_report_dialog.py

**Purpose:** Guided bug-report composer (`560x680`) and raw telemetry previewer (`CollectedInfoDialog`, `560x480`).
- **Classes:** `CollectedInfoDialog(QDialog)` (`__init__(self, parent=None, overlay_app=None)`), `BugReportDialog(QDialog)` (`__init__(self, parent=None, overlay_app=None)`).

> **Note (GitHub Browser Handoff vs. Support Bridge):** `BugReportDialog` opens `https://github.com/thawizanator/streamer-calyx/issues/new?title=...&body=...` (truncating `body` at `3400` / `3500` chars) and invokes `diagnostics.bundle_logs`, rather than calling `POST /api/submit-report` directly. See [API_GUIDE_B.md](API_GUIDE_B.md) and [ADR-004](adr/ADR-004-centralized-api-bridge-security.md) for the companion bridge contract.

#### beta_telemetry_dialog.py

**Purpose:** Beta privacy disclosure dialog (`620x520`) persisting `beta_telemetry_acknowledged` and process-local `UI_ACTION` click logger (no keylogging or audio recording).
- **Classes:** `UIActionTelemetryFilter(QObject)` (`__init__(self, parent=None)`, `eventFilter(self, watched, event)` logging `MouseButtonRelease` on `QAbstractButton` and `QComboBox`), `BetaTelemetryDialog(QDialog)` (`__init__(self, parent=None, overlay=None, force_view=False)`).
- **Top-Level Function:** `get_app_icon() -> QIcon`.

#### moments_logger.py

**Purpose:** Phase 9.2 offline production bookmark logger recording `T+HH:MM:SS` timestamps and active Win32 foreground window titles (`GetForegroundWindow` / `GetWindowTextW`, fallback `"Desktop"`) to `recording_moments.txt` and `recording_moments.json`.
- **Class:** `MomentsLogger(QObject)` — Signal `moment_logged = pyqtSignal(dict)`; `__init__(self, app_dir: str, parent=None)`, `reset_session(self)`, `log_moment(self, description: str = "Manual Moment Bookmark", source: str = "Hotkey") -> dict`.
- **Top-Level Function:** `get_active_window_title() -> str`.

#### context_help.py

**Purpose:** `Shift + Right-Click` "What is this?" contextual help inspector walking parent widgets (`QGroupBox`, labels, tooltips) and matching longest keywords in `CONTEXT_HELP_DB` merged with bundled and user `%APPDATA%\StreamerCalyx\context_help.json`.
- **Classes:** `ContextHelpDialog(QDialog)` (`__init__(self, title: str, body: str, section: str = "", parent=None)`, width `360–480 px`), `ContextHelpFilter(QObject)` (`__init__(self, settings_win)`, `eventFilter(self, obj, event)`).
- **Top-Level Function:** `load_context_help_db() -> dict`.

#### theme_manager.py

**Purpose:** Cross-Windows Light/Dark/System theme engine generating QSS-compatible 32x32 checkbox/chevron PNG assets in `%APPDATA%\StreamerCalyx\`, building `QPalette` + QSS (`#9146ff` accent), and calling `dwmapi.DwmSetWindowAttribute` (`DWMWA_USE_IMMERSIVE_DARK_MODE = 20`, fallback `19`).
- **Top-Level Functions:** `get_checkmark_icon_path() -> str`, `get_dropdown_arrow_path(theme: str = "dark", disabled: bool = False) -> str`, `detect_system_theme() -> str`, `get_effective_theme(preference: str = "system") -> str`, `get_secondary_text_color(theme: str) -> str`, `get_tertiary_text_color(theme: str) -> str`, `get_theme_palette(theme: str) -> QPalette`, `get_theme_stylesheet(theme: str) -> str`, `set_window_immersive_dark_mode(hwnd, is_dark: bool)`, `apply_theme_to_window(window: QWidget, preference: str = "system") -> str`.

---

### 6.2 Audio Diagnostics, Auto-Clip Engine and Clip Vault

#### Audio Trigger Thresholds, DSP Formulas, Voice Profiles, Genre Presets and 8-Zone Classifier Reference

`AutoClipEngine` (`auto_clip_engine.py`) samples `QAudioSource` at `50 ms` (`20 Hz`, default `48000 Hz` / `2 ch`, minimum DSP frame `32` samples) and evaluates every acoustic signal on the Qt event loop without persisting audio recordings.

1. **Pre-Gain, Spectral Split & Desk Thump Filter:**
   - Pre-gain multiplier: `gain = input_gain * 2.5`.
   - Hann-windowed `rfft` separates **Sub-Bass** (`freqs < 70.0 Hz`) from **Vocal Tract** (`80.0 <= freqs <= 3500.0 Hz`) and brick-wall zeros `< 70 Hz` before `irfft` high-pass reconstruction.
   - `crest_factor = min(12.0, peak_raw / max(rms_raw, 1e-5))` if `rms_raw > 0.002` else `1.0`.
   - **Desk Thump Rejection:** `thump_cutoff = 0.72 - (desk_thump_sensitivity * 0.35)` (`0.72` at `0.0` sensitivity down to `0.37` at `1.0`; `0.5275` at default `0.55`). When `(subbass_ratio > thump_cutoff) and (vocal_ratio < 0.35) and (desk_thump_sensitivity > 0.05)`, clamped `rms` and `peak` are attenuated by `0.25x` and `thump_rejected = True`.
   - **Perceptual Loudness:** `level = min(1.0, max(0.0, 0.65 * sqrt(rms) + 0.35 * sqrt(peak)))`.

2. **VAD, Cadence, Autocorrelation `F0` & Composite Hype:**
   - **Vocal VAD:** `vocal_vad = (vocal_ratio >= 0.38) and (level >= 0.14) and (not is_thump)`.
   - **VAD Confidence:** `snr_score = min(1.0, max(0.0, (level - max(0.08, current_baseline)) / 0.35))`; `vad_confidence = min(1.0, 0.55 * vocal_ratio + 0.45 * snr_score)` when `vocal_vad` else `0.0`.
   - **Cadence (`40`-frame / `2.0 s` buffer, min `16` frames, `env_std >= 0.035`, `level >= 0.22`):** `depth_gain = min(1.0, env_std / 0.08)`. Laughter (`4.2–6.0 Hz`): `min(1.0, max(0.0, (raw_laugh - 0.24) / 0.38) * depth_gain)`. Banter (`6.0 < f <= 10.0 Hz`): `min(1.0, max(0.0, (raw_banter - 0.18) / 0.35) * depth_gain)`.
   - **Pitch (`F0`, `80–550 Hz`):** FFT autocorrelation (`hp_sig.size >= sr // 40`, max `2048` samples, `seg_energy > 1e-6`, `peak_corr >= 0.32`). Dynamic baseline updates when `0.20 <= level <= 0.62` and `80.0 <= f0_hz <= 320.0` (`alpha = 0.08` for first `60` voiced frames, then `0.015`); `f0_ratio = f0_hz / max(60.0, _pitch_baseline)`.
   - **Composite Hype:** `inflect_boost = min(1.0, max(0.0, (f0_ratio - 1.0) * 1.5))`; weighted normalized average of `(level, vad_confidence, inflect_boost, laughter_cadence)` using `(weight_volume, weight_vad, weight_pitch, weight_laughter)` when `vocal_vad and not is_thump`, else `0.0`.

3. **Dual-Baseline & 4-Zone Trigger Thresholds:**
   - **10 s Rolling Baseline (`level_buffer`, `maxlen=200`, seed `0.08`):** Updated only when `level < current_threshold * 0.85`.
   - **Session Voice Anchor (`session_voice_anchor`, init `0.35`, clamped `[0.25, 0.52]`):** Updated on `vocal_vad` speech in `[0.22, 0.55]` (`alpha = 0.05` for `< 100` samples, else `0.005`).
   - **Auto Sensitivity:** `effective_baseline = max(current_baseline, session_voice_anchor)`; `red_thresh = min(0.98, max(0.48, effective_baseline + trigger_offset))`; `orange_thresh = min(0.90, max(0.36, red_thresh * 0.78))`; `yellow_thresh = min(0.60, max(0.20, red_thresh * 0.42))`.
   - **Manual Sensitivity:** `red_thresh = max(0.40, min(1.0, manual_threshold))`; `orange_thresh = red_thresh * 0.78`; `yellow_thresh = red_thresh * 0.42`.
   - **Peak Trigger Gate:** Sustains `level >= red_thresh` for `min_duration_ms` (`250 ms` default), latches until level falls to `ZONE_GREEN` (`1`) or `ZONE_YELLOW` (`2`), and enters `cooldown_duration_sec` (`60 s` default). Cooldown secondary peaks and Orange moments (`ZONE_ORANGE = 3`) debounce at `15.0 s`.

4. **Voice Profiles (`VOICE_PROFILES`), Genre Presets (`GENRE_PRESETS`) & 8-Zone Classifier (`REACTION_ZONES`):**

| Voice Profile Key | Label | `f0_base` (Hz) | Adaptive EMA |
|---|---|---|---|
| `"dynamic"` | `Dynamic Auto-Adapt` | `165.0` | `True` |
| `"deep"` | `Deep Voice (85-150 Hz)` | `115.0` | `False` |
| `"mid"` | `Mid / Conversational (140-210 Hz)` | `170.0` | `False` |
| `"high"` | `High / Expressive (190-320 Hz)` | `235.0` | `False` |

| Genre Preset Key | `trigger_offset` | `min_duration_ms` | `desk_thump_sensitivity` | Weights (`vol / vad / pitch / laugh`) |
|---|---|---|---|---|
| `"default"` | `0.30` | `250` | `0.55` | `0.40 / 0.25 / 0.20 / 0.15` |
| `"horror"` | `0.24` | `140` | `0.45` | `0.35 / 0.15 / 0.40 / 0.10` |
| `"comedy"` | `0.26` | `280` | `0.65` | `0.25 / 0.20 / 0.15 / 0.40` |
| `"fps"` | `0.34` | `220` | `0.80` | `0.50 / 0.30 / 0.15 / 0.05` |

| Priority | Condition (`classify_vocal_reaction`) | Icon & Label | Slug |
|---|---|---|---|
| 1 | `level >= 0.90 and f0_ratio >= 1.25 and laughter_cadence < 0.35` | `🔥 Pure Hype Explosion` | `Pure_Hype_Explosion` |
| 2 | `laughter_cadence >= 0.38` | `😂 Hysterical Laughter Fit` | `Hysterical_Laughter_Fit` |
| 3 | `f0_hz >= 340.0 or f0_ratio >= 1.60` | `😱 High-Pitched Scream / Shriek` | `High_Pitched_Scream` |
| 4 | `crest_factor >= 5.2 and f0_ratio >= 1.35 and level < 0.85` | `😮 Loud Gasp / Shock` | `Loud_Gasp_Shock` |
| 5 | `laughter_cadence >= 0.20` | `😆 Hyped Laughing Burst` | `Hyped_Laughing_Burst` |
| 6 | `banter_cadence >= 0.28 and level < 0.86` | `🗣️ Intense Rapid Banter` | `Intense_Rapid_Banter` |
| 7 | `level >= 0.72` | `📢 Victory Shout / Callout` | `Victory_Shout_Callout` |
| 8 | Fallback | `💬 Elevated Excitement` | `Elevated_Excitement` |

#### auto_clip_engine.py

- **Class:** `AutoClipEngine(QObject)` — `__init__(self, parent=None, app_dir=None)`.
- **Qt Signals:**
  - `level_updated = pyqtSignal(float, int, float, float)` `(current_level, zone 1-4, baseline, threshold)`
  - `dsp_telemetry_updated = pyqtSignal(dict)`
  - `marker_triggered = pyqtSignal(dict)`
  - `secondary_peak_logged = pyqtSignal(dict)`
  - `possible_peak_logged = pyqtSignal(dict)`
  - `cooldown_tick = pyqtSignal(int)`
  - `status_changed = pyqtSignal(str, bool)` `(status_message, is_active)`
- **Public Methods:** `get_available_devices(self) -> list`, `set_device_by_name(self, name: str)`, `restart_audio_capture(self)`, `start_audio_capture(self)`, `stop_audio_capture(self)`, `set_streamer_mode(self, enabled: bool)`, `is_scene_active(self) -> bool`, `classify_vocal_reaction(self, level: float, f0_hz: float, f0_ratio: float, laughter_cadence: float, banter_cadence: float, crest_factor: float) -> tuple`, `format_marker_text(self, payload: dict) -> str`, `start_monitoring(self)`, `stop_monitoring(self)`, `open_log_file(self)`, `clear_log_file(self)`, `reset_session_voice(self)`, `apply_voice_profile(self, profile_key: str)`, `apply_genre_preset(self, preset_key: str)`, `get_reaction_history(self) -> list`, `clear_reaction_history(self)`, `should_log_event(self, status_kind: str, reaction_label: str = "", level: float = 0.0) -> bool`, `export_settings(self) -> dict`, `import_settings(self, d: dict)`.

> **Note (Engine Quirks & Defaults):** `__init__` sets `manual_threshold = 0.75` and `current_threshold = 0.68`, while `import_settings()` falls back to `0.70`. When `_scene_paused` is `True`, the engine still drains `audio_io.readAll()` every `50 ms` to avoid Qt audio buffer overflow while suppressing triggers. Clip context spans `max(0, pos - 40)` to `pos + 20` seconds (40s pre / 20s post).

#### autoclip_tab.py

**Purpose:** 4-subtab UI (`Basic Tuning`, `Advanced DSP`, `Trigger History`, `Clip Vault`) with 40 Hz visual VU falloff (`25 ms`, `-0.04/tick`), 36-segment prosody LED meters, mutually-exclusive event filters, and `calyx_trigger_history.json` export.
- **Classes:**
  - `EventLogFilterDialog(QDialog)`: `__init__(self, current_filter: dict, parent=None)`, `get_filter(self) -> dict` (`HYPE_OPTIONS`: `"50-69"`, `"70-84"`, `"85-100"`; `STATUS_OPTIONS`: `"primary"`, `"secondary"`, `"orange"`, `"thump"`).
  - `SegmentedBarWidget(QWidget)`: `__init__(self, active_color: str = "#22c55e", show_threshold: bool = False, parent=None)`, `set_value(self, val: float, threshold: float = None)`, `paintEvent(self, event)` (`36` segments).
  - `DiscordVUMeterWidget(QWidget)`: `__init__(self, parent=None)`, `update_meter(self, level: float, zone: int, baseline: float, threshold: float)`, `paintEvent(self, event)` (`40` segments, `25 ms` decay).
  - `AutoClipTab(QWidget)`: Signal `settings_changed = pyqtSignal()`; `__init__(self, main_win=None, engine: AutoClipEngine = None, parent=None)`, `set_streamer_mode(self, enabled: bool)`.

#### audio_diagnostics.py

**Purpose:** Modal live calibration suite (`15 s`, `30 s`, `60 s`, `120 s`, `180 s`, `300 s`) tapping `AutoClipEngine` signals when active on the same device or running standalone `QAudioSource` capture (`50 ms` timer), then computing gain, trigger offset, duration, and thump-sensitivity recommendations.
- **Classes:**
  - `DiagSegmentedBar(QWidget)`: `__init__(self, active_color: str = "#22c55e", show_threshold: bool = False, parent=None)`, `set_value(self, val: float, threshold: float = None)`, `paintEvent(self, event)`.
  - `MiniVUMeter(DiagSegmentedBar)`: `set_level(self, val: float)`.
  - `AudioDiagnosticsDialog(QDialog)`: `__init__(self, parent=None, overlay_app=None, engine=None)`, `closeEvent(self, event)`.
- **Calibration Threshold Rules (`_generate_analysis_report`):** `avg_amb >= 0.22` -> `input_gain=0.90, trigger_offset=0.36`; `avg_amb < 0.22 and peak_lvl < 0.45` -> `input_gain=1.25`; `count_markers == 0 and peak_lvl >= 0.45` -> `trigger_offset = max(0.22, round((peak_lvl - max(0.30, avg_sp)) * 0.85, 2))`; trigger rate `> 5.0/min` -> `trigger_offset=0.35, min_duration_ms=350`; `count_thumps >= 2` -> `desk_thump_sensitivity=0.75`.

#### audio_tab.py

**Purpose:** Unified Master Audio Devices & Routing page syncing input device/gain with `AutoClipEngine` and output device/master volume with `SoundboardEngine`.
- **Class:** `AudioTab(QWidget)` — `__init__(self, main_win, parent=None)`, `refresh_devices(self)`, `refresh_theme_labels(self, effective: str)`.

> **Note (Sibling Tab Quirks):** `AudioTab.slider_gain` spans `25–300%` and checks `hasattr(ac_tab, "lbl_gain_val")`, whereas `AutoClipTab.slider_gain` caps at `25–200%` and names its label `lbl_gain`. Output test chimes invoke `winsound.MessageBeep(winsound.MB_OK)` on the Windows default playback device rather than `combo_output_device`.

#### clip_vault.py

**Purpose:** Watches OBS/SLOBS replay directories (`QFileSystemWatcher` + `1200 ms` write-flush debounce), matches video files (`.mp4`, `.mkv`, `.mov`, `.flv`) to `reaction_history.json` within `±90.0 s`, auto-renames matched files (`{stamp}_{icon}_{slug}{ext}`), previews video (`HAS_MULTIMEDIA_VIDEO`), and exports NLE markers.
- **Classes & Signals:**
  - `ClipVaultManager(QObject)`: Signal `clips_updated = pyqtSignal(list)`; `__init__(self, engine=None, parent=None)`, `set_replay_dir(self, path: str, auto_rename: bool = False)`, `scan_clips(self) -> list`, `@staticmethod export_youtube_chapters(entries: list, output_path: str) -> int`, `@staticmethod export_edl_markers(entries: list, output_path: str, fps: int = 60) -> int`, `@staticmethod export_csv_markers(entries: list, output_path: str, fps: int = 60) -> int`.
  - `ClipPreviewWidget(QWidget)`: `__init__(self, parent=None)`, `load_clip(self, path: str)`.

---

### 6.3 Soundboard Engine, Spam Guard and LAN Bridge

#### soundboard_engine.py

**Purpose:** Polyphonic or exclusive (`exclusive_mode`) local soundboard playback using `PyQt6.QtMultimedia` (`QMediaPlayer` + `QAudioOutput`), thread-safe cross-thread dispatch (`QueuedConnection`), global `keyboard` hotkeys, starter 44.1 kHz mono 16-bit `.wav` synthesis, and dual-path `soundboard_config.json` persistence.
- **Constants & Thresholds:** `APP_DIR` (`%APPDATA%\StreamerCalyx`), `SOUNDS_DIR`, `CONFIG_PATH` (`<APP_DIR>\soundboard_config.json`), `LOCAL_CONFIG_PATH`; toggle debounce `0.25 s`; starter `.wav` skip size `> 1000` bytes; audio format `1 ch`, `16-bit PCM`, `44100 Hz`, peak `32767 * 0.75`. Note: `load_config` resets `master_volume <= 0.0` to `1.0`. No dual-output virtual cable routing is implemented.
- **Classes & Signals:**
  - `SoundClip` (`@dataclass`): `id: str`, `name: str`, `file_path: str`, `hotkey: str = ""`, `volume: float = 1.0`, `color: str = "#38bdf8"`, `category: str = "General"`, `loop: bool = False`; `to_dict(self) -> dict`, `@classmethod from_dict(cls, data: dict) -> SoundClip`.
  - `SoundboardEngine(QObject)`: `__init__(self, parent=None)`.
    - Signals: `clip_started(str, str)`, `clip_stopped(str)`, `master_volume_changed(float)`, `clips_updated()`, `error_occurred(str)`.
    - Public methods: `get_output_devices(self) -> List[str]`, `set_output_device(self, device_name: str)`, `set_master_volume(self, volume: float)`, `set_muted(self, muted: bool)`, `play_clip(self, clip_id: str)`, `stop_clip(self, clip_id: str)`, `toggle_clip(self, clip_id: str)`, `stop_all(self)`, `play_alarm_buzzer(self)`, `play_marker_chime(self)`, `is_clip_playing(self, clip_id: str) -> bool`, `get_clip_by_id(self, clip_id: str) -> Optional[SoundClip]`, `add_clip(...) -> SoundClip`, `update_clip(self, clip_id: str, **kwargs) -> bool`, `remove_clip(self, clip_id: str) -> bool`, `get_categories(self) -> List[str]`, `trigger_hotkey(self, hotkey_str: str) -> bool`, `sync_keyboard_hooks(self)`, `unbind_keyboard_hooks(self)`, `save_config(self)`, `load_config(self)`.
- **Top-Level Functions:** `get_app_dir() -> str`, `generate_starter_sounds(sounds_dir: str)` (synthesizes `chime_alert.wav`, `marker_ding.wav`, `level_up.wav`, `airhorn_blast.wav`, `buzzer_fail.wav`).

#### soundboard_spam_guard.py

**Purpose:** "SandMan Anti-Spam Troll Shield" progressive rate limiter preventing local dock or LAN soundboard flooding.
- **Thresholds & Escalation Rules:**
  - Defaults: `max_triggers_in_window = 2`, `window_seconds = 3.0`, `min_interval_seconds = 1.0` (note: docstring mentions `1.2 s`, code enforces `1.0 s`), default user `"local_dock"`, `1000 ms` decay timer (`30.0 s` post-cooldown decay).
  - Escalation: Strike 1 -> `5.0 s` cooldown (`warning_issued`); Strike 2 -> `10.0 s` cooldown (`warning_issued`); Strike 3+ -> `30.0 s` lockout + `alarm_triggered`. Clicking `>= 2` times during an active cooldown advances strike count (`min(3, strikes + 1)`).
- **Class & Signals:**
  - `SoundboardSpamGuard(QObject)`: `__init__(self, max_triggers_in_window: int = 2, window_seconds: float = 3.0, min_interval_seconds: float = 1.0, parent=None)`.
    - Signals: `warning_issued(str, int, float, str)`, `alarm_triggered(str, float, str)`, `cooldown_ended(str)`.
    - Public methods: `check_trigger(self, user_id: str = "local_dock") -> Tuple[bool, str, float]`, `get_remaining_cooldown(self, user_id: str = "local_dock") -> float`, `get_strike_count(self, user_id: str = "local_dock") -> int`, `is_locked_out(self, user_id: str = "local_dock") -> bool`, `reset_user(self, user_id: str = "local_dock")`.

#### soundboard_lan_bridge.py

**Purpose:** Unencrypted LAN `QWebSocket` bridge (`ws://*:59651`, `NonSecureMode`, `AnyIPv4`) syncing clip metadata/playback state and enforcing `SoundboardSpamGuard` on `PLAY_SOUND` (toggling playback) while allowing `STOP_ALL` unconditionally. Auto-reconnects client every `3000 ms`.
- **Classes & Signals:**
  - `SoundboardLANServer(QObject)`: Signals `client_connected(str)`, `client_disconnected(str)`, `command_executed(str, str)`. `__init__(self, engine, spam_guard: Optional[SoundboardSpamGuard] = None, port: int = 59651, parent: Optional[QObject] = None)`; `start(self) -> bool`, `stop(self)`, `is_listening(self) -> bool`.
  - `SoundboardLANClient(QObject)`: Signals `connected()`, `disconnected()`, `clips_received(list)`, `playback_state_changed(str, bool)`, `spam_warning_received(str, float, int)`, `connection_status_changed(bool, str)`. `__init__(self, parent: Optional[QObject] = None)`; `connect_to_host(self, host: str, port: int = 59651)`, `is_connected(self) -> bool`, `send_play_sound(self, clip_id: str, user: str = "director_dock")`, `send_stop_all(self, user: str = "director_dock")`, `request_state(self)`, `disconnect_client(self)`.

#### soundboard_tab.py

**Purpose:** 2-column soundboard card grid, master mixer header, category/search filtering, modal clip editor (`SoundClipDialog`), and shortcut recorder (`HotkeyRecordLineEdit`). Note: `SoundClipDialog` previews by temporarily calling `engine.add_clip(name="Preview", ...)` and rewriting the last clip's `id` to `"_preview_clip_"`.
- **Constants:** `SWATCH_COLORS = ["#38bdf8", "#22c55e", "#f59e0b", "#ef4444", "#a855f7", "#ec4899", "#3b82f6", "#14b8a6"]`.
- **Classes & Signals:**
  - `HotkeyRecordLineEdit(QLineEdit)`: `__init__(self, text="", parent=None)`, `mousePressEvent`, `start_recording`, `stop_recording`, `keyPressEvent`.
  - `SoundClipDialog(QDialog)`: `__init__(self, clip: Optional[SoundClip] = None, categories=None, parent=None, engine: Optional[SoundboardEngine] = None)`, `get_data(self) -> dict`.
  - `SoundCardWidget(QFrame)`: Signals `play_requested(str)`, `stop_requested(str)`, `edit_requested(str)`, `delete_requested(str)`, `volume_changed(str, float)`. `__init__(self, clip: SoundClip, parent=None)`, `set_playing_state(self, playing: bool)`.
  - `SoundboardTab(QWidget)`: `__init__(self, main_win=None, engine: Optional[SoundboardEngine] = None)`.
- **Top-Level Function:** `create_trash_icon(color="#ef4444", size=32) -> QIcon`.

---

### 6.4 Twitch Integration, Multi-Platform Gateway and Streamlabs Client

#### twitch_worker.py

**Purpose:** Asynchronous `QThread` worker executing Twitch Helix REST commands without blocking the Qt GUI loop, caching resolved `login -> broadcaster_id` pairs in module-level `BROADCASTER_ID_CACHE`.
- **Constants & Helix Endpoints:**
  - `BROADCASTER_ID_CACHE: dict[str, str] = {}`
  - Headers: `{"Client-ID": "YOUR_TWITCH_CLIENT_ID", "Authorization": "Bearer YOUR_TWITCH_TOKEN"}` (`+ Content-Type: application/json` on POSTs)
  - `GET https://api.twitch.tv/helix/users?login={target_channel}` -> resolves `data[0]["id"]`
  - `POST https://api.twitch.tv/helix/streams/markers` -> `{"user_id": str, "description": desc[:140]}`
  - `POST https://api.twitch.tv/helix/chat/announcements?broadcaster_id=...&moderator_id=...` -> `{"message": msg[:500], "color": "primary|blue|green|orange|purple"}`
  - `POST https://api.twitch.tv/helix/chat/shoutouts?from_broadcaster_id=...&to_broadcaster_id=...&moderator_id=...`
  - `POST https://api.twitch.tv/helix/chat/messages` -> `{"broadcaster_id": str, "sender_id": str, "message": msg[:500]}`
- **Class & Signals:**
  - `TwitchCommandWorker(QThread)`: Signal `result_signal = pyqtSignal(str, bool)` `(message, is_success)`. `__init__(self, command, argument, token, client_id, channel_name, user_id=None)`; `run(self)`.
- **Top-Level Function:** `safe_log(category, msg)` (wraps `debug_logger.log_debug` with stdout fallback).

> **Note (Concurrency & Timeout Caveats):** `BROADCASTER_ID_CACHE` is shared without a `threading.Lock`, and `urllib.request.urlopen()` is called without a `timeout` parameter in `run()`, so stalled sockets can keep a worker thread blocked until OS TCP timeout.

#### twitch_eventsub.py

**Purpose:** Persistent Twitch EventSub WebSocket client (`wss://eventsub.wss.twitch.tv/ws`) normalizing incoming viewer `!commands`, Channel Points redemptions, and Bits/Cheers, gated by broadcaster monetization tier (`affiliate` or `partner`).
- **Constants:** `EVENTSUB_WS_URL = "wss://eventsub.wss.twitch.tv/ws"`, `EVENTSUB_SUB_URL = "https://api.twitch.tv/helix/eventsub/subscriptions"`, reconnect delay `5000 ms`, subscription HTTP POST timeout `10 s`.
- **Protocol & Subscriptions:**
  - `session_welcome`: Spawns a daemon thread posting `POST /helix/eventsub/subscriptions` (`200`/`202` accepted):
    1. `channel.chat.message` (`v"1"`, condition `{"broadcaster_user_id": ..., "user_id": ...}`)
    2. `channel.channel_points_custom_reward_redemption.add` (`v"1"`, Affiliate/Partner only)
    3. `channel.cheer` (`v"1"`, Affiliate/Partner only)
  - `session_reconnect`: Reopens `self._ws` to `payload["session"]["reconnect_url"]`. (`session_keepalive` and `revocation` are not handled client-side.)
- **Class & Signals:**
  - `TwitchEventSubClient(QObject)`: `__init__(self, parent=None)`.
    - Signals: `chat_message_received(dict)`, `channel_points_redeemed(dict)`, `bits_cheered(dict)`, `status_changed(str, str)` `("connected"|"connecting"|"disconnected"|"error", message)`.
    - Public methods: `configure(self, token: str, client_id: str, broadcaster_id: str, user_id: str = "", channel: str = "", broadcaster_type: str = "")`, `start(self)`, `stop(self)`, `simulate_chat_command(self, username: str, message: str, is_sub: bool = False, is_mod: bool = False)`, `simulate_channel_points(self, username: str, reward_title: str, cost: int = 500, user_input: str = "")`, `simulate_bits(self, username: str, bits: int = 100, message: str = "Cheer100")`.
- **Top-Level Functions:** `is_monetized_broadcaster(broadcaster_type: str) -> bool`, `parse_chat_command(text: str) -> tuple[str, List[str], str]`.

#### platform_gateway.py

**Purpose:** Phase 13 Multi-Platform Broadcast Gateway unifying Twitch, YouTube Live, and Kick concurrent dispatching (`12 s` marker/announcement join, `15 s` metadata join), PKCE OAuth 2.0 loopback auth, 20-second YouTube stream health watchdog, VOD marker ledger (`youtube_markers.json`, max `250` items), and Dry-Run simulation.

- **Constants & Endpoints:**
  - Loopback ports: `YOUTUBE_OAUTH_PORT = 17564` (`http://127.0.0.1:17564/callback`), `KICK_OAUTH_PORT = 17565` (`http://127.0.0.1:17565/callback`), HTTP `timeout = 1.0 s`, flow deadline `180 s`.
  - `YOUTUBE_MARKERS_FILE = %APPDATA%\StreamerCalyx\youtube_markers.json`.
  - YouTube OAuth (`S256` PKCE + CSRF `state`): `https://accounts.google.com/o/oauth2/v2/auth` -> `POST https://oauth2.googleapis.com/token` (scopes: `youtube`, `youtube.force-ssl`, `access_type=offline&prompt=consent`). Auto-refresh in `_ensure_yt_token()` with `60 s` expiry buffer.
  - YouTube v3 REST: `GET /channels?part=snippet&mine=true`, `GET /liveBroadcasts?part=snippet,status,contentDetails&broadcastStatus=active&broadcastType=all`, `GET /liveStreams?part=status&id={boundStreamId}`, `POST /liveChat/messages?part=snippet` (`[:200]`), `GET` + `PUT /videos?part=snippet` (`title[:100]`, default `categoryId="20"`).
  - Kick OAuth (`S256` PKCE + CSRF `state`): `https://id.kick.com/oauth/authorize` -> `POST https://id.kick.com/oauth/token` (scopes: `user:read channel:read channel:write chat:write`).
  - Kick APIs: `GET https://kick.com/api/v2/channels/{slug}` (public), `POST https://api.kick.com/public/v1/chat` (`[:500]`), `PATCH https://api.kick.com/public/v1/channels` (`stream_title`), and custom `POST {kick_webhook_url}`.
  - Twitch Metadata Sync: `GET https://api.twitch.tv/helix/games?name={category}` + `PATCH https://api.twitch.tv/helix/channels?broadcaster_id={id}` (`title[:140]`).
- **Classes & Signals:**
  - `YouTubeOAuthWorker(QThread)`: Signals `auth_success(dict)`, `auth_error(str)`. `__init__(self, client_id: str, client_secret: str = "", port: int = YOUTUBE_OAUTH_PORT)`; `stop(self)`, `run(self)`.
  - `KickOAuthWorker(QThread)`: Signals `auth_success(dict)`, `auth_error(str)`. `__init__(self, client_id: str, client_secret: str = "", port: int = KICK_OAUTH_PORT)`; `stop(self)`, `run(self)`.
  - `MultiPlatformGateway(QObject)`: `__init__(self, overlay=None, parent=None)`.
    - Signals: `dispatch_logged(dict)`, `youtube_health_updated(dict)`, `kick_status_updated(dict)`, `gateway_status_changed()`.
    - Public methods: `start_watchdog_if_ready(self)`, `stop(self)` (`1000 ms` task wait), `get_active_destinations(self) -> List[str]`, `check_youtube_health_sync(self) -> Dict[str, Any]`, `poll_youtube_health_async(self)`, `dispatch_marker(self, description: str)`, `dispatch_metadata_update(self, title: str, category: str)`, `dispatch_announcement(self, message: str)`, `sync_kick_public_async(self, slug: str)`, `export_settings(self) -> Dict[str, Any]`, `import_settings(self, d: Dict[str, Any])`.
- **Top-Level Functions:** `fetch_youtube_channel_info(access_token: str) -> Optional[Dict[str, str]]`, `fetch_kick_public_channel(slug: str) -> tuple[bool, Dict[str, Any]]`.

> **Note (Platform Gateway Quirks):** Unlike YouTube (`_ensure_yt_token`), `MultiPlatformGateway` stores `kick_refresh_token` but does not implement automatic Kick token refresh or persist `kick_token_expires_at`. Additionally, `_youtube_metadata` and Kick official `PATCH /channels` ignore the `category` string (only Twitch game lookup and Kick custom webhooks use `category`). `_http_json` handles `HTTPError` but lets `URLError`/`TimeoutError` escape inside sub-threads.

#### gateway_tab.py

**Purpose:** Phase 13 UI tab (`MultiPlatformGatewayTab`) managing Twitch/YouTube/Kick enable toggles, Dry-Run mode, PKCE OAuth flows, Kick public metadata sync, YouTube health polling, VOD marker viewing (`QDesktopServices.openUrl`), and manual marker/metadata/announcement testing.
- **Class:** `MultiPlatformGatewayTab(QWidget)` — `__init__(self, main_window, gateway: MultiPlatformGateway)`, `refresh_status(self)` (note: `KickOAuthWorker` is launched without a client secret field in this tab, and `refresh_status` updates Twitch and YouTube labels without refreshing `lbl_kick_status`).

#### streamlabs_client.py

**Purpose:** Singleton (`get_streamlabs_client()`) dual-transport + WebRTC proxy client for Streamlabs Desktop (SLOBS) RPCs and live events.
- **Transports (`self._mode`):**
  1. `"local"`: Opens two unbuffered file handles on `\\.\pipe\slobs` (`_cmd_pipe` locked by `_cmd_lock`, `_sub_pipe` read by `StreamlabsEventListener` thread, cancelled on disconnect via `kernel32.CancelIoEx`).
  2. `"remote"`: Raw `QWebSocket` (`ws://{host}:{port}/api/websocket`, default port `59650`, connect timeout `3500 ms`, RPC timeout `2500 ms`; **not** SockJS framing). Calls `TcpServerService.auth` if `token` is non-empty.
  3. `"webrtc_client"`: Relays state snapshots and commands through attached `WebRTCManager`.
- **Watchdog & Scene Refresh:** `3000 ms` `_watchdog` reconnects dropped pipe/WS sessions; `sceneSwitched` debounces `150 ms` before refreshing active scene items.
- **SLOBS JSON-RPC 2.0 Methods & Subscriptions:**
  - Methods: `TcpServerService.auth`, `TcpServerService.getSettings`, `ScenesService.getScenes`, `ScenesService.activeScene`, `ScenesService.makeSceneActive`, `Scene["..."].getItems`, `SceneItem["..."].setVisibility`, `AudioService.getSources`, `AudioSource["..."].setMuted`, `AudioSource["..."].setDeflection`, `StreamingService.getModel`, `StreamingService.toggleRecording`, `StreamingService.saveReplay`.
  - Subscriptions: `ScenesService.sceneSwitched`, `SourcesService.sourceUpdated`, `AudioService.audioSourceUpdated`, `ScenesService.itemUpdated`, `StreamingService.streamingStatusChange`, `StreamingService.recordingStatusChange`.
- **Class & Signals:**
  - `StreamlabsClient(QObject)`: `__init__(self, parent: Optional[QObject] = None)`.
    - Signals: `connected()`, `disconnected()`, `scene_switched(str, str)`, `scenes_updated(list)`, `audio_sources_updated(list)`, `audio_muted_changed(str, bool)`, `audio_volume_changed(str, float)`, `source_updated(dict)`, `source_visibility_changed(str, bool)`, `streaming_status_changed(str)`, `recording_status_changed(str)`.
    - Public methods: `configure_connection(self, mode: str = "local", host: str = "127.0.0.1", port: int = 59650, token: str = "")`, `set_webrtc_client(self, webrtc_mgr)`, `get_connection_config(self) -> dict`, `is_connected(self) -> bool`, `get_cached_scenes(self) -> List[Dict[str, Any]]`, `get_cached_audio_sources(self) -> List[Dict[str, Any]]`, `get_active_scene_info(self) -> tuple[Optional[str], Optional[str]]`, `connect_client(self) -> bool`, `disconnect_client(self)`, `get_streaming_status(self) -> str`, `is_streaming(self) -> bool`, `get_recording_status(self) -> str`, `is_recording(self) -> bool`, `toggle_recording(self) -> bool`, `save_replay_buffer(self) -> bool`, `auto_detect_local_settings(self) -> Optional[dict]`, `fetch_scenes(self) -> List[Dict[str, Any]]`, `fetch_active_scene(self) -> Optional[Dict[str, str]]`, `fetch_audio_sources(self) -> List[Dict[str, Any]]`, `make_scene_active(self, scene_id_or_name: str) -> bool`, `set_audio_muted(self, target_name_or_id: str, muted: bool) -> bool`, `set_audio_deflection(self, target_name_or_id: str, deflection: float) -> bool`, `get_source_muted_state(self, target_name_or_id: str) -> bool`, `get_source_volume_percent(self, target_name_or_id: str) -> int`, `fetch_active_scene_items(self) -> List[Dict[str, Any]]`, `get_scene_items(self, scene_id: str = "") -> List[Dict[str, Any]]`, `is_source_in_scene(self, target_name: str, target_id: str = "", scene_id: str = "") -> bool`, `is_source_in_active_scene(self, target_name: str, target_id: str = "") -> bool`, `get_source_visibility(self, target_name_or_id: str) -> bool`, `get_cached_active_scene_items(self) -> List[dict]`, `set_source_visibility(self, target_name_or_id: str, visible: bool) -> bool`.
- **Top-Level Function:** `get_streamlabs_client() -> StreamlabsClient`.

---

### 6.5 Settings UI, OAuth Loopback Server and General UI Tabs

#### settings_ui.py

**Purpose:** Main PyQt6 Settings & Control Hub (`SettingsWindow`, `215 px` collapsible sidebar with 18 built-in stacked pages + dynamic plugin mount points), legacy `TabsAdapter` compatibility bridge, core configuration tabs (`MainTab`, `MonitorTab`, `AlertOverlayTab`, `TwitchTab`, `SystemTab`), and Twitch OAuth 2.0 Implicit Grant loopback server.

- **Twitch OAuth 2.0 Loopback Flow (`TwitchAuthHandler` / `ReusableHTTPServer` / `TwitchAuthWorker`):**
  1. `TwitchAuthWorker(client_id="YOUR_TWITCH_CLIENT_ID", port=17563, redirect_uri="http://localhost:17563")` opens `ReusableHTTPServer(("", port), TwitchAuthHandler)` (`allow_reuse_address = True`, `timeout = 0.5 s`, total deadline `120 s`).
  2. Launches browser to `https://id.twitch.tv/oauth2/authorize?...&response_type=token&scope=channel:manage:broadcast+moderator:manage:announcements+moderator:manage:shoutouts+user:write:chat+user:read:chat+channel:read:redemptions+channel:manage:redemptions+bits:read&force_verify=true` (Implicit Grant, no `state` parameter).
  3. Stage 1 (`do_GET`): Serves HTML/JS page extracting `window.location.hash.substring(1)` and redirecting to `"/callback?" + hash` (or `"/callback" + search`). `/favicon.ico` returns `204`.
  4. Stage 2 (`/callback`): Extracts `access_token` (or `error_description` / `error`), responds HTTP `200`, and emits `token_received(token)` or `auth_error(msg)`. `TwitchTab.handle_incoming_token` then calls `fetch_twitch_user_info` (`GET /oauth2/validate` + `GET /helix/users?login=...`) and `fetch_twitch_broadcaster_type` (`GET /helix/users`, `timeout=8`) synchronously on the GUI thread.

- **Constants:** `SPEED_MAPPING` (`Snail: 0.01`, `Turtle: 0.02`, `Squirrel: 0.04`, `Cheetah: 0.08`, `Lightning: 0.15`, `Always On: 0.00`), `TWITCH_COMMANDS` (8 slash templates), `PAGE_TITLES` (`0..17`), `SIDEBAR_CATEGORIES` (6 categories), `SIDEBAR_NAV_ORDER`, `ICON_PATH`.
- **Classes & Signals:**
  - `TwitchAuthHandler(BaseHTTPRequestHandler)`: `do_GET(self)`, `log_message(self, format, *args)`.
  - `ReusableHTTPServer(HTTPServer)`: `allow_reuse_address = True`.
  - `TwitchAuthWorker(QThread)`: Signals `token_received(str)`, `auth_error(str)`. `__init__(self, client_id, port=17563, redirect_uri=None)`; `run(self)`, `stop(self)`.
  - `MainTab(QWidget)`: `__init__(self, main_win)`, `refresh_theme_labels(self, effective)`, `on_streamer_toggled(self, checked)`, `on_content_creator_toggled(self, checked)`, `update_moment_hotkey_label(self)`, `on_moment_hotkey_btn_clicked(self)`, `on_enable_primary_hk_toggled(self, checked)`, `update_activation_hotkey_label(self)`, `on_activation_hotkey_btn_clicked(self)`, `reset_activation_hotkey(self)`.
  - `MonitorTab(QWidget)`: `__init__(self, main_win)`, `on_dpi_mode_changed(self, index)`, `refresh_monitors(self)`, `test_highlight_clicked(self)`, `change_monitor(self, idx)`, `refresh_theme_labels(self, effective)`, `update_monitor_info(self)`.
  - `AlertOverlayTab(QWidget)`: `__init__(self, main_win)`, `preview_alert_clicked(self)`, `pick_color(self)`, `adjust_thickness(self, val)` (`2..30`), `adjust_opacity(self, val)` (`10..100%`), `toggle_flash(self)`, `change_speed(self, idx)`.
  - `TwitchTab(QWidget)`: `__init__(self, main_window)`, `update_connection_ui(self)`, `start_twitch_oauth(self)`, `handle_auth_error(self, err_msg)`, `handle_incoming_token(self, token)`, `unlink_twitch_account(self)`, `add_entry_row(self)`, `create_row_ui(self, saved_command, saved_hotkey)`, `on_hotkey_btn_clicked(self, btn)`, `remove_entry_row(self, r_data)`, `save_macros(self)` (max `4` rows in UI).
  - `SystemTab(QWidget)`: `__init__(self, main_win)`, `on_theme_selection_changed(self, idx)`, `on_channel_selection_changed(self, idx)`, `open_bug_report_dialog(self)`, `open_audio_diagnostics_dialog(self)`, `refresh_theme_labels(self, effective)`, `check_updates_silently(self)`, `check_updates_clicked(self)`, `on_update_found(...)`, `on_up_to_date(...)`, `on_check_error(...)`, `on_update_found_interactive(...)`, `on_up_to_date_interactive(...)`, `on_check_error_interactive(...)`, `download_update_clicked(self)`, `on_download_finished(self, downloaded_path)`, `on_download_error(self, err_str)`, `on_check_startup_toggled(self, checked)`, `on_auto_download_toggled(self, checked)`, `on_start_on_boot_toggled(self, checked)`, `on_debug_toggled(self, checked)`, `open_debug_log(self)`, `open_crash_log(self)`, `open_appdata_folder(self)`.
  - `TabsAdapter`: `__init__(self, win)`, `setCurrentIndex(self, idx)`, `currentIndex(self)`, `count(self)`, `currentWidget(self)`, `widget(self, idx)`, `setStyleSheet(self, style)`.
  - `SettingsWindow(QWidget)`: `__init__(self, overlay_app)`, `showEvent(self, event)`, `refresh_theme(self)`, `set_view_index(self, idx)`, `update_streamer_mode_state(self, is_streamer_mode: bool)`, `toggle_sidebar(self)`, `refresh_monitors_box(self, box)`, `setup_row_key_catcher(self, btn)`, `eventFilter(self, obj, event)`, `show_about_dialog(self)`, `register_plugin_page(self, plugin_id: str, title: str, nav_label: str, category_label: str, widget: QWidget) -> int`, `unregister_plugin_page(self, plugin_id: str)`, `focus_plugin_page(self, plugin_id: str)`, `dragEnterEvent(self, event)`, `dropEvent(self, event)`.
- **Top-Level Functions:** `fetch_twitch_user_info(token, client_id)`, `fetch_twitch_broadcaster_type(token, client_id, login="") -> str`, `get_resource_path(relative_path)`, `get_app_icon()`, `normalize_hotkey(hotkey_str)`, `format_hotkey_display(hotkey_str)`, `qt_key_to_keyboard_str(key, text="")`.

> **Note (UI Routing & Sync Quirks):** `SettingsWindow.show_about_dialog()` navigates to index `4` (`SystemTab`) instead of index `13` (`AboutTab`). Additionally, `TwitchTab.handle_incoming_token()` runs Helix/validation `urlopen` calls synchronously on the main Qt thread (`fetch_twitch_user_info` has no explicit socket timeout).

#### about_tab.py

**Purpose:** Stacked page index `13` presenting product overview, build specifications (`CURRENT_VERSION`, `get_build_commit()`, `update_channel`, Python/OS platform), offline release ledger opener (`ledger/index.html`, `ledger_standalone.html`, or `StreamerCalyx_Ledger.html` -> fallback GitHub Releases), and social/tip links.
- **Class:** `AboutTab(QWidget)` — `__init__(self, main_win, parent=None)`, `refresh_theme_labels(self, effective)` (no-op; cards use fixed dark styling).

#### logs_tab.py

**Purpose:** Stacked page index `12` providing a trailing-`600`-line log tail viewer over `%APPDATA%\StreamerCalyx\logs`, clipboard export (`1500 ms` feedback), `os.startfile` log openers, 7-day log pruning (`prune_old_logs(max_days=7)`), and modal launchers for `AudioDiagnosticsDialog` and `BugReportDialog`.
- **Class:** `LogsTab(QWidget)` — `__init__(self, main_win, parent=None)`, `load_selected_log(self)`, `refresh_theme_labels(self, effective)` (no-op; fixed dark styling).

---

### 6.6 Stream Director, Security, LAN Video and WebRTC P2P

#### director_security.py

**Purpose:** Zero-trust passkey cryptography (`PasskeyManager`) and application-layer command firewall (`BouncerValidator`) for remote Stream Director peers.
- **Passkey Rules:** Alphabet `"23456789ABCDEFGHJKLMNPQRSTUVWXYZ"` (32 unambiguous chars), format `DIR-XXXX-XXXX`, 16-byte salt (`secrets.token_hex(16)`), `SHA-256("{salt}:{clean_key}")`, constant-time `hmac.compare_digest` verification (no TTL/expiration or ban lockout inside `director_security.py`).
- **Bouncer Rules:** Default `rate_limit_per_sec = 35` (`1.0 s` sliding window); allowlisted actions `{"SWITCH_SCENE", "TOGGLE_MUTE", "SET_VOLUME", "REQUEST_STATE", "PING", "SET_VISIBILITY", "PLAY_SOUND", "STOP_ALL", "TOGGLE_RECORDING", "PEER_CHAT"}`; `PEER_CHAT` capped at `4096` packet chars / `64` sender chars; `SET_VOLUME` clamped `[0.0, 1.0]`.
- **Classes:**
  - `PasskeyManager`: `@staticmethod generate_passkey() -> Tuple[str, str, str]`, `@staticmethod hash_passkey(raw_passkey: str, salt: str) -> str`, `@staticmethod verify_passkey(provided_key: str, salt: str, expected_hash: str) -> bool`.
  - `BouncerValidator`: `__init__(self, allowed_twitch_user: str = "", rate_limit_per_sec: int = 35, user_permissions: Optional[Dict[str, dict]] = None)`, `register_peer(self, peer_id: str, twitch_username: str)`, `unregister_peer(self, peer_id: str)`, `set_user_permissions(self, permissions_dict: Dict[str, dict])`, `get_user_permissions(self, twitch_username: str) -> Optional[dict]`, `set_whitelists(self, scenes: List[dict], audio_toggles: List[dict], faders: Optional[List[dict]] = None, fader_pool: Optional[List[Any]] = None)`, `verify_identity(self, twitch_username: str, twitch_user_id: Optional[str] = None) -> Tuple[bool, str]`, `validate_command(self, peer_id: str, payload: dict) -> Tuple[bool, str, Optional[dict]]`.

> **Note (Bouncer Scope & Fallbacks):** `verify_identity` ignores `twitch_user_id` and matches normalized Twitch usernames only. When `user_permissions` is empty/falsy, `validate_command` evaluates `full_control = True` and `verify_identity` allows any user if `allowed_twitch_user` is `""` or `"*"`. `SET_VISIBILITY` validates only a non-empty `target`, and `PLAY_SOUND` checks `allow_soundboard` without validating `clip_id` against a whitelist.

#### lan_video_bridge.py

**Purpose:** Phase 12 unencrypted LAN low-latency preview streamer (`ws://*:59652`, `QWebSocketServer.SslMode.NonSecureMode`, `AnyIPv4`) sending raw binary JPEG frames (`max 640x360`, quality `68`).
- **Capture Priority (`"auto"`):** (1) `QCamera` + `QVideoSink` matching `"streamlabs"`, `"obs virtual"`, `"virtual camera"`, `"virtual webcam"`; (2) Win32 `_find_slobs_obs_hwnd()` (`>= 300x200`, excluding `"calyx"`) via `grabWindow(hwnd)`, falling back on 3x3 black-frame detection (`_is_mostly_black`) to mixed-DPI monitor-matched `grabWindow(0)` crop (`<= 4 px` tolerance); (3) primary/indexed monitor capture.
- **Constants & Timings:** `LAN_VIDEO_PORT = 59652`, `HAS_QCAMERA`, FPS presets `(1, 5, 10, 15)` (`max(66, int(1000 / fps)) ms`), client reconnect `2000 ms`.
- **Classes & Signals:**
  - `LANVideoServer(QObject)`: Signal `client_count_changed(int)`; `__init__(self, port: int = LAN_VIDEO_PORT, fps: int = 5, monitor_index: int = 0, capture_source: str = "auto", parent=None)`, `set_fps(self, fps: int)`, `set_monitor_index(self, idx: int)`, `set_capture_source(self, source_mode: str)`, `start(self) -> bool`, `stop(self)`.
  - `LANVideoClient(QObject)`: Signals `frame_received(QPixmap)`, `connection_changed(bool)`; `__init__(self, parent=None)`, `connect_to_host(self, host: str = "127.0.0.1", port: int = LAN_VIDEO_PORT)`, `disconnect_feed(self)`, `is_connected(self) -> bool`.

#### webrtc_p2p.py

**Purpose:** Encrypted DTLS-SRTP P2P DataChannel (`"stream-director"`) built on `aiortc` inside a `QThread` using multi-relay HTTP pub/sub SDP signaling (`ntfy`) and non-trickle Google STUN ICE (`no TURN servers`, `no QtWebEngine`).
- **Constants & Timings:**
  - `STUN_SERVERS`: `["stun:stun.l.google.com:19302", "stun:stun1.l.google.com:19302", "stun:stun2.l.google.com:19302"]`.
  - `RELAY_SERVERS`: `["https://ntfy.tedomum.fr", "https://ntfy.adminforge.de", "https://ntfy.sh"]`.
  - `COMMON_HEADERS`: Chrome 120 `User-Agent` + `Accept: application/json`.
  - Post timeout `4 s` (`2` attempts, `0.2 s` gap); Host poll `3.5 s` timeout / `0.8 s` sleep (`seen_msg_ids` cap `1000`, `seen_offers` cap `200`); Client poll `3.5 s` timeout / `0.5 s` sleep (`30.0 s` overall timeout); `PING` `5 s`; dead-peer timeout `15.0 s`; `stop_session()` wait `2000 ms`.
- **Class & Signals:**
  - `WebRTCManager(QThread)`: `__init__(self, role: str, channel_name: str, passkey: str, twitch_user: str = "", twitch_token: str = "", parent: Optional[QObject] = None)`, property `is_connected -> bool`.
    - Signals: `connection_status_changed(str, str)`, `peer_authenticated(str, str)`, `peer_disconnected(str)`, `command_received(str, dict)`, `state_received(dict)`, `peer_chat_received(str, dict)`, `error_occurred(str)`.
    - Public methods: `run(self)`, `stop_session(self)`, `approve_peer_handshake(self, client_id: str, twitch_user: str, initial_state: dict)`, `reject_peer_handshake(self, client_id: str, reason: str)`, `broadcast_state(self, state: dict)`, `disconnect_peer(self, client_id: str)`, `send_command(self, action: str, target: str = "", value: Any = None)`, `broadcast_peer_chat(self, packet: str, sender: str = "Host", exclude_client_id: Optional[str] = None)`.
- **Top-Level Functions:** `open_resilient(req: urllib.request.Request, timeout: int = 10)` (falls back to `ssl._create_unverified_context()` on Windows SSL cert errors), `derive_signaling_room(channel_name: str, passkey: str) -> str` (`"hk_" + sha256("hk_director_sig:{clean_ch}:{clean_pk}")[:24]`).

#### director_panel.py

**Purpose:** Always-on-top floating Stream Director dock (`DirectorPanelWindow`) supporting horizontal (`min 380x172`, default `800x172`) and vertical (`230 px` wide) layouts, Win32 `SetWindowPos(..., -1, ...)` topmost enforcement, scene-scoped audio/fader/view controls, `250 ms` scene switch debouncing (`12.0 s` / `12500 ms` inflight lock, `3.0 s` echo suppression), `40 ms` slider throttling (`0.8 s` drag lock), dual `keyboard` + `keybd_event` hotkey injection, LAN video popover (`S`/`M`/`L`/`XL`), and embedded soundboard deck.
- **Constants:** `DEFAULT_SCENES` (`5` scenes), `DEFAULT_AUDIO` (`6` toggles), `DEFAULT_FADERS` (`5` faders), max `8` scene/audio/fader slots.
- **Classes & Signals:**
  - `SceneCardButton(QPushButton)`: `__init__(self, scene_id, name, color_hex="#22c55e", raw_id=None, parent=None)`, `set_active`, `set_locked`, `update_data`, `contextMenuEvent`.
  - `AudioMuteButton(QPushButton)`: Signal `toggled_mute(int, bool)`; `__init__(self, audio_id, name, is_muted=False, parent=None, raw_id=None)`, `set_muted`, `set_muted_silently`, `set_locked`, `contextMenuEvent`.
  - `ViewToggleButton(QPushButton)`: Signal `toggled_visibility(str, bool)`; `__init__(self, name: str, is_visible: bool = False, hotkey_hint: str = "", target_source: str = "", parent=None)`, `set_visibility_state`, `set_locked`, `contextMenuEvent`, `show_temporarily(self, seconds: int)`.
  - `SmoothSlider(QSlider)`: `__init__(self, orientation=Qt.Orientation.Vertical, parent=None)`, `mousePressEvent`, `mouseMoveEvent`, `wheelEvent` (`±2`).
  - `VolumeFaderWidget(QWidget)`: Signal `value_changed(int, int)`; `__init__(self, fader_id, name="Audio", initial_val=75, parent=None, raw_id=None)`, `set_label`, `set_locked`, `contextMenuEvent`, `set_value_silently(self, val: int)`.
  - `DirectorSoundboardDeck(QWidget)`: Signals `sound_triggered(str, str)`, `stop_all_requested()`; `__init__(self, parent_dock=None, engine=None, spam_guard=None)`, `mousePressEvent`, `mouseMoveEvent`, `mouseReleaseEvent`, `refresh_clips`, `set_playback_state`.
  - `DirectorPanelWindow(QWidget)`: `__init__(self, parent=None)`.
    - Signals: `panel_closed()`, `settings_requested()`, `resync_requested()`, `scene_selected(int, str)`, `audio_toggled(int, str, bool)`, `view_visibility_toggled(str, bool)`, `orientation_changed(str)`, `video_feed_toggled(bool)`, `backstage_chat_requested()`.
    - Public methods: `update_faders`, `is_scene_permitted`, `is_audio_permitted`, `is_volume_permitted`, `re_evaluate_scene_states`, `re_evaluate_audio_states`, `re_evaluate_volume_states`, `is_recording_permitted`, `update_recording_state`, `set_lan_video_size`, `set_lan_video_host`, `add_scene_slot`, `remove_scene_slot`, `add_audio_slot`, `remove_audio_slot`, `toggle_orientation`, `eventFilter`, `set_orientation`, `start_temporary_scene_switch`, `cancel_temporary_scene_switch`, `prompt_custom_scene_switch`, `add_fader_slot`, `remove_fader_slot`, `set_remote_soundboard_clips`, `trigger_sound`, `stop_all_sounds`, `play_alarm_buzzer`, `load_configuration`, `reflow_for_active_scene`, `paintEvent`, `force_topmost`, `reposition_above_taskbar`, `resizeEvent`, `mousePressEvent`, `mouseMoveEvent`, `mouseReleaseEvent`, `closeEvent`.

> **Note (Missing Signal Attribute):** Private handler `_on_volume_adjusted` calls `self.volume_adjusted.emit(fid, name, val)`, though `volume_adjusted` is not declared in `DirectorPanelWindow`'s `pyqtSignal` list (fader changes route via `VolumeFaderWidget.value_changed`).

#### director_tab.py

**Purpose:** Settings Hub controller tab (`DirectorTab`) and pool/hotkey configuration modals orchestrating `"local"` (Named Pipe), `"remote"` (LAN WebSocket `59650`), and `"webrtc_client"` (P2P Internet) modes, host `BouncerValidator` + `SoundboardSpamGuard`, `director_permissions.json` dual-path persistence, `LANVideoServer` (`59652`), `SoundboardLANServer`/`Client` (`base_port + 1` = `59651`), and Chromium `--app` livestream preview window management.
- **Classes:**
  - `NoScrollComboBox(QComboBox)`: `wheelEvent(self, event)`, `setCurrentText(self, text: str)`.
  - `SceneHotkeyEditDialog(QDialog)`: `__init__(...)`, `get_data(self) -> dict`.
  - `GlobalSceneHotkeyEditDialog(QDialog)`: `__init__(...)`, `get_data(self) -> tuple[Any, dict]`.
  - `SceneEditDialog(QDialog)`: `__init__(...)`, `get_data(self) -> tuple` (7-tuple).
  - `AudioEditDialog(QDialog)`: `__init__(...)`, `get_data(self) -> tuple[str, str]`.
  - `DirectorTab(QWidget)`: `__init__(self, main_win=None)`, property `soundboard_engine`, `refresh_monitors_list(self)`, `set_streamer_mode(self, enabled: bool)`, `is_panel_open(self) -> bool`, `toggle_director_panel(self)`, `launch_director_panel(self)`, `export_settings(self) -> dict`, `load_from_settings(self, settings_override: Optional[dict] = None)`, `save_to_settings(self)`, `push_sync_to_directors(self)`, `shutdown(self)`, `is_p2p_chat_connected(self) -> bool`, `send_backstage_chat(self, sender: str, packet: str) -> bool`, `closeEvent(self, event)`, `refresh_theme_labels(self, effective)`.
- **Top-Level Functions:** `obfuscate_str(data_str: str, key: int = 140) -> str`, `get_permissions_file_path() -> str`.

---

### 6.7 Input, Hotkeys, Chronos, Cycler, De-Orbit and Stream Launch

#### input_manager.py

**Purpose:** Phase 5 unified peripheral input daemon polling 4 XInput controller slots (via `xinput1_4.dll` / `xinput1_3.dll` / `xinput9_1_0.dll`, preferring ordinal `100` `XInputGetStateEx` for the Guide button `0x0400`) and Win32 `GetAsyncKeyState` mouse/modifier buttons at ~60 Hz (`0.016 s`), alongside global `keyboard` hooks (`0.25 s` debounce) and gesture-shielded chord normalization.
- **Constants & Thresholds:** `XINPUT_BUTTON_MAP` (15 buttons), `BUTTON_PRIORITY` (priority table), `VK_MBUTTON = 0x04`, `VK_XBUTTON1 = 0x05`, `VK_XBUTTON2 = 0x06`, `VK_CONTROL = 0x11`, `VK_SHIFT = 0x10`, `VK_MENU = 0x12`, analog trigger threshold `> 60`, `ACTION_DEFINITIONS` (30 built-in action IDs), `shutdown()` worker wait `1000 ms`.
- **Classes & Signals:**
  - `XINPUT_GAMEPAD(ctypes.Structure)` & `XINPUT_STATE(ctypes.Structure)`.
  - `PeripheralWorker(QThread)`: Signals `gamepad_status_signal(int, bool, list, int, int)`, `mouse_status_signal(list, bool, bool, bool)`, `action_triggered_signal(str)`, `raw_input_captured_signal(str, str)`. `__init__(self, parent=None)`, `update_bindings(self, bindings)`, `set_recording_mode(self, enabled)`, `stop(self)`, `run(self)`.
  - `InputManager(QObject)`: Signals `trigger_action(str)`, `binding_changed(str)`. `__init__(self, overlay=None, parent=None)`, `get_action_definitions(self)`, `shutdown(self)`, `load_bindings(self, config_dict=None)`, `save_bindings_to_config(self, config_dict)`, `set_binding(self, action_id, device, binding_str, hold=0.0, enabled=True)`, `clear_binding(self, action_id)`, `check_conflict(self, new_device, new_binding, exclude_action_id=None)`, `unbind_all_keyboard(self)`.
- **Top-Level Function:** `normalize_chord(btn_list) -> str`.

#### hotkey_tab.py

**Purpose:** Expandable accordion UI (`HotkeysTab`), live XInput gamepad visualizer (`ControllerVisualizerWidget`), and chord recorder (`ShortcutRecordDialog`, `480x310 px`, hold presets `0.0 / 0.5 / 0.75 / 1.0 s`) with conflict detection.
- **Classes:**
  - `ControllerVisualizerWidget(QFrame)`: `__init__(self, parent=None)`, `update_state(self, connected, pressed_buttons, lt, rt)`.
  - `ShortcutRecordDialog(QDialog)`: `__init__(self, action_id, action_name, input_mgr, current_binding, parent=None)`, `keyPressEvent`, `get_result`, `closeEvent`, `accept`, `reject`.
  - `HotkeyCardWidget(QFrame)`: `__init__(self, action_def, binding_info, parent_tab, parent=None)`, `toggle_drawer`, `set_expanded`, `update_binding_info`.
  - `HotkeysTab(QWidget)`: `__init__(self, main_window, parent=None)`, `populate_table`, `set_all_expanded`, `set_action_hold`, `open_record_dialog`, `clear_action_binding`, `reset_all_defaults`.

#### chronos_engine.py

**Purpose:** 1 Hz (`1000 ms`) stream timer supporting `count_up`, `count_down` (default `600 s`), `countdown_to_date`, and `countup_from_date`, broadcasting formatted text (`HH:MM:SS`, `MM:SS`, or `{d}d HH:MM:SS`) to `%APPDATA%\StreamerCalyx\obs_timer.txt`.
- **Classes & Signals:**
  - `ChronosMode`: `COUNT_UP = "count_up"`, `COUNT_DOWN = "count_down"`, `COUNTDOWN_TO_DATE = "countdown_to_date"`, `COUNTUP_FROM_DATE = "countup_from_date"`.
  - `ChronosState`: `STOPPED = "STOPPED"`, `RUNNING = "RUNNING"`, `PAUSED = "PAUSED"`, `COMPLETED = "COMPLETED"`.
  - `ChronosEngine(QObject)`: Signals `tick(str, str, int)`, `state_changed(str)`, `completed(str)`. `__init__(self, parent=None)`, `start`, `pause`, `toggle_start_pause`, `reset`, `stop`, `add_seconds(self, delta_sec: int)`, `set_mode(self, mode_str: str)`, `export_settings(self) -> dict`, `import_settings(self, d: dict)`.

#### chronos_tab.py

**Purpose:** Chronos UI tab featuring live readout HUD, transport/+1m/+5m/-1m controls, 4-page `QStackedWidget` mode settings, and OBS file sync controls.
- **Class:** `ChronosTab(QWidget)` — `__init__(self, main_win, engine: ChronosEngine)`, `refresh_theme_labels(self, effective: str)`.

#### cycler_engine.py

**Purpose:** 1 Hz (`1000 ms`) rotating text & 2-phase Trivia Q&A engine writing UTF-8 lines to `%APPDATA%\StreamerCalyx\obs_text_cycler.txt`. Enforces minimums `interval_seconds >= 3` (`20 s` default) and `trivia_answer_seconds >= 2` (`8 s` default).
- **Classes & Signals:**
  - `CyclerMode`: `SEQUENTIAL = "sequential"`, `SHUFFLE = "shuffle"`, `TRIVIA_QA = "trivia_qa"`.
  - `CyclerState`: `STOPPED = "STOPPED"`, `RUNNING = "RUNNING"`, `PAUSED = "PAUSED"`.
  - `CyclerEngine(QObject)`: Signals `tick(str, str, int, int, int, str)`, `state_changed(str)`, `items_changed()`. `__init__(self, parent=None)`, `start`, `pause`, `toggle_start_pause`, `stop`, `reset_to_first`, `next_item`, `prev_item`, `set_mode(self, mode_str: str)`, `add_item(self, q_text: str, a_text: str = "")`, `update_item(self, index: int, q_text: str, a_text: str = "")`, `remove_item(self, index: int)`, `move_item(self, old_index: int, new_index: int)`, `load_sample_trivia(self)`, `load_sample_socials(self)`, `clear_all_items(self)`, `export_settings(self) -> dict`, `import_settings(self, d: dict)`.

#### cycler_tab.py

**Purpose:** Cycler management UI (`CyclerTab`, `EditItemDialog`) supporting `Question | Answer` entries, `.txt` import/export, presets (`SAMPLE_TRIVIA` 10 items, `SAMPLE_SOCIALS` 4 items), and OBS sync toggles.
- **Classes:** `EditItemDialog(QDialog)` (`__init__(self, parent, q_val: str, a_val: str)`, `get_values(self)`), `CyclerTab(QWidget)` (`__init__(self, main_win, engine: CyclerEngine)`, `refresh_theme_labels(self, effective: str)`).

#### deorbit_engine.py

**Purpose:** Event-action router (`IFTTTRuleEngine`: 7 triggers, 9 actions) and abortable end-of-stream shutdown orchestrator (`DeOrbitSequenceEngine`: switches to outro scene, starts credits cycler, auto-mutes mic sources matching `("mic", "aux", "voice", "podcast", "headset")`, sends optional farewell chat, counts down `max(5, countdown_seconds)` at `1000 ms`, and executes SLOBS `stopStreaming`).
- **Constants:** `IFTTT_TRIGGERS` (`deorbit_started`, `deorbit_completed`, `stream_started`, `stream_ended`, `scene_switched`, `autoclip_peak`, `recording_started`), `IFTTT_ACTIONS` (`switch_scene`, `mute_mic`, `unmute_mic`, `save_replay`, `send_twitch_chat`, `flash_border`, `play_chime`, `log_moment`, `stop_stream`).
- **Classes & Signals:**
  - `IFTTTRuleEngine(QObject)`: Signal `rule_executed(dict)`; `__init__(self, overlay=None, slobs_client=None, parent=None)`, `load_rules(self, rules_list: list)`, `export_rules(self) -> list`, `fire_trigger(self, trigger_id: str, context_param: str = "")`.
  - `DeOrbitSequenceEngine(QObject)`: Signals `deorbit_started(int)`, `deorbit_tick(int, int)`, `deorbit_completed()`, `deorbit_aborted()`; `__init__(self, overlay=None, slobs_client=None, ifttt_engine: IFTTTRuleEngine = None, parent=None)`, `start_deorbit(self)`, `abort_deorbit(self)`, `export_settings(self) -> dict`, `import_settings(self, d: dict)`.

#### stream_launch_tab.py

**Purpose:** Mission Control Launchpad tab (`StreamLaunchTab`, page `11`) and IFTTT builder (`IFTTTRulesDialog`, `580x440`). Polls SLOBS/Gateway/Audio/Engines every `4000 ms`, handles one-click Launch (`toggleStreaming` + `#22c55e` `2000 ms` flash + chime), De-Orbit abort controls, and customizable `DEFAULT_CHECKLIST` (`6` items).
- **Classes:** `IFTTTRulesDialog(QDialog)` (`__init__(self, ifttt_engine, parent=None)`, `get_rules(self) -> list`), `StreamLaunchTab(QWidget)` (`__init__(self, main_win, parent=None)`, `refresh_telemetry(self)`, `reset_to_standby(self, stop_timers: bool = True)`, `refresh_theme_labels(self, effective)`).

> **Note (State Comparison Quirk):** `StreamLaunchTab.refresh_telemetry()` compares `c_state == "running"` and `t_state == "running"` in lowercase, whereas `ChronosState.RUNNING` and `CyclerState.RUNNING` emit uppercase `"RUNNING"`.

---

### 6.8 Plugin Engine, Built-in Plugins, Agent Dev Tools, Release and Tests

#### plugin_engine.py

**Purpose:** Phase 14 modular in-process plugin runtime, 12-permission `CalyxAPI` sandbox, `.calyxplugin` SHA-256 ZIP validator/exporter, and `PluginManager`.
- **Constants & Limits:** `PLUGINS_ROOT_DIR = %APPDATA%\StreamerCalyx\plugins`, `PLUGIN_STATE_FILE = <PLUGINS_ROOT_DIR>\plugin_state.json`, `VALID_CATEGORIES = ("STREAM TOOLS", "OVERLAY & DISPLAY", "PLUGINS")`; `PERMISSION_DESCRIPTIONS` (12 keys: `overlay_toast`, `config_storage`, `hotkeys`, `broadcast_events`, `slobs_control`, `audio_ducking`, `peer_chat`, `network`, `chat_read`, `chat_send`, `channel_points`, `bits`); `send_chat_message` truncated at `500` chars; forbidden `id` characters `'/\\:*?"<>| '`.
- **Classes & Signals:**
  - `CalyxPluginBase`: `__init__(self)`, `on_load(self, api: CalyxAPI) -> None`, `on_unload(self) -> None`, `create_widget(self, parent: Optional[QWidget] = None) -> Optional[QWidget]`.
  - `CalyxAPI`: `__init__(self, plugin_id: str, manifest: Dict[str, Any], overlay: Any, manager: PluginManager, data_dir: str)`; methods `has_permission(self, perm: str) -> bool`, `log(self, message: str) -> None`, `show_overlay_toast(self, message: str, is_success: bool = True) -> bool`, `get_config(self, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]`, `save_config(self, data: Dict[str, Any]) -> bool`, `on_event(self, event_name: str, callback: Callable[[Any], None]) -> bool`, `on_command(self, command: str, callback: Callable[[Dict[str, Any]], None]) -> bool`, `send_chat_message(self, text: str, platform: str = "twitch") -> bool`, `get_platform_capabilities(self) -> Dict[str, Any]`, `register_hotkey(self, hotkey_str: str, callback: Callable[[], None]) -> bool`, `get_slobs_client(self) -> Any`, `get_overlay(self) -> Any`.
  - `PluginManager(QObject)`: Signals `plugins_changed()`, `plugin_error(str, str)` `(plugin_id, error_msg)`. `__init__(self, overlay: Any = None, plugins_dir: str = PLUGINS_ROOT_DIR, parent=None)`, `attach_settings_window(self, settings_window: Any)`, `load_all_enabled(self)`, `load_plugin(self, plugin_id: str) -> bool`, `unload_plugin(self, plugin_id: str)`, `set_plugin_enabled(self, plugin_id: str, enabled: bool)`, `install_calyxplugin(self, archive_path: str) -> Tuple[bool, str]`, `uninstall_plugin(self, plugin_id: str) -> Tuple[bool, str]`, `list_plugins(self) -> List[Dict[str, Any]]`, `subscribe_event(...)`, `subscribe_command(...)`, `dispatch_chat_message(self, payload: Dict[str, Any])`, `dispatch_event(self, event_name: str, payload: Any = None)`, `register_plugin_hotkey(self, plugin_id: str, hotkey_str: str, callback: Callable[[], None]) -> bool`, `stop(self)`.
- **Top-Level Functions:** `validate_manifest(manifest: Any) -> Tuple[bool, str]`, `inspect_calyxplugin_archive(archive_path: str) -> Tuple[bool, Dict[str, Any], str]`, `export_folder_as_calyxplugin(folder_path: str, output_path: str) -> Tuple[bool, str]`, `create_plugin_template(target_dir: str, plugin_id: str, name: str, author: str) -> Tuple[bool, str]`.

> **Note (`CalyxAPI` Permission Enforcement):** Denied calls never raise `PermissionError`; they log a denial message and return `False` (or `None` for `get_slobs_client()`, or `dict(default or {})` for `get_config()`). `on_event("chat_message"|"channel_points"|"bits", ...)` accepts either the granular permission or `"broadcast_events"`.

#### builtin_plugins.py

**Purpose:** Phase 14.5 suite of 6 first-party plugins (`get_builtin_plugin_specs()`):
1. `EndingCreditsPlugin` (`calyx.ending_credits`, `OVERLAY & DISPLAY`, perms `["overlay_toast", "config_storage"]`): Exports OBS Browser Source `end_credits.html` (`10–300 px/s`, `25 ms` Qt scroller `_CreditsScrollerWindow` `680x720`, `.two-columns` above `24` names).
2. `TeleprompterPlugin` (`calyx.teleprompter`, `STREAM TOOLS`, perms `["config_storage"]`): Always-on-top `_TeleprompterWindow` (`520x320`, `40 ms` scroll timer, speed `1–12 px/tick`, font `14–44 px`).
3. `DevosSlotsPlugin` (`calyx.devos_slots`, `PLUGINS`, perms `["overlay_toast", "config_storage"]`): 3-reel slots (`SYMBOLS` 6 emojis; `65 ms` x `12` ticks; bet `10–500`; payouts `10x` high-tier triple, `5x` standard triple, `2x` pair; `+250` refill).
4. `WebAlertsBridgePlugin` (`calyx.web_alerts_bridge`, `STREAM TOOLS`, perms `["overlay_toast", "config_storage", "network"]`): `[WIP]` Token config (`se_jwt`, `sl_socket_token`) and local HUD test toast triggers; opens **no** HTTP/WebSocket connections in this build.
5. `BackstagePeerChatPlugin` (`calyx.backstage_chat`, `PLUGINS`, perms `["config_storage", "peer_chat", "broadcast_events"]`): End-to-end encrypted backstage text chat using `SHA-256(passphrase)` + repeating-key XOR + 16-hex-char `HMAC-SHA256` (`"{mac}:{base64(ct)}"`), `3000 ms` P2P status polling over `tab_director.send_backstage_chat`.
6. `AudioDuckingPlugin` (`calyx.audio_ducking`, `STREAM TOOLS`, perms `["overlay_toast", "config_storage", "hotkeys", "audio_ducking"]`): Hotkey volume toggle (`5%–95%`, default `35%`, `"ctrl+shift+d"`) without DSP attack/release envelopes.

> **Note (`AudioDuckingPlugin` SLOBS Compatibility Quirk):** `AudioDuckingPlugin` inspects `slobs.audio_sources` and calls `slobs.set_audio_volume(sid, ...)`, whereas `StreamlabsClient` exposes `get_cached_audio_sources()` and `set_audio_deflection(target, deflection)`. Expect `[WIP]` integration alignment before relying on live SLOBS ducking.

- **Top-Level Function:** `get_builtin_plugin_specs() -> List[Dict[str, Any]]`.

#### plugins_tab.py

**Purpose:** Phase 14.2/14.6 plugin manager UI supporting `.calyxplugin` drag-and-drop, checksum/permission review (`PluginPermissionDialog`, min width `440`), enable toggles, uninstall, and Developer Kit template/export workflows.
- **Classes:** `PluginPermissionDialog(QDialog)` (`__init__(self, manifest: Dict[str, Any], parent=None)`), `PluginsTab(QWidget)` (`__init__(self, main_window, manager: PluginManager)`, `dragEnterEvent`, `dropEvent`, `install_archive_with_review(self, archive_path: str)`, `refresh_list(self)`).

#### agent_dev_launcher.py

**Purpose:** Local-only standalone launcher (`NOT` for public GitHub) that initializes bundled `context_help.json` seeds and monkey-patches `RedBorderOverlay.open_settings` to inject `AgentDevJsonTab`, install `AgentDevInspectorFilter`, assign deterministic `objectName`s, apply `tooltips_override.json`, and run `prompt_agent_setup_if_needed` after `200 ms`.
- **Top-Level Function:** `run_agent_dev()`.

#### agent_dev_tools.py

**Purpose:** Local-only live UI inspector and JSON documentation editor (`NOT FOR GITHUB`) intercepting `Ctrl + Left-Shift + Right-Click` (Qt modifier check + Win32 `GetAsyncKeyState(0xA0) & 0x8000`) to edit `context_help.json`, `tooltips_override.json`, and `help_docs.json` in both `<output_dir>` and `%APPDATA%\StreamerCalyx\`.
- **Classes:** `AgentDevWelcomeDialog(QDialog)`, `AgentDevTooltipModal(QDialog)`, `AgentDevInspectorFilter(QObject)` (`eventFilter`), `AgentDevJsonTab(QWidget)` (`__init__(self, settings_window=None)`, `reload_all(self)`).
- **Top-Level Functions:** `get_agent_output_dir() -> str`, `set_agent_output_dir(folder: str, bundled_context_help_path: str = "") -> None`, `ensure_agent_dev_files(bundled_context_help_path: str = "") -> None`, `prompt_agent_setup_if_needed(parent=None, bundled_context_help_path: str = "", force_folder: bool = False) -> bool`, `auto_assign_object_names(root_widget: Optional[QWidget]) -> None`, `apply_saved_tooltips(root_widget: Optional[QWidget]) -> None`.

#### build_release.py

**Purpose:** 5-step Windows release pipeline compiling PyInstaller `onedir` + `onefile` (`main.spec`), duplicating portable binaries (`StreamerCalyx.exe`, `HotKeyOverlayAlert.exe`), running NSIS (`tools/nsis/makensis.exe` on `installer/StreamerCalyx_Installer.nsi`), Authenticode EV signing (`EV_THUMBPRINT = "4F0585B9717223435582D1F916E17759F2B51496"` via `http://timestamp.digicert.com`), and copying binaries to Desktop.
- **Top-Level Functions:** `run_step(cmd, desc, cwd=REPO_ROOT)`, `main()`.

#### test_phase13.py

**Purpose:** Phase 13 dry-run smoke test verifying `_obfuscate_secret`/`_deobfuscate_secret`, `MultiPlatformGateway` settings round-trip, `check_youtube_health_sync`, `QSignalSpy` dispatchers (`5000 ms`), `YOUTUBE_MARKERS_FILE` write, `fetch_kick_public_channel("")` error handling, and `MultiPlatformGatewayTab`.
- **Classes & Function:** `DummyOverlay` (`save_settings`), `DummyMainWin` (`set_view_index`), `run_tests()`.

#### test_phase14.py

**Purpose:** Phase 14 sandbox integration test verifying all 6 built-in plugins, encrypted peer chat round-trip/wrong-passphrase rejection, `create_plugin_template` -> `export_folder_as_calyxplugin` -> `inspect_calyxplugin_archive` -> `PluginPermissionDialog` -> `install_calyxplugin`, crash-isolated `RuntimeError` dispatch, uninstall, and `PluginsTab`.
- **Class & Function:** `DummyOverlay` (`show_hud_toast`), `run_tests()`.

---

### 6.9 Field Reference (Data Models, Config Schemas and Database Schema)

#### 6.9.1 SQLite Database Schema (`calyx_bot.db`)

Located at the project root (`calyx_bot.db`, SQLite 3), backing the companion Support Bot & Triage API ([API_GUIDE_B.md](API_GUIDE_B.md)).

```sql
CREATE TABLE issue_threads (
    issue_number INTEGER PRIMARY KEY,
    issue_url TEXT NOT NULL,
    discord_thread_id INTEGER,
    discord_channel_id INTEGER,
    author_id INTEGER,
    title TEXT,
    component TEXT,
    status TEXT DEFAULT 'open',
    source TEXT DEFAULT 'discord',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_comment_id INTEGER DEFAULT 0
);

CREATE TABLE known_issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    error_pattern TEXT NOT NULL,
    diagnosis TEXT NOT NULL,
    solution TEXT NOT NULL,
    target_version TEXT
);

CREATE TABLE sqlite_sequence(name, seq);
```

> **Note (Schema Evolution & ADR Traceability):** `last_comment_id` was added to `issue_threads` via an `ALTER TABLE` migration so the zero-cost outbound polling sync worker tracks a deterministic GitHub comment cursor without ingress webhooks ([ADR-001](adr/ADR-001-outbound-polling-vs-webhooks.md)). Support thread visibility and archiving are governed by [ADR-006](adr/ADR-006-discord-thread-lifecycle.md), while desktop-originated reports (`source` != `'discord'`) enter through the centralized bridge described in [ADR-004](adr/ADR-004-centralized-api-bridge-security.md).

##### Table: `issue_threads`

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `issue_number` | `INTEGER` | Required | `PRIMARY KEY` | GitHub issue number uniquely identifying the tracked thread |
| `issue_url` | `TEXT` | Required | `NOT NULL` | Canonical GitHub HTML URL of the issue |
| `discord_thread_id` | `INTEGER` | Optional | Default `NULL` | Discord snowflake ID of the linked forum/support thread |
| `discord_channel_id` | `INTEGER` | Optional | Default `NULL` | Discord snowflake ID of the parent support channel |
| `author_id` | `INTEGER` | Optional | Default `NULL` | Discord user snowflake ID of the reporter (`NULL` for desktop-originated submissions) |
| `title` | `TEXT` | Optional | Default `NULL` | Issue or bug report title |
| `component` | `TEXT` | Optional | Default `NULL` | Affected application subsystem/component tag |
| `status` | `TEXT` | Optional | Default `'open'` | Issue lifecycle state (e.g., `'open'`, `'closed'`) |
| `source` | `TEXT` | Optional | Default `'discord'` | Submission origin channel (`'discord'` or desktop bridge) |
| `created_at` | `TIMESTAMP` | Optional | Default `CURRENT_TIMESTAMP` | Row creation UTC timestamp |
| `updated_at` | `TIMESTAMP` | Optional | Default `CURRENT_TIMESTAMP` | Last update UTC timestamp |
| `last_comment_id` | `INTEGER` | Optional | Default `0` | High-water mark GitHub comment ID cursor for outbound polling sync |

##### Table: `known_issues`

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `INTEGER` | Required | `PRIMARY KEY AUTOINCREMENT` | Auto-incrementing surrogate identifier |
| `title` | `TEXT` | Required | `NOT NULL` | Human-readable title of the known diagnostic issue |
| `error_pattern` | `TEXT` | Required | `NOT NULL` | Substring or regex pattern matched against incoming error logs/reports |
| `diagnosis` | `TEXT` | Required | `NOT NULL` | Root-cause explanation surfaced when `error_pattern` matches |
| `solution` | `TEXT` | Required | `NOT NULL` | Actionable remediation steps presented to the user/triage bot |
| `target_version` | `TEXT` | Optional | Default `NULL` | Version string targeted for fix (or `NULL` if unscheduled/general) |

##### Table: `sqlite_sequence` (SQLite Internal)

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `name` | `TEXT` (untyped affinity) | System-managed | Maintained by SQLite | Target table name (`'known_issues'`) |
| `seq` | `INTEGER` (untyped affinity) | System-managed | Maintained by SQLite | Latest allocated `AUTOINCREMENT` sequence value |

#### 6.9.2 Application Configuration Schema (`config.json`)

Persisted to `%APPDATA%\StreamerCalyx\config.json` (and mirrored to `<script_dir>\config.json` when writable) by `RedBorderOverlay.save_settings()`.

##### Root Keys (`main.py` & `settings_ui.py`)

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `monitor_index` | `integer` | Optional | Default `0`; `0 <= idx < screen_count` | Active display index for `RedBorderOverlay` |
| `thickness` | `integer` | Optional | Default `10`; UI slider `2..30` px | Border highlight thickness in pixels |
| `color` | `string` | Optional | Default `"#ff0000"`; hex `#RRGGBB` | Overlay alert border color |
| `opacity` | `float` | Optional | Default `1.0`; UI slider `0.10..1.00` | Overlay border window opacity |
| `is_flashing` | `boolean` | Optional | Default `False` | Enables breathing/flashing animation when overlay is shown |
| `flash_speed_name` | `string` | Optional | Default `"Squirrel"`; `"Snail"`, `"Turtle"`, `"Squirrel"`, `"Cheetah"`, `"Lightning"`, `"Always On"` | Animation speed preset from `SPEED_MAPPING` |
| `activation_hotkey` | `string` | Optional | Default `"ctrl+add"`; normalized chord | Primary highlight toggle hotkey |
| `primary_hotkey_enabled` | `boolean` | Optional | Default `False` (`True` on legacy migration) | Enables global primary highlight hotkey |
| `start_on_boot` | `boolean` | Optional | Default `False` | Registers `HKCU\...\Run\StreamerCalyx` autostart entry |
| `streamer_mode` | `boolean` | Optional | Default `False` | Unlocks Streamer Mode HUD overlays, Director, and Auto-Clip |
| `content_creator_mode` | `boolean` | Optional | Default `False` | Unlocks offline Auto-Clip and `MomentsLogger` |
| `debug_mode` | `boolean` | Optional | Default `False` (forced `True` on Beta builds) | Enables verbose category logging in `debug_logger.py` |
| `check_updates_on_startup` | `boolean` | Optional | Default `True` | Runs `UpdateCheckWorker` `2500 ms` after splash completion |
| `auto_update_enabled` | `boolean` | Optional | Default `False` | Automatically downloads updates found at startup |
| `update_channel` | `string` | Optional | Default `"beta"` on beta builds else `"stable"`; `"stable" \| "beta"` | GitHub Releases channel |
| `theme_preference` | `string` | Optional | Default `"system"`; `"system" \| "dark" \| "light"` | UI palette/QSS preference |
| `sidebar_collapsed` | `boolean` | Optional | Default `False` | Remembers collapsed left sidebar state |
| `collapsed_categories` | `array<string>` | Optional | Default `[]` | Collapsed `SIDEBAR_CATEGORIES` IDs |
| `setup_wizard_completed` | `boolean` | Optional | Default `False` | Marks completion of `SetupWizardDialog` |
| `dpi_mode` | `string` | Optional | Default `"system"`; `"system" \| "per_monitor"` | Startup Windows DPI preference (restart required) |
| `beta_telemetry_acknowledged` | `boolean` | Optional | Default `False` | Records Beta privacy notice acknowledgment |
| `twitch_channel` | `string` | Optional | Default `""` (falls back to login/display name) | Target Twitch channel login |
| `twitch_login` | `string` | Optional | Default `""` | Authenticated Twitch lowercase login |
| `twitch_client_id` | `string` | Optional | Default `"YOUR_TWITCH_CLIENT_ID"` | Twitch application Client ID |
| `twitch_redirect_uri` | `string` | Optional | Default `"http://localhost:17563"` | Loopback OAuth redirect URI |
| `twitch_user_id` | `string` | Optional | Default `""` | Authenticated Twitch numeric user ID |
| `twitch_display_name` | `string` | Optional | Default `""` | Authenticated Twitch display name |
| `twitch_broadcaster_type` | `string` | Optional | Default `""`; `"" \| "affiliate" \| "partner"` | Cached monetization tier for EventSub capability gating |
| `twitch_token_obf` | `string` | Optional | Default `""` | XOR-obfuscated (`key=140`) Twitch OAuth token |
| `twitch_macros` | `array<Object>` | Optional | Default `[]`; max `4` in UI (`10` bindings); `{"command": str, "hotkey": str}` | Twitch macro command/hotkey mappings |
| `launch_checklist` | `array<Object>` | Optional | Default `[]` (6 `DEFAULT_CHECKLIST` items in UI) | Array of `{"text": string, "checked": boolean}` |
| `launch_start_chrono` | `boolean` | Optional | Default `True` | Auto-start `ChronosEngine` on Launchpad Go Live |
| `launch_start_trivia` | `boolean` | Optional | Default `True` | Auto-start `CyclerEngine` on Launchpad Go Live |
| `bindings` | `Object` | Optional | Map keyed by `action_id` | Unified `InputManager` bindings (`{"device": "keyboard\|mouse\|gamepad", "binding": str, "hold": float, "enabled": bool}`) |

##### Sub-Objects: `autoclip`, `chronos`, `cycler`, `deorbit`, `ifttt_rules`, `gateway`, `director`

| Section / Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `autoclip.enabled` | `boolean` | Optional | Default `False` | Master Auto-Clip audio capture toggle |
| `autoclip.device_name` | `string` | Optional | Default `""` | Selected `QAudioDevice.description()` |
| `autoclip.auto_sensitivity` | `boolean` | Optional | Default `True` | Enables dual-baseline dynamic threshold calibration |
| `autoclip.input_gain` | `float` | Optional | Default `1.0`; UI `0.25–2.0` (`AudioTab` up to `3.0`) | Pre-DSP linear gain multiplier |
| `autoclip.trigger_offset` | `float` | Optional | Default `0.30`; UI `0.15–0.60` | Offset added above `max(baseline, session_voice_anchor)` |
| `autoclip.manual_threshold` | `float` | Optional | Default `0.75` (`__init__`) / `0.70` (`import_settings`); `[0.40, 1.00]` | Manual red trigger threshold |
| `autoclip.min_duration_ms` | `integer` | Optional | Default `250`; UI `100–800` ms | Sustained duration above `red_thresh` before firing |
| `autoclip.cooldown_duration_sec` | `integer` | Optional | Default `60`; UI `15–120` s | Primary marker cooldown lockout |
| `autoclip.voice_profile` | `string` | Optional | Default `"dynamic"`; `"dynamic"\|"deep"\|"mid"\|"high"` | Baseline `F0` profile |
| `autoclip.genre_preset` | `string` | Optional | Default `"default"`; `"default"\|"horror"\|"comedy"\|"fps"` | DSP sensitivity & weighting preset |
| `autoclip.desk_thump_sensitivity` | `float` | Optional | Default `0.55`; `[0.0, 1.0]` | Sub-bass (`< 70 Hz`) rejection aggressiveness |
| `autoclip.weight_volume` / `weight_vad` / `weight_pitch` / `weight_laughter` | `float` | Optional | Defaults `0.40` / `0.25` / `0.20` / `0.15` | Component weights in `composite_hype` |
| `autoclip.active_scenes` | `array<string>` | Optional | Default `["In-Game", "Banter"]` | SLOBS scene whitelist gating active triggering |
| `autoclip.session_voice_anchor` | `float` | Optional | Default `0.35`; clamped `[0.25, 0.52]` | Persisted EMA vocal anchor |
| `chronos.mode` / `countdown_initial` / `count_up_target_cap` | `string` / `integer` | Optional | `"count_down"` / `600` s / `0` s | Chronos timer mode and durations (`hide_hours_if_zero=True`, `write_to_file=True`) |
| `cycler.mode` / `interval_seconds` / `trivia_answer_seconds` / `items` | `string` / `int` / `array` | Optional | `"trivia_qa"` / `20` (`>= 3`) / `8` (`>= 2`) / `SAMPLE_TRIVIA` | Cycler rotation timing and `{"q": str, "a": str}` deck |
| `deorbit.countdown_seconds` / `outro_scene_name` / `mute_mics` / `start_credits_cycler` / `stop_stream_on_finish` / `farewell_chat_message` | `int` / `str` / `bool` | Optional | `60` (`>= 5`) / `"Stream Ending"` / `True` / `True` / `True` / `""` | De-Orbit shutdown sequence parameters |
| `ifttt_rules` | `array<Object>` | Optional | `{"id", "name", "enabled", "trigger", "trigger_param", "action", "action_param"}` | Trigger-action rules from `IFTTTRuleEngine` |
| `gateway.*` | `Object` | Optional | `twitch_enabled=True`, `youtube_enabled=False`, `kick_enabled=False`, `dry_run_mode=False`, `yt_*_obf`, `kick_*_obf`, `kick_webhook_url` | Multi-Platform Gateway toggles and obfuscated OAuth tokens |
| `director.*` | `Object` | Optional | `conn_mode="local"`, `remote_host="127.0.0.1"`, `remote_port="59650"`, `api_key_obf`, `p2p_passkey_*`, `scenes[:8]`, `audio_toggles[:8]`, `faders[:5]`, `fader_pool[:8]`, `lan_video_*` | Stream Director configuration, pools, and video bridge settings |

#### 6.9.3 Plugin Manifest, Permissions and State Schemas (`plugin.json`)

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `string` | Required | Non-empty; must NOT contain `/ \ : * ? " < > |` or spaces | Unique reverse-domain plugin identifier |
| `name` | `string` | Required | Non-empty | Human-readable plugin title |
| `version` | `string` | Required | Non-empty | Semantic version string |
| `author` | `string` | Required | Non-empty | Author name or organization |
| `description` | `string` | Optional | Default `""` | Summary shown in `PluginsTab` and `PluginPermissionDialog` |
| `category` | `string` | Optional | Default `"PLUGINS"`; `VALID_CATEGORIES`: `"STREAM TOOLS"`, `"OVERLAY & DISPLAY"`, `"PLUGINS"` | Target sidebar navigation section |
| `icon` | `string` | Optional | Default `"🧩"` | Emoji/glyph rendered next to plugin name |
| `permissions` | `array<string>` | Optional | Default `[]`; values from the 12 `PERMISSION_DESCRIPTIONS` keys | Sandbox capabilities granted upon user install approval |
| `entry` | `string` | Optional | Default `"main.py"` | Entrypoint module containing `CalyxPluginBase` subclass |
| `_has_checksum` | `boolean` | Runtime-only | Injected by `inspect_calyxplugin_archive` | `True` when `MANIFEST.sha256` passed SHA-256 verification |

- **Supporting Plugin Files:** `MANIFEST.sha256` maps `{ "<posix_rel_path>": "<sha256_hex>" }`; `%APPDATA%\StreamerCalyx\plugins\plugin_state.json` maps `{ "<plugin_id>": boolean }`; per-plugin storage resides at `<plugins_dir>/<plugin_id>/config.json`.
- **Supported Permission Identifiers (`PERMISSION_DESCRIPTIONS`):** `overlay_toast`, `config_storage`, `hotkeys`, `broadcast_events`, `slobs_control`, `audio_ducking`, `peer_chat`, `network`, `chat_read`, `chat_send`, `channel_points`, `bits`.

#### 6.9.4 Director Permissions, Passkey and Wire Message Schemas

##### `director_permissions.json` (`%APPDATA%\StreamerCalyx\director_permissions.json`)

Keyed by lowercase Twitch username (without `@`):

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `full_control` | `boolean` | Optional | Default `True` | Grants unrestricted scene, mute, fader, soundboard, and recording control |
| `allowed_scenes` | `array<string>` | Optional | Default `[]` on load | Scene names permitted for `SWITCH_SCENE` |
| `allowed_audio_mutes` | `array<string>` | Optional | Default `[]` on load | Audio source names permitted for `TOGGLE_MUTE` |
| `allowed_audio_volume` | `array<string>` | Optional | Default `[]` on load | Audio channel names permitted for `SET_VOLUME` |
| `allow_soundboard` | `boolean` | Optional | Default `True` | Permits `PLAY_SOUND` triggers |
| `allow_recording_control` | `boolean` | Optional | Default `False` | Permits `TOGGLE_RECORDING` execution |

##### Director Pool Items & Wire Envelopes

- **`SceneItem`:** `{"name": string (req), "color": string (req), "id": string (opt), "audio_sources": array<string> (opt), "faders": array<string> (opt), "show_view_toggles": boolean (opt), "hotkeys": array<SceneHotkeyItem> (opt, max 4)}`
- **`SceneHotkeyItem`:** `{"name": string (req), "hotkey": string (req), "source": string (opt, "" = pure hotkey)}`
- **`AudioToggleItem`:** `{"name": string (req), "id": string (opt), "muted": boolean (opt, False)}`
- **`FaderItem`:** `{"name": string (req), "id": string (opt), "volume": integer|float (opt, 0..100)}`
- **WebRTC Signaling (`ntfy` JSON):** `OFFER` `{"type": "OFFER", "from": instance_id, "sdp": {"type", "sdp"}}`; `ANSWER` `{"type": "ANSWER", "from": instance_id, "to": client_id, "sdp": {"type", "sdp"}}`.
- **WebRTC DataChannel (`stream-director`):** `HANDSHAKE`, `HANDSHAKE_OK`, `HANDSHAKE_FAIL`, `PING`, `PONG`, `STATE_UPDATE`, `PEER_CHAT`, plus `BouncerValidator` commands (`SWITCH_SCENE`, `TOGGLE_MUTE`, `SET_VOLUME`, `SET_VISIBILITY`, `PLAY_SOUND`, `STOP_ALL`, `TOGGLE_RECORDING`, `REQUEST_STATE`).
- **Soundboard LAN (`ws://*:59651`):** Client `{"action": "PLAY_SOUND"|"STOP_ALL"|"REQUEST_STATE", "clip_id"?: str, "user"?: str}`; Server `INIT_STATE`, `CLIPS_UPDATED`, `PLAYBACK_STATE`, `SPAM_WARNING`.

#### 6.9.5 Support Telemetry, Moments, Clip Vault and Soundboard Schemas

- **`telemetry_report.json` (`schema_version: "4.0"`):** `schema_version` (`"4.0"`), `generated_at` (`ISO-8601`), `app` (`version`, `commit`, `update_channel`, `frozen`), `environment` (`os`, `python`, `pyqt6`, `vcredist`), `modes` (`streamer_mode`, `dpi_mode`, `theme_preference`, `setup_wizard_completed`), `monitors[]` (`index`, `width`, `height`, `x`, `y`, `dpr`, `primary`), `audio` (`input_device`, `input_gain`, `output_device`, `master_volume`), `active_hotkeys_count` (`int`), `has_crash_log` (`bool`).
- **`reaction_history.json` (`AutoClipEngine`, max `500` items):** `created_at`, `position_seconds`, `timestamp_str`, `clip_start_sec`, `clip_end_sec`, `reaction_icon`, `reaction_label`, `reaction_slug`, `formatted_marker`, `f0_hz`, `level`, `kind` (`"primary"|"secondary"`).
- **`youtube_markers.json` (`MultiPlatformGateway`, max `250` items):** `{"timestamp_utc": str, "vod_offset": "HH:MM:SS", "broadcast_id": str, "description": str}`.
- **`recording_moments.json` (`MomentsLogger`):** `{"timestamp": "%Y-%m-%d %H:%M:%S", "elapsed": "HH:MM:SS", "elapsed_seconds": float, "source": str, "window": str, "description": str}`.
- **`soundboard_config.json` (`SoundboardEngine`):** `{"master_volume": float (0.0..1.0), "exclusive_mode": bool, "selected_device_name": str, "clips": [{"id", "name", "file_path", "hotkey", "volume", "color", "category", "loop"}]}`.
- **`context_help.json` (`context_help.py`):** `{ "<keyword>": { "title": string, "body": string } | string }`.

#### 6.9.6 Agent Dev Local Config and Bridge JSON Schemas

- **`dev_config.json` (`%APPDATA%\StreamerCalyx\agent_dev\dev_config.json`):** `{"welcome_acknowledged": boolean, "output_dir": string}`.
- **`tooltips_override.json`:** `{ "<capture_key>": { "help_key": string, "title": string, "tooltip": string, "description": string, "suggestions": string } }` (where `<capture_key>` resolves from `<Class>#<objectName>`, `<Class>:<text[:40]>`, or `<Class>`).
- **`help_docs.json`:** `{ "<section>": { "section": string, "summary": string, "steps": string, "suggestions": string, "tags": string } }`.
