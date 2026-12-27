# Streamer Calyx — Session Handoff Memory (`v4.0.0-beta.2`)

> **Purpose:** Captures recent optimizations, major fixes, features, repo/branch rules, and pending follow-up work that are not already documented in dedicated Markdown files (such as `docs/SECURITY_AUDIT.md`). Use this file when starting a new conversation so context carries over cleanly.

---

## 1. Repository & Branch Topology

- **Active Windows Repo:** `E:\_DEV\Calyx - App\_monitior highlight`
- **Active Branch:** `develop`
- **Linux Copy Directory:** `E:\_DEV\Calyx - App - Lunix Fedora` (not a git repo)
- **Linux Branch (`linux`):** Lives inside the same repo as `develop`, **MUST stay strictly separate from `develop`**.
  - Never run `git merge develop` into `linux`.
  - Sync only specific cross-platform files as standalone commits (`git checkout <commit> -- <files>`).
- **Last Pushed State (as of handoff):**
  - `origin/develop`: `05fe141` (local commits `ea84218`, `e8ef85b`, `3994a1f`, `d4c56c2`, and the plugin card clipping fix are **local only** — do not push unless asked).
  - `origin/linux`: `428722c`
- **Last Desktop Installer Built:** `C:\Users\thawi\Desktop\StreamerCalyx_Setup_2cc9ac3.exe` (`84.91 MB`, signed & verified; includes `2cc9ac3` + 2026-12-26 Overnight Optimization Workup; old `StreamerCalyx_Setup_4122a6d.exe` removed).
- **Shell Note:** Windows PowerShell 5.1 (`;`, not `&&`/`||`).

---

## 2. Hard Rules & Conventions

1. **Do NOT push to GitHub** unless the user explicitly asks.
2. **Never commit** local-only files: `context_help.json`, `bug_report_dialog.py`, `agent_dev*`, `help_docs.json`, `tooltips_override.json`, `.triage/`.
3. **Leave unrelated working-tree changes alone:** Several `.py` files currently show unstaged modifications from prior work in the repo; only stage the files you intentionally change.
4. **Installer / Desktop Policy:**
   - Keep **only the single build-numbered installer** on the Desktop (`StreamerCalyx_Setup_<short-sha>.exe`) — no duplicate un-versioned copy.
   - No portable build for `v4` on GitHub (only the dev build stays locally on this machine).
   - Plugins are **not** bundled into the installer; users install them on demand from the Plugins tab.
5. **Ledger:** After meaningful updates/fixes, rebuild the ledger:
   ```powershell
   Set-Location "E:\_DEV\Calyx - App\_monitior highlight"
   python ledger\build_ledger.py
   ```
6. **Theme Safety:** Never hardcode light/dark backgrounds on popups, tooltips, or widgets — always follow the user's selected theme (Light, Dark, or System).
7. **Wheel Scroll Guard:** All unfocused dropdowns, spinboxes, dials, and sliders must ignore mouse wheel scrolling until explicitly clicked/focused.

---

## 3. Useful Commands

```powershell
# Run WebRTC security test suite (pytest is not installed; uses unittest)
Set-Location "E:\_DEV\Calyx - App\_monitior highlight"
python -m unittest tests.test_security_webrtc -v

# Run targeted v4 beta.2 tests
python -m unittest test_v4_beta2.TestAutoClipAndVaultFeatures.test_official_plugins_table_type_and_location_columns -v

# Rebuild ledger encyclopedia
python ledger\build_ledger.py

# Build signed Desktop installer (check build_release.py / AV QA)
python build_release.py
```

---

## 4. Recent Completed Optimizations, Fixes & Features (on `develop`)

