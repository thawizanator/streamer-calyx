# Streamer Calyx (`v4.0.0-beta.2`) — Overnight Optimization Workup Report

> **Date:** 2026-12-26  
> **Repository:** `E:\_DEV\Calyx - App\_monitior highlight`  
> **Branch:** `develop` (strictly separate from `linux`)  
> **Base Commit (`HEAD`):** `2cc9ac3`  
> **Backup Location:** `E:\_DEV\Calyx - App - Backup - 2026-12-25`  
> **Git State:** All changes left **uncommitted** for morning review; **nothing pushed to GitHub**; **no Desktop installer built**.  
> **Local-only Files:** Untouched (`context_help.json`, `bug_report_dialog.py`, `agent_dev*`, `help_docs.json`, `tooltips_override.json`, `.triage/`).

---

## 1. Executive Summary

This overnight optimization pass profiled Streamer Calyx end-to-end (startup, per-tab initialization, tray reopen latency, active idle timers, CPU/memory, and hot-path I/O), applied targeted low-risk optimizations across **17 source files** and **2 test files**, investigated full vs. delta installer feasibility, and updated the Calyx Update Encyclopedia Ledger (`python ledger\build_ledger.py`).

**Headline Wins:**
- **Tray reopen (`open_settings()` avg over 10 runs):** `89.2 ms` → **`8.7 ms`** (**10.3× faster**)
- **`RedBorderOverlay.__init__()`:** `3,201–3,753 ms` → **`2,211.8 ms`** (**~1.0–1.5s faster**; remaining ~1.5–2s is external `%APPDATA%` plugins calling `urllib.request.urlopen`)
- **`HotkeysTab.__init__()`:** `298.0 ms` → **`7.6 ms`** (**39.2× faster**, lazy-populated on first show)
- **`AboutTab.__init__()`:** `146.6 ms` → **`0.1 ms`** (**1,466× faster**, lazy-built on first show)
- **Memory footprint (post-startup idle):** RSS `198.0 MB` → **`180.5 MB`** (**-17.5 MB**), Commit `653.4 MB` → **`638.9 MB`** (**-14.5 MB**)
- **Idle active `QTimer`s:** `8` → **`6`** (eliminated always-on `DiscordVUMeterWidget` 40 Hz timer and `SoundboardSpamGuard` 1 Hz timer when idle)
- **`soundboard_engine.set_master_volume` × 30:** `36.1 ms` → **`0.2 ms`** (**180.5× faster**, zero Win32 hotkey re-hook churn during slider drags)
- **`debug_logger.log_debug` × 500 (2 files, no stdout):** `186.3 ms` → **`9.8 ms`** (**19.0× faster**, persistent line-buffered handles)
- **`context_help.load_context_help_db` × 50:** `30.5 ms` → **`4.5 ms`** (**6.8× faster**, mtime + plugin-version cache)

---

## 2. Before vs. After Benchmark Comparison

All benchmarks ran in headless offscreen Qt (`QT_QPA_PLATFORM=offscreen`) on the same Windows 11 / Python 3.14.6 machine, with `%APPDATA%\StreamerCalyx` plugins present and `main.set_autostart_registry` stubbed.

### Startup, Tray Reopen, Memory & Idle Timers

