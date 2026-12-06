"""
Personal Discord 'Going Live' Webhook Service (v4.0.0-beta.2)

Strictly isolated from the private Calyx Support Bot (ADR-005).
Posts ONLY to a user-provided Discord Server Webhook URL owned by the user
for their own #going-live channel. Never auto-posts without explicit opt-in.
"""
from __future__ import annotations

import datetime
import json
import re
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from debug_logger import log_debug
from platform_gateway import _deobfuscate_secret, _obfuscate_secret

DISCORD_WEBHOOK_RE = re.compile(
    r"^https://(ptb\.|canary\.)?discord(app)?\.com/api/webhooks/\d+/[\w-]+/?$"
)

DEFAULT_GO_LIVE_TEMPLATE = (
    "🔴 **{channel}** is NOW LIVE playing **{category}**!\n"
    "**{title}**\n"
    "Watch live: {url}"
)

PLATFORM_EMBED_COLORS = {
    "twitch": 0x9146FF,
    "youtube": 0xEF4444,
    "kick": 0x53FC18,
}

DUPLICATE_COOLDOWN_SECONDS = 300.0


def validate_discord_webhook_url(url: str) -> bool:
    """Returns True if `url` matches a valid Discord Webhook endpoint."""
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    return bool(DISCORD_WEBHOOK_RE.match(cleaned))


def obfuscate_webhook_url(url: str) -> str:
    return _obfuscate_secret((url or "").strip())


def deobfuscate_webhook_url(obf: str) -> str:
    return _deobfuscate_secret((obf or "").strip())


def _format_ping_prefix(ping_target: str) -> str:
    target = (ping_target or "").strip()
    if not target or target.lower() in ("none", "(none)"):
        return ""
    return target


def build_going_live_payload(
    *,
    channel: str = "",
    title: str = "",
    category: str = "",
    url: str = "",
    platforms: str = "Twitch",
    primary_platform: str = "twitch",
    ping_target: str = "",
    message_template: str = DEFAULT_GO_LIVE_TEMPLATE,
    custom_message: str = "",
) -> Dict[str, Any]:
    """Builds a Discord webhook JSON payload with optional ping + rich embed."""
    safe_channel = (channel or "").strip() or "Streamer"
    safe_title = (title or "").strip() or "Live Stream"
    safe_category = (category or "").strip() or "Just Chatting"
    safe_url = (url or "").strip()
    safe_platforms = (platforms or "").strip() or "Live"

    tpl = (message_template or "").strip() or DEFAULT_GO_LIVE_TEMPLATE
    if custom_message:
        rendered = custom_message.strip()
    else:
        try:
            rendered = tpl.format(
                channel=safe_channel,
                title=safe_title,
                category=safe_category,
                url=safe_url or "(no stream URL configured)",
                platforms=safe_platforms,
            )
        except Exception:
            rendered = f"🔴 **{safe_channel}** is NOW LIVE! {safe_title} {safe_url}".strip()

    color = PLATFORM_EMBED_COLORS.get((primary_platform or "twitch").lower(), 0x9146FF)
    embed: Dict[str, Any] = {
        "title": f"🔴 {safe_channel} is LIVE!" if not custom_message else f"📢 {safe_channel}",
        "description": rendered,
        "color": color,
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "footer": {"text": "Streamer Calyx • Mission Control"},
    }
    if safe_url.startswith(("http://", "https://")):
        embed["url"] = safe_url
    if safe_category and not custom_message:
        embed["fields"] = [
            {"name": "Category / Game", "value": safe_category, "inline": True},
            {"name": "Platform", "value": safe_platforms, "inline": True},
        ]

    payload: Dict[str, Any] = {
        "username": "Streamer Calyx",
        "embeds": [embed],
    }
    ping = _format_ping_prefix(ping_target)
    if ping:
        payload["content"] = ping
    return payload


def post_discord_webhook_sync(
    webhook_url: str,
    payload: Dict[str, Any],
    timeout: float = 10.0,
) -> tuple[bool, str]:
    """Executes the HTTPS POST to the user's Discord webhook URL."""
    url = (webhook_url or "").strip()
    if not validate_discord_webhook_url(url):
        return False, "Invalid Discord webhook URL (must start with https://discord.com/api/webhooks/...)."

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": "StreamerCalyx/4.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 204)
            if 200 <= status < 300:
                return True, "Delivered to Discord."
            return False, f"Discord returned HTTP {status}."
    except urllib.error.HTTPError as e:
        if e.code == 429:
            retry_after = e.headers.get("Retry-After", "a few") if e.headers else "a few"
            return False, f"Rate-limited by Discord (HTTP 429). Retry after {retry_after}s."
        return False, f"HTTP {e.code}: {e.reason}"
    except Exception as e:
        return False, f"Request failed: {e}"


class DiscordWebhookWorker(QThread):
    """Non-blocking worker thread for dispatching Discord webhook embeds."""

    finished_post = pyqtSignal(bool, str)

    def __init__(self, webhook_url: str, payload: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.webhook_url = webhook_url
        self.payload = payload

    def run(self):
        ok, msg = post_discord_webhook_sync(self.webhook_url, self.payload, timeout=10.0)
        if ok:
            log_debug("DISCORD_HOOK", f"Webhook delivered: {msg}")
        else:
            log_debug("DISCORD_HOOK_ERR", f"Webhook delivery failed: {msg}")
        self.finished_post.emit(ok, msg)


class DiscordGoingLiveService(QObject):
    """Manages user-owned Discord Going-Live webhook state and 300s duplicate guard."""

    post_completed = pyqtSignal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._last_live_post_ts: float = 0.0
        self._active_workers: list[DiscordWebhookWorker] = []

    def can_auto_post(self, now: Optional[float] = None) -> tuple[bool, float]:
        cur = time.time() if now is None else now
        elapsed = cur - self._last_live_post_ts
        if self._last_live_post_ts > 0 and elapsed < DUPLICATE_COOLDOWN_SECONDS:
            return False, max(0.0, DUPLICATE_COOLDOWN_SECONDS - elapsed)
        return True, 0.0

    def dispatch_async(
        self,
        webhook_url: str,
        payload: Dict[str, Any],
        *,
        force: bool = False,
        now: Optional[float] = None,
    ) -> tuple[bool, str]:
        if not validate_discord_webhook_url(webhook_url):
            msg = "Invalid or missing Discord webhook URL."
            self.post_completed.emit(False, msg)
            return False, msg

        cur = time.time() if now is None else now
        if not force:
            allowed, remaining = self.can_auto_post(now=cur)
            if not allowed:
                msg = f"Duplicate Go-Live post skipped (cooldown {int(remaining)}s remaining)."
                log_debug("DISCORD_HOOK", msg)
                self.post_completed.emit(False, msg)
                return False, msg
            self._last_live_post_ts = cur

        worker = DiscordWebhookWorker(webhook_url, payload, parent=self)

        def _on_done(ok: bool, res_msg: str):
            try:
                self._active_workers.remove(worker)
            except ValueError:
                pass
            self.post_completed.emit(ok, res_msg)

        worker.finished_post.connect(_on_done)
        self._active_workers.append(worker)
        worker.start()
        return True, "Sending to Discord..."
