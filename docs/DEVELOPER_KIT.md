# Streamer Calyx — Developer Kit Documentation & Reference Guide

**Application Version:** `4.0.0-beta.1` (Phase 14 Modular Plugin Architecture & Service Bus)  
**Document Scope:** Plugin loader (`plugin_engine.py`, `builtin_plugins.py`), Manager UI (`plugins_tab.py`, `settings_ui.py`), all 5 official `.calyxplugin` core packages (`_monitior highlight/plugins/`), host event hooks, local host APIs, and Phase 14 verification (`test_phase14.py`), excluding `venv/`, `build/`, `dist/`, and `__pycache__/`.  
**Companion Documentation:** [API_DOCS.md](API_DOCS.md) | [API_GUIDE_B.md](API_GUIDE_B.md) | [Architecture Decision Records (ADR Index)](adr/README.md)

> **Note (Snapshot & Drift Status):** This guide reflects the exact Python source modules and `.calyxplugin` ZIP archives inspected in this session. Because `.git/` history was not inspected for commit-order comparison against every file, version-control drift status is `can't tell` per `documentation-and-adrs` rules. Observed intra-repository drift (such as `calyx.streamelements` reporting `v1.0.1` in `CORE_PLUGIN_CATALOG` / `plugin.json` while `plugins/catalog.json` lists `v1.0.0`, and `builtin_plugins.py` transitioning to empty specs) is documented explicitly in [Section 6.8](#68-architectural-rationale-trade-offs-known-gotchas-and-drift-notes).

---

## Table of Contents

- [1. Overview](#1-overview)
  - [1.1 Plugin Architecture and Runtime Topology](#11-plugin-architecture-and-runtime-topology)
  - [1.2 Storage Paths, Catalog Endpoints and Local API Surfaces](#12-storage-paths-catalog-endpoints-and-local-api-surfaces)
  - [1.3 Using This Guide](#13-using-this-guide)
  - [1.4 Security Model, 17 Permissions and 3-Tier Service Bus Authorization](#14-security-model-17-permissions-and-3-tier-service-bus-authorization)
- [2. Tutorials (Getting Started)](#2-tutorials-getting-started)
  - [2.1 Tutorial 1: Creating, Testing and Packaging Your First .calyxplugin (Developer Kit Workflow)](#21-tutorial-1-creating-testing-and-packaging-your-first-calyxplugin-developer-kit-workflow)
  - [2.2 Tutorial 2: Subscribing to Broadcast Events, Viewer Chat !commands, Channel Points and Bits](#22-tutorial-2-subscribing-to-broadcast-events-viewer-chat-commands-channel-points-and-bits)
  - [2.3 Tutorial 3: Reading and Modifying Viewer Loyalty Points via the Cross-Plugin Service Bus](#23-tutorial-3-reading-and-modifying-viewer-loyalty-points-via-the-cross-plugin-service-bus)
  - [2.4 Tutorial 4: Authoring a Scoped service_provider Plugin with Policy Controls and Audit Logging](#24-tutorial-4-authoring-a-scoped-service_provider-plugin-with-policy-controls-and-audit-logging)
  - [2.5 Tutorial 5: Integrating Local Host APIs (StreamlabsClient, Overlay Toasts, Global Hotkeys and Director Bridge)](#25-tutorial-5-integrating-local-host-apis-streamlabsclient-overlay-toasts-global-hotkeys-and-director-bridge)
  - [2.6 Tutorial 6: Publishing Signed Packages to the GitHub Core Catalog (catalog.json and MANIFEST.sha256)](#26-tutorial-6-publishing-signed-packages-to-the-github-core-catalog-catalogjson-and-manifestsha256)
- [3. Examples](#3-examples)
  - [3.1 Minimal Valid Plugin (plugin.json, MANIFEST.sha256 and main.py)](#31-minimal-valid-plugin-pluginjson-manifestsha256-and-mainpy)
  - [3.2 Event and Chat Command Handlers (on_event, on_command, dispatch_event)](#32-event-and-chat-command-handlers-on_event-on_command-dispatch_event)
  - [3.3 Service Bus Consumer Calls (Success and All Denial or Error Payloads)](#33-service-bus-consumer-calls-success-and-all-denial-or-error-payloads)
  - [3.4 Service Bus Provider Implementation (register_service, set_service_policy and _audit_cb)](#34-service-bus-provider-implementation-register_service-set_service_policy-and-_audit_cb)
  - [3.5 Local Host API Usage (get_slobs_client, get_platform_capabilities, send_chat_message, register_hotkey and get_overlay)](#35-local-host-api-usage-get_slobs_client-get_platform_capabilities-send_chat_message-register_hotkey-and-get_overlay)
  - [3.6 Automated Packaging, Integrity Inspection and Crash-Isolation Test Harness](#36-automated-packaging-integrity-inspection-and-crash-isolation-test-harness)
- [4. Glossary](#4-glossary)
- [5. Itemized Guide (API, Event, Service and Core Plugin Index)](#5-itemized-guide-api-event-service-and-core-plugin-index)
  - [5.1 Plugin Loader, Packaging and Scaffolding Functions](#51-plugin-loader-packaging-and-scaffolding-functions)
  - [5.2 CalyxAPI Methods and Permission Requirements](#52-calyxapi-methods-and-permission-requirements)
  - [5.3 PluginManager Signals and Public Methods](#53-pluginmanager-signals-and-public-methods)
  - [5.4 Manager UI, Sidebar Injection and Host Integration Hooks](#54-manager-ui-sidebar-injection-and-host-integration-hooks)
  - [5.5 Built-in Event Hooks and Chat Command Routing Index](#55-built-in-event-hooks-and-chat-command-routing-index)
  - [5.6 Cross-Plugin Service Bus Actions Index](#56-cross-plugin-service-bus-actions-index)
  - [5.7 Official Core Plugins Index (All 5 .calyxplugin Packages)](#57-official-core-plugins-index-all-5-calyxplugin-packages)
  - [5.8 Local Host APIs Available to Plugins](#58-local-host-apis-available-to-plugins)
- [6. API Reference (Loader, Core Plugins, Event Hooks, Local APIs and Field Reference)](#6-api-reference-loader-core-plugins-event-hooks-local-apis-and-field-reference)
  - [6.1 Plugin Loader, Packaging and Runtime Engine (plugin_engine.py and builtin_plugins.py)](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy)
  - [6.2 CalyxAPI Runtime Reference](#62-calyxapi-runtime-reference)
  - [6.3 Cross-Plugin and Host Service Bus Architecture](#63-cross-plugin-and-host-service-bus-architecture)
  - [6.4 Plugin Manager UI and Dynamic Sidebar Injection (plugins_tab.py and settings_ui.py)](#64-plugin-manager-ui-and-dynamic-sidebar-injection-plugins_tabpy-and-settings_uipy)
  - [6.5 Official Core Plugins Reference](#65-official-core-plugins-reference)
  - [6.6 Event Hooks and Chat Command Reference](#66-event-hooks-and-chat-command-reference)
  - [6.7 Local Host APIs Reference](#67-local-host-apis-reference)
  - [6.8 Architectural Rationale, Trade-offs, Known Gotchas and Drift Notes](#68-architectural-rationale-trade-offs-known-gotchas-and-drift-notes)
  - [6.9 Field Reference (Data Models, Manifests, Policies and Event Schemas)](#69-field-reference-data-models-manifests-policies-and-event-schemas)

---

## 1. Overview

The **Streamer Calyx Developer Kit** (Phase 14) provides a modular, permission-gated Python/PyQt6 extension platform embedded inside the Streamer Calyx desktop runtime. Third-party developers and first-party core modules package code as `.calyxplugin` ZIP bundles containing a `plugin.json` manifest, `main.py` (`CalyxPluginBase` subclass), and a `MANIFEST.sha256` integrity map. At runtime, `PluginManager` loads enabled plugins through `CalyxAPI`—a crash-isolated facade exposing 17 granular permissions, host event subscriptions, `!command` routing, a 3-tier **Cross-Plugin & Host Service Bus**, and local desktop APIs (`StreamlabsClient`, overlay toasts, global hotkeys, and host engines via `RedBorderOverlay`).

### 1.1 Plugin Architecture and Runtime Topology

```mermaid
flowchart TD
    SRC["Developer Folder or GitHub Raw Catalog"] -->|"export_folder_as_calyxplugin / download_core_plugin_archive"| PKG[".calyxplugin ZIP (plugin.json + main.py + MANIFEST.sha256)"]
    PKG -->|"inspect_calyxplugin_archive + PluginPermissionDialog"| PM["PluginManager (plugin_engine.py)"]
    PM -->|"Discover installed dirs & plugin_state.json"| LOAD["importlib.util Dynamic Loader -> CalyxPluginBase"]
    LOAD -->|"on_load(api)"| API["CalyxAPI Sandbox (17 Permissions)"]
    LOAD -->|"create_widget(settings_window)"| UI["SettingsWindow.register_plugin_page()"]

    EV["Host Event Sources (TwitchEventSubClient, AutoClipEngine, DirectorTab)"] -->|"dispatch_chat_message / dispatch_event"| PM
    PM -->|"try/except boundary -> plugin_error"| API

    API -->|"on_event / on_command / dispatch_event"| EBUS["Event & Command Bus"]
    API -->|"register_service / call_service / get_viewer_points"| SBUS["3-Tier Service Bus (streamelements, streamlabs, loyalty)"]
    API -->|"get_slobs_client / show_overlay_toast / register_hotkey / get_overlay"| HOST["Local Host APIs (StreamlabsClient, RedBorderOverlay, Engines)"]
```

### 1.2 Storage Paths, Catalog Endpoints and Local API Surfaces

| Component / Surface | Exact Path, URL or Transport | Purpose | Owner Module |
|---|---|---|---|
| **Installed Plugins Directory** | `%APPDATA%\StreamerCalyx\plugins\<plugin_id>\` | Extracted plugin code (`plugin.json`, `main.py`, `MANIFEST.sha256`) and per-plugin `config.json` | `plugin_engine.py` |
| **Plugin Enable State File** | `%APPDATA%\StreamerCalyx\plugins\plugin_state.json` | JSON map `{ "<plugin_id>": bool }` tracking enabled/disabled toggle state | `plugin_engine.py` |
| **Remote Catalog JSON** | `https://raw.githubusercontent.com/thawizanator/streamer-calyx/{develop,main}/plugins/catalog.json` | Live metadata catalog polled asynchronously by `refresh_core_catalog_async()` | `plugin_engine.py`, `plugins/catalog.json` |
| **Core Package Base URL** | `https://raw.githubusercontent.com/thawizanator/streamer-calyx/main/plugins/<id>.calyxplugin` | Default download base (`CORE_PLUGIN_BASE_URL`); automatically falls back to `/develop/plugins/` on HTTP/network failure | `plugin_engine.py` |
| **Local Core Packages (Repo)** | `_monitior highlight/plugins/*.calyxplugin` | Pre-built SHA-256 verified packages for the 5 official core plugins | `plugins/` |
| **Streamlabs Desktop Local API** | `\\.\pipe\slobs` (Windows Named Pipe), `ws://{host}:59650/api/websocket`, or WebRTC proxy | Accessed inside plugins via `api.get_slobs_client()` (`slobs_control` or `audio_ducking`) | `streamlabs_client.py` |
| **OBS / Browser Source Exports** | `%APPDATA%\StreamerCalyx\end_credits.html`, `%APPDATA%\StreamerCalyx\teleprompter.html` | Self-contained HTML/JS views exported by `calyx.ending_credits` and `calyx.teleprompter` | Core `.calyxplugin` packages |
| **External Core Plugin Endpoints** | `https://api.streamelements.com/kappa/v2`, `https://realtime.streamelements.com`, `https://streamlabs.com/api/v2.0`, `https://sockets.streamlabs.com` | Loyalty Points REST APIs and real-time Socket.IO alert streams inside core service providers | `calyx.streamelements`, `calyx.streamlabs` |

### 1.3 Using This Guide

- **1. Overview:** Explains the runtime topology, filesystem layout, catalog URLs, and 17-permission / 3-tier authorization model.
- **2. Tutorials (Getting Started):** Provides step-by-step workflows for scaffolding, event handling, consuming/providing Service Bus actions, calling local host APIs, and publishing catalog packages.
- **3. Examples:** Gives verified, copy-pasteable code snippets, JSON manifests, Service Bus responses, and error payloads.
- **4. Glossary:** Defines platform-specific terms (`CalyxAPI`, Service Bus, `MANIFEST.sha256`, Sandbox Mode, `loyalty` alias, etc.) alphabetically.
- **5. Itemized Guide:** Offers Javadoc-style quick-reference index tables linking every function, `CalyxAPI` method, `PluginManager` method/signal, event hook, Service Bus action, core plugin, and host API directly into Section 6.
- **6. API Reference:** Details exact signatures, permissions, core plugin architectures, event schemas, local host APIs, architectural trade-offs/gotchas, and 5-column field specifications.

### 1.4 Security Model, 17 Permissions and 3-Tier Service Bus Authorization

1. **Manifest Validation & Archive Integrity (`validate_manifest`, `inspect_calyxplugin_archive`):**
   - `plugin.json` must be a JSON object with non-empty `id`, `name`, `version`, and `author` fields, a `list` for `permissions`, and an `id` free of spaces or path characters (`/ \ : * ? " < > |`).
   - `.calyxplugin` archives must contain `plugin.json` and `main.py` at the ZIP root. If `MANIFEST.sha256` is present, every listed archive entry is verified via SHA-256 before loading or installation (`manifest["_has_checksum"] = True`).
2. **UI Permission Gate (`PluginPermissionDialog`):**
   - Installing local files (drag-and-drop or file picker) or downloading from the GitHub catalog displays `PluginPermissionDialog`, listing every requested permission from `PERMISSION_DESCRIPTIONS` and whether SHA-256 verification passed.
3. **17 Capability Permissions & Non-Raising Enforcement (`CalyxAPI`):**
   - `CalyxAPI` defines 17 permissions (`overlay_toast`, `config_storage`, `hotkeys`, `broadcast_events`, `slobs_control`, `audio_ducking`, `peer_chat`, `network`, `chat_read`, `chat_send`, `channel_points`, `bits`, `service_provider`, `loyalty_read`, `loyalty_write`, `alerts_read`, `bot_say`).
   - **Important:** `CalyxAPI` does **not** raise `PermissionError`. Denied calls record `"Permission denied: ..."` via `self.log(...)` and return `False` (or silently return `None` in `get_slobs_client()` / `dict(default or {})` in `get_config()`).
4. **3-Tier Cross-Plugin & Host Service Bus Authorization (`PluginManager.call_service`):**
   - When a plugin calls `api.call_service(service_name, action, **kwargs)` (including `get_viewer_points` and `modify_viewer_points`), `PluginManager` enforces three sequential checks unless `caller_id == "__host__"` (host bypass via `call_service_as_host`) or `caller_id == provider_id` (self-call):
     - **Tier 1 (Caller Manifest Scope):** Checks `scope_map.get(action)` against the caller's `manifest["permissions"]`.
     - **Tier 2 (Global Provider Scope Policy):** If `policy["allowed_scopes"]` is configured, requires `allowed_scopes.get(required_scope, False)` to be `True`.
     - **Tier 3 (Per-Plugin Override Policy):** If `caller_id` is in `policy["plugin_overrides"]`, checks `enabled` (`True`) and `scopes[required_scope]` (`True` if present).
   - Every authorized or denied third-party attempt notifies the provider's `_audit_cb` hook for live audit logging.
5. **In-Process Crash Isolation Boundary:**
   - Plugins execute inside the host Python interpreter (not separate OS subprocesses) so they can mount native PyQt6 `QWidget` tabs and access `QApplication` signals. All `on_load`, `create_widget`, `on_unload`, `CalyxAPI`, event, `!command`, hotkey, and service handler calls run inside `try/except` wrappers that capture tracebacks into `PluginManager._errors[plugin_id]` and emit `plugin_error(plugin_id, error_msg)`.

---

## 2. Tutorials (Getting Started)

### 2.1 Tutorial 1: Creating, Testing and Packaging Your First `.calyxplugin` (Developer Kit Workflow)

**Prerequisites:**
- Streamer Calyx source tree or desktop application (`Plugins & Add-ons` tab, page index `16`).
- Python 3 with `PyQt6` installed if packaging programmatically.

**Steps:**
1. Generate a starter plugin folder from **Plugins & Add-ons -> Create Starter Template...** or via Python:
   ```python
   from plugin_engine import create_plugin_template

   ok, folder_or_err = create_plugin_template(
       target_dir=r"C:\Temp\my_first_plugin",
       plugin_id="dev.my_first_plugin",
       name="My First Plugin",
       author="YourName",
   )
   ```
   This creates `plugin.json` (with `["overlay_toast", "config_storage", "broadcast_events"]`), `main.py` (`StarterPlugin(CalyxPluginBase)`), and `README.md`.
2. Edit `plugin.json` (e.g., set `"category": "STREAM TOOLS"`, `"icon": "🚀"`) and customize `StarterPlugin.on_load(api)` / `create_widget(parent)` in `main.py`.
3. Package the folder into a SHA-256 checksummed `.calyxplugin` archive using **Export Folder as `.calyxplugin`...** or:
   ```python
   from plugin_engine import export_folder_as_calyxplugin, inspect_calyxplugin_archive

   ok, pkg_path = export_folder_as_calyxplugin(
       r"C:\Temp\my_first_plugin",
       r"C:\Temp\dev_my_first_plugin.calyxplugin",
   )
   valid, manifest, msg = inspect_calyxplugin_archive(pkg_path)
   ```
4. Drag-and-drop `dev_my_first_plugin.calyxplugin` anywhere onto `SettingsWindow` (or `PluginsTab`), inspect permissions in `PluginPermissionDialog`, and click **Approve & Install Plugin**.

**Expected Outcome:**
- `export_folder_as_calyxplugin` excludes `__pycache__/`, `.git/`, `.venv/`, and `*.pyc`, computes SHA-256 hashes for all included files, and writes `MANIFEST.sha256` inside the ZIP.
- `PluginManager` extracts the package to `%APPDATA%\StreamerCalyx\plugins\dev.my_first_plugin\`, persists `"dev.my_first_plugin": true` in `plugin_state.json`, calls `on_load(api)`, and injects `create_widget()` under the declared sidebar category with a **Back to Plugins & Add-ons** header bar.

---

### 2.2 Tutorial 2: Subscribing to Broadcast Events, Viewer Chat `!commands`, Channel Points and Bits

**Prerequisites:**
- `plugin.json` declares `"broadcast_events"` (or granular `"chat_read"`, `"channel_points"`, `"bits"`), plus `"chat_send"` if replying to stream chat.
- For live Twitch Channel Points and Bits events, the linked broadcaster account must be an **Affiliate** or **Partner** (checked via `api.get_platform_capabilities()`).

**Steps:**
1. Inspect linked platform capabilities in `on_load(api)`:
   ```python
   caps = api.get_platform_capabilities()["twitch"]
   if not caps["channel_points"]:
       api.log("Channel Points unavailable (channel not linked or standard tier).")
   ```
2. Register event and command handlers using `api.on_event(...)` and `api.on_command(...)`:
   ```python
   api.on_command("!roll", self.on_roll_command)       # accepts 'chat_read' or 'broadcast_events'
   api.on_event("marker_created", self.on_marker)       # requires 'broadcast_events'
   api.on_event("channel_points", self.on_redemption)   # accepts 'channel_points' or 'broadcast_events'
   api.on_event("bits", self.on_cheer)                  # accepts 'bits' or 'broadcast_events'
   ```
3. Emit a chat reply (requires `"chat_send"`):
   ```python
   def on_roll_command(self, payload: dict) -> None:
       user = payload.get("username", "viewer")
       self.api.send_chat_message(f"@{user} rolled a 6!", platform="twitch")
   ```

**Expected Outcome:**
- `on_command("roll", ...)` automatically normalizes `"roll"` to `"!roll"` and fires whenever `PluginManager.dispatch_chat_message(payload)` receives a Twitch EventSub chat message starting with `!roll`.
- Replies above `500` characters are truncated cleanly by `send_chat_message`.

---

### 2.3 Tutorial 3: Reading and Modifying Viewer Loyalty Points via the Cross-Plugin Service Bus

**Prerequisites:**
- Either `calyx.streamelements` or `calyx.streamlabs` core plugin is installed, enabled, and configured (live credentials or **Offline Sandbox Mode** enabled).
- Your plugin's `plugin.json` includes `"loyalty_read"` and `"loyalty_write"`.
- Neither global scope toggles nor per-plugin overrides block your plugin in the provider's **Permissions** tab.

**Steps:**
1. Target the active loyalty provider automatically using `provider="auto"` (which queries service `"loyalty"`, resolving `streamelements` first, then `streamlabs`), or pass `"streamelements"` / `"streamlabs"` explicitly:
   ```python
   bal = self.api.get_viewer_points("alice", provider="auto")
   if not bal.get("ok"):
       self.api.log(f"Lookup error: {bal.get('error')}")
       return
   ```
2. Deduct a wager and award a payout using `modify_viewer_points` (always validate `"ok"` in case the provider switched to Read-Only Points):
   ```python
   if bal["points"] >= 50:
       wager = self.api.modify_viewer_points("alice", -50, reason="Mini-game entry", provider="auto")
       if wager.get("ok"):
           self.api.modify_viewer_points("alice", 100, reason="Mini-game win", provider="auto")
   ```
3. Optionally query the leaderboard or activity feed using `call_service`:
   ```python
   top5 = self.api.call_service("streamelements", "get_leaderboard", limit=5)
   ```

**Expected Outcome:**
- Successful calls return `{"ok": True, "username": "alice", "points": <int>, ...}`.
- Missing manifest permissions, disabled global scopes, per-plugin restrictions, or missing provider tokens return `{"ok": False, "error": "<reason>"}` and append an entry to the provider's live Access Audit Log.

---

### 2.4 Tutorial 4: Authoring a Scoped `service_provider` Plugin with Policy Controls and Audit Logging

**Prerequisites:**
- `plugin.json` declares `"service_provider"` in `"permissions"`.

**Steps:**
1. Register your named service inside `on_load(api)` with `actions`, `scope_map`, and an initial `policy` containing `_audit_cb`:
   ```python
   def on_load(self, api):
       super().on_load(api)
       api.register_service(
           service_name="custom_polls",
           actions={
               "get_active": self._handle_get_active,
               "cast_vote": self._handle_cast_vote,
           },
           scope_map={
               "get_active": "loyalty_read",
               "cast_vote": "loyalty_write",
           },
           policy={
               "allowed_scopes": {"loyalty_read": True, "loyalty_write": False},
               "plugin_overrides": {},
               "_audit_cb": self._on_audit,
           },
       )
   ```
2. Accept `caller_id=""` and `**kwargs` in every action handler because `PluginManager.call_service` injects `caller_id=caller_id`.
3. Update permissions live when the user toggles checkboxes in your widget via `api.set_service_policy("custom_polls", new_policy)`, and clean up in `on_unload()` with `api.unregister_service("custom_polls")` (note `PluginManager.unload_plugin` also calls `unregister_service(plugin_id)` automatically).

**Expected Outcome:**
- Other plugins discover `"custom_polls"` via `api.list_services()` and invoke actions via `api.call_service("custom_polls", "get_active")`.
- `PluginManager` enforces all 3 authorization tiers before invoking your handler and emits structured audit records to `_on_audit(ev)`.

---

### 2.5 Tutorial 5: Integrating Local Host APIs (`StreamlabsClient`, Overlay Toasts, Global Hotkeys and Director Bridge)

**Prerequisites:**
- `plugin.json` declares `"slobs_control"` (or `"audio_ducking"`), `"overlay_toast"`, `"hotkeys"`, and `"peer_chat"` / `"broadcast_events"` as needed.
- Streamlabs Desktop running locally (`\\.\pipe\slobs`) or on LAN (`ws://{host}:59650/api/websocket`).

**Steps:**
1. Acquire the shared SLOBS client through `api.get_slobs_client()` and inspect cached scenes/audio sources:
   ```python
   slobs = self.api.get_slobs_client()
   if slobs and slobs.is_connected():
       scenes = slobs.get_cached_scenes()
       audio = slobs.get_cached_audio_sources()
       slobs.set_audio_muted("Mic/Aux", True)
   ```
2. Bind a crash-isolated global hotkey (`"hotkeys"` permission):
   ```python
   self.api.register_hotkey("ctrl+shift+f9", lambda: self.api.show_overlay_toast("Plugin Hotkey Fired!", True))
   ```
3. Access host engines or Stream Director P2P chat through `api.get_overlay()` when building advanced first-party extensions:
   ```python
   ov = self.api.get_overlay()
   director = getattr(getattr(ov, "settings_window", None), "tab_director", None)
   if director and director.is_p2p_chat_connected():
       director.send_backstage_chat("Host", encrypted_packet)
   ```

**Expected Outcome:**
- Global hotkeys registered via `api.register_hotkey` are wrapped in an exception guard and automatically unhooked in `PluginManager.unload_plugin`.
- `slobs_control` mutations apply immediately over SLOBS Named Pipe / WebSocket / WebRTC proxy.

---

### 2.6 Tutorial 6: Publishing Signed Packages to the GitHub Core Catalog (`catalog.json` and `MANIFEST.sha256`)

**Prerequisites:**
- Completed plugin folder containing `plugin.json`, `main.py`, and `README.md`.

**Steps:**
1. Package the plugin with `export_folder_as_calyxplugin(src_folder, f"{plugin_id}.calyxplugin")` so `MANIFEST.sha256` is generated and embedded inside the ZIP archive.
2. Verify the archive locally using `inspect_calyxplugin_archive(pkg_path)` and assert `manifest["_has_checksum"] is True`.
3. Add or update the plugin entry in `plugins/catalog.json` (`id`, `name`, `version`, `author`, `date`, `signed`, `description`, `category`, `icon`, `permissions`, `download_url`), and if adding an official first-party core package, mirror the metadata into `CORE_PLUGIN_CATALOG` in `plugin_engine.py`.

**Expected Outcome:**
- Clicking **Refresh from GitHub** in **Plugins & Add-ons** triggers `PluginManager.refresh_core_catalog_async()`, updates the 6-column catalog spreadsheet, and lets users install the `.calyxplugin` with SHA-256 verification and `PluginPermissionDialog` review.

---

## 3. Examples

### 3.1 Minimal Valid Plugin (`plugin.json`, `MANIFEST.sha256` and `main.py`)

#### `plugin.json`
```json
{
  "id": "dev.marker_notifier",
  "name": "Marker Notifier",
  "version": "1.0.0",
  "author": "Developer",
  "description": "Logs stream markers and saves total marker count.",
  "category": "PLUGINS",
  "icon": "📌",
  "permissions": [
    "overlay_toast",
    "config_storage",
    "broadcast_events"
  ]
}
```

#### `MANIFEST.sha256` (Auto-generated by `export_folder_as_calyxplugin`)
```json
{
  "main.py": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "plugin.json": "8f434346648f6b96df89dda901c5176b10a6d83961dd3c1ac88b59b2dc327aa4",
  "README.md": "2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae"
}
```

#### `main.py`
```python
from PyQt6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget
from plugin_engine import CalyxPluginBase


class MarkerNotifierPlugin(CalyxPluginBase):
    def on_load(self, api):
        super().on_load(api)
        self.cfg = api.get_config({"marker_count": 0})
        api.on_event("marker_created", self._on_marker)

    def _on_marker(self, payload: dict) -> None:
        self.cfg["marker_count"] = int(self.cfg.get("marker_count", 0)) + 1
        self.api.save_config(self.cfg)
        self.api.show_overlay_toast(
            f"📌 Marker #{self.cfg['marker_count']}: {payload.get('label', 'Peak')}",
            True,
        )

    def create_widget(self, parent=None):
        root = QWidget(parent)
        lay = QVBoxLayout(root)
        lay.addWidget(QLabel(f"<b>Markers Observed:</b> {self.cfg.get('marker_count', 0)}"))
        btn = QPushButton("Test Toast")
        btn.clicked.connect(lambda: self.api.show_overlay_toast("Hello from Marker Notifier!", True))
        lay.addWidget(btn)
        lay.addStretch()
        return root
```

**Expected Validation Error Payloads (`validate_manifest` / `inspect_calyxplugin_archive`):**
- Missing `id`, `name`, `version`, or `author`: `(False, {}, "Missing required manifest field: 'author'.")`
- Forbidden characters in `id` (e.g., spaces or `/`): `(False, {}, "Manifest 'id' must not contain spaces or path characters.")`
- Tampered file checksum inside archive: `(False, manifest, "Integrity check failed: MANIFEST.sha256 mismatch.")`

---

### 3.2 Event and Chat Command Handlers (`on_event`, `on_command`, `dispatch_event`)

```python
from plugin_engine import CalyxPluginBase


class ChatAlertPlugin(CalyxPluginBase):
    def on_load(self, api):
        super().on_load(api)

        # Requires 'chat_read' or 'broadcast_events'
        ok_cmd = api.on_command("hello", self._on_hello_cmd)

        # Requires 'channel_points' or 'broadcast_events'
        ok_cp = api.on_event("channel_points", self._on_points)

        # Requires 'broadcast_events'
        ok_se = api.on_event("streamelements_event", self._on_se_alert)

        # Dispatching custom cross-plugin events requires 'broadcast_events'
        api.dispatch_event("custom_plugin_ready", {"plugin_id": api.plugin_id})

    def _on_hello_cmd(self, payload: dict) -> None:
        # payload normalized by TwitchEventSubClient -> PluginManager.dispatch_chat_message
        user = payload.get("display_name", payload.get("username", "viewer"))
        args = payload.get("args", [])
        self.api.log(f"!hello from {user} with args={args}")

    def _on_points(self, payload: dict) -> None:
        self.api.show_overlay_toast(
            f"🎁 {payload.get('username')} redeemed {payload.get('reward_title')}",
            True,
        )

    def _on_se_alert(self, alert: dict) -> None:
        self.api.log(f"SE alert received: {alert}")
```

**Permission Denial Behavior (No Exceptions Raised):**
- If `plugin.json` lacks `"chat_read"` and `"broadcast_events"`, `api.on_command("!hello", cb)` logs `Permission denied: chat_read (!hello)` via `debug_logger` and returns `False`.
- If `plugin.json` lacks `"channel_points"` and `"broadcast_events"`, `api.on_event("channel_points", cb)` logs `Permission denied: channel_points (channel_points)` and returns `False`.
- If `plugin.json` lacks `"broadcast_events"`, `api.dispatch_event("custom_plugin_ready", ...)` logs `Permission denied: broadcast_events (custom_plugin_ready)` and returns `False`.

---

### 3.3 Service Bus Consumer Calls (Success and All Denial or Error Payloads)

#### Calling `loyalty`, `streamelements`, and `streamlabs`
```python
# 1. Convenience helpers (provider="auto" routes via service "loyalty": streamelements -> streamlabs)
bal = self.api.get_viewer_points("alice", provider="auto")
adj = self.api.modify_viewer_points("alice", -50, reason="Roulette wager", provider="streamelements")

# 2. Direct call_service actions
top = self.api.call_service("streamelements", "get_leaderboard", limit=5)
acts = self.api.call_service("streamlabs", "get_activities", limit=10)
bot = self.api.call_service("streamelements", "bot_say", message="Round open! Type !bet <amt>")
alrt = self.api.call_service("streamlabs", "trigger_alert", message="Jackpot!", alert_type="donation")
```

**Success Payloads (`res["ok"] == True`):**
```json
{
  "ok": true,
  "username": "alice",
  "points": 450,
  "delta": -50,
  "reason": "Roulette wager",
  "provider": "streamelements"
}
```
```json
{
  "ok": true,
  "users": [
    {"username": "viewer1", "points": 1000},
    {"username": "viewer2", "points": 500}
  ],
  "provider": "streamelements",
  "sandbox": true
}
```

**All Service Bus Denial and Error Payloads (`res["ok"] == False`):**
- **Service not loaded / offline:**
  ```json
  {"ok": false, "error": "Service 'loyalty' is not available or not loaded."}
  ```
- **Unknown action name:**
  ```json
  {"ok": false, "error": "Unknown action 'reset_points' on service 'streamelements'."}
  ```
- **Tier 1 Denial (missing permission in caller's `plugin.json`):**
  ```json
  {"ok": false, "error": "Plugin 'dev.consumer' lacks manifest permission 'loyalty_read'."}
  ```
- **Tier 2 Denial (global scope disabled in provider's Permissions tab):**
  ```json
  {"ok": false, "error": "'bot_say' access is disabled in streamelements permissions."}
  ```
- **Tier 3a Denial (plugin explicitly blocked in `plugin_overrides`):**
  ```json
  {"ok": false, "error": "Plugin 'dev.consumer' is blocked by streamelements access control."}
  ```
- **Tier 3b Denial (per-plugin Read-Only Points override blocking `loyalty_write`):**
  ```json
  {"ok": false, "error": "Scope 'loyalty_write' denied for 'dev.consumer'."}
  ```
- **Provider upstream HTTP error (e.g., invalid JWT / missing channel ID):**
  ```json
  {"ok": false, "error": "HTTP 401: Unauthorized"}
  ```

---

### 3.4 Service Bus Provider Implementation (`register_service`, `set_service_policy` and `_audit_cb`)

```python
from PyQt6.QtCore import QObject, pyqtSignal
from plugin_engine import CalyxPluginBase


class _Bridge(QObject):
    audit_logged = pyqtSignal(dict)


class CustomRewardsProvider(CalyxPluginBase):
    def __init__(self):
        super().__init__()
        self.bridge = _Bridge()
        self._balances = {"alice": 250}

    def on_load(self, api):
        super().on_load(api)
        self.bridge.audit_logged.connect(
            lambda ev: self.api.log(f"AUDIT {ev['caller_id']} -> {ev['action']} allowed={ev['allowed']} ({ev['reason']})")
        )
        api.register_service(
            service_name="custom_rewards",
            actions={
                "get_points": self._get_points,
                "add_points": self._add_points,
            },
            scope_map={"get_points": "loyalty_read", "add_points": "loyalty_write"},
            policy={
                "allowed_scopes": {"loyalty_read": True, "loyalty_write": True},
                "plugin_overrides": {},
                "_audit_cb": lambda ev: self.bridge.audit_logged.emit(ev),
            },
        )

    def _get_points(self, caller_id: str = "", username: str = "", **_) -> dict:
        user = username.strip().lower()
        return {"ok": True, "username": user, "points": self._balances.get(user, 0)}

    def _add_points(self, caller_id: str = "", username: str = "", amount: int = 0, reason: str = "", **_) -> dict:
        user = username.strip().lower()
        self._balances[user] = max(0, self._balances.get(user, 0) + int(amount))
        return {"ok": True, "username": user, "points": self._balances[user], "reason": reason}

    def restrict_plugin_readonly(self, target_plugin_id: str) -> None:
        self.api.set_service_policy("custom_rewards", {
            "allowed_scopes": {"loyalty_read": True, "loyalty_write": True},
            "plugin_overrides": {
                target_plugin_id: {
                    "enabled": True,
                    "scopes": {"loyalty_read": True, "loyalty_write": False},
                }
            },
            "_audit_cb": lambda ev: self.bridge.audit_logged.emit(ev),
        })

    def on_unload(self):
        if self.api:
            self.api.unregister_service("custom_rewards")
```

**Audit Callback Payload Delivered to `_audit_cb`:**
```json
{
  "caller_id": "dev.consumer",
  "action": "add_points",
  "scope": "loyalty_write",
  "allowed": false,
  "reason": "Scope denied for plugin",
  "params": {"username": "alice", "amount": 50}
}
```

---

### 3.5 Local Host API Usage (`get_slobs_client`, `get_platform_capabilities`, `send_chat_message`, `register_hotkey` and `get_overlay`)

```python
def setup_host_integrations(api) -> None:
    # 1. Check Twitch Affiliate/Partner capabilities (no permission required)
    caps = api.get_platform_capabilities()
    # {"twitch": {"linked": True, "broadcaster_type": "affiliate", "chat": True, "channel_points": True, "bits": True}}

    # 2. Control Streamlabs Desktop scenes & audio (requires 'slobs_control' or 'audio_ducking')
    slobs = api.get_slobs_client()
    if slobs and slobs.is_connected():
        scene_id, scene_name = slobs.get_active_scene_info()
        slobs.set_audio_deflection("Music", 0.35)
        slobs.set_audio_muted("Mic/Aux", False)

    # 3. Register a crash-isolated global hotkey (requires 'hotkeys')
    api.register_hotkey("ctrl+shift+k", lambda: api.show_overlay_toast("Quick Action!", True))

    # 4. Reply to chat (requires 'chat_send'; truncated at 500 chars)
    api.send_chat_message("Automated plugin greeting!", platform="twitch")

    # 5. Access RedBorderOverlay & host engines directly (no permission required)
    overlay = api.get_overlay()
    if overlay and getattr(overlay, "soundboard_engine", None):
        overlay.soundboard_engine.play_marker_chime()
```

---

### 3.6 Automated Packaging, Integrity Inspection and Crash-Isolation Test Harness

Modeled directly on `test_phase14.py`:

```python
import os
import tempfile
from plugin_engine import (
    PluginManager,
    create_plugin_template,
    export_folder_as_calyxplugin,
    inspect_calyxplugin_archive,
)

with tempfile.TemporaryDirectory() as tmp:
    pm = PluginManager(overlay=None, plugins_dir=os.path.join(tmp, "plugins"))

    # 1. Scaffold, package, inspect, and install
    src = os.path.join(tmp, "my_addon")
    assert create_plugin_template(src, "dev.test_addon", "Test Addon", "Tester")[0]
    pkg = os.path.join(tmp, "test_addon.calyxplugin")
    assert export_folder_as_calyxplugin(src, pkg)[0]

    ok, manifest, _ = inspect_calyxplugin_archive(pkg)
    assert ok and manifest["_has_checksum"] is True
    assert pm.install_calyxplugin(pkg)[0]

    # 2. Verify crash isolation on event callback exceptions
    pm.subscribe_event("dev.test_addon", "marker_created", lambda _p: 1 / 0)
    pm.dispatch_event("marker_created", {"description": "Test"})
    info = [p for p in pm.list_plugins() if p["id"] == "dev.test_addon"][0]
    assert "division by zero" in info["error"]

    pm.stop()
```

---

## 4. Glossary

| Term | Definition |
|---|---|
| **`__host__` Caller** | Sentinel `caller_id` passed by `PluginManager.call_service_as_host` that bypasses all 3 Service Bus authorization tiers and skips `_audit_cb`. |
| **3-Tier Authorization** | Sequential Service Bus access check enforcing: (1) caller `manifest["permissions"]`, (2) provider `allowed_scopes`, and (3) per-plugin `plugin_overrides`. |
| **Audit Callback (`_audit_cb`)** | Optional function inside a service `policy` dictionary invoked whenever a non-host, non-self plugin accesses a registered service action. |
| **`CalyxAPI`** | Crash-isolated runtime API object instantiated per loaded plugin (`plugin_engine.py`), exposing 22 guarded methods across 17 permissions. |
| **`CalyxPluginBase`** | Abstract base class every plugin's `main.py` must subclass, implementing `on_load(api)`, `on_unload()`, and optional `create_widget(parent)`. |
| **`.calyxplugin`** | Standard `ZIP_DEFLATED` archive containing `plugin.json`, `main.py`, optional resources, and optional `MANIFEST.sha256`. |
| **`CORE_PLUGIN_CATALOG`** | Hardcoded catalog list in `plugin_engine.py` describing the 5 official on-demand GitHub plugins (`calyx.ending_credits`, `calyx.teleprompter`, `calyx.backstage_chat`, `calyx.streamelements`, `calyx.streamlabs`). |
| **Crash Isolation** | `try/except` boundary wrapping plugin lifecycle methods, `CalyxAPI` hooks, hotkeys, event/command listeners, and service actions so exceptions record into `PluginManager._errors` and emit `plugin_error` without crashing the host app. |
| **Developer Kit** | Phase 14.6 scaffolding and packaging workflow (`create_plugin_template`, `export_folder_as_calyxplugin`, and **Plugins & Add-ons** UI buttons). |
| **Dynamic Sidebar Injection** | `SettingsWindow.register_plugin_page()` mechanism wrapping a plugin's `QWidget` with a back button, mounting it in `stacked_pages`, and adding a button to `tools`, `overlay`, or `plugins`. |
| **`loyalty` Alias** | Virtual service name handled by `PluginManager._resolve_service_name("loyalty")`, automatically routing to `"streamelements"` first, then `"streamlabs"`. |
| **`MANIFEST.sha256`** | JSON map `{ "<posix_rel_path>": "<sha256_hex>" }` embedded in `.calyxplugin` archives and verified by `inspect_calyxplugin_archive`. |
| **Offline Sandbox Mode** | Built-in local testing mode in `calyx.streamelements` and `calyx.streamlabs` storing simulated viewer balances (`sandbox_points`) and alerts in plugin `config.json` with zero network calls. |
| **`PluginManager`** | `QObject` singleton-style orchestrator (`plugin_engine.py`) handling plugin discovery, loading/unloading, catalog downloads, event/command dispatch, hotkey registration, and the Service Bus. |
| **`plugin.json`** | Required JSON manifest at `.calyxplugin` archive root specifying `id`, `name`, `version`, `author`, `category`, `icon`, `permissions`, and optional `entry`. |
| **`plugin_state.json`** | JSON persistence file (`%APPDATA%\StreamerCalyx\plugins\plugin_state.json`) tracking enabled/disabled flags keyed by `plugin_id`. |
| **`service_provider`** | Permission string required by `CalyxAPI.register_service` and `set_service_policy` for plugins that expose actions on the Cross-Plugin Service Bus. |
| **Scoped Policy** | Dictionary (`allowed_scopes`, `plugin_overrides`, `_audit_cb`) controlling which plugins and permissions may invoke a provider's registered Service Bus actions. |

---

## 5. Itemized Guide (API, Event, Service and Core Plugin Index)

### 5.1 Plugin Loader, Packaging and Scaffolding Functions

| Symbol / Function | Module | Auth / Scope | One-Line Description |
|---|---|---|---|
| [`validate_manifest`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `plugin_engine.py` | None | Validates `plugin.json` required fields (`id`, `name`, `version`, `author`), ID character safety, and `permissions` list |
| [`inspect_calyxplugin_archive`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `plugin_engine.py` | None | Reads a `.calyxplugin` ZIP, validates `plugin.json`/`main.py`, verifies `MANIFEST.sha256`, sets `_has_checksum` |
| [`export_folder_as_calyxplugin`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `plugin_engine.py` | Local filesystem | Packages a plugin folder into a `ZIP_DEFLATED` `.calyxplugin` bundle with computed `MANIFEST.sha256` |
| [`create_plugin_template`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `plugin_engine.py` | Local filesystem | Generates a starter `plugin.json`, `main.py` (`StarterPlugin`), and `README.md` folder |
| [`get_builtin_plugin_specs`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `builtin_plugins.py` | None | Legacy hook returning `[]`; all 5 official core plugins are now distributed via GitHub `.calyxplugin` archives |

### 5.2 CalyxAPI Methods and Permission Requirements

| Method | Required Permission | Return Type | One-Line Description |
|---|---|---|---|
| [`CalyxAPI.has_permission`](#62-calyxapi-runtime-reference) | None | `bool` | Checks whether `perm` is declared in the plugin's manifest permissions |
| [`CalyxAPI.log`](#62-calyxapi-runtime-reference) | None | `None` | Writes a message to `debug_logger` tagged `"PLUGIN:<plugin_id>"` |
| [`CalyxAPI.show_overlay_toast`](#62-calyxapi-runtime-reference) | `overlay_toast` | `bool` | Displays an in-game HUD toast notification on the target monitor |
| [`CalyxAPI.get_config`](#62-calyxapi-runtime-reference) | `config_storage` | `Dict[str, Any]` | Reads `%APPDATA%\StreamerCalyx\plugins\<id>\config.json` merged onto `default` |
| [`CalyxAPI.save_config`](#62-calyxapi-runtime-reference) | `config_storage` | `bool` | Persists plugin settings dictionary to `<data_dir>\config.json` |
| [`CalyxAPI.on_event`](#62-calyxapi-runtime-reference) | `chat_read` / `channel_points` / `bits` / `broadcast_events` | `bool` | Subscribes a callback to a named host or cross-plugin event |
| [`CalyxAPI.on_command`](#62-calyxapi-runtime-reference) | `chat_read` or `broadcast_events` | `bool` | Subscribes to a normalized `!command` emitted from viewer chat |
| [`CalyxAPI.send_chat_message`](#62-calyxapi-runtime-reference) | `chat_send` | `bool` | Sends up to 500 chars to Twitch chat or `MultiPlatformGateway.dispatch_announcement` |
| [`CalyxAPI.get_platform_capabilities`](#62-calyxapi-runtime-reference) | None | `Dict[str, Any]` | Returns linked Twitch status, `broadcaster_type`, and Channel Points / Bits eligibility |
| [`CalyxAPI.register_hotkey`](#62-calyxapi-runtime-reference) | `hotkeys` | `bool` | Binds a crash-isolated global hotkey via `keyboard.add_hotkey` |
| [`CalyxAPI.get_slobs_client`](#62-calyxapi-runtime-reference) | `slobs_control` or `audio_ducking` | `StreamlabsClient \| None` | Returns the shared `StreamlabsClient` singleton (or `None` if denied/unavailable) |
| [`CalyxAPI.get_overlay`](#62-calyxapi-runtime-reference) | None | `RedBorderOverlay \| Any` | Returns the live host `RedBorderOverlay` controller instance |
| [`CalyxAPI.dispatch_event`](#62-calyxapi-runtime-reference) | `broadcast_events` | `bool` | Broadcasts a custom named event to all subscribed plugins on the Event Bus |
| [`CalyxAPI.register_service`](#62-calyxapi-runtime-reference) | `service_provider` | `bool` | Registers a named Service Bus provider with actions, `scope_map`, and access `policy` |
| [`CalyxAPI.unregister_service`](#62-calyxapi-runtime-reference) | None | `None` | Unregisters one or all services owned by this plugin |
| [`CalyxAPI.set_service_policy`](#62-calyxapi-runtime-reference) | `service_provider` | `bool` | Live-updates `allowed_scopes`, `plugin_overrides`, and `_audit_cb` for a registered service |
| [`CalyxAPI.get_service_policy`](#62-calyxapi-runtime-reference) | None | `Dict[str, Any]` | Returns a shallow copy of a registered service's active policy dict |
| [`CalyxAPI.call_service`](#62-calyxapi-runtime-reference) | Service `scope_map[action]` + Provider Policy | `Dict[str, Any]` | Invokes a registered service action through 3-tier Service Bus authorization |
| [`CalyxAPI.list_services`](#62-calyxapi-runtime-reference) | None | `List[Dict[str, Any]]` | Lists registered services, provider IDs, available action names, and required scopes |
| [`CalyxAPI.list_installed_plugins`](#62-calyxapi-runtime-reference) | None | `List[Dict[str, Any]]` | Returns metadata, load status, and permissions for all other discovered plugins |
| [`CalyxAPI.get_viewer_points`](#62-calyxapi-runtime-reference) | `loyalty_read` (+ Provider Policy) | `Dict[str, Any]` | Convenience wrapper calling `get_points` on `"loyalty"`, `"streamelements"`, or `"streamlabs"` |
| [`CalyxAPI.modify_viewer_points`](#62-calyxapi-runtime-reference) | `loyalty_write` (+ Provider Policy) | `Dict[str, Any]` | Convenience wrapper calling `add_points` on `"loyalty"`, `"streamelements"`, or `"streamlabs"` |

### 5.3 PluginManager Signals and Public Methods

| Member | Kind | Scope / Parameters | One-Line Description |
|---|---|---|---|
| [`PluginManager.plugins_changed`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `pyqtSignal()` | Qt Signal | Emitted after enable toggle, install, or uninstall mutates the registry |
| [`PluginManager.catalog_updated`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `pyqtSignal()` | Qt Signal | Emitted when background GitHub `catalog.json` fetch succeeds |
| [`PluginManager.plugin_error`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `pyqtSignal(str, str)` | `(plugin_id, error_msg)` | Emitted whenever an isolated plugin exception is captured |
| [`PluginManager.services_changed`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | `pyqtSignal()` | Qt Signal | Emitted when a Service Bus provider registers or unregisters |
| [`PluginManager.attach_settings_window`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(settings_window)` | Binds `SettingsWindow` and triggers `load_all_enabled()` |
| [`PluginManager.load_all_enabled`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `()` | Loads every enabled plugin whose `instance` is not yet loaded |
| [`PluginManager.load_plugin`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id) -> bool` | Dynamically imports `main.py`, instantiates `CalyxPluginBase`, calls `on_load` + `create_widget`, mounts page |
| [`PluginManager.unload_plugin`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id)` | Unregisters services, listeners, hotkeys, sidebar page, and calls `on_unload()` |
| [`PluginManager.set_plugin_enabled`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id, enabled)` | Updates `plugin_state.json` and loads or unloads the plugin |
| [`PluginManager.install_calyxplugin`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(archive_path) -> (bool, str)` | Inspects archive, extracts to `<plugins_dir>\<id>`, enables, and loads plugin |
| [`PluginManager.uninstall_plugin`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id) -> (bool, str)` | Unloads and removes a third-party/downloaded plugin directory from disk |
| [`PluginManager.list_plugins`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `() -> List[Dict]` | Lists all installed plugins with `is_core`, `enabled`, `loaded`, and `error` flags |
| [`PluginManager.refresh_core_catalog_async`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `()` | Spawns daemon thread fetching GitHub `plugins/catalog.json` (`develop` -> `main`) |
| [`PluginManager.list_core_catalog`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `() -> List[Dict]` | Returns remote catalog entries annotated with local `installed`, `enabled`, `loaded` states |
| [`PluginManager.download_core_plugin_archive`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id, dest_path) -> (bool, str)` | Downloads `.calyxplugin` from GitHub (`main` -> `develop` fallback) and verifies SHA-256 |
| [`PluginManager.download_and_install_core_plugin`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id) -> (bool, str)` | Synchronously downloads, verifies, and installs a core catalog plugin via a temp directory |
| [`PluginManager.subscribe_event` / `subscribe_command`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Methods | `(plugin_id, name, cb)` | Registers internal listener callbacks for events or lowercased `!commands` |
| [`PluginManager.dispatch_chat_message` / `dispatch_event`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Methods | `(payload)` / `(event_name, payload)` | Broadcasts chat/custom events across plugins inside crash-isolated wrappers |
| [`PluginManager.register_plugin_hotkey`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `(plugin_id, hotkey_str, cb) -> bool` | Registers a guarded global hotkey tracked for cleanup on unload |
| [`PluginManager.register_service` / `unregister_service`](#63-cross-plugin-and-host-service-bus-architecture) | Methods | Service Bus lifecycle | Registers/removes provider action maps, scope maps, and policies |
| [`PluginManager.set_service_policy` / `get_service_policy` / `list_services`](#63-cross-plugin-and-host-service-bus-architecture) | Methods | Policy & discovery | Updates/queries live Service Bus policies and service metadata |
| [`PluginManager.call_service` / `call_service_as_host`](#63-cross-plugin-and-host-service-bus-architecture) | Methods | Service invocation | Executes service actions with 3-tier validation (or `__host__` bypass) |
| [`PluginManager.stop`](#61-plugin-loader-packaging-and-runtime-engine-plugin_enginepy-and-builtin_pluginspy) | Method | `()` | Unloads every plugin in the registry |

### 5.4 Manager UI, Sidebar Injection and Host Integration Hooks

| Component / Method | Module | Trigger / Surface | One-Line Description |
|---|---|---|---|
| [`PluginPermissionDialog`](#64-plugin-manager-ui-and-dynamic-sidebar-injection-plugins_tabpy-and-settings_uipy) | `plugins_tab.py` | Modal Dialog | Displays author, category, SHA-256 verification status, and 17-permission descriptions |
| [`PluginsTab`](#64-plugin-manager-ui-and-dynamic-sidebar-injection-plugins_tabpy-and-settings_uipy) | `plugins_tab.py` | Settings Page `16` | Drag-and-drop installer, installed list, 6-column GitHub Core Catalog table, and Dev Kit buttons |
| [`SettingsWindow.register_plugin_page`](#64-plugin-manager-ui-and-dynamic-sidebar-injection-plugins_tabpy-and-settings_uipy) | `settings_ui.py` | Sidebar + `QStackedWidget` | Wraps plugin `QWidget` with Back button and injects nav item under `tools`, `overlay`, or `plugins` |
| [`SettingsWindow.unregister_plugin_page` / `focus_plugin_page`](#64-plugin-manager-ui-and-dynamic-sidebar-injection-plugins_tabpy-and-settings_uipy) | `settings_ui.py` | Sidebar Navigation | Removes plugin page/nav button on unload or switches view to a plugin's page |
| [`SettingsWindow.dragEnterEvent` / `dropEvent`](#64-plugin-manager-ui-and-dynamic-sidebar-injection-plugins_tabpy-and-settings_uipy) | `settings_ui.py` | Window Drag-and-Drop | Intercepts `.calyxplugin` file drops anywhere on `SettingsWindow` and launches install review |

### 5.5 Built-in Event Hooks and Chat Command Routing Index

| Event / Command Name | Emitter Module | Required Permission | One-Line Description |
|---|---|---|---|
| [`chat_message`](#66-event-hooks-and-chat-command-reference) | `main.py` (`TwitchEventSubClient`) | `chat_read` or `broadcast_events` | Dispatched for every incoming Twitch EventSub chat message (`channel.chat.message`) |
| [`!<command>` (`on_command`)](#66-event-hooks-and-chat-command-reference) | `plugin_engine.py` (`dispatch_chat_message`) | `chat_read` or `broadcast_events` | Routes lowercased `!cmd` messages to plugins registered via `api.on_command` |
| [`channel_points`](#66-event-hooks-and-chat-command-reference) | `main.py` (`TwitchEventSubClient`) | `channel_points` or `broadcast_events` | Dispatched when an Affiliate/Partner viewer redeems a Channel Points reward |
| [`bits`](#66-event-hooks-and-chat-command-reference) | `main.py` (`TwitchEventSubClient`) | `bits` or `broadcast_events` | Dispatched when an Affiliate/Partner channel receives a Bits/Cheer event |
| [`marker_created`](#66-event-hooks-and-chat-command-reference) | `main.py` (`_handle_auto_clip_marker`) | `broadcast_events` | Fired when `AutoClipEngine` triggers a primary highlight peak (`{"description", "label"}`) |
| [`peer_chat_received`](#66-event-hooks-and-chat-command-reference) | `director_tab.py` (WebRTC `PEER_CHAT`) | `broadcast_events` | Fired when a remote Stream Director sends a backstage encrypted chat packet |
| [`streamelements_event`](#66-event-hooks-and-chat-command-reference) | `calyx.streamelements` | `broadcast_events` | Fired when StreamElements Socket.IO emits a tip, redemption, follow, sub, cheer, or raid |
| [`streamlabs_event`](#66-event-hooks-and-chat-command-reference) | `calyx.streamlabs` | `broadcast_events` | Fired when Streamlabs Socket API emits a donation, merch, follow, sub, bits, or raid |
| [`web_alert`](#66-event-hooks-and-chat-command-reference) | `calyx.streamelements`, `calyx.streamlabs` | `broadcast_events` | Unified alert envelope (`{"provider": "streamelements"\|"streamlabs", ...}`) emitted alongside provider events |

### 5.6 Cross-Plugin Service Bus Actions Index

| Service Name | Action Name | Required Scope | One-Line Description |
|---|---|---|---|
| [`streamelements` / `loyalty`](#654-calyxstreamelements-streamelements) | `get_points` | `loyalty_read` | Fetches viewer points balance and rank from Kappa v2 or local sandbox |
| [`streamelements` / `loyalty`](#654-calyxstreamelements-streamelements) | `add_points` | `loyalty_write` | Adds or deducts integer viewer points (`PUT /points/{cid}/{user}/{delta}`) |
| [`streamelements` / `loyalty`](#654-calyxstreamelements-streamelements) | `get_leaderboard` | `loyalty_read` | Returns top `1..50` users sorted by points (`GET /points/{cid}/top`) |
| [`streamelements` / `loyalty`](#654-calyxstreamelements-streamelements) | `get_activities` | `alerts_read` | Fetches recent `1..50` StreamElements activities (`GET /activities/{cid}`) |
| [`streamelements` / `loyalty`](#654-calyxstreamelements-streamelements) | `bot_say` | `bot_say` | Posts up to 500 chars to chat via StreamElements Bot (`POST /bot/{cid}/say`) |
| [`streamlabs` / `loyalty`](#655-calyxstreamlabs-streamlabs) | `get_points` | `loyalty_read` | Fetches viewer points balance from Streamlabs v2.0 REST or local sandbox |
| [`streamlabs` / `loyalty`](#655-calyxstreamlabs-streamlabs) | `add_points` | `loyalty_write` | Adds or subtracts integer points (`POST /points/add` or `/points/subtract`) |
| [`streamlabs` / `loyalty`](#655-calyxstreamlabs-streamlabs) | `get_activities` | `alerts_read` | Fetches recent `1..50` Streamlabs donations (`GET /donations`) |
| [`streamlabs` / `loyalty`](#655-calyxstreamlabs-streamlabs) | `trigger_alert` | `bot_say` | Triggers a custom Streamlabs alert (`POST /alerts`, max 250 chars) |

### 5.7 Official Core Plugins Index (All 5 `.calyxplugin` Packages)

| Plugin ID | Version / Category | Permissions | One-Line Description |
|---|---|---|---|
| [`calyx.ending_credits`](#651-calyxending_credits-ending-credits) | `1.0.0` (`OVERLAY & DISPLAY`) | `overlay_toast`, `config_storage` | Structured credit-block editor, Qt scroller window, and OBS Browser Source `end_credits.html` exporter |
| [`calyx.teleprompter`](#652-calyxteleprompter-backstage-teleprompter) | `1.1.0` (`STREAM TOOLS`) | `overlay_toast`, `config_storage` | 60 fps `QPainter` live teleprompter with glass mirroring, fullscreen pop-out, and `teleprompter.html` exporter |
| [`calyx.backstage_chat`](#653-calyxbackstage_chat-encrypted-peer-chat) | `1.0.0` (`PLUGINS`) | `config_storage`, `peer_chat`, `broadcast_events` | Passphrase-encrypted (`SHA-256` XOR + `HMAC-SHA256`) backstage chat over Stream Director WebRTC P2P |
| [`calyx.streamelements`](#654-calyxstreamelements-streamelements) | `1.0.1` (`STREAM TOOLS`) | `overlay_toast`, `config_storage`, `network`, `broadcast_events`, `service_provider` | StreamElements Kappa v2 Loyalty Points, Socket.IO alerts, and scoped Service Bus provider |
| [`calyx.streamlabs`](#655-calyxstreamlabs-streamlabs) | `1.0.0` (`STREAM TOOLS`) | `overlay_toast`, `config_storage`, `network`, `broadcast_events`, `service_provider` | Streamlabs v2.0 Loyalty Points, Socket API donations/merch alerts, and scoped Service Bus provider |

### 5.8 Local Host APIs Available to Plugins

| Host Subsystem / Class | Access Path | Auth / Permission | One-Line Description |
|---|---|---|---|
| [`StreamlabsClient`](#67-local-host-apis-reference) | `api.get_slobs_client()` | `slobs_control` or `audio_ducking` | Dual-transport Named Pipe (`\\.\pipe\slobs`) / WS (`59650`) / WebRTC SLOBS control |
| [`RedBorderOverlay`](#67-local-host-apis-reference) | `api.get_overlay()` | None (in-process host ref) | Primary application controller exposing toasts, border flashes, Twitch calls, and all sub-engines |
| [`TwitchEventSubClient`](#67-local-host-apis-reference) | `overlay.twitch_eventsub` / `api.on_event` | `chat_read` / `channel_points` / `bits` | Persistent EventSub WebSocket client plus offline `simulate_*` testing helpers |
| [`MultiPlatformGateway`](#67-local-host-apis-reference) | `overlay.platform_gateway` / `api.send_chat_message` | `chat_send` (for chat) | Concurrent Twitch, YouTube Live, and Kick marker/announcement/metadata dispatcher |
| [`SoundboardEngine` / `AutoClipEngine`](#67-local-host-apis-reference) | `overlay.soundboard_engine`, `overlay.auto_clip_engine` | Direct `get_overlay()` ref | Local polyphonic audio cues/chimes and 20 Hz vocal-prosody highlight detector |
| [`ChronosEngine` / `CyclerEngine` / `IFTTTRuleEngine` / `DeOrbitSequenceEngine`](#67-local-host-apis-reference) | `overlay.{chronos,cycler,ifttt,deorbit}_engine` | Direct `get_overlay()` ref | Stream timers, text/trivia cyclers, trigger-action rules, and end-of-stream De-Orbit sequencer |
| [`MomentsLogger` / `InputManager` / `DirectorTab`](#67-local-host-apis-reference) | `overlay.moments_logger`, `overlay.input_manager`, `overlay.settings_window.tab_director` | Direct `get_overlay()` ref | Production bookmarks, 60 Hz XInput/hotkey manager, and P2P backstage chat bridge |

---

## 6. API Reference (Loader, Core Plugins, Event Hooks, Local APIs and Field Reference)

### 6.1 Plugin Loader, Packaging and Runtime Engine (`plugin_engine.py` and `builtin_plugins.py`)

#### Module Constants & Storage (`plugin_engine.py`)
- `PLUGINS_ROOT_DIR: str` — `%APPDATA%\StreamerCalyx\plugins` (falls back to `~`).
- `PLUGIN_STATE_FILE: str` — `%APPDATA%\StreamerCalyx\plugins\plugin_state.json`.
- `VALID_CATEGORIES: tuple[str, ...]` — `("STREAM TOOLS", "OVERLAY & DISPLAY", "PLUGINS")`.
- `CORE_PLUGIN_BASE_URL: str` — `"https://raw.githubusercontent.com/thawizanator/streamer-calyx/main/plugins"`.
- `CORE_PLUGIN_CATALOG: List[Dict[str, Any]]` — Built-in catalog list describing all 5 official `.calyxplugin` packages.
- `PERMISSION_DESCRIPTIONS: Dict[str, str]` — Maps all 17 permission strings to user-facing descriptions shown in `PluginPermissionDialog`.

#### `CalyxPluginBase`
Base class that every plugin's `main.py` must subclass:
- `__init__(self) -> None`: Initializes `self.api: Optional[CalyxAPI] = None`.
- `on_load(self, api: CalyxAPI) -> None`: Called immediately after instantiation; default sets `self.api = api`.
- `on_unload(self) -> None`: Called before unloading, disabling, or uninstalling; override to stop timers/sockets/threads and release resources.
- `create_widget(self, parent: Optional[QWidget] = None) -> Optional[QWidget]`: Optional hook returning a `QWidget` mounted into `SettingsWindow` under the manifest `category`.

#### `PluginManager(QObject)`
- **Qt Signals:**
  - `plugins_changed = pyqtSignal()`
  - `catalog_updated = pyqtSignal()`
  - `plugin_error = pyqtSignal(str, str)` — `(plugin_id, error_msg)`
  - `services_changed = pyqtSignal()`
- **Constructor:** `PluginManager(overlay: Any = None, plugins_dir: str = PLUGINS_ROOT_DIR, parent=None)`
  - Creates `plugins_dir`, loads `plugin_state.json`, queries `builtin_plugins.get_builtin_plugin_specs()`, and scans subdirectories of `plugins_dir` for valid `plugin.json` manifests.
- **Discovery & Lifecycle Methods:**
  - `attach_settings_window(self, settings_window: Any) -> None`: Attaches `SettingsWindow` and invokes `load_all_enabled()`.
  - `load_all_enabled(self) -> None`: Iterates `_registry` and calls `load_plugin(pid)` for every enabled, unloaded plugin.
  - `load_plugin(self, plugin_id: str) -> bool`: Instantiates `CalyxAPI`, prepends `p_dir` to `sys.path` if absent, dynamically imports `manifest.get("entry", "main.py")` as module `calyx_ext_plugin_{plugin_id.replace('.', '_')}`, instantiates the first `CalyxPluginBase` subclass found, runs `on_load(api)` and `create_widget(self._settings_window)` inside a `try/except` block, and mounts non-`None` widgets via `settings_window.register_plugin_page(...)`. Returns `False` and emits `plugin_error` on failure.
  - `unload_plugin(self, plugin_id: str) -> None`: Unregisters services (`unregister_service(plugin_id)`), removes event/command listeners, removes registered `keyboard` hotkeys, unregisters the sidebar page, invokes `instance.on_unload()`, and clears runtime handles.
  - `set_plugin_enabled(self, plugin_id: str, enabled: bool) -> None`: Persists toggle state to `plugin_state.json`, loads or unloads the plugin, and emits `plugins_changed`.
  - `install_calyxplugin(self, archive_path: str) -> Tuple[bool, str]`: Validates archive with `inspect_calyxplugin_archive`, unloads any prior third-party copy, deletes `<plugins_dir>\<id>`, extracts ZIP contents, enables in `plugin_state.json`, calls `load_plugin(pid)`, and emits `plugins_changed`.
  - `uninstall_plugin(self, plugin_id: str) -> Tuple[bool, str]`: Unloads non-builtin plugins, deletes `<plugins_dir>\<id>`, removes state entry, and emits `plugins_changed`.
  - `list_plugins(self) -> List[Dict[str, Any]]`: Returns dicts with `id`, `name`, `version`, `author`, `description`, `category`, `icon`, `permissions`, `builtin`, `is_core`, `enabled`, `loaded`, `error`.
  - `stop(self) -> None`: Calls `unload_plugin(pid)` for all registered plugins.
- **Catalog Methods:**
  - `refresh_core_catalog_async(self) -> None`: Spawns a daemon thread fetching `plugins/catalog.json` (`timeout=8`, trying `develop` branch then `main` branch); emits `catalog_updated` when valid JSON list arrives.
  - `list_core_catalog(self) -> List[Dict[str, Any]]`: Returns `_remote_catalog` entries enriched with `installed`, `enabled`, and `loaded` flags.
  - `download_core_plugin_archive(self, plugin_id: str, dest_path: str) -> Tuple[bool, str]`: Downloads `.calyxplugin` (`timeout=20`, falling back `/main/plugins/` -> `/develop/plugins/`) and verifies integrity with `inspect_calyxplugin_archive`. Deletes corrupted downloads automatically.
  - `download_and_install_core_plugin(self, plugin_id: str) -> Tuple[bool, str]`: Downloads to a `TemporaryDirectory` and runs `install_calyxplugin`.
- **Event, Command & Hotkey Routing:**
  - `subscribe_event(self, plugin_id: str, event_name: str, callback: Callable[[Any], None]) -> None`
  - `subscribe_command(self, plugin_id: str, command: str, callback: Callable[[Dict[str, Any]], None]) -> None`
  - `dispatch_chat_message(self, payload: Dict[str, Any]) -> None`: Emits `"chat_message"` and triggers lowercased `payload["command"]` listeners inside exception guards.
  - `dispatch_event(self, event_name: str, payload: Any = None) -> None`: Calls all registered event listeners inside `try/except` boundaries.
  - `register_plugin_hotkey(self, plugin_id: str, hotkey_str: str, callback: Callable[[], None]) -> bool`: Registers `keyboard.add_hotkey` wrapped in `_guarded()` and tracks handles for cleanup.

#### Top-Level Packaging & Scaffolding Functions (`plugin_engine.py` & `builtin_plugins.py`)
- `validate_manifest(manifest: Any) -> Tuple[bool, str]`: Requires `dict` with non-empty `id`, `name`, `version`, `author`, forbids `/ \ : * ? " < > |` and spaces in `id`, and requires `permissions` to be a `list`.
- `inspect_calyxplugin_archive(archive_path: str) -> Tuple[bool, Dict[str, Any], str]`: Verifies ZIP archive, root `plugin.json` and `main.py`, runs `validate_manifest`, validates every file hash listed in `MANIFEST.sha256` if present, and injects `manifest["_has_checksum"]`.
- `export_folder_as_calyxplugin(folder_path: str, output_path: str) -> Tuple[bool, str]`: Validates `plugin.json` and `main.py`, ignores `__pycache__`, `.git`, `.venv`, `*.pyc`, and existing `MANIFEST.sha256`, generates fresh SHA-256 digests with POSIX relative paths, and writes a `ZIP_DEFLATED` `.calyxplugin` bundle.
- `create_plugin_template(target_dir: str, plugin_id: str, name: str, author: str) -> Tuple[bool, str]`: Writes starter `plugin.json` (`["overlay_toast", "config_storage", "broadcast_events"]`), `main.py` (`StarterPlugin`), and `README.md`.
- `get_builtin_plugin_specs() -> List[Dict[str, Any]]` (`builtin_plugins.py`): Returns `[]`; core plugins are distributed as downloadable `.calyxplugin` packages rather than hardcoded factories.

---

### 6.2 CalyxAPI Runtime Reference

`CalyxAPI(plugin_id, manifest, overlay, manager, data_dir)` is passed to `on_load(api)` for each loaded plugin and ensures `%APPDATA%\StreamerCalyx\plugins\<plugin_id>` exists.

| Method Signature | Required Permission | Return & Behavior | Denial Behavior |
|---|---|---|---|
| `has_permission(self, perm: str) -> bool` | None | Returns `True` if `perm` is in `self.permissions` | N/A |
| `log(self, message: str) -> None` | None | Emits `debug_logger.log_debug(f"PLUGIN:{self.plugin_id}", str(message))` | Swallows exceptions |
| `show_overlay_toast(self, message: str, is_success: bool = True) -> bool` | `overlay_toast` | Calls `overlay.show_hud_toast(str(message), bool(is_success))` | Logs denial, returns `False` |
| `get_config(self, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]` | `config_storage` | Loads `<data_dir>/config.json` merged onto `dict(default or {})` | Silently returns `dict(default or {})` |
| `save_config(self, data: Dict[str, Any]) -> bool` | `config_storage` | Writes formatted JSON (`indent=2`) to `<data_dir>/config.json` | Silently returns `False` |
| `on_event(self, event_name: str, callback: Callable[[Any], None]) -> bool` | `chat_read` / `channel_points` / `bits` / `broadcast_events` | Maps `chat_message -> ("chat_read", "broadcast_events")`, `channel_points -> ("channel_points", "broadcast_events")`, `bits -> ("bits", "broadcast_events")`, others -> `("broadcast_events",)` | Logs denial, returns `False` |
| `on_command(self, command: str, callback: Callable[[Dict[str, Any]], None]) -> bool` | `chat_read` or `broadcast_events` | Normalizes `command` (lowercased, prepends `"!"` if missing) and registers handler | Logs denial, returns `False` |
| `send_chat_message(self, text: str, platform: str = "twitch") -> bool` | `chat_send` | Truncates `text` to `500` chars; sends via `overlay.dispatch_twitch_call("/chat", ...)` (`"twitch"`) or `overlay.platform_gateway.dispatch_announcement(...)` | Logs denial, returns `False` |
| `get_platform_capabilities(self) -> Dict[str, Any]` | None | Returns `{"twitch": {"linked": bool, "broadcaster_type": str, "chat": bool, "channel_points": bool, "bits": bool}}` | N/A (`channel_points`/`bits` require `affiliate` or `partner`) |
| `register_hotkey(self, hotkey_str: str, callback: Callable[[], None]) -> bool` | `hotkeys` | Delegates to `PluginManager.register_plugin_hotkey` | Logs denial, returns `False` |
| `get_slobs_client(self) -> Any` | `slobs_control` or `audio_ducking` | Returns singleton from `streamlabs_client.get_streamlabs_client()` | Silently returns `None` |
| `get_overlay(self) -> Any` | None | Returns `self._overlay` (`RedBorderOverlay`) | Returns `None` if headless |
| `dispatch_event(self, event_name: str, payload: Any = None) -> bool` | `broadcast_events` | Broadcasts `event_name` + `payload` through `PluginManager.dispatch_event` | Logs denial, returns `False` |
| `register_service(self, service_name: str, actions: Dict[str, Callable], scope_map: Optional[Dict[str, str]] = None, policy: Optional[Dict[str, Any]] = None) -> bool` | `service_provider` | Registers service on the Service Bus | Logs denial, returns `False` |
| `unregister_service(self, service_name: Optional[str] = None) -> None` | None | Removes `service_name` (or all services owned by this plugin if `None`) | N/A |
| `set_service_policy(self, service_name: str, policy: Dict[str, Any]) -> bool` | `service_provider` | Updates live `policy` dict if caller is `provider_id` | Silently returns `False` |
| `get_service_policy(self, service_name: str) -> Dict[str, Any]` | None | Returns shallow copy of active `policy` for `service_name` | `{}` if absent |
| `call_service(self, service_name: str, action: str, **kwargs: Any) -> Dict[str, Any]` | Action's `scope_map` + Provider Policy | Invokes Service Bus action with `caller_id=self.plugin_id` | Returns `{"ok": False, "error": ...}` |
| `list_services(self) -> List[Dict[str, Any]]` | None | Lists all active services (`service`, `provider_id`, `actions`, `scopes`) | N/A |
| `list_installed_plugins(self) -> List[Dict[str, Any]]` | None | Lists other discovered plugins (`id`, `name`, `icon`, `enabled`, `loaded`, `permissions`) | Excludes `self.plugin_id` |
| `get_viewer_points(self, username: str, provider: str = "auto") -> Dict[str, Any]` | `loyalty_read` (+ Policy) | Resolves `provider in ("", "auto", None)` -> `"loyalty"`, calls `get_points(username=username)` | Returns `{"ok": False, "error": ...}` |
| `modify_viewer_points(self, username: str, delta: int, reason: str = "", provider: str = "auto") -> Dict[str, Any]` | `loyalty_write` (+ Policy) | Resolves `"auto"` -> `"loyalty"`, calls `add_points(username=username, amount=int(delta), reason=reason)` | Returns `{"ok": False, "error": ...}` |

---

### 6.3 Cross-Plugin and Host Service Bus Architecture

`PluginManager` provides an in-process service registry decoupling consumer plugins (mini-games, overlays, chat bots) from provider plugins (`calyx.streamelements`, `calyx.streamlabs`, or custom providers).

1. **Service Name & `"loyalty"` Alias Resolution (`_resolve_service_name`):**
   - Exact lowercased service names resolve directly if registered (e.g., `"streamelements"`, `"streamlabs"`).
   - Passing `"loyalty"` (used by `provider="auto"` in `get_viewer_points` / `modify_viewer_points`) resolves `"streamelements"` first if loaded, falling back to `"streamlabs"`.
2. **3-Tier Authorization Flow (`PluginManager.call_service`):**
   - **Host & Self Bypass:** If `caller_id == "__host__"` (`call_service_as_host`) or `caller_id == provider_id`, all 3 tiers are bypassed and `_notify_service_audit` is skipped.
   - **Tier 1 (Manifest Scope):** Looks up `required_scope = svc["scope_map"].get(action)`. If non-empty and missing from caller's `manifest["permissions"]`, emits audit (`allowed=False`, `"Missing manifest permission"`) and returns error.
   - **Tier 2 (Provider Global Scopes):** If `policy.get("allowed_scopes")` is non-empty and `not allowed_scopes.get(required_scope, False)`, emits audit (`allowed=False`, `"Blocked by provider scope policy"`) and returns error.
   - **Tier 3 (Per-Plugin Overrides):** If `caller_id in policy.get("plugin_overrides", {})`:
     - If `ov_cfg.get("enabled", True)` is `False`, rejects (`"Plugin blocked by user"`).
     - If `required_scope in ov_scopes` and `not ov_scopes[required_scope]`, rejects (`"Scope denied for plugin"`).
3. **Invocation & Return Normalization:**
   - Calls `handler(caller_id=caller_id, **kwargs)`. Emits audit (`allowed=True`, `"OK"`). If handler returns a `dict` containing `"ok"`, returns it verbatim; otherwise wraps as `{"ok": True, "data": res}`. Exceptions inside `handler` record via `_record_plugin_error(provider_id, ...)` and return `{"ok": False, "error": str(e)}`.

---

### 6.4 Plugin Manager UI and Dynamic Sidebar Injection (`plugins_tab.py` and `settings_ui.py`)

- **`PluginPermissionDialog(QDialog)` (`plugins_tab.py`):** Modal (`minWidth=440`) displaying icon, name, version, author, category, `id`, SHA-256 verification status (`_has_checksum`), description, and bulleted `PERMISSION_DESCRIPTIONS`.
- **`PluginsTab(QWidget)` (`plugins_tab.py`, stacked page `16`):**
  - Accepts `.calyxplugin` drag-and-drop (`dragEnterEvent` / `dropEvent`) and file-picker selection (`install_archive_with_review`).
  - Renders installed plugins (`refresh_list`) with enable checkboxes (`set_plugin_enabled`), `CORE` vs. `3RD PARTY` badges, **Open** (`focus_plugin_page`), **Uninstall** (non-builtin only), and first-line isolated error banners.
  - Renders the 6-column **Official Core Plugins (GitHub Catalog)** table (`tbl_catalog`: `Plugin Name`, `Author`, `Date`, `Version`, `Signed`, `Action`) backed by `_CorePluginDownloadWorker(QThread)` and `PluginPermissionDialog`.
  - Exposes **Create Starter Template...** (`create_plugin_template`) and **Export Folder as `.calyxplugin`...** (`export_folder_as_calyxplugin`).
- **`SettingsWindow` Dynamic Page Hosting (`settings_ui.py`):**
  - Attaches `PluginManager` via `self.plugin_manager.attach_settings_window(self)` (`L2205`) and handles window-wide `.calyxplugin` drops (`L2665–2681`).
  - `_resolve_plugin_cat_id(category_label)` maps `"STREAM TOOLS"` -> `"tools"`, `"OVERLAY & DISPLAY"` -> `"overlay"`, and everything else -> `"plugins"`.
  - `register_plugin_page(plugin_id, title, nav_label, category_label, widget) -> int` wraps `widget` with an `⬅ Back to Plugins & Add-ons` button (`set_view_index(16)`), inserts it into `stacked_pages`, creates a sidebar nav button (`nav_button_group`), and calls `_rebuild_collapsed_nav_combo()`.
  - `unregister_plugin_page(plugin_id)` removes the nav button and widget from `stacked_pages`, returning to page `16` if currently active.
  - `focus_plugin_page(plugin_id)` navigates directly to the plugin's page index (or falls back to page `16`).

---

### 6.5 Official Core Plugins Reference

All 5 official core plugins reside as SHA-256 checksummed `.calyxplugin` archives in `_monitior highlight/plugins/` and are registered in `CORE_PLUGIN_CATALOG` for on-demand GitHub download and installation.

#### 6.5.1 `calyx.ending_credits` (Ending Credits)
- **Manifest:** `id: "calyx.ending_credits"`, `version: "1.0.0"`, `category: "OVERLAY & DISPLAY"`, `icon: "🎬"`, `permissions: ["overlay_toast", "config_storage"]`.
- **Classes & Helpers:** `EndingCreditsPlugin(CalyxPluginBase)`, `_CreditsScrollerWindow(QWidget)` (`680x720`, `25 ms` scroll timer, `min speed = 10 px/s`), `_generate_credits_html(...)`, `_format_credits_for_qt(...)`.
- **Capabilities:** Edits structured JSON credit blocks (`role`, `scale`, `names` with string items or `{"name", "reason"}` Special Thanks objects; enables CSS `.two-columns` automatically when `names.length > 24`), imports existing `const creditsData = [...];` arrays from `.html` files (using regex + `json.loads` / `ast.literal_eval` fallback), launches the native Qt scroller window, and exports a self-contained OBS Browser Source `end_credits.html` (`10–300 px/s`, `loop`, `transparent`).
- **Config Keys (`config.json`):** `credits_data` (`list`, default `DEFAULT_CREDITS_DATA`), `speed` (`int`, `60`), `loop` (`bool`, `True`), `transparent` (`bool`, `False`), `html_path` (`str`, `%APPDATA%\StreamerCalyx\end_credits.html`).

#### 6.5.2 `calyx.teleprompter` (Backstage Teleprompter)
- **Manifest:** `id: "calyx.teleprompter"`, `version: "1.1.0"`, `category: "STREAM TOOLS"`, `icon: "📜"`, `permissions: ["overlay_toast", "config_storage"]`.
- **Classes & Signals:**
  - `TeleprompterPlugin(CalyxPluginBase)`: Debounces config saves (`400 ms` single-shot `QTimer`), manages live split-pane script editor + compact preview, `.txt`/`.md` script loader, and HTML export.
  - `_TeleprompterController(QObject)`: Reactive state hub emitting `settings_changed()`, `playback_changed(bool)`, and `reset_requested()`, exposing `update_settings`, `start`, `pause`, `stop`, `reset`, and `toggle_play`.
  - `_TeleprompterCanvas(QWidget)`: `16 ms` (`~60 fps` via `time.perf_counter()`, `dt` capped at `0.1 s`) sub-pixel `QPainter` + `QTextDocument` viewport (`scroll_speed * 60.0 px/s`). Performs exact CSS-equivalent beamsplitter glass mirroring (`painter.translate(width - pad, pad - scroll_y)` + `painter.scale(-1.0, 1.0)` + `AlignRight`). Compact preview scales `font_size` by `0.55x` (min `14 px`).
  - `_TeleprompterWindow(QWidget)`: `960x620` pop-out display supporting `WindowStaysOnTopHint`, fullscreen (`F11`), hide/restore control bar (`H`), wheel nudging, and shortcuts `Space`, `R`, `S`, `M`, `Up`, `Down`, `F11`, `H`, `Esc`.
- **Config Keys & Constraints (`config.json`):** `script` (`str`, `""`), `font_size` (`int`, `20–120 px`, default `60`), `font_family` (`str`, `"Arial" | "Courier New" | "Times New Roman" | "Verdana"`), `line_spacing` (`float`, `1.0–3.0`, default `1.5`), `bg_color` (`str`, `"#000000"`), `text_color` (`str`, `"#ffffff"`), `scroll_speed` (`float`, `0.5–10.0` in `0.5` steps, default `2.0`), `mirror` (`bool`, `False`), `always_on_top` (`bool`, `True`), `html_path` (`str`, `%APPDATA%\StreamerCalyx\teleprompter.html`).

#### 6.5.3 `calyx.backstage_chat` (Encrypted Peer Chat)
- **Manifest:** `id: "calyx.backstage_chat"`, `version: "1.0.0"`, `category: "PLUGINS"`, `icon: "🔐"`, `permissions: ["config_storage", "peer_chat", "broadcast_events"]`.
- **Class & Crypto Helpers:** `BackstagePeerChatPlugin(CalyxPluginBase)`, `_encrypt_chat_msg(plaintext, passphrase) -> str`, `_decrypt_chat_msg(packet, passphrase) -> Optional[str]`.
  - Key derivation: `SHA-256((passphrase or "calyx-default-room").encode("utf-8"))` (32 bytes); repeating-key XOR cipher; `16`-hex-char `HMAC-SHA256` MAC verified via `hmac.compare_digest`; wire format `"{mac}:{base64(ct)}"`.
- **Integrations:** Subscribes to `"peer_chat_received"`, polls `tab_director.is_p2p_chat_connected()` every `3000 ms`, and transmits via `tab_director.send_backstage_chat(handle, packet)` (falling back to `"Local"` mode when WebRTC is disconnected). Referenced by `director_tab.py` via `focus_plugin_page("calyx.backstage_chat")`.
- **Config Keys (`config.json`):** `passphrase` (`str`, `"calyx-backstage-key"`), `handle` (`str`, `"Host"`).

#### 6.5.4 `calyx.streamelements` (StreamElements)
- **Manifest:** `id: "calyx.streamelements"`, `version: "1.0.1"`, `category: "STREAM TOOLS"`, `icon: "⚡"`, `permissions: ["overlay_toast", "config_storage", "network", "broadcast_events", "service_provider"]`.
- **Classes & Signals:** `StreamElementsPlugin(CalyxPluginBase)`, `_StreamElementsClient` (thread-safe `threading.Lock`), `_SignalBridge(QObject)` (`socket_status(str, bool)`, `alert_received(dict)`, `audit_logged(dict)`).
- **External Protocols (`10 s` HTTP timeout):**
  - REST Base `https://api.streamelements.com/kappa/v2` (`Authorization: Bearer YOUR_SE_JWT`):
    - `GET /channels/me` (`verify_and_detect_channel`)
    - `GET /points/{cid}/{user}` (`get_points`)
    - `PUT /points/{cid}/{user}/{delta}` (`add_points`)
    - `GET /points/{cid}/top?limit={lim}` (`get_leaderboard`, `lim` clamped `1..50`)
    - `GET /activities/{cid}?limit={lim}` (`get_activities`, `lim` clamped `1..50`)
    - `POST /bot/{cid}/say` (`bot_say`, `{"message": msg[:500]}`)
  - Real-Time Socket.IO `https://realtime.streamelements.com` (`transports=["websocket"]`): emits `authenticate` `{"method": "jwt", "token": ...}`, listens for `authenticated`, `unauthorized`, `event`, and `event:test`.
- **Service Registered (`"streamelements"`):**
  - Actions & `SCOPE_MAP`: `get_points` (`loyalty_read`), `add_points` (`loyalty_write`), `get_leaderboard` (`loyalty_read`), `get_activities` (`alerts_read`), `bot_say` (`bot_say`).
  - Dispatches `"streamelements_event"` and `"web_alert"` (`{"provider": "streamelements", ...}`), caches latest `25` alerts, and triggers HUD toasts based on `toast_on_tip`, `toast_on_redemption`, and `toast_on_follow_sub`. Supports **Offline Sandbox Mode** (`sandbox_points` defaults `{"viewer1": 1000, "viewer2": 500}`).

#### 6.5.5 `calyx.streamlabs` (Streamlabs)
- **Manifest:** `id: "calyx.streamlabs"`, `version: "1.0.0"`, `category: "STREAM TOOLS"`, `icon: "🟢"`, `permissions: ["overlay_toast", "config_storage", "network", "broadcast_events", "service_provider"]`.
- **Classes & Signals:** `StreamlabsPlugin(CalyxPluginBase)`, `_StreamlabsClient` (thread-safe `threading.Lock`), `_SignalBridge(QObject)` (`socket_status(str, bool)`, `alert_received(dict)`, `audit_logged(dict)`).
- **External Protocols (`10 s` HTTP timeout):**
  - REST Base `https://streamlabs.com/api/v2.0` (`Authorization: Bearer YOUR_SL_ACCESS_TOKEN`):
    - `GET /user` (`verify_user`)
    - `GET /points?username={user}&channel={channel}` (`get_points`)
    - `POST /points/add` and `POST /points/subtract` (`add_points`)
    - `GET /donations?limit={lim}` (`get_activities`, `lim` clamped `1..50`)
    - `POST /alerts` (`trigger_alert`, `{"type": alert_type, "message": msg[:250]}`)
  - Real-Time Socket.IO `https://sockets.streamlabs.com?token=<socket_token>` (`transports=["websocket"]`): listens for `event`.
- **Service Registered (`"streamlabs"`):**
  - Actions & `SCOPE_MAP`: `get_points` (`loyalty_read`), `add_points` (`loyalty_write`), `get_activities` (`alerts_read`), `trigger_alert` (`bot_say`).
  - Dispatches `"streamlabs_event"` and `"web_alert"` (`{"provider": "streamlabs", ...}`), caches latest `25` alerts, and supports **Offline Sandbox Mode**.

---

### 6.6 Event Hooks and Chat Command Reference

Host subsystems and Service Bus providers emit standardized dictionaries through `PluginManager.dispatch_chat_message(...)` and `PluginManager.dispatch_event(...)`:

| Event / Command | Source & Line | Required Permission | Emitted Payload Schema |
|---|---|---|---|
| `chat_message` | `main.py:536` (`TwitchEventSubClient.chat_message_received`) | `chat_read` or `broadcast_events` | `{"platform": "twitch", "channel": str, "username": str, "display_name": str, "user_id": str, "message": str, "command": str, "args": list[str], "raw_args": str, "is_broadcaster": bool, "is_mod": bool, "is_sub": bool, "message_id": str, "timestamp": str}` |
| `!<cmd>` (`on_command`) | `plugin_engine.py:908–916` (`dispatch_chat_message`) | `chat_read` or `broadcast_events` | Same normalized `chat_message` dict whenever `payload["command"]` matches lowercased `"!<cmd>"` |
| `channel_points` | `main.py:537` (`TwitchEventSubClient.channel_points_redeemed`) | `channel_points` or `broadcast_events` | `{"platform": "twitch", "channel": str, "username": str, "display_name": str, "user_id": str, "reward_id": str, "reward_title": str, "reward_cost": int, "user_input": str, "redemption_id": str, "status": str, "timestamp": str}` |
| `bits` | `main.py:538` (`TwitchEventSubClient.bits_cheered`) | `bits` or `broadcast_events` | `{"platform": "twitch", "channel": str, "username": str, "display_name": str, "user_id": str, "bits": int, "message": str, "is_anonymous": bool, "timestamp": str}` |
| `marker_created` | `main.py:1295` (`RedBorderOverlay._handle_auto_clip_marker`) | `broadcast_events` | `{"description": str, "label": str}` |
| `peer_chat_received` | `director_tab.py:3557` (WebRTC `PEER_CHAT`) | `broadcast_events` | `{"sender": str, "packet": str}` |
| `streamelements_event` | `calyx.streamelements` (`_handle_alert_on_main_thread`) | `broadcast_events` | `{"type": str, "username": str, "amount": Any, "message": str}` |
| `streamlabs_event` | `calyx.streamlabs` (`_handle_alert_on_main_thread`) | `broadcast_events` | `{"type": str, "username": str, "amount": Any, "message": str}` |
| `web_alert` | `calyx.streamelements`, `calyx.streamlabs` | `broadcast_events` | `{"provider": "streamelements"\|"streamlabs", "type": str, "username": str, "amount": Any, "message": str}` |

---

### 6.7 Local Host APIs Reference

Plugins access local desktop subsystems either through permission-checked `CalyxAPI` methods (`get_slobs_client()`, `show_overlay_toast()`, `send_chat_message()`, `register_hotkey()`) or directly via `api.get_overlay()` (referencing `RedBorderOverlay` attributes):

1. **`StreamlabsClient` (`api.get_slobs_client()`, requires `slobs_control` or `audio_ducking`):**
   - Dual-transport client (`\\.\pipe\slobs`, `ws://{host}:59650/api/websocket`, or WebRTC proxy).
   - Key methods: `is_connected() -> bool`, `get_cached_scenes() -> list[dict]`, `get_cached_audio_sources() -> list[dict]`, `get_active_scene_info() -> tuple[str | None, str | None]`, `make_scene_active(scene_id_or_name) -> bool`, `set_audio_muted(target, muted) -> bool`, `set_audio_deflection(target, deflection: float) -> bool`, `get_source_muted_state(target) -> bool`, `get_source_volume_percent(target) -> int`, `set_source_visibility(target, visible) -> bool`, `get_streaming_status() -> str`, `get_recording_status() -> str`, `toggle_recording() -> bool`, `save_replay_buffer() -> bool`.
   - Qt Signals: `connected`, `disconnected`, `scene_switched(str, str)`, `audio_muted_changed(str, bool)`, `audio_volume_changed(str, float)`, `source_visibility_changed(str, bool)`, `streaming_status_changed(str)`, `recording_status_changed(str)`.

2. **`RedBorderOverlay` (`api.get_overlay()`, no manifest gate):**
   - Primary Methods: `show_hud_toast(message, is_success)`, `flash_temporary_alert(duration_ms=1500, color=None)`, `dispatch_twitch_call(command, argument)`, `log_manual_moment(description, source)`, `save_settings()`, `open_settings()`.
   - Attached Sub-Engines & Controllers on `overlay`:
     - `overlay.twitch_eventsub` (`TwitchEventSubClient`): Supports `simulate_chat_command(...)`, `simulate_channel_points(...)`, `simulate_bits(...)`.
     - `overlay.platform_gateway` (`MultiPlatformGateway`): Supports `dispatch_marker(description)`, `dispatch_announcement(message)`, `dispatch_metadata_update(title, category)`, `get_active_destinations()`.
     - `overlay.soundboard_engine` (`SoundboardEngine`): Supports `play_clip(clip_id)`, `stop_clip(clip_id)`, `toggle_clip(clip_id)`, `stop_all()`, `play_marker_chime()`, `play_alarm_buzzer()`.
     - `overlay.auto_clip_engine` (`AutoClipEngine`): 20 Hz DSP engine emitting `marker_triggered(dict)`, `level_updated(...)`, `dsp_telemetry_updated(dict)`.
     - `overlay.chronos_engine` (`ChronosEngine`) & `overlay.cycler_engine` (`CyclerEngine`): Stream timer and rotating text/trivia schedulers (`obs_timer.txt`, `obs_text_cycler.txt`).
     - `overlay.ifttt_engine` (`IFTTTRuleEngine`) & `overlay.deorbit_engine` (`DeOrbitSequenceEngine`): `fire_trigger(trigger_id, context_param)`, `start_deorbit()`, `abort_deorbit()`.
     - `overlay.moments_logger` (`MomentsLogger`): `log_moment(description, source)`.
     - `overlay.input_manager` (`InputManager`): 60 Hz XInput/mouse/keyboard chord daemon emitting `trigger_action(action_id)`.
     - `overlay.settings_window.tab_director` (`DirectorTab`): Exposes `is_p2p_chat_connected() -> bool` and `send_backstage_chat(sender: str, packet: str) -> bool` used by `calyx.backstage_chat`.

*(For full parameter signatures and data schemas of all 49 host modules, see [API_DOCS.md](API_DOCS.md).)*

---

### 6.8 Architectural Rationale, Trade-offs, Known Gotchas and Drift Notes

1. **In-Process Execution vs. Out-of-Process Subprocesses:**
   - *Decision:* Plugins load directly into the host Python/PyQt6 interpreter via `importlib.util.spec_from_file_location`.
   - *Trade-off:* Allows plugins to instantiate live `QWidget` settings pages, attach Qt signals (`_SignalBridge`), and inspect `StreamlabsClient` synchronously at zero IPC overhead. However, permission gating is cooperative (`CalyxAPI` wrappers + Service Bus tiers) rather than OS-level sandboxing—a malicious third-party package importing host modules directly or calling `api.get_overlay()` bypasses `CalyxAPI` gates, which is why `PluginPermissionDialog` + `MANIFEST.sha256` verification gates installation.
2. **Migration from Hardcoded Built-ins (`builtin_plugins.py`) to GitHub `.calyxplugin` Catalog:**
   - *Decision:* `builtin_plugins.get_builtin_plugin_specs()` now returns `[]`; the 5 core plugins (`calyx.ending_credits`, `calyx.teleprompter`, `calyx.backstage_chat`, `calyx.streamelements`, `calyx.streamlabs`) are packaged as standalone signed `.calyxplugin` archives hosted in `plugins/` and downloaded on demand (`CORE_PLUGIN_CATALOG`). Legacy prototypes `calyx.devos_slots` and `calyx.audio_ducking` were retired (verified in `test_phase14.py`).
3. **Catalog & Branch Drift (`plugin_engine.py` vs. `plugins/catalog.json`):**
   - `CORE_PLUGIN_CATALOG` and `calyx.streamelements.calyxplugin/plugin.json` declare `"version": "1.0.1"` and `"download_url"` on `/main/plugins/`, whereas `plugins/catalog.json` declares `"version": "1.0.0"` on `/develop/plugins/`. `download_core_plugin_archive()` automatically falls back from `/main/plugins/` to `/develop/plugins/` if a download fails on `main`.
4. **`SettingsWindow.unregister_plugin_page` Index-Shift Gotcha (`settings_ui.py`):**
   - `register_plugin_page()` stores static integer `page_idx` values returned by `stacked_pages.addWidget(wrapper)` inside `_dynamic_plugins[pid]["page_idx"]` and `nav_button_group`. Calling `unregister_plugin_page()` removes the widget via `stacked_pages.removeWidget(widget)`, shifting subsequent widget indices down by 1 without re-indexing remaining entries in `_dynamic_plugins` or `nav_button_group`. Disabling/uninstalling an earlier dynamic plugin when multiple dynamic plugins are loaded can misroute later plugin sidebar buttons until restart.
5. **Shutdown Cleanup Gap (`main.py` vs. `PluginManager.stop`):**
   - `RedBorderOverlay.close_application()` (`main.py:1573–1616`) shuts down `auto_clip_engine`, `input_manager`, and `tab_director`, but does **not** invoke `self.plugin_manager.stop()`. Background Socket.IO threads in `StreamElementsPlugin` and `StreamlabsPlugin` rely on `daemon=True` to exit on process termination, and plugins should persist critical state immediately on edits (or via short debounce timers such as `TeleprompterPlugin`'s `400 ms` timer) rather than relying solely on `on_unload()`.
6. **`sys.path` Mutation and Hot-Reload Limitations (`plugin_engine.py`):**
   - `load_plugin()` prepends `p_dir` to `sys.path` and never removes it on `unload_plugin()`, and module imports reuse `calyx_ext_plugin_{plugin_id.replace('.', '_')}` without purging `sys.modules`—so upgrading a plugin at runtime without restarting Streamer Calyx can retain cached submodules if internal files were imported.
7. **Plaintext Core Provider Tokens & Service Audit Scope:**
   - `calyx.streamelements` (`jwt_token`) and `calyx.streamlabs` (`access_token`, `socket_token`) persist credentials in plaintext inside `<data_dir>\config.json` (unlike `main.py` / `platform_gateway.py` XOR obfuscation).
   - `PluginManager.call_service` triggers `_audit_cb` only for non-host, non-self calls that resolve a valid service and action name, and skips `_audit_cb` if the action handler raises an unhandled exception.

---

### 6.9 Field Reference (Data Models, Manifests, Policies and Event Schemas)

#### 6.9.1 Plugin Manifest Schema (`plugin.json`)

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `id` | `string` | Required | Non-empty; must NOT contain `/ \ : * ? " < > |` or spaces | Unique reverse-domain plugin ID (`<plugins_dir>\<id>`) |
| `name` | `string` | Required | Non-empty | Display name shown in `PluginsTab`, sidebar, and `PluginPermissionDialog` |
| `version` | `string` | Required | Non-empty | Semantic version string (e.g., `"1.0.1"`) |
| `author` | `string` | Required | Non-empty | Plugin author or organization name |
| `description` | `string` | Optional | Default `""` | Human-readable capability summary |
| `category` | `string` | Optional | Default `"PLUGINS"`; `VALID_CATEGORIES`: `"STREAM TOOLS"`, `"OVERLAY & DISPLAY"`, `"PLUGINS"` | Target sidebar navigation section |
| `icon` | `string` | Optional | Default `"🧩"` | Emoji/glyph rendered in sidebar and manager cards |
| `permissions` | `array<string>` | Optional | Default `[]`; must be JSON `list`; values from `PERMISSION_DESCRIPTIONS` | Requested capabilities enforced by `CalyxAPI` and Service Bus |
| `entry` | `string` | Optional | Default `"main.py"` | Relative Python entrypoint containing a `CalyxPluginBase` subclass |
| `_has_checksum` | `boolean` | Runtime-only | Added by `inspect_calyxplugin_archive` | `True` when `MANIFEST.sha256` is present and matches all listed files |

#### 6.9.2 All 17 Permission Identifiers (`PERMISSION_DESCRIPTIONS`)

| Permission Name | Required For (`CalyxAPI` / Bus) | Description |
|---|---|---|
| `overlay_toast` | `CalyxAPI.show_overlay_toast` | Display in-game HUD toast notifications and monitor alerts |
| `config_storage` | `CalyxAPI.get_config`, `save_config` | Read and write plugin-scoped settings in `%APPDATA%\StreamerCalyx\plugins` |
| `hotkeys` | `CalyxAPI.register_hotkey` | Listen to global hotkeys and peripheral button events |
| `broadcast_events` | `CalyxAPI.on_event`, `on_command`, `dispatch_event` | Subscribe to or emit stream markers, scene switches, and live broadcast events |
| `slobs_control` | `CalyxAPI.get_slobs_client` | Read or adjust Streamlabs / OBS scenes and audio channels |
| `audio_ducking` | `CalyxAPI.get_slobs_client` | Temporarily attenuate audio mixer channels via hotkey |
| `peer_chat` | Declared by `calyx.backstage_chat` | Send and receive encrypted backstage messages with connected directors |
| `network` | Declared by Socket/REST plugins | Connect to external web alert bridges or webhooks |
| `chat_read` | `CalyxAPI.on_event("chat_message")`, `on_command` | Listen to incoming viewer chat messages and `!commands` |
| `chat_send` | `CalyxAPI.send_chat_message` | Send chat replies or results back to live stream chat |
| `channel_points` | `CalyxAPI.on_event("channel_points")` | Listen to Twitch Channel Points custom reward redemptions |
| `bits` | `CalyxAPI.on_event("bits")` | Listen to Twitch Bits / Cheer events |
| `service_provider` | `CalyxAPI.register_service`, `set_service_policy` | Register shared data and action services for Calyx and authorized plugins |
| `loyalty_read` | `get_viewer_points`, `get_points`, `get_leaderboard` | Read viewer loyalty points, ranks, and leaderboards from connected services |
| `loyalty_write` | `modify_viewer_points`, `add_points` | Add, deduct, or modify viewer loyalty points on connected services |
| `alerts_read` | `get_activities` | Read recent tips, donations, store redemptions, and alert events |
| `bot_say` | `bot_say`, `trigger_alert` | Send messages or trigger alerts through connected StreamElements / Streamlabs bots |

#### 6.9.3 Archive Integrity, State and Catalog Schemas (`MANIFEST.sha256`, `plugin_state.json`, `catalog.json`)

| Artifact / Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `MANIFEST.sha256.<posix_path>` | `string` | Required (if file exists) | 64-char lowercase hex SHA-256 | Expected digest verified for each ZIP entry in `inspect_calyxplugin_archive` |
| `plugin_state.json.<plugin_id>` | `boolean` | Optional | Default `True` on discovery | Persistent enabled/disabled toggle per plugin ID |
| `catalog.json[].id` | `string` | Required | Reverse-domain ID | Unique plugin identifier in GitHub Core Catalog |
| `catalog.json[].name` / `version` / `author` | `string` | Required | Non-empty | Display metadata rendered in `PluginsTab.tbl_catalog` |
| `catalog.json[].date` | `string` | Optional | Default `"—"` (`YYYY-MM-DD`) | Release/update date shown in catalog spreadsheet |
| `catalog.json[].signed` | `boolean` | Optional | Default `True` | Displays `SHA-256` vs. `Unsigned` badge in catalog table |
| `catalog.json[].description` / `category` / `icon` / `permissions` | `string` / `array<string>` | Optional | Same rules as `plugin.json` | Metadata shown inside `PluginPermissionDialog` before download |
| `catalog.json[].download_url` | `string` | Required | HTTPS raw `.calyxplugin` URL | Archive URL downloaded by `download_core_plugin_archive` |

#### 6.9.4 Service Bus Policy and Audit Callback Schema

| Field Name | Data Type | Required / Optional | Constraints & Defaults | Description |
|---|---|---|---|---|
| `policy.allowed_scopes` | `Object<string, boolean>` | Optional | Keys e.g. `loyalty_read`, `loyalty_write`, `alerts_read`, `bot_say` | Tier-2 global scope gate; when non-empty, `required_scope` must be `True` |
| `policy.plugin_overrides.<plugin_id>.enabled` | `boolean` | Optional | Default `True` | Tier-3 master toggle; `False` blocks all actions from `<plugin_id>` |
| `policy.plugin_overrides.<plugin_id>.scopes` | `Object<string, boolean>` | Optional | Empty `{}` | Tier-3 per-scope overrides (e.g., `loyalty_write: False` for Read-Only Points) |
| `policy._audit_cb` | `Callable[[dict], None]` | Optional | Function or `None` | Invoked with audit dict on third-party Service Bus attempts |
| `audit.caller_id` | `string` | Always present | Consumer `plugin_id` | Requesting plugin ID |
| `audit.action` / `audit.scope` | `string` | Always present | Action & required scope (`"open"` if unmapped) | Attempted service action and mapped permission scope |
| `audit.allowed` / `audit.reason` / `audit.params` | `boolean` / `string` / `Object` | Always present | `"OK"` or denial reason | Authorization decision and forwarded `kwargs` |

#### 6.9.5 Official Core Plugin Configuration Schemas (`<plugins_dir>\<plugin_id>\config.json`)

| Core Plugin | Field Name | Data Type | Default Value / Constraints | Description |
|---|---|---|---|---|
| `calyx.ending_credits` | `credits_data` | `array<Object>` | `DEFAULT_CREDITS_DATA` | List of `{"role": str, "scale": float, "names": list[str \| {"name": str, "reason": str}]}` |
| `calyx.ending_credits` | `speed` / `loop` / `transparent` / `html_path` | `int` / `bool` / `str` | `60` (`10–300`) / `True` / `False` / `end_credits.html` | OBS Browser Source & Qt scroller parameters |
| `calyx.teleprompter` | `script` / `font_size` / `font_family` / `line_spacing` | `str` / `int` / `str` / `float` | `""` / `60` (`20–120`) / `"Arial"` / `1.5` (`1.0–3.0`) | Script text and typography settings |
| `calyx.teleprompter` | `bg_color` / `text_color` / `scroll_speed` / `mirror` / `always_on_top` / `html_path` | `str` / `float` / `bool` | `"#000000"` / `"#ffffff"` / `2.0` (`0.5–10.0`) / `False` / `True` / `teleprompter.html` | Display colors, scroll speed, glass mirror mode, and export path |
| `calyx.backstage_chat` | `passphrase` / `handle` | `string` | `"calyx-backstage-key"` / `"Host"` | Shared E2EE room key and sender display handle |
| `calyx.streamelements` | `jwt_token` / `channel_id` / `channel_name` / `auto_connect` / `sandbox_mode` | `str` / `bool` | `""` / `""` / `""` / `False` / `False` | Kappa v2 auth, socket startup, and Offline Sandbox toggle |
| `calyx.streamelements` | `sandbox_points` / `toast_on_*` / `recent_alerts` / `access_policy` | `Object` / `bool` / `array` | `{"viewer1": 1000, "viewer2": 500}` / `True` / `[]` (max `25`) / default policy (`bot_say=False`) | Local test balances, toast filters, cached alerts, and Service Bus policy |
| `calyx.streamlabs` | `access_token` / `socket_token` / `channel_name` / `auto_connect` / `sandbox_mode` | `str` / `bool` | `""` / `""` / `""` / `False` / `False` | Streamlabs v2.0 OAuth + Socket API credentials and sandbox flag |
| `calyx.streamlabs` | `sandbox_points` / `toast_on_*` / `recent_alerts` / `access_policy` | `Object` / `bool` / `array` | `{"viewer1": 1000, "viewer2": 500}` / `True` / `[]` (max `25`) / default policy (`bot_say=False`) | Local test balances, alert toast flags, cached alerts, and Service Bus policy |