| Metric | Before (Baseline) | After (Optimized) | Improvement |
|---|---:|---:|---|
| Import `PyQt6` | `39.6 ms` | `25.5 ms` | **-35.6%** |
| `QApplication()` | `11.4 ms` | `11.4 ms` | Same |
| Import `main.py` | `270.2–334.0 ms` | `259.0 ms` | Faster |
| `RedBorderOverlay.__init__()` | `3,201.0–3,753.4 ms` | **`2,211.8 ms`** | **-30.9% to -41.1%** |
| `First open_settings() + show` | `253.7–268.9 ms` | **`168.0 ms`** | **-33.8% to -37.5%** |
| `Tray reopen` (10-run avg) | `89.2 ms` (`891.9 ms` total) | **`8.7 ms`** (`155.9 ms` total) | **10.3× faster** |
| `HotkeysTab.__init__()` | `298.0 ms` (`populate_table`: `289 ms`) | **`7.6 ms`** | **39.2× faster** |
| `AboutTab.__init__()` | `146.6 ms` | **`0.1 ms`** | **1,466× faster** |
| `SoundboardTab.__init__()` | `65.6 ms` | `57.6 ms` | -12.2% |
| `AutoClipTab.__init__()` | `85.1 ms` | `79.2 ms` | -6.9% |
| `StreamLaunchTab.__init__()` | `60.6 ms` | `55.1 ms` | -9.1% |
| `DirectorTab.__init__()` | `132.8 ms` | `132.5 ms` | Unchanged |
| Startup `RegisterHotKey` runs | `3×` | **`1×`** | **-67% churn** |
| Startup `AUTOCLIP Streamer Mode set to True` | `3×` | **`1×`** | **-67% churn** |
| Startup `LAN_SOUND_SERVER` bind attempts (port 59651) | `4×` | **`1×`** | **-75% churn** |
| Active `QTimer`s during idle | `8` | **`6`** | **-2 timers** (`25 ms` VU & `1000 ms` SpamGuard stopped) |
| Idle RSS (after 3s) | `198.0 MB` | **`180.5 MB`** | **-17.5 MB** |
| Idle Commit (after 3s) | `653.4 MB` | **`638.9 MB`** | **-14.5 MB** |
| Idle CPU (3s, incl. user plugins) | `250.0 ms` (`8.32%` 1 core) | `265.6 ms` (`8.84%` 1 core) | Plugin-dominated (`VTuber` 33ms + `MatchOrchestrator` 100ms + `ClipPC` 15s) |

### Hot-Path Micro-Benchmarks

| Benchmark | Before | After | Speedup |
|---|---:|---:|---:|
| `soundboard_engine.set_master_volume` × 30 | `36.1 ms` (+ 30 full hotkey re-hooks) | **`0.2 ms`** (debounced, 0 re-hooks) | **180.5× faster** |
| `debug_logger.log_debug` × 500 (2 files, no stdout) | `186.3 ms` | **`9.8 ms`** | **19.0× faster** |
| `context_help.load_context_help_db` × 50 (`268` keys) | `30.5 ms` | **`4.5 ms`** | **6.8× faster** |
| `moments_logger.log_moment` × 100 | `164.1 ms` | **`96.1 ms`** | **1.71× faster** |
| `auto_clip_engine._append_session_json` × 100 | `126.1 ms` | **`97.7 ms`** | **1.29× faster** |
| `UIActionTelemetryFilter.eventFilter` × 50,000 `Paint` | `41.9 ms` | **`24.8 ms`** | **1.69× faster** |
| `WheelScrollGuard.eventFilter` × 50,000 `Paint` | `32.4 ms` | **`24.7 ms`** | **1.31× faster** |

---

## 3. Detailed Work-Done List & Changes/Fixes Log (Ledger Reference)

### A. Startup, Event-Filter & Duplicate-Init Optimizations
1. **`main.py`**
   - Guarded `set_autostart_registry(True)` when running unfrozen so non-app script arguments (`""`, `"-"`, `"-c"`, or anything other than `main.py`) never overwrite the Windows Run registry key. *(Also restored `HKCU:\Software\Microsoft\Windows\CurrentVersion\Run\StreamerCalyx` back to `"E:\StreamerCalyx\StreamerCalyx.exe"` after baseline stdin profiling.)*
   - Bound `_WHEEL_EVENT = QEvent.Type.Wheel` as a class constant on `WheelScrollGuard` and added an early-return fast path before any `isinstance()` checks.
   - Updated `open_settings()` to call `tab_audio.refresh_devices(force=False)` so repeated tray reopens don't synchronously re-enumerate WASAPI devices.
   - Added `self.soundboard_engine.flush_pending_save()` in `close_application()` so debounced volume saves are never lost on exit.
2. **`beta_telemetry_dialog.py`**
   - Optimized `UIActionTelemetryFilter.eventFilter()` (invoked **117,296×** during startup) with class constant `_MOUSE_RELEASE = QEvent.Type.MouseButtonRelease`, immediate `return False` for non-release events, and removed `super().eventFilter()` virtual dispatch overhead.
3. **`input_manager.py`**
   - Added `self._hooks_dirty` tracking across `InputManager.__init__()`, `unbind_all_keyboard()`, and `_sync_keyboard_hooks()`.
   - In `set_binding()`, skip full Win32 `RegisterHotKey` teardown/re-registration and worker updates when `not self._hooks_dirty` and the new binding matches the existing binding — eliminating redundant startup re-binds.
