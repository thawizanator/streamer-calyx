import hmac
import hashlib
import math
import re
import secrets
import time
from typing import Optional, Tuple, List, Dict, Any
from debug_logger import log_debug

MAX_PAYLOAD_BYTES = 65536
_SAS_EMOJIS = (
    "🔒", "🛡️", "🔑", "🚀", "🎧", "🎮", "🎬", "⚡",
    "🌟", "🎯", "🔥", "🧩", "🛰️", "🎙️", "📡", "🟢",
)


def extract_dtls_fingerprint(sdp: str) -> str:
    """Extracts the normalized DTLS a=fingerprint attribute from an SDP string."""
    if not isinstance(sdp, str):
        return ""
    m = re.search(r"(?im)^a=fingerprint:\s*([^\r\n]+)", sdp)
    return m.group(1).strip().lower() if m else ""


def compute_dtls_sas(sdp_a: str, sdp_b: str) -> str:
    """Computes a short 4-emoji + 4-hex verification SAS derived from both peers' DTLS fingerprints."""
    fp_a = extract_dtls_fingerprint(sdp_a)
    fp_b = extract_dtls_fingerprint(sdp_b)
    if not fp_a and not fp_b:
        return ""
    ordered = "|".join(sorted([fp_a, fp_b])).encode("utf-8")
    digest = hashlib.sha256(ordered).digest()
    emojis = "".join(_SAS_EMOJIS[digest[i] % len(_SAS_EMOJIS)] for i in range(4))
    return f"{emojis} ({digest[4:6].hex().upper()})"

class PasskeyManager:
    """
    Generates, hashes, and validates cryptographically secure pairing passkeys
    for remote Stream Director access.
    """
    @staticmethod
    def generate_passkey() -> Tuple[str, str, str]:
        """
        Generates a human-friendly, cryptographically random passkey and salt.
        Returns: (raw_passkey, salt, sha256_hash)
        Example raw_passkey: 'DIR-8824-XK9P'
        """
        alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"  # Excludes ambiguous characters (0, O, 1, I)
        part1 = "".join(secrets.choice(alphabet) for _ in range(4))
        part2 = "".join(secrets.choice(alphabet) for _ in range(4))
        raw_passkey = f"DIR-{part1}-{part2}"

        salt = secrets.token_hex(16)
        hash_val = PasskeyManager.hash_passkey(raw_passkey, salt)
        return raw_passkey, salt, hash_val

    @staticmethod
    def hash_passkey(raw_passkey: str, salt: str) -> str:
        """Computes salted SHA-256 hash of a passkey, normalized for spaces and hyphens."""
        clean_key = raw_passkey.strip().upper().replace(" ", "").replace("-", "")
        data = f"{salt}:{clean_key}".encode("utf-8")
        return hashlib.sha256(data).hexdigest()

    @staticmethod
    def generate_numeric_passkey() -> Tuple[str, str, str]:
        """
        Generates an 11-digit formatted pairing passkey (XXX-XXXX-XXXX) strictly
        using Python's CSPRNG (`secrets.randbelow`), never `random`.
        Returns: (raw_passkey, salt, sha256_hash)
        """
        p1 = "".join(str(secrets.randbelow(10)) for _ in range(3))
        p2 = "".join(str(secrets.randbelow(10)) for _ in range(4))
        p3 = "".join(str(secrets.randbelow(10)) for _ in range(4))
        raw_passkey = f"{p1}-{p2}-{p3}"
        salt = secrets.token_hex(16)
        hash_val = PasskeyManager.hash_passkey(raw_passkey, salt)
        return raw_passkey, salt, hash_val

    @staticmethod
    def verify_passkey(provided_key: str, salt: str, expected_hash: str) -> bool:
        """Constant-time verification of a provided passkey against stored hash."""
        if not provided_key or not salt or not expected_hash:
            return False
        computed = PasskeyManager.hash_passkey(provided_key, salt)
        return hmac.compare_digest(computed, expected_hash)


