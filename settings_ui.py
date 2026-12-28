import sys
import os
import json
import time
import webbrowser
import urllib.request
import urllib.parse
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QComboBox, QPushButton, QSlider, QSpinBox, QColorDialog, 
                             QMessageBox, QLineEdit, QCheckBox, 
                             QGroupBox, QProgressBar, QButtonGroup, 
                             QStackedWidget, QFrame, QScrollArea, QSizePolicy, QMenu, QFileDialog)
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QKeySequence, QShortcut, QGuiApplication
from http.server import BaseHTTPRequestHandler, HTTPServer

from updater import (UpdateCheckWorker, DownloadWorker, apply_update_and_restart, 
                     CURRENT_VERSION, get_build_commit, get_full_version_string,
                     get_clickable_version_html, GITHUB_REPO)
from debug_logger import log_debug, is_beta_build
import theme_manager
from bug_report_dialog import BugReportDialog
from chronos_tab import ChronosTab
from cycler_tab import CyclerTab
from director_tab import DirectorTab
from hotkey_tab import HotkeysTab
from soundboard_tab import SoundboardTab
from soundboard_engine import SoundboardEngine
from autoclip_tab import AutoClipTab
from about_tab import AboutTab
from stream_launch_tab import StreamLaunchTab
from logs_tab import LogsTab
from audio_tab import AudioTab
from gateway_tab import MultiPlatformGatewayTab
from platform_gateway import MultiPlatformGateway
from plugins_tab import PluginsTab
from plugin_engine import PluginManager
from setup_wizard import SetupWizardDialog
from context_help import ContextHelpFilter

SPEED_MAPPING = {"Snail": 0.01, "Turtle": 0.02, "Squirrel": 0.04, "Cheetah": 0.08, "Lightning": 0.15, "Always On": 0.00}
TWITCH_COMMANDS = [
    "/marker [username]", 
    "/marker [description]", 
    "/announce [description]", 
    "/announceblue [description]", 
    "/announcegreen [description]", 
    "/announceorange [description]", 
    "/announcepurple [description]", 
    "/shoutout [username]"
]

def fetch_twitch_user_info(token, client_id):
    """
    Validates the token with Twitch and retrieves user ID, login, and display name.
    Returns (login, user_id, display_name) or (None, None, None) on failure.
    """
    try:
        val_url = "https://id.twitch.tv/oauth2/validate"
        req = urllib.request.Request(val_url, headers={"Authorization": f"OAuth {token}"})
        with urllib.request.urlopen(req) as res:
            val_data = json.loads(res.read().decode('utf-8'))
            user_id = val_data.get("user_id")
            login = val_data.get("login")

        display_name = login
        if client_id and login:
            try:
                user_url = f"https://api.twitch.tv/helix/users?login={urllib.parse.quote(login)}"
                user_req = urllib.request.Request(user_url, headers={
                    "Client-ID": client_id,
                    "Authorization": f"Bearer {token}"
                })
                with urllib.request.urlopen(user_req) as u_res:
                    u_data = json.loads(u_res.read().decode('utf-8'))
                    users = u_data.get("data", [])
                    if users:
                        display_name = users[0].get("display_name", login)
            except Exception:
                pass

        return login, user_id, display_name
    except Exception as e:
        log_debug("TWITCH_OAUTH", f"Error validating Twitch token: {e}")
        return None, None, None


def fetch_twitch_broadcaster_type(token, client_id, login="") -> str:
    """
    Returns Twitch broadcaster_type ('partner', 'affiliate', or '') so Calyx
    can safely guard Channel Points & Bits EventSub subscriptions.
    """
    if not token or not client_id:
        return ""
    try:
        q = f"?login={urllib.parse.quote(login)}" if login else ""
        user_url = f"https://api.twitch.tv/helix/users{q}"
        req = urllib.request.Request(user_url, headers={
            "Client-ID": client_id,
            "Authorization": f"Bearer {token}",
        })
        with urllib.request.urlopen(req, timeout=8) as res:
            data = json.loads(res.read().decode("utf-8"))
            users = data.get("data", [])
            if users:
                return str(users[0].get("broadcaster_type", "") or "").strip().lower()
    except Exception:
        pass
    return ""


class TwitchAuthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        # Ignore favicon requests cleanly without interrupting OAuth flow
        if self.path.startswith("/favicon.ico"):
            self.send_response(204)
            self.end_headers()
            return

        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        # Handle callback when JavaScript forwards the token or error from URL hash
        if parsed.path == "/callback" or "access_token" in params or "token=" in self.path or "error" in params:
            token = None
            if "access_token" in params:
                token = params["access_token"][0]
            elif "token=" in self.path:
                try:
                    token = self.path.split("token=")[1].split("&")[0]
                except Exception:
                    pass

            error_msg = params.get("error_description", params.get("error", [None]))[0]

            self.send_response(200)
            self.send_header("Content-type", "text/html; charset=utf-8")
            self.end_headers()

            worker = getattr(self.server, "worker", None)

            if token:
                if worker is not None:
                    worker.token_captured = token
                    worker.token_received.emit(token)

                html_response = """
                <!DOCTYPE html>
                <html>
                <head>
                    <meta charset='utf-8'>
                    <title>Twitch Linked! - Streamer Calyx</title>
                    <style>
                        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0e0e10; color: #efeff1; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }
                        .card { background: #18181b; border: 1px solid #303032; border-radius: 8px; padding: 32px 40px; text-align: center; max-width: 480px; box-shadow: 0 4px 12px rgba(0,0,0,0.5); }
                        h2 { color: #57F287; margin-top: 0; }
                        p { color: #adadb8; line-height: 1.5; font-size: 15px; }
                    </style>
                </head>
                <body>
                    <div class='card'>
                        <h2>Account Connected Successfully!</h2>
                        <p>Your Twitch account has been authenticated with Streamer Calyx.</p>
                        <p>You can now close this tab and return to the application settings.</p>
                    </div>
                </body>
                </html>
                """
                self.wfile.write(html_response.encode('utf-8'))
            else:
                if worker is not None:
                    worker.auth_error.emit(error_msg or "Authentication failed or was cancelled by user.")
                html_response = f"""
                <!DOCTYPE html>
                <html>
                <head><meta charset='utf-8'><title>Error - Streamer Calyx</title>
                <style>body {{ font-family: sans-serif; background: #0e0e10; color: #efeff1; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }} .card {{ background: #18181b; border: 1px solid #ff5555; border-radius: 8px; padding: 32px 40px; text-align: center; max-width: 480px; }} h2 {{ color: #ff5555; }}</style>
                </head>
                <body>
                    <div class='card'>
                        <h2>Authentication Failed</h2>
                        <p>{error_msg or 'Access token was not granted.'}</p>
                    </div>
                </body>
                </html>
                """
                self.wfile.write(html_response.encode('utf-8'))
            return

        # Implicit grant sends access_token in URL fragment (#access_token=...)
        # We serve a bridge page containing JavaScript to extract the fragment and redirect
        self.send_response(200)
        self.send_header("Content-type", "text/html; charset=utf-8")
        self.end_headers()

        bridge_html = """
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Authorizing with Twitch...</title>
            <script>
                window.onload = function() {
                    var hash = window.location.hash.substring(1);
                    if (hash) {
                        window.location.href = "/callback?" + hash;
                    } else {
                        var search = window.location.search;
                        if (search) {
                            window.location.href = "/callback" + search;
                        } else {
                            document.getElementById("status").innerText = "Waiting for authorization response...";
                        }
                    }
                };
            </script>
            <style>
                body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0e0e10; color: #efeff1; display: flex; align-items: center; justify-content: center; min-height: 100vh; margin: 0; }
                .spinner { border: 4px solid #303032; border-top: 4px solid #9146ff; border-radius: 50%; width: 40px; height: 40px; animation: spin 1s linear infinite; margin: 0 auto 16px; }
                @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
                .card { background: #18181b; border: 1px solid #303032; border-radius: 8px; padding: 32px 40px; text-align: center; }
            </style>
        </head>
        <body>
            <div class="card">
                <div class="spinner"></div>
                <div id="status">Connecting with Twitch...</div>
            </div>
        </body>
        </html>
        """
        self.wfile.write(bridge_html.encode('utf-8'))

    def log_message(self, format, *args):
        # Suppress routine HTTP access log noise
        pass


class ReusableHTTPServer(HTTPServer):
    allow_reuse_address = True


class TwitchAuthWorker(QThread):
    token_received = pyqtSignal(str)
    auth_error = pyqtSignal(str)

    def __init__(self, client_id, port=17563, redirect_uri=None):
        super().__init__()
        self.client_id = client_id
        self.port = port
        self.redirect_uri = redirect_uri or f"http://localhost:{self.port}"
        self.running = True
        self.token_captured = None

    def run(self):
        server = None
        try:
            server = ReusableHTTPServer(("", self.port), TwitchAuthHandler)
            server.worker = self
            server.timeout = 0.5

            scopes = (
                "channel:manage:broadcast"
                "+moderator:manage:announcements"
                "+moderator:manage:shoutouts"
                "+user:write:chat"
                "+user:read:chat"
                "+channel:read:redemptions"
                "+channel:manage:redemptions"
                "+bits:read"
                "+channel:read:subscriptions"
                "+moderator:read:followers"
            )
            encoded_redirect = urllib.parse.quote(self.redirect_uri, safe="")
            auth_url = f"https://id.twitch.tv/oauth2/authorize?client_id={self.client_id}&redirect_uri={encoded_redirect}&response_type=token&scope={scopes}&force_verify=true"

            webbrowser.open(auth_url)

            start_time = time.time()
            while self.running and not self.token_captured:
                server.handle_request()
                if time.time() - start_time > 120:
                    self.auth_error.emit("Twitch authorization timed out after 2 minutes.")
                    break

            if self.token_captured:
                time.sleep(0.5)
        except Exception as e:
            log_debug("TWITCH_OAUTH", f"TwitchAuthWorker Error: {e}")
            self.auth_error.emit(str(e))
        finally:
            if server:
                try:
                    server.server_close()
                except Exception:
                    pass

    def stop(self):
        self.running = False


# ==============================================================================
# TAB 1: MAIN TAB (Display & Overlay Mode, Primary Hotkey)
# ==============================================================================
class MainTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main_win = main_win
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root_lay.addWidget(scroll)

        container = QWidget()
        container.setMinimumWidth(0)
        container.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        scroll.setWidget(container)
        layout = QVBoxLayout(container)
        layout.setSpacing(10)
        layout.setContentsMargins(12, 10, 18, 10)

        # Group 1: Display & Overlay Mode
        grp_mode = QGroupBox("Display && Overlay Mode")
        lay_mode = QVBoxLayout(grp_mode)
        lay_mode.setSpacing(6)

        self.lbl_role_banner = QLabel("Active Profile: 🎙️ Live Streamer — Switch anytime using the top-left Role Pill.")
        self.lbl_role_banner.setWordWrap(True)
        self.lbl_role_banner.setStyleSheet(
            "background-color: #27272a; color: #c084fc; font-size: 11px; "
            "font-weight: bold; padding: 5px 8px; border-radius: 4px; border: 1px solid #9146ff;"
        )
        lay_mode.addWidget(self.lbl_role_banner)

        self.chk_streamer = QCheckBox("Streamer Mode (Live Broadcast Suite && In-Game Overlays)")
        self.chk_streamer.setStyleSheet("font-weight: bold; font-size: 13px;")
        self.chk_streamer.setToolTip("Toggle Streamer Mode: unlocks live broadcast overlays, transparent border HUDs, Remote Director, and Auto-Clip suites.")
        self.chk_streamer.setChecked(getattr(self.main_win.overlay, "streamer_mode", False))
        self.chk_streamer.toggled.connect(self.on_streamer_toggled)
        lay_mode.addWidget(self.chk_streamer)

        self.chk_content_creator = QCheckBox("Content Creator Mode (Offline Recording && Moments Log)")
        self.chk_content_creator.setStyleSheet("font-weight: bold; font-size: 12.5px;")
        self.chk_content_creator.setToolTip("Enable offline recording tools: unlocks Auto-Clip & timestamped Moments Logging without requiring Twitch live streaming.")
        self.chk_content_creator.setChecked(getattr(self.main_win.overlay, "content_creator_mode", False))
        self.chk_content_creator.toggled.connect(self.on_content_creator_toggled)
        lay_mode.addWidget(self.chk_content_creator)

        _ac_eng = getattr(self.main_win.overlay, "auto_clip_engine", None) if self.main_win.overlay else None
        self.chk_autoclip_require_live = QCheckBox("Only run Auto-Clip while Streaming or Recording")
        self.chk_autoclip_require_live.setStyleSheet("font-weight: bold; font-size: 12px;")
        self.chk_autoclip_require_live.setToolTip(
            "When checked, Auto-Clip only listens while OBS/SLOBS is live or recording (standby otherwise). "
            "Uncheck to let Auto-Clip run anytime it is enabled (e.g., testing or offline)."
        )
        self.chk_autoclip_require_live.setChecked(bool(getattr(_ac_eng, "require_live_or_recording", True)))
        self.chk_autoclip_require_live.toggled.connect(self.on_autoclip_require_live_toggled)
        lay_mode.addWidget(self.chk_autoclip_require_live)

        self.lbl_mode_desc = QLabel()
        self.lbl_mode_desc.setWordWrap(True)
        self.lbl_mode_desc.setTextFormat(Qt.TextFormat.RichText)
        lay_mode.addWidget(self.lbl_mode_desc)
        layout.addWidget(grp_mode)

        # Group 2: Primary Activation Hotkey
        grp_hk = QGroupBox("Primary Monitor Highlight Hotkey")
        lay_hk = QVBoxLayout(grp_hk)
        lay_hk.setSpacing(8)

        self.chk_enable_primary_hk = QCheckBox("Enable Primary Monitor Highlight Hotkey")
        self.chk_enable_primary_hk.setStyleSheet("font-weight: bold;")
        self.chk_enable_primary_hk.setToolTip("Enable or disable the global hotkey used to flash/highlight the primary monitor.")
        self.chk_enable_primary_hk.setChecked(getattr(self.main_win.overlay, "primary_hotkey_enabled", False))
        self.chk_enable_primary_hk.toggled.connect(self.on_enable_primary_hk_toggled)
        lay_hk.addWidget(self.chk_enable_primary_hk)

        self.lbl_hotkey = QLabel()
        self.lbl_hotkey.setStyleSheet("font-size: 13px;")
        lay_hk.addWidget(self.lbl_hotkey)

        hk_btn_layout = QHBoxLayout()
        self.btn_change_hk = QPushButton("Change Hotkey")
        self.btn_change_hk.setCheckable(True)
        self.btn_change_hk.setToolTip("Click to record a new custom global hotkey combination for primary monitor highlight.")
        self.main_win.setup_row_key_catcher(self.btn_change_hk)
        self.btn_change_hk.clicked.connect(self.on_activation_hotkey_btn_clicked)

        self.btn_reset_hk = QPushButton("Reset Default (Ctrl + Add)")
        self.btn_reset_hk.setToolTip("Reset the primary highlight hotkey back to factory default (Ctrl + Add / Numpad Plus).")
        self.btn_reset_hk.clicked.connect(self.reset_activation_hotkey)

        hk_btn_layout.addWidget(self.btn_change_hk)
        hk_btn_layout.addWidget(self.btn_reset_hk)
        lay_hk.addLayout(hk_btn_layout)
        layout.addWidget(grp_hk)

        # Group 3: Content Creator Offline Moments Logger (Phase 9)
        self.grp_moments = QGroupBox("📌 Offline Production && Recording Moments Logger")
        lay_moments = QVBoxLayout(self.grp_moments)
        lay_moments.setSpacing(6)

        self.lbl_moment_hk = QLabel("Moment Bookmark Hotkey: <b>Not Set</b>")
        self.lbl_moment_hk.setStyleSheet("font-size: 12px;")
        lay_moments.addWidget(self.lbl_moment_hk)

        row_mom_btns = QHBoxLayout()
        self.btn_set_moment_hk = QPushButton("Set Bookmark Hotkey")
        self.btn_set_moment_hk.setCheckable(True)
        self.btn_set_moment_hk.setToolTip("Record a global hotkey to drop an instant timestamped bookmark into recording_moments.txt. Syncs with Hotkeys tab.")
        self.main_win.setup_row_key_catcher(self.btn_set_moment_hk)
        self.btn_set_moment_hk.clicked.connect(self.on_moment_hotkey_btn_clicked)
        row_mom_btns.addWidget(self.btn_set_moment_hk)

        self.btn_drop_moment = QPushButton("📌 Drop Moment Now")
        self.btn_drop_moment.setToolTip("Manually log a timestamped moment bookmark right now.")
        self.btn_drop_moment.clicked.connect(self._on_drop_moment_now)
        row_mom_btns.addWidget(self.btn_drop_moment)
        lay_moments.addLayout(row_mom_btns)

        row_mom_btns2 = QHBoxLayout()
        self.btn_open_moments = QPushButton("📂 Open Moments Log")
        self.btn_open_moments.setToolTip("Open recording_moments.txt in your default text editor.")
        self.btn_open_moments.clicked.connect(self._on_open_moments_log)
        row_mom_btns2.addWidget(self.btn_open_moments)

        self.btn_reset_moments_clock = QPushButton("⏱️ Reset Clock")
        self.btn_reset_moments_clock.setToolTip("Reset the recording session elapsed timer (T+00:00:00) for a new video.")
        self.btn_reset_moments_clock.clicked.connect(self._on_reset_moments_clock)
        row_mom_btns2.addWidget(self.btn_reset_moments_clock)
        lay_moments.addLayout(row_mom_btns2)

        layout.addWidget(self.grp_moments)

        layout.addStretch()

        self.lbl_hint = QLabel()
        self.lbl_hint.setWordWrap(True)
        self.lbl_hint.setTextFormat(Qt.TextFormat.RichText)
        layout.addWidget(self.lbl_hint)

        self.refresh_theme_labels(theme_manager.get_effective_theme(getattr(self.main_win.overlay, "theme_preference", "system")))
        self.update_activation_hotkey_label()
        self.update_moment_hotkey_label()

        input_mgr = getattr(self.main_win.overlay, "input_manager", None)
        if input_mgr and hasattr(input_mgr, "binding_changed"):
            input_mgr.binding_changed.connect(self._on_input_binding_changed)

    def _on_input_binding_changed(self, action_id: str):
        if action_id in ("", "primary_overlay"):
            self.update_activation_hotkey_label()
        if action_id in ("", "moment_bookmark"):
            self.update_moment_hotkey_label()

    def refresh_theme_labels(self, effective):
        sec_color = theme_manager.get_secondary_text_color(effective)
        tert_color = theme_manager.get_tertiary_text_color(effective)
        self.lbl_mode_desc.setText(
            f"<div style='color: {sec_color}; font-size: 11.5px; line-height: 1.4;'>"
            "• <b>Checked (Streamer Mode):</b> Unlocks live broadcast features and transparent HUDs:"
            "<ul style='margin-top: 3px; margin-bottom: 5px; padding-left: 18px;'>"
            "<li><b>In-Game Transparent Overlays:</b> Border highlights, countdown bars, and auto-fading toasts that never interrupt full-screen games or video captures.</li>"
            "<li><b>WebRTC Remote Director:</b> Used for remotely changing scenes, muting/unmuting audio, adjusting audio volumes, and much more.</li>"
            "<li><b>Auto-Clip & Stream Markers:</b> Unlocks real-time microphone peak monitoring to auto-drop Twitch markers and log 60s clips during hype moments.</li>"
            "</ul>"
            "• <b>Unchecked (Desktop Mode):</b> Uses standard modal window dialogs with title bars and persistent confirmation popups, designed for channel moderators and desktop users. Locks in-game HUDs, Remote Director, and Auto-Clip suites."
            "</div>"
        )
        self.lbl_hint.setText(
            f"<span style='color: {tert_color}; font-size: 11px;'>"
            "💡 Tip: Streamer Calyx runs quietly in your Windows system tray. "
            "Right-click the <b>wizanator icon</b> anytime to reopen settings or exit."
            "</span>"
        )

    def on_streamer_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_streamer_mode"):
            self.main_win.overlay.set_streamer_mode(checked)
        if hasattr(self.main_win, "update_streamer_mode_state"):
            self.main_win.update_streamer_mode_state(checked)
        elif hasattr(self.main_win, "tab_director") and self.main_win.tab_director:
            self.main_win.tab_director.set_streamer_mode(checked)
        if hasattr(self.main_win, "settings_window") and hasattr(self.main_win.settings_window, "update_streamer_mode_state"):
            self.main_win.settings_window.update_streamer_mode_state(checked)

    def on_autoclip_require_live_toggled(self, checked):
        ov = self.main_win.overlay
        ac = getattr(ov, "auto_clip_engine", None) if ov else None
        if ac:
            ac.require_live_or_recording = bool(checked)
            if hasattr(ac, "_on_broadcast_state_changed"):
                ac._on_broadcast_state_changed()
        if ov and hasattr(ov, "save_settings"):
            ov.save_settings()

    def on_content_creator_toggled(self, checked):
        if self.main_win.overlay:
            if hasattr(self.main_win.overlay, "set_content_creator_mode"):
                self.main_win.overlay.set_content_creator_mode(checked)
            else:
                self.main_win.overlay.content_creator_mode = bool(checked)
                if hasattr(self.main_win.overlay, "save_settings"):
                    self.main_win.overlay.save_settings()
        is_streamer = getattr(self.main_win.overlay, "streamer_mode", False)
        if hasattr(self.main_win, "update_streamer_mode_state"):
            self.main_win.update_streamer_mode_state(is_streamer)

    def set_role_profile(self, role_profile: str, director_subrole: str = "p2p"):
        role = (role_profile or "streamer").strip().lower()
        sub = (director_subrole or "p2p").strip().lower()
        if hasattr(self, "grp_moments") and self.grp_moments:
            self.grp_moments.setVisible(role != "director")
        if hasattr(self, "chk_streamer"):
            self.chk_streamer.blockSignals(True)
            self.chk_streamer.setChecked(role in ("streamer", "hybrid"))
            self.chk_streamer.blockSignals(False)
        if hasattr(self, "chk_content_creator"):
            self.chk_content_creator.blockSignals(True)
            self.chk_content_creator.setChecked(role in ("streamer", "content_creator", "hybrid"))
            self.chk_content_creator.blockSignals(False)
        if hasattr(self, "lbl_role_banner"):
            labels = {
                "streamer": ("🎙️ Live Streamer", "#9146ff", "#c084fc"),
                "content_creator": ("🎬 Content Creator (Offline)", "#10b981", "#34d399"),
                "hybrid": ("⚡ Hybrid Mode (All Tools)", "#f59e0b", "#fbbf24"),
            }
            if role == "director":
                sub_lbl = {"p2p": "🎛️ Director (P2P)", "lan": "🌐 Producer (LAN)", "chat_mod": "🛡️ Chat Mod"}.get(sub, "🎛️ Director")
                txt, border, fg = sub_lbl, "#0284c7", "#38bdf8"
            else:
                txt, border, fg = labels.get(role, labels["streamer"])
            self.lbl_role_banner.setText(f"Active Profile: {txt} — Switch anytime using the top-left Role Pill.")
            self.lbl_role_banner.setStyleSheet(
                f"background-color: #27272a; color: {fg}; font-size: 11px; "
                f"font-weight: bold; padding: 5px 8px; border-radius: 4px; border: 1px solid {border};"
            )

    def update_moment_hotkey_label(self):
        input_mgr = getattr(self.main_win.overlay, "input_manager", None)
        formatted = "Not Set"
        if input_mgr and "moment_bookmark" in input_mgr.bindings:
            b = input_mgr.bindings["moment_bookmark"]
            dev = b.get("device", "keyboard")
            b_str = b.get("binding", "")
            if b_str:
                if dev == "gamepad":
                    formatted = f"🎮 {b_str}"
                elif dev == "mouse":
                    formatted = f"🖱️ {b_str}"
                else:
                    formatted = format_hotkey_display(b_str)
        self.lbl_moment_hk.setText(f"Moment Bookmark Hotkey: <b>{formatted}</b>")

    def on_moment_hotkey_btn_clicked(self):
        btn = self.btn_set_moment_hk
        if btn.isChecked():
            btn._original_text = "Set Bookmark Hotkey"
            btn._recorded_keys = []
            btn.setText("Press key(s)... (Click to Finish)")
            btn.setStyleSheet("background-color: #3b2d54; color: #ffeb3b; font-weight: bold; padding: 4px; border: 2px solid #9146ff;")
        else:
            btn.setStyleSheet("")
            recorded = getattr(btn, "_recorded_keys", [])
            if recorded:
                new_hk = normalize_hotkey("+".join(recorded))
                input_mgr = getattr(self.main_win.overlay, "input_manager", None)
                if input_mgr and new_hk:
                    input_mgr.set_binding("moment_bookmark", "keyboard", new_hk, hold=0.0, enabled=True)
                    if hasattr(self.main_win.overlay, "save_settings"):
                        self.main_win.overlay.save_settings()
            btn.setText("Set Bookmark Hotkey")
            btn._recorded_keys = []
            self.update_moment_hotkey_label()

    def _on_drop_moment_now(self):
        if self.main_win.overlay and hasattr(self.main_win.overlay, "log_manual_moment"):
            entry = self.main_win.overlay.log_manual_moment("Manual Bookmark (UI Button)", source="Manual")
            if entry:
                self.lbl_moment_hk.setText(
                    f"Moment Bookmark Logged: <span style='color: #22c55e;'><b>T+{entry['elapsed']}</b></span>"
                )

    def _on_open_moments_log(self):
        logger = getattr(self.main_win.overlay, "moments_logger", None)
        if logger:
            if not os.path.exists(logger.txt_path):
                with open(logger.txt_path, "w", encoding="utf-8") as f:
                    f.write("# Streamer Calyx - Offline Production Moments Log\n")
            try:
                os.startfile(logger.txt_path)
            except Exception:
                pass

    def _on_reset_moments_clock(self):
        logger = getattr(self.main_win.overlay, "moments_logger", None)
        if logger:
            logger.reset_session()
            self.lbl_moment_hk.setText("Session clock reset to <span style='color: #38bdf8;'><b>T+00:00:00</b></span>")

    def on_enable_primary_hk_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_primary_hotkey_enabled"):
            self.main_win.overlay.set_primary_hotkey_enabled(checked)
        self.update_activation_hotkey_label()

    def update_activation_hotkey_label(self):
        current = getattr(self.main_win.overlay, "activation_hotkey", "ctrl+add")
        enabled = getattr(self.main_win.overlay, "primary_hotkey_enabled", True)
        
        # Check if peripheral manager has a mouse or gamepad binding
        input_mgr = getattr(self.main_win.overlay, "input_manager", None)
        if input_mgr and "primary_overlay" in input_mgr.bindings:
            b_info = input_mgr.bindings["primary_overlay"]
            dev = b_info.get("device", "keyboard")
            b_str = b_info.get("binding", "")
            enabled = b_info.get("enabled", enabled)
            if b_str:
                if dev == "gamepad":
                    formatted = f"🎮 {b_str}"
                elif dev == "mouse":
                    formatted = f"🖱️ {b_str}"
                else:
                    formatted = format_hotkey_display(b_str)
            else:
                formatted = "Not Set"
        else:
            formatted = format_hotkey_display(current)

        if enabled:
            self.lbl_hotkey.setText(f"Active Highlight Hotkey: <b>{formatted}</b>")
        else:
            self.lbl_hotkey.setText(f"Active Highlight Hotkey: <span style='color: #71717a;'><b>{formatted}</b> (Disabled)</span>")
        self.btn_change_hk.setEnabled(enabled)
        self.btn_reset_hk.setEnabled(enabled)

    def on_activation_hotkey_btn_clicked(self):
        btn = self.btn_change_hk
        if btn.isChecked():
            btn._original_text = "Change Hotkey"
            btn._recorded_keys = []
            btn.setText("Press key(s)... (Click to Finish)")
            btn.setStyleSheet("background-color: #3b2d54; color: #ffeb3b; font-weight: bold; padding: 4px; border: 2px solid #9146ff;")
        else:
            btn.setStyleSheet("")
            recorded = getattr(btn, "_recorded_keys", [])
            if recorded:
                new_hk = "+".join(recorded)
                self.main_win.overlay.rebind_activation_hotkey(new_hk)
                self.main_win.overlay.save_settings()
                if hasattr(self.main_win, "tab_hotkeys"):
                    self.main_win.tab_hotkeys.populate_table()
            btn.setText("Change Hotkey")
            btn._recorded_keys = []
            self.update_activation_hotkey_label()

    def reset_activation_hotkey(self):
        self.btn_change_hk.setChecked(False)
        self.btn_change_hk.setStyleSheet("")
        self.btn_change_hk.setText("Change Hotkey")
        self.btn_change_hk._recorded_keys = []
        self.main_win.overlay.rebind_activation_hotkey("ctrl+add")
        self.main_win.overlay.save_settings()
        if hasattr(self.main_win, "tab_hotkeys"):
            self.main_win.tab_hotkeys.populate_table()
        self.update_activation_hotkey_label()