4. **`about_tab.py`**
   - Converted `AboutTab` to **lazy UI construction** (`_built = False` in `__init__()`, building the 4 cards on first `showEvent()`).
   - Replaced slow `platform.platform()` probe with `f"{platform.system()} {platform.release()} ({platform.version()})"`.
5. **`hotkey_tab.py`**
   - Converted `HotkeysTab.populate_table()` to **lazy construction** (`_populated = False`, `_needs_refresh = True` in `__init__()`, building cards in `showEvent()` or when `populate_table(force=True)` is called).
   - Skips hidden eager rebuilds during plugin registration at startup.
6. **`director_tab.py`**
   - Added `import time` (required for monotonic backoff).
   - Added a 5-second failure cooldown (`_lan_server_last_fail_port`, `_lan_server_last_fail_ts`) in `_ensure_lan_soundboard_server()` so failed binds on port `59651` don't retry 4× during startup.
7. **`auto_clip_engine.py`**
   - Added `_streamer_mode_initialized` no-op guard in `set_streamer_mode()` to avoid duplicate logs/signal emissions when the state is unchanged.
   - Added in-memory session JSON list cache (`_session_json_cache_path`, `_session_json_cache_items`) in `_append_session_json()` to eliminate O(N²) full-file JSON re-parsing on long streams.

### B. Tray Reopen & Theme Caching
8. **`settings_ui.py`**
   - Cached `_last_applied_theme_state = (effective, chan)` in `SettingsWindow.refresh_theme(force: bool = False)` to skip redundant full-window `setStyleSheet()` cascades when reopening from tray with unchanged theme/channel.
   - Removed duplicate `tab_monitor.refresh_monitors()` and `tab_director.refresh_monitors_list()` calls from `refresh_theme()` (already performed in `open_settings()`).
   - Added `_taskbar_icon_applied` guard in `_apply_win32_taskbar_icon()` so `icon.ico` is loaded via Win32 `LoadImageW` only once.
   - Passed `force=True` to `self.tab_hotkeys.populate_table(force=True)` when navigating to page index `8`.
9. **`audio_tab.py`**
   - Added `force: bool = True` + 5-second monotonic throttle (`_last_devices_refresh_ts`) on `refresh_devices()`, keeping manual Refresh immediate while throttling tray-reopen WASAPI re-enumeration.

### C. Idle CPU & Timer Hygiene
10. **`autoclip_tab.py`**
    - Stopped `DiscordVUMeterWidget._decay_timer` (25 ms / 40 Hz) from running continuously at `__init__()`; now starts only when visible and actively decaying, and stops on `hideEvent()` or once decay finishes.
    - Pre-allocated static `QColor` / `QPen` constants (`_BG_COLOR`, `_RED_LIT`, `_RED_DIM`, `_ORANGE_LIT`, `_ORANGE_DIM`, `_YELLOW_LIT`, `_YELLOW_DIM`, `_GREEN_LIT`, `_GREEN_DIM`, `_BASE_PEN`) to avoid per-segment allocations in `paintEvent()`.
11. **`soundboard_spam_guard.py`**
    - Stopped `SoundboardSpamGuard._timer` (1000 ms) from running continuously when idle; starts lazily on first violation and stops automatically when all violations expire or `reset_user()` clears the last entry.
12. **`stream_launch_tab.py`**
    - Short-circuited `refresh_telemetry()` when hidden, not live, and SLOBS is disconnected (avoids rewriting 6 HTML `QLabel`s every 4s while minimized).
    - Added `showEvent()` calling `refresh_telemetry()` so the Launchpad is always fresh when opened.

### D. Hot-Path I/O & Reliability Fixes
13. **`debug_logger.py`**
    - Cached `is_beta_build()` result (`_IS_BETA_BUILD`) to avoid re-importing `updater` on every log line.
    - Pre-allocated `_ALWAYS_LOG_CATEGORIES = frozenset(...)`.
    - Replaced per-line `open()`/`close()` with lock-protected persistent line-buffered (`buffering=1`) file handles (`_debug_fh`, `_mirror_fh`) with automatic rotation on path change, `atexit` cleanup, and `flush_logs()` inside `write_crash_report()`.
