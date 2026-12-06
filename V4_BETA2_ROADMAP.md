# Streamer Calyx — v4.0.0-beta.2 Update Roadmap 🗺️
## Role-Based Setup Wizard, Sidebar Role Pill, Dynamic Tab & Daemon Hiding, and Personal Discord Going-Live Webhook

**Target Release**: `v4.0.0-beta.2` (`develop` / Beta & Early Access channel)  
**Prerequisite Baseline**: `v4.0.0-beta.1` (Phases 1–14 in [`ROADMAP.md`](ROADMAP.md))  
**Scope Note**: Standalone implementation specification for `v4.0.0-beta.2`. Does **not** alter `ROADMAP.md` or any existing runtime files until executed.

---

## 🎯 Core Objectives

1. **Resolve 5 Onboarding & Wizard Regressions** uncovered during code audit (`setup_wizard.py`, `main.py`, `director_tab.py`, `cycler_engine.py`, `auto_clip_engine.py`).
2. **Introduce a First-Class Role Profile Engine** (`streamer`, `content_creator`, `director`, `hybrid` + `director_subrole`: `p2p` | `lan` | `chat_mod`) driven by both **Screen 1 of the Setup Wizard** and a **1-Click Sidebar Role Switcher Pill** (`[🎙️ Streamer ▾]`).
3. **Hide Non-Pertinent UI Tabs & Sleep Unused Daemons**: Cleanly hide irrelevant sidebar buttons, auto-hide empty sidebar categories, keep the collapsed header dropdown 1:1 synchronized, scope sub-tabs/hotkeys/plugins per role, and **stop unused background listeners/ports** (preventing idle CPU drain and unnecessary Windows Firewall prompts).
4. **Add a Personal Discord "Going Live" Webhook + Creator Socials Auto-Seeder**: Allow users to connect their **own** Discord `#going-live` webhook (strictly isolated from the developer's private Calyx Support Bot per `docs/adr/ADR-005-announcement-studio-zero-autopost.md`) and seed `CyclerEngine` / `DirectorTab.stream_url` from their linked social handles.
5. **Rebuild `SetupWizardDialog` (`setup_wizard.py`)** into a dynamic **role-branching onboarding wizard** surfacing multi-platform account linking (**Twitch**, **YouTube Live**, **Kick**, **Discord Webhook**, **StreamElements / Streamlabs** plugins), monitor identification, audio calibration, scene auto-import, co-host passkey setup, and single-popup first-run onboarding.

---

## 🏗️ Architecture Overview

```text
┌────────────────────────────────────────────────────────────────────────────┐
│               Onboarding & Role Switch Entry Points                        │
│  • SetupWizardDialog (First-Run & System -> Re-run Setup Wizard)           │
│  • Top-Left Sidebar Role Pill: [🎙️ Streamer ▾] / Collapsed Header Pill     │
└─────────────────────────────────────┬──────────────────────────────────────┘
                                      │ RedBorderOverlay.set_role_profile()
          ┌───────────────────────────┼───────────────────────────┐
          ▼                           ▼                           ▼
┌─────────────────────┐  ┌─────────────────────────┐  ┌──────────────────────┐
│ UI Visibility Engine│  │ Background Daemon Gate  │  │ Outbound Social Hub  │
│ (SettingsWindow)    │  │ (RedBorderOverlay)      │  │ & Discord Webhook    │
├─────────────────────┤  ├─────────────────────────┤  ├──────────────────────┤
│ • Show/Hide nav_btn │  │ • AutoClipEngine (20Hz) │  │ • DiscordWebhookWrkr │
│ • Hide empty cats   │  │ • SoundboardLAN (59651) │  │ • Go-Live Checkboxes │
│ • Rebuild collapsed │  │ • SLOBS Pipe Watchdog   │  │ • IFTTT Webhook Act  │
│   dropdown 1:1      │  │ • TwitchEventSubClient  │  │ • Creator Socials -> │
│ • Scope Main/Audio/ │  │ • Gateway YT Poll (20s) │  │   Cycler & stream_url│
│   Director/Hotkeys/ │  │ • Launchpad Telemetry   │  │                      │
│   Plugins sub-views │  │   Timer (4s)            │  │ (Zero link to Calyx  │
│ • Safe page fallback│  │ • WebRTC Host vs Client │  │  Support Bot/ADR-005)│
└─────────────────────┘  └─────────────────────────┘  └──────────────────────┘
```

---

## 🔧 Phase 1: Pre-Flight Bug Fixes & First-Run Lifecycle Consolidation

Fix these 5 existing onboarding bugs first so the new wizard and role engine stand on clean plumbing.

- [ ] **1.1 Fix Streamlabs Handshake False-Positive Bug (`setup_wizard.py` lines 266–285 & `streamlabs_client.py` lines 159–183)**
  - **Root Cause**: `_test_slobs_conn()` currently checks `getattr(client, "is_connected", False)` without calling the method (`client.is_connected()`). Because `StreamlabsClient.is_connected` is a bound method, it always evaluates `True`, falsely showing `🟢 Connected! Streamlabs / OBS bridge is active and ready.` even when Streamlabs/OBS is closed. Additionally, its fallback checks `hasattr(client, "connect")`, whereas the real method in `StreamlabsClient` is `connect_client()`.
  - **Fix**:
    - Always check `client.is_connected()` with parentheses.
    - Before testing, call `client.configure_connection(mode=..., host=..., port=..., token=...)` using the wizard's current connection fields.
    - If `not client.is_connected()`, invoke `ok = client.connect_client()`.
    - Ensure UI displays accurate green (`🟢 Connected`) vs. amber (`🟡 Not reachable right now`) feedback with actionable troubleshooting hints.

- [ ] **1.2 Fix Destructive "Skip Wizard" Button Behavior (`setup_wizard.py` lines 61–64, 316–352)**
  - **Root Cause**: `self.btn_skip.clicked.connect(self._on_finish)` executes `_on_finish()`, overwriting `streamer_mode`, `target_monitor_index`, and audio devices with the wizard's unsubmitted page defaults when a user tries to skip/cancel.
  - **Fix**:
    - Rename/separate `Skip Wizard` (first-run) vs. `Cancel` (re-run) and connect `btn_skip.clicked` to a dedicated `self._on_skip()` handler.
    - Inside `_on_skip()`:
      - If `not getattr(self.overlay, "setup_wizard_completed", False)`, mark `self.overlay.setup_wizard_completed = True` and call `self.overlay.save_settings()` **without** modifying any mode, monitor, audio, or account fields.
      - If re-running from `SystemTab`, make **zero** config writes.
      - Close via `self.reject()`.

- [ ] **1.3 Fix Monitor Index Attribute Mismatch (`setup_wizard.py` line 146)**
  - **Root Cause**: `_build_step_monitors()` reads `getattr(self.overlay, "monitor_index", 0)`, whereas `RedBorderOverlay` stores `self.target_monitor_index` (`main.py:647`, `695`). Every re-run of the wizard resets the monitor dropdown to index `0`.
  - **Fix**:
    - Read `cur_idx = getattr(self.overlay, "target_monitor_index", 0)`.
    - On wizard finish, update both `self.overlay.target_monitor_index` and `self.settings_win.tab_monitor.monitor_combo.setCurrentIndex(mon_idx)` (matching `RedBorderOverlay.open_settings()` at `main.py:1552`).

- [ ] **1.4 Consolidate First-Run Boot & Eliminate Stacked Popups (`main.py` lines 615–638, 1317–1350, 1562–1572)**
  - **Root Cause**: On first install (`self.is_first_run == True`), `_on_splash_done()` stays minimized in the tray and displays `show_welcome_message()` (or `BetaTelemetryDialog` on beta builds), while `_launch_first_run_wizard()` only triggers later when the user finds the tray icon and clicks Settings—creating up to 3 disconnected popups.
  - **Fix**:
    - In `RedBorderOverlay._on_splash_done()`:
      - If `self.is_first_run or not getattr(self, "setup_wizard_completed", False)`: call `QTimer.singleShot(200, self.open_settings)` so the hub + `SetupWizardDialog` launch directly as a single cohesive onboarding experience.
      - Do **not** separately pop `show_welcome_message()` or `BetaTelemetryDialog` ahead of the wizard on initial install; instead, integrate the **System Tray quick tip** and (when `is_beta_build()` is true) the **Beta Telemetry & Privacy Notice checkbox/disclosure** directly into the final page of `SetupWizardDialog` (setting `overlay.beta_telemetry_acknowledged = True` on finish/skip).
      - Keep `BetaTelemetryDialog` on subsequent startups *only* if `is_beta_build()` and `not beta_telemetry_acknowledged` (e.g., for upgrading users who already completed an older wizard).

- [ ] **1.5 Update Official Discord Link, Replace Hardcoded Author Defaults & Arm Wizard-Selected Features (`about_tab.py:329`, `director_tab.py:533`, `cycler_engine.py:22-27`, `main.py:654`, `auto_clip_engine.py:95`)**
  - **Root Cause**:
    - `AboutTab` (`about_tab.py:329`) and `SAMPLE_SOCIALS` (`cycler_engine.py:24`) still point to the old `"discord.gg/thawizanator"` invite URL instead of `https://discord.gg/YS6DRbpMpS`.
    - `DirectorTab.__init__()` hardcodes `self.stream_url = "https://twitch.tv/thawizanator"` (`director_tab.py:533`).
    - `primary_hotkey_enabled` (`main.py:654`) and `auto_clip_engine.enabled` (`auto_clip_engine.py:95`) default to `False`, so finishing the wizard leaves both hotkeys and Auto-Clip silent.
  - **Fix**:
    - Update `about_tab.py:329` (`💬 Discord Community`) and default `SAMPLE_SOCIALS` in `cycler_engine.py:24` to `https://discord.gg/YS6DRbpMpS` (overridden automatically in `CyclerEngine` whenever a user enters their own Discord invite in the wizard).
    - Change `DirectorTab.stream_url` fallback default from `"https://twitch.tv/thawizanator"` to `""` (auto-derived from linked Twitch/Kick/YouTube when blank).
    - Explicitly call `overlay.set_primary_hotkey_enabled(...)` and `auto_clip_engine.enabled = True` / `start_audio_capture()` when enabled in the wizard.

---

## 🎭 Phase 2: Role Profile Engine, 1-Click Sidebar Pill & Tab Hiding Matrix

### 2.1 Configuration Schema & Backward-Compatible Migration (`main.py` `load_settings` / `save_settings`)

Add the following top-level keys to `config.json` (with safe defaults in `RedBorderOverlay.load_settings()`):

```json
{
  "role_profile": "streamer",
  "director_subrole": "p2p",
  "unlocked_tab_overrides": [],
  "creator_socials": {
    "youtube_handle": "",
    "kick_slug": "",
    "discord_invite": "",
    "tiktok_handle": "",
    "x_handle": "",
    "bluesky_handle": ""
  },
  "discord_go_live": {
    "enabled": false,
    "webhook_url_obf": "",
    "ping_target": "",
    "message_template": "🔴 **{channel}** is NOW LIVE playing **{category}**!\n**{title}**\nWatch live: {url}",
    "post_on_launch": false
  }
}
```

#### Role Values & Legacy Flag Sync
Implement `RedBorderOverlay.set_role_profile(role_profile: str, director_subrole: Optional[str] = None)`:
- Valid `role_profile` values: `"streamer"`, `"content_creator"`, `"director"`, `"hybrid"`.
- Valid `director_subrole` values: `"p2p"` (Remote Internet Director), `"lan"` (Dual-PC / Studio LAN Producer), `"chat_mod"` (Twitch Chat Moderator Only).
- Synchronize legacy boolean flags so all existing modules remain compatible:
  - `"streamer"` → `streamer_mode = True`, `content_creator_mode = True` *(retains Moments Logger + Clip Vault alongside live tools)*
  - `"content_creator"` → `streamer_mode = False`, `content_creator_mode = True`
  - `"director"` → `streamer_mode = False`, `content_creator_mode = False`
  - `"hybrid"` → `streamer_mode = True`, `content_creator_mode = True`
- **Existing User Migration Rule** (inside `load_settings()` when `"role_profile"` key is absent in `config.json`):
  1. If `d.get("director", {}).get("conn_mode") == "webrtc_client"` → `"director"`, `director_subrole = "p2p"`.
  2. Else if `d.get("content_creator_mode")` and `not d.get("streamer_mode")` → `"content_creator"`.
  3. Else if `d.get("streamer_mode")` → `"streamer"`.
  4. Else (fresh or local-only legacy install) → `"streamer"` if `not setup_wizard_completed` else `"content_creator"`.

---

### 2.2 1-Click Role Switcher Pill (`settings_ui.py` lines 1937–1945 & header bar lines 2022–2056)

- **Expanded Sidebar Pill (`self.btn_role_pill`)**:
  - Replace the static `lbl_sub = QLabel("Streamer Control Hub")` (`settings_ui.py:1940`) directly beneath `lbl_brand` with a sleek, clickable pill `QPushButton` (`objectName="btnRolePill"`).
  - Visual labels & accent borders by active state:
    - `streamer` → `🎙️ Streamer ▾` (Purple `#9146ff` accent)
    - `content_creator` → `🎬 Creator ▾` (Emerald `#10b981` accent)
    - `director` (`p2p`) → `🎛️ Director (P2P) ▾` (Sky Blue `#0284c7` accent)
    - `director` (`lan`) → `🌐 Producer (LAN) ▾` (Sky Blue `#0284c7` accent)
    - `director` (`chat_mod`) → `🛡️ Chat Mod ▾` (Sky Blue `#0284c7` accent)
    - `hybrid` → `⚡ Hybrid Mode ▾` (Amber `#f59e0b` accent)
  - Clicking opens a themed `QMenu` containing:
    - `🎙️ Live Streamer`
    - `🎬 Content Creator (Offline)`
    - `🎛️ Director / Producer / Mod ▸` submenu:
      - `☁️ Remote Director (Internet P2P)`
      - `🌐 Studio Producer (Local LAN)`
      - `🛡️ Chat Moderator Only`
    - `⚡ Hybrid (All Tools Unlocked)`
    - *Separator*
    - `🚀 Re-run Setup Wizard...` (opens `SetupWizardDialog(self)`)
- **Collapsed Sidebar Pill (`self.btn_role_pill_compact`)**:
  - Add a compact `36×28px` icon+caret button in `header_row` next to `btn_toggle_sidebar`, visible **only** when `self.is_sidebar_collapsed` is `True`, sharing the exact same `QMenu` so portrait/compact-display users keep 1-click switching.
- **Non-Destructive Switching Guarantee**:
  - Flipping roles via the pill **never wipes** saved OAuth tokens, Discord webhooks, scenes, passkeys, or replay folder paths—it only changes active visibility, scoped sub-views, and background daemons.
- **Keep `MainTab` Synced**:
  - Update `MainTab` (`settings_ui.py:318-340`) so `chk_streamer` and `chk_content_creator` stay synchronized or display a clear active-role banner (`Current Profile: 🎬 Content Creator — Switch anytime using the top-left role pill`) so toggling checkboxes in `MainTab` doesn't fight the Role Pill.

---

### 2.3 Complete Sidebar Tab Hiding & Scoped Sub-View Matrix (`settings_ui.py`)

Implement `SettingsWindow.update_role_profile_state()` (superseding the narrow `update_streamer_mode_state()` at `settings_ui.py:2406`). Unlike the old behavior that only disabled `btn_nav_autoclip` with a `🔒` icon, **hidden views must actually be hidden (`btn.setVisible(False)`)** cleanly from the sidebar and collapsed dropdown.

| Page Idx | Sidebar Item (`PAGE_TITLES`) | 🎙️ Streamer | 🎬 Content Creator | 🎛️ Director (`p2p` / `lan`) | 🛡️ Director (`chat_mod`) | ⚡ Hybrid | Role-Specific Sub-View Scoping |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `11` | 🚀 Launchpad | ✅ **Home** | ❌ Hidden | ❌ Hidden | ❌ Hidden | ✅ **Home** | Shows Discord Go-Live option (`streamer` / `hybrid`). |
| `0` | 🏠 Main | ✅ Visible | ✅ **Home** *(if Auto-Clip off)* | ✅ Visible | ✅ Visible | ✅ Visible | Hide `grp_moments` (`Offline Moments Logger`) when role is `director`. |
| `2` | 🎨 Alert Overlay | ✅ Visible | ✅ Visible | ❌ Hidden | ❌ Hidden | ✅ Visible | Border highlight styles & breathing effects. |
| `14` | 🎧 Audio & Routing | ✅ Visible | ✅ Visible | 🟡 Scoped | 🟡 Scoped | ✅ Visible | In `director`, hide `grp_in` (Broadcast Mic Capture) and keep `grp_out` (Soundboard Output) visible. |
| `9` | 🔊 Soundboard | ✅ Visible | ✅ Visible | ✅ Visible | ❌ Hidden | ✅ Visible | Remote directors trigger host soundboard over P2P/LAN. |
| `10` | 🎙️ Auto-Clip/Markers | ✅ Visible | ✅ **Home** *(if Auto-Clip on)* | ❌ Hidden | ❌ Hidden | ✅ Visible | In `content_creator`, hide Twitch live-marker warnings and emphasize **Clip Vault** + **Premiere/DaVinci/YouTube Export**. |
| `3` | 🟣 Twitch Macros | ✅ Visible | ❌ Hidden | ✅ Visible | ✅ **Home** | ✅ Visible | In `director`, relabel `Broadcaster Channel:` to `🎯 Target Streamer's Channel:` so `@mod` targets `@streamer`. |
| `15` | 🌐 Multi-Platform | ✅ Visible | ❌ Hidden | ❌ Hidden | ❌ Hidden | ✅ Visible | Hosts Twitch, YouTube Live, Kick & Discord Going-Live Webhook settings. |
| `5` | ⏱️ Chronos Timers | ✅ Visible | ✅ Visible | ❌ Hidden | ❌ Hidden | ✅ Visible | Session countdowns/stopwatches for streams & recordings. |
| `6` | 📜 Rotating Text | ✅ Visible | ❌ Hidden | ❌ Hidden | ❌ Hidden | ✅ Visible | Live stream trivia/socials ticker. |
| `7` | 🎬 Stream Director | ✅ Visible | ❌ Hidden | ✅ **Home** | ❌ Hidden | ✅ Visible | In `director`, hide `🌐 Remote` Host tab (`tab 2`), hide `📡 Push Sync to Directors` (`btn_push_sync`), lock `combo_conn_mode` to `webrtc_client` (`p2p`) or `remote` (`lan`). |
| `1` | 🖥️ Monitor Setup | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | Display picker for border overlay or Director dock. |
| `8` | 🎮 Hotkeys & Peripherals | ✅ Visible | 🟡 Scoped | 🟡 Scoped | 🟡 Scoped | ✅ Visible | `HotkeysTab` hides cards (`HotkeyCardWidget`) & filter dropdown categories belonging to hidden tabs. |
| `16` | 🧩 Plugins & Add-ons | ✅ Visible | 🟡 Scoped | 🟡 Scoped | 🟡 Scoped | ✅ Visible | In `director`, auto-suspend `service_provider` host plugins (`calyx.streamelements`, `calyx.streamlabs`) without uninstalling; highlight `calyx.backstage_chat` & `calyx.teleprompter`. |
| `4` | ⚙️ System | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | Updates, theme, `Re-run Setup Wizard` button. |
| `12` | 📑 Logs | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | Session logs & bug reporting. |
| `17` | ❓ Help | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | Help & documentation. |
| `13` | 🌸 About | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | ✅ Visible | Botanical lore & version ledger. |

#### Implementation Rules for `SettingsWindow` Hiding Logic
1. **Empty Category Cleanup**: After setting visibility on every nav button (including dynamic plugin buttons in `_dynamic_plugins`), check each `cat_id` in `_cat_containers`. If **zero** child buttons in `cat_box` are visible for the active role, call `hdr_btn.setVisible(False)` and `cat_box.setVisible(False)`. Otherwise restore `hdr_btn.setVisible(True)` and honor `_collapsed_categories`.
2. **1:1 Collapsed Dropdown Sync (`_rebuild_collapsed_nav_combo`)**: Filter `SIDEBAR_CATEGORIES` and `dyn_by_cat` using the exact same visibility predicate so `combo_collapsed_nav` never lists hidden tabs or empty category separators.
3. **Active Page Safety Redirect**: Whenever `update_role_profile_state()` hides the currently displayed `stacked_pages.currentIndex()`, immediately redirect via `self.set_view_index(default_home_idx)` for that role (`11` for Streamer/Hybrid, `10` or `0` for Content Creator, `7` for Director P2P/LAN, `3` for Chat Mod).
4. **`set_view_index(idx)` Guard**: Prevent navigation to hidden page indices unless `idx` is in `overlay.unlocked_tab_overrides`.
5. **`HotkeysTab` Scoping (`hotkey_tab.py:843-891`)**: Filter visible `HotkeyCardWidget` entries by active role:
   - `content_creator`: keep `primary_overlay`, `moment_bookmark`, `soundboard_stop_all`, `chronos_*`. Hide `macro_*`, `cycler_*`, `director_*`.
   - `director` (`p2p`/`lan`): keep `macro_*`, `director_*`, `soundboard_stop_all`. Hide `primary_overlay`, `moment_bookmark`, `chronos_*`, `cycler_*`.
   - `director` (`chat_mod`): keep `macro_*`. Hide all others.
   - Dynamically adjust `combo_filter` items to omit empty categories.
6. **Dynamic Plugin Category Gating**: Allow `unlocked_tab_overrides` in `config.json` (plus a small `"Show Hidden / Unlock All Tools"` link in `SystemTab` or Hybrid toggle) for power users who want a single hidden tab back without leaving their role.

---

## 💤 Phase 3: Background Daemon & Port Gatekeeper

Hidden features must **not** continue burning CPU cycles, polling named pipes, opening TCP server sockets, or throwing Windows Firewall prompts in the background. Implement `RedBorderOverlay.apply_role_daemons()`:

| Background Service / Thread | Current Behavior (Bug) | Target Gated Behavior by Role |
| :--- | :--- | :--- |
| **`SoundboardLANServer`** (`director_tab.py:613`, TCP Port `59651`) | Unconditionally starts 1.5s after init on **every** PC. | Start **only** when `role_profile in ("streamer", "hybrid")`. Call `soundboard_lan_server.shutdown()` immediately when switching to `content_creator` or `director`. |
| **`StreamlabsClient._watchdog`** (`streamlabs_client.py:70`, 3s timer) | Unconditionally polls `\\.\pipe\slobs` or WS every 3s. | Add `pause_watchdog()` / `resume_watchdog()` on `StreamlabsClient`. Pause when `role_profile == "director"` and `director_subrole == "chat_mod"`. In `director` (`p2p`), ensure `configure_connection(mode="webrtc_client")` so local pipe polling never runs. |
| **`AutoClipEngine` Audio Capture** (`auto_clip_engine.py:249`, 20Hz WASAPI) | Follows `streamer_mode \|\| content_creator_mode`. | Keep stopped when `role_profile == "director"`. Active when `role_profile in ("streamer", "content_creator", "hybrid")` **and** `auto_clip_engine.enabled` is `True`. |
| **`TwitchEventSubClient`** (`main.py:555`, `1174`) | Starts whenever `twitch_token` exists. | Call `twitch_eventsub.stop()` when `role_profile == "content_creator"`. Active for `streamer`, `director`, and `hybrid` when authenticated. |
| **`MultiPlatformGateway._watchdog_timer`** (`platform_gateway.py:484`, 20s YouTube poll) | Runs whenever YouTube token exists. | Stop timer when `role_profile in ("content_creator", "director")`. |
| **`StreamLaunchTab.telemetry_timer`** (`stream_launch_tab.py:520`, 4s poll) | Runs continuously in background even when Launchpad isn't used. | Stop timer when `Launchpad` is hidden (`content_creator`, `director`); start when `streamer` or `hybrid`. |
| **`WebRTCManager` Host / Client & `lan_video_server`** (`director_tab.py`) | Tied loosely to UI toggle. | Tear down `host_webrtc` + `lan_video_server` on switch out of `streamer`/`hybrid`; tear down `client_webrtc` on switch out of `director`. |
| **`PluginManager` Host-Only Plugins** (`plugin_engine.py`) | All enabled plugins remain loaded across roles. | Maintain a runtime `_role_suspended_plugins` set: when entering `director` role, temporarily unload plugins declaring `"service_provider"` (e.g., `calyx.streamelements`, `calyx.streamlabs`) without editing `plugin_state.json`; re-mount them automatically when switching back to `streamer`/`hybrid`. |

---

## 💬 Phase 4: Personal Discord "Going Live" Webhook & Creator Socials Seeder

> [!IMPORTANT]
> **Strict Isolation Guarantee (`ADR-005`)**: This feature posts **only** to a user-provided Discord Server Webhook URL (`discord.com/api/webhooks/...`) owned by the user for their own `#going-live` channel. It shares **zero** code, tokens, or endpoints with the private Calyx Support Bot (`Announcement Studio`). Never auto-post without explicit user opt-in (`post_on_launch` or manual click).

- [ ] **4.1 Create Outbound Discord Webhook Service (`discord_webhook.py` or helper in `platform_gateway.py`)**
  - **URL Validation**: Validate against `^https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/\d+/[\w-]+$`. Reject invalid or empty URLs cleanly with user-friendly warnings.
  - **Secret Storage**: Store encrypted/obfuscated URL in `discord_go_live.webhook_url_obf` using `_obfuscate_secret()` / `_deobfuscate_secret()` (`platform_gateway.py:39-58`). Mask input field with `QLineEdit.EchoMode.Password` + `👁️` reveal toggle.
  - **`DiscordWebhookWorker(QThread)`**:
    - Performs non-blocking HTTP `POST` (`Content-Type: application/json`, `User-Agent: StreamerCalyx/4.0`, `timeout=10`).
    - Supports placeholders in `message_template`: `{channel}`, `{title}`, `{category}`, `{url}`, `{platforms}`.
    - Builds a rich Discord Embed (`embeds: [{ title, description, url, color, timestamp, footer: { text: "Streamer Calyx • Mission Control" } }]`, color matching active primary platform: Twitch `#9146ff` / YouTube `#ef4444` / Kick `#53fc18`), plus optional `content` ping (`@everyone`, `@here`, or `<@&ROLE_ID>`).
    - Handles HTTP `429` rate limits (`Retry-After`) and surfaces success/error signals cleanly to UI & `debug_logger`.
  - **Anti-Spam Duplicate Guard**: Record `_last_live_post_ts` in memory and prevent duplicate automatic `"Go for Launch"` posts within 300 seconds unless triggered manually via `[📨 Send Test Embed]` or `[💬 Post Live Card Now]`.

- [ ] **4.2 Integrate into `MultiPlatformGatewayTab`, `StreamLaunchTab` & `IFTTTRuleEngine`**
  - **`gateway_tab.py` (`MultiPlatformGatewayTab`)**:
    - Add **Card 4.5: `💬 Personal Discord "Going Live" Webhook`**:
      - Checkbox: `Enable Discord Going-Live Webhook`
      - Masked `Webhook URL:` input + `👁️` show/hide toggle
      - `Ping Target (optional):` dropdown/input (`None`, `@everyone`, `@here`, or custom `<@&RoleID>`)
      - `Message Template:` input with live token hint (`{channel}`, `{title}`, `{category}`, `{url}`)
      - `[📨 Send Test Embed]` button + inline status label (`✅ Test card delivered` / `⚠️ HTTP error`).
  - **`stream_launch_tab.py` (`StreamLaunchTab`)**:
    - Under `Automated Actions on 'Go for Launch'` (`stream_launch_tab.py:239-266`), add `self.chk_launch_discord = QCheckBox("💬 Post 'Going Live' to Discord")` (enabled only when a valid webhook URL is configured; persists to `discord_go_live.post_on_launch`).
    - Under `Automated System Telemetry & Readiness`, add `self.lbl_chk_discord` status indicator (`Armed` / `Not Configured`).
    - In `_on_master_launch_clicked()` (`stream_launch_tab.py:701`), dispatch `DiscordWebhookWorker` asynchronously if `chk_launch_discord.isChecked()`, pulling title/category from `MultiPlatformGatewayTab` (`txt_meta_title` / `txt_meta_category`) or SLOBS/Twitch cache and URL from `twitch.tv/<channel>` / Kick / YouTube.
  - **`deorbit_engine.py` (`IFTTTRuleEngine`)**:
    - Add `("send_discord_webhook", "💬 Post Custom Message to Discord Webhook")` to `IFTTT_ACTIONS` (`deorbit_engine.py:22-32`) so users can also post `"Stream Ended / VOD Live"` or custom alerts via IFTTT rules!

- [ ] **4.3 Creator Socials Auto-Seeder (`cycler_engine.py` & `director_tab.py`)**
  - Add `seed_creator_socials(overlay)` helper:
    - Reads `overlay.twitch_channel`, `platform_gateway.yt_channel_title` / `creator_socials.youtube_handle`, `platform_gateway.kick_channel_slug`, and `creator_socials` (`discord_invite`, `tiktok_handle`, `x_handle`, `bluesky_handle`).
    - If `DirectorTab.stream_url` is blank (or still equals legacy default), auto-sets it to `https://twitch.tv/<twitch_channel>` (falling back to `https://kick.com/<kick_slug>` or `https://youtube.com/<youtube_handle>`).
    - If `CyclerEngine.items` is empty or unchanged from factory `SAMPLE_SOCIALS`, generates personalized social rotation slides (`"Follow on Twitch: twitch.tv/..."`, `"Join our Discord: discord.gg/..."`, `"Watch Shorts on TikTok: @..."`, etc.).
    - Also add a `[🔄 Sync Socials from Wizard/Accounts]` button on `CyclerTab` (`cycler_tab.py`) so users can refresh their social rotation cards anytime.

---

## 🪄 Phase 5: Role-Branching Interactive Setup Wizard (`setup_wizard.py`)

Rebuild `SetupWizardDialog` (`680×540` minimum/default responsive layout inside a scroll-safe `QStackedWidget`) with **dynamic route computation** (`self._route_pages: List[str]`), updating `STEP X OF Y` dynamically as the user selects or changes their Role on Screen 1.

### Screen 1 (`page_role`): Role Selection, Sub-Role & Theme *(Shared Entry Screen)*

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  STEP 1  •  Welcome to Streamer Calyx               [📂 Restore Backup...] │
├────────────────────────────────────────────────────────────────────────────┤
│  How do you plan to use Streamer Calyx?                                    │
│  We'll tailor your setup steps and hide tools you don't need.              │
│                                                                            │
│  (•) 🎙️  LIVE STREAMER                                      [Recommended]  │
│      Live OBS/SLOBS control, multi-platform markers (Twitch/YT/Kick),      │
│      Discord Going-Live webhook, Auto-Clip, Launchpad & overlays.          │
│                                                                            │
│  ( ) 🎬  CONTENT CREATOR (Offline Recording & Editing)                     │
│      Auto-Clip Replay Vault, Moments Logger, Teleprompter, Timers &        │
│      Soundboard — zero live streaming accounts required.                   │
│                                                                            │
│  ( ) 🎛️  DIRECTOR / PRODUCER / MOD                                         │
│      Co-host or moderate for another channel:                              │
│      └─ Sub-Mode: (•) ☁️ Remote P2P   ( ) 🌐 Studio LAN   ( ) 🛡️ Chat Mod  │
│                                                                            │
│  [ ] ⚡ I wear multiple hats (Hybrid Mode — keep all tools unlocked)       │
│  Theme: [ Auto (Match Windows Theme) ▾ ]                                   │
└────────────────────────────────────────────────────────────────────────────┘
│  [Skip Wizard]                                         [◀ Back]  [Next ▶]  │
└────────────────────────────────────────────────────────────────────────────┘
```

- Changing `Theme` (`system` / `dark` / `light`) applies `theme_manager.apply_theme_to_window(self, pref)` live on the wizard itself.
- Clicking `[📂 Restore Backup...]` allows selecting an existing `config.json` to import and skip manual setup.

---

### Route A: 🎙️ Live Streamer (or ⚡ Hybrid) — 6 Steps

1. **Step 1 (`page_role`)**: Role + Theme.
2. **Step 2 (`page_streamer_accounts`) — Connect Broadcast & Social Accounts** *(all optional, non-blocking)*:
   - **🟣 Twitch**: `[🔑 Link Twitch Account]` launching existing `TwitchAuthWorker` (`localhost:17563`) → shows connected `@display_name` + `[Affiliate/Partner]` badge.
   - **🔴 YouTube Live**: `YouTube @Handle` field + collapsible **"Google Live API OAuth2 (Optional)"** (`Client ID`, `Client Secret`, `[🔑 Sign In with Google]` via `YouTubeOAuthWorker`).
   - **🟢 Kick**: `Channel Slug (@name)` + `[🔍 Verify Public]` (`fetch_kick_public_channel`) + collapsible **"Kick Webhook / OAuth2 (Optional)"** (`Webhook URL`, `Kick Client ID`, `[🔑 Link Kick OAuth]`).
   - **💬 Discord Going-Live Webhook**: Masked Webhook URL + `[📨 Send Test]` + `[x] Auto-post when I click 'Go for Launch'`.
   - **📱 Creator Social Handles (Collapsible)**: `Discord Invite (discord.gg/...)`, `TikTok @`, `X @`, `Bluesky @` → auto-seeds `CyclerEngine` & `DirectorTab.stream_url`.
3. **Step 3 (`page_display_overlay`) — Display & Border Alert Overlay**:
   - `[🖥️ Identify All Monitors]` (`overlay.identify_monitors()`) + Monitor dropdown (`target_monitor_index`).
   - Quick Border Color Swatches (`#ff0000` Red, `#9146ff` Twitch Purple, `#53fc18` Kick Green, `#38bdf8` Cyan, `Custom...`) + `[⚡ Test Flash]`.
   - `[x] Enable Primary Highlight Hotkey` (`primary_hotkey_enabled = True`) + inline key recorder (`Ctrl + Numpad +`).
4. **Step 4 (`page_audio_autoclip`) — Audio Routing & Acoustic Auto-Clip**:
   - **Broadcast Input Device** (Mic / VoiceMeeter B3) + `[🩺 5s Audio Diagnostics]` (`AudioDiagnosticsDialog`).
   - **Soundboard Output Device** + `[🔔 Test Chime]` (`soundboard_engine.play_marker_chime()`).
   - `[x] Enable Auto-Clip & Hype Detection` (`auto_clip_engine.enabled = True`) + **Voice Profile** (`dynamic`, `deep`, `mid`, `high`) + **Genre Preset** (`default`, `horror`, `comedy`, `fps`) + optional **Replay Folder** `[📂 Browse...]`.
5. **Step 5 (`page_slobs_cohost`) — OBS / Streamlabs Bridge & Remote Co-Host Gate**:
   - Transport selector: `🖥️ Local PC (Named Pipe)` vs. `🌐 Dual-PC LAN (WebSocket)` (Host IP, Port `59650`, API Token, `[⚡ Auto-Detect]`).
   - `[🔌 Test Connection & Import Scenes]` (runs fixed `client.connect_client()`, pulls scenes & audio sources into `DirectorTab`, and populates **Active Gameplay Scene(s)** whitelist for Auto-Clip + **De-Orbit Outro Scene**).
   - Optional toggle: `[ ] Allow a Remote Director / Mod (Internet P2P)` → generates `DIR-XXXX-XXXX` passkey, optional `@cohost_twitch` input, role preset (`Chat & Soundboard Only` | `Audio Mixer` | `Full Control`), and `[📋 Copy Mod Invite Bundle]` (`Channel: ... | Passkey: ...`).
6. **Step 6 (`page_finish`) — Starter Plugins, System Lifecycle & Summary**:
   - Checkboxes for official core plugins (`CORE_PLUGIN_CATALOG` in `plugin_engine.py`): `⚡ StreamElements`, `🟢 Streamlabs`, `🎬 Ending Credits`, `📜 Backstage Teleprompter`, `🔐 Encrypted Peer Chat` (+ community catalog check if cached).
   - `[ ] Start Streamer Calyx automatically with Windows` (`start_on_boot`) + `Update Channel` (`Stable` / `Beta / Early Access`).
   - Integrated Beta Telemetry summary box (if `is_beta_build()`) + System Tray tip.
   - Live summary of configured items → **`🚀 Finish & Open Launchpad`** (switches `SettingsWindow` to `idx 11`).

---

### Route B: 🎬 Content Creator (Offline Recording & Editing) — 5 Steps

1. **Step 1 (`page_role`)**: Select `Content Creator` + Theme.
2. **Step 2 (`page_creator_profile`) — Creator Identity & Optional Discord Webhook**:
   - Optional handles (`YouTube @Handle`, `TikTok @`, `Discord Invite`, `X / Bluesky @`) used for **Clip Vault YouTube/Premiere/DaVinci exports**, **Ending Credits**, and **Rotating Text**.
   - Optional **Personal Discord Webhook** (e.g., for posting `"New Recording / Video Drop"` or IFTTT notifications). Zero Twitch/YouTube OAuth required.
3. **Step 3 (`page_display_overlay`) — Display & Recording Alert Overlay**:
   - `[🖥️ Identify All Monitors]` + Target Monitor dropdown + Border Color Swatches + `[⚡ Test Flash]` + Primary Highlight Hotkey toggle.
4. **Step 4 (`page_creator_vault`) — Audio, Replay Vault & Moment Bookmarks**:
   - Broadcast Mic Input + `[🩺 5s Calibrate]` and Soundboard Output + `[🔔 Test Chime]`.
   - **OBS / SLOBS Replay Folder (`replay_dir`)** + `[📂 Browse...]` + `[x] Auto-rename saved replay clips with reaction tags`.
   - `[x] Enable Auto-Clip Peak Detection` + **Genre Preset** (`default`, `horror`, `comedy`, `fps`).
   - **Moment Bookmark Shortcut** (`moment_bookmark` keyboard or XInput gamepad chord recorder, e.g., `Ctrl + Numpad -` or `Guide + B`) + brief explanation of `recording_moments.txt`.
5. **Step 5 (`page_finish`) — Creator Plugins, System & Finish**:
   - Spotlight `📜 Backstage Teleprompter` and `🎬 Ending Credits` (hide live-only provider plugins like StreamElements/Streamlabs).
   - `Start with Windows` + `Update Channel` + Beta Telemetry/Tray summary + note explaining the top-left `[🎬 Creator ▾]` Role Pill and that live streaming tabs are tucked cleanly out of sight.
   - **`✅ Finish & Open Studio`** (switches `SettingsWindow` to `idx 10` Auto-Clip/Vault if Auto-Clip enabled or `replay_dir` set, otherwise `idx 0` Main).

---

### Route C: 🎛️ Director / Producer / Mod — 4 Steps

1. **Step 1 (`page_role`)**: Select `Director / Producer / Mod` + choose Sub-Role (`☁️ Remote P2P` | `🌐 Studio LAN` | `🛡️ Chat Mod Only`) + Theme.
2. **Step 2 (`page_director_connect`) — Connect to Your Streamer**:
   - *If `p2p`*: `[📋 Paste Streamer Invite Bundle]` auto-parser (splits Channel + Passkey from clipboard/paste) + `Streamer Channel` + `Director Passkey (DIR-XXXX-XXXX)` + `[🔗 Test P2P Handshake]`.
   - *If `lan`*: `Streamer Host PC IP` + `Port (59650)` + `SLOBS API Token` + `[x] Enable Low-Latency LAN Video Preview (5 FPS)` + `[🔌 Test LAN Connection]`.
   - *If `chat_mod`*: `Target Streamer's Twitch Channel (@streamer)`.
3. **Step 3 (`page_director_identity`) — Mod Account, Dock Display & Shortcuts**:
   - **Your Twitch Account**: `[🔑 Link Your Twitch Account]` (authenticates `@mod_name`, populates `twitch_login` / `twitch_token` / `p2p_my_twitch_user`, while preserving `twitch_channel = @streamer` so mod macros fire in the streamer's channel!).
   - *(If `p2p` or `lan`)*: `Open Director Panel On Display:` dropdown + `[x] Open stream in borderless Chromium Studio App Mode`.
   - Quick Shortcut Recorders: `Toggle Director Dock` (`director_toggle`, for `p2p`/`lan`) and `Quick Mod Macro` (`macro_0`, e.g., `/shoutout [username]` or `/marker [username]`).
4. **Step 4 (`page_finish`) — Audio Output, Backstage Plugins & Finish**:
   - *(If `p2p` or `lan`)*: Soundboard Playback Output + `[🔔 Test Chime]` (no microphone input step needed!).
   - Highlight `🔐 Encrypted Peer Chat` and `📜 Backstage Teleprompter`.
   - `Start with Windows` + `Update Channel` + Beta Telemetry/Tray summary + note explaining the top-left Role Pill.
   - **`🎬 Finish & Open Control Room`** (switches `SettingsWindow` to `idx 7` Stream Director for `p2p`/`lan`, or `idx 3` Twitch Macros for `chat_mod`).

---

## 📋 Implementation File Map (Ordered Execution Checklist)

1. **`main.py`**:
   - Add `role_profile`, `director_subrole`, `unlocked_tab_overrides`, `creator_socials`, `discord_go_live` defaults, load/migration logic, and `save_settings()` serialization.
   - Implement `set_role_profile()` and `apply_role_daemons()`.
   - Update `_on_splash_done()` to open Settings + `SetupWizardDialog` cleanly on first run without stacked popups.
2. **`streamlabs_client.py`**:
   - Add `pause_watchdog()` and `resume_watchdog()` for non-SLOBS roles.
3. **`discord_webhook.py`** *(new isolated module, or inside `platform_gateway.py`)*:
   - Implement `validate_discord_webhook_url()`, `DiscordWebhookWorker(QThread)`, `DiscordGoingLiveService` with 300s anti-duplicate guard and `_obfuscate_secret()` storage.
4. **`about_tab.py`, `cycler_engine.py` & `cycler_tab.py`**:
   - Update official Discord invite link in `about_tab.py:329` and `SAMPLE_SOCIALS` (`cycler_engine.py:24`) to `https://discord.gg/YS6DRbpMpS`, implement `seed_creator_socials(overlay)`, and add `[🔄 Sync from Linked Accounts]` button.
5. **`deorbit_engine.py`**:
   - Add `send_discord_webhook` to `IFTTT_ACTIONS` and `IFTTTRuleEngine._execute_action()`.
6. **`gateway_tab.py`**:
   - Add Card 4.5 (`💬 Personal Discord "Going Live" Webhook`) with masked URL, ping target, template editor, and `[📨 Send Test Embed]`.
7. **`stream_launch_tab.py`**:
   - Add `chk_launch_discord`, `lbl_chk_discord` telemetry status, async launch dispatch in `_on_master_launch_clicked()`, and `stop_telemetry()` / `start_telemetry()` methods for Daemon Gatekeeper.
8. **`director_tab.py`**:
   - Remove hardcoded `thawizanator` default `stream_url`; gate `_ensure_lan_soundboard_server()` by role; add `set_role_profile(role, subrole)` hiding `🌐 Remote` tab & `📡 Push Sync` button in client `director` mode.
9. **`audio_tab.py`, `autoclip_tab.py`, `hotkey_tab.py`, `plugins_tab.py`, `plugin_engine.py`**:
   - Add role scoping helpers: hide `grp_in` in `AudioTab` for directors; highlight Clip Vault in `AutoClipTab` for creators; filter `HotkeysTab` cards/categories by role; suspend/restore `service_provider` plugins in `PluginManager` when in `director` role; relabel channel input in `TwitchTab` for mods.
10. **`settings_ui.py`**:
    - Build `btn_role_pill` + `btn_role_pill_compact` + role menu.
    - Replace `update_streamer_mode_state()` with `update_role_profile_state()` (hiding non-pertinent nav buttons, empty category headers, and updating `combo_collapsed_nav` 1:1 + active-tab safe fallback).
11. **`setup_wizard.py`**:
    - Fix all 5 existing bugs and implement the 3-route dynamic wizard (`Route A` 6 steps, `Route B` 5 steps, `Route C` 4 steps) with `page_role` Screen 1, account/social/Discord linking, monitor identify/color/flash, audio diagnostics/chime, SLOBS import/P2P invite bundle, plugin picks, and unified summary finish.

---

## 🧪 Phase 6: Verification & Automated QA Plan (`test_v4_beta2.py`)

Create and run headless PyQt6 + pytest unit/integration checks covering:

1. **Bug Regression Tests**:
   - `_test_slobs_conn()` returns disconnected/yellow when `StreamlabsClient.is_connected() == False` (verifying bound-method truthiness bug is fixed).
   - Clicking `Skip Wizard` on an existing config performs **zero** overwrites of `streamer_mode`, `role_profile`, `target_monitor_index`, or audio devices.
   - Re-opening `SetupWizardDialog` preserves `overlay.target_monitor_index` instead of resetting to `0`.
2. **Legacy Migration & Role Pill Tests**:
   - Loading a legacy `v3.0.2` / `v4.0.0-beta.1` `config.json` without `role_profile` migrates cleanly based on `streamer_mode`, `content_creator_mode`, and `director.conn_mode`.
   - Cycling `btn_role_pill` across `streamer` → `content_creator` → `director(p2p)` → `director(lan)` → `director(chat_mod)` → `hybrid` → `streamer`:
     - Verifies exact visible `nav_btn_*` sets match the Tab Hiding Matrix.
     - Verifies zero empty category headers remain visible.
     - Verifies `combo_collapsed_nav` mirrors visible buttons 1:1.
     - Verifies switching off an active tab redirects to the role's default home page without errors.
     - Verifies tokens, Discord webhook, scenes, and passkeys are preserved intact across switches.
3. **Daemon Gatekeeper Tests**:
   - Switching to `content_creator` or `director` stops `SoundboardLANServer` (releasing port `59651`), `MultiPlatformGateway._watchdog_timer`, and `StreamLaunchTab.telemetry_timer`.
   - Switching to `director` stops `AutoClipEngine` capture and suspends `calyx.streamelements` / `calyx.streamlabs`, then restores them on switch back to `streamer`.
4. **Discord Going-Live Webhook & Social Seeder Tests**:
   - Regex validator rejects malformed/non-Discord webhook URLs and accepts valid `discord.com/api/webhooks/...` and `discordapp.com/api/webhooks/...` URLs.
   - Webhook URL round-trips through `_obfuscate_secret()` / `_deobfuscate_secret()` without plaintext storage in `config.json`.
   - Mocked HTTP POST verifies embed payload, ping formatting, and 300s duplicate cooldown guard.
   - `seed_creator_socials()` populates `CyclerEngine` and `DirectorTab.stream_url` when user handles are entered.
5. **Setup Wizard Route Tests**:
   - Headless `QDialog` traversal of Route A (6 steps), Route B (5 steps), and Route C (4 steps for `p2p`, `lan`, `chat_mod`), verifying `STEP X OF Y` counters, final `setup_wizard_completed == True`, saved `role_profile`, and landing tab index.