# ==============================================================================
# TAB 2: MONITOR TAB (Monitor selection & identification)
# ==============================================================================
class MonitorTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main_win = main_win
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(14, 14, 14, 14)

        grp_mon = QGroupBox("Target Monitor Selection")
        lay_mon = QVBoxLayout(grp_mon)
        lay_mon.setSpacing(10)

        lay_mon.addWidget(QLabel("Select which display should be highlighted when the alert triggers:"))
        self.monitor_combo = QComboBox()
        self.monitor_combo.setToolTip("Select which connected monitor will be highlighted when the alert triggers.")
        self.refresh_monitors()
        self.monitor_combo.currentIndexChanged.connect(self.change_monitor)
        lay_mon.addWidget(self.monitor_combo)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_identify = QPushButton("🔍 Identify Displays")
        self.btn_identify.setStyleSheet("padding: 5px 10px; font-weight: bold;")
        self.btn_identify.setToolTip("Flash large numbered badges on each connected display to identify screen numbers.")
        self.btn_identify.clicked.connect(self.main_win.overlay.identify_monitors)
        btn_row.addWidget(self.btn_identify)

        self.btn_test_highlight = QPushButton("⚡ Test Highlight on Target (2s)")
        self.btn_test_highlight.setStyleSheet("padding: 5px 10px; font-weight: bold; background-color: #27272a; border: 1px solid #9146ff; color: #efeff1;")
        self.btn_test_highlight.setToolTip("Flash a 2-second temporary highlight border on the currently selected monitor to visually verify alignment.")
        self.btn_test_highlight.clicked.connect(self.test_highlight_clicked)
        btn_row.addWidget(self.btn_test_highlight)

        lay_mon.addLayout(btn_row)

        layout.addWidget(grp_mon)

        self.lbl_info = QLabel()
        self.lbl_info.setStyleSheet("color: #a1a1aa; font-size: 12px;")
        self.update_monitor_info()
        layout.addWidget(self.lbl_info)

        # Group 2: Multi-Monitor DPI & Scaling Behavior
        grp_dpi = QGroupBox("Multi-Monitor DPI && Scaling Behavior")
        lay_dpi = QVBoxLayout(grp_dpi)
        lay_dpi.setSpacing(6)

        dpi_row = QHBoxLayout()
        dpi_row.setSpacing(10)
        dpi_row.addWidget(QLabel("DPI Awareness Mode:"))
        self.combo_dpi = QComboBox()
        self.combo_dpi.setToolTip("Choose DPI scaling mode: System Aware (prevents resizing glitch) or Per-Monitor V2 (crisp scaling).")
        self.combo_dpi.addItem("System Aware (Uniform across monitors - No resizing glitch)", "system")
        self.combo_dpi.addItem("Per-Monitor V2 (Per-display crisp scaling - standard Qt)", "per_monitor")
        cur_dpi = getattr(self.main_win.overlay, "dpi_mode", "system")
        idx_dpi = self.combo_dpi.findData(cur_dpi)
        if idx_dpi >= 0:
            self.combo_dpi.setCurrentIndex(idx_dpi)
        self.combo_dpi.currentIndexChanged.connect(self.on_dpi_mode_changed)
        dpi_row.addWidget(self.combo_dpi)
        dpi_row.addStretch()
        lay_dpi.addLayout(dpi_row)

        self.lbl_dpi_desc = QLabel(
            "<b>System Aware (Recommended):</b> Keeps the application window size uniform across displays "
            "and prevents the window from violently resizing or blowing up when straddling monitors with "
            "different DPI scales (e.g. 100% and 175%).<br>"
            "<i>Note: Changing DPI awareness requires restarting the application to take effect.</i>"
        )
        self.lbl_dpi_desc.setWordWrap(True)
        self.lbl_dpi_desc.setTextFormat(Qt.TextFormat.RichText)
        lay_dpi.addWidget(self.lbl_dpi_desc)
        layout.addWidget(grp_dpi)

        layout.addStretch()

    def on_dpi_mode_changed(self, index):
        val = self.combo_dpi.currentData()
        old_val = getattr(self.main_win.overlay, "dpi_mode", "system")
        if val != old_val:
            self.main_win.overlay.dpi_mode = val
            self.main_win.overlay.save_settings()
            QMessageBox.information(
                self,
                "Restart Required",
                "<b>DPI Awareness Setting Saved</b><br><br>"
                "Windows requires the application to restart for new DPI awareness settings to take effect.<br><br>"
                "Please restart Streamer Calyx when convenient."
            )

    def refresh_monitors(self):
        self.monitor_combo.blockSignals(True)
        self.monitor_combo.clear()
        screens = QApplication.screens()
        primary_screen = QApplication.primaryScreen()
        for i, s in enumerate(screens):
            geom = s.geometry()
            name = s.name() or f"Display #{i+1}"
            is_primary = (s == primary_screen)
            primary_tag = " [Primary Display]" if is_primary else ""
            self.monitor_combo.addItem(f"Monitor #{i + 1}: {name} ({geom.width()}x{geom.height()}){primary_tag}")
        idx = getattr(self.main_win.overlay, "target_monitor_index", 0)
        if idx < len(screens):
            self.monitor_combo.setCurrentIndex(idx)
        self.monitor_combo.blockSignals(False)

    def test_highlight_clicked(self):
        idx = self.monitor_combo.currentIndex()
        if idx >= 0:
            self.main_win.overlay.target_monitor_index = idx
            self.main_win.overlay.update_monitor_geometry(idx)
            self.main_win.overlay.flash_temporary_alert(duration_ms=2000, color=self.main_win.overlay.border_color)

    def change_monitor(self, idx):
        if idx >= 0:
            self.main_win.overlay.target_monitor_index = idx
            self.main_win.overlay.update_monitor_geometry(idx)
            self.main_win.overlay.save_settings()
            self.update_monitor_info()

    def refresh_theme_labels(self, effective):
        sec_color = theme_manager.get_secondary_text_color(effective)
        self.lbl_info.setStyleSheet(f"color: {sec_color}; font-size: 12px;")
        if hasattr(self, "lbl_dpi_desc") and self.lbl_dpi_desc:
            self.lbl_dpi_desc.setStyleSheet(f"color: {sec_color}; font-size: 11px;")

    def update_monitor_info(self):
        pref = getattr(self.main_win.overlay, "theme_preference", "system")
        effective = theme_manager.get_effective_theme(pref)
        self.refresh_theme_labels(effective)
        idx = getattr(self.main_win.overlay, "target_monitor_index", 0)
        screens = QApplication.screens()
        if idx < len(screens):
            s = screens[idx]
            g = s.geometry()
            self.lbl_info.setText(f"Active Highlight Target: <b>Monitor #{idx+1}</b> ({g.width()}x{g.height()} at offset {g.x()},{g.y()})")
        else:
            self.lbl_info.setText("Active Highlight Target: Primary Display")


# ==============================================================================
# TAB 3: ALERT OVERLAY TAB (Border Customization, Animation & Speed)
# ==============================================================================
class AlertOverlayTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main_win = main_win
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # Group 1: Appearance
        grp_app = QGroupBox("Border Highlight Appearance")
        lay_app = QVBoxLayout(grp_app)
        lay_app.setSpacing(8)

        color_layout = QHBoxLayout()
        color_layout.addWidget(QLabel("Highlight Color:"))
        self.btn_color = QPushButton()
        self.btn_color.setFixedSize(45, 24)
        self.btn_color.setToolTip("Click to select the monitor highlight border color.")
        self.btn_color.setStyleSheet(f"background-color: {self.main_win.overlay.border_color.name()}; border: 1px solid black; border-radius: 4px;")
        self.btn_color.clicked.connect(self.pick_color)
        color_layout.addWidget(self.btn_color)
        self.btn_pick_text = QPushButton("Select Color...")
        self.btn_pick_text.setToolTip("Open color picker dialog to choose a custom border color.")
        self.btn_pick_text.clicked.connect(self.pick_color)
        color_layout.addWidget(self.btn_pick_text)
        color_layout.addStretch()
        lay_app.addLayout(color_layout)

        # Thickness slider
        thick_header = QHBoxLayout()
        thick_header.addWidget(QLabel("Border Thickness:"))
        self.lbl_thickness_val = QLabel(f"{self.main_win.overlay.border_thickness} px")
        self.lbl_thickness_val.setStyleSheet("font-weight: bold;")
        thick_header.addWidget(self.lbl_thickness_val)
        thick_header.addStretch()
        lay_app.addLayout(thick_header)

        self.slider_thickness = QSlider(Qt.Orientation.Horizontal)
        self.slider_thickness.setToolTip("Adjust the thickness of the monitor border highlight (2px to 30px).")
        self.slider_thickness.setRange(2, 30)
        self.slider_thickness.setValue(self.main_win.overlay.border_thickness)
        self.slider_thickness.valueChanged.connect(self.adjust_thickness)
        lay_app.addWidget(self.slider_thickness)

        # Opacity slider
        opac_header = QHBoxLayout()
        opac_header.addWidget(QLabel("Border Opacity / Transparency:"))
        self.lbl_opacity_val = QLabel(f"{int(self.main_win.overlay.border_opacity * 100)} %")
        self.lbl_opacity_val.setStyleSheet("font-weight: bold;")
        opac_header.addWidget(self.lbl_opacity_val)
        opac_header.addStretch()
        lay_app.addLayout(opac_header)

        self.slider_opacity = QSlider(Qt.Orientation.Horizontal)
        self.slider_opacity.setToolTip("Adjust transparency and opacity of the border highlight (10% to 100%).")
        self.slider_opacity.setRange(10, 100)
        self.slider_opacity.setValue(int(self.main_win.overlay.border_opacity * 100))
        self.slider_opacity.valueChanged.connect(self.adjust_opacity)
        lay_app.addWidget(self.slider_opacity)

        layout.addWidget(grp_app)

        # Group 2: Flashing & Effects
        grp_fx = QGroupBox("Breathing && Flashing Effects")
        lay_fx = QVBoxLayout(grp_fx)
        lay_fx.setSpacing(8)

        flash_state = "ON" if self.main_win.overlay.is_flashing else "OFF"
        self.btn_flash = QPushButton(f"Toggle Breathing/Flashing Effect: {flash_state}")
        self.btn_flash.setStyleSheet("font-weight: bold; padding: 3px 8px;")
        self.btn_flash.setToolTip("Toggle breathing / pulsing animation for the border highlight.")
        self.btn_flash.clicked.connect(self.toggle_flash)
        lay_fx.addWidget(self.btn_flash)

        speed_layout = QHBoxLayout()
        speed_layout.addWidget(QLabel("Animation Speed:"))
        self.speed_combo = QComboBox()
        self.speed_combo.setToolTip("Select the flashing / breathing cycle speed (Snail, Turtle, Squirrel, Cheetah, Lightning, or Always On).")
        for s in SPEED_MAPPING.keys():
            self.speed_combo.addItem(s)
        self.speed_combo.setCurrentText(self.main_win.overlay.flash_speed_name)
        self.speed_combo.currentIndexChanged.connect(self.change_speed)
        speed_layout.addWidget(self.speed_combo)
        lay_fx.addLayout(speed_layout)

        layout.addWidget(grp_fx)

        # Test Highlight Preview Button
        self.btn_preview_alert = QPushButton("⚡ Test Highlight Preview (2s)")
        self.btn_preview_alert.setStyleSheet("padding: 6px 12px; font-weight: bold; background-color: #27272a; border: 1px solid #9146ff; color: #efeff1;")
        self.btn_preview_alert.setToolTip("Temporarily display the current border styling and animation on the target monitor for 2 seconds.")
        self.btn_preview_alert.clicked.connect(self.preview_alert_clicked)
        layout.addWidget(self.btn_preview_alert)

        layout.addStretch()

    def preview_alert_clicked(self):
        if hasattr(self.main_win.overlay, "flash_temporary_alert"):
            self.main_win.overlay.flash_temporary_alert(duration_ms=2000, color=self.main_win.overlay.border_color)

    def pick_color(self):
        color = QColorDialog.getColor(self.main_win.overlay.border_color, self, "Select Border Color")
        if color.isValid():
            self.main_win.overlay.border_color = color
            self.btn_color.setStyleSheet(f"background-color: {color.name()}; border: 1px solid black; border-radius: 4px;")
            self.main_win.overlay.update()
            self.main_win.overlay.save_settings()

    def adjust_thickness(self, val):
        self.lbl_thickness_val.setText(f"{val} px")
        self.main_win.overlay.border_thickness = val
        self.main_win.overlay.update()
        self.main_win.overlay.save_settings()

    def adjust_opacity(self, val):
        self.lbl_opacity_val.setText(f"{val} %")
        self.main_win.overlay.border_opacity = val / 100.0
        if not self.main_win.overlay.is_flashing or self.main_win.overlay.flash_speed_name == "Always On":
            self.main_win.overlay.setWindowOpacity(self.main_win.overlay.border_opacity)
        self.main_win.overlay.save_settings()

    def toggle_flash(self):
        if self.main_win.overlay.is_flashing:
            self.main_win.overlay.stop_flash()
            self.btn_flash.setText("Toggle Breathing/Flashing Effect: OFF")
        else:
            self.main_win.overlay.start_flash()
            self.btn_flash.setText("Toggle Breathing/Flashing Effect: ON")
        self.main_win.overlay.save_settings()

    def change_speed(self, idx):
        if idx >= 0:
            self.main_win.overlay.update_flash_speed(self.speed_combo.currentText())