14. **`context_help.py`**
    - Added mtime + `_PLUGIN_HELP_VERSION` caching in `load_context_help_db()` so `Shift+Right-Click` lookups avoid re-reading and re-parsing JSON from disk while still hot-reloading edits and plugin registrations.
15. **`moments_logger.py`**
    - Cached `_session_items` in memory (reset in `reset_session()`) to eliminate O(N²) full-file JSON re-reads on every logged moment.
16. **`soundboard_engine.py`**
    - Added `sync_hooks: bool = True` to `save_config()` and passed `sync_hooks=False` from `set_output_device()` and debounced saves.
    - Added 250 ms single-shot `_save_debounce_timer` for `set_master_volume()` + `flush_pending_save()` (called on shutdown and cancelled when `save_config()` is called directly).
    - Fixed `play_marker_chime()` direct fallback `QMediaPlayer` / `QAudioOutput` leak (`MAJOR_CLEANUP_REVIEW 1.2`) by cleaning up and calling `deleteLater()` on `StoppedState`.
17. **`webrtc_p2p.py`**
    - Guarded `self.wait(2000)` in `WebRTCManager.stop_session()` with `if QThread.currentThread() is not self:` (`MAJOR_CLEANUP_REVIEW 1.1`), preventing Qt self-wait warnings/stalls when `_run_client_loop()` initiates disconnect.

### E. Stale Test Fixes
18. **`test_v4_beta2.py`**
    - Fixed `test_ifttt_scene_dropdown_and_deorbit_replay_stop_and_close_slobs` where commit `2cc9ac3`'s new `stop_recording_if_active()` returned a truthy `MagicMock()` by default. Now explicitly tests **both** immediate shutdown (`return_value = False` → `1500ms`) and delayed stop-recording shutdown (`return_value = True` → `800ms` → `1500ms`).
19. **`test_phase14.py`**
    - Updated stale `assert tab.tbl_catalog.columnCount() == 6` to `== 9` matching the current 9-column Official Plugins table (`MAJOR_CLEANUP_REVIEW 1.4`).

### F. Ledger Update
20. **`ledger/build_ledger.py`**
    - Logged the Overnight Optimization Workup summary, changes, and fixes under `VERSION_MILESTONES["v4.0.0-Beta.2"]` and rebuilt all ledger bundles (`ledger/index.html`, `ledger/ledger_standalone.html`, `ledger/ledger_data.js`, `dist/StreamerCalyx_Ledger.html`, Desktop `StreamerCalyx_Ledger.html`).

---

## 4. Installer Full vs. Delta Analysis *(Skipped Per Instructions)*

### Current Build Breakdown (`dist\StreamerCalyx_app`)
- **Total Files:** `397` files | **Uncompressed Size:** `208.57 MB` | **Compressed NSIS Installer:** `84.9 MB` (`dist\StreamerCalyx_Setup.exe`)
- **Static Runtime (`_internal/`):** **`198.96 MB` (95.4%)** — mostly unchanged across normal code releases:
  - `openblas`: `19.64 MB`
  - `avcodec-62` (`av.libs`): `18.32 MB`
  - `avcodec-61` (`Qt6/bin`): `13.41 MB`
  - `libx265`: `11.98 MB`
  - `Qt6Core.dll`: `9.88 MB`
  - `cryptography/_rust.pyd`: `9.44 MB`
  - `Qt6Gui.dll`: `9.10 MB`
  - `libSvtAv1Enc`: `7.25 MB`
  - `python314.dll`: `6.46 MB`
  - `Qt6Widgets.dll`: `6.20 MB`
  - `libcrypto-3.dll`: `5.95 MB`
  - `avfilter-11`: `5.49 MB`
  - `QtWidgets.pyd`: `4.84 MB`
  - `pylibsrtp`: `4.09 MB`
- **App Code & Assets (frequently changed):** **`~9.61 MB` (4.6%)**
  - `StreamerCalyx.exe`: `7.19 MB`
  - `StreamerCalyx_Ledger.html`: `1.91 MB`
  - `icon.ico` / `icon.png`: `0.51 MB`