| Commit | Area | Summary |
|---|---|---|
| `8e394ef` | Auto-Clip / Vault | Guarded `QComboBox` wheel scroll, gated Auto-Clip on OBS/SLOBS connected + live/recording, per-session `clip_logs`/`moments_logs` subfolders, synced Clip Vault folder across Setup Wizard / System Settings / Auto-Clip. |
| `88c0ee3` / `83208ca` | Launchpad | Fixed Chronos / Text Line Cycler auto-start race condition (`_launch_grace_until` cleared immediately when SLOBS reports `"live"`). |
| `2e53484` / `5ac3ab8` | Global UI | Expanded global `WheelScrollGuard` to block unfocused `QAbstractSpinBox` (+ internal `QLineEdit`), dials, sliders, and closed dropdowns; guarded non-`QWidget` (`QWindow`) objects. |
| `f0ccc59` | De-Orbit / IFTTT | Added scene dropdowns in IFTTT rule builder, immediate replay-buffer stop on De-Orbit start, and `Close OBS / SLOBS at 0s` option. |
| `c41c912` (`08d8f60`) | Plugin API | Added `CalyxAPI.register_launch_action` / `abort_launch` for plugin Launchpad checkboxes and core/plugin launch abort support. |
| `0e036bf` / `3590f10` / `838b2c4` / `df6a5ba` | Official Plugins Table | Renamed to **Official Plugins**, added **Type** (`Core`/`3rd Party`), **Location** (`GitHub`/`Calyx Website`), and **Cert** (`🛡️`) columns, widened `Plugin Name` to `185px`, noted `(only certified plugins shown)`, and pointed website catalog connector to `https://calyx.twd-development.com/api/plugins/catalog.json` (requiring `certified is True`). |
| `5fabb9a` (`c74da2d`) | Plugins | Preserved `config.json` on plugin reinstall, added `deorbit_callback` to Launchpad actions, bumped `calyx.vtuber_studio` to `1.0.6`. |
| `b5654a6` | **Performance** | Cached `_calyx_applied_theme` on `QApplication` and window in `theme_manager.apply_theme_to_window()`, removing redundant child `setStyleSheet()` calls. Eliminated the **5.02s** tray-open delay (`show()` `5.589s → 0.162s`, tray reopen `5.416s → 0.131s`, `RedBorderOverlay.__init__` `12.331s → 5.776s`). Lowered `LoadingSplashScreen` `min_duration_sec` `5.0 → 1.5` and fade `600ms → 350ms`. |
| `048aff0` | Launchpad / Macros | Added **Required Pre-Launch Scene** dropdown/check on Launchpad; renamed **Twitch Macros** → **🌐 Platform Macros**; added **Kick** & **YouTube** future-idea containers. |
| `0da6fcb` / `2aed243` | OBS/SLOBS / Wizard | Added `capture_and_save_profile()` & offline preload cache (`obs_slobs_cache.json`), `broadcast_app_exe` picker, Setup Wizard Open/Capture/Clip-folder controls; added missing `import sys` in `stream_launch_tab.py`. |
| `05fe141` / `ea84218` | Website Ratings | Integrated `GET https://calyx.twd-development.com/api/plugins/ratings.json`, **Rating** column & **⭐ Rate** button/dialog (`POST /api/plugins/rate` with salted SHA-256 machine fingerprint, `X-Calyx-Client: desktop-app`, optional `Authorization: Bearer <token>`, anonymous one-time / `409` handling). Added `PLUGIN_RATING_ID_ALIASES` (`calyx.multichat → calyx.multi_stream_chat`, `calyx.backstage_chat → calyx.encrypted_chat`). |
| `e8ef85b` | Live-Stream Safety | Launched OBS/SLOBS detached (`DETACHED_PROCESS \| CREATE_NEW_PROCESS_GROUP \| CREATE_BREAKAWAY_FROM_JOB`, clean env, `close_fds=True`) and removed `/T` tree-kill from `installer/StreamerCalyx_Installer.nsi` so Calyx restarts/updates never kill live streams. |
| `3994a1f` | AV False-Positive Cleanup | Removed dead `apply_update.cmd` batch swap from `updater.py`; replaced `tasklist` (`stream_launch_tab.py`) and `taskkill` (`streamlabs_client.py`) with native Win32 `CreateToolhelp32Snapshot` / `EnumWindows` + `PostMessageW(WM_CLOSE)`. |
| `d4c56c2` | WebRTC Security Audit | Hardened `director_security.py` & `webrtc_p2p.py` (see `docs/SECURITY_AUDIT.md`): strict TLS in `open_resilient()`, `secrets.randbelow(10)` passkeys, `PasskeyGuard` (5/min `429`, 5-strike burn `403`, 10-min TTL `410`), pre-approval ICE/SDP gate + DTLS SAS, `ALLOWED_DATACHANNEL_LABELS = {"stream-director"}`, 64KB/text-only JSON & 60 msg/s flood guard, `math.isfinite()`/`bool` rejection & `VIEW_ONLY` mode, `revoke_peer`/`revoke_session`. Verified with `tests/test_security_webrtc.py` (5/5 passed). |
| *HEAD* | Plugins Tab UI | Fixed bottom clipping of wrapped descriptions on installed plugin cards in `plugins_tab.py` (`refresh_list()`): scoped border stylesheet to `#pluginCard` (removing `padding: 6px;` that leaked onto child `QLabel`s), set card padding to `(10, 8, 10, 10)` / spacing `6`, set `QSizePolicy.Policy.Expanding` / `Minimum` on card and `MinimumExpanding` on `desc`, and set `padding: 0px;` on `desc`/`err_lbl`. |
| *2026-12-26* | **Overnight Optimization Workup** | See [OVERNIGHT_OPTIMIZATION_REPORT.md](file:///E:/_DEV/Calyx%20-%20App/_monitior%20highlight/docs/OVERNIGHT_OPTIMIZATION_REPORT.md). Lazy-built `AboutTab` (`146.6 → 0.1 ms`) & `HotkeysTab` (`298.0 → 7.6 ms`), cached `SettingsWindow` theme/icon & throttled `AudioTab` refresh (tray reopen avg `89.2 → 8.7 ms`, **10.3× faster**), stopped idle `DiscordVUMeterWidget` (40 Hz) & `SoundboardSpamGuard` (1 Hz) timers, skipped hidden Launchpad telemetry rewrites, fast-pathed `WheelScrollGuard` & `UIActionTelemetryFilter`, deduplicated startup retries, persistent `debug_logger` handles (`186.3 → 9.8 ms`), mtime-cached `context_help.py` (`30.5 → 4.5 ms`), in-memory session JSON caching (`moments_logger.py`, `auto_clip_engine.py`), debounced `soundboard_engine.set_master_volume` (`36.1 → 0.2 ms`) + fixed fallback chime leak + `__new__` guard, guarded `WebRTCManager.stop_session()` self-wait, updated `test_v4_beta2.py` & `test_phase14.py`, rebuilt Ledger, and documented full vs. delta installer analysis. |

---

## 5. Pending Items & Next Steps

1. **Code Signing Certificate (Avast / SmartScreen Root Cause):**
   - `ThaWizanator_CodeSigning.cer` (`4F0585B9717223435582D1F916E17759F2B51496`) is **self-signed** (`Issuer == Subject == CN=ThaWizanator`). All other 13 checks in `test_installer_and_avast_qa.py` pass.
   - Fix: Acquire a public CA-issued certificate (Microsoft Azure Trusted Signing or EV/OV cert from DigiCert/Sectigo), sign the installer/binaries, and submit the first CA-signed build to Avast & Microsoft Defender false-positive portals.
   - Optional: Build a custom PyInstaller bootloader to further reduce baseline AV heuristics.
2. **Test Fresh Windows Installer (`StreamerCalyx_Setup_2cc9ac3.exe`):**
   - Built on 2026-12-26 and placed on Desktop (replaces `StreamerCalyx_Setup_4122a6d.exe`). Includes `3994a1f`, `d4c56c2`, `2cc9ac3`, and all Overnight Optimization Workup changes. Verify live install/reopen behavior on your PC.
3. **Linux Rebuild & Release Upload:**
   - On Fedora/Podman from the **`linux` branch** (do not merge `develop` into `linux`): run `python3 build_linux.py` and upload `dist/StreamerCalyx-Linux-x86_64.tar.gz` to the `v4.0.0-beta.2` release:
     ```bash
     gh release upload v4.0.0-beta.2 dist/StreamerCalyx-Linux-x86_64.tar.gz --clobber
     ```
4. **Calyx Website Plugin Catalog DB:**
   - `https://calyx.twd-development.com/api/plugins/catalog.json` and `ratings.json` are live with valid SSL (`200 OK`, require non-default `User-Agent`).
   - `calyx.vtuber_studio` and `calyx.higher_lower` are not yet in the website catalog DB, so in-app rating returns `"Plugin not found in catalog."` until added server-side.
5. **Clip PC Auto-Trigger Auth (`401 Unauthorized`):**
   - Calyx (`192.168.4.119`) polls `GET /api/agent` every ~15s and receives `401 Unauthorized`.
   - Add header `X-API-Key: cm_c09_j5LeFdjHWaz5Izmq8U9_fj-CtPMS` in the **Clip PC Auto-Trigger** plugin settings.
6. **Pre-existing Plugin Teardown Noise:**
   - Full `test_v4_beta2.py` prints `OK`, but Python can exit with code `1` due to a pre-existing `RuntimeError` during interpreter shutdown in `%APPDATA%\StreamerCalyx\plugins\calyx.higher_lower\main.py` or `calyx.multichat\main.py`. Consider fixing their `on_unload`/teardown cleanup.
7. **Deferred Feature Idea (from earlier backlog):**
   - Giving users the option to rearrange tabs across different categories.
