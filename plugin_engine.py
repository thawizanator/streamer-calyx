"""
Phase 14: Calyx Modular Plugin Architecture & Add-on Engine
Provides:
  - 14.1 .calyxplugin Standard Package Format (ZIP + plugin.json + main.py + SHA-256 manifest)
  - 14.4 Crash-Isolated CalyxAPI Runtime Engine & CalyxPluginBase
  - 14.6 Developer Kit & 1-Click .calyxplugin Exporter + Starter Template Generator
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import traceback
import urllib.error
import urllib.request
import zipfile
from typing import Any, Callable, Dict, List, Optional, Tuple

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QWidget

from debug_logger import log_debug

PLUGINS_ROOT_DIR = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "StreamerCalyx",
    "plugins",
)
PLUGIN_STATE_FILE = os.path.join(PLUGINS_ROOT_DIR, "plugin_state.json")

VALID_CATEGORIES = ("STREAM TOOLS", "OVERLAY & DISPLAY", "PLUGINS")
VALID_PLUGIN_ROLES = ("streamer", "content_creator", "director")

_PRESERVED_JSON_NAMES = {"config.json", "settings.json", "user_config.json", "user_settings.json", "state.json"}
_PRESERVED_EXTS = (".db", ".sqlite", ".sqlite3", ".ini", ".cfg")
_PRESERVED_DIRS = ("data", "user_data")


def _parse_semver(ver: Any) -> Tuple[Tuple[int, ...], int, str]:
    """Parses a version string like 'v1.2.3-beta.1' into a sortable tuple."""
    s = str(ver or "").strip().lstrip("vV")
    if not s:
        return ((0,), 0, "")
    main_part, sep, pre_part = s.partition("-")
    nums: List[int] = []
    for tok in re.split(r"[.]", main_part):
        m = re.match(r"^\d+", tok)
        nums.append(int(m.group(0)) if m else 0)
    # Final release (no prerelease tag) ranks higher than same-number prerelease
    is_final = 0 if sep else 1
    return (tuple(nums) if nums else (0,), is_final, pre_part.lower())


def _is_newer_version(remote_ver: Any, local_ver: Any) -> bool:
    """Returns True if remote_ver is strictly newer than local_ver."""
    if not remote_ver:
        return False
    return _parse_semver(remote_ver) > _parse_semver(local_ver)


def sanitize_plugin_category(raw_cat: Any) -> str:
    """Normalizes plugin category; defaults missing/unknown/SYSTEM categories to 'PLUGINS'."""
    cat = str(raw_cat or "").strip().upper()
    if cat in VALID_CATEGORIES:
        return cat
    return "PLUGINS"


def is_plugin_allowed_for_role(manifest: Dict[str, Any], role_profile: str) -> bool:
    """Returns True if the plugin is permitted for `role_profile` (`hybrid` always unlocks all)."""
    role = (role_profile or "streamer").strip().lower()
    if role == "hybrid":
        return True
    allowed = manifest.get("allowed_roles") if isinstance(manifest, dict) else None
    if not allowed or not isinstance(allowed, list):
        return True
    norm = {str(r).strip().lower() for r in allowed if str(r).strip()}
    if not norm:
        return True
    return role in norm

PERMISSION_DESCRIPTIONS: Dict[str, str] = {
    "overlay_toast": "Display in-game HUD toast notifications and monitor alerts",
    "config_storage": "Read and write plugin-scoped settings in %APPDATA%\\StreamerCalyx\\plugins",
    "hotkeys": "Listen to global hotkeys and peripheral button events",
    "broadcast_events": "Subscribe to stream markers, scene switches, and live broadcast events",
    "slobs_control": "Read or adjust Streamlabs / OBS scenes and audio channels",
    "audio_ducking": "Temporarily attenuate audio mixer channels via hotkey",
    "peer_chat": "Send and receive encrypted backstage messages with connected directors",
    "network": "Connect to external web alert bridges or webhooks",
    "chat_read": "Listen to incoming viewer chat messages and !commands",
    "chat_send": "Send chat replies or results back to live stream chat",
    "channel_points": "Listen to Twitch Channel Points custom reward redemptions",
    "bits": "Listen to Twitch Bits / Cheer events",
    "service_provider": "Register shared data & action services for Calyx and authorized plugins",
    "loyalty_read": "Read viewer loyalty points, ranks, and leaderboards from connected services",
    "loyalty_write": "Add, deduct, or modify viewer loyalty points on connected services",
    "alerts_read": "Read recent tips, donations, store redemptions, and alert events",
    "bot_say": "Send messages through connected StreamElements / Streamlabs bots",
}

CORE_PLUGIN_BASE_URL = "https://raw.githubusercontent.com/thawizanator/streamer-calyx/main/plugins"
CALYX_WEBSITE_BASE_URL = "https://calyx.twd-development.com"
WEBSITE_PLUGIN_CATALOG_URL = f"{CALYX_WEBSITE_BASE_URL}/api/plugins/catalog.json"
PLUGIN_RATING_ID_ALIASES = {
    "calyx.multichat": "calyx.multi_stream_chat",
    "calyx.backstage_chat": "calyx.encrypted_chat",
}


def get_machine_fingerprint() -> str:
    """Returns a 64-char lowercase hex SHA-256 hash of a salted OS machine ID (no raw hardware ID or PII)."""
    raw_id = ""
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
                val, _ = winreg.QueryValueEx(key, "MachineGuid")
                raw_id = str(val or "").strip()
        except Exception:
            raw_id = ""
    if not raw_id:
        for p in ("/etc/machine-id", "/var/lib/dbus/machine-id"):
            try:
                if os.path.isfile(p):
                    with open(p, "r", encoding="utf-8") as f:
                        raw_id = f.read().strip()
                    if raw_id:
                        break
            except Exception:
                pass
    if not raw_id:
        import uuid
        raw_id = str(uuid.getnode())
    salted = f"calyx-desktop-rating-v1:{raw_id}".encode("utf-8")
    return hashlib.sha256(salted).hexdigest().lower()

CORE_PLUGIN_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "calyx.ending_credits",
        "name": "Ending Credits",
        "version": "1.0.0",
        "author": "Streamer Calyx",
        "date": "2026-11-24",
        "signed": True,
        "description": "Customizable movie-style rolling credits scroller & OBS Browser Source HTML exporter.",
        "category": "OVERLAY & DISPLAY",
        "icon": "🎬",
        "permissions": ["overlay_toast", "config_storage"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.ending_credits.calyxplugin",
    },
    {
        "id": "calyx.teleprompter",
        "name": "Backstage Teleprompter",
        "version": "1.1.0",
        "author": "Streamer Calyx",
        "date": "2026-11-24",
        "signed": True,
        "description": "Live teleprompter with smooth scrolling, custom fonts/colors, mirror mode for glass, fullscreen window, and HTML export.",
        "category": "STREAM TOOLS",
        "icon": "📜",
        "permissions": ["overlay_toast", "config_storage"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.teleprompter.calyxplugin",
    },
    {
        "id": "calyx.backstage_chat",
        "name": "Encrypted Peer Chat",
        "version": "1.0.0",
        "author": "Streamer Calyx",
        "date": "2026-11-24",
        "signed": True,
        "description": "End-to-end encrypted backstage text chat between streamer and remote directors.",
        "category": "PLUGINS",
        "icon": "🔐",
        "permissions": ["config_storage", "peer_chat", "broadcast_events"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.backstage_chat.calyxplugin",
    },
    {
        "id": "calyx.streamelements",
        "name": "StreamElements",
        "version": "1.0.1",
        "author": "Streamer Calyx",
        "date": "2026-11-24",
        "signed": True,
        "description": "Connects StreamElements Loyalty Points, real-time alerts, activity feed, and bot chat with permission-controlled plugin access.",
        "category": "STREAM TOOLS",
        "icon": "⚡",
        "permissions": ["overlay_toast", "config_storage", "network", "broadcast_events", "service_provider"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.streamelements.calyxplugin",
    },
    {
        "id": "calyx.streamlabs",
        "name": "Streamlabs",
        "version": "1.0.0",
        "author": "Streamer Calyx",
        "date": "2026-11-24",
        "signed": True,
        "description": "Connects Streamlabs Loyalty Points, Socket API real-time donations/merch alerts, and custom alerts with permission-controlled plugin access.",
        "category": "STREAM TOOLS",
        "icon": "🟢",
        "permissions": ["overlay_toast", "config_storage", "network", "broadcast_events", "service_provider"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.streamlabs.calyxplugin",
    },
    {
        "id": "calyx.multichat",
        "name": "Unified Multi-Stream Chat",
        "version": "1.0.5",
        "author": "Streamer Calyx",
        "date": "2026-12-14",
        "signed": True,
        "description": "Combines Twitch, YouTube, Kick, and custom platform chats into one scalable in-app & pop-out window with emoji, emote, GIF, link, and spam filters.",
        "category": "PLUGINS",
        "icon": "💬",
        "permissions": ["chat_read", "chat_send", "broadcast_events", "network", "config_storage", "overlay_toast", "service_provider"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.multichat.calyxplugin",
    },
    {
        "id": "calyx.vtuber_studio",
        "name": "VTuber Avatar Studio",
        "version": "1.0.6",
        "author": "ThaWizanator",
        "date": "2026-12-23",
        "signed": True,
        "core": False,
        "description": "Lightweight 3D .vrm VTuber avatar renderer with real-time vowel lip-sync, procedural eye blinks & idle motion, OBS Browser Source transparency, and per-feature ON/OFF controls.",
        "category": "PLUGINS",
        "icon": "🎭",
        "permissions": ["overlay_toast", "config_storage", "network", "hotkeys", "broadcast_events", "chat_read", "channel_points", "bits"],
        "download_url": f"{CORE_PLUGIN_BASE_URL}/calyx.vtuber_studio.calyxplugin",
    },
]


class CalyxPluginBase:
    """Base class that all Calyx plugins inherit from in their main.py."""

    def __init__(self):
        self.api: Optional[CalyxAPI] = None

    def on_load(self, api: "CalyxAPI") -> None:
        self.api = api

    def on_unload(self) -> None:
        pass

    def create_widget(self, parent: Optional[QWidget] = None) -> Optional[QWidget]:
        return None


class CalyxAPI:
    """
    Crash-isolated runtime API passed to each loaded plugin.
    All callbacks and platform hooks are guarded with try/except boundaries.
    """

    def __init__(
        self,
        plugin_id: str,
        manifest: Dict[str, Any],
        overlay: Any,
        manager: "PluginManager",
        data_dir: str,
    ):
        self.plugin_id = plugin_id
        self.manifest = dict(manifest)
        self.permissions = set(manifest.get("permissions", []))
        self._overlay = overlay
        self._manager = manager
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        self._config_path = os.path.join(self.data_dir, "config.json")
        self._event_subs: List[Tuple[str, Callable]] = []

    def has_permission(self, perm: str) -> bool:
        return perm in self.permissions

    def log(self, message: str) -> None:
        try:
            log_debug(f"PLUGIN:{self.plugin_id}", str(message))
        except Exception:
            pass

    def show_overlay_toast(self, message: str, is_success: bool = True) -> bool:
        if not self.has_permission("overlay_toast"):
            self.log("Permission denied: overlay_toast")
            return False
        try:
            if self._overlay and hasattr(self._overlay, "show_hud_toast"):
                self._overlay.show_hud_toast(str(message), bool(is_success))
                return True
        except Exception as e:
            self._manager._record_plugin_error(self.plugin_id, f"show_overlay_toast: {e}")
        return False

    def get_config(self, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.has_permission("config_storage"):
            return dict(default or {})
        try:
            if os.path.exists(self._config_path):
                with open(self._config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    merged = dict(default or {})
                    merged.update(data)
                    return merged
        except Exception as e:
            self._manager._record_plugin_error(self.plugin_id, f"get_config: {e}")
        return dict(default or {})

    def save_config(self, data: Dict[str, Any]) -> bool:
        if not self.has_permission("config_storage"):
            return False
        try:
            os.makedirs(self.data_dir, exist_ok=True)
            with open(self._config_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            self._manager._record_plugin_error(self.plugin_id, f"save_config: {e}")
            return False

    def on_event(self, event_name: str, callback: Callable[[Any], None]) -> bool:
        perm_map = {
            "chat_message": ("chat_read", "broadcast_events"),
            "channel_points": ("channel_points", "broadcast_events"),
            "bits": ("bits", "broadcast_events"),
        }
        needed = perm_map.get(event_name, ("broadcast_events",))
        if not any(self.has_permission(p) for p in needed):
            self.log(f"Permission denied: {needed[0]} ({event_name})")
            return False
        self._manager.subscribe_event(self.plugin_id, event_name, callback)
        self._event_subs.append((event_name, callback))
        return True

    def on_command(self, command: str, callback: Callable[[Dict[str, Any]], None]) -> bool:
        """Subscribe to a standardized chat command (e.g. '!slots') across all active platforms."""
        if not (self.has_permission("chat_read") or self.has_permission("broadcast_events")):
            self.log(f"Permission denied: chat_read ({command})")
            return False
        cmd_norm = str(command or "").strip().lower()
        if not cmd_norm:
            return False
        if not cmd_norm.startswith("!"):
            cmd_norm = "!" + cmd_norm
        self._manager.subscribe_command(self.plugin_id, cmd_norm, callback)
        return True

    def send_chat_message(
        self,
        text: str,
        platform: str = "twitch",
        silent_toast: bool = False,
        silent_all: bool = False,
    ) -> bool:
        """Send a reply back to stream chat (Twitch Helix / MultiPlatformGateway)."""
        if not self.has_permission("chat_send"):
            self.log("Permission denied: chat_send")
            return False
        msg = str(text or "").strip()
        if not msg or not self._overlay:
            return False
        try:
            plat = str(platform or "twitch").lower()
            if plat == "twitch" and hasattr(self._overlay, "dispatch_twitch_call"):
                try:
                    self._overlay.dispatch_twitch_call(
                        "/chat",
                        msg[:500],
                        silent_success=bool(silent_toast),
                        silent_all=bool(silent_all),
                    )
                except TypeError:
                    self._overlay.dispatch_twitch_call("/chat", msg[:500])
                return True
            gw = getattr(self._overlay, "platform_gateway", None)
            if gw and hasattr(gw, "dispatch_announcement"):
                gw.dispatch_announcement(msg[:500])
                return True
        except Exception as e:
            self._manager._record_plugin_error(self.plugin_id, f"send_chat_message: {e}")
        return False

    def get_platform_capabilities(self) -> Dict[str, Any]:
        """Returns linked account capability flags (e.g. Twitch Affiliate/Partner Channel Points check)."""
        ov = self._overlay
        btype = str(getattr(ov, "twitch_broadcaster_type", "") or "").lower() if ov else ""
        tw_linked = bool(ov and getattr(ov, "twitch_token", "") and getattr(ov, "twitch_channel", ""))
        monetized = btype in ("affiliate", "partner")
        return {
            "twitch": {
                "linked": tw_linked,
                "broadcaster_type": btype or "standard",
                "chat": tw_linked,
                "channel_points": tw_linked and monetized,
                "bits": tw_linked and monetized,
            }
        }

    def register_hotkey(self, hotkey_str: str, callback: Callable[[], None], action_name: str = "") -> bool:
        if not self.has_permission("hotkeys"):
            self.log(f"Permission denied: hotkeys ({hotkey_str})")
            return False
        return self._manager.register_plugin_hotkey(self.plugin_id, hotkey_str, callback, action_name=action_name)

    def register_hotkey_action(
        self,
        action_id: str,
        name: str,
        default_key: str = "",
        callback: Optional[Callable[[], None]] = None,
    ) -> bool:
        """Registers a named hotkey action into the unified Hotkeys & Peripherals tab with conflict detection."""
        if not self.has_permission("hotkeys"):
            self.log(f"Permission denied: hotkeys ({action_id})")
            return False
        return self._manager.register_plugin_hotkey(
            self.plugin_id,
            default_key,
            callback or (lambda: None),
            action_id=action_id,
            action_name=name,
        )

    def get_slobs_client(self) -> Any:
        if not (self.has_permission("slobs_control") or self.has_permission("audio_ducking")):
            return None
        try:
            from streamlabs_client import get_streamlabs_client
            return get_streamlabs_client()
        except Exception:
            return None

    def get_overlay(self) -> Any:
        return self._overlay

    # ------------------------------------------------------------------
    # Cross-Plugin & Host Service Bus (Scoped Permissions)
    # ------------------------------------------------------------------
    def dispatch_event(self, event_name: str, payload: Any = None) -> bool:
        if not self.has_permission("broadcast_events"):
            self.log(f"Permission denied: broadcast_events ({event_name})")
            return False
        self._manager.dispatch_event(event_name, payload)
        return True

    def register_service(
        self,
        service_name: str,
        actions: Dict[str, Callable[..., Any]],
        scope_map: Optional[Dict[str, str]] = None,
        policy: Optional[Dict[str, Any]] = None,
    ) -> bool:
        if not self.has_permission("service_provider"):
            self.log(f"Permission denied: service_provider ({service_name})")
            return False
        return self._manager.register_service(
            self.plugin_id,
            service_name,
            actions,
            scope_map=scope_map,
            policy=policy,
        )

    def unregister_service(self, service_name: Optional[str] = None) -> None:
        self._manager.unregister_service(self.plugin_id, service_name)

    def set_service_policy(self, service_name: str, policy: Dict[str, Any]) -> bool:
        if not self.has_permission("service_provider"):
            return False
        return self._manager.set_service_policy(self.plugin_id, service_name, policy)

    def get_service_policy(self, service_name: str) -> Dict[str, Any]:
        return self._manager.get_service_policy(service_name)

    def call_service(self, service_name: str, action: str, **kwargs: Any) -> Dict[str, Any]:
        return self._manager.call_service(self.plugin_id, service_name, action, **kwargs)

    def list_services(self) -> List[Dict[str, Any]]:
        return self._manager.list_services()

    def register_launch_action(
        self,
        action_id: str,
        label: str,
        callback: Callable[[], Any],
        tooltip: str = "",
        default_enabled: bool = True,
        deorbit_callback: Optional[Callable[[], Any]] = None,
    ) -> bool:
        """Registers a checkbox action on the Stream Launchpad that runs on Launch and optional Deorbit."""
        return self._manager.register_launch_action(
            self.plugin_id,
            action_id=action_id,
            label=label,
            callback=callback,
            tooltip=tooltip,
            default_enabled=default_enabled,
            deorbit_callback=deorbit_callback,
        )

    def register_deorbit_action(
        self,
        action_id: str,
        label: str,
        callback: Callable[[], Any],
        tooltip: str = "",
        default_enabled: bool = True,
    ) -> bool:
        """Registers a checkbox action on the Stream Launchpad De-Orbit checklist."""
        return self._manager.register_deorbit_action(
            self.plugin_id,
            action_id=action_id,
            label=label,
            callback=callback,
            tooltip=tooltip,
            default_enabled=default_enabled,
        )

    def unregister_launch_action(self, action_id: Optional[str] = None) -> None:
        self._manager.unregister_launch_action(self.plugin_id, action_id)

    def abort_launch(self, reason: str = "Plugin requested launch abort") -> None:
        """Aborts an in-progress Stream Launchpad launch with a user-visible reason."""
        self._manager.abort_launch(self.plugin_id, reason)

    def list_installed_plugins(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": p["id"],
                "name": p["name"],
                "icon": p["icon"],
                "enabled": p["enabled"],
                "loaded": p["loaded"],
                "permissions": list(p.get("permissions", [])),
            }
            for p in self._manager.list_plugins()
            if p["id"] != self.plugin_id
        ]

    def get_viewer_points(self, username: str, provider: str = "auto") -> Dict[str, Any]:
        svc = "loyalty" if provider in ("", "auto", None) else str(provider)
        return self.call_service(svc, "get_points", username=username)

    def modify_viewer_points(
        self,
        username: str,
        delta: int,
        reason: str = "",
        provider: str = "auto",
    ) -> Dict[str, Any]:
        svc = "loyalty" if provider in ("", "auto", None) else str(provider)
        return self.call_service(svc, "add_points", username=username, amount=int(delta), reason=reason)


def validate_manifest(manifest: Any) -> Tuple[bool, str]:
    if not isinstance(manifest, dict):
        return False, "plugin.json must be a JSON object."
    for key in ("id", "name", "version", "author"):
        if not str(manifest.get(key, "")).strip():
            return False, f"Missing required manifest field: '{key}'."
    pid = str(manifest["id"]).strip()
    if any(c in pid for c in "/\\:*?\"<>| "):
        return False, "Manifest 'id' must not contain spaces or path characters."
    perms = manifest.get("permissions", [])
    if not isinstance(perms, list):
        return False, "Manifest 'permissions' must be a list."
    manifest["category"] = sanitize_plugin_category(manifest.get("category"))
    allowed_roles = manifest.get("allowed_roles")
    if allowed_roles is not None:
        if not isinstance(allowed_roles, list):
            return False, "Manifest 'allowed_roles' must be a list of role names."
        manifest["allowed_roles"] = [
            str(r).strip().lower()
            for r in allowed_roles
            if str(r).strip().lower() in VALID_PLUGIN_ROLES
        ]
    return True, "OK"


def _validate_zip_safety(zf: zipfile.ZipFile, max_entries: int = 1000, max_total_bytes: int = 100 * 1024 * 1024) -> Tuple[bool, str]:
    """Blocks path traversal, null bytes, symlinks, duplicate entries, and zip bombs."""
    infos = zf.infolist()
    if len(infos) > max_entries:
        return False, f"Plugin archive contains too many entries ({len(infos)} > {max_entries})."
    total_size = 0
    seen: set = set()
    for info in infos:
        raw_name = info.filename
        norm = raw_name.replace("\\", "/")
        if "\x00" in norm or norm.startswith("/") or ".." in norm.split("/") or (len(norm) >= 2 and norm[1] == ":"):
            return False, f"Unsafe archive path rejected: {raw_name}"
        if norm.endswith("/"):
            continue
        key = norm.lower()
        if key in seen:
            return False, f"Duplicate archive entry rejected: {raw_name}"
        seen.add(key)
        # Reject Unix symlinks (mode 0120000)
        if ((info.external_attr >> 16) & 0o170000) == 0o120000:
            return False, f"Symbolic link entry rejected: {raw_name}"
        total_size += max(0, info.file_size)
        if total_size > max_total_bytes:
            return False, "Plugin archive exceeds maximum safe uncompressed size (100 MB)."
        if info.file_size > 10 * 1024 * 1024 and info.compress_size > 0 and (info.file_size / info.compress_size) > 100:
            return False, f"Suspicious compression ratio detected for: {raw_name}"
    return True, "OK"


def _safe_extract_zip(zf: zipfile.ZipFile, dest_dir: str) -> None:
    """Safely extracts a validated ZIP ensuring every target resolves inside dest_dir."""
    dest_real = os.path.realpath(dest_dir)
    for info in zf.infolist():
        norm = info.filename.replace("\\", "/")
        if norm.endswith("/"):
            continue
        target_path = os.path.realpath(os.path.join(dest_real, *norm.split("/")))
        if os.path.commonpath([dest_real, target_path]) != dest_real:
            raise ValueError(f"Unsafe extraction path blocked: {info.filename}")
        os.makedirs(os.path.dirname(target_path), exist_ok=True)
        with zf.open(info, "r") as src, open(target_path, "wb") as dst:
            shutil.copyfileobj(src, dst)


def inspect_calyxplugin_archive(archive_path: str) -> Tuple[bool, Dict[str, Any], str]:
    """Reads and validates plugin.json + ZIP safety + SHA-256 checksums inside a .calyxplugin ZIP."""
    if not os.path.exists(archive_path):
        return False, {}, "Plugin file not found."
    try:
        with zipfile.ZipFile(archive_path, "r") as zf:
            safe_ok, safe_msg = _validate_zip_safety(zf)
            if not safe_ok:
                return False, {}, f"Invalid .calyxplugin: {safe_msg}"
            names = zf.namelist()
            if "plugin.json" not in names:
                return False, {}, "Invalid .calyxplugin: missing plugin.json at archive root."
            if "main.py" not in names:
                return False, {}, "Invalid .calyxplugin: missing main.py at archive root."
            manifest = json.loads(zf.read("plugin.json").decode("utf-8"))
            ok, msg = validate_manifest(manifest)
            if not ok:
                return False, {}, msg

            checksum_ok = True
            if "MANIFEST.sha256" in names:
                expected = json.loads(zf.read("MANIFEST.sha256").decode("utf-8"))
                for rel, digest in expected.items():
                    if rel in names:
                        actual = hashlib.sha256(zf.read(rel)).hexdigest()
                        if actual != digest:
                            checksum_ok = False
                            break
            if not checksum_ok:
                return False, manifest, "Integrity check failed: MANIFEST.sha256 mismatch."
            manifest["_has_checksum"] = "MANIFEST.sha256" in names
            return True, manifest, "OK"
    except zipfile.BadZipFile:
        return False, {}, "File is not a valid .calyxplugin ZIP archive."
    except Exception as e:
        return False, {}, f"Failed to inspect plugin: {e}"


def export_folder_as_calyxplugin(folder_path: str, output_path: str) -> Tuple[bool, str]:
    """14.6 Developer Kit: Packages a plugin folder into a checksummed .calyxplugin bundle."""
    manifest_file = os.path.join(folder_path, "plugin.json")
    entry_file = os.path.join(folder_path, "main.py")
    if not os.path.exists(manifest_file):
        return False, "Folder does not contain plugin.json."
    if not os.path.exists(entry_file):
        return False, "Folder does not contain main.py."
    try:
        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = json.load(f)
        ok, msg = validate_manifest(manifest)
        if not ok:
            return False, msg

        if not output_path.lower().endswith(".calyxplugin"):
            output_path += ".calyxplugin"

        checksums: Dict[str, str] = {}
        files_to_pack: List[Tuple[str, str]] = []
        for root, dirs, files in os.walk(folder_path):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", ".venv")]
            for fn in files:
                if fn.endswith(".pyc") or fn == "MANIFEST.sha256":
                    continue
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, folder_path).replace("\\", "/")
                with open(full, "rb") as rf:
                    checksums[rel] = hashlib.sha256(rf.read()).hexdigest()
                files_to_pack.append((full, rel))

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for full, rel in files_to_pack:
                zf.write(full, arcname=rel)
            zf.writestr("MANIFEST.sha256", json.dumps(checksums, indent=2))
        return True, output_path
    except Exception as e:
        return False, f"Export failed: {e}"


def create_plugin_template(
    target_dir: str,
    plugin_id: str,
    name: str,
    author: str,
    category: str = "PLUGINS",
    allowed_roles: Optional[List[str]] = None,
) -> Tuple[bool, str]:
    """14.6 Developer Kit: Generates a ready-to-edit starter plugin folder."""
    try:
        os.makedirs(target_dir, exist_ok=True)
        manifest: Dict[str, Any] = {
            "id": plugin_id,
            "name": name,
            "version": "1.0.0",
            "author": author,
            "description": "Custom Streamer Calyx plugin built with the Calyx Developer Kit.",
            "category": sanitize_plugin_category(category),
            "icon": "🧩",
            "permissions": ["overlay_toast", "config_storage", "broadcast_events"],
        }
        if allowed_roles:
            clean_roles = [r.strip().lower() for r in allowed_roles if r.strip().lower() in VALID_PLUGIN_ROLES]
            if clean_roles:
                manifest["allowed_roles"] = clean_roles
        with open(os.path.join(target_dir, "plugin.json"), "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

        main_py = f'''from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton
from plugin_engine import CalyxPluginBase


class StarterPlugin(CalyxPluginBase):
    def on_load(self, api):
        super().on_load(api)
        api.on_event("marker_created", self.on_marker)

        # Optional: Register a checkbox on the Stream Launchpad Launch checklist.
        # Pass deorbit_callback=... to ALSO add a separate checkbox under the
        # De-Orbit Actions Checklist on the Launchpad.
        # api.register_launch_action(
        #     action_id="start_on_launch",
        #     label="Start {name} on Launch",
        #     callback=self.on_stream_launch,
        #     deorbit_callback=self.on_stream_deorbit,
        #     tooltip="Runs when you click Launch (and cleans up on De-Orbit).",
        #     default_enabled=False,
        # )

        # Optional: Register a De-Orbit-ONLY checkbox in the Launchpad's
        # De-Orbit Actions Checklist (does not appear in the Launch checklist).
        # api.register_deorbit_action(
        #     action_id="cleanup_on_deorbit",
        #     label="Run {name} cleanup on De-Orbit",
        #     callback=self.on_stream_deorbit,
        #     tooltip="Runs when you click DE-ORBIT / END on the Launchpad.",
        #     default_enabled=False,
        # )

    def on_stream_launch(self):
        # Return False or call self.api.abort_launch("Reason") to halt launch.
        if self.api:
            self.api.log("{name} launch action triggered.")
        return True

    def on_stream_deorbit(self):
        if self.api:
            self.api.log("{name} de-orbit action triggered.")
        return True

    def on_unload(self):
        if self.api:
            self.api.unregister_launch_action()
        super().on_unload()

    def on_marker(self, payload):
        if self.api:
            self.api.log(f"Observed marker: {{payload}}")

    def create_widget(self, parent=None):
        w = QWidget(parent)
        lay = QVBoxLayout(w)
        lay.addWidget(QLabel("<b>{name}</b> — Loaded via CalyxAPI!"))
        btn = QPushButton("Test Overlay Toast")
        btn.clicked.connect(lambda: self.api.show_overlay_toast("Hello from {name}!", True) if self.api else None)
        lay.addWidget(btn)
        lay.addStretch()
        return w
'''
        with open(os.path.join(target_dir, "main.py"), "w", encoding="utf-8") as f:
            f.write(main_py)

        readme = (
            f"# {name}\n\n"
            "## Quick Start\n"
            "1. Edit `plugin.json`, `main.py`, `help.json`, and `tooltips.json`.\n"
            "2. Open **Streamer Calyx -> Plugins & Add-ons -> Export Folder as `.calyxplugin`**.\n\n"
            "## Launchpad & De-Orbit Checklist Hooks\n"
            "In `on_load(self, api)` you can add checkboxes directly to the **Stream Launchpad**:\n\n"
            "- **Launch + optional De-Orbit checkbox:**\n"
            "  ```python\n"
            "  api.register_launch_action(\n"
            '      action_id="my_launch_hook",\n'
            '      label="Enable feature on Launch",\n'
            "      callback=self.on_stream_launch,\n"
            "      deorbit_callback=self.on_stream_deorbit,  # optional: adds a De-Orbit checkbox too\n"
            '      tooltip="Shown on hover in the Launchpad.",\n'
            "      default_enabled=False,\n"
            "  )\n"
            "  ```\n"
            "  To stop a launch due to an error, return `False` (or `(False, \"Reason\")`) or call `api.abort_launch(\"Reason\")`.\n\n"
            "- **De-Orbit-ONLY checkbox:**\n"
            "  ```python\n"
            "  api.register_deorbit_action(\n"
            '      action_id="my_deorbit_hook",\n'
            '      label="Run cleanup on De-Orbit",\n'
            "      callback=self.on_stream_deorbit,\n"
            '      tooltip="Runs when the user clicks DE-ORBIT / END.",\n'
            "      default_enabled=False,\n"
            "  )\n"
            "  ```\n"
            "- Clean up in `on_unload()` with `api.unregister_launch_action()`.\n\n"
            "## Persistent Settings & Updates\n"
            "- Store settings with `api.get_config(default)` / `api.save_config(data)` (saved to `config.json`).\n"
            "- On plugin updates/reinstalls, Calyx automatically preserves `config.json`, `settings.json`, "
            "`user_config.json`, `user_settings.json`, `state.json`, `*.db`/`*.sqlite`/`*.sqlite3`/`*.ini`/`*.cfg`, "
            "and `data/` or `user_data/` folders.\n"
            "- Existing JSON keys always win while newly added default keys are merged in automatically.\n"
            "- Bump `\"version\"` in `plugin.json` (and the catalog) to notify users via the header **🔔 Notification Bell**.\n"
        )
        with open(os.path.join(target_dir, "README.md"), "w", encoding="utf-8") as f:
            f.write(readme)

        help_json = {
            name.lower(): {
                "title": name,
                "body": f"Help documentation for {name}. Shift+Right-Click any widget in this plugin to view its help card.",
            }
        }
        with open(os.path.join(target_dir, "help.json"), "w", encoding="utf-8") as f:
            json.dump(help_json, f, indent=2)

        tooltips_json = {
            "test overlay toast": f"Triggers an example overlay toast from {name}."
        }
        with open(os.path.join(target_dir, "tooltips.json"), "w", encoding="utf-8") as f:
            json.dump(tooltips_json, f, indent=2)
        return True, target_dir
    except Exception as e:
        return False, str(e)


class PluginManager(QObject):
    """
    Manages built-in first-party plugins and user-installed .calyxplugin packages,
    handles crash-isolated lifecycle, event routing, and dynamic UI injection.
    """
    plugins_changed = pyqtSignal()
    catalog_updated = pyqtSignal()
    plugin_error = pyqtSignal(str, str)  # (plugin_id, error_msg)
    services_changed = pyqtSignal()
    launch_actions_changed = pyqtSignal()
    launch_abort_requested = pyqtSignal(str, str)  # (source_id, reason)

    def __init__(self, overlay: Any = None, plugins_dir: str = PLUGINS_ROOT_DIR, parent=None):
        super().__init__(parent)
        self.overlay = overlay
        self.plugins_dir = plugins_dir
        self.state_file = os.path.join(self.plugins_dir, "plugin_state.json")
        os.makedirs(self.plugins_dir, exist_ok=True)

        self._registry: Dict[str, Dict[str, Any]] = {}  # plugin_id -> {manifest, builtin, path, enabled, instance, api, widget}
        self._enabled_state: Dict[str, bool] = {}
        self._event_listeners: Dict[str, List[Tuple[str, Callable]]] = {}
        self._command_listeners: Dict[str, List[Tuple[str, Callable]]] = {}
        self._hotkey_hooks: Dict[str, List[Any]] = {}
        self._role_suspended_plugins: set[str] = set()
        self._services: Dict[str, Dict[str, Any]] = {}
        self._launch_actions: List[Dict[str, Any]] = []
        self._launch_abort_reason: Optional[str] = None
        self._errors: Dict[str, str] = {}
        self._ratings_map: Dict[str, Dict[str, Any]] = {}
        self._settings_window: Any = None
        self._remote_catalog: List[Dict[str, Any]] = [dict(e) for e in CORE_PLUGIN_CATALOG]

        self._load_state()
        self._discover_builtin_plugins()
        self._discover_installed_plugins()

    def _load_state(self):
        try:
            if os.path.exists(self.state_file):
                with open(self.state_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._enabled_state = {str(k): bool(v) for k, v in data.items()}
        except Exception:
            self._enabled_state = {}

    def _save_state(self):
        try:
            os.makedirs(self.plugins_dir, exist_ok=True)
            with open(self.state_file, "w", encoding="utf-8") as f:
                json.dump(self._enabled_state, f, indent=2)
        except Exception as e:
            log_debug("PLUGIN", f"Failed to save plugin state: {e}")

    def _discover_builtin_plugins(self):
        try:
            from builtin_plugins import get_builtin_plugin_specs
            for spec in get_builtin_plugin_specs():
                manifest = spec["manifest"]
                pid = manifest["id"]
                enabled = self._enabled_state.get(pid, True)
                self._registry[pid] = {
                    "manifest": manifest,
                    "builtin": True,
                    "factory": spec["factory"],
                    "path": "",
                    "enabled": enabled,
                    "instance": None,
                    "api": None,
                    "widget": None,
                }
        except Exception as e:
            log_debug("PLUGIN", f"Error loading built-in plugins: {e}")

    def _discover_installed_plugins(self):
        if not os.path.isdir(self.plugins_dir):
            return
        for entry in os.listdir(self.plugins_dir):
            p_dir = os.path.join(self.plugins_dir, entry)
            manifest_path = os.path.join(p_dir, "plugin.json")
            if not os.path.isdir(p_dir) or not os.path.exists(manifest_path):
                continue
            try:
                with open(manifest_path, "r", encoding="utf-8") as f:
                    manifest = json.load(f)
                ok, _ = validate_manifest(manifest)
                if not ok:
                    continue
                pid = manifest["id"]
                enabled = self._enabled_state.get(pid, True)
                self._registry[pid] = {
                    "manifest": manifest,
                    "builtin": False,
                    "factory": None,
                    "path": p_dir,
                    "enabled": enabled,
                    "instance": None,
                    "api": None,
                    "widget": None,
                }
            except Exception as e:
                log_debug("PLUGIN", f"Failed discovering plugin in {p_dir}: {e}")

    def attach_settings_window(self, settings_window: Any):
        self._settings_window = settings_window
        self.load_all_enabled()

    def load_all_enabled(self):
        for pid, info in list(self._registry.items()):
            if info["enabled"] and info["instance"] is None:
                self.load_plugin(pid)

    def _record_plugin_error(self, plugin_id: str, msg: str):
        self._errors[plugin_id] = msg
        log_debug("PLUGIN_ERR", f"[{plugin_id}] {msg}")
        self.plugin_error.emit(plugin_id, msg)

    def load_plugin(self, plugin_id: str) -> bool:
        info = self._registry.get(plugin_id)
        if not info:
            return False
        if info["instance"] is not None:
            return True

        manifest = info["manifest"]
        data_dir = os.path.join(self.plugins_dir, plugin_id)
        api = CalyxAPI(plugin_id, manifest, self.overlay, self, data_dir)

        try:
            if info["builtin"] and info.get("factory"):
                instance = info["factory"]()
            else:
                p_dir = info["path"]
                entry_file = os.path.join(p_dir, manifest.get("entry", "main.py"))
                mod_name = f"calyx_ext_plugin_{plugin_id.replace('.', '_')}"
                norm_p_dir = os.path.normcase(os.path.realpath(p_dir))
                if not any(
                    isinstance(sp, str) and sp and os.path.normcase(os.path.realpath(sp)) == norm_p_dir
                    for sp in sys.path
                ):
                    sys.path.insert(0, p_dir)
                importlib.invalidate_caches()
                spec = importlib.util.spec_from_file_location(mod_name, entry_file)
                if not spec or not spec.loader:
                    raise RuntimeError(f"Could not load module spec for {entry_file}")
                mod = importlib.util.module_from_spec(spec)
                sys.modules[mod_name] = mod
                try:
                    spec.loader.exec_module(mod)
                except Exception:
                    sys.modules.pop(mod_name, None)
                    raise
                plugin_cls = None
                for attr in vars(mod).values():
                    if isinstance(attr, type) and issubclass(attr, CalyxPluginBase) and attr is not CalyxPluginBase:
                        plugin_cls = attr
                        break
                if plugin_cls is None:
                    raise RuntimeError("No CalyxPluginBase subclass found in main.py")
                instance = plugin_cls()

            instance.on_load(api)
            widget = instance.create_widget(self._settings_window)

            # Optional per-plugin help.json & tooltips.json
            if not info.get("builtin") and info.get("path"):
                self._load_plugin_help_and_tooltips(plugin_id, info["path"], widget)

            info["instance"] = instance
            info["api"] = api
            info["widget"] = widget
            self._errors.pop(plugin_id, None)

            if self._settings_window and widget is not None and hasattr(self._settings_window, "register_plugin_page"):
                cat = sanitize_plugin_category(manifest.get("category", "PLUGINS"))
                icon = manifest.get("icon", "🧩")
                name = manifest.get("name", plugin_id)
                self._settings_window.register_plugin_page(
                    plugin_id=plugin_id,
                    title=f"{icon}  {name}",
                    nav_label=f"{icon}  {name}",
                    category_label=cat,
                    widget=widget,
                )
            return True
        except Exception as e:
            tb = traceback.format_exc()
            self._record_plugin_error(plugin_id, f"{e}\n{tb}")
            info["instance"] = None
            info["api"] = None
            info["widget"] = None
            return False

    @staticmethod
    def _is_path_inside_dir(candidate_path: Any, base_norm: str) -> bool:
        """Returns True if candidate_path resolves inside base_norm using os.path.commonpath."""
        if not candidate_path or not isinstance(candidate_path, (str, os.PathLike)):
            return False
        try:
            cand_norm = os.path.normcase(os.path.realpath(os.fspath(candidate_path)))
            return os.path.commonpath([base_norm, cand_norm]) == base_norm
        except (ValueError, OSError):
            return False

    def _evict_plugin_modules(self, plugin_id: str, p_dir: str) -> List[str]:
        """Evicts ONLY modules and sys.path entries definitively belonging to plugin_id."""
        evicted: List[str] = []
        entry_mod_name = f"calyx_ext_plugin_{plugin_id.replace('.', '_')}"
        if entry_mod_name in sys.modules:
            sys.modules.pop(entry_mod_name, None)
            evicted.append(entry_mod_name)

        try:
            norm_p_dir = os.path.normcase(os.path.realpath(p_dir))
        except (ValueError, OSError):
            importlib.invalidate_caches()
            return evicted

        for mname, mod in list(sys.modules.items()):
            if mod is None:
                continue
            matched = self._is_path_inside_dir(getattr(mod, "__file__", None), norm_p_dir)
            if not matched:
                mod_path = getattr(mod, "__path__", None)
                if mod_path and not isinstance(mod_path, (str, bytes)):
                    try:
                        for sub_p in mod_path:
                            if self._is_path_inside_dir(sub_p, norm_p_dir):
                                matched = True
                                break
                    except TypeError:
                        pass
            if matched:
                sys.modules.pop(mname, None)
                evicted.append(mname)

        new_sys_path: List[str] = []
        for sp in sys.path:
            if not sp or not isinstance(sp, str):
                new_sys_path.append(sp)
                continue
            try:
                if os.path.normcase(os.path.realpath(sp)) == norm_p_dir:
                    continue
            except (ValueError, OSError):
                pass
            new_sys_path.append(sp)
        sys.path[:] = new_sys_path

        importlib.invalidate_caches()
        return evicted

    def unload_plugin(self, plugin_id: str):
        info = self._registry.get(plugin_id)
        if not info:
            return
        # Remove event subscriptions, command handlers, services, launchpad actions & hotkeys
        self.unregister_service(plugin_id)
        self.unregister_launch_action(plugin_id)
        for ev, subs in list(self._event_listeners.items()):
            self._event_listeners[ev] = [(pid, cb) for pid, cb in subs if pid != plugin_id]
        for cmd, subs in list(self._command_listeners.items()):
            self._command_listeners[cmd] = [(pid, cb) for pid, cb in subs if pid != plugin_id]
        for hk in self._hotkey_hooks.pop(plugin_id, []):
            if isinstance(hk, list):
                try:
                    from input_manager import get_global_hotkey_dispatcher
                    get_global_hotkey_dispatcher().unregister(hk)
                except Exception:
                    pass
        input_mgr = getattr(self.overlay, "input_manager", None) if self.overlay else None
        if input_mgr and hasattr(input_mgr, "unregister_dynamic_actions_by_prefix"):
            input_mgr.unregister_dynamic_actions_by_prefix(f"plugin.{plugin_id}.")
        try:
            from context_help import unregister_plugin_help
            unregister_plugin_help(plugin_id)
        except Exception:
            pass

        inst = info.get("instance")
        if inst is not None:
            try:
                inst.on_unload()
            except Exception as e:
                self._record_plugin_error(plugin_id, f"on_unload: {e}")

        if self._settings_window and hasattr(self._settings_window, "unregister_plugin_page"):
            try:
                self._settings_window.unregister_plugin_page(plugin_id)
            except Exception:
                pass

        info["instance"] = None
        info["api"] = None
        info["widget"] = None

        if not info.get("builtin") and info.get("path"):
            evicted = self._evict_plugin_modules(plugin_id, info["path"])
            if evicted:
                log_debug("PLUGIN", f"Evicted {len(evicted)} cached module(s) for '{plugin_id}' on unload.")

    def set_plugin_enabled(self, plugin_id: str, enabled: bool):
        info = self._registry.get(plugin_id)
        if not info:
            return
        info["enabled"] = bool(enabled)
        self._enabled_state[plugin_id] = bool(enabled)
        self._save_state()
        if enabled:
            self._role_suspended_plugins.discard(plugin_id)
            self.load_plugin(plugin_id)
        else:
            self._role_suspended_plugins.discard(plugin_id)
            self.unload_plugin(plugin_id)
        self.plugins_changed.emit()

    def apply_role_profile(self, role_profile: str):
        """
        Temporarily suspends host-only service_provider plugins (StreamElements/Streamlabs)
        when in `director` role and any plugins whose `allowed_roles` excludes `role_profile`
        (while `hybrid` unlocks all), without mutating plugin_state.json.
        """
        role = (role_profile or "streamer").strip().lower()
        changed = False
        for pid, info in list(self._registry.items()):
            if not info.get("enabled"):
                continue
            manifest = info.get("manifest", {}) or {}
            perms = set(manifest.get("permissions", []) or [])
            blocked_by_service = (role == "director" and "service_provider" in perms)
            blocked_by_role = not is_plugin_allowed_for_role(manifest, role)
            should_suspend = blocked_by_service or blocked_by_role

            if should_suspend:
                if info.get("instance") is not None:
                    self.unload_plugin(pid)
                    self._role_suspended_plugins.add(pid)
                    changed = True
                elif pid in self._enabled_state:
                    self._role_suspended_plugins.add(pid)
            elif pid in self._role_suspended_plugins:
                if info.get("instance") is None:
                    self.load_plugin(pid)
                    changed = True
                self._role_suspended_plugins.discard(pid)
        if changed:
            self.plugins_changed.emit()

    def shutdown(self):
        """Unloads all plugins and flushes widget deletions while PluginManager is still alive."""
        for pid in list(self._registry.keys()):
            try:
                self.unload_plugin(pid)
            except Exception:
                pass
        try:
            from PyQt6.QtWidgets import QApplication
            app = QApplication.instance()
            if app is not None:
                app.processEvents()
        except Exception:
            pass

    @staticmethod
    def _snapshot_plugin_user_data(dest_dir: str) -> Dict[str, Any]:
        """Captures user config/settings files and data/ folders so updates preserve them."""
        snap: Dict[str, Any] = {"files": {}, "dirs": {}}
        if not os.path.isdir(dest_dir):
            return snap
        for name in os.listdir(dest_dir):
            full = os.path.join(dest_dir, name)
            low = name.lower()
            if os.path.isfile(full):
                if low in _PRESERVED_JSON_NAMES or low.endswith(_PRESERVED_EXTS):
                    try:
                        with open(full, "rb") as f:
                            snap["files"][name] = f.read()
                    except OSError:
                        pass
            elif os.path.isdir(full) and low in _PRESERVED_DIRS:
                dir_files: Dict[str, bytes] = {}
                for root, _, files in os.walk(full):
                    for fn in files:
                        fp = os.path.join(root, fn)
                        rel = os.path.relpath(fp, full)
                        try:
                            with open(fp, "rb") as f:
                                dir_files[rel] = f.read()
                        except OSError:
                            pass
                if dir_files:
                    snap["dirs"][name] = dir_files
        return snap

    @staticmethod
    def _restore_plugin_user_data(snap: Dict[str, Any], dest_dir: str) -> None:
        """Restores user settings over extracted defaults, deep-merging JSON dicts so new keys stay."""
        for name, saved_bytes in (snap.get("files") or {}).items():
            target = os.path.join(dest_dir, name)
            if name.lower() in _PRESERVED_JSON_NAMES and os.path.isfile(target):
                try:
                    new_obj = json.loads(saved_bytes.decode("utf-8"))
                    def_obj = json.loads(open(target, "r", encoding="utf-8").read())
                    if isinstance(def_obj, dict) and isinstance(new_obj, dict):
                        merged = {**def_obj, **new_obj}
                        with open(target, "w", encoding="utf-8") as f:
                            json.dump(merged, f, indent=2)
                        continue
                except Exception:
                    pass
            try:
                with open(target, "wb") as f:
                    f.write(saved_bytes)
            except OSError:
                pass
        for dname, rel_map in (snap.get("dirs") or {}).items():
            for rel, data_bytes in rel_map.items():
                target = os.path.join(dest_dir, dname, rel)
                try:
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with open(target, "wb") as f:
                        f.write(data_bytes)
                except OSError:
                    pass

    def install_calyxplugin(self, archive_path: str) -> Tuple[bool, str]:
        ok, manifest, msg = inspect_calyxplugin_archive(archive_path)
        if not ok:
            return False, msg
        pid = manifest["id"]
        dest_dir = os.path.join(self.plugins_dir, pid)
        if pid in self._registry and not self._registry[pid]["builtin"]:
            self.unload_plugin(pid)
        saved_user_data = self._snapshot_plugin_user_data(dest_dir)
        if os.path.exists(dest_dir):
            shutil.rmtree(dest_dir, ignore_errors=True)
        os.makedirs(dest_dir, exist_ok=True)
        with zipfile.ZipFile(archive_path, "r") as zf:
            safe_ok, safe_msg = _validate_zip_safety(zf)
            if not safe_ok:
                self._restore_plugin_user_data(saved_user_data, dest_dir)
                return False, f"Install blocked: {safe_msg}"
            _safe_extract_zip(zf, dest_dir)
        self._restore_plugin_user_data(saved_user_data, dest_dir)

        self._enabled_state[pid] = True
        self._save_state()
        self._registry[pid] = {
            "manifest": manifest,
            "builtin": False,
            "factory": None,
            "path": dest_dir,
            "enabled": True,
            "instance": None,
            "api": None,
            "widget": None,
        }
        loaded = self.load_plugin(pid)
        self.plugins_changed.emit()
        if not loaded:
            return False, f"Installed, but failed to load: {self._errors.get(pid, 'Unknown error')}"
        return True, f"Installed '{manifest.get('name', pid)}' v{manifest.get('version', '1.0.0')}"

    def uninstall_plugin(self, plugin_id: str) -> Tuple[bool, str]:
        info = self._registry.get(plugin_id)
        if not info:
            return False, "Plugin not found."
        if info["builtin"]:
            return False, "Built-in core plugins can be toggled off, not uninstalled."
        self.unload_plugin(plugin_id)
        p_dir = info.get("path", "")
        if p_dir and os.path.isdir(p_dir):
            shutil.rmtree(p_dir, ignore_errors=True)
        self._registry.pop(plugin_id, None)
        self._enabled_state.pop(plugin_id, None)
        self._save_state()
        self.plugins_changed.emit()
        return True, f"Uninstalled '{plugin_id}'."

    def list_plugins(self) -> List[Dict[str, Any]]:
        catalog_by_id = {c["id"]: c for c in self._remote_catalog if isinstance(c, dict) and c.get("id")}
        core_ids = {pid for pid, c in catalog_by_id.items() if c.get("core", True)}
        out = []
        for pid, info in self._registry.items():
            m = info["manifest"]
            rinfo = self._get_rating_for_plugin(pid)
            local_ver = str(m.get("version", "1.0.0"))
            cat_entry = catalog_by_id.get(pid)
            latest_ver = str(cat_entry.get("version", "")) if cat_entry else ""
            has_update = bool(cat_entry and _is_newer_version(latest_ver, local_ver))
            out.append({
                "id": pid,
                "name": m.get("name", pid),
                "version": local_ver,
                "latest_version": latest_ver,
                "update_available": has_update,
                "author": m.get("author", "Unknown"),
                "description": m.get("description", ""),
                "category": m.get("category", "PLUGINS"),
                "icon": m.get("icon", "🧩"),
                "permissions": m.get("permissions", []),
                "builtin": info["builtin"],
                "is_core": bool(info["builtin"] or pid in core_ids),
                "enabled": info["enabled"],
                "loaded": info["instance"] is not None,
                "error": self._errors.get(pid, ""),
                "rating_avg": rinfo.get("rating_avg"),
                "rating_count": rinfo.get("rating_count", 0),
            })
        return out

    def list_plugin_updates(self) -> List[Dict[str, Any]]:
        """Returns installed plugins that have a newer version available in the catalog."""
        updates: List[Dict[str, Any]] = []
        for entry in self.list_core_catalog():
            if entry.get("installed") and entry.get("update_available"):
                updates.append(entry)
        return updates

    def get_website_base_url(self) -> str:
        env_base = os.environ.get("CALYX_WEBSITE_BASE_URL", "").strip()
        if env_base:
            return env_base.rstrip("/")
        ov_base = str(getattr(self.overlay, "calyx_website_base_url", "") if self.overlay else "" or "").strip()
        if ov_base:
            return ov_base.rstrip("/")
        return CALYX_WEBSITE_BASE_URL.rstrip("/")

    def _get_rating_for_plugin(self, plugin_id: str, entry: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        for key in (plugin_id, PLUGIN_RATING_ID_ALIASES.get(plugin_id, "")):
            if key and key in self._ratings_map:
                r = self._ratings_map[key]
                return {
                    "rating_avg": r.get("rating_avg"),
                    "rating_count": int(r.get("rating_count", 0) or 0),
                }
        if entry and entry.get("rating_avg") is not None:
            return {
                "rating_avg": entry.get("rating_avg"),
                "rating_count": int(entry.get("rating_count", 0) or 0),
            }
        return {"rating_avg": None, "rating_count": 0}

    def refresh_core_catalog_async(self):
        """Fetches the latest plugins/catalog.json from GitHub, certified Calyx Website catalog, and ratings.json."""
        def _fetch():
            base_url = self.get_website_base_url()
            github_urls = [
                "https://raw.githubusercontent.com/thawizanator/streamer-calyx/develop/plugins/catalog.json",
                "https://raw.githubusercontent.com/thawizanator/streamer-calyx/main/plugins/catalog.json",
            ]
            merged_by_id: Dict[str, Dict[str, Any]] = {}
            for url in github_urls:
                try:
                    req = urllib.request.Request(url, headers={"User-Agent": "StreamerCalyx-Catalog/1.0"})
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    if isinstance(data, list) and data:
                        for entry in data:
                            if isinstance(entry, dict) and entry.get("id"):
                                merged_by_id[entry["id"]] = {
                                    **entry,
                                    "core": bool(entry.get("core", True)),
                                    "location": str(entry.get("location") or entry.get("source") or "GitHub"),
                                }
                        break
                except Exception:
                    continue

            if not merged_by_id:
                for entry in CORE_PLUGIN_CATALOG:
                    merged_by_id[entry["id"]] = {
                        **entry,
                        "core": bool(entry.get("core", True)),
                        "location": str(entry.get("location") or "GitHub"),
                    }

            website_url = os.environ.get("CALYX_WEBSITE_CATALOG_URL", f"{base_url}/api/plugins/catalog.json").strip()
            if website_url:
                try:
                    req = urllib.request.Request(website_url, headers={"User-Agent": "StreamerCalyx-Catalog/1.0"})
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        wdata = json.loads(resp.read().decode("utf-8"))
                    wlist = wdata.get("plugins", []) if isinstance(wdata, dict) else wdata
                    if isinstance(wlist, list):
                        for entry in wlist:
                            if isinstance(entry, dict) and entry.get("id"):
                                if entry.get("certified") is not True:
                                    continue
                                pid = entry["id"]
                                if pid not in merged_by_id:
                                    merged_by_id[pid] = {
                                        **entry,
                                        "core": bool(entry.get("core", False)),
                                        "certified": True,
                                        "location": str(entry.get("location") or entry.get("source") or "Calyx Website"),
                                    }
                except Exception:
                    pass

            ratings_url = os.environ.get("CALYX_WEBSITE_RATINGS_URL", f"{base_url}/api/plugins/ratings.json").strip()
            if ratings_url:
                try:
                    req = urllib.request.Request(ratings_url, headers={"User-Agent": "StreamerCalyx-Catalog/1.0"})
                    with urllib.request.urlopen(req, timeout=8) as resp:
                        rdata = json.loads(resp.read().decode("utf-8"))
                    rmap = rdata.get("ratings", {}) if isinstance(rdata, dict) else {}
                    if isinstance(rmap, dict):
                        self._ratings_map = dict(rmap)
                except Exception:
                    pass

            if merged_by_id:
                self._remote_catalog = list(merged_by_id.values())
                self.catalog_updated.emit()
                self.plugins_changed.emit()

        threading.Thread(target=_fetch, daemon=True).start()

    def list_core_catalog(self) -> List[Dict[str, Any]]:
        """Returns official downloadable plugins (GitHub & Calyx Website) with install status & ratings."""
        out = []
        for entry in self._remote_catalog:
            pid = entry["id"]
            installed_info = self._registry.get(pid)
            installed_ver = str(installed_info["manifest"].get("version", "1.0.0")) if installed_info else ""
            remote_ver = str(entry.get("version", "1.0.0"))
            update_avail = bool(installed_info and _is_newer_version(remote_ver, installed_ver))
            rinfo = self._get_rating_for_plugin(pid, entry)
            out.append({
                **entry,
                "core": bool(entry.get("core", True)),
                "location": str(entry.get("location") or entry.get("source") or "GitHub"),
                "rating_avg": rinfo.get("rating_avg"),
                "rating_count": rinfo.get("rating_count", 0),
                "installed": installed_info is not None,
                "installed_version": installed_ver,
                "update_available": update_avail,
                "enabled": bool(installed_info["enabled"]) if installed_info else False,
                "loaded": bool(installed_info and installed_info["instance"] is not None),
            })
        return out

    def submit_plugin_rating(
        self,
        plugin_uid: str,
        rating: int,
        review_text: str = "",
        session_token: str = "",
    ) -> Tuple[bool, Dict[str, Any]]:
        """Submits an in-app plugin rating (1-5) to POST /api/plugins/rate."""
        rate_url = os.environ.get("CALYX_WEBSITE_RATE_URL", f"{self.get_website_base_url()}/api/plugins/rate").strip()
        tok = str(session_token or getattr(self.overlay, "calyx_session_token", "") or "").strip()
        headers = {
            "Content-Type": "application/json",
            "X-Calyx-Client": "desktop-app",
            "User-Agent": "StreamerCalyx-Desktop/1.0",
        }
        if tok:
            headers["Authorization"] = f"Bearer {tok}"

        api_uid = PLUGIN_RATING_ID_ALIASES.get(str(plugin_uid).strip(), str(plugin_uid).strip())
        payload = {
            "plugin_uid": api_uid,
            "rating": max(1, min(5, int(rating))),
            "review_text": str(review_text or "").strip(),
            "fingerprint": get_machine_fingerprint(),
        }
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(rate_url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if isinstance(data, dict):
                r_avg = data.get("rating_avg")
                r_cnt = data.get("rating_count")
                if r_avg is not None:
                    self._ratings_map[plugin_uid] = {
                        "rating_avg": r_avg,
                        "rating_count": int(r_cnt or 0),
                    }
                    for e in self._remote_catalog:
                        if e.get("id") == plugin_uid:
                            e["rating_avg"] = r_avg
                            e["rating_count"] = int(r_cnt or 0)
                    self.catalog_updated.emit()
                    self.plugins_changed.emit()
                return True, data
            return True, {}
        except urllib.error.HTTPError as he:
            try:
                err_data = json.loads(he.read().decode("utf-8"))
            except Exception:
                err_data = {"error": f"HTTP {he.code}: {he.reason}"}
            if not isinstance(err_data, dict):
                err_data = {"error": str(err_data)}
            err_data.setdefault("status_code", he.code)
            return False, err_data
        except Exception as e:
            return False, {"error": str(e)}

    def download_core_plugin_archive(self, plugin_id: str, dest_path: str) -> Tuple[bool, str]:
        """Downloads a core .calyxplugin package from GitHub and verifies its SHA-256 manifest."""
        entry = next((e for e in self._remote_catalog if e["id"] == plugin_id), None)
        if not entry:
            return False, f"Unknown core plugin '{plugin_id}'."
        url = entry["download_url"]
        urls_to_try = [url]
        if "/main/plugins/" in url:
            urls_to_try.append(url.replace("/main/plugins/", "/develop/plugins/"))
        last_err = ""
        data = b""
        for candidate_url in urls_to_try:
            try:
                req = urllib.request.Request(candidate_url, headers={"User-Agent": "StreamerCalyx-PluginDownloader/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = resp.read()
                if data:
                    break
            except urllib.error.HTTPError as e:
                last_err = f"HTTP {e.code} fetching {candidate_url}"
            except Exception as e:
                last_err = f"Download failed: {e}"
        if not data:
            return False, last_err or "Downloaded archive is empty."
        try:
            os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
            with open(dest_path, "wb") as f:
                f.write(data)
            ok, _manifest, msg = inspect_calyxplugin_archive(dest_path)
            if not ok:
                try:
                    os.remove(dest_path)
                except Exception:
                    pass
                return False, f"Downloaded archive failed verification: {msg}"
            return True, dest_path
        except Exception as e:
            return False, f"Download failed: {e}"

    def download_and_install_core_plugin(self, plugin_id: str) -> Tuple[bool, str]:
        """Synchronously downloads, verifies, and installs a core plugin."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_pkg = os.path.join(tmp, f"{plugin_id}.calyxplugin")
            ok, msg = self.download_core_plugin_archive(plugin_id, tmp_pkg)
            if not ok:
                return False, msg
            return self.install_calyxplugin(tmp_pkg)

    # ------------------------------------------------------------------
    # Crash-Isolated Event & Hotkey Dispatch
    # ------------------------------------------------------------------
    def subscribe_event(self, plugin_id: str, event_name: str, callback: Callable[[Any], None]):
        subs = self._event_listeners.setdefault(event_name, [])
        subs.append((plugin_id, callback))

    def subscribe_command(self, plugin_id: str, command: str, callback: Callable[[Dict[str, Any]], None]):
        subs = self._command_listeners.setdefault(command.lower().strip(), [])
        subs.append((plugin_id, callback))

    def dispatch_chat_message(self, payload: Dict[str, Any]):
        self.dispatch_event("chat_message", payload)
        cmd = str(payload.get("command", "") or "").lower().strip()
        if cmd:
            for pid, cb in list(self._command_listeners.get(cmd, [])):
                try:
                    cb(payload)
                except Exception as e:
                    self._record_plugin_error(pid, f"command '{cmd}': {e}")

    def dispatch_event(self, event_name: str, payload: Any = None):
        for pid, cb in list(self._event_listeners.get(event_name, [])):
            try:
                cb(payload)
            except Exception as e:
                self._record_plugin_error(pid, f"event '{event_name}': {e}")

    def _load_plugin_help_and_tooltips(self, plugin_id: str, p_dir: str, widget: Optional[QWidget]):
        try:
            from context_help import apply_plugin_tooltips, register_plugin_help
            help_data = None
            tips_data = None
            hp = os.path.join(p_dir, "help.json")
            tp = os.path.join(p_dir, "tooltips.json")
            if os.path.isfile(hp):
                with open(hp, "r", encoding="utf-8") as f:
                    help_data = json.load(f)
            if os.path.isfile(tp):
                with open(tp, "r", encoding="utf-8") as f:
                    tips_data = json.load(f)
            if help_data or tips_data:
                register_plugin_help(plugin_id, help_data, tips_data)
            if tips_data and widget is not None:
                apply_plugin_tooltips(plugin_id, widget)
        except Exception as e:
            log_debug("PLUGIN_HELP", f"Could not load help/tooltips for {plugin_id}: {e}")

    def register_plugin_hotkey(
        self,
        plugin_id: str,
        hotkey_str: str,
        callback: Callable[[], None],
        action_id: str = "",
        action_name: str = "",
    ) -> bool:
        def _guarded():
            try:
                callback()
            except Exception as e:
                self._record_plugin_error(plugin_id, f"hotkey '{hotkey_str}': {e}")

        input_mgr = getattr(self.overlay, "input_manager", None) if self.overlay else None
        if input_mgr and hasattr(input_mgr, "register_dynamic_action"):
            p_info = self._registry.get(plugin_id, {})
            p_name = p_info.get("manifest", {}).get("name", plugin_id)
            slug = (action_id or hotkey_str or "action").strip().lower().replace(" ", "_")
            full_id = f"plugin.{plugin_id}.{slug}"
            disp_name = action_name or f"{p_name}: {hotkey_str or slug}"
            ok, conflict = input_mgr.register_dynamic_action(
                full_id,
                disp_name,
                default_key=hotkey_str or "",
                callback=_guarded,
                category="Plugins",
            )
            if not ok and conflict:
                msg = (
                    f"Plugin '{p_name}' hotkey '{hotkey_str}' conflicts with "
                    f"'{conflict.get('name', conflict.get('id'))}'."
                )
                log_debug("PLUGIN_HOTKEY_CONFLICT", msg)
                if self._settings_window is not None:
                    try:
                        from PyQt6.QtWidgets import QMessageBox
                        box = QMessageBox(self._settings_window)
                        box.setWindowTitle("Plugin Hotkey Conflict")
                        box.setIcon(QMessageBox.Icon.Warning)
                        box.setText(
                            f"{msg}\n\nHow would you like to handle this?"
                        )
                        btn_rebind = box.addButton("Open Hotkeys Tab to Rebind", QMessageBox.ButtonRole.AcceptRole)
                        btn_override = box.addButton("Use for Plugin (Disable Existing)", QMessageBox.ButtonRole.DestructiveRole)
                        box.addButton("Keep Existing (Leave Plugin Unbound)", QMessageBox.ButtonRole.RejectRole)
                        box.exec()
                        clicked = box.clickedButton()
                        if clicked == btn_override:
                            input_mgr.clear_binding(conflict["id"])
                            input_mgr.set_binding(full_id, "keyboard", hotkey_str, 0.0, True)
                            ok = True
                        elif clicked == btn_rebind and hasattr(self._settings_window, "set_view_index"):
                            self._settings_window.set_view_index(8)
                    except Exception:
                        pass
            if self._settings_window and hasattr(self._settings_window, "tab_hotkeys"):
                try:
                    self._settings_window.tab_hotkeys.populate_table()
                except Exception:
                    pass
            return ok

        if not hotkey_str:
            return False
        try:
            if sys.platform == "win32":
                from input_manager import get_global_hotkey_dispatcher, parse_win32_hotkey
                if parse_win32_hotkey(hotkey_str):
                    hk_ids = get_global_hotkey_dispatcher().register(hotkey_str, _guarded)
                    if hk_ids:
                        self._hotkey_hooks.setdefault(plugin_id, []).append(hk_ids)
                        return True
                    return False
                self._record_plugin_error(plugin_id, f"register_hotkey '{hotkey_str}': unsupported Win32 hotkey chord")
                return False
            return False
        except Exception as e:
            self._record_plugin_error(plugin_id, f"register_hotkey '{hotkey_str}': {e}")
            return False

    # ------------------------------------------------------------------
    # Cross-Plugin & Host Service Bus
    # ------------------------------------------------------------------
    def register_service(
        self,
        provider_id: str,
        service_name: str,
        actions: Dict[str, Callable[..., Any]],
        scope_map: Optional[Dict[str, str]] = None,
        policy: Optional[Dict[str, Any]] = None,
    ) -> bool:
        sname = str(service_name or "").strip().lower()
        if not sname or not isinstance(actions, dict):
            return False
        self._services[sname] = {
            "provider_id": provider_id,
            "actions": dict(actions),
            "scope_map": dict(scope_map or {}),
            "policy": dict(policy or {}),
        }
        self.services_changed.emit()
        return True

    def unregister_service(self, provider_id: str, service_name: Optional[str] = None) -> None:
        removed = False
        for sname in list(self._services.keys()):
            if self._services[sname].get("provider_id") == provider_id:
                if service_name is None or sname == str(service_name).strip().lower():
                    self._services.pop(sname, None)
                    removed = True
        if removed:
            self.services_changed.emit()

    def set_service_policy(self, provider_id: str, service_name: str, policy: Dict[str, Any]) -> bool:
        sname = str(service_name or "").strip().lower()
        svc = self._services.get(sname)
        if not svc or svc.get("provider_id") != provider_id:
            return False
        svc["policy"] = dict(policy or {})
        return True

    def get_service_policy(self, service_name: str) -> Dict[str, Any]:
        svc = self._services.get(str(service_name or "").strip().lower())
        return dict(svc.get("policy", {})) if svc else {}

    # ------------------------------------------------------------------
    # Stream Launchpad Plugin Actions & Abort Hooks
    # ------------------------------------------------------------------
    def register_launch_action(
        self,
        plugin_id: str,
        action_id: str,
        label: str,
        callback: Callable[[], Any],
        tooltip: str = "",
        default_enabled: bool = True,
        deorbit_callback: Optional[Callable[[], Any]] = None,
        deorbit_label: str = "",
        launch_visible: bool = True,
    ) -> bool:
        aid = str(action_id or "").strip()
        lbl = str(label or "").strip()
        if not aid or not lbl or not callable(callback):
            return False
        info = self._registry.get(plugin_id, {})
        plugin_name = (info.get("manifest") or {}).get("name", plugin_id)
        self._launch_actions = [
            a for a in self._launch_actions
            if not (a["plugin_id"] == plugin_id and a["action_id"] == aid)
        ]
        self._launch_actions.append({
            "key": f"{plugin_id}:{aid}",
            "plugin_id": plugin_id,
            "plugin_name": plugin_name,
            "action_id": aid,
            "label": lbl,
            "deorbit_label": str(deorbit_label or lbl),
            "tooltip": str(tooltip or ""),
            "default_enabled": bool(default_enabled),
            "launch_visible": bool(launch_visible),
            "callback": callback,
            "deorbit_callback": deorbit_callback if callable(deorbit_callback) else None,
        })
        self.launch_actions_changed.emit()
        return True

    def register_deorbit_action(
        self,
        plugin_id: str,
        action_id: str,
        label: str,
        callback: Callable[[], Any],
        tooltip: str = "",
        default_enabled: bool = True,
    ) -> bool:
        if not callable(callback):
            return False
        return self.register_launch_action(
            plugin_id=plugin_id,
            action_id=action_id,
            label=label,
            callback=lambda: True,
            tooltip=tooltip,
            default_enabled=default_enabled,
            deorbit_callback=callback,
            deorbit_label=label,
            launch_visible=False,
        )

    def unregister_launch_action(self, plugin_id: str, action_id: Optional[str] = None) -> None:
        before = len(self._launch_actions)
        if action_id is None:
            self._launch_actions = [a for a in self._launch_actions if a["plugin_id"] != plugin_id]
        else:
            aid = str(action_id).strip()
            self._launch_actions = [
                a for a in self._launch_actions
                if not (a["plugin_id"] == plugin_id and a["action_id"] == aid)
            ]
        if len(self._launch_actions) != before:
            self.launch_actions_changed.emit()

    def get_launch_actions(self) -> List[Dict[str, Any]]:
        return [dict(a) for a in self._launch_actions]

    def abort_launch(self, source_id: str, reason: str = "") -> None:
        msg = str(reason or "").strip() or f"{source_id} requested launch abort."
        self._launch_abort_reason = msg
        log_debug("LAUNCHPAD", f"Launch abort requested by '{source_id}': {msg}")
        self.launch_abort_requested.emit(str(source_id), msg)

    def execute_launch_action(self, plugin_id: str, action_id: str) -> Tuple[bool, str]:
        target = next(
            (a for a in self._launch_actions if a["plugin_id"] == plugin_id and a["action_id"] == action_id),
            None,
        )
        if not target:
            return True, ""
        self._launch_abort_reason = None
        try:
            res = target["callback"]()
            if self._launch_abort_reason:
                return False, self._launch_abort_reason
            if res is False:
                return False, f"{target['label']} failed to start."
            if isinstance(res, (tuple, list)) and len(res) >= 1 and res[0] is False:
                err_msg = str(res[1]) if len(res) > 1 and res[1] else f"{target['label']} failed to start."
                return False, err_msg
            return True, ""
        except Exception as e:
            self._record_plugin_error(plugin_id, f"launch_action '{action_id}': {e}")
            return False, str(e)

    def execute_deorbit_action(self, plugin_id: str, action_id: str) -> Tuple[bool, str]:
        target = next(
            (a for a in self._launch_actions if a["plugin_id"] == plugin_id and a["action_id"] == action_id),
            None,
        )
        if not target:
            return True, ""
        cb = target.get("deorbit_callback")
        if not callable(cb):
            return True, ""
        try:
            cb()
            return True, ""
        except Exception as e:
            self._record_plugin_error(plugin_id, f"deorbit_action '{action_id}': {e}")
            return False, str(e)

    def list_services(self) -> List[Dict[str, Any]]:
        return [
            {
                "service": sname,
                "provider_id": svc["provider_id"],
                "actions": sorted(svc["actions"].keys()),
                "scopes": dict(svc["scope_map"]),
            }
            for sname, svc in self._services.items()
        ]

    def _resolve_service_name(self, service_name: str) -> Optional[str]:
        sname = str(service_name or "").strip().lower()
        if sname in self._services:
            return sname
        if sname == "loyalty":
            for candidate in ("streamelements", "streamlabs"):
                if candidate in self._services:
                    return candidate
        return None

    def call_service(self, caller_id: str, service_name: str, action: str, **kwargs: Any) -> Dict[str, Any]:
        resolved = self._resolve_service_name(service_name)
        if not resolved:
            return {"ok": False, "error": f"Service '{service_name}' is not available or not loaded."}
        svc = self._services[resolved]
        handler = svc["actions"].get(action)
        if not handler:
            return {"ok": False, "error": f"Unknown action '{action}' on service '{resolved}'."}

        provider_id = svc["provider_id"]
        required_scope = svc["scope_map"].get(action)
        is_host = caller_id == "__host__"
        is_self = caller_id == provider_id

        if not is_host and not is_self:
            caller_info = self._registry.get(caller_id)
            caller_perms = set(caller_info["manifest"].get("permissions", [])) if caller_info else set()
            if required_scope and required_scope not in caller_perms:
                self._notify_service_audit(svc, caller_id, action, required_scope, False, "Missing manifest permission", kwargs)
                return {"ok": False, "error": f"Plugin '{caller_id}' lacks manifest permission '{required_scope}'."}

            policy = svc.get("policy", {})
            allowed_scopes = policy.get("allowed_scopes", {})
            if required_scope and allowed_scopes and not allowed_scopes.get(required_scope, False):
                self._notify_service_audit(svc, caller_id, action, required_scope, False, "Blocked by provider scope policy", kwargs)
                return {"ok": False, "error": f"'{required_scope}' access is disabled in {resolved} permissions."}

            overrides = policy.get("plugin_overrides", {})
            if caller_id in overrides:
                ov_cfg = overrides[caller_id]
                if not ov_cfg.get("enabled", True):
                    self._notify_service_audit(svc, caller_id, action, required_scope or "", False, "Plugin blocked by user", kwargs)
                    return {"ok": False, "error": f"Plugin '{caller_id}' is blocked by {resolved} access control."}
                ov_scopes = ov_cfg.get("scopes", {})
                if required_scope and required_scope in ov_scopes and not ov_scopes[required_scope]:
                    self._notify_service_audit(svc, caller_id, action, required_scope, False, "Scope denied for plugin", kwargs)
                    return {"ok": False, "error": f"Scope '{required_scope}' denied for '{caller_id}'."}

        try:
            res = handler(caller_id=caller_id, **kwargs)
            self._notify_service_audit(svc, caller_id, action, required_scope or "open", True, "OK", kwargs)
            if isinstance(res, dict) and "ok" in res:
                return res
            return {"ok": True, "data": res}
        except Exception as e:
            self._record_plugin_error(provider_id, f"service '{resolved}.{action}': {e}")
            return {"ok": False, "error": str(e)}

    def _notify_service_audit(
        self,
        svc: Dict[str, Any],
        caller_id: str,
        action: str,
        scope: str,
        allowed: bool,
        reason: str,
        kwargs: Dict[str, Any],
    ) -> None:
        audit_cb = svc.get("policy", {}).get("_audit_cb")
        if callable(audit_cb):
            try:
                audit_cb({
                    "caller_id": caller_id,
                    "action": action,
                    "scope": scope,
                    "allowed": allowed,
                    "reason": reason,
                    "params": dict(kwargs),
                })
            except Exception:
                pass

    def call_service_as_host(self, service_name: str, action: str, **kwargs: Any) -> Dict[str, Any]:
        return self.call_service("__host__", service_name, action, **kwargs)

    def stop(self):
        for pid in list(self._registry.keys()):
            self.unload_plugin(pid)