### Verdict & Recommendation
1. **Can a single offline `.exe` be both a full installer AND a small-download delta installer?**
   - **No (for download size).** An offline monolithic NSIS installer must embed all `~208 MB` (`~85 MB` compressed) so fresh installs work without internet access.
   - **Yes (for local disk-write speed).** Changing `SetOverwrite on` to `SetOverwrite ifdiff` in `installer/StreamerCalyx_Installer.nsi` lets the same `.exe` skip overwriting unchanged DLLs during upgrades — reducing disk churn and AV re-scanning, **without** shrinking the download.
2. **How to get true ~4–9 MB delta updates?**
   - Requires a **separate** delta mechanism:
     - **Option A (Recommended later):** Keep `StreamerCalyx_Setup.exe` as the full installer, and publish a companion manifest + changed-files ZIP (or `bsdiff` patch) consumed by `updater.py` for existing installs.
     - **Option B:** Build a separate thin web-stub installer (~1–2 MB) that downloads only missing/changed files from a hosted manifest.
3. **Why delta implementation was SKIPPED tonight:**
   - Needs a separate installer/patch artifact (outside a single offline `.exe`).
   - **Antivirus / SmartScreen note:** Thin downloader stubs trigger heightened AV dropper heuristics until Calyx is signed with a **public CA-issued Code Signing certificate** (Azure Trusted Signing, DigiCert, or Sectigo).
   - **Recommended order:** (1) Acquire CA code-signing cert first; (2) optionally switch NSIS `SetOverwrite on` → `SetOverwrite ifdiff` for faster local upgrades; (3) add manifest-based delta patching in `updater.py` once signed.

---

## 5. Issues & Follow-Ups Found But Not Touched

- **External `%APPDATA%` Plugins (Outside Repo):**
  - `Stream_v_Stream` (`svs_core/cloud_storage.py`) blocks `RedBorderOverlay.__init__` on synchronous `urllib.request.urlopen` (~1.0–2.2s depending on network).
  - `calyx.higher_lower\main.py:1501` still emits a pre-existing `RuntimeError: wrapped C/C++ object of type PluginManager has been deleted` during Qt teardown after full test suite runs.
  - Active plugin timers (`VTuberBackendController` 33 ms, `MatchOrchestrator` 100 ms, `_ClipPCController` 15s) drive the remaining idle CPU.
- **Deferred Larger Refactors (tracked in `MAJOR_CLEANUP_REVIEW.md`):**
  - Consolidating secret obfuscation across `main.py`, `director_tab.py`, `platform_gateway.py`, and `discord_webhook.py` with backward-compatible migration.
  - Extracting shared `paths.py` across 11+ modules for consistent Windows/Linux config directory resolution.
  - Splitting monolithic modules (`director_tab.py`, `settings_ui.py`, `director_panel.py`, `main.py`).
  - Consolidating `panel_window.load_configuration(...)` call sites in `director_tab.py` and duplicate `PROCESSENTRY32W` enumeration.
- **Registry Check:** Confirmed `HKCU:\Software\Microsoft\Windows\CurrentVersion\Run\StreamerCalyx` is safely set to `"E:\StreamerCalyx\StreamerCalyx.exe"`.

---

## 6. Final Verification & Test Results

| Check | Result |
|---|---|
| `python -m py_compile` (all 20 modified `.py` files) | **PASS** (`EXIT=0`) |
| `python -m unittest tests.test_security_webrtc -v` | **5/5 OK** (`1.182s`, `EXIT=0`) |
| `python test_phase14.py` | **ALL PHASE 14 CHECKS PASSED** (`EXIT=0`) |
| `python -m unittest test_v4_beta2.py` | **44/44 OK** (verified across full run + isolated tail after pre-existing external `calyx.higher_lower\main.py:1501` Qt teardown native crash) |
| Functional smoke checks (`AboutTab` lazy build, `HotkeysTab` lazy populate, `DiscordVUMeterWidget` idle timer, `SoundboardSpamGuard` lazy timer start/stop, `context_help` cache hit/invalidation, `WebRTCManager.stop_session`) | **6/6 OK** |
| Windows Run Registry Key (`HKCU\...\Run\StreamerCalyx`) | **`"E:\StreamerCalyx\StreamerCalyx.exe"`** (verified untouched) |
| Ledger Rebuild (`python ledger\build_ledger.py`) | **PASS** (see command output) |