# ==============================================================================
# TAB 4: TWITCH TAB (Helix Integration, OAuth, Macro Rows)
# ==============================================================================
class TwitchTab(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_win = main_window
        self.auth_worker = None
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # Group 1: Account
        grp_acc = QGroupBox("Twitch Account Connection")
        lay_acc = QVBoxLayout(grp_acc)
        lay_acc.setSpacing(6)

        self.lbl_status = QLabel()
        self.lbl_status.setStyleSheet("font-size: 13px; padding: 2px;")
        lay_acc.addWidget(self.lbl_status)

        channel_layout = QHBoxLayout()
        self.lbl_broadcaster_channel = QLabel("Broadcaster Channel:")
        channel_layout.addWidget(self.lbl_broadcaster_channel)
        self.txt_channel = QLineEdit()
        self.txt_channel.setFixedWidth(180)
        self.txt_channel.setPlaceholderText("e.g. channel_name")
        self.txt_channel.setToolTip("Your Twitch channel / broadcaster login name.")
        self.txt_channel.setText(self.main_win.overlay.twitch_channel)
        self.txt_channel.textChanged.connect(self._on_broadcaster_channel_changed)
        channel_layout.addWidget(self.txt_channel)
        channel_layout.addStretch()
        lay_acc.addLayout(channel_layout)

        btn_box = QHBoxLayout()
        self.btn_login = QPushButton("🔑 Login / Link with Twitch Account")
        self.btn_login.setStyleSheet("background-color: #6441a5; color: white; font-weight: bold; padding: 3px 10px; border-radius: 4px;")
        self.btn_login.setToolTip("Authenticate with Twitch using OAuth to enable chat macros and stream markers.")
        self.btn_login.clicked.connect(self.start_twitch_oauth)
        btn_box.addWidget(self.btn_login)

        self.btn_unlink = QPushButton("Disconnect")
        self.btn_unlink.setStyleSheet("background-color: #4b4b4e; color: white; padding: 3px 8px; border-radius: 4px;")
        self.btn_unlink.setToolTip("Disconnect linked Twitch account and remove saved credentials.")
        self.btn_unlink.clicked.connect(self.unlink_twitch_account)
        btn_box.addWidget(self.btn_unlink)
        btn_box.addStretch()
        lay_acc.addLayout(btn_box)

        layout.addWidget(grp_acc)

        # Group 2: Macros
        grp_mac = QGroupBox("Custom Twitch Macro Hotkeys (Max 4 Commands)")
        lay_mac = QVBoxLayout(grp_mac)
        lay_mac.setSpacing(6)

        self.entries_layout = QVBoxLayout()
        self.rows = []
        lay_mac.addLayout(self.entries_layout)

        macro_actions_layout = QHBoxLayout()
        self.btn_add = QPushButton("➕ Add Hotkey Entry")
        self.btn_add.setToolTip("Add a new Twitch chat macro shortcut row (up to 4 macros).")
        self.btn_add.clicked.connect(self.add_entry_row)
        macro_actions_layout.addWidget(self.btn_add)

        self.btn_save = QPushButton("💾 Save Twitch Hotkeys")
        self.btn_save.setStyleSheet("background-color: #2e6930; color: white; font-weight: bold; padding: 3px 10px;")
        self.btn_save.setToolTip("Save all configured Twitch chat macro commands and hotkeys.")
        self.btn_save.clicked.connect(self.save_macros)
        macro_actions_layout.addWidget(self.btn_save)
        self.lbl_save_status = QLabel("")
        self.lbl_save_status.setStyleSheet("color: #22c55e; font-weight: bold; margin-left: 8px;")
        macro_actions_layout.addWidget(self.lbl_save_status)
        macro_actions_layout.addStretch()
        lay_mac.addLayout(macro_actions_layout)

        layout.addWidget(grp_mac)

        # Group 3: Kick (Future Idea)
        self.grp_kick_future = QGroupBox("🟢 Kick Macros (Future Idea)")
        lay_kick = QVBoxLayout(self.grp_kick_future)
        lbl_kick_info = QLabel(
            "Kick chat and stream macros are planned as a future expansion. "
            "We are looking for testers and platform info/feedback for Kick — reach out on Discord if you'd like to help test!"
        )
        lbl_kick_info.setWordWrap(True)
        lbl_kick_info.setStyleSheet("font-size: 11px; opacity: 0.85;")
        lay_kick.addWidget(lbl_kick_info)
        layout.addWidget(self.grp_kick_future)

        # Group 4: YouTube (Future Idea)
        self.grp_youtube_future = QGroupBox("🔴 YouTube Macros (Future Idea)")
        lay_yt = QVBoxLayout(self.grp_youtube_future)
        lbl_yt_info = QLabel(
            "YouTube Live chat and stream macros are planned as a future expansion. "
            "We are looking for testers and platform info/feedback for YouTube — reach out on Discord if you'd like to help test!"
        )
        lbl_yt_info.setWordWrap(True)
        lbl_yt_info.setStyleSheet("font-size: 11px; opacity: 0.85;")
        lay_yt.addWidget(lbl_yt_info)
        layout.addWidget(self.grp_youtube_future)

        layout.addStretch()

        for m in self.main_win.overlay.twitch_macros:
            self.create_row_ui(m["command"], m["hotkey"])

        self.update_connection_ui()

        self._syncing_macros = False
        input_mgr = getattr(self.main_win.overlay, "input_manager", None)
        if input_mgr and hasattr(input_mgr, "binding_changed"):
            input_mgr.binding_changed.connect(self._on_input_binding_changed)

    def _on_input_binding_changed(self, action_id: str):
        if self._syncing_macros:
            return
        if action_id and not action_id.startswith("macro_"):
            return
        input_mgr = getattr(self.main_win.overlay, "input_manager", None)
        if not input_mgr:
            return
        for idx, row_data in enumerate(self.rows):
            act_id = f"macro_{idx}"
            if action_id and action_id != act_id:
                continue
            b_info = input_mgr.bindings.get(act_id, {})
            b_str = b_info.get("binding", "")
            btn_hk = row_data.get("btn_hk")
            if btn_hk:
                btn_hk.setText(b_str if b_str else "set hotkey...")

    def _on_broadcaster_channel_changed(self, text):
        self.main_win.overlay.twitch_channel = text.strip()
        self.main_win.overlay.save_settings()

    def update_connection_ui(self):
        token = getattr(self.main_win.overlay, "twitch_token", "")
        login = getattr(self.main_win.overlay, "twitch_login", "")
        display = getattr(self.main_win.overlay, "twitch_display_name", "") or login
        user_id = getattr(self.main_win.overlay, "twitch_user_id", "")

        if token:
            info_text = f"🟢 Connected as: <b>{display}</b>"
            if login and display and login.lower() != display.lower():
                info_text += f" (@{login})"
            if user_id:
                info_text += f" <span style='color: gray;'>(ID: {user_id})</span>"
            btype = str(getattr(self.main_win.overlay, "twitch_broadcaster_type", "") or "").strip().lower()
            if btype in ("affiliate", "partner"):
                info_text += f" <span style='color: #a855f7; font-size: 11px;'>[{btype.capitalize()} • Channel Points &amp; Bits Ready]</span>"
            elif btype == "standard":
                info_text += " <span style='color: #9ca3af; font-size: 11px;'>[Standard • Chat Ready]</span>"
            self.lbl_status.setText(info_text)
            self.btn_login.setText("🔄 Re-link Account")
            self.btn_login.setStyleSheet("background-color: #2e6930; color: white; font-weight: bold; padding: 3px 10px; border-radius: 4px;")
            self.btn_unlink.setVisible(True)
        else:
            self.lbl_status.setText("⚪ Status: <b>Not Connected</b> (Click below to link Twitch)")
            self.btn_login.setText("🔑 Login / Link with Twitch Account")
            self.btn_login.setStyleSheet("background-color: #6441a5; color: white; font-weight: bold; padding: 3px 10px; border-radius: 4px;")
            self.btn_unlink.setVisible(False)

    def start_twitch_oauth(self):
        self.btn_login.setText("Waiting for browser authorization...")
        self.btn_login.setEnabled(False)
        client_id_str = str(self.main_win.overlay.twitch_client_id).strip()
        redirect_uri_str = getattr(self.main_win.overlay, "twitch_redirect_uri", "http://localhost:17563")

        if self.auth_worker and self.auth_worker.isRunning():
            self.auth_worker.stop()
            self.auth_worker.wait()

        self.auth_worker = TwitchAuthWorker(client_id_str, redirect_uri=redirect_uri_str)
        self.auth_worker.token_received.connect(self.handle_incoming_token)
        self.auth_worker.auth_error.connect(self.handle_auth_error)
        self.auth_worker.start()

    def handle_auth_error(self, err_msg):
        self.btn_login.setEnabled(True)
        self.update_connection_ui()
        QMessageBox.warning(self, "Authorization Notice", f"Twitch linking was not completed:\n\n{err_msg}")

    def handle_incoming_token(self, token):
        self.btn_login.setEnabled(True)
        client_id_str = str(self.main_win.overlay.twitch_client_id).strip()
        login, user_id, display_name = fetch_twitch_user_info(token, client_id_str)
        btype = fetch_twitch_broadcaster_type(token, client_id_str, login or "") or "standard"

        if not login:
            login = self.txt_channel.text().strip() or getattr(self.main_win.overlay, "twitch_channel", "")
            display_name = login

        self.main_win.overlay.twitch_token = token
        self.main_win.overlay.twitch_login = login or ""
        self.main_win.overlay.twitch_display_name = display_name or login or ""
        self.main_win.overlay.twitch_broadcaster_type = "" if btype == "standard" else btype
        if user_id:
            self.main_win.overlay.twitch_user_id = str(user_id)

        # Default broadcaster channel to user's channel if currently blank
        current_broadcaster = self.txt_channel.text().strip() or getattr(self.main_win.overlay, "twitch_channel", "")
        if not current_broadcaster:
            self.main_win.overlay.twitch_channel = login or ""
            self.txt_channel.setText(self.main_win.overlay.twitch_channel)
        else:
            self.main_win.overlay.twitch_channel = current_broadcaster
            self.txt_channel.setText(current_broadcaster)

        self.update_connection_ui()
        self.main_win.overlay.save_settings()
        if hasattr(self.main_win.overlay, "start_twitch_eventsub"):
            self.main_win.overlay.start_twitch_eventsub()

        handle_note = f" (@{login})" if login and display_name and login.lower() != display_name.lower() else ""
        QMessageBox.information(
            self,
            "Success",
            f"Your Twitch account has been linked successfully!\n\n"
            f"Connected as: {self.main_win.overlay.twitch_display_name}{handle_note}\n"
            f"User ID: {self.main_win.overlay.twitch_user_id or 'Auto-detected'}\n"
            f"Broadcaster Channel: {self.main_win.overlay.twitch_channel}\n\n"
            f"Credentials saved."
        )

    def unlink_twitch_account(self):
        confirm = QMessageBox.question(
            self,
            "Unlink Twitch Account",
            "Are you sure you want to disconnect and unlink your Twitch account?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.main_win.overlay.twitch_token = ""
            self.main_win.overlay.twitch_login = ""
            self.main_win.overlay.twitch_display_name = ""
            self.main_win.overlay.twitch_user_id = ""
            self.main_win.overlay.twitch_broadcaster_type = ""
            self.main_win.overlay.save_settings()
            if hasattr(self.main_win.overlay, "twitch_eventsub") and self.main_win.overlay.twitch_eventsub:
                self.main_win.overlay.twitch_eventsub.stop()
            self.update_connection_ui()
            QMessageBox.information(self, "Disconnected", "Twitch account unlinked successfully.")

    def add_entry_row(self):
        if len(self.rows) >= 4:
            return
        self.create_row_ui("/marker [username]", "set hotkey...")

    def create_row_ui(self, saved_command, saved_hotkey):
        row_widget = QWidget()
        row_lay = QHBoxLayout()
        row_lay.setContentsMargins(0, 2, 0, 2)
        combo = QComboBox()
        for cmd in TWITCH_COMMANDS:
            combo.addItem(cmd)
        if saved_command == "/marker":
            saved_command = "/marker [username]"
        combo.setCurrentText(saved_command)

        display_hk = (saved_hotkey or "").strip() or "set hotkey..."
        btn_hk = QPushButton(display_hk)
        btn_hk.setCheckable(True)
        btn_hk.clicked.connect(lambda checked, b=btn_hk: self.on_hotkey_btn_clicked(b))

        btn_del = QPushButton("Remove")
        row_lay.addWidget(combo)
        row_lay.addWidget(btn_hk)
        row_lay.addWidget(btn_del)
        row_widget.setLayout(row_lay)
        self.entries_layout.addWidget(row_widget)

        r_data = {"widget": row_widget, "combo": combo, "btn_hk": btn_hk}
        self.rows.append(r_data)
        btn_del.clicked.connect(lambda: self.remove_entry_row(r_data))
        self.main_win.setup_row_key_catcher(btn_hk)

    def on_hotkey_btn_clicked(self, btn):
        if btn.isChecked():
            btn._original_text = btn.text()
            btn._recorded_keys = []
            btn.setText("Press key(s)... (Click to Finish)")
            btn.setStyleSheet("background-color: #3b2d54; color: #ffeb3b; font-weight: bold; padding: 4px; border: 2px solid #9146ff;")
        else:
            btn.setStyleSheet("")
            recorded = getattr(btn, "_recorded_keys", [])
            if recorded:
                btn.setText("+".join(recorded))
            else:
                orig = getattr(btn, "_original_text", "set hotkey...")
                if "Click to Finish" in orig or orig in ("Press key(s)...", "set hotkey..."):
                    btn.setText("set hotkey...")
                else:
                    btn.setText(orig)
            btn._recorded_keys = []
            self.save_macros()

    def remove_entry_row(self, r_data):
        try:
            btn_hk = r_data.get("btn_hk")
            if btn_hk:
                btn_hk.removeEventFilter(self.main_win)
            w = r_data.get("widget")
            if w:
                self.entries_layout.removeWidget(w)
                w.deleteLater()
            if r_data in self.rows:
                self.rows.remove(r_data)
            self.save_macros()
        except Exception as e:
            log_debug("ERROR", f"Error in remove_entry_row: {e}")

    def save_macros(self):
        self.main_win.overlay.twitch_channel = self.txt_channel.text().strip()

        def clean_hk(txt):
            t = (txt or "").replace(" (Click to Finish)", "").strip()
            if t in ("set hotkey...", "Press key(s)...", "Press Keys...", "Press Key..."):
                return ""
            return t

        p_macros = []
        missing_hk_rows = []
        for idx, r in enumerate(self.rows):
            btn_hk = r["btn_hk"]
            # Finalize any active key-recording state before reading
            if btn_hk.isChecked():
                recorded = getattr(btn_hk, "_recorded_keys", [])
                btn_hk.setChecked(False)
                btn_hk.setStyleSheet("")
                if recorded:
                    btn_hk.setText("+".join(recorded))
                else:
                    orig = getattr(btn_hk, "_original_text", "set hotkey...")
                    btn_hk.setText(orig if clean_hk(orig) else "set hotkey...")
                btn_hk._recorded_keys = []

            raw_hk = clean_hk(btn_hk.text())
            norm_hk = normalize_hotkey(raw_hk) if raw_hk else ""
            if norm_hk:
                btn_hk.setText(norm_hk)
                p_macros.append({"command": r["combo"].currentText(), "hotkey": norm_hk})
            else:
                btn_hk.setText("set hotkey...")
                missing_hk_rows.append(idx + 1)

        self.main_win.overlay.twitch_macros = p_macros
        self._syncing_macros = True
        try:
            self.main_win.overlay.rebind_twitch_macros()
        finally:
            self._syncing_macros = False
        self.main_win.overlay.save_settings()

        if hasattr(self, "lbl_save_status"):
            if missing_hk_rows:
                self.lbl_save_status.setStyleSheet("color: #f59e0b; font-weight: bold; margin-left: 8px;")
                self.lbl_save_status.setText(
                    f"Saved {len(p_macros)} macro(s) — row {', '.join(map(str, missing_hk_rows))} has no hotkey set"
                )
            else:
                self.lbl_save_status.setStyleSheet("color: #22c55e; font-weight: bold; margin-left: 8px;")
                self.lbl_save_status.setText(f"✅ Saved {len(p_macros)} Twitch macro(s)!")
            QTimer.singleShot(4000, lambda: self.lbl_save_status.setText("") if hasattr(self, "lbl_save_status") else None)

        if hasattr(self, "btn_save"):
            self.btn_save.setText("✅ Saved!")
            QTimer.singleShot(1800, lambda: self.btn_save.setText("💾 Save Twitch Hotkeys") if hasattr(self, "btn_save") else None)

    def set_role_profile(self, role_profile: str):
        """Relabels Broadcaster Channel to Target Streamer's Channel in Director/Mod mode."""
        if hasattr(self, "lbl_broadcaster_channel") and self.lbl_broadcaster_channel:
            if (role_profile or "streamer").strip().lower() == "director":
                self.lbl_broadcaster_channel.setText("🎯 Target Streamer's Channel:")
            else:
                self.lbl_broadcaster_channel.setText("Broadcaster Channel:")


# ==============================================================================
# TAB 5: SYSTEM TAB (Update checker, Auto-updater, Logs & Diagnostics)
# ==============================================================================
class SystemTab(QWidget):
    def __init__(self, main_win):
        super().__init__()
        self.main_win = main_win
        self.check_worker = None
        self.download_worker = None
        self.latest_tag = None
        self.latest_download_url = None
        self.latest_release_url = None

        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root_lay.addWidget(scroll)

        container = QWidget()
        container.setMinimumWidth(0)
        container.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        scroll.setWidget(container)

        layout = QVBoxLayout(container)
        layout.setSpacing(6)
        layout.setContentsMargins(12, 8, 18, 8)

        # Group 1: Software Updates
        grp_upd = QGroupBox("Application Updates")
        lay_upd = QVBoxLayout(grp_upd)
        lay_upd.setSpacing(5)

        status_box = QHBoxLayout()
        self.lbl_cur_ver = QLabel(f"Installed Version: <b>v{CURRENT_VERSION}</b> <span style='color: #a1a1aa; font-size: 11px;'>(Commit: <code>{get_build_commit()}</code>)</span>")
        self.lbl_cur_ver.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_update_status = QLabel("<span style='color: #a1a1aa;'>Status: Checking...</span>")
        self.lbl_update_status.setTextFormat(Qt.TextFormat.RichText)
        status_box.addWidget(self.lbl_cur_ver)
        status_box.addSpacing(14)
        status_box.addWidget(self.lbl_update_status)
        status_box.addStretch()
        lay_upd.addLayout(status_box)

        btn_upd_box = QHBoxLayout()
        btn_upd_box.setSpacing(10)
        self.btn_check_update = QPushButton("🔄 Check for Updates Now")
        self.btn_check_update.setToolTip("Query GitHub releases API to check if a newer version of Streamer Calyx is available.")
        self.btn_check_update.clicked.connect(self.check_updates_clicked)
        btn_upd_box.addWidget(self.btn_check_update)

        self.btn_view_release = QPushButton("View on GitHub")
        self.btn_view_release.setToolTip("Open the release page on GitHub in your default web browser.")
        self.btn_view_release.clicked.connect(lambda: webbrowser.open(self.latest_release_url or f"https://github.com/{GITHUB_REPO}/releases"))
        btn_upd_box.addWidget(self.btn_view_release)
        lay_upd.addLayout(btn_upd_box)

        # Prominent Download & Install Update Button (shown when update is available)
        self.btn_download_update = QPushButton("🚀 Download && Install Update")
        self.btn_download_update.setObjectName("btn_download_update")
        self.btn_download_update.setToolTip("Download and automatically install the latest update.")
        self.btn_download_update.setStyleSheet("""
            QPushButton#btn_download_update {
                background-color: #2e6930;
                color: #ffffff;
                font-weight: bold;
                border: 1px solid #3d8b40;
                border-radius: 5px;
                min-height: 22px;
                padding: 4px 12px;
            }
            QPushButton#btn_download_update:hover {
                background-color: #38843a;
            }
            QPushButton#btn_download_update:disabled {
                background-color: #202022;
                color: #636366;
                border: 1px solid #2c2c2e;
            }
        """)
        self.btn_download_update.setVisible(False)
        self.btn_download_update.clicked.connect(self.download_update_clicked)
        lay_upd.addWidget(self.btn_download_update)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar { border: 1px solid #303032; border-radius: 4px; text-align: center; height: 18px; }
            QProgressBar::chunk { background-color: #9146ff; border-radius: 3px; }
        """)
        lay_upd.addWidget(self.progress_bar)

        # Update Channel Selection
        chan_row = QHBoxLayout()
        chan_row.setSpacing(10)
        chan_row.addWidget(QLabel("Update Channel:"))
        self.combo_channel = QComboBox()
        self.combo_channel.setToolTip("Select update release channel: Stable (milestones) or Beta (v4.0 early access).")
        self.combo_channel.addItem("Stable (Recommended)", "stable")
        self.combo_channel.addItem("Beta / Early Access (v4.0 Preview)", "beta")
        cur_chan = getattr(self.main_win.overlay, "update_channel", "stable")
        idx_chan = self.combo_channel.findData(cur_chan)
        if idx_chan >= 0:
            self.combo_channel.setCurrentIndex(idx_chan)
        self.combo_channel.currentIndexChanged.connect(self.on_channel_selection_changed)
        chan_row.addWidget(self.combo_channel)

        self.lbl_channel_note = QLabel()
        self._update_channel_description(cur_chan)
        chan_row.addWidget(self.lbl_channel_note)
        chan_row.addStretch()
        lay_upd.addLayout(chan_row)

        # Checkboxes
        self.chk_check_startup = QCheckBox("Check for updates automatically on startup")
        self.chk_check_startup.setToolTip("Automatically check for new releases when Streamer Calyx launches.")
        self.chk_check_startup.setChecked(getattr(self.main_win.overlay, "check_updates_on_startup", True))
        self.chk_check_startup.toggled.connect(self.on_check_startup_toggled)
        lay_upd.addWidget(self.chk_check_startup)

        self.chk_auto_download = QCheckBox("Automatically download and apply updates when available")
        self.chk_auto_download.setToolTip("Automatically download and install updates when detected.")
        self.chk_auto_download.setChecked(getattr(self.main_win.overlay, "auto_update_enabled", False))
        self.chk_auto_download.toggled.connect(self.on_auto_download_toggled)
        lay_upd.addWidget(self.chk_auto_download)

        self.chk_start_on_boot = QCheckBox("Start application automatically on Windows startup")
        self.chk_start_on_boot.setToolTip("Start Streamer Calyx automatically when Windows boots.")
        self.chk_start_on_boot.setChecked(getattr(self.main_win.overlay, "start_on_boot", False))
        self.chk_start_on_boot.toggled.connect(self.on_start_on_boot_toggled)
        lay_upd.addWidget(self.chk_start_on_boot)

        self.chk_auto_launch_broadcast = QCheckBox("Automatically open Streamlabs / OBS Studio on 'Go for Launch' if not running")
        self.chk_auto_launch_broadcast.setToolTip(
            "When enabled, clicking Go for Launch will automatically open Streamlabs Desktop or OBS Studio "
            "without prompting and wait until it is ready before starting the broadcast."
        )
        self.chk_auto_launch_broadcast.setChecked(getattr(self.main_win.overlay, "auto_launch_broadcast_app", False))
        self.chk_auto_launch_broadcast.toggled.connect(self.on_auto_launch_broadcast_toggled)
        lay_upd.addWidget(self.chk_auto_launch_broadcast)

        layout.addWidget(grp_upd)

        # Group 1b: Clip Vault Storage
        grp_vault = QGroupBox("Clip Vault && Replay Buffer Folder")
        lay_vault = QVBoxLayout(grp_vault)
        lay_vault.setSpacing(5)
        vault_row = QHBoxLayout()
        vault_row.addWidget(QLabel("Clip Vault Folder:"))
        self.txt_clip_vault_dir = QLineEdit(getattr(self.main_win.overlay, "clip_vault_dir", "") or "")
        self.txt_clip_vault_dir.setPlaceholderText("Select OBS / Streamlabs Replay Buffer & Clip Vault folder...")
        self.txt_clip_vault_dir.editingFinished.connect(self.on_clip_vault_dir_changed)
        vault_row.addWidget(self.txt_clip_vault_dir, 1)
        self.btn_browse_clip_vault = QPushButton("📂 Browse...")
        self.btn_browse_clip_vault.clicked.connect(self.on_browse_clip_vault)
        vault_row.addWidget(self.btn_browse_clip_vault)
        lay_vault.addLayout(vault_row)

        exe_row = QHBoxLayout()
        exe_row.addWidget(QLabel("OBS / SLOBS Executable:"))
        self.txt_broadcast_exe = QLineEdit(getattr(self.main_win.overlay, "broadcast_app_exe", "") or "")
        self.txt_broadcast_exe.setPlaceholderText("Optional path to Streamlabs Desktop.exe or obs64.exe...")
        self.txt_broadcast_exe.editingFinished.connect(self.on_broadcast_exe_changed)
        exe_row.addWidget(self.txt_broadcast_exe, 1)
        self.btn_browse_broadcast_exe = QPushButton("📂 Browse...")
        self.btn_browse_broadcast_exe.clicked.connect(self.on_browse_broadcast_exe)
        exe_row.addWidget(self.btn_browse_broadcast_exe)
        lay_vault.addLayout(exe_row)

        self.btn_capture_obs_profile = QPushButton("📸 Capture OBS / SLOBS Profile (Scenes, Sources & Hotkeys)")
        self.btn_capture_obs_profile.setToolTip(
            "Snapshots scenes, audio sources, scene items, and hotkeys from OBS/Streamlabs so Calyx can preload them when offline."
        )
        self.btn_capture_obs_profile.clicked.connect(self.on_capture_obs_profile)
        lay_vault.addWidget(self.btn_capture_obs_profile)

        layout.addWidget(grp_vault)

        # Group 1c: Log Filing Cabinet & Retention
        grp_logs = QGroupBox("Log Filing Cabinet && Retention")
        lay_logs = QVBoxLayout(grp_logs)
        lay_logs.setSpacing(6)

        logs_dir_row = QHBoxLayout()
        logs_dir_row.addWidget(QLabel("Logs Root Folder:"))
        self.txt_logs_root_dir = QLineEdit(getattr(self.main_win.overlay, "logs_root_dir", "") or "")
        self.txt_logs_root_dir.setPlaceholderText("Default: %APPDATA%\\StreamerCalyx (stores clip_logs & moments_logs)")
        self.txt_logs_root_dir.editingFinished.connect(self.on_logs_storage_changed)
        logs_dir_row.addWidget(self.txt_logs_root_dir, 1)
        self.btn_browse_logs_root = QPushButton("📂 Browse...")
        self.btn_browse_logs_root.clicked.connect(self.on_browse_logs_root)
        logs_dir_row.addWidget(self.btn_browse_logs_root)
        self.btn_reset_logs_root = QPushButton("↺ Default")
        self.btn_reset_logs_root.clicked.connect(self.on_reset_logs_root)
        logs_dir_row.addWidget(self.btn_reset_logs_root)
        self.btn_open_logs_root = QPushButton("📁 Open")
        self.btn_open_logs_root.clicked.connect(self.on_open_logs_root)
        logs_dir_row.addWidget(self.btn_open_logs_root)
        lay_logs.addLayout(logs_dir_row)

        ret_row = QHBoxLayout()
        ret_row.addWidget(QLabel("Keep logs for (days):"))
        self.spin_log_days = QSpinBox()
        self.spin_log_days.setRange(0, 3650)
        self.spin_log_days.setSpecialValueText("Forever")
        self.spin_log_days.setValue(int(getattr(self.main_win.overlay, "log_retention_days", 0) or 0))
        self.spin_log_days.setToolTip("Automatically delete session log folders older than this many days (0 = keep forever).")
        self.spin_log_days.valueChanged.connect(self.on_logs_storage_changed)
        ret_row.addWidget(self.spin_log_days)

        ret_row.addSpacing(12)
        ret_row.addWidget(QLabel("Max session folders:"))
        self.spin_log_max_sessions = QSpinBox()
        self.spin_log_max_sessions.setRange(0, 1000)
        self.spin_log_max_sessions.setSpecialValueText("Unlimited")
        self.spin_log_max_sessions.setValue(int(getattr(self.main_win.overlay, "log_max_sessions", 0) or 0))
        self.spin_log_max_sessions.setToolTip("Keep at most this many newest session folders per log type (0 = unlimited).")
        self.spin_log_max_sessions.valueChanged.connect(self.on_logs_storage_changed)
        ret_row.addWidget(self.spin_log_max_sessions)
        ret_row.addStretch()

        self.btn_prune_logs_now = QPushButton("🧹 Clean Up Old Logs Now")
        self.btn_prune_logs_now.clicked.connect(self.on_prune_logs_now)
        ret_row.addWidget(self.btn_prune_logs_now)
        lay_logs.addLayout(ret_row)

        layout.addWidget(grp_logs)

        # Group 2: Appearance & Theme
        grp_theme = QGroupBox("Interface Appearance && Theme")
        lay_theme = QVBoxLayout(grp_theme)
        lay_theme.setSpacing(5)

        theme_row = QHBoxLayout()
        theme_row.setSpacing(10)
        theme_row.addWidget(QLabel("Interface Theme:"))
        self.combo_theme = QComboBox()
        self.combo_theme.setToolTip("Select the application visual theme: Auto (Windows system), Dark Zinc, or Light.")
        self.combo_theme.addItem("Auto (Match Windows Theme)", "system")
        self.combo_theme.addItem("Dark Theme", "dark")
        self.combo_theme.addItem("Light Theme", "light")

        cur_pref = getattr(self.main_win.overlay, "theme_preference", "system")
        idx = self.combo_theme.findData(cur_pref)
        if idx >= 0:
            self.combo_theme.setCurrentIndex(idx)
        self.combo_theme.currentIndexChanged.connect(self.on_theme_selection_changed)
        theme_row.addWidget(self.combo_theme)

        self.lbl_theme_info = QLabel()
        theme_row.addWidget(self.lbl_theme_info)
        theme_row.addStretch()
        lay_theme.addLayout(theme_row)
        layout.addWidget(grp_theme)

        # Group 3: Diagnostic Telemetry & Beta Policy
        grp_beta = QGroupBox("Diagnostic Telemetry && Beta Policy")
        lay_beta = QVBoxLayout(grp_beta)
        lay_beta.setSpacing(6)

        if is_beta_build():
            card_notice = QFrame()
            card_notice.setStyleSheet("background-color: #18181b; border: 1px solid #3f3f46; border-radius: 6px; padding: 8px;")
            lay_card = QVBoxLayout(card_notice)
            lbl_notice_title = QLabel("🛠️  <b>Beta Channel Testing Mode Active</b>")
            lbl_notice_title.setStyleSheet("color: #a970ff; font-size: 12px; font-weight: bold;")
            lbl_notice_desc = QLabel(
                "Diagnostic debugging is automatically locked <b>ON</b> during Beta releases to ensure crash "
                "reports and session logs are available for troubleshooting. Daily logs are retained locally "
                "for up to 7 days in <code>%APPDATA%\\StreamerCalyx\\logs</code> and automatically pruned."
            )
            lbl_notice_desc.setWordWrap(True)
            lbl_notice_desc.setTextFormat(Qt.TextFormat.RichText)
            lbl_notice_desc.setStyleSheet("color: #adadb8; font-size: 11px;")
            lay_card.addWidget(lbl_notice_title)
            lay_card.addWidget(lbl_notice_desc)
            lay_beta.addWidget(card_notice)

            self.btn_view_beta_policy = QPushButton("📋 View Privacy & Telemetry Policy Disclosure...")
            self.btn_view_beta_policy.setToolTip("Read the complete transparency disclosure of collected diagnostics.")
            self.btn_view_beta_policy.setStyleSheet("background-color: #27272a; color: #efeff1; border: 1px solid #3f3f46; padding: 5px 12px; border-radius: 4px; font-size: 11px;")
            self.btn_view_beta_policy.clicked.connect(self._show_telemetry_policy)
            lay_beta.addWidget(self.btn_view_beta_policy)
        else:
            self.chk_debug = QCheckBox("Enable Extended Session Diagnostics & Local Telemetry")
            self.chk_debug.setChecked(getattr(self.main_win.overlay, "debug_mode", False))
            self.chk_debug.toggled.connect(self.on_debug_toggled)
            self.chk_debug.setToolTip("Logs local operational actions and telemetry to assist in troubleshooting. Never sends data externally or logs keystrokes.")
            lay_beta.addWidget(self.chk_debug)

        # Quick navigation link to dedicated Logs tab and About tab
        row_jump = QHBoxLayout()
        btn_jump_logs = QPushButton("📑 Open Live Logs & Diagnostics Suite →")
        btn_jump_logs.setToolTip("Switch to the dedicated Logs & Diagnostics tab to inspect active logs, run audio diagnostics, or report bugs.")
        btn_jump_logs.setStyleSheet("QPushButton { background-color: #27272a; color: #38bdf8; border: 1px solid #0284c7; padding: 6px 12px; border-radius: 4px; font-size: 11px; font-weight: bold; }")
        btn_jump_logs.clicked.connect(lambda: self.main_win.set_view_index(12))
        row_jump.addWidget(btn_jump_logs)

        btn_jump_about = QPushButton("🌸 About Streamer Calyx →")
        btn_jump_about.setToolTip("View botanical lore, build specifications, and development ledger.")
        btn_jump_about.setStyleSheet("QPushButton { background-color: #27272a; color: #efeff1; border: 1px solid #3f3f46; padding: 6px 12px; border-radius: 4px; font-size: 11px; }")
        btn_jump_about.clicked.connect(lambda: self.main_win.set_view_index(13))
        row_jump.addWidget(btn_jump_about)
        lay_beta.addLayout(row_jump)

        row_jump2 = QHBoxLayout()
        btn_rerun_wizard = QPushButton("🚀 Re-run Setup Wizard")
        btn_rerun_wizard.setToolTip("Launch the interactive onboarding wizard to re-configure broadcast mode, monitor, audio, and OBS/SLOBS.")
        btn_rerun_wizard.setStyleSheet("QPushButton { background-color: #9146ff; color: #ffffff; border: none; padding: 6px 12px; border-radius: 4px; font-size: 11px; font-weight: bold; }")
        btn_rerun_wizard.clicked.connect(lambda: SetupWizardDialog(self.main_win).exec())
        row_jump2.addWidget(btn_rerun_wizard)

        self.btn_toggle_hidden_tabs = QPushButton("🔓 Unlock All Tabs")
        self.btn_toggle_hidden_tabs.setToolTip("Temporarily show all role-hidden tabs without changing your active role profile.")
        self.btn_toggle_hidden_tabs.setStyleSheet("QPushButton { background-color: #27272a; color: #efeff1; border: 1px solid #3f3f46; padding: 6px 12px; border-radius: 4px; font-size: 11px; }")
        self.btn_toggle_hidden_tabs.clicked.connect(self._toggle_unlock_all_tabs)
        row_jump2.addWidget(self.btn_toggle_hidden_tabs)
        lay_beta.addLayout(row_jump2)

        layout.addWidget(grp_beta)

        # Group: Adaptive Tuning (Local Preferences — embedded inside System tab, no extra sidebar tab)
        grp_tuning = QGroupBox("🎛️ Adaptive Tuning (Local Preferences)")
        lay_tuning = QVBoxLayout(grp_tuning)
        lay_tuning.setSpacing(6)
        lbl_tuning_note = QLabel(
            "Tracks your Auto-Clip &amp; De-Orbit adjustments strictly on this PC (<code>adaptive_tuning.db</code>) "
            "to remember preferred thresholds. Nothing is sent to the cloud, and you can pin or reset any preference anytime."
        )
        lbl_tuning_note.setWordWrap(True)
        lbl_tuning_note.setStyleSheet("font-size: 11px; opacity: 0.85;")
        lay_tuning.addWidget(lbl_tuning_note)

        self.btn_toggle_tuning = QPushButton("Show Adaptive Tuning Details ▾")
        self.btn_toggle_tuning.setCheckable(True)
        self.btn_toggle_tuning.setChecked(False)
        lay_tuning.addWidget(self.btn_toggle_tuning)

        from brain_tab import AgentBrainTab
        brain_eng = getattr(self.main_win.overlay, "brain_telemetry", None)
        if brain_eng is None:
            from brain_telemetry import BrainTelemetry
            brain_eng = BrainTelemetry()
            if self.main_win.overlay is not None:
                self.main_win.overlay.brain_telemetry = brain_eng
        self.panel_adaptive_tuning = AgentBrainTab(self.main_win, brain_eng)
        self.panel_adaptive_tuning.setMinimumHeight(340)
        self.panel_adaptive_tuning.setVisible(False)
        lay_tuning.addWidget(self.panel_adaptive_tuning)

        def _toggle_tuning(checked):
            self.panel_adaptive_tuning.setVisible(bool(checked))
            self.btn_toggle_tuning.setText(
                "Hide Adaptive Tuning Details ▴" if checked else "Show Adaptive Tuning Details ▾"
            )
            if checked:
                self.panel_adaptive_tuning.refresh_dashboard()

        self.btn_toggle_tuning.toggled.connect(_toggle_tuning)
        layout.addWidget(grp_tuning)

        layout.addStretch()

        self.refresh_theme_labels(theme_manager.get_effective_theme(getattr(self.main_win.overlay, "theme_preference", "system")))

        # Trigger passive update check on tab creation
        self.check_updates_silently()

    def _toggle_unlock_all_tabs(self):
        ov = getattr(self.main_win, "overlay", None)
        if not ov:
            return
        cur = list(getattr(ov, "unlocked_tab_overrides", []) or [])
        if cur:
            ov.unlocked_tab_overrides = []
            self.btn_toggle_hidden_tabs.setText("🔓 Unlock All Tabs")
        else:
            ov.unlocked_tab_overrides = list(PAGE_TITLES.keys())
            self.btn_toggle_hidden_tabs.setText("🔒 Restore Role Hiding")
        if hasattr(ov, "save_settings"):
            ov.save_settings()
        if hasattr(self.main_win, "update_role_profile_state"):
            self.main_win.update_role_profile_state()

    def on_theme_selection_changed(self, idx):
        val = self.combo_theme.currentData()
        self.main_win.overlay.theme_preference = val
        self.main_win.overlay.save_settings()
        self.main_win.refresh_theme()

    def on_channel_selection_changed(self, idx):
        val = self.combo_channel.currentData()
        self.main_win.overlay.update_channel = val
        self.main_win.overlay.save_settings()
        self._update_channel_description(val)
        self.main_win.refresh_theme()
        chan_title = "Beta / Early Access" if val == "beta" else "Stable"
        self.lbl_update_status.setText(f"<span style='color: #eab308;'>Switched to <b>{chan_title}</b> • Checking GitHub...</span>")
        self.check_updates_silently()

    def _update_channel_description(self, chan):
        if not hasattr(self, "lbl_channel_note") or not self.lbl_channel_note:
            return
        if chan == "beta":
            self.lbl_channel_note.setText(
                "<span style='color: #eab308; font-size: 11px;'>● Preview builds && v4.0 beta features</span>"
            )
        else:
            self.lbl_channel_note.setText(
                "<span style='color: #71717a; font-size: 11px;'>● Official milestone releases</span>"
            )

    def open_bug_report_dialog(self):
        dlg = BugReportDialog(self, self.main_win.overlay)
        dlg.exec()

    def open_audio_diagnostics_dialog(self):
        from audio_diagnostics import AudioDiagnosticsDialog
        engine = getattr(self.main_win.overlay, "auto_clip_engine", None)
        dlg = AudioDiagnosticsDialog(self, overlay_app=self.main_win.overlay, engine=engine)
        dlg.exec()

    def refresh_theme_labels(self, effective):
        sec_color = theme_manager.get_secondary_text_color(effective)
        tert_color = theme_manager.get_tertiary_text_color(effective)
        active_os = theme_manager.detect_system_theme().capitalize()
        pref = getattr(self.main_win.overlay, "theme_preference", "system")
        if pref == "system":
            self.lbl_theme_info.setText(f"<span style='color: {sec_color}; font-size: 11px;'>● Matching Windows (<b>{active_os} Mode</b>)</span>")
        elif pref == "dark":
            self.lbl_theme_info.setText(f"<span style='color: {sec_color}; font-size: 11px;'>● <b>Dark Theme</b></span>")
        else:
            self.lbl_theme_info.setText(f"<span style='color: {sec_color}; font-size: 11px;'>● <b>Light Theme</b></span>")

        if hasattr(self, "btn_audio_diag"):
            if effective == "light":
                self.btn_audio_diag.setStyleSheet("""
                    QPushButton#btn_audio_diag {
                        background-color: #e0f2fe;
                        color: #0369a1;
                        border: 1px solid #7dd3fc;
                        border-radius: 5px;
                        font-weight: 600;
                        padding: 4px 12px;
                        min-height: 20px;
                    }
                    QPushButton#btn_audio_diag:hover {
                        background-color: #bae6fd;
                    }
                """)
            else:
                self.btn_audio_diag.setStyleSheet("""
                    QPushButton#btn_audio_diag {
                        background-color: #0c4a6e;
                        color: #e0f2fe;
                        border: 1px solid #0284c7;
                        border-radius: 5px;
                        font-weight: 600;
                        padding: 4px 12px;
                        min-height: 20px;
                    }
                    QPushButton#btn_audio_diag:hover {
                        background-color: #075985;
                    }
                """)

        if hasattr(self, "btn_bug_report"):
            if effective == "light":
                self.btn_bug_report.setStyleSheet("""
                    QPushButton#btn_bug_report {
                        background-color: #f3e8ff;
                        color: #6b21a8;
                        border: 1px solid #c084fc;
                        border-radius: 5px;
                        font-weight: 600;
                        padding: 4px 12px;
                        min-height: 20px;
                    }
                    QPushButton#btn_bug_report:hover {
                        background-color: #e9d5ff;
                    }
                """)
            else:
                self.btn_bug_report.setStyleSheet("""
                    QPushButton#btn_bug_report {
                        background-color: #2b1f40;
                        color: #e9d5ff;
                        border: 1px solid #7c3aed;
                        border-radius: 5px;
                        font-weight: 600;
                        padding: 4px 12px;
                        min-height: 20px;
                    }
                    QPushButton#btn_bug_report:hover {
                        background-color: #3b2d54;
                    }
                """)

        if hasattr(self, "lbl_about_txt") and self.lbl_about_txt:
            self.lbl_about_txt.setText(
                f"<b>Streamer Calyx</b> – Version {CURRENT_VERSION} <span style='font-weight: normal; color: {tert_color};'>(Commit: <code>{get_build_commit()}</code>)</span><br>"
                "Created by <b>ThaWizanator</b> • <a href='https://twitch.tv/thawizanator' style='color: #9146ff;'>twitch.tv/thawizanator</a><br>"
                f"<span style='color: {tert_color};'>Licensed under the MIT License • Standalone Authenticode Signed</span>"
            )

    def check_updates_silently(self):
        chan = getattr(self.main_win.overlay, "update_channel", "stable")
        self.check_worker = UpdateCheckWorker(CURRENT_VERSION, channel=chan)
        self.check_worker.update_available.connect(self.on_update_found)
        self.check_worker.up_to_date.connect(self.on_up_to_date)
        self.check_worker.check_error.connect(self.on_check_error)
        self.check_worker.start()

    def check_updates_clicked(self):
        self.btn_check_update.setEnabled(False)
        chan = getattr(self.main_win.overlay, "update_channel", "stable")
        chan_title = "Beta / Early Access" if chan == "beta" else "Stable"
        self.lbl_update_status.setText(f"<span style='color: #a1a1aa;'>Checking GitHub releases ({chan_title})...</span>")
        self.check_worker = UpdateCheckWorker(CURRENT_VERSION, channel=chan)
        self.check_worker.update_available.connect(self.on_update_found_interactive)
        self.check_worker.up_to_date.connect(self.on_up_to_date_interactive)
        self.check_worker.check_error.connect(self.on_check_error_interactive)
        self.check_worker.start()

    def on_update_found(self, latest_tag, release_url, download_url, notes):
        self.latest_tag = latest_tag
        self.latest_download_url = download_url
        self.latest_release_url = release_url
        self.lbl_update_status.setText(f"<span style='color: #57F287; font-weight: bold;'>🎉 Update Available: {latest_tag}!</span>")
        if download_url:
            self.btn_download_update.setText(f"🚀 Download && Install Update ({latest_tag})")
            self.btn_download_update.setVisible(True)
            self.btn_download_update.setEnabled(True)

    def on_up_to_date(self, current_ver, latest_tag=""):
        chan = getattr(self.main_win.overlay, "update_channel", "stable")
        cur_v_str = f"v{current_ver}" if not str(current_ver).startswith("v") else str(current_ver)
        latest_str = f"v{latest_tag}" if (latest_tag and not str(latest_tag).startswith("v")) else str(latest_tag)

        if chan == "beta":
            disp = latest_str or cur_v_str
            self.lbl_update_status.setText(f"<span style='color: #eab308; font-weight: bold;'>✔️ Up to date on Beta ({disp})</span>")
        else:
            # Stable channel
            is_preview = any(k in cur_v_str.lower() for k in ["beta", "rc", "alpha", "dev"])
            if is_preview:
                if latest_str:
                    self.lbl_update_status.setText(
                        f"<span style='color: #43b581; font-weight: bold;'>✔️ Latest Stable: {latest_str}</span> "
                        f"<span style='color: #a1a1aa; font-size: 11px;'>(Installed: {cur_v_str})</span>"
                    )
                else:
                    self.lbl_update_status.setText(
                        f"<span style='color: #43b581; font-weight: bold;'>✔️ Up to date on Stable</span> "
                        f"<span style='color: #a1a1aa; font-size: 11px;'>(Installed: {cur_v_str})</span>"
                    )
            else:
                disp = latest_str or cur_v_str
                self.lbl_update_status.setText(f"<span style='color: #43b581; font-weight: bold;'>✔️ Up to date on Stable ({disp})</span>")
        self.btn_download_update.setVisible(False)
        self.btn_download_update.setEnabled(False)

    def on_check_error(self, err_str):
        self.lbl_update_status.setText("<span style='color: #a1a1aa;'>Could not connect to update server</span>")
        self.btn_download_update.setVisible(False)
        self.btn_download_update.setEnabled(False)

    def on_update_found_interactive(self, latest_tag, release_url, download_url, notes):
        self.btn_check_update.setEnabled(True)
        self.on_update_found(latest_tag, release_url, download_url, notes)
        msg = QMessageBox(self)
        msg.setWindowTitle("Update Available")
        msg.setWindowIcon(get_app_icon())
        theme_manager.apply_theme_to_window(msg, getattr(self.main_win.overlay, "theme_preference", "system"))
        msg.setText(
            f"<b>A new version of Streamer Calyx is available!</b><br><br>"
            f"Current version: <b>{get_full_version_string()}</b><br>"
            f"Latest version: <b>{latest_tag}</b><br><br>"
            f"Would you like to download and install this update now?"
        )
        msg.setTextFormat(Qt.TextFormat.RichText)
        btn_yes = msg.addButton("Download Now", QMessageBox.ButtonRole.AcceptRole)
        msg.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(btn_yes)
        msg.exec()
        if msg.clickedButton() == btn_yes and download_url:
            self.download_update_clicked()

    def on_up_to_date_interactive(self, current_ver, latest_tag=""):
        self.btn_check_update.setEnabled(True)
        self.on_up_to_date(current_ver, latest_tag)
        chan = getattr(self.main_win.overlay, "update_channel", "stable")
        chan_title = "Beta / Early Access" if chan == "beta" else "Stable"
        cur_v_str = f"v{current_ver}" if not str(current_ver).startswith("v") else str(current_ver)
        latest_str = f"v{latest_tag}" if (latest_tag and not str(latest_tag).startswith("v")) else str(latest_tag)

        msg = QMessageBox(self)
        msg.setWindowTitle("Update Check Complete")
        msg.setWindowIcon(get_app_icon())
        theme_manager.apply_theme_to_window(msg, getattr(self.main_win.overlay, "theme_preference", "system"))

        details_html = f"• <b>Active Channel:</b> {chan_title}<br>"
        if latest_str:
            details_html += f"• <b>Latest Release on {chan_title}:</b> <b>{latest_str}</b><br>"
        details_html += f"• <b>Installed Version:</b> {get_clickable_version_html()}<br><br>"

        is_preview = any(k in cur_v_str.lower() for k in ["beta", "rc", "alpha", "dev"])
        if chan != "beta" and is_preview:
            note_html = f"<i>You are currently running a preview build ({cur_v_str}). The latest release on the official stable channel is <b>{latest_str or 'v2.5.2'}</b>. There are no newer stable releases.</i>"
        else:
            note_html = f"<i>Successfully connected to GitHub releases. There are currently no newer releases available on the {chan_title.lower()} channel.</i>"

        msg.setText(
            f"<b>Streamer Calyx is up to date!</b><br><br>"
            f"{details_html}"
            f"{note_html}"
        )
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg.exec()

    def on_check_error_interactive(self, err_str):
        self.btn_check_update.setEnabled(True)
        self.on_check_error(err_str)
        msg = QMessageBox(self)
        msg.setWindowTitle("Update Check Error")
        msg.setWindowIcon(get_app_icon())
        theme_manager.apply_theme_to_window(msg, getattr(self.main_win.overlay, "theme_preference", "system"))
        msg.setText(f"<b>Unable to check for updates:</b><br><br>{err_str}")
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg.exec()

    def download_update_clicked(self):
        if not self.latest_download_url:
            if self.latest_release_url:
                webbrowser.open(self.latest_release_url)
            return

        app_dir = getattr(self.main_win.overlay, "app_dir", None) or os.path.dirname(os.path.abspath(__file__))
        temp_exe = os.path.join(app_dir, f"StreamerCalyx_new_{self.latest_tag}.exe")

        self.btn_download_update.setEnabled(False)
        self.btn_check_update.setEnabled(False)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(True)

        self.download_worker = DownloadWorker(self.latest_download_url, temp_exe)
        self.download_worker.progress.connect(self.progress_bar.setValue)
        self.download_worker.finished.connect(self.on_download_finished)
        self.download_worker.error.connect(self.on_download_error)
        self.download_worker.start()

    def on_download_finished(self, downloaded_path):
        self.progress_bar.setVisible(False)
        self.btn_download_update.setEnabled(True)
        self.btn_check_update.setEnabled(True)

        res = QMessageBox.question(
            self,
            "Update Ready",
            f"<b>Update downloaded successfully!</b><br><br>"
            f"The application needs to restart to apply <b>{self.latest_tag}</b>.<br><br>"
            f"Restart now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if res == QMessageBox.StandardButton.Yes:
            ok, msg = apply_update_and_restart(downloaded_path)
            if ok:
                if hasattr(self.main_win.overlay, "close_application"):
                    self.main_win.overlay.close_application()
                else:
                    QApplication.quit()
            else:
                QMessageBox.information(
                    self, 
                    "Update Note", 
                    f"{msg}\n\nDownloaded update saved to:\n{downloaded_path}"
                )

    def on_download_error(self, err_str):
        self.progress_bar.setVisible(False)
        self.btn_download_update.setEnabled(True)
        self.btn_check_update.setEnabled(True)
        QMessageBox.critical(self, "Download Failed", f"Failed to download update:\n\n{err_str}")

    def on_check_startup_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_update_settings"):
            self.main_win.overlay.set_update_settings(check_on_startup=checked)

    def on_auto_download_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_update_settings"):
            self.main_win.overlay.set_update_settings(auto_update=checked)

    def on_start_on_boot_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_start_on_boot"):
            self.main_win.overlay.set_start_on_boot(checked)

    def on_auto_launch_broadcast_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_auto_launch_broadcast_app"):
            self.main_win.overlay.set_auto_launch_broadcast_app(checked)
        elif self.main_win.overlay:
            self.main_win.overlay.auto_launch_broadcast_app = bool(checked)
            if hasattr(self.main_win.overlay, "save_settings"):
                self.main_win.overlay.save_settings()

    def on_browse_logs_root(self):
        d = QFileDialog.getExistingDirectory(
            self, "Select Log Filing Cabinet Folder", self.txt_logs_root_dir.text().strip()
        )
        if d:
            self.txt_logs_root_dir.setText(d)
            self.on_logs_storage_changed()

    def on_reset_logs_root(self):
        self.txt_logs_root_dir.setText("")
        self.on_logs_storage_changed()

    def on_open_logs_root(self):
        ov = self.main_win.overlay
        base = self.txt_logs_root_dir.text().strip() or (
            getattr(ov, "app_dir", "") if ov else os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "StreamerCalyx")
        )
        if not base:
            base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "StreamerCalyx")
        os.makedirs(base, exist_ok=True)
        try:
            os.startfile(base)
        except Exception:
            pass

    def on_logs_storage_changed(self):
        ov = self.main_win.overlay
        if not ov:
            return
        ov.logs_root_dir = self.txt_logs_root_dir.text().strip()
        ov.log_retention_days = int(self.spin_log_days.value())
        ov.log_max_sessions = int(self.spin_log_max_sessions.value())
        if hasattr(ov, "apply_log_storage_settings"):
            ov.apply_log_storage_settings(save=True)
        elif hasattr(ov, "save_settings"):
            ov.save_settings()

    def on_prune_logs_now(self):
        ov = self.main_win.overlay
        if not ov:
            return
        days = int(self.spin_log_days.value())
        cap = int(self.spin_log_max_sessions.value())
        if days <= 0 and cap <= 0:
            QMessageBox.information(
                self, "No Retention Limit Set",
                "Set 'Keep logs for (days)' and/or 'Max session folders' above 0 first."
            )
            return
        removed = 0
        ac = getattr(ov, "auto_clip_engine", None)
        if ac and hasattr(ac, "prune_old_session_logs"):
            removed += ac.prune_old_session_logs(days, cap)
        ml = getattr(ov, "moments_logger", None)
        if ml and hasattr(ml, "prune_old_session_logs"):
            removed += ml.prune_old_session_logs(days, cap)
        QMessageBox.information(
            self, "Log Cleanup Complete",
            f"Removed {removed} old session folder(s)." if removed else "No old session folders needed cleanup."
        )

    def on_browse_clip_vault(self):
        d = QFileDialog.getExistingDirectory(
            self, "Select Clip Vault / Replay Buffer Folder", self.txt_clip_vault_dir.text().strip()
        )
        if d:
            self.txt_clip_vault_dir.setText(d)
            self.on_clip_vault_dir_changed()

    def on_clip_vault_dir_changed(self):
        d = self.txt_clip_vault_dir.text().strip()
        if hasattr(self.main_win.overlay, "set_clip_vault_dir"):
            self.main_win.overlay.set_clip_vault_dir(d, save=True)
        elif self.main_win.overlay:
            self.main_win.overlay.clip_vault_dir = d
            if hasattr(self.main_win.overlay, "save_settings"):
                self.main_win.overlay.save_settings()

    def on_browse_broadcast_exe(self):
        p, _ = QFileDialog.getOpenFileName(
            self,
            "Select OBS Studio or Streamlabs Desktop Executable",
            self.txt_broadcast_exe.text().strip(),
            "Executables (*.exe);;All Files (*)",
        )
        if p:
            self.txt_broadcast_exe.setText(p)
            self.on_broadcast_exe_changed()

    def on_broadcast_exe_changed(self):
        p = self.txt_broadcast_exe.text().strip()
        if self.main_win.overlay:
            self.main_win.overlay.broadcast_app_exe = p
            if hasattr(self.main_win.overlay, "save_settings"):
                self.main_win.overlay.save_settings()

    def on_capture_obs_profile(self):
        from streamlabs_client import get_streamlabs_client
        sc = get_streamlabs_client()
        if not sc or not sc.is_connected():
            QMessageBox.warning(
                self,
                "OBS / Streamlabs Not Connected",
                "Please open and connect OBS / Streamlabs Desktop first before capturing its profile.",
            )
            return
        if hasattr(sc, "capture_and_save_profile"):
            ok, msg, _ = sc.capture_and_save_profile()
            if ok:
                if hasattr(self.main_win, "tab_launch") and hasattr(self.main_win.tab_launch, "_refresh_launch_scene_dropdown"):
                    self.main_win.tab_launch._refresh_launch_scene_dropdown()
                QMessageBox.information(self, "Profile Captured", msg)
            else:
                QMessageBox.warning(self, "Capture Failed", msg)

    def on_debug_toggled(self, checked):
        if hasattr(self.main_win.overlay, "set_debug_mode"):
            self.main_win.overlay.set_debug_mode(checked)

    def open_debug_log(self):
        if hasattr(self.main_win.overlay, "open_debug_log"):
            self.main_win.overlay.open_debug_log()

    def open_crash_log(self):
        if hasattr(self.main_win.overlay, "open_crash_log"):
            self.main_win.overlay.open_crash_log()

    def open_appdata_folder(self):
        try:
            from main import APP_DIR
            os.startfile(APP_DIR)
        except Exception:
            try:
                os.startfile(os.path.dirname(os.path.abspath(__file__)))
            except Exception:
                pass

    def _show_telemetry_policy(self):
        if hasattr(self.main_win.overlay, "show_beta_telemetry_dialog"):
            self.main_win.overlay.show_beta_telemetry_dialog(force=True)
        else:
            try:
                from beta_telemetry_dialog import BetaTelemetryDialog
                dlg = BetaTelemetryDialog(self, overlay=self.main_win.overlay, force_view=True)
                dlg.exec()
            except Exception as e:
                log_debug("SETTINGS", f"Could not open telemetry dialog: {e}")



# ==============================================================================
# ==============================================================================
# MAIN SETTINGS CONTAINER (Modern Left Sidebar Layout - v3.0 Architecture)
# ==============================================================================

class TabsAdapter:
    """Compatibility adapter emulating QTabWidget interface for external callers."""
    def __init__(self, win):
        self.win = win

    def setCurrentIndex(self, idx):
        self.win.set_view_index(idx)

    def currentIndex(self):
        return self.win.stacked_pages.currentIndex()

    def count(self):
        return self.win.stacked_pages.count()

    def currentWidget(self):
        return self.win.stacked_pages.currentWidget()

    def widget(self, idx):
        return self.win.stacked_pages.widget(idx)

    def setStyleSheet(self, style):
        pass


PAGE_TITLES = {
    0: "🏠  Main & Streaming Mode",
    1: "🖥️  Multi-Monitor Configuration",
    2: "🎨  Alert Overlay Styles & Effects",
    3: "🟣  Twitch Channel & Macro Hotkeys",
    4: "⚙️  System Diagnostics & Settings",
    5: "⏱️  Chronos Live Stream Timers",
    6: "📜  Rotating Text & Trivia Cycler",
    7: "🎬  Stream Director Panel",
    8: "🎮  Unified Hotkeys & Peripherals",
    9: "🔊  Soundboard & Audio Cues",
    10: "🎙️  Auto-Clip & Stream Markers",
    11: "🚀  Stream Launchpad & Mission Control",
    12: "📑  Logs & Diagnostics Suite",
    13: "🌸  About Streamer Calyx",
    14: "🎧  Audio Devices & Routing",
    15: "🌐  Multi-Platform Broadcast Gateway",
    16: "🧩  Plugins & Add-ons",
    17: "❓  Help & Documentation"
}

SIDEBAR_CATEGORIES = [
    ("mission", "MISSION CONTROL", [
        (11, "🚀  Launchpad", "btn_nav_launch"),
        (0, "🏠  Main", "btn_nav_main"),
    ]),
    ("overlay", "OVERLAY & VISUALS", [
        (2, "🎨  Alert Overlay", "btn_nav_alert"),
    ]),
    ("audio", "AUDIO & SPEECH", [
        (14, "🎧  Audio & Routing", "btn_nav_audio"),
        (9, "🔊  Soundboard", "btn_nav_soundboard"),
        (10, "🎙️  Auto-Clip/Markers", "btn_nav_autoclip"),
    ]),
    ("tools", "STREAM TOOLS", [
        (3, "🌐  Platform Macros", "btn_nav_twitch"),
        (5, "⏱️  Chronos Timers", "btn_nav_chronos"),
        (6, "📜  Rotating Text", "btn_nav_trivia"),
        (7, "🎬  Stream Director", "btn_nav_director"),
    ]),
    ("plugins", "PLUGINS", []),
    ("system", "SYSTEM & SETTINGS", [
        (1, "🖥️  Monitor Setup", "btn_nav_monitor"),
        (8, "🎮  Hotkeys && Peripherals", "btn_nav_hotkeys"),
        (15, "🌐  Multi-Platform", "btn_nav_gateway"),
        (16, "🧩  Plugins && Add-ons", "btn_nav_plugins"),
        (4, "⚙️  System", "btn_nav_system"),
        (12, "📑  Logs", "btn_nav_logs"),
        (17, "❓  Help", "btn_nav_help"),
        (13, "🌸  About", "btn_nav_about"),
    ]),
]

SIDEBAR_NAV_ORDER = [
    page_idx
    for _, _, items in SIDEBAR_CATEGORIES
    for page_idx, _, _ in items
]


class SettingsWindow(QWidget):
    def __init__(self, overlay_app):
        super().__init__()
        self.overlay = overlay_app
        self.setObjectName("SettingsWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle(f"Streamer Calyx - Streamer Hub ({get_full_version_string()})")
        self.is_sidebar_collapsed = getattr(self.overlay, "sidebar_collapsed", False)
        self._collapsed_categories = set(getattr(self.overlay, "collapsed_categories", []) or [])
        self._cat_containers = {}
        self._cat_headers = {}
        self._screen_signal_connected = False
        self._last_applied_theme_state = None
        self._taskbar_icon_applied = False

        init_width = 645 if self.is_sidebar_collapsed else 860
        self.setMinimumSize(540 if self.is_sidebar_collapsed else 740, 500)
        self.resize(init_width, 640)
        self.setWindowIcon(get_app_icon())
        self._apply_win32_taskbar_icon()

        # Install Shift+Right-Click Context Help Filter
        app_inst = QApplication.instance()
        if app_inst is not None:
            self.context_help_filter = ContextHelpFilter(self)
            app_inst.installEventFilter(self.context_help_filter)

        # Root Horizontal Layout (Sidebar + Content Area)
        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ------------------ LEFT SIDEBAR ------------------
        self.sidebar_widget = QWidget()
        self.sidebar_widget.setObjectName("sidebarContainer")
        self.sidebar_widget.setFixedWidth(215)
        sidebar_layout = QVBoxLayout(self.sidebar_widget)
        sidebar_layout.setContentsMargins(10, 12, 10, 12)
        sidebar_layout.setSpacing(4)

        # App Brand Header + 1-Click Role Switcher Pill
        lbl_brand = QLabel("<b>Streamer Calyx</b>")
        lbl_brand.setObjectName("sidebarBrand")
        sidebar_layout.addWidget(lbl_brand)

        self.role_menu = self._build_role_menu()
        self.btn_role_pill = QPushButton("🎙️ Streamer ▾")
        self.btn_role_pill.setObjectName("btnRolePill")
        self.btn_role_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_role_pill.setToolTip("Switch your active Role Profile (Live Streamer, Content Creator, Director/Mod, or Hybrid)")
        self.btn_role_pill.setMenu(self.role_menu)
        sidebar_layout.addWidget(self.btn_role_pill)
        sidebar_layout.addSpacing(4)

        # Scrollable category container so all 15+ tabs remain accessible on compact screens
        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        nav_container = QWidget()
        nav_container.setStyleSheet("background: transparent;")
        nav_layout = QVBoxLayout(nav_container)
        nav_layout.setContentsMargins(0, 0, 2, 0)
        nav_layout.setSpacing(1)

        # Exclusive navigation button group
        self.nav_button_group = QButtonGroup(self)
        self.nav_button_group.setExclusive(True)

        for cat_id, cat_label, items in SIDEBAR_CATEGORIES:
            is_cat_collapsed = cat_id in self._collapsed_categories
            arrow = "▶" if is_cat_collapsed else "▼"
            disp_cat_label = cat_label.replace("&", "&&")
            hdr_btn = QPushButton(f"{arrow}  {disp_cat_label}")
            hdr_btn.setObjectName("navCatLabel")
            hdr_btn.setFlat(True)
            hdr_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            hdr_btn.setStyleSheet(
                "QPushButton#navCatLabel { text-align: left; border: none; background: transparent; "
                "font-size: 10px; font-weight: bold; padding: 4px 4px 2px 4px; }"
            )
            hdr_btn.setToolTip(f"Click to expand or collapse the {cat_label} category.")
            hdr_btn.clicked.connect(lambda checked=False, cid=cat_id: self._toggle_sidebar_category(cid))
            nav_layout.addWidget(hdr_btn)
            self._cat_headers[cat_id] = (hdr_btn, cat_label)

            cat_box = QWidget()
            cat_box_lay = QVBoxLayout(cat_box)
            cat_box_lay.setContentsMargins(0, 0, 0, 2)
            cat_box_lay.setSpacing(1)
            for page_idx, btn_label, attr_name in items:
                btn = self._create_nav_btn(btn_label, page_idx)
                setattr(self, attr_name, btn)
                cat_box_lay.addWidget(btn)
            cat_box.setVisible(not is_cat_collapsed)
            nav_layout.addWidget(cat_box)
            self._cat_containers[cat_id] = cat_box

        nav_layout.addStretch()
        nav_scroll.setWidget(nav_container)
        sidebar_layout.addWidget(nav_scroll, 1)

        # Sidebar Footer
        self.lbl_channel_badge = QLabel()
        self.lbl_channel_badge.setStyleSheet("font-size: 11px; font-weight: bold; padding-left: 4px;")
        self.lbl_v = QLabel()
        self.lbl_v.setTextFormat(Qt.TextFormat.RichText)
        self.lbl_v.setOpenExternalLinks(True)
        self.lbl_v.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.lbl_v.setCursor(Qt.CursorShape.PointingHandCursor)
        self.lbl_v.setStyleSheet("font-size: 10px; padding-left: 4px;")
        sidebar_layout.addWidget(self.lbl_channel_badge)
        sidebar_layout.addWidget(self.lbl_v)

        root_layout.addWidget(self.sidebar_widget)

        # Vertical Divider Frame
        self.divider = QFrame()
        self.divider.setFrameShape(QFrame.Shape.VLine)
        self.divider.setFrameShadow(QFrame.Shadow.Plain)
        self.divider.setObjectName("sidebarDivider")
        root_layout.addWidget(self.divider)

        # ------------------ RIGHT CONTENT AREA ------------------
        self.content_area = QWidget()
        content_layout = QVBoxLayout(self.content_area)
        content_layout.setContentsMargins(12, 12, 12, 10)
        content_layout.setSpacing(8)

        # Section Header Row (Sidebar Toggle + Title / Collapsed Selector)
        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)

        self.btn_toggle_sidebar = QPushButton("◀")
        self.btn_toggle_sidebar.setObjectName("btnToggleSidebar")
        self.btn_toggle_sidebar.setToolTip("Toggle sidebar navigation (Ctrl+B)")
        self.btn_toggle_sidebar.setFixedSize(28, 28)
        self.btn_toggle_sidebar.clicked.connect(self.toggle_sidebar)
        header_row.addWidget(self.btn_toggle_sidebar)

        self.btn_role_pill_compact = QPushButton("🎙️▾")
        self.btn_role_pill_compact.setObjectName("btnRolePillCompact")
        self.btn_role_pill_compact.setFixedSize(40, 28)
        self.btn_role_pill_compact.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_role_pill_compact.setToolTip("Switch Role Profile")
        self.btn_role_pill_compact.setMenu(self.role_menu)
        self.btn_role_pill_compact.setVisible(False)
        header_row.addWidget(self.btn_role_pill_compact)

        self.lbl_page_title = QLabel("🏠  Main & Streaming Mode")
        self.lbl_page_title.setObjectName("contentHeaderLabel")
        header_row.addWidget(self.lbl_page_title, 1)

        self.combo_collapsed_nav = QComboBox()
        self.combo_collapsed_nav.setObjectName("comboCollapsedNav")
        self.combo_collapsed_nav.setToolTip("Switch active view (mirrors left sidebar order)")
        nav_model = self.combo_collapsed_nav.model()
        for _, cat_label, items in SIDEBAR_CATEGORIES:
            self.combo_collapsed_nav.addItem(f"── {cat_label} ──", None)
            hdr_row_idx = self.combo_collapsed_nav.count() - 1
            if hasattr(nav_model, "item"):
                hdr_item = nav_model.item(hdr_row_idx)
                if hdr_item:
                    hdr_item.setFlags(Qt.ItemFlag.NoItemFlags)
            for p_idx, _, _ in items:
                if p_idx in PAGE_TITLES:
                    self.combo_collapsed_nav.addItem(f"   {PAGE_TITLES[p_idx]}", p_idx)
        self.combo_collapsed_nav.currentIndexChanged.connect(self._on_collapsed_nav_changed)
        self.combo_collapsed_nav.setVisible(False)
        header_row.addWidget(self.combo_collapsed_nav, 1)

        self.btn_notifications = QPushButton("🔔")
        self.btn_notifications.setObjectName("btnNotifications")
        self.btn_notifications.setToolTip("Notifications & plugin updates")
        self.btn_notifications.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_notifications.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.btn_notifications.setFixedSize(34, 28)
        self.btn_notifications.clicked.connect(self._show_notifications_menu)
        header_row.addWidget(self.btn_notifications, 0)

        content_layout.addLayout(header_row)

        # Stacked Pages
        self.stacked_pages = QStackedWidget()

        # Instantiate 5 core tabs
        self.tab_main = MainTab(self)
        self.tab_monitor = MonitorTab(self)
        self.tab_alert = AlertOverlayTab(self)
        self.tab_twitch = TwitchTab(self)
        self.tab_system = SystemTab(self)

        self.stacked_pages.addWidget(self.tab_main)      # 0
        self.stacked_pages.addWidget(self.tab_monitor)   # 1
        self.stacked_pages.addWidget(self.tab_alert)     # 2
        self.stacked_pages.addWidget(self.tab_twitch)    # 3
        self.stacked_pages.addWidget(self.tab_system)    # 4

        # Initialize Chronos Timing Suite (Phase 2)
        chronos_eng = getattr(self.overlay, "chronos_engine", None)
        if chronos_eng is None:
            from chronos_engine import ChronosEngine
            chronos_eng = ChronosEngine(self)
        self.tab_chronos = ChronosTab(self, chronos_eng)
        self.stacked_pages.addWidget(self.tab_chronos)          # 5

        # Initialize Rotating Text & Trivia Cycler (Phase 3)
        cycler_eng = getattr(self.overlay, "cycler_engine", None)
        if cycler_eng is None:
            from cycler_engine import CyclerEngine
            cycler_eng = CyclerEngine(self)
        self.tab_cycler = CyclerTab(self, cycler_eng)
        self.stacked_pages.addWidget(self.tab_cycler)           # 6

        # Initialize Stream Director (Phase 4)
        self.tab_director = DirectorTab(self)
        self.tab_director.set_streamer_mode(getattr(self.overlay, "streamer_mode", False))
        self.stacked_pages.addWidget(self.tab_director)          # 7

        # Initialize Unified Hotkeys & Peripherals (Phase 5)
        self.tab_hotkeys = HotkeysTab(self)
        self.stacked_pages.addWidget(self.tab_hotkeys)           # 8

        # Initialize Soundboard Suite (Phase 6)
        soundboard_eng = getattr(self.overlay, "soundboard_engine", None)
        if soundboard_eng is None:
            soundboard_eng = SoundboardEngine(self)
        self.soundboard_engine = soundboard_eng
        self.tab_soundboard = SoundboardTab(self, soundboard_eng)
        self.stacked_pages.addWidget(self.tab_soundboard)        # 9

        # Initialize Auto-Clip & Stream Markers Suite (Phase 6)
        autoclip_eng = getattr(self.overlay, "auto_clip_engine", None)
        if autoclip_eng is None:
            from auto_clip_engine import AutoClipEngine
            autoclip_eng = AutoClipEngine(self)
        self.auto_clip_engine = autoclip_eng
        self.tab_autoclip = AutoClipTab(self, autoclip_eng)
        self.tab_autoclip.set_streamer_mode(getattr(self.overlay, "streamer_mode", False))
        if hasattr(self.overlay, "save_settings"):
            self.tab_autoclip.settings_changed.connect(self.overlay.save_settings)
        self.stacked_pages.addWidget(self.tab_autoclip)          # 10

        # Initialize Stream Launchpad & Mission Control (idx 11)
        self.tab_launch = StreamLaunchTab(self)
        self.stacked_pages.addWidget(self.tab_launch)            # 11

        # Initialize Dedicated Logs & Diagnostics Suite (idx 12)
        self.tab_logs = LogsTab(self)
        self.stacked_pages.addWidget(self.tab_logs)              # 12

        # Initialize Botanical About Tab (idx 13)
        self.tab_about = AboutTab(self)
        self.stacked_pages.addWidget(self.tab_about)             # 13

        # Initialize Master Audio Devices & Routing Tab (idx 14)
        self.tab_audio = AudioTab(self)
        self.stacked_pages.addWidget(self.tab_audio)             # 14

        # Initialize Multi-Platform Broadcast Gateway Tab (Phase 13, idx 15)
        gw = getattr(self.overlay, "platform_gateway", None)
        if gw is None:
            gw = MultiPlatformGateway(overlay=self.overlay, parent=self)
        self.platform_gateway = gw
        self.tab_gateway = MultiPlatformGatewayTab(self, gw)
        self.stacked_pages.addWidget(self.tab_gateway)           # 15

        # Initialize Modular Plugin Architecture & Add-ons Tab (Phase 14, idx 16)
        self._dynamic_plugins = {}      # plugin_id -> {page_idx, widget, btn}
        self._dynamic_page_titles = {}  # page_idx -> title
        self.setAcceptDrops(True)
        pm = getattr(self.overlay, "plugin_manager", None)
        if pm is None:
            pm = PluginManager(overlay=self.overlay, parent=self)
        self.plugin_manager = pm
        self.tab_plugins = PluginsTab(self, pm)
        self.stacked_pages.addWidget(self.tab_plugins)           # 16

        # Initialize Help Tab (idx 17)
        self.tab_help = QWidget()
        help_lay = QVBoxLayout(self.tab_help)
        help_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_help_icon = QLabel("❓")
        lbl_help_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_help_icon.setStyleSheet("font-size: 42px;")
        lbl_help_title = QLabel("<b>Help &amp; Documentation</b>")
        lbl_help_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_help_title.setStyleSheet("font-size: 18px;")
        lbl_help_soon = QLabel("Coming soon")
        lbl_help_soon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_help_soon.setStyleSheet("font-size: 14px; opacity: 0.75;")
        help_lay.addWidget(lbl_help_icon)
        help_lay.addWidget(lbl_help_title)
        help_lay.addWidget(lbl_help_soon)
        self.stacked_pages.addWidget(self.tab_help)              # 17

        content_layout.addWidget(self.stacked_pages)


        # Bottom Action Bar
        bottom_bar = QHBoxLayout()
        bottom_bar.setContentsMargins(0, 0, 0, 0)
        bottom_bar.addStretch()

        self.btn_close = QPushButton("Close")
        self.btn_close.setFixedWidth(80)
        self.btn_close.clicked.connect(self.close)
        bottom_bar.addWidget(self.btn_close)
        content_layout.addLayout(bottom_bar)

        root_layout.addWidget(self.content_area)

        # Emulate QTabWidget for external callers
        self.tabs = TabsAdapter(self)

        # Compatibility aliases for other modules
        self.view_visual = self.tab_monitor
        self.view_twitch = self.tab_twitch

        # Connect button group clicks
        self.nav_button_group.buttonClicked.connect(lambda btn: self.set_view_index(self.nav_button_group.id(btn)))

        # Setup shortcut and initial sidebar state
        self.shortcut_sidebar = QShortcut(QKeySequence("Ctrl+B"), self)
        self.shortcut_sidebar.activated.connect(self.toggle_sidebar)
        self._apply_sidebar_state()

        # Mount enabled core & 3rd-party plugins into sidebar + QStackedWidget
        if hasattr(self, "plugin_manager") and self.plugin_manager:
            self.plugin_manager.attach_settings_window(self)
            self.plugin_manager.plugins_changed.connect(self._refresh_notification_bell)
            self.plugin_manager.catalog_updated.connect(self._refresh_notification_bell)
            if hasattr(self, "tab_plugins"):
                self.tab_plugins.refresh_list()
        self._refresh_notification_bell()
        self._rebuild_collapsed_nav_combo()

        # Apply initial theme
        self.refresh_theme()

        # Initialize Role Profile gating & land on role's home view
        self.update_role_profile_state()
        self.set_view_index(self.get_role_home_index())

    def _toggle_sidebar_category(self, cat_id: str):
        box = self._cat_containers.get(cat_id)
        hdr_info = self._cat_headers.get(cat_id)
        if not box or not hdr_info:
            return
        hdr_btn, cat_label = hdr_info
        disp_cat_label = cat_label.replace("&", "&&")
        if cat_id in self._collapsed_categories:
            self._collapsed_categories.remove(cat_id)
            box.setVisible(True)
            hdr_btn.setText(f"▼  {disp_cat_label}")
        else:
            self._collapsed_categories.add(cat_id)
            box.setVisible(False)
            hdr_btn.setText(f"▶  {disp_cat_label}")
        if self.overlay:
            self.overlay.collapsed_categories = sorted(self._collapsed_categories)
            if hasattr(self.overlay, "save_settings"):
                self.overlay.save_settings()

    def _clamp_to_current_screen(self):
        """Ensures window dimensions never exceed the active monitor's available geometry."""
        try:
            scr = self.screen() or QGuiApplication.primaryScreen()
            if not scr:
                return
            avail = scr.availableGeometry()
            cur_w = self.width()
            cur_h = self.height()
            max_w = max(500, avail.width() - 24)
            max_h = max(460, avail.height() - 24)
            new_w = min(cur_w, max_w)
            new_h = min(cur_h, max_h)
            if new_w != cur_w or new_h != cur_h:
                self.resize(new_w, new_h)
            # Keep window inside screen bounds if moved onto a smaller/portrait display
            geo = self.frameGeometry()
            nx = max(avail.left(), min(geo.left(), avail.right() - geo.width()))
            ny = max(avail.top(), min(geo.top(), avail.bottom() - geo.height()))
            if nx != geo.left() or ny != geo.top():
                self.move(nx, ny)
        except Exception:
            pass

    def _on_screen_changed(self, screen):
        self._clamp_to_current_screen()

    def _create_nav_btn(self, text, idx):
        btn = QPushButton(text)
        btn.setCheckable(True)
        btn.setProperty("isNav", True)
        btn.setObjectName(f"nav_btn_{idx}")
        self.nav_button_group.addButton(btn, idx)
        return btn

    def _create_preview_page(self, title, description, phase_tag, feature_list):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(12, 10, 12, 10)
        lay.setSpacing(12)

        grp = QGroupBox(f"{title} – Preview")
        grp_lay = QVBoxLayout(grp)
        grp_lay.setSpacing(8)

        lbl_badge = QLabel(f"<span style='background-color: #9146ff; color: white; padding: 2px 8px; border-radius: 4px; font-weight: bold; font-size: 11px;'>{phase_tag}</span>")
        grp_lay.addWidget(lbl_badge)

        lbl_desc = QLabel(f"<b>{description}</b>")
        lbl_desc.setWordWrap(True)
        grp_lay.addWidget(lbl_desc)

        lbl_feat_hdr = QLabel("<b>Planned Capabilities:</b>")
        grp_lay.addWidget(lbl_feat_hdr)

        for feat in feature_list:
            lbl_f = QLabel(f"  •  {feat}")
            lbl_f.setWordWrap(True)
            grp_lay.addWidget(lbl_f)

        grp_lay.addSpacing(6)
        lbl_tip = QLabel("<i>💡 Want to test this tool before the public release? Switch to the <b>Beta / Early Access</b> channel in System settings to get preview updates as soon as they drop!</i>")
        lbl_tip.setWordWrap(True)
        grp_lay.addWidget(lbl_tip)

        lay.addWidget(grp)
        lay.addStretch()
        return page

    def _apply_win32_taskbar_icon(self):
        """Explicitly sets Win32 ICON_BIG and ICON_SMALL from icon.ico so Windows 11 Taskbar never falls back to a generic icon."""
        if sys.platform != "win32" or getattr(self, "_taskbar_icon_applied", False):
            return
        try:
            import ctypes
            ico_path = get_resource_path("icon.ico")
            if not os.path.exists(ico_path):
                return
            hwnd = int(self.winId())
            if not hwnd:
                return
            IMAGE_ICON = 1
            LR_LOADFROMFILE = 0x0010
            WM_SETICON = 0x0080
            ICON_SMALL = 0
            ICON_BIG = 1
            hicon_big = ctypes.windll.user32.LoadImageW(None, ico_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
            hicon_small = ctypes.windll.user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if hicon_big:
                ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
            if hicon_small:
                ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
            self._taskbar_icon_applied = True
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_win32_taskbar_icon()
        if not self._screen_signal_connected and self.windowHandle():
            try:
                self.windowHandle().screenChanged.connect(self._on_screen_changed)
                self._screen_signal_connected = True
            except Exception:
                pass
        self._clamp_to_current_screen()
        self.refresh_theme()

    def refresh_theme(self, force: bool = False):
        pref = getattr(self.overlay, "theme_preference", "system")
        effective_preview = theme_manager.get_effective_theme(pref)
        chan = getattr(self.overlay, "update_channel", "stable")
        state = (effective_preview, chan)
        if not force and getattr(self, "_last_applied_theme_state", None) == state:
            return
        effective = theme_manager.apply_theme_to_window(self, pref)
        self._last_applied_theme_state = (effective, chan)
        tert = theme_manager.get_tertiary_text_color(effective)

        v_link = get_clickable_version_html(color=tert, underline=False)
        self.lbl_v.setText(f"{v_link} <span style='color: {tert};'>• ThaWizanator</span>")
        if chan == "beta":
            self.lbl_channel_badge.setText("<span style='color: #eab308; font-size: 11px;'>● Beta Channel</span>")
        elif is_beta_build():
            self.lbl_channel_badge.setText("<span style='color: #22c55e; font-size: 11px;'>● Stable Channel</span> <span style='color: #eab308; font-size: 10px;'>(Beta Build)</span>")
        else:
            self.lbl_channel_badge.setText("<span style='color: #22c55e; font-size: 11px;'>● Stable Channel</span>")

        if hasattr(self, "divider") and self.divider:
            div_color = "#2d2d30" if effective == "dark" else "#d4d4d8"
            self.divider.setStyleSheet(f"background-color: {div_color}; border: none; width: 1px;")

        if hasattr(self, "tab_main"):
            self.tab_main.refresh_theme_labels(effective)
        if hasattr(self, "tab_monitor"):
            self.tab_monitor.refresh_theme_labels(effective)
        if hasattr(self, "tab_system"):
            self.tab_system.refresh_theme_labels(effective)
        if hasattr(self, "tab_chronos"):
            self.tab_chronos.refresh_theme_labels(effective)
        if hasattr(self, "tab_cycler"):
            self.tab_cycler.refresh_theme_labels(effective)
        if hasattr(self, "tab_director"):
            self.tab_director.refresh_theme_labels(effective)
        if hasattr(self, "tab_launch"):
            self.tab_launch.refresh_theme_labels(effective)
        if hasattr(self, "tab_logs"):
            self.tab_logs.refresh_theme_labels(effective)
        if hasattr(self, "tab_about"):
            self.tab_about.refresh_theme_labels(effective)
        if hasattr(self, "tab_audio"):
            self.tab_audio.refresh_theme_labels(effective)


        if hasattr(self, "btn_toggle_sidebar") and self.btn_toggle_sidebar:
            btn_border = "#3f3f46" if effective == "dark" else "#d4d4d8"
            btn_hover = "#27272a" if effective == "dark" else "#e4e4e7"
            btn_fg = "#a1a1aa" if effective == "dark" else "#71717a"
            btn_active_fg = "#ffffff" if effective == "dark" else "#18181b"
            self.btn_toggle_sidebar.setStyleSheet(f"""
                QPushButton#btnToggleSidebar {{
                    background-color: transparent;
                    border: 1px solid {btn_border};
                    border-radius: 4px;
                    font-size: 11px;
                    font-weight: bold;
                    color: {btn_fg};
                }}
                QPushButton#btnToggleSidebar:hover {{
                    background-color: {btn_hover};
                    color: {btn_active_fg};
                    border-color: #9146ff;
                }}
            """)

    def _refresh_notification_bell(self):
        if not hasattr(self, "btn_notifications"):
            return
        pm = getattr(self, "plugin_manager", None)
        updates = pm.list_plugin_updates() if pm and hasattr(pm, "list_plugin_updates") else []
        count = len(updates)
        if count > 0:
            self.btn_notifications.setText(f"🔔 {count}")
            self.btn_notifications.setFixedSize(52 if count < 10 else 60, 28)
            self.btn_notifications.setStyleSheet("font-weight: bold; color: #f59e0b; padding: 0px 4px;")
            names = ", ".join(f"{u.get('name', u['id'])} v{u.get('version', '')}" for u in updates[:5])
            self.btn_notifications.setToolTip(f"{count} plugin update(s) available: {names}")
        else:
            self.btn_notifications.setText("🔔")
            self.btn_notifications.setFixedSize(34, 28)
            self.btn_notifications.setStyleSheet("padding: 0px;")
            self.btn_notifications.setToolTip("No pending plugin updates")

    def _show_notifications_menu(self):
        menu = QMenu(self)
        pm = getattr(self, "plugin_manager", None)
        updates = pm.list_plugin_updates() if pm and hasattr(pm, "list_plugin_updates") else []
        if updates:
            hdr = menu.addAction(f"Plugin Updates Available ({len(updates)})")
            hdr.setEnabled(False)
            menu.addSeparator()
            for u in updates:
                pid = u["id"]
                name = u.get("name", pid)
                old_v = u.get("installed_version", "?")
                new_v = u.get("version", "?")
                act = menu.addAction(f"⬆ {name}: v{old_v} → v{new_v} (Update)")
                act.triggered.connect(lambda _=False, p_id=pid: self._open_plugin_update(p_id))
            menu.addSeparator()
        else:
            none_act = menu.addAction("All plugins are up to date")
            none_act.setEnabled(False)
            menu.addSeparator()

        act_open = menu.addAction("🧩 Open Plugins & Add-ons")
        act_open.triggered.connect(lambda: self.set_view_index(16))
        if pm and hasattr(pm, "refresh_core_catalog_async"):
            act_chk = menu.addAction("🔄 Check for Plugin Updates")
            act_chk.triggered.connect(pm.refresh_core_catalog_async)
        menu.exec(self.btn_notifications.mapToGlobal(self.btn_notifications.rect().bottomLeft()))

    def _open_plugin_update(self, plugin_id: str):
        self.set_view_index(16)
        if hasattr(self, "tab_plugins") and hasattr(self.tab_plugins, "trigger_plugin_update"):
            self.tab_plugins.trigger_plugin_update(plugin_id)

    def _build_role_menu(self) -> QMenu:
        menu = QMenu(self)
        act_streamer = menu.addAction("🎙️ Live Streamer")
        act_streamer.setCheckable(True)
        act_streamer.triggered.connect(lambda: self._switch_role_from_pill("streamer"))

        act_creator = menu.addAction("🎬 Content Creator (Offline)")
        act_creator.setCheckable(True)
        act_creator.triggered.connect(lambda: self._switch_role_from_pill("content_creator"))

        sub_dir = menu.addMenu("🎛️ Director / Producer / Mod")
        act_p2p = sub_dir.addAction("☁️ Remote Director (Internet P2P)")
        act_p2p.setCheckable(True)
        act_p2p.triggered.connect(lambda: self._switch_role_from_pill("director", "p2p"))
        act_lan = sub_dir.addAction("🌐 Studio Producer (Local LAN)")
        act_lan.setCheckable(True)
        act_lan.triggered.connect(lambda: self._switch_role_from_pill("director", "lan"))
        act_mod = sub_dir.addAction("🛡️ Chat Moderator Only")
        act_mod.setCheckable(True)
        act_mod.triggered.connect(lambda: self._switch_role_from_pill("director", "chat_mod"))

        act_hybrid = menu.addAction("⚡ Hybrid (All Tools Unlocked)")
        act_hybrid.setCheckable(True)
        act_hybrid.triggered.connect(lambda: self._switch_role_from_pill("hybrid"))

        self._role_menu_actions = {
            "streamer": act_streamer,
            "content_creator": act_creator,
            "director:p2p": act_p2p,
            "director:lan": act_lan,
            "director:chat_mod": act_mod,
            "hybrid": act_hybrid,
        }
        self._role_dir_submenu = sub_dir

        menu.addSeparator()
        act_wiz = menu.addAction("🚀 Re-run Setup Wizard...")
        act_wiz.triggered.connect(lambda: SetupWizardDialog(self).exec())
        return menu

    def _switch_role_from_pill(self, role_profile: str, director_subrole: str | None = None):
        if self.overlay and hasattr(self.overlay, "set_role_profile"):
            self.overlay.set_role_profile(role_profile, director_subrole)
        else:
            if self.overlay:
                self.overlay.role_profile = role_profile
                if director_subrole is not None:
                    self.overlay.director_subrole = director_subrole
            self.update_role_profile_state()

    def _update_role_pill_ui(self, role_profile: str, director_subrole: str):
        role = (role_profile or "streamer").strip().lower()
        sub = (director_subrole or "p2p").strip().lower()
        if role == "content_creator":
            text, compact, accent = "🎬 Creator ▾", "🎬▾", "#10b981"
        elif role == "hybrid":
            text, compact, accent = "⚡ Hybrid Mode ▾", "⚡▾", "#f59e0b"
        elif role == "director":
            if sub == "lan":
                text, compact, accent = "🌐 Producer (LAN) ▾", "🌐▾", "#0284c7"
            elif sub == "chat_mod":
                text, compact, accent = "🛡️ Chat Mod ▾", "🛡️▾", "#0284c7"
            else:
                text, compact, accent = "🎛️ Director (P2P) ▾", "🎛️▾", "#0284c7"
        else:
            text, compact, accent = "🎙️ Streamer ▾", "🎙️▾", "#9146ff"

        pill_style = (
            f"QPushButton {{ background-color: rgba(39, 39, 42, 0.85); color: #efeff1; "
            f"border: 1px solid {accent}; border-radius: 12px; padding: 3px 10px; "
            f"font-size: 11px; font-weight: bold; text-align: left; }}"
            f"QPushButton:hover {{ border-color: #ffffff; }}"
            f"QPushButton::menu-indicator {{ image: none; width: 0px; }}"
        )
        if hasattr(self, "btn_role_pill") and self.btn_role_pill:
            self.btn_role_pill.setText(text)
            self.btn_role_pill.setStyleSheet(pill_style)
        if hasattr(self, "btn_role_pill_compact") and self.btn_role_pill_compact:
            self.btn_role_pill_compact.setText(compact)
            self.btn_role_pill_compact.setStyleSheet(pill_style)

        active_key = f"director:{sub}" if role == "director" else role
        for key, act in getattr(self, "_role_menu_actions", {}).items():
            act.setChecked(key == active_key)
        if hasattr(self, "_role_dir_submenu") and self._role_dir_submenu:
            self._role_dir_submenu.setTitle(
                "✓ 🎛️ Director / Producer / Mod" if role == "director" else "🎛️ Director / Producer / Mod"
            )

    def _get_visible_pages_for_role(self) -> set[int]:
        role = getattr(self.overlay, "role_profile", "streamer") if self.overlay else "streamer"
        sub = getattr(self.overlay, "director_subrole", "p2p") if self.overlay else "p2p"
        overrides = set(getattr(self.overlay, "unlocked_tab_overrides", []) or [])
        base_system = {0, 14, 1, 8, 16, 4, 12, 17, 13}
        if role in ("streamer", "hybrid"):
            visible = set(PAGE_TITLES.keys())
        elif role == "content_creator":
            visible = base_system | {2, 9, 10, 5}
        elif role == "director":
            if sub == "chat_mod":
                visible = base_system | {3}
            else:
                visible = base_system | {9, 3, 7}
        else:
            visible = set(PAGE_TITLES.keys())
        return visible | overrides

    def get_role_home_index(self) -> int:
        role = getattr(self.overlay, "role_profile", "streamer") if self.overlay else "streamer"
        sub = getattr(self.overlay, "director_subrole", "p2p") if self.overlay else "p2p"
        if role in ("streamer", "hybrid"):
            return 11
        if role == "content_creator":
            ac = getattr(self.overlay, "auto_clip_engine", None)
            return 10 if (ac and getattr(ac, "enabled", False)) else 0
        if role == "director":
            return 3 if sub == "chat_mod" else 7
        return 0

    def is_page_visible_for_role(self, idx: int) -> bool:
        if idx in getattr(self, "_dynamic_page_titles", {}):
            return True
        return idx in self._get_visible_pages_for_role()

    def set_view_index(self, idx):
        if idx not in self._dynamic_page_titles and idx not in self._get_visible_pages_for_role():
            return
        if 0 <= idx < self.stacked_pages.count():
            self.stacked_pages.setCurrentIndex(idx)
            btn = self.nav_button_group.button(idx)
            if btn:
                btn.setChecked(True)
            title = self._dynamic_page_titles.get(idx, PAGE_TITLES.get(idx, "Streamer Calyx"))
            self.lbl_page_title.setText(title)
            if idx == 8 and hasattr(self, "tab_hotkeys"):
                self.tab_hotkeys.populate_table(force=True)
                if hasattr(self.tab_hotkeys, "set_role_profile"):
                    self.tab_hotkeys.set_role_profile(
                        getattr(self.overlay, "role_profile", "streamer"),
                        getattr(self.overlay, "director_subrole", "p2p"),
                    )
            if hasattr(self, "combo_collapsed_nav") and self.combo_collapsed_nav:
                c_idx = self.combo_collapsed_nav.findData(idx)
                if c_idx >= 0 and self.combo_collapsed_nav.currentIndex() != c_idx:
                    self.combo_collapsed_nav.blockSignals(True)
                    self.combo_collapsed_nav.setCurrentIndex(c_idx)
                    self.combo_collapsed_nav.blockSignals(False)

    def update_role_profile_state(self):
        """Applies the active role_profile across sidebar nav buttons, categories, collapsed dropdown, and sub-tabs."""
        role = getattr(self.overlay, "role_profile", "streamer") if self.overlay else "streamer"
        sub = getattr(self.overlay, "director_subrole", "p2p") if self.overlay else "p2p"
        self._update_role_pill_ui(role, sub)

        visible_pages = self._get_visible_pages_for_role()

        # Propagate role to sub-tabs
        if hasattr(self, "tab_main") and hasattr(self.tab_main, "set_role_profile"):
            self.tab_main.set_role_profile(role, sub)
        if hasattr(self, "tab_audio") and hasattr(self.tab_audio, "set_role_profile"):
            self.tab_audio.set_role_profile(role)
        if hasattr(self, "tab_autoclip") and hasattr(self.tab_autoclip, "set_role_profile"):
            self.tab_autoclip.set_role_profile(role)
        if hasattr(self, "tab_twitch") and hasattr(self.tab_twitch, "set_role_profile"):
            self.tab_twitch.set_role_profile(role)
        if hasattr(self, "tab_director") and hasattr(self.tab_director, "set_role_profile"):
            self.tab_director.set_role_profile(role, sub)
        if hasattr(self, "tab_hotkeys") and hasattr(self.tab_hotkeys, "set_role_profile"):
            self.tab_hotkeys.set_role_profile(role, sub)

        # Show/hide core sidebar nav buttons
        for p_idx in PAGE_TITLES.keys():
            btn = self.nav_button_group.button(p_idx)
            if btn:
                btn.setVisible(p_idx in visible_pages)
                btn.setEnabled(True)

        # Clean up empty category headers in sidebar (keep PLUGINS visible even when empty)
        self._refresh_sidebar_category_visibility()

        # Rebuild collapsed dropdown 1:1 with visible items
        self._rebuild_collapsed_nav_combo()

        # Safe active-page redirect if current view is now hidden
        cur_idx = self.stacked_pages.currentIndex() if hasattr(self, "stacked_pages") else 0
        if not self.is_page_visible_for_role(cur_idx):
            self.set_view_index(self.get_role_home_index())

        # Sync SystemTab override button label
        if hasattr(self, "tab_system") and hasattr(self.tab_system, "btn_toggle_hidden_tabs"):
            has_overrides = bool(getattr(self.overlay, "unlocked_tab_overrides", []))
            self.tab_system.btn_toggle_hidden_tabs.setText(
                "🔒 Restore Role Hiding" if has_overrides else "🔓 Unlock All Tabs"
            )

    def update_streamer_mode_state(self, is_streamer_mode: bool):
        """Legacy entry point: syncs role_profile when MainTab checkboxes change."""
        if self.overlay:
            is_active = bool(is_streamer_mode)
            is_creator = bool(getattr(self.overlay, "content_creator_mode", False))
            if is_active:
                self.overlay.role_profile = "hybrid" if getattr(self.overlay, "role_profile", "") == "hybrid" else "streamer"
            elif is_creator:
                self.overlay.role_profile = "content_creator"
            else:
                self.overlay.role_profile = "director"
            if hasattr(self.overlay, "apply_role_daemons"):
                self.overlay.apply_role_daemons()
        self.update_role_profile_state()

    def toggle_sidebar(self):
        self.is_sidebar_collapsed = not self.is_sidebar_collapsed
        self._apply_sidebar_state()
        if hasattr(self.overlay, "sidebar_collapsed"):
            self.overlay.sidebar_collapsed = self.is_sidebar_collapsed
            if hasattr(self.overlay, "save_settings"):
                self.overlay.save_settings()

    def _apply_sidebar_state(self):
        if self.is_sidebar_collapsed:
            self.sidebar_widget.hide()
            self.divider.hide()
            self.btn_toggle_sidebar.setText("▶")
            self.btn_toggle_sidebar.setToolTip("Expand sidebar navigation (Ctrl+B)")
            if hasattr(self, "btn_role_pill_compact"):
                self.btn_role_pill_compact.setVisible(True)
            self.combo_collapsed_nav.setVisible(True)
            self.lbl_page_title.setVisible(False)
            idx = self.stacked_pages.currentIndex()
            c_idx = self.combo_collapsed_nav.findData(idx)
            if c_idx >= 0 and self.combo_collapsed_nav.currentIndex() != c_idx:
                self.combo_collapsed_nav.blockSignals(True)
                self.combo_collapsed_nav.setCurrentIndex(c_idx)
                self.combo_collapsed_nav.blockSignals(False)
            self.setMinimumSize(540, 500)
            self.resize(max(645, self.width() - 215 if self.width() > 740 else 645), self.height())
            self._clamp_to_current_screen()
        else:
            self.sidebar_widget.show()
            self.divider.show()
            self.btn_toggle_sidebar.setText("◀")
            self.btn_toggle_sidebar.setToolTip("Collapse sidebar navigation (Ctrl+B)")
            if hasattr(self, "btn_role_pill_compact"):
                self.btn_role_pill_compact.setVisible(False)
            self.combo_collapsed_nav.setVisible(False)
            self.lbl_page_title.setVisible(True)
            self.setMinimumSize(740, 500)
            self.resize(max(860, self.width() + 215 if self.width() < 740 else self.width()), self.height())
            self._clamp_to_current_screen()

    def _on_collapsed_nav_changed(self, c_idx):
        target_idx = self.combo_collapsed_nav.itemData(c_idx)
        if target_idx is not None and target_idx != self.stacked_pages.currentIndex():
            self.set_view_index(target_idx)

    def refresh_monitors_box(self, box):
        self.tab_monitor.refresh_monitors()

    def setup_row_key_catcher(self, btn):
        btn.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == event.Type.KeyPress:
            if hasattr(obj, "isCheckable") and obj.isCheckable() and obj.isChecked():
                v = event.key()

                # Escape cancels recording
                if v == Qt.Key.Key_Escape:
                    orig = getattr(obj, "_original_text", "set hotkey...")
                    obj.setText(orig)
                    obj.setChecked(False)
                    obj.setStyleSheet("")
                    obj._recorded_keys = []
                    if obj == getattr(self.tab_main, "btn_change_hk", None):
                        self.tab_main.update_activation_hotkey_label()
                    return True

                # Determine key name
                if v == Qt.Key.Key_Control:
                    key_name = "ctrl"
                elif v == Qt.Key.Key_Alt:
                    key_name = "alt"
                elif v == Qt.Key.Key_Shift:
                    key_name = "shift"
                elif v == Qt.Key.Key_Meta:
                    key_name = "windows"
                else:
                    key_name = qt_key_to_keyboard_str(v, event.text())
                    if not key_name:
                        key_name = f"key_{v}"

                # Append to recorded keys list up to 5 keys
                if not hasattr(obj, "_recorded_keys"):
                    obj._recorded_keys = []

                if key_name not in obj._recorded_keys and len(obj._recorded_keys) < 5:
                    obj._recorded_keys.append(key_name)

                # Show recorded sequence and prompt user to click to finish
                if obj._recorded_keys:
                    obj.setText(f"{'+'.join(obj._recorded_keys)} (Click to Finish)")
                else:
                    obj.setText("Press Keys... (Click to Finish)")

                return True

        return super().eventFilter(obj, event)

    def show_about_dialog(self):
        # Switch directly to the About tab
        self.tabs.setCurrentIndex(13)

    # ------------------------------------------------------------------
    # Phase 14.3 Dynamic Sidebar & QStackedWidget Plugin Injection
    # ------------------------------------------------------------------
    def _resolve_plugin_cat_id(self, category_label: str) -> str:
        cat_upper = str(category_label or "").upper()
        if "STREAM" in cat_upper and "TOOL" in cat_upper:
            return "tools"
        if "OVERLAY" in cat_upper:
            return "overlay"
        return "plugins"

    def register_plugin_page(self, plugin_id: str, title: str, nav_label: str, category_label: str, widget: QWidget) -> int:
        if plugin_id in self._dynamic_plugins:
            return self._dynamic_plugins[plugin_id]["page_idx"]

        wrapper = QWidget()
        w_lay = QVBoxLayout(wrapper)
        w_lay.setContentsMargins(0, 0, 0, 0)
        w_lay.setSpacing(6)

        nav_bar = QHBoxLayout()
        nav_bar.setContentsMargins(12, 6, 12, 0)
        btn_back = QPushButton("⬅ Back to Plugins && Add-ons")
        btn_back.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_back.setStyleSheet("padding: 4px 10px; font-weight: bold;")
        btn_back.clicked.connect(lambda: self.set_view_index(16))
        nav_bar.addWidget(btn_back)
        nav_bar.addStretch()
        w_lay.addLayout(nav_bar)
        w_lay.addWidget(widget, 1)

        page_idx = self.stacked_pages.addWidget(wrapper)
        self._dynamic_page_titles[page_idx] = title

        cat_id = self._resolve_plugin_cat_id(category_label)
        cat_box = self._cat_containers.get(cat_id) or self._cat_containers.get("plugins")
        btn = self._create_nav_btn(nav_label, page_idx)
        if cat_box is not None and cat_box.layout() is not None:
            cat_box.layout().addWidget(btn)
            btn.show()
            cat_box.adjustSize()

        self._dynamic_plugins[plugin_id] = {
            "page_idx": page_idx,
            "widget": wrapper,
            "btn": btn,
            "cat_id": cat_id,
            "title": title,
            "nav_label": nav_label,
        }
        self._refresh_sidebar_category_visibility()
        self._rebuild_collapsed_nav_combo()
        return page_idx

    def _refresh_sidebar_category_visibility(self):
        """Updates sidebar category headers/containers; keeps PLUGINS visible even when empty."""
        for cat_id, cat_box in self._cat_containers.items():
            hdr_info = self._cat_headers.get(cat_id)
            if not hdr_info:
                continue
            hdr_btn, _ = hdr_info
            lay = cat_box.layout()
            any_visible = False
            if lay:
                for i in range(lay.count()):
                    w = lay.itemAt(i).widget()
                    if w is not None and not w.isHidden():
                        any_visible = True
                        break
            show_cat = any_visible or (cat_id == "plugins")
            hdr_btn.setVisible(show_cat)
            cat_box.setVisible(show_cat and (cat_id not in self._collapsed_categories))

    def _rebuild_collapsed_nav_combo(self):
        if not hasattr(self, "combo_collapsed_nav") or not self.combo_collapsed_nav:
            return
        cur_idx = self.stacked_pages.currentIndex() if hasattr(self, "stacked_pages") else 0
        self.combo_collapsed_nav.blockSignals(True)
        self.combo_collapsed_nav.clear()
        nav_model = self.combo_collapsed_nav.model()
        visible_pages = self._get_visible_pages_for_role()
        dyn_by_cat = {}
        for pinfo in getattr(self, "_dynamic_plugins", {}).values():
            dyn_by_cat.setdefault(pinfo.get("cat_id", "plugins"), []).append(pinfo)

        for cat_id, cat_label, items in SIDEBAR_CATEGORIES:
            vis_items = [
                (p_idx, btn_label.replace("&&", "&"))
                for p_idx, btn_label, _ in items
                if p_idx in PAGE_TITLES and p_idx in visible_pages
            ]
            vis_dyn = dyn_by_cat.get(cat_id, [])
            if not vis_items and not vis_dyn:
                continue
            self.combo_collapsed_nav.addItem(f"── {cat_label} ──", None)
            hdr_row_idx = self.combo_collapsed_nav.count() - 1
            if hasattr(nav_model, "item"):
                hdr_item = nav_model.item(hdr_row_idx)
                if hdr_item:
                    hdr_item.setFlags(Qt.ItemFlag.NoItemFlags)
            for p_idx, nav_text in vis_items:
                self.combo_collapsed_nav.addItem(f"   {nav_text}", p_idx)
            for pinfo in vis_dyn:
                dyn_label = (pinfo.get("nav_label") or pinfo.get("title", "")).replace("&&", "&")
                self.combo_collapsed_nav.addItem(f"   {dyn_label}", pinfo["page_idx"])

        sel = self.combo_collapsed_nav.findData(cur_idx)
        if sel >= 0:
            self.combo_collapsed_nav.setCurrentIndex(sel)
        self.combo_collapsed_nav.blockSignals(False)

    def unregister_plugin_page(self, plugin_id: str):
        info = self._dynamic_plugins.pop(plugin_id, None)
        if not info:
            return
        page_idx = info["page_idx"]
        self._dynamic_page_titles.pop(page_idx, None)

        btn = info.get("btn")
        if btn:
            try:
                self.nav_button_group.removeButton(btn)
                btn.setParent(None)
                btn.deleteLater()
            except Exception:
                pass

        if hasattr(self, "combo_collapsed_nav") and self.combo_collapsed_nav:
            self._rebuild_collapsed_nav_combo()
        self._refresh_sidebar_category_visibility()

        widget = info.get("widget")
        if widget:
            try:
                if self.stacked_pages.currentWidget() is widget:
                    self.set_view_index(16)
                self.stacked_pages.removeWidget(widget)
                widget.setParent(None)
                widget.deleteLater()
            except Exception:
                pass

        self._reindex_dynamic_plugin_pages()

    def _reindex_dynamic_plugin_pages(self):
        """Re-syncs dynamic plugin page_idx, titles, and QButtonGroup IDs after QStackedWidget removal."""
        new_titles = {}
        for pinfo in getattr(self, "_dynamic_plugins", {}).values():
            w = pinfo.get("widget")
            if not w or not hasattr(self, "stacked_pages"):
                continue
            real_idx = self.stacked_pages.indexOf(w)
            if real_idx < 0:
                continue
            pinfo["page_idx"] = real_idx
            new_titles[real_idx] = pinfo.get("title", "")
            btn = pinfo.get("btn")
            if btn:
                try:
                    self.nav_button_group.setId(btn, real_idx)
                    btn.setObjectName(f"nav_btn_{real_idx}")
                except Exception:
                    pass
        self._dynamic_page_titles = new_titles
        if hasattr(self, "combo_collapsed_nav") and self.combo_collapsed_nav:
            self._rebuild_collapsed_nav_combo()

    def focus_plugin_page(self, plugin_id: str):
        info = self._dynamic_plugins.get(plugin_id)
        if info:
            self.set_view_index(info["page_idx"])
        else:
            self.set_view_index(16)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".calyxplugin"):
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                path = url.toLocalFile()
                if path.lower().endswith(".calyxplugin") and hasattr(self, "tab_plugins"):
                    self.set_view_index(16)
                    self.tab_plugins.install_archive_with_review(path)
                    return
        super().dropEvent(event)