class PasskeyGuard:
    """
    Anti-brute-force, lockout, and TTL guard for pairing passkeys.
    Enforces per-source rate limiting, automatic passkey burn after N failed
    attempts, short TTL expiration, and constant-time comparison.
    """

    def __init__(
        self,
        expected_hash: str,
        salt: str,
        max_attempts_per_minute: int = 5,
        max_strikes: int = 5,
        ttl_seconds: float = 600.0,
        created_at: Optional[float] = None,
    ):
        self._expected_hash = expected_hash
        self._salt = salt
        self.max_attempts_per_minute = max(1, int(max_attempts_per_minute))
        self.max_strikes = max(1, int(max_strikes))
        self.ttl_seconds = float(ttl_seconds)
        self.created_at = float(time.time() if created_at is None else created_at)
        self.burned = False
        self.failed_attempts = 0
        self._attempts_by_source: Dict[str, List[float]] = {}

    def is_expired(self, now: Optional[float] = None) -> bool:
        t = time.time() if now is None else float(now)
        return (t - self.created_at) >= self.ttl_seconds

    def invalidate(self) -> None:
        """Immediately burns the passkey and wipes salt/hash from memory."""
        self.burned = True
        self._expected_hash = ""
        self._salt = ""

    def validate_attempt(
        self,
        source_id: str,
        provided_key: str,
        now: Optional[float] = None,
    ) -> Tuple[bool, int, str]:
        """
        Validates a passkey pairing attempt with rate-limiting, strike burn, and TTL.
        Returns: (ok, http_like_status_code, reason)
        """
        t = time.time() if now is None else float(now)
        src = str(source_id or "unknown").strip()

        if self.burned or not self._expected_hash or not self._salt:
            return False, 403, "Passkey has been invalidated or burned"

        if self.is_expired(t):
            self.invalidate()
            return False, 410, "Passkey has expired"

        # Per-IP / per-source sliding-window rate limit (attempts per 60s)
        recent = [ts for ts in self._attempts_by_source.get(src, []) if t - ts < 60.0]
        if len(recent) >= self.max_attempts_per_minute:
            self._attempts_by_source[src] = recent
            return False, 429, "Rate limit exceeded (max attempts per minute)"
        recent.append(t)
        self._attempts_by_source[src] = recent

        if PasskeyManager.verify_passkey(provided_key, self._salt, self._expected_hash):
            return True, 200, "Passkey valid"

        self.failed_attempts += 1
        if self.failed_attempts >= self.max_strikes:
            self.invalidate()
            log_debug("BOUNCER", f"Passkey burned after {self.failed_attempts} failed attempts")
            return False, 403, "Passkey invalidated after too many failed attempts"

        return False, 401, "Invalid passkey"


