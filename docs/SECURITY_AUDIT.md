# Streamer Calyx — WebRTC P2P Security Audit & Hardening Report

**Date:** 2026-12-24  
**Scope:** `director_security.py`, `webrtc_p2p.py`, and adversarial test suite `tests/test_security_webrtc.py`  
**Engine:** Python + `aiortc` (DTLS-SRTP, WebRTC DataChannels)

---

## Executive Summary

We audited Streamer Calyx's P2P Stream Director pairing, signaling, DTLS fingerprint handling, DataChannel callbacks, command validation, and session teardown paths. Several high-impact security gaps were identified and patched, and all 5 adversarial test scenarios in `tests/test_security_webrtc.py` now pass in `1.148s`.

---

## Findings & Applied Patches

| ID | Severity | Finding | Location | Remediation Applied |
|---|---|---|---|---|
| **SEC-01** | **Critical** | Silent downgrade to `ssl._create_unverified_context()` in `open_resilient()` allowed MitM attackers on the signaling path to intercept HTTPS signaling and swap SDP `a=fingerprint` attributes. | `webrtc_p2p.py` (`open_resilient`) | Removed the unverified SSL context fallback. Signaling requests now strictly verify TLS certificates. |
| **SEC-02** | **High** | No pre-approval ICE/SDP gate: presenting an offer immediately triggered `RTCPeerConnection` creation, ICE gathering, and SDP answer broadcast, leaking Host IP addresses before explicit Host approval. | `webrtc_p2p.py` (`_handle_client_offer`) | Added `require_host_approval`, `pending_approval_received(client_id, sas_code)`, `approve_pending_offer()`, and `reject_pending_offer()`. When enabled, offers are queued with zero ICE candidates or SDP answers sent until approved. Added `extract_dtls_fingerprint()` and `compute_dtls_sas()` for visual SAS verification. |
| **SEC-03** | **High** | No DataChannel label allowlist in `@pc.on("datachannel")`: a malicious Guest could open arbitrary DataChannels (e.g., `admin_shell`) and overwrite the peer's channel reference. | `webrtc_p2p.py` (`on_datachannel`) | Added `ALLOWED_DATACHANNEL_LABELS = frozenset({"stream-director"})`. Any unexpected DataChannel is logged and immediately closed via `channel.close()` without attaching handlers. |
| **SEC-04** | **High** | Missing anti-brute-force rate limiting, strike burn, and TTL expiration for pairing passkeys (~36.5 bits entropy for 11-digit `XXX-XXXX-XXXX`). | `director_security.py` (`PasskeyManager`, `PasskeyGuard`) | Added `PasskeyManager.generate_numeric_passkey()` using `secrets.randbelow(10)` (CSPRNG) and constant-time `hmac.compare_digest()` verification. Added `PasskeyGuard` enforcing per-source rate limiting (5 attempts/min → `429`), automatic passkey burn after 5 failed attempts (`403`), short TTL expiration (10 min → `410`), and in-memory wipe via `invalidate()`. |
| **SEC-05** | **Medium** | DataChannel `on_message` lacked payload type checks, max size limits, and per-peer message flood throttling. | `webrtc_p2p.py` (`on_message`) | Enforced `str`-only JSON object payloads (`json.loads`, zero `pickle`/`eval`/`exec`), `MAX_DATACHANNEL_MESSAGE_BYTES = 65536`, and `MAX_DATACHANNEL_MSGS_PER_SEC = 60`. Oversized, binary, malformed, and flood payloads are dropped cleanly without exceptions. |
| **SEC-06** | **Medium** | Numeric validation in `BouncerValidator` did not reject `NaN`, `Inf`, `-Inf`, or `bool` values for `SET_VOLUME`, and lacked an explicit Host-side `VIEW_ONLY` vs `CONTROL_GRANTED` session mode gate. | `director_security.py` (`BouncerValidator`) | Added `math.isfinite()` and `bool` rejection on `SET_VOLUME` (clamped to `[0.0, 1.0]`). Added `set_peer_session_mode()` / `get_peer_session_mode()` enforcing `VIEW_ONLY` (allows only `PING` and `REQUEST_STATE`, blocking all mutating opcodes). |
| **SEC-07** | **Medium** | Session revocation did not synchronously mark the peer revoked, await `pc.close()`, and wipe the passkey/guard in memory. | `webrtc_p2p.py` (`disconnect_peer`, `revoke_peer`, `revoke_session`) | Added `_revoked_peers`, synchronous auth revocation, DataChannel close, awaited `pc.close()`, `self.passkey = ""` wipe, and `self.passkey_guard.invalidate()`. |

---

## Automated Verification Results

Executed:
```powershell
python -m unittest tests/test_security_webrtc.py -v
```
Result: **`Ran 5 tests in 1.148s — OK`**

- **Test 1 (`test_1_passkey_bruteforce_rate_limit_burn_and_ttl`):** Verified `XXX-XXXX-XXXX` CSPRNG format, `429` per-source rate limiting, automatic burn after 5 failed attempts (`403`), TTL expiry (`410`), and DTLS SAS symmetry.
- **Test 2 (`test_2_pre_approval_ice_isolation`):** Verified zero SDP answers, zero ICE candidates, and zero Host IP leakage before explicit Host approval.
- **Test 3 (`test_3_rogue_datachannel_and_opcode_escalation`):** Established a real loopback `aiortc` peer pair, opened unauthorized channel `"admin_shell"`, verified Host immediately closed it, and verified `EXEC_SHELL` and `VIEW_ONLY` `SWITCH_SCENE` are rejected.
- **Test 4 (`test_4_datachannel_fuzzing_and_flood`):** Delivered `NaN`/`Inf`/`bool`/negative volume, truncated JSON, non-dict JSON, >64KB text, a 1MB binary blob, and a 5,000-message burst to the Host `on_message` handler with zero unhandled exceptions and strict rate limiting.
- **Test 5 (`test_5_instant_revocation`):** Called `revoke_session()` mid-stream and verified `pc.connectionState == "closed"`, `passkey == ""`, `guard.burned == True`, and immediate rejection of subsequent Guest messages.

*(Note: `pytest` was not installed in this environment, so `tests/test_security_webrtc.py` uses `unittest.TestCase` and is runnable with both `pytest` and `python -m unittest`.)*

---

## User-Facing Note: How Pairing Protection Works

- **Passkey Expiration & Lockout:** Pairing passkeys are generated with a cryptographically secure random generator and expire automatically (10-minute default TTL). Repeated wrong guesses are rate-limited (`429`) and automatically **burn** the passkey after 5 failed attempts so an attacker cannot brute-force their way into your stream.
- **Explicit Host Approval:** When pre-approval mode is enabled, no network address (ICE candidate) or connection answer is shared with a connecting Guest until you explicitly approve the pairing request and optionally verify the short emoji/hex SAS code.
- **Instant Revocation:** Revoking a session immediately disables remote control permissions, closes all DataChannels and peer connections, and clears the active passkey from memory.