# ==============================================================================
# RESOURCE & ICON HELPERS
# ==============================================================================
def get_resource_path(relative_path):
    candidates = []
    if hasattr(sys, '_MEIPASS'):
        candidates.append(os.path.join(sys._MEIPASS, relative_path))
    if getattr(sys, 'frozen', False):
        candidates.append(os.path.join(os.path.dirname(sys.executable), relative_path))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path))
    candidates.append(os.getcwd())
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0] if candidates else relative_path

ICON_PATH = get_resource_path("icon.ico")

def get_app_icon():
    ico_path = get_resource_path("icon.ico")
    if os.path.exists(ico_path):
        ic = QIcon(ico_path)
        if not ic.isNull() and ic.availableSizes():
            return ic

    png_path = get_resource_path("icon.png")
    if os.path.exists(png_path):
        ic = QIcon(png_path)
        if not ic.isNull():
            return ic

    # High-resolution procedural fallback (purple alert reticle)
    pixmap = QPixmap(64, 64)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(145, 70, 255))
    painter.setPen(QColor(255, 255, 255))
    painter.drawRoundedRect(4, 4, 56, 56, 12, 12)
    painter.setPen(QPen(QColor(255, 255, 255), 4))
    painter.drawRect(18, 18, 28, 28)
    painter.end()
    return QIcon(pixmap)