class BouncerValidator:
    """
    The Bouncer: strictly validates and scopes all incoming remote director commands.
    Ensures remote users can ONLY interact with pre-approved scenes and audio channels,
    and blocks unauthorized or malformed requests.
    Supports granular Windows-style per-user permission profiles.
    """
    def __init__(self, allowed_twitch_user: str = "", rate_limit_per_sec: int = 35, user_permissions: Optional[Dict[str, dict]] = None):
        self.allowed_twitch_user = allowed_twitch_user.lower().strip()
        self.rate_limit_per_sec = rate_limit_per_sec
        self._peer_request_times: Dict[str, List[float]] = {}
        self.active_scenes_whitelist: List[str] = []
        self.active_audio_whitelist: List[str] = []
        self.user_permissions: Dict[str, dict] = user_permissions or {}
        self._peer_usernames: Dict[str, str] = {}
        self._peer_session_modes: Dict[str, str] = {}

    def set_peer_session_mode(self, peer_id: str, mode: str) -> None:
        """Sets per-peer session permission mode ('VIEW_ONLY' or 'CONTROL_GRANTED')."""
        norm = str(mode or "CONTROL_GRANTED").strip().upper()
        self._peer_session_modes[peer_id] = "VIEW_ONLY" if norm == "VIEW_ONLY" else "CONTROL_GRANTED"

    def get_peer_session_mode(self, peer_id: str) -> str:
        return self._peer_session_modes.get(peer_id, "CONTROL_GRANTED")

    def _lookup_user_perm(self, username: str) -> dict:
        """Case-insensitive and '@'-stripped lookup for a user's permissions dict."""
        clean = (username or "").lower().strip().lstrip("@")
        if not clean:
            return {}
        for k, v in self.user_permissions.items():
            if k.lower().strip().lstrip("@") == clean:
                return v
        return {}

    def register_peer(self, peer_id: str, twitch_username: str):
        """Associates a connected peer with their verified Twitch username."""
        clean_user = (twitch_username or "").lower().strip().lstrip("@")
        self._peer_usernames[peer_id] = clean_user

    def unregister_peer(self, peer_id: str):
        """Removes a peer association upon disconnect."""
        self._peer_usernames.pop(peer_id, None)
        self._peer_session_modes.pop(peer_id, None)

    def set_user_permissions(self, permissions_dict: Dict[str, dict]):
        """Updates the dictionary of user-specific granular permissions."""
        self.user_permissions = permissions_dict or {}

    def get_user_permissions(self, twitch_username: str) -> Optional[dict]:
        clean_user = (twitch_username or "").lower().strip().lstrip("@")
        perm = self._lookup_user_perm(clean_user)
        return perm if perm else None

    def set_whitelists(self, scenes: List[dict], audio_toggles: List[dict], faders: Optional[List[dict]] = None, fader_pool: Optional[List[Any]] = None):
        """Updates the list of approved scene names, UUIDs, and audio names."""
        self._current_scenes = scenes or []
        self._current_audio = audio_toggles or []
        self._current_faders = faders or []
        self._current_fader_pool = fader_pool or []

        self.active_scenes_whitelist = []
        for s in scenes:
            name = s.get("name", "").strip().lower()
            if name and name not in self.active_scenes_whitelist:
                self.active_scenes_whitelist.append(name)
            sid = str(s.get("id", "")).strip().lower()
            if sid and sid not in self.active_scenes_whitelist:
                self.active_scenes_whitelist.append(sid)

        audio_names = []
        for a in audio_toggles:
            name = a.get("name", "").strip().lower()
            if name and name not in audio_names:
                audio_names.append(name)
            aid = str(a.get("id", "")).strip().lower()
            if aid and aid not in audio_names:
                audio_names.append(aid)

        if faders:
            for f in faders:
                fn = f.get("name", "").strip().lower()
                if fn and fn not in audio_names:
                    audio_names.append(fn)
                fid = str(f.get("id", "")).strip().lower()
                if fid and fid not in audio_names:
                    audio_names.append(fid)

        if fader_pool:
            for fp in fader_pool:
                pn = (fp.get("name") if isinstance(fp, dict) else str(fp)).strip().lower()
                if pn and pn not in audio_names:
                    audio_names.append(pn)

        self.active_audio_whitelist = audio_names

    def verify_identity(self, twitch_username: str, twitch_user_id: Optional[str] = None) -> Tuple[bool, str]:
        """
        Checks if the connecting remote user's Twitch identity is authorized.
        If user_permissions is defined with specific users, checks if the user is in the list.
        Otherwise falls back to allowed_twitch_user.
        """
        clean_user = (twitch_username or "").lower().strip().lstrip("@")
        if self.user_permissions:
            if self._lookup_user_perm(clean_user):
                return True, f"Twitch co-host verified: @{clean_user}"
            expected = self.allowed_twitch_user.lower().strip().lstrip("@")
            if expected and expected != "*" and clean_user == expected:
                return True, f"Twitch co-host verified: @{clean_user}"
            return False, f"Twitch user @{clean_user} is not in the authorized co-host list"

        if not self.allowed_twitch_user or self.allowed_twitch_user == "*":
            return True, f"Open access with valid passkey (User: @{clean_user or 'anonymous'})"

        expected = self.allowed_twitch_user.lower().strip().lstrip("@")
        if clean_user == expected:
            return True, f"Twitch identity verified: @{clean_user}"
        return False, f"Twitch user @{clean_user} is not authorized (Expected: @{expected})"

    def _check_rate_limit(self, peer_id: str) -> bool:
        """Enforces sliding-window rate limit per peer."""
        now = time.time()
        timestamps = self._peer_request_times.get(peer_id, [])
        # Keep only timestamps in the last second
        timestamps = [t for t in timestamps if now - t < 1.0]
        if len(timestamps) >= self.rate_limit_per_sec:
            return False
        timestamps.append(now)
        self._peer_request_times[peer_id] = timestamps
        return True

    def validate_command(self, peer_id: str, payload: dict) -> Tuple[bool, str, Optional[dict]]:
        """
        Strictly sanitizes and validates an incoming command against allowed schema,
        global whitelists, and per-user granular permissions.
        Returns: (is_valid, reason, sanitized_command)
        """
        if not isinstance(payload, dict):
            return False, "Payload must be a JSON object", None

        if not self._check_rate_limit(peer_id):
            log_debug("BOUNCER", f"Rate limit exceeded for peer: {peer_id}")
            return False, "Rate limit exceeded. Please slow down.", None

        action = payload.get("action", "")
        if not isinstance(action, str):
            return False, "Action must be a string", None

        action = action.upper().strip()
        allowed_actions = {
            "SWITCH_SCENE", "TOGGLE_MUTE", "SET_VOLUME", "REQUEST_STATE",
            "PING", "SET_VISIBILITY", "PLAY_SOUND", "STOP_ALL", "TOGGLE_RECORDING",
            "PEER_CHAT"
        }
        if action not in allowed_actions:
            log_debug("BOUNCER", f"Unauthorized action rejected: '{action}' from {peer_id}")
            return False, f"Action '{action}' is not allowed", None

        # REQUEST_STATE, PING, and STOP_ALL require no target
        if action in {"REQUEST_STATE", "PING", "STOP_ALL"}:
            if action == "STOP_ALL" and self.get_peer_session_mode(peer_id) == "VIEW_ONLY":
                return False, "Permission denied: session is VIEW_ONLY", None
            return True, "Valid", {"action": action}

        # Host-side session permission gate (VIEW_ONLY blocks all mutating opcodes)
        if self.get_peer_session_mode(peer_id) == "VIEW_ONLY":
            log_debug("BOUNCER", f"Blocked opcode '{action}' from VIEW_ONLY peer {peer_id}")
            return False, f"Permission denied: session is VIEW_ONLY ({action} blocked)", None

        if action == "PEER_CHAT":
            packet = str(payload.get("packet", ""))[:4096]
            username = self._peer_usernames.get(peer_id, "")
            sender = str(payload.get("sender") or username or peer_id)[:64]
            if not packet:
                return False, "Empty peer chat packet", None
            return True, "Valid", {"action": action, "packet": packet, "sender": sender}

        # TOGGLE_RECORDING requires explicit allow_recording_control or full_control
        if action == "TOGGLE_RECORDING":
            username = self._peer_usernames.get(peer_id, "")
            user_perm = self._lookup_user_perm(username) if username else {}
            full_control = user_perm.get("full_control", False) if user_perm else (not self.user_permissions)
            if not full_control:
                if not user_perm or not user_perm.get("allow_recording_control", False):
                    log_debug("BOUNCER", f"Permission denied: @{username} is not permitted to control recording")
                    return False, f"Permission denied: user @{username} does not have recording control permissions", None
            return True, "Valid", {"action": action, "user": username or peer_id}

        # PLAY_SOUND requires clip_id or target
        if action == "PLAY_SOUND":
            clip_id = payload.get("clip_id") or payload.get("target") or ""
            if not isinstance(clip_id, str) or not clip_id.strip():
                return False, "Sound clip ID is required", None
            clean_clip_id = clip_id.strip()

            username = self._peer_usernames.get(peer_id, "")
            user_perm = self._lookup_user_perm(username) if username else {}
            full_control = user_perm.get("full_control", False) if user_perm else (not self.user_permissions)

            if not full_control and user_perm:
                if not user_perm.get("allow_soundboard", True):
                    log_debug("BOUNCER", f"Permission denied: @{username} is not permitted to trigger soundboard clips")
                    return False, f"Permission denied: user @{username} does not have soundboard trigger permissions", None

            return True, "Valid", {"action": action, "clip_id": clean_clip_id, "user": username or peer_id}

        target = payload.get("target", "")
        if not isinstance(target, str) or not target.strip():
            return False, "Target name is required", None
        clean_target = target.strip()
        lower_target = clean_target.lower()

        # Check granular per-user permissions
        username = self._peer_usernames.get(peer_id, "")
        user_perm = self._lookup_user_perm(username) if username else {}
        full_control = user_perm.get("full_control", False) if user_perm else (not self.user_permissions)

        # 1. Validate SWITCH_SCENE
        if action == "SWITCH_SCENE":
            if lower_target not in self.active_scenes_whitelist:
                log_debug("BOUNCER", f"Rejected scene switch to non-whitelisted scene: '{clean_target}'")
                return False, f"Scene '{clean_target}' is not in the approved scenes list", None

            if not full_control:
                allowed_scenes = [s.lower() for s in user_perm.get("allowed_scenes", [])]
                allowed_all = set(allowed_scenes)
                for s in getattr(self, "_current_scenes", []):
                    s_name = s.get("name", "").strip().lower()
                    s_id = str(s.get("id", "")).strip().lower()
                    if s_name in allowed_scenes or s_id in allowed_scenes:
                        if s_name: allowed_all.add(s_name)
                        if s_id: allowed_all.add(s_id)

                if lower_target not in allowed_all:
                    log_debug("BOUNCER", f"Permission denied: @{username} is not permitted to switch scene '{clean_target}'")
                    return False, f"Permission denied: user @{username} cannot switch to scene '{clean_target}'", None

            # Resolve canonical scene ID if available
            resolved_target = clean_target
            for s in getattr(self, "_current_scenes", []):
                s_name = s.get("name", "").strip().lower()
                s_id = str(s.get("id", "")).strip()
                if lower_target in (s_name, s_id.lower()):
                    if s_id:
                        resolved_target = s_id
                    break

            return True, "Valid", {"action": action, "target": resolved_target}

        # 2. Validate TOGGLE_MUTE
        elif action == "TOGGLE_MUTE":
            if lower_target not in self.active_audio_whitelist:
                log_debug("BOUNCER", f"Rejected mute toggle for non-whitelisted audio: '{clean_target}'")
                return False, f"Audio source '{clean_target}' is not in the approved audio list", None

            if not full_control:
                allowed_mutes = [m.lower() for m in user_perm.get("allowed_audio_mutes", [])]
                allowed_all = set(allowed_mutes)
                for a in getattr(self, "_current_audio", []):
                    a_name = a.get("name", "").strip().lower()
                    a_id = str(a.get("id", "")).strip().lower()
                    if a_name in allowed_mutes or a_id in allowed_mutes:
                        if a_name: allowed_all.add(a_name)
                        if a_id: allowed_all.add(a_id)

                if lower_target not in allowed_all:
                    log_debug("BOUNCER", f"Permission denied: @{username} is not permitted to mute '{clean_target}'")
                    return False, f"Permission denied: user @{username} cannot mute/unmute '{clean_target}'", None

            mute_state = payload.get("muted")
            sanitized = {"action": action, "target": clean_target}
            if mute_state is not None:
                sanitized["muted"] = bool(mute_state)
            return True, "Valid", sanitized

        # 3. Validate SET_VOLUME
        elif action == "SET_VOLUME":
            if lower_target not in self.active_audio_whitelist:
                log_debug("BOUNCER", f"Rejected volume change for non-whitelisted audio: '{clean_target}'")
                return False, f"Audio source '{clean_target}' is not in the approved audio list", None

            if not full_control:
                allowed_vols = [v.lower() for v in user_perm.get("allowed_audio_volume", [])]
                allowed_all = set(allowed_vols)
                for f in getattr(self, "_current_faders", []) + getattr(self, "_current_audio", []):
                    f_name = f.get("name", "").strip().lower()
                    f_id = str(f.get("id", "")).strip().lower()
                    if f_name in allowed_vols or f_id in allowed_vols:
                        if f_name: allowed_all.add(f_name)
                        if f_id: allowed_all.add(f_id)
                for pool_item in getattr(self, "_current_fader_pool", []):
                    pn = (pool_item.get("name") if isinstance(pool_item, dict) else str(pool_item)).strip().lower()
                    if pn in allowed_vols:
                        allowed_all.add(pn)

                if lower_target not in allowed_all:
                    log_debug("BOUNCER", f"Permission denied: @{username} is not permitted to adjust volume for '{clean_target}'")
                    return False, f"Permission denied: user @{username} cannot adjust volume for '{clean_target}'", None

            try:
                raw_vol = payload.get("volume", 1.0)
                if isinstance(raw_vol, bool):
                    return False, "Volume must be a numeric value between 0.0 and 1.0", None
                volume = float(raw_vol)
                if not math.isfinite(volume):
                    return False, "Volume must be a finite numeric value", None
                volume = max(0.0, min(1.0, volume))  # Clamp strictly to 0.0 - 1.0
            except (ValueError, TypeError):
                return False, "Volume must be a numeric value between 0.0 and 1.0", None
            return True, "Valid", {"action": action, "target": clean_target, "volume": volume}

        # 4. Validate SET_VISIBILITY
        elif action == "SET_VISIBILITY":
            visible = bool(payload.get("visible", True))
            return True, "Valid", {"action": action, "target": clean_target, "visible": visible}

        return False, "Unknown command format", None
