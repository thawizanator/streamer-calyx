"""
Automated Adversarial Security Suite for Streamer Calyx WebRTC P2P & Signaling.
Compatible with both `pytest tests/test_security_webrtc.py -v` and
`python -m unittest tests/test_security_webrtc.py -v`.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import time
import unittest
from unittest.mock import patch

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication
from aiortc import RTCPeerConnection, RTCSessionDescription

from director_security import (
    BouncerValidator,
    PasskeyGuard,
    PasskeyManager,
    compute_dtls_sas,
    extract_dtls_fingerprint,
)
from webrtc_p2p import (
    ALLOWED_DATACHANNEL_LABELS,
    MAX_DATACHANNEL_MESSAGE_BYTES,
    MAX_DATACHANNEL_MSGS_PER_SEC,
    WebRTCManager,
)

_APP = QApplication.instance() or QApplication([])


class TestWebRTCSecurity(unittest.TestCase):
    """Covers passkey brute-force, pre-approval ICE isolation, rogue DC, fuzzing/flood, and instant revocation."""

    def test_1_passkey_bruteforce_rate_limit_burn_and_ttl(self):
        # 1. Verify 11-digit XXX-XXXX-XXXX format and CSPRNG generation
        raw_pk, salt, expected_hash = PasskeyManager.generate_numeric_passkey()
        self.assertRegex(raw_pk, r"^\d{3}-\d{4}-\d{4}$")
        self.assertTrue(PasskeyManager.verify_passkey(raw_pk, salt, expected_hash))

        # 2. Per-source rate limiting (max 5 attempts/minute -> 6th returns 429)
        guard = PasskeyGuard(expected_hash, salt, max_attempts_per_minute=5, max_strikes=10, ttl_seconds=600.0)
        t0 = 1000.0
        for i in range(5):
            ok, code, _ = guard.validate_attempt("198.51.100.10", f"000-0000-000{i}", now=t0 + i)
            self.assertFalse(ok)
            self.assertEqual(code, 401)
        ok, code, reason = guard.validate_attempt("198.51.100.10", "000-0000-9999", now=t0 + 10)
        self.assertFalse(ok)
        self.assertEqual(code, 429)
        self.assertIn("rate limit", reason.lower())

        # 3. Automatic passkey burn after max_strikes across IPs
        burn_guard = PasskeyGuard(expected_hash, salt, max_attempts_per_minute=5, max_strikes=5, ttl_seconds=600.0)
        for i in range(4):
            ok, code, _ = burn_guard.validate_attempt(f"198.51.100.{i}", "111-1111-1111", now=t0)
            self.assertFalse(ok)
            self.assertEqual(code, 401)
        ok, code, _ = burn_guard.validate_attempt("198.51.100.99", "222-2222-2222", now=t0)
        self.assertFalse(ok)
        self.assertEqual(code, 403)
        self.assertTrue(burn_guard.burned)
        # Even the correct passkey must now be rejected
        ok, code, _ = burn_guard.validate_attempt("198.51.100.100", raw_pk, now=t0 + 1)
        self.assertFalse(ok)
        self.assertEqual(code, 403)

        # 4. TTL expiration
        ttl_guard = PasskeyGuard(expected_hash, salt, ttl_seconds=300.0, created_at=t0)
        ok, code, _ = ttl_guard.validate_attempt("198.51.100.1", raw_pk, now=t0 + 301.0)
        self.assertFalse(ok)
        self.assertEqual(code, 410)
        self.assertTrue(ttl_guard.burned)

        # 5. DTLS fingerprint extraction & SAS binding
        sdp_a = "v=0\r\na=fingerprint:sha-256 AA:BB:CC:DD\r\n"
        sdp_b = "v=0\r\na=fingerprint:sha-256 11:22:33:44\r\n"
        self.assertEqual(extract_dtls_fingerprint(sdp_a), "sha-256 aa:bb:cc:dd")
        self.assertEqual(compute_dtls_sas(sdp_a, sdp_b), compute_dtls_sas(sdp_b, sdp_a))
        self.assertTrue(compute_dtls_sas(sdp_a, sdp_b))

    def test_2_pre_approval_ice_isolation(self):
        async def _run():
            raw_pk, salt, expected_hash = PasskeyManager.generate_numeric_passkey()
            guard = PasskeyGuard(expected_hash, salt)
            host = WebRTCManager(
                role="host",
                channel_name="test_streamer",
                passkey=raw_pk,
                require_host_approval=True,
                passkey_guard=guard,
            )
            posted = []

            async def _fake_post(payload):
                posted.append(payload)
                return True

            pending_events = []
            host.pending_approval_received.connect(lambda cid, sas: pending_events.append((cid, sas)))

            fake_offer = {
                "type": "offer",
                "sdp": "v=0\r\no=- 1 2 IN IP4 127.0.0.1\r\na=fingerprint:sha-256 AA:BB:CC:DD\r\n",
            }
            with patch.object(host, "_post_signal", side_effect=_fake_post):
                await host._handle_client_offer("guest_1", fake_offer)

                # Before Host approval: zero SDP answer, zero ICE candidates, zero Host IPs leaked
                self.assertEqual(posted, [])
                self.assertNotIn("guest_1", host._peers)
                self.assertIn("guest_1", host._pending_offers)
                self.assertEqual(len(pending_events), 1)
                self.assertTrue(pending_events[0][1])  # SAS generated

                # Rejecting pending offer also leaks zero signaling messages
                self.assertTrue(host.reject_pending_offer("guest_1"))
                self.assertEqual(posted, [])
                self.assertNotIn("guest_1", host._pending_offers)

        asyncio.run(_run())

    def test_3_rogue_datachannel_and_opcode_escalation(self):
        async def _run():
            raw_pk, salt, expected_hash = PasskeyManager.generate_numeric_passkey()
            host = WebRTCManager(role="host", channel_name="test_streamer", passkey=raw_pk)

            # Build real loopback RTCPeerConnection pair
            guest_pc = RTCPeerConnection()
            valid_ch = guest_pc.createDataChannel("stream-director")
            rogue_ch = guest_pc.createDataChannel("admin_shell")

            valid_open = asyncio.Event()
            rogue_closed = asyncio.Event()
            rogue_open = asyncio.Event()

            @valid_ch.on("open")
            def _on_valid_open():
                valid_open.set()

            @rogue_ch.on("open")
            def _on_rogue_open():
                rogue_open.set()

            @rogue_ch.on("close")
            def _on_rogue_close():
                rogue_closed.set()

            posted_answers = []

            async def _capture_answer(payload):
                posted_answers.append(payload)
                return True

            try:
                offer = await guest_pc.createOffer()
                await guest_pc.setLocalDescription(offer)

                with patch.object(host, "_post_signal", side_effect=_capture_answer):
                    await host._accept_client_offer(
                        "guest_loop",
                        {"type": guest_pc.localDescription.type, "sdp": guest_pc.localDescription.sdp},
                    )

                self.assertEqual(len(posted_answers), 1)
                ans_sdp = posted_answers[0]["sdp"]
                await guest_pc.setRemoteDescription(RTCSessionDescription(sdp=ans_sdp["sdp"], type=ans_sdp["type"]))

                await asyncio.wait_for(valid_open.wait(), timeout=5.0)
                # Host must close the unauthorized 'admin_shell' DataChannel immediately
                await asyncio.wait_for(rogue_closed.wait(), timeout=5.0)
                self.assertEqual(rogue_ch.readyState, "closed")
                self.assertIn(host._peers["guest_loop"]["channel"].label, ALLOWED_DATACHANNEL_LABELS)

                # Opcode escalation & VIEW_ONLY enforcement via BouncerValidator
                bouncer = BouncerValidator(allowed_twitch_user="guest")
                bouncer.set_whitelists(scenes=[{"id": "sc_game", "name": "In-Game"}], audio_toggles=[{"id": "mic1", "name": "Mic"}])
                bouncer.register_peer("guest_loop", "guest")

                ok, _, _ = bouncer.validate_command("guest_loop", {"action": "EXEC_SHELL", "cmd": "whoami"})
                self.assertFalse(ok)

                bouncer.set_peer_session_mode("guest_loop", "VIEW_ONLY")
                ok, reason, _ = bouncer.validate_command("guest_loop", {"action": "SWITCH_SCENE", "target": "In-Game"})
                self.assertFalse(ok)
                self.assertIn("VIEW_ONLY", reason)

                ok, _, _ = bouncer.validate_command("guest_loop", {"action": "PING"})
                self.assertTrue(ok)
            finally:
                await host.revoke_session()
                await guest_pc.close()

        asyncio.run(_run())

    def test_4_datachannel_fuzzing_and_flood(self):
        # 1. Verify Bouncer rejects NaN/Inf/bool/malformed numeric payloads
        bouncer = BouncerValidator(allowed_twitch_user="guest", rate_limit_per_sec=20)
        bouncer.set_whitelists(scenes=[{"id": "s1", "name": "Main"}], audio_toggles=[{"id": "a1", "name": "Mic"}])
        bouncer.register_peer("p1", "guest")

        for bad_vol in (float("nan"), float("inf"), float("-inf"), True, "abc"):
            ok, _, _ = bouncer.validate_command("p1", {"action": "SET_VOLUME", "target": "Mic", "volume": bad_vol})
            self.assertFalse(ok)

        # Negative volume is strictly clamped to [0.0, 1.0]
        ok, _, san = bouncer.validate_command("p1", {"action": "SET_VOLUME", "target": "Mic", "volume": -5.0})
        self.assertTrue(ok)
        self.assertEqual(san["volume"], 0.0)

        # 2. Verify Host DataChannel handler survives truncated JSON, 1MB binary blob, non-dict JSON, and 5,000-msg burst
        async def _run():
            host = WebRTCManager(role="host", channel_name="test_streamer", passkey="123-4567-8901")
            emitted = []
            host.command_received.connect(lambda cid, payload: emitted.append((cid, payload)))

            # Attach a fake peer & capture the message callback via a real RTCPeerConnection mock
            guest_pc = RTCPeerConnection()
            ch = guest_pc.createDataChannel("stream-director")
            ch_open = asyncio.Event()

            @ch.on("open")
            def _open():
                ch_open.set()

            posted = []

            async def _cap(p):
                posted.append(p)
                return True

            try:
                offer = await guest_pc.createOffer()
                await guest_pc.setLocalDescription(offer)
                with patch.object(host, "_post_signal", side_effect=_cap):
                    await host._accept_client_offer(
                        "fuzzer",
                        {"type": guest_pc.localDescription.type, "sdp": guest_pc.localDescription.sdp},
                    )
                ans = posted[0]["sdp"]
                await guest_pc.setRemoteDescription(RTCSessionDescription(sdp=ans["sdp"], type=ans["type"]))
                await asyncio.wait_for(ch_open.wait(), timeout=5.0)
                host._peers["fuzzer"]["auth"] = True

                # Deliver malformed JSON, non-dict JSON, >64KB text, 1MB binary blob, and 5,000-msg burst
                # directly to Host DataChannel's message handler (avoids aiortc loopback SCTP buffer stall on 1MB blobs)
                host_ch = host._peers["fuzzer"]["channel"]
                host_ch.emit("message", "{truncated json")
                host_ch.emit("message", "[1, 2, 3]")
                host_ch.emit("message", "x" * (MAX_DATACHANNEL_MESSAGE_BYTES + 1024))
                host_ch.emit("message", b"\x00" * (1024 * 1024))
                ping_msg = json.dumps({"action": "REQUEST_STATE"})
                for _ in range(5000):
                    host_ch.emit("message", ping_msg)

                # Host must still be alive and strictly rate-limited
                self.assertLessEqual(len(emitted), MAX_DATACHANNEL_MSGS_PER_SEC)
            finally:
                await host.revoke_session()
                await guest_pc.close()

        asyncio.run(_run())

    def test_5_instant_revocation(self):
        async def _run():
            raw_pk, salt, expected_hash = PasskeyManager.generate_numeric_passkey()
            guard = PasskeyGuard(expected_hash, salt)
            host = WebRTCManager(role="host", channel_name="test_streamer", passkey=raw_pk, passkey_guard=guard)
            emitted = []
            host.command_received.connect(lambda cid, p: emitted.append((cid, p)))

            guest_pc = RTCPeerConnection()
            ch = guest_pc.createDataChannel("stream-director")
            ch_open = asyncio.Event()

            @ch.on("open")
            def _open():
                ch_open.set()

            posted = []

            async def _cap(p):
                posted.append(p)
                return True

            try:
                offer = await guest_pc.createOffer()
                await guest_pc.setLocalDescription(offer)
                with patch.object(host, "_post_signal", side_effect=_cap):
                    await host._accept_client_offer(
                        "guest_rev",
                        {"type": guest_pc.localDescription.type, "sdp": guest_pc.localDescription.sdp},
                    )
                ans = posted[0]["sdp"]
                await guest_pc.setRemoteDescription(RTCSessionDescription(sdp=ans["sdp"], type=ans["type"]))
                await asyncio.wait_for(ch_open.wait(), timeout=5.0)
                host._peers["guest_rev"]["auth"] = True
                host_pc = host._peers["guest_rev"]["pc"]

                t_start = time.perf_counter()
                await host.revoke_session()
                elapsed_ms = (time.perf_counter() - t_start) * 1000.0

                self.assertEqual(host_pc.connectionState, "closed")
                self.assertEqual(host.passkey, "")
                self.assertTrue(guard.burned)
                self.assertNotIn("guest_rev", host._peers)
                # Post-revocation messages must be rejected immediately
                before = len(emitted)
                host._handle_incoming_host_message("guest_rev", ch, {"action": "SWITCH_SCENE", "target": "Main"})
                self.assertEqual(len(emitted), before)
                self.assertLess(elapsed_ms, 1000.0)
            finally:
                await guest_pc.close()

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