def normalize_hotkey(hotkey_str):
    if not hotkey_str:
        return ""
    parts = [p.strip().lower() for p in hotkey_str.split("+") if p.strip()]
    normalized_parts = []
    for p in parts:
        if p in ("multiply", "star"):
            normalized_parts.append("asterisk")
        elif p == "minus":
            normalized_parts.append("subtract")
        elif p == "plus":
            normalized_parts.append("add")
        elif p == "divide":
            normalized_parts.append("/")
        elif p in ("esc", "escape"):
            normalized_parts.append("esc")
        else:
            normalized_parts.append(p)
    return "+".join(normalized_parts)


def format_hotkey_display(hotkey_str):
    if not hotkey_str:
        return "Not Set"
    parts = [p.strip() for p in hotkey_str.split("+") if p.strip()]
    formatted_parts = []
    for p in parts:
        pl = p.lower()
        if pl == "ctrl": formatted_parts.append("Ctrl")
        elif pl == "alt": formatted_parts.append("Alt")
        elif pl == "shift": formatted_parts.append("Shift")
        elif pl in ("windows", "win"): formatted_parts.append("Win")
        elif pl == "add": formatted_parts.append("Numpad +")
        elif pl == "subtract": formatted_parts.append("Numpad -")
        elif pl == "multiply": formatted_parts.append("Numpad *")
        elif pl == "asterisk": formatted_parts.append("*")
        elif pl in ("divide", "/"): formatted_parts.append("/")
        elif pl == "decimal": formatted_parts.append("Numpad .")
        elif pl.startswith("f") and pl[1:].isdigit(): formatted_parts.append(p.upper())
        elif pl == "space": formatted_parts.append("Space")
        elif pl == "esc": formatted_parts.append("Esc")
        else: formatted_parts.append(p.title())
    return " + ".join(formatted_parts)


