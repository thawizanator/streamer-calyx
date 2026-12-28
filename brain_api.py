"""
Loopback-only (127.0.0.1) REST API server for Streamer Calyx Agent Brain.
Protected by a session bearer token (X-Calyx-Brain-Token or Authorization: Bearer <token>).
"""
from __future__ import annotations

import hmac
import json
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, unquote, urlparse

from brain_telemetry import BrainTelemetry


class BrainAPIServer:
    """Daemonized local-only HTTP server exposing /api/brain/* endpoints."""

    def __init__(
        self,
        brain: BrainTelemetry,
        host: str = "127.0.0.1",
        port: int = 17899,
        auth_token: Optional[str] = None,
    ):
        self.brain = brain
        self.host = host
        self.requested_port = int(port)
        self.port = self.requested_port
        self.auth_token = auth_token or secrets.token_urlsafe(24)
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> int:
        if self._server is not None:
            return self.port

        brain_ref = self.brain
        token_ref = self.auth_token

        class _BrainHandler(BaseHTTPRequestHandler):
            def log_message(self, _format: str, *_args: Any) -> None:
                return  # Keep stdout clean

            def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _is_authorized(self) -> bool:
                hdr_tok = (self.headers.get("X-Calyx-Brain-Token") or "").strip()
                auth_hdr = (self.headers.get("Authorization") or "").strip()
                if auth_hdr.lower().startswith("bearer "):
                    hdr_tok = auth_hdr[7:].strip()
                return bool(hdr_tok) and hmac.compare_digest(hdr_tok, token_ref)

            def _read_json_body(self) -> Dict[str, Any]:
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    return {}
                if length <= 0 or length > 65536:
                    return {}
                try:
                    raw = self.rfile.read(length).decode("utf-8")
                    obj = json.loads(raw)
                    return obj if isinstance(obj, dict) else {}
                except Exception:
                    return {}

            def do_GET(self) -> None:
                if not self._is_authorized():
                    self._send_json(401, {"ok": False, "error": "Unauthorized"})
                    return
                parsed = urlparse(self.path)
                if parsed.path == "/api/brain/overview":
                    qs = parse_qs(parsed.query)
                    tf = (qs.get("trigger") or [""])[0]
                    ov = brain_ref.get_overview(event_limit=50, trigger_filter=tf or None)
                    self._send_json(200, {"ok": True, **ov})
                    return
                self._send_json(404, {"ok": False, "error": "Not found"})

            def do_POST(self) -> None:
                if not self._is_authorized():
                    self._send_json(401, {"ok": False, "error": "Unauthorized"})
                    return
                parsed = urlparse(self.path)
                path = parsed.path

                if path == "/api/brain/learn":
                    data = self._read_json_body()
                    events = brain_ref.process_feedback_diff(
                        item_id=str(data.get("item_id") or ""),
                        feedback_type=str(data.get("feedback_type") or "USER_CORRECTION"),
                        before_data=data.get("before") if isinstance(data.get("before"), dict) else None,
                        after_data=data.get("after") if isinstance(data.get("after"), dict) else None,
                        reason=str(data.get("reason") or ""),
                        category=str(data.get("category") or "Auto-Clip"),
                    )
                    self._send_json(200, {"ok": True, "events": events})
                    return

                if path.startswith("/api/brain/rules/") and path.endswith("/pin"):
                    rule_key = unquote(path[len("/api/brain/rules/") : -len("/pin")]).strip("/")
                    updated = brain_ref.toggle_pin(rule_key)
                    if updated is None:
                        self._send_json(404, {"ok": False, "error": f"Rule '{rule_key}' not found"})
                        return
                    self._send_json(200, {"ok": True, "rule": updated})
                    return

                if path.startswith("/api/brain/rules/") and path.endswith("/reset"):
                    rule_key = unquote(path[len("/api/brain/rules/") : -len("/reset")]).strip("/")
                    updated = brain_ref.reset_rule(rule_key)
                    if updated is None:
                        self._send_json(404, {"ok": False, "error": f"Rule '{rule_key}' not found"})
                        return
                    self._send_json(200, {"ok": True, "rule": updated})
                    return

                self._send_json(404, {"ok": False, "error": "Not found"})

        try:
            self._server = ThreadingHTTPServer((self.host, self.requested_port), _BrainHandler)
        except OSError:
            self._server = ThreadingHTTPServer((self.host, 0), _BrainHandler)
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True, name="BrainAPIServer")
        self._thread.start()
        return self.port

    def stop(self) -> None:
        srv = self._server
        self._server = None
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except Exception:
                pass
        self._thread = None