def qt_key_to_keyboard_str(key, text=""):
    special_map = {
        Qt.Key.Key_Plus: "add",
        Qt.Key.Key_Minus: "subtract",
        Qt.Key.Key_Asterisk: "asterisk",
        Qt.Key.Key_Slash: "/",
        Qt.Key.Key_Period: "decimal",
        Qt.Key.Key_Comma: "comma",
        Qt.Key.Key_Space: "space",
        Qt.Key.Key_Return: "enter",
        Qt.Key.Key_Enter: "enter",
        Qt.Key.Key_Tab: "tab",
        Qt.Key.Key_Backspace: "backspace",
        Qt.Key.Key_Delete: "delete",
        Qt.Key.Key_Insert: "insert",
        Qt.Key.Key_Home: "home",
        Qt.Key.Key_End: "end",
        Qt.Key.Key_PageUp: "page up",
        Qt.Key.Key_PageDown: "page down",
        Qt.Key.Key_Up: "up",
        Qt.Key.Key_Down: "down",
        Qt.Key.Key_Left: "left",
        Qt.Key.Key_Right: "right",
        Qt.Key.Key_F1: "f1",
        Qt.Key.Key_F2: "f2",
        Qt.Key.Key_F3: "f3",
        Qt.Key.Key_F4: "f4",
        Qt.Key.Key_F5: "f5",
        Qt.Key.Key_F6: "f6",
        Qt.Key.Key_F7: "f7",
        Qt.Key.Key_F8: "f8",
        Qt.Key.Key_F9: "f9",
        Qt.Key.Key_F10: "f10",
        Qt.Key.Key_F11: "f11",
        Qt.Key.Key_F12: "f12",
        Qt.Key.Key_CapsLock: "caps lock",
        Qt.Key.Key_NumLock: "num lock",
        Qt.Key.Key_ScrollLock: "scroll lock",
        Qt.Key.Key_Print: "print screen",
        Qt.Key.Key_Pause: "pause",
    }
    if key in special_map:
        return special_map[key]

    if Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
        return chr(key).lower()

    if Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
        return chr(key).lower()

    if text and text.strip() and text.isprintable():
        return text.lower()

    return ""