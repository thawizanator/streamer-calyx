import sys
import os
import time
import json

# Configure Multi-Monitor DPI scaling before Qt platform plugin initializes
def get_initial_dpi_mode():
    try:
        appdata_root = os.environ.get("APPDATA") or os.path.expanduser("~")
        cfg_path = os.path.join(appdata_root, "StreamerCalyx", "config.json")
        if not os.path.exists(cfg_path):
            cfg_path = os.path.join(appdata_root, "ThaWizanator_Overlay", "config.json")
        if not os.path.exists(cfg_path):
            script_dir = os.path.dirname(os.path.abspath(__file__))
            cfg_path = os.path.join(script_dir, "config.json")
        if os.path.exists(cfg_path):
            with open(cfg_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("dpi_mode", "system")
    except Exception:
        pass
    return "system"

_initial_dpi_mode = get_initial_dpi_mode()
if sys.platform == "win32":
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
        # Per-Monitor V2 awareness ensures exact multi-monitor edge-to-edge alignment across mixed DPI displays
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        pass

os.environ["QT_QPA_PLATFORM"] = "windows:dpiawareness=-1"

# Import components from our other local workspace files
from updater import CURRENT_VERSION, get_full_version_string, UpdateCheckWorker, DownloadWorker, apply_update_and_restart

# Ensure Windows Taskbar displays the application icon instead of Python's default icon
if sys.platform == "win32":
    try:
        import ctypes
        app_user_model_id = "thawizanator.streamercalyx.app"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_user_model_id)
    except Exception:
        pass

from PyQt6.QtCore import Qt, QObject, QEvent, pyqtSignal, QTimer
from PyQt6.QtWidgets import (QApplication, QMainWindow, QSystemTrayIcon, QMenu, 
                             QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
                             QMessageBox, QDialog, QPushButton, QSlider, QDial,
                             QComboBox, QAbstractSpinBox, QAbstractScrollArea)
from PyQt6.QtGui import QPainter, QColor, QAction, QCursor

from twitch_worker import TwitchCommandWorker
from settings_ui import SettingsWindow, SPEED_MAPPING, normalize_hotkey, format_hotkey_display, get_app_icon
import theme_manager
from chronos_engine import ChronosEngine
from cycler_engine import CyclerEngine
from soundboard_engine import SoundboardEngine
from input_manager import InputManager
from auto_clip_engine import AutoClipEngine

def get_app_directory():
    if sys.platform == "win32":
        appdata_root = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        appdata_root = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    new_dir = os.path.join(appdata_root, "StreamerCalyx")
    old_dir = os.path.join(appdata_root, "ThaWizanator_Overlay")
    if not os.path.exists(new_dir) and os.path.exists(old_dir):
        try:
            import shutil
            shutil.copytree(old_dir, new_dir)
        except Exception:
            pass
    if not os.path.exists(new_dir): 
        os.makedirs(new_dir, exist_ok=True)
    return new_dir

APP_DIR = get_app_directory()
CONFIG_FILE = os.path.join(APP_DIR, "config.json")
DEBUG_LOG_FILE = os.path.join(APP_DIR, "debug.txt")
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOCAL_CONFIG_FILE = os.path.join(SCRIPT_DIR, "config.json")
LOCK_FILE = os.path.join(APP_DIR, "app.lock")
lock_file_handle = None
from debug_logger import init_debug_logger, set_debug_mode, log_debug, install_crash_handler
init_debug_logger(DEBUG_LOG_FILE, False)
install_crash_handler()

def obfuscate(data_str, key=140):
    if not data_str: return ""
    return "".join(chr(ord(c) ^ key) for c in data_str)

def is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        SYNCHRONIZE = 0x00100000
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = kernel32.OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return False
        exit_code = ctypes.c_ulong()
        is_running = False
        if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            STILL_ACTIVE = 259
            is_running = (exit_code.value == STILL_ACTIVE)
        kernel32.CloseHandle(handle)
        return is_running
    except Exception:
        return False

def check_single_instance():
    global lock_file_handle
    try:
        if os.path.exists(LOCK_FILE):
            # Check if previous PID recorded in lock file is still running
            try:
                with open(LOCK_FILE, 'r') as f:
                    old_pid = int(f.read().strip())
                if is_pid_running(old_pid):
                    return False
            except Exception:
                pass
            # Old PID is no longer running; safe to remove stale lock file
            try:
                os.remove(LOCK_FILE)
            except Exception:
                return False
        lock_file_handle = open(LOCK_FILE, 'w')
        lock_file_handle.write(str(os.getpid()))
        lock_file_handle.flush()
        return True
    except Exception:
        return False

def set_autostart_registry(enable: bool) -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE
        )
        app_name = "StreamerCalyx"
        # Always clean up legacy registry value if present
        try:
            winreg.DeleteValue(key, "HotKeyOverlayAlert")
        except FileNotFoundError:
            pass

        if enable:
            if getattr(sys, "frozen", False):
                exe_path = f'"{sys.executable}"'
            else:
                script_arg = sys.argv[0] if sys.argv else ""
                if (
                    script_arg in ("", "-", "-c")
                    or not os.path.isfile(script_arg)
                    or os.path.basename(script_arg).lower() != "main.py"
                ):
                    log_debug("SYSTEM", f"Skipped updating Windows startup registry key for non-app script arg: '{script_arg}'")
                    winreg.CloseKey(key)
                    return False
                exe_path = f'"{sys.executable}" "{os.path.abspath(script_arg)}"'
            winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, exe_path)
            log_debug("SYSTEM", f"Set Windows startup registry key to: {exe_path}")
        else:
            try:
                winreg.DeleteValue(key, app_name)
                log_debug("SYSTEM", "Removed Windows startup registry key")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception as e:
        log_debug("SYSTEM", f"Error updating Windows autostart registry: {e}")
        return False

def is_autostart_registry_enabled() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run",
            0,
            winreg.KEY_QUERY_VALUE
        )
        try:
            val, _ = winreg.QueryValueEx(key, "StreamerCalyx")
        except FileNotFoundError:
            val, _ = winreg.QueryValueEx(key, "HotKeyOverlayAlert")
        winreg.CloseKey(key)
        return bool(val)
    except Exception:
        return False

class HotkeySignaler(QObject):
    trigger = pyqtSignal(int)

class HUDToastNotification(QMainWindow):
    def __init__(self, message, is_success=True, target_screen=None):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Tool | 
            Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowIcon(get_app_icon())

        container = QWidget(self)
        container.setObjectName("ToastContainer")

        border_color = "#9146ff" if is_success else "#ff5555"
        icon_symbol = "🟣" if is_success else "⚠️"
        header_text = "TWITCH ACTION SUCCESS" if is_success else "TWITCH ALERT"
        msg_lower = message.lower()
        if "marker" in msg_lower:
            header_text = "STREAM MARKER CREATED" if is_success else "STREAM MARKER (OFFLINE)"
        elif "announcement" in msg_lower:
            header_text = "CHAT ANNOUNCEMENT SENT" if is_success else "ANNOUNCEMENT NOTICE"
        elif "shoutout" in msg_lower:
            header_text = "SHOUTOUT CARD SENT" if is_success else "SHOUTOUT NOTICE"
        elif "cooldown" in msg_lower or "429" in msg_lower:
            header_text = "TWITCH COOLDOWN NOTICE"
            border_color = "#ffaa00"
            icon_symbol = "⏳"

        container.setStyleSheet(f"""
            QWidget#ToastContainer {{
                background-color: rgba(24, 24, 27, 240);
                border: 2px solid {border_color};
                border-radius: 10px;
            }}
        """)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(4)

        lbl_hdr = QLabel(f"{icon_symbol} {header_text}")
        lbl_hdr.setStyleSheet(f"color: {border_color}; font-size: 11px; font-weight: bold; letter-spacing: 1px;")
        layout.addWidget(lbl_hdr)

        lbl_msg = QLabel(message)
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet("color: #ffffff; font-size: 13px; font-weight: 500;")
        layout.addWidget(lbl_msg)

        self.setCentralWidget(container)
        self.adjustSize()
        self.setFixedWidth(max(380, min(520, self.sizeHint().width() + 40)))

        screens = QApplication.screens()
        screen = target_screen if target_screen in screens else QApplication.primaryScreen()
        if screen:
            geom = screen.geometry()
            x = geom.x() + (geom.width() - self.width()) // 2
            y = geom.y() + 45
            self.move(x, y)

        self.fade_timer = QTimer(self)
        self.opacity = 1.0
        QTimer.singleShot(4000, self.start_fade_out)

    def start_fade_out(self):
        self.fade_timer.timeout.connect(self._fade_step)
        self.fade_timer.start(30)

    def _fade_step(self):
        self.opacity -= 0.08
        if self.opacity <= 0.05:
            self.fade_timer.stop()
            self.close()
        else:
            self.setWindowOpacity(self.opacity)

class TextInputOverlay(QMainWindow):
    def __init__(self, command, parent_overlay):
        super().__init__()
        self.cmd = command
        self.overlay = parent_overlay
        self.setGeometry(self.overlay.geometry())
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | 
            Qt.WindowType.WindowStaysOnTopHint | 
            Qt.WindowType.Dialog
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowIcon(get_app_icon())

        # Translucent backdrop covering entire target monitor
        backdrop = QWidget(self)
        backdrop.setStyleSheet("background-color: rgba(0, 0, 0, 160);")
        backdrop_layout = QVBoxLayout(backdrop)
        backdrop_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        backdrop_layout.setContentsMargins(0, 0, 0, 0)

        # Centered Modal Card
        self.card = QWidget(backdrop)
        self.card.setObjectName("ActionCard")
        self.card.setFixedWidth(500)
        self.card.setStyleSheet("""
            QWidget#ActionCard {
                background-color: #18181b;
                border: 2px solid #9146ff;
                border-radius: 12px;
            }
        """)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(28, 24, 28, 24)
        card_layout.setSpacing(14)

        lbl_header = QLabel("EXECUTE TWITCH ACTION")
        lbl_header.setStyleSheet("color: #adadb8; font-size: 13px; font-weight: bold; letter-spacing: 1px;")
        card_layout.addWidget(lbl_header)

        lbl_cmd = QLabel(self.cmd)
        lbl_cmd.setStyleSheet("color: #ffffff; font-size: 20px; font-weight: bold;")
        lbl_cmd.setWordWrap(True)
        card_layout.addWidget(lbl_cmd)

        self.input_field = QLineEdit()
        self.input_field.setMaxLength(140)
        placeholder = "Enter target username..." if "[username]" in self.cmd else "Enter optional description..."
        self.input_field.setPlaceholderText(placeholder)
        self.input_field.setStyleSheet("""
            QLineEdit {
                font-size: 16px;
                padding: 10px 14px;
                color: #efeff1;
                background-color: #0e0e10;
                border: 1px solid #464649;
                border-radius: 6px;
            }
            QLineEdit:focus {
                border: 2px solid #9146ff;
            }
        """)
        self.input_field.installEventFilter(self)
        self.input_field.returnPressed.connect(self.submit)
        card_layout.addWidget(self.input_field)

        lbl_hint = QLabel("Press <b>Enter</b> to submit &nbsp;•&nbsp; Press <b>Esc</b> to close")
        lbl_hint.setTextFormat(Qt.TextFormat.RichText)
        lbl_hint.setStyleSheet("color: #adadb8; font-size: 12px;")
        lbl_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_layout.addWidget(lbl_hint)

        backdrop_layout.addWidget(self.card)
        self.setCentralWidget(backdrop)

    def showEvent(self, event):
        super().showEvent(event)
        self._force_field_focus()
        QTimer.singleShot(40, self._force_field_focus)
        QTimer.singleShot(120, self._force_field_focus)

    def _force_field_focus(self):
        self.activateWindow()
        self.raise_()
        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                ctypes.windll.user32.SetForegroundWindow(hwnd)
                ctypes.windll.user32.SetActiveWindow(hwnd)
            except Exception:
                pass
        self.input_field.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self.input_field.selectAll()

    def submit(self):
        val = self.input_field.text().strip()
        if not val and "marker" in self.cmd.lower():
            val = self.overlay.twitch_channel
        log_debug("INPUT", f"Text input prompt submitted: cmd='{self.cmd}', value='{val}'")
        self.overlay.dispatch_twitch_call(self.cmd, val)
        self.close()

    def mousePressEvent(self, event):
        # Click outside the card closes the overlay
        if hasattr(self, "card") and not self.card.geometry().contains(event.pos()):
            log_debug("INPUT", f"Text input prompt clicked outside/closed for '{self.cmd}'")
            self.close()
        else:
            super().mousePressEvent(event)

    def eventFilter(self, obj, event):
        if obj == self.input_field and event.type() == event.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                log_debug("INPUT", f"Text input prompt dismissed with Escape for '{self.cmd}'")
                self.close()
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            log_debug("INPUT", f"Text input prompt dismissed with Escape for '{self.cmd}'")
            self.close()
        elif event.key() in [Qt.Key.Key_Return, Qt.Key.Key_Enter]:
            self.submit()
        else:
            super().keyPressEvent(event)

class StandardInputModal(QDialog):
    def __init__(self, command, parent_overlay):
        super().__init__()
        self.cmd = command
        self.overlay = parent_overlay
        self.setWindowTitle("Twitch Action - Input Required")
        self.setWindowIcon(get_app_icon())
        self.setFixedSize(450, 200)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(12)

        prompt_title = "<b>Execute Twitch Action</b>"
        placeholder = "Enter text..."
        if "[username]" in self.cmd.lower() or "shoutout" in self.cmd.lower():
            prompt_title = f"<b>Enter Target Twitch Username:</b><br><span style='color: gray; font-size: 12px;'>Action: {self.cmd}</span>"
            placeholder = "e.g. streamer_name"
        elif "announce" in self.cmd.lower():
            prompt_title = f"<b>Enter Chat Announcement Message:</b><br><span style='color: gray; font-size: 12px;'>Action: {self.cmd}</span>"
            placeholder = "e.g. Stream starting soon!"
        elif "marker" in self.cmd.lower():
            prompt_title = f"<b>Enter Stream Marker Description:</b><br><span style='color: gray; font-size: 12px;'>Action: {self.cmd}</span>"
            placeholder = "e.g. Epic boss victory"

        lbl = QLabel(prompt_title)
        lbl.setTextFormat(Qt.TextFormat.RichText)
        lbl.setStyleSheet("font-size: 14px;")
        layout.addWidget(lbl)

        self.input_field = QLineEdit()
        self.input_field.setMaxLength(140)
        self.input_field.setPlaceholderText(placeholder)
        self.input_field.setStyleSheet("font-size: 15px; padding: 6px 10px;")
        self.input_field.returnPressed.connect(self.submit)
        layout.addWidget(self.input_field)

        btn_box = QHBoxLayout()
        btn_box.setSpacing(10)
        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.clicked.connect(self.reject)
        
        self.btn_submit = QPushButton("Submit Action")
        self.btn_submit.setStyleSheet("background-color: #9146ff; color: white; font-weight: bold; padding: 6px 16px; border-radius: 4px;")
        self.btn_submit.clicked.connect(self.submit)
        
        btn_box.addStretch()
        btn_box.addWidget(self.btn_cancel)
        btn_box.addWidget(self.btn_submit)
        layout.addLayout(btn_box)

    def showEvent(self, event):
        super().showEvent(event)
        self.input_field.setFocus()
        self.input_field.selectAll()

    def submit(self):
        val = self.input_field.text().strip()
        if not val and "marker" in self.cmd.lower():
            val = self.overlay.twitch_channel
        log_debug("INPUT", f"Standard desktop modal submitted: cmd='{self.cmd}', value='{val}'")
        self.overlay.dispatch_twitch_call(self.cmd, val)
        self.accept()

class IdentificationOverlay(QMainWindow):
    def __init__(self, number, geometry, screen=None):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.winId()
        if screen and self.windowHandle():
            self.windowHandle().setScreen(screen)
        self.setGeometry(geometry)
        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                ctypes.windll.user32.SetWindowPos(
                    hwnd, -1,
                    geometry.x(), geometry.y(), geometry.width(), geometry.height(),
                    0x0010 | 0x0040
                )
            except Exception:
                pass
        lbl = QLabel(f"MONITOR #{number}", self)
        lbl.setStyleSheet("font-size: 72px; color: white; background: rgba(0,0,0,180); padding: 20px;")
        self.setCentralWidget(lbl)
        QTimer.singleShot(3000, self.close)

class RedBorderOverlay(QMainWindow):
    def __init__(self, app, splash=None):
        super().__init__()
        self.app = app
        self.app_dir = APP_DIR
        self.splash = splash
        
        # Check first run status before loading settings or writing files
        self.is_first_run = not os.path.exists(CONFIG_FILE)

        if self.splash:
            self.splash.set_status("Loading configuration...", 25)
        
        self.chronos_engine = ChronosEngine(self)
        self.cycler_engine = CyclerEngine(self)
        self.soundboard_engine = SoundboardEngine(self)
        self.auto_clip_engine = AutoClipEngine(self, app_dir=self.app_dir)
        self.auto_clip_engine.marker_triggered.connect(self._handle_auto_clip_marker)
        self.auto_clip_engine.secondary_peak_logged.connect(self._handle_auto_clip_secondary)
        self.auto_clip_engine.possible_peak_logged.connect(self._handle_auto_clip_possible)
        self._temp_alert_timer = QTimer(self)
        self._temp_alert_timer.setSingleShot(True)
        self._temp_alert_timer.timeout.connect(self._restore_from_temporary_alert)
        self._saved_overlay_state = None
        from moments_logger import MomentsLogger
        self.moments_logger = MomentsLogger(APP_DIR, parent=self)
        from deorbit_engine import IFTTTRuleEngine, DeOrbitSequenceEngine
        from streamlabs_client import get_streamlabs_client
        slobs_cli = get_streamlabs_client()
        self.ifttt_engine = IFTTTRuleEngine(overlay=self, slobs_client=slobs_cli, parent=self)
        self.deorbit_engine = DeOrbitSequenceEngine(overlay=self, slobs_client=slobs_cli, ifttt_engine=self.ifttt_engine, parent=self)
        from platform_gateway import MultiPlatformGateway
        self.platform_gateway = MultiPlatformGateway(overlay=self, parent=self)
        from plugin_engine import PluginManager
        self.plugin_manager = PluginManager(overlay=self, parent=self)
        from twitch_eventsub import TwitchEventSubClient
        self.twitch_eventsub = TwitchEventSubClient(parent=self)
        self.twitch_eventsub.chat_message_received.connect(self.plugin_manager.dispatch_chat_message)
        self.twitch_eventsub.channel_points_redeemed.connect(lambda p: self.plugin_manager.dispatch_event("channel_points", p))
        self.twitch_eventsub.bits_cheered.connect(lambda p: self.plugin_manager.dispatch_event("bits", p))
        if slobs_cli:
            slobs_cli.scene_switched.connect(lambda _id, name: self.ifttt_engine.fire_trigger("scene_switched", name))
            self._slobs_prev_live = False
            self._slobs_prev_rec = False
            if hasattr(slobs_cli, "streaming_status_changed"):
                def _on_slobs_stream_state(st):
                    s = str(st).lower()
                    if s == "live":
                        was_live = getattr(self, "_slobs_prev_live", False)
                        self._slobs_prev_live = True
                        if not was_live:
                            if hasattr(self, "auto_clip_engine") and self.auto_clip_engine and hasattr(self.auto_clip_engine, "start_new_session_log"):
                                self.auto_clip_engine.start_new_session_log("live")
                            if hasattr(self, "moments_logger") and self.moments_logger:
                                self.moments_logger.reset_session()
                            self.ifttt_engine.fire_trigger("stream_started")
                            if hasattr(self, "plugin_manager") and self.plugin_manager:
                                self.plugin_manager.dispatch_event("stream_started", {"source": "slobs", "status": s})
                    elif s in ("offline", "ended"):
                        self._slobs_prev_live = False
                        if hasattr(self, "auto_clip_engine") and self.auto_clip_engine and hasattr(self.auto_clip_engine, "close_session"):
                            self.auto_clip_engine.close_session()
                        self.ifttt_engine.fire_trigger("stream_ended")
                        if hasattr(self, "plugin_manager") and self.plugin_manager:
                            self.plugin_manager.dispatch_event("stream_ended", {"source": "slobs", "status": s})
                slobs_cli.streaming_status_changed.connect(_on_slobs_stream_state)
            if hasattr(slobs_cli, "recording_status_changed"):
                def _on_slobs_rec_state(st):
                    s = str(st).lower()
                    if s == "recording":
                        was_rec = getattr(self, "_slobs_prev_rec", False)
                        self._slobs_prev_rec = True
                        is_live = getattr(self, "_slobs_prev_live", False)
                        if not is_live and not was_rec:
                            if hasattr(self, "auto_clip_engine") and self.auto_clip_engine and hasattr(self.auto_clip_engine, "start_new_session_log"):
                                self.auto_clip_engine.start_new_session_log("rec")
                            if hasattr(self, "moments_logger") and self.moments_logger:
                                self.moments_logger.reset_session()
                            self.ifttt_engine.fire_trigger("recording_started")
                    elif s in ("offline", "stopped"):
                        self._slobs_prev_rec = False
                        if not getattr(self, "_slobs_prev_live", False):
                            if hasattr(self, "auto_clip_engine") and self.auto_clip_engine and hasattr(self.auto_clip_engine, "close_session"):
                                self.auto_clip_engine.close_session()
                slobs_cli.recording_status_changed.connect(_on_slobs_rec_state)
        self.input_manager = InputManager(overlay=self, parent=self)
        self.input_manager.trigger_action.connect(self._handle_input_action)
        self.load_settings()
        self.apply_log_storage_settings(save=False)

        # Local-only Agent Brain learning telemetry DB + loopback REST API (127.0.0.1)
        try:
            from brain_telemetry import BrainTelemetry
            from brain_api import BrainAPIServer
            self.brain_telemetry = BrainTelemetry(app_dir=self.app_dir)
            self.brain_api_server = BrainAPIServer(self.brain_telemetry, host="127.0.0.1", port=17899)
            self.brain_api_server.start()
        except Exception as e:
            log_debug("BRAIN", f"Agent Brain init skipped: {e}")
        if self.twitch_token and self.twitch_user_id and getattr(self, "role_profile", "streamer") != "content_creator":
            QTimer.singleShot(1500, self.start_twitch_eventsub)

        # Install UI action telemetry event filter on application
        try:
            from beta_telemetry_dialog import UIActionTelemetryFilter
            self.ui_telemetry_filter = UIActionTelemetryFilter(self)
            self.app.installEventFilter(self.ui_telemetry_filter)
            log_debug("SYSTEM", "UIActionTelemetryFilter installed on application.")
        except Exception as e:
            log_debug("SYSTEM", f"Failed to install UIActionTelemetryFilter: {e}")

        self.is_visible = False
        self.id_windows = []
        self.current_toast = None


        if self.splash:
            self.splash.set_status("Detecting display monitors...", 50)
        
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowIcon(get_app_icon())
        self.update_monitor_geometry(self.target_monitor_index)
        
        self.signaler = HotkeySignaler()
        self.signaler.trigger.connect(lambda: self.toggle_visibility())
        self._bound_activation_hotkey = ""
        self.rebind_activation_hotkey()
        
        self.macro_signaler = HotkeySignaler()
        self.macro_signaler.trigger.connect(self.evaluate_macro_trigger)
        
        self.flash_timer = QTimer(self)
        self.flash_timer.timeout.connect(self.process_flash_step)
        self.flash_direction = -1
        self._flash_phase = 1.0

        if self.splash:
            self.splash.set_status("Initializing system tray & hub...", 75)

        self.init_system_tray()
        self.settings_window = SettingsWindow(self)
        theme_manager.apply_theme_to_window(self.settings_window, getattr(self, "theme_preference", "system"))
        self.rebind_twitch_macros()
        self.apply_role_daemons()
        
        # Listen for OS Light/Dark theme changes live
        if hasattr(self.app, "styleHints"):
            try:
                self.app.styleHints().colorSchemeChanged.connect(self.on_system_theme_changed)
            except Exception:
                pass

        if getattr(self, "start_on_boot", False):
            set_autostart_registry(True)

        if self.splash:
            self.splash.finish_loading(callback=self._on_splash_done)
        else:
            self._on_splash_done()

    def _on_splash_done(self):
        from debug_logger import is_beta_build
        needs_wizard = bool(self.is_first_run or not getattr(self, "setup_wizard_completed", False))
        if needs_wizard:
            QTimer.singleShot(200, self.open_settings)
        elif is_beta_build() and not getattr(self, "beta_telemetry_acknowledged", False):
            QTimer.singleShot(250, lambda: self.show_beta_telemetry_dialog(force=False))

        if not needs_wizard and ("--settings" in sys.argv or "--hotkeys" in sys.argv):
            QTimer.singleShot(150, lambda: self.open_settings())
        if "--hotkeys" in sys.argv and hasattr(self, "settings_window"):
            QTimer.singleShot(250, lambda: self.settings_window.set_view_index(8))

        if getattr(self, "check_updates_on_startup", True):
            QTimer.singleShot(2500, self.run_startup_update_check)

    def show_beta_telemetry_dialog(self, force=False):
        try:
            from beta_telemetry_dialog import BetaTelemetryDialog
            parent_w = getattr(self, "settings_window", None) or self
            dlg = BetaTelemetryDialog(parent_w, overlay=self, force_view=force)
            dlg.exec()
        except Exception as e:
            log_debug("SYSTEM", f"Error displaying beta telemetry dialog: {e}")


    def on_system_theme_changed(self):
        pref = getattr(self, "theme_preference", "system")
        if pref == "system":
            if hasattr(self, "settings_window") and self.settings_window:
                self.settings_window.refresh_theme()

    def load_settings(self):
        self.target_monitor_index = 0
        self.border_thickness = 10
        self.border_color = QColor(255, 0, 0)
        self.border_opacity = 1.0
        self.is_flashing = False
        self.flash_speed_name = "Squirrel"
        self.activation_hotkey = "ctrl+add"
        self.primary_hotkey_enabled = False
        self.start_on_boot = False
        self.auto_launch_broadcast_app = False
        self.broadcast_app_exe = ""
        self.clip_vault_dir = ""
        self.logs_root_dir = ""
        self.log_retention_days = 0
        self.log_max_sessions = 0
        self.streamer_mode = False
        self.content_creator_mode = False
        self.debug_mode = False
        self.check_updates_on_startup = True
        self.auto_update_enabled = False
        from debug_logger import is_beta_build as _is_beta_build
        default_chan = "beta" if _is_beta_build() else "stable"
        self.update_channel = default_chan
        self.theme_preference = "system"
        self.sidebar_collapsed = False
        self.collapsed_categories = []
        self.setup_wizard_completed = False
        self.dpi_mode = "system"
        self.twitch_channel = ""
        self.twitch_login = ""
        self.twitch_client_id = "09inz20qnc8wbc7qemz9jl6kqf8iad"
        self.twitch_redirect_uri = "http://localhost:17563"
        self.twitch_user_id = ""
        self.twitch_display_name = ""
        self.twitch_broadcaster_type = ""
        self.twitch_token = ""
        self.twitch_macros = []
        self.director_settings = {}
        self.beta_telemetry_acknowledged = False
        self.launch_checklist = []
        self.launch_start_chrono = True
        self.launch_start_trivia = True
        self.launch_required_scene = ""
        self.launch_plugin_actions = {}

        # v4.0.0-beta.2 Role Profile, Creator Socials & Personal Discord Going-Live Webhook
        from discord_webhook import DEFAULT_GO_LIVE_TEMPLATE, deobfuscate_webhook_url
        self.role_profile = "streamer"
        self.director_subrole = "p2p"
        self.unlocked_tab_overrides = []
        self.creator_socials = {
            "youtube_handle": "",
            "kick_slug": "",
            "discord_invite": "",
            "tiktok_handle": "",
            "x_handle": "",
            "bluesky_handle": "",
        }
        self.discord_go_live = {
            "enabled": False,
            "webhook_url": "",
            "ping_target": "",
            "message_template": DEFAULT_GO_LIVE_TEMPLATE,
            "post_on_launch": False,
        }


        cfg_to_read = None
        if os.path.exists(CONFIG_FILE):
            cfg_to_read = CONFIG_FILE
        elif os.path.exists(LOCAL_CONFIG_FILE):
            cfg_to_read = LOCAL_CONFIG_FILE

        if cfg_to_read:
            try:
                with open(cfg_to_read, 'r') as f:
                    d = json.load(f)
                    self.target_monitor_index = d.get("monitor_index", 0)
                    self.border_thickness = d.get("thickness", 10)
                    self.border_color = QColor(d.get("color", "#ff0000"))
                    self.border_opacity = d.get("opacity", 1.0)
                    self.is_flashing = d.get("is_flashing", False)
                    self.flash_speed_name = d.get("flash_speed_name", "Squirrel")
                    self.activation_hotkey = normalize_hotkey(d.get("activation_hotkey", "ctrl+add"))
                    self.primary_hotkey_enabled = d.get("primary_hotkey_enabled", False)
                    self.start_on_boot = d.get("start_on_boot", False)
                    self.auto_launch_broadcast_app = bool(d.get("auto_launch_broadcast_app", False))
                    self.broadcast_app_exe = str(d.get("broadcast_app_exe", "") or "").strip()
                    self.clip_vault_dir = str(d.get("clip_vault_dir", "") or "").strip()
                    self.logs_root_dir = str(d.get("logs_root_dir", "") or "").strip()
                    self.log_retention_days = max(0, int(d.get("log_retention_days", 0) or 0))
                    self.log_max_sessions = max(0, int(d.get("log_max_sessions", 0) or 0))
                    if not self.clip_vault_dir:
                        ac_cfg = d.get("auto_clip_settings") or {}
                        if isinstance(ac_cfg, dict):
                            self.clip_vault_dir = str(ac_cfg.get("replay_dir", "") or "").strip()
                    self.streamer_mode = d.get("streamer_mode", False)
                    self.content_creator_mode = d.get("content_creator_mode", False)
                    self.debug_mode = d.get("debug_mode", False)
                    self.check_updates_on_startup = d.get("check_updates_on_startup", True)
                    self.auto_update_enabled = d.get("auto_update_enabled", False)
                    self.update_channel = d.get("update_channel", default_chan)
                    self.theme_preference = d.get("theme_preference", "system")
                    self.sidebar_collapsed = d.get("sidebar_collapsed", False)
                    self.collapsed_categories = d.get("collapsed_categories", [])
                    self.setup_wizard_completed = d.get("setup_wizard_completed", False)
                    self.dpi_mode = d.get("dpi_mode", "system")
                    self.beta_telemetry_acknowledged = d.get("beta_telemetry_acknowledged", False)
                    self.launch_checklist = d.get("launch_checklist", [])
                    self.launch_start_chrono = d.get("launch_start_chrono", True)
                    self.launch_start_trivia = d.get("launch_start_trivia", True)
                    self.launch_required_scene = str(d.get("launch_required_scene", "") or "").strip()
                    raw_lpa = d.get("launch_plugin_actions", {})
                    self.launch_plugin_actions = dict(raw_lpa) if isinstance(raw_lpa, dict) else {}
                    set_debug_mode(self.debug_mode)

                    self.twitch_channel = d.get("twitch_channel", "")
                    self.twitch_login = d.get("twitch_login", "")
                    loaded_client_id = d.get("twitch_client_id", self.twitch_client_id)
                    if loaded_client_id and loaded_client_id != "testclientid":
                        self.twitch_client_id = loaded_client_id
                    else:
                        self.twitch_client_id = "09inz20qnc8wbc7qemz9jl6kqf8iad"
                    self.twitch_redirect_uri = d.get("twitch_redirect_uri", "http://localhost:17563")
                    self.twitch_user_id = str(d.get("twitch_user_id", ""))
                    self.twitch_display_name = d.get("twitch_display_name", "")
                    self.twitch_broadcaster_type = d.get("twitch_broadcaster_type", "")
                    self.twitch_token = obfuscate(d.get("twitch_token_obf", ""))
                    self.twitch_macros = d.get("twitch_macros", [])
                    if not self.twitch_channel and (self.twitch_login or self.twitch_display_name):
                        self.twitch_channel = self.twitch_login or self.twitch_display_name
                    for m in self.twitch_macros:
                        if isinstance(m, dict):
                            if "hotkey" in m:
                                m["hotkey"] = normalize_hotkey(m["hotkey"])
                            if m.get("command") == "/marker":
                                m["command"] = "/marker [username]"
                    if hasattr(self, "chronos_engine") and self.chronos_engine and "chronos" in d:
                        self.chronos_engine.import_settings(d.get("chronos", {}))
                    if hasattr(self, "cycler_engine") and self.cycler_engine and "cycler" in d:
                        self.cycler_engine.import_settings(d.get("cycler", {}))
                    if hasattr(self, "auto_clip_engine") and self.auto_clip_engine and "autoclip" in d:
                        self.auto_clip_engine.import_settings(d.get("autoclip", {}))
                    if hasattr(self, "deorbit_engine") and self.deorbit_engine and "deorbit" in d:
                        self.deorbit_engine.import_settings(d.get("deorbit", {}))
                    if hasattr(self, "ifttt_engine") and self.ifttt_engine and "ifttt_rules" in d:
                        self.ifttt_engine.load_rules(d.get("ifttt_rules", []))
                    if hasattr(self, "platform_gateway") and self.platform_gateway and "gateway" in d:
                        self.platform_gateway.import_settings(d.get("gateway", {}))
                    self.director_settings = d.get("director", {})
                    if hasattr(self, "input_manager") and self.input_manager:
                        self.input_manager.load_bindings(d)

                    # v4.0.0-beta.2 Role Profile Migration & Loading
                    loaded_socials = d.get("creator_socials", {})
                    if isinstance(loaded_socials, dict):
                        for sk in self.creator_socials:
                            if sk in loaded_socials:
                                self.creator_socials[sk] = str(loaded_socials.get(sk, "") or "").strip()

                    loaded_disc = d.get("discord_go_live", {})
                    if isinstance(loaded_disc, dict):
                        self.discord_go_live["enabled"] = bool(loaded_disc.get("enabled", False))
                        self.discord_go_live["webhook_url"] = deobfuscate_webhook_url(loaded_disc.get("webhook_url_obf", ""))
                        self.discord_go_live["ping_target"] = str(loaded_disc.get("ping_target", "") or "").strip()
                        tpl = str(loaded_disc.get("message_template", "") or "").strip()
                        self.discord_go_live["message_template"] = tpl or DEFAULT_GO_LIVE_TEMPLATE
                        self.discord_go_live["post_on_launch"] = bool(loaded_disc.get("post_on_launch", False))

                    overrides = d.get("unlocked_tab_overrides", [])
                    if isinstance(overrides, list):
                        self.unlocked_tab_overrides = [int(x) for x in overrides if isinstance(x, int) or str(x).isdigit()]

                    if "role_profile" in d:
                        rp = str(d.get("role_profile", "streamer")).strip().lower()
                        self.role_profile = rp if rp in ("streamer", "content_creator", "director", "hybrid") else "streamer"
                        sub = str(d.get("director_subrole", "p2p")).strip().lower()
                        self.director_subrole = sub if sub in ("p2p", "lan", "chat_mod") else "p2p"
                    else:
                        # Backward-compatible migration from legacy config.json
                        dir_conn = str((self.director_settings or {}).get("conn_mode", "")).strip().lower()
                        if dir_conn == "webrtc_client":
                            self.role_profile = "director"
                            self.director_subrole = "p2p"
                        elif self.content_creator_mode and not self.streamer_mode:
                            self.role_profile = "content_creator"
                        elif self.streamer_mode:
                            self.role_profile = "streamer"
                        else:
                            self.role_profile = "streamer" if not self.setup_wizard_completed else "content_creator"

                    # Synchronize legacy boolean flags from role_profile
                    if self.role_profile in ("streamer", "hybrid"):
                        self.streamer_mode = True
                        self.content_creator_mode = True
                    elif self.role_profile == "content_creator":
                        self.streamer_mode = False
                        self.content_creator_mode = True
                    elif self.role_profile == "director":
                        self.streamer_mode = False
                        self.content_creator_mode = False
            except Exception as e:
                print(f"Error loading configuration: {e}")
        elif hasattr(self, "input_manager") and self.input_manager:
            self.input_manager.load_bindings({})

    def save_settings(self):
        for m in self.twitch_macros:
            if isinstance(m, dict):
                if "hotkey" in m:
                    m["hotkey"] = normalize_hotkey(m["hotkey"])
                if m.get("command") == "/marker":
                    m["command"] = "/marker [username]"

        d = {
            "monitor_index": self.target_monitor_index,
            "thickness": self.border_thickness,
            "color": self.border_color.name(),
            "opacity": self.border_opacity,
            "is_flashing": self.is_flashing,
            "flash_speed_name": self.flash_speed_name,
            "activation_hotkey": normalize_hotkey(self.activation_hotkey),
            "primary_hotkey_enabled": self.primary_hotkey_enabled,
            "start_on_boot": self.start_on_boot,
            "auto_launch_broadcast_app": getattr(self, "auto_launch_broadcast_app", False),
            "broadcast_app_exe": getattr(self, "broadcast_app_exe", ""),
            "clip_vault_dir": getattr(self, "clip_vault_dir", ""),
            "logs_root_dir": getattr(self, "logs_root_dir", ""),
            "log_retention_days": int(getattr(self, "log_retention_days", 0) or 0),
            "log_max_sessions": int(getattr(self, "log_max_sessions", 0) or 0),
            "streamer_mode": self.streamer_mode,
            "content_creator_mode": getattr(self, "content_creator_mode", False),
            "debug_mode": self.debug_mode,
            "check_updates_on_startup": self.check_updates_on_startup,
            "auto_update_enabled": self.auto_update_enabled,
            "update_channel": getattr(self, "update_channel", "stable"),
            "theme_preference": getattr(self, "theme_preference", "system"),
            "sidebar_collapsed": getattr(self, "sidebar_collapsed", False),
            "collapsed_categories": getattr(self, "collapsed_categories", []),
            "setup_wizard_completed": getattr(self, "setup_wizard_completed", False),
            "dpi_mode": getattr(self, "dpi_mode", "system"),
            "twitch_channel": self.twitch_channel,
            "twitch_login": getattr(self, "twitch_login", ""),
            "twitch_client_id": self.twitch_client_id,
            "twitch_redirect_uri": self.twitch_redirect_uri,
            "twitch_user_id": self.twitch_user_id,
            "twitch_display_name": self.twitch_display_name,
            "twitch_broadcaster_type": getattr(self, "twitch_broadcaster_type", ""),
            "twitch_token_obf": obfuscate(self.twitch_token),
            "twitch_macros": self.twitch_macros,
            "beta_telemetry_acknowledged": getattr(self, "beta_telemetry_acknowledged", False),
            "launch_checklist": getattr(self, "launch_checklist", []),
            "launch_start_chrono": getattr(self, "launch_start_chrono", True),
            "launch_start_trivia": getattr(self, "launch_start_trivia", True),
            "launch_required_scene": getattr(self, "launch_required_scene", ""),
            "launch_plugin_actions": dict(getattr(self, "launch_plugin_actions", {}) or {}),
            "role_profile": getattr(self, "role_profile", "streamer"),
            "director_subrole": getattr(self, "director_subrole", "p2p"),
            "unlocked_tab_overrides": list(getattr(self, "unlocked_tab_overrides", []) or []),
            "creator_socials": dict(getattr(self, "creator_socials", {}) or {}),
            "discord_go_live": self._export_discord_go_live(),
        }
        if hasattr(self, "chronos_engine") and self.chronos_engine:
            d["chronos"] = self.chronos_engine.export_settings()
        if hasattr(self, "cycler_engine") and self.cycler_engine:
            d["cycler"] = self.cycler_engine.export_settings()
        if hasattr(self, "auto_clip_engine") and self.auto_clip_engine:
            d["autoclip"] = self.auto_clip_engine.export_settings()
        if hasattr(self, "deorbit_engine") and self.deorbit_engine:
            d["deorbit"] = self.deorbit_engine.export_settings()
        if hasattr(self, "ifttt_engine") and self.ifttt_engine:
            d["ifttt_rules"] = self.ifttt_engine.export_rules()
        if hasattr(self, "platform_gateway") and self.platform_gateway:
            d["gateway"] = self.platform_gateway.export_settings()
        if hasattr(self, "settings_window") and self.settings_window and hasattr(self.settings_window, "tab_director"):
            self.director_settings = self.settings_window.tab_director.export_settings()
        if hasattr(self, "director_settings") and self.director_settings:
            d["director"] = self.director_settings
        if hasattr(self, "settings_window") and self.settings_window and hasattr(self.settings_window, "tab_launch"):
            tl = self.settings_window.tab_launch
            chks = getattr(tl, "_custom_checkboxes", [])
            if chks:
                self.launch_checklist = [{"text": chk.text(), "checked": chk.isChecked()} for chk, _ in chks]
                d["launch_checklist"] = self.launch_checklist
            if hasattr(tl, "chk_launch_chrono"):
                self.launch_start_chrono = tl.chk_launch_chrono.isChecked()
                d["launch_start_chrono"] = self.launch_start_chrono
            if hasattr(tl, "chk_launch_trivia"):
                self.launch_start_trivia = tl.chk_launch_trivia.isChecked()
                d["launch_start_trivia"] = self.launch_start_trivia
        if hasattr(self, "input_manager") and self.input_manager:
            self.input_manager.save_bindings_to_config(d)

        # Save to primary APPDATA location
        try:
            with open(CONFIG_FILE, 'w', encoding="utf-8") as f:
                json.dump(d, f, indent=4)
        except Exception as e:
            print(f"Error saving APPDATA config: {e}")

        # Only mirror config.json beside source scripts during local non-frozen dev runs;
        # never mutate the read-only _internal install directory in frozen builds.
        if not getattr(sys, "frozen", False):
            try:
                with open(LOCAL_CONFIG_FILE, 'w', encoding="utf-8") as f:
                    json.dump(d, f, indent=4)
            except Exception:
                pass

    def set_streamer_mode(self, enabled):
        self.streamer_mode = bool(enabled)
        if hasattr(self, "auto_clip_engine") and self.auto_clip_engine:
            self.auto_clip_engine.set_streamer_mode(self.streamer_mode or getattr(self, "content_creator_mode", False))
        self.save_settings()
        log_debug("SYSTEM", f"Streamer mode toggled: {'ENABLED' if self.streamer_mode else 'DISABLED'}")

    def set_content_creator_mode(self, enabled):
        self.content_creator_mode = bool(enabled)
        if hasattr(self, "auto_clip_engine") and self.auto_clip_engine:
            self.auto_clip_engine.set_streamer_mode(getattr(self, "streamer_mode", False) or self.content_creator_mode)
        self.save_settings()
        log_debug("SYSTEM", f"Content Creator mode toggled: {'ENABLED' if self.content_creator_mode else 'DISABLED'}")

    def _export_discord_go_live(self) -> dict:
        from discord_webhook import DEFAULT_GO_LIVE_TEMPLATE, obfuscate_webhook_url
        d_cfg = getattr(self, "discord_go_live", {}) or {}
        return {
            "enabled": bool(d_cfg.get("enabled", False)),
            "webhook_url_obf": obfuscate_webhook_url(str(d_cfg.get("webhook_url", ""))),
            "ping_target": str(d_cfg.get("ping_target", "") or ""),
            "message_template": str(d_cfg.get("message_template", "") or DEFAULT_GO_LIVE_TEMPLATE),
            "post_on_launch": bool(d_cfg.get("post_on_launch", False)),
        }

    def set_role_profile(self, role_profile: str, director_subrole: str | None = None, *, save: bool = True):
        """
        Switches the active role profile (`streamer`, `content_creator`, `director`, `hybrid`)
        non-destructively, syncing legacy flags, UI visibility, and background daemons.
        """
        rp = (role_profile or "streamer").strip().lower()
        if rp not in ("streamer", "content_creator", "director", "hybrid"):
            rp = "streamer"
        self.role_profile = rp

        if director_subrole is not None:
            sub = (director_subrole or "p2p").strip().lower()
            if sub in ("p2p", "lan", "chat_mod"):
                self.director_subrole = sub

        # Sync legacy boolean flags for backward compatibility
        if rp in ("streamer", "hybrid"):
            self.streamer_mode = True
            self.content_creator_mode = True
        elif rp == "content_creator":
            self.streamer_mode = False
            self.content_creator_mode = True
        elif rp == "director":
            self.streamer_mode = False
            self.content_creator_mode = False

        self.apply_role_daemons()

        sw = getattr(self, "settings_window", None)
        if sw and hasattr(sw, "update_role_profile_state"):
            sw.update_role_profile_state()

        if save:
            self.save_settings()
        log_debug("SYSTEM", f"Role profile switched -> {self.role_profile} (subrole={getattr(self, 'director_subrole', 'p2p')})")

    def apply_role_daemons(self):
        """Starts or sleeps background listeners/timers according to the active role_profile."""
        role = getattr(self, "role_profile", "streamer")
        sub = getattr(self, "director_subrole", "p2p")

        # 1. AutoClipEngine 20Hz WASAPI capture
        if hasattr(self, "auto_clip_engine") and self.auto_clip_engine:
            self.auto_clip_engine.set_streamer_mode(role in ("streamer", "content_creator", "hybrid"))

        # 2. StreamlabsClient watchdog & transport
        try:
            from streamlabs_client import get_streamlabs_client
            slobs = get_streamlabs_client()
            if slobs:
                if role == "director" and sub == "chat_mod":
                    if hasattr(slobs, "pause_watchdog"):
                        slobs.pause_watchdog()
                else:
                    if role == "director" and sub == "p2p":
                        slobs.configure_connection(mode="webrtc_client")
                    elif role in ("streamer", "hybrid") or (role == "director" and sub == "lan"):
                        ds = getattr(self, "director_settings", {}) or {}
                        cfg_mode = str(ds.get("conn_mode", "local") or "local").strip().lower()
                        if cfg_mode == "webrtc_client" or (role == "director" and sub == "lan"):
                            cfg_mode = "remote" if (role == "director" and sub == "lan") else "local"
                        try:
                            r_port = int(ds.get("remote_port", 59650))
                        except Exception:
                            r_port = 59650
                        slobs.configure_connection(
                            mode=cfg_mode,
                            host=str(ds.get("remote_host", "127.0.0.1") or "127.0.0.1"),
                            port=r_port,
                            token=str(ds.get("api_key", "") or ""),
                        )
                    if hasattr(slobs, "resume_watchdog"):
                        slobs.resume_watchdog()
                    if not slobs.is_connected():
                        slobs.connect_client()
        except Exception as e:
            log_debug("SYSTEM", f"apply_role_daemons slobs error: {e}")

        # 3. TwitchEventSubClient
        if hasattr(self, "twitch_eventsub") and self.twitch_eventsub:
            if role == "content_creator":
                try:
                    self.twitch_eventsub.stop()
                except Exception:
                    pass
            elif getattr(self, "twitch_token", "") and getattr(self, "twitch_user_id", ""):
                try:
                    if not self.twitch_eventsub.isRunning():
                        self.start_twitch_eventsub()
                except Exception:
                    pass

        # 4. MultiPlatformGateway 20s YouTube health watchdog
        if hasattr(self, "platform_gateway") and self.platform_gateway:
            gw = self.platform_gateway
            if role in ("content_creator", "director"):
                if hasattr(gw, "_watchdog_timer") and gw._watchdog_timer:
                    gw._watchdog_timer.stop()
            elif hasattr(gw, "start_watchdog_if_ready"):
                gw.start_watchdog_if_ready()

        # 5. PluginManager host-only service_provider plugins
        if hasattr(self, "plugin_manager") and self.plugin_manager and hasattr(self.plugin_manager, "apply_role_profile"):
            self.plugin_manager.apply_role_profile(role)

        # 6. SettingsWindow sub-tabs (StreamLaunchTab 4s telemetry & DirectorTab LAN/WebRTC bridges)
        sw = getattr(self, "settings_window", None)
        if sw:
            if hasattr(sw, "tab_launch") and sw.tab_launch:
                if role in ("streamer", "hybrid") and hasattr(sw.tab_launch, "start_telemetry"):
                    sw.tab_launch.start_telemetry()
                elif hasattr(sw.tab_launch, "stop_telemetry"):
                    sw.tab_launch.stop_telemetry()
            if hasattr(sw, "tab_director") and sw.tab_director and hasattr(sw.tab_director, "teardown_role_bridges"):
                sw.tab_director.teardown_role_bridges(role)

    def dispatch_discord_webhook(self, custom_message: str = "", force: bool = False) -> tuple[bool, str]:
        """Dispatches a Going-Live or IFTTT embed to the user's own Discord webhook."""
        from discord_webhook import (
            DEFAULT_GO_LIVE_TEMPLATE,
            DiscordGoingLiveService,
            build_going_live_payload,
        )
        if not hasattr(self, "discord_service") or self.discord_service is None:
            self.discord_service = DiscordGoingLiveService(parent=self)

        d_cfg = getattr(self, "discord_go_live", {}) or {}
        if not d_cfg.get("enabled", False) and not force:
            return False, "Discord Going-Live webhook is disabled."

        url_secret = str(d_cfg.get("webhook_url", "") or "").strip()
        sw = getattr(self, "settings_window", None)
        tg = getattr(sw, "tab_gateway", None) if sw else None
        td = getattr(sw, "tab_director", None) if sw else None

        channel = (getattr(self, "twitch_display_name", "") or getattr(self, "twitch_channel", "") or getattr(self, "twitch_login", "") or "").strip()
        if not channel and getattr(self, "platform_gateway", None):
            channel = (self.platform_gateway.kick_channel_slug or self.platform_gateway.yt_channel_title or "").strip()

        title = tg.txt_meta_title.text().strip() if tg and hasattr(tg, "txt_meta_title") else ""
        category = tg.txt_meta_category.text().strip() if tg and hasattr(tg, "txt_meta_category") else ""

        stream_url = (getattr(td, "stream_url", "") or "").strip() if td else ""
        if not stream_url and getattr(self, "twitch_channel", ""):
            stream_url = f"https://twitch.tv/{self.twitch_channel.lstrip('@')}"
        elif not stream_url and getattr(self, "platform_gateway", None) and self.platform_gateway.kick_channel_slug:
            stream_url = f"https://kick.com/{self.platform_gateway.kick_channel_slug.lstrip('@')}"

        gw = getattr(self, "platform_gateway", None)
        active_plats = gw.get_active_destinations() if gw and hasattr(gw, "get_active_destinations") else ["twitch"]
        plat_str = ", ".join(p.capitalize() for p in active_plats) if active_plats else "Twitch"
        primary_plat = active_plats[0] if active_plats else "twitch"

        payload = build_going_live_payload(
            channel=channel,
            title=title,
            category=category,
            url=stream_url,
            platforms=plat_str,
            primary_platform=primary_plat,
            ping_target=str(d_cfg.get("ping_target", "") or ""),
            message_template=str(d_cfg.get("message_template", "") or DEFAULT_GO_LIVE_TEMPLATE),
            custom_message=custom_message,
        )
        return self.discord_service.dispatch_async(url_secret, payload, force=force)

    def set_debug_mode(self, enabled):
        self.debug_mode = bool(enabled)
        set_debug_mode(self.debug_mode)
        self.save_settings()
        log_debug("SYSTEM", f"Debug logging toggled: {'ENABLED' if self.debug_mode else 'DISABLED'}")

    def set_update_settings(self, check_on_startup=None, auto_update=None, channel=None):
        if check_on_startup is not None:
            self.check_updates_on_startup = bool(check_on_startup)
        if auto_update is not None:
            self.auto_update_enabled = bool(auto_update)
        if channel is not None:
            self.update_channel = str(channel)
        self.save_settings()
        log_debug("SYSTEM", f"Update settings saved: check_on_startup={self.check_updates_on_startup}, auto_update={self.auto_update_enabled}, channel={self.update_channel}")

    def run_startup_update_check(self):
        log_debug("UPDATER", f"Running startup update check (channel: {getattr(self, 'update_channel', 'stable')})...")
        self.startup_check_worker = UpdateCheckWorker(CURRENT_VERSION, channel=getattr(self, "update_channel", "stable"))
        self.startup_check_worker.update_available.connect(self.on_startup_update_found)
        self.startup_check_worker.start()

    def on_startup_update_found(self, latest_tag, release_url, download_url, notes):
        log_debug("UPDATER", f"Startup check found update: {latest_tag}")
        if self.auto_update_enabled and download_url:
            log_debug("UPDATER", f"Auto-update enabled. Starting background download for {latest_tag}...")
            temp_exe = os.path.join(APP_DIR, f"StreamerCalyx_new_{latest_tag}.exe")
            self.bg_download_worker = DownloadWorker(download_url, temp_exe)
            self.bg_download_worker.finished.connect(lambda p: self.on_bg_download_finished(p, latest_tag))
            self.bg_download_worker.start()
        else:
            msg_box = QMessageBox()
            msg_box.setWindowTitle("Application Update Available")
            msg_box.setWindowIcon(get_app_icon())
            theme_manager.apply_theme_to_window(msg_box, getattr(self, "theme_preference", "system"))
            msg_box.setText(
                f"<b>A new version of Streamer Calyx is available!</b><br><br>"
                f"Installed Version: <b>{get_full_version_string()}</b><br>"
                f"Latest Version: <b>{latest_tag}</b><br><br>"
                f"Would you like to download and install this update now?"
            )
            msg_box.setTextFormat(Qt.TextFormat.RichText)
            btn_now = msg_box.addButton("Download Now", QMessageBox.ButtonRole.AcceptRole)
            btn_later = msg_box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
            msg_box.setDefaultButton(btn_now)
            msg_box.exec()

            if msg_box.clickedButton() == btn_now:
                self.open_settings()
                if hasattr(self.settings_window, "tabs"):
                    self.settings_window.tabs.setCurrentIndex(4)  # System tab
                if hasattr(self.settings_window, "tab_system"):
                    self.settings_window.tab_system.latest_tag = latest_tag
                    self.settings_window.tab_system.latest_download_url = download_url
                    self.settings_window.tab_system.latest_release_url = release_url
                    self.settings_window.tab_system.lbl_update_status.setText(f"<span style='color: #57F287; font-weight: bold;'>🎉 Update Available: {latest_tag}!</span>")
                    if download_url:
                        self.settings_window.tab_system.btn_download_update.setText(f"🚀 Download && Install Update ({latest_tag})")
                        self.settings_window.tab_system.btn_download_update.setVisible(True)
                        self.settings_window.tab_system.btn_download_update.setEnabled(True)
                        self.settings_window.tab_system.download_update_clicked()

    def on_bg_download_finished(self, downloaded_path, tag):
        log_debug("UPDATER", f"Background download completed: {downloaded_path}")
        msg_box = QMessageBox()
        msg_box.setWindowTitle("Update Ready to Install")
        msg_box.setWindowIcon(get_app_icon())
        theme_manager.apply_theme_to_window(msg_box, getattr(self, "theme_preference", "system"))
        msg_box.setText(
            f"<b>Update {tag} has been downloaded automatically!</b><br><br>"
            f"The application needs to restart to apply the new version.<br><br>"
            f"Restart now?"
        )
        msg_box.setTextFormat(Qt.TextFormat.RichText)
        btn_restart = msg_box.addButton("Restart Now", QMessageBox.ButtonRole.AcceptRole)
        btn_later = msg_box.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        msg_box.setDefaultButton(btn_restart)
        msg_box.exec()

        if msg_box.clickedButton() == btn_restart:
            ok, msg = apply_update_and_restart(downloaded_path)
            if ok:
                self.close_application()
            else:
                QMessageBox.information(None, "Update Note", f"{msg}\n\nDownloaded update saved to:\n{downloaded_path}")

    def open_debug_log(self):
        try:
            if not os.path.exists(DEBUG_LOG_FILE):
                with open(DEBUG_LOG_FILE, "w", encoding="utf-8") as f:
                    f.write(f"=== Streamer Calyx Debug Log ({get_full_version_string()}) ===\n")
            os.startfile(DEBUG_LOG_FILE)
            log_debug("SYSTEM", "Opened debug.txt in default viewer")
        except Exception as e:
            print(f"Error opening debug log: {e}")

    def open_crash_log(self):
        try:
            from debug_logger import get_crash_log_path
            p = get_crash_log_path()
            if p:
                if not os.path.exists(p):
                    with open(p, "w", encoding="utf-8") as f:
                        f.write("=== Streamer Calyx Crash Log ===\nNo crashes recorded.\n")
                os.startfile(p)
                log_debug("SYSTEM", "Opened crash_log.txt in default viewer")
        except Exception as e:
            print(f"Error opening crash log: {e}")

    def set_primary_hotkey_enabled(self, enabled):
        self.primary_hotkey_enabled = bool(enabled)
        self.rebind_activation_hotkey()
        self.save_settings()
        log_debug("SYSTEM", f"Primary highlight hotkey toggled: {'ENABLED' if self.primary_hotkey_enabled else 'DISABLED'}")

    def set_start_on_boot(self, enabled):
        self.start_on_boot = bool(enabled)
        set_autostart_registry(self.start_on_boot)
        self.save_settings()
        log_debug("SYSTEM", f"Windows startup auto-launch toggled: {'ENABLED' if self.start_on_boot else 'DISABLED'}")

    def set_auto_launch_broadcast_app(self, enabled):
        self.auto_launch_broadcast_app = bool(enabled)
        self.save_settings()
        log_debug("SYSTEM", f"Auto-launch OBS/SLOBS on Go for Launch toggled: {'ENABLED' if self.auto_launch_broadcast_app else 'DISABLED'}")

    def apply_log_storage_settings(self, save: bool = True):
        """Applies the user's log filing-cabinet root folder and retention rules to Auto-Clip & Moments Logger."""
        root = str(getattr(self, "logs_root_dir", "") or "").strip()
        days = max(0, int(getattr(self, "log_retention_days", 0) or 0))
        cap = max(0, int(getattr(self, "log_max_sessions", 0) or 0))
        ac = getattr(self, "auto_clip_engine", None)
        if ac:
            if hasattr(ac, "set_logs_root_dir"):
                ac.set_logs_root_dir(root)
            ac.log_retention_days = days
            ac.log_max_sessions = cap
        ml = getattr(self, "moments_logger", None)
        if ml and hasattr(ml, "set_logs_root_dir"):
            ml.set_logs_root_dir(root)
        if save:
            self.save_settings()

    def set_clip_vault_dir(self, path: str, save: bool = True):
        """Syncs Clip Vault / Replay folder across overlay config, AutoClipEngine, SystemTab, and AutoClipTab."""
        clean = str(path or "").strip()
        self.clip_vault_dir = clean
        ac = getattr(self, "auto_clip_engine", None)
        if ac:
            ac.replay_dir = clean
        sw = getattr(self, "settings_window", None)
        if sw:
            if hasattr(sw, "tab_system") and hasattr(sw.tab_system, "txt_clip_vault_dir"):
                w = sw.tab_system.txt_clip_vault_dir
                if w.text().strip() != clean:
                    w.blockSignals(True)
                    w.setText(clean)
                    w.blockSignals(False)
            if hasattr(sw, "tab_autoclip"):
                ta = sw.tab_autoclip
                if hasattr(ta, "txt_replay_dir") and ta.txt_replay_dir.text().strip() != clean:
                    ta.txt_replay_dir.blockSignals(True)
                    ta.txt_replay_dir.setText(clean)
                    ta.txt_replay_dir.blockSignals(False)
                if hasattr(ta, "clip_vault") and ta.clip_vault:
                    auto_ren = bool(getattr(ac, "auto_rename_replays", True))
                    ta.clip_vault.set_replay_dir(clean, auto_ren)
        if save:
            self.save_settings()

    def rebind_activation_hotkey(self, new_hotkey=None):
        if new_hotkey is not None:
            self.activation_hotkey = normalize_hotkey(new_hotkey)

        if hasattr(self, "input_manager") and self.input_manager:
            self.input_manager.set_binding(
                "primary_overlay",
                "keyboard",
                self.activation_hotkey,
                hold=0.0,
                enabled=self.primary_hotkey_enabled
            )
            return

        if sys.platform == "win32":
            from input_manager import get_global_hotkey_dispatcher, parse_win32_hotkey
            dispatcher = get_global_hotkey_dispatcher()
            if getattr(self, "_bound_activation_hotkey_ids", None):
                dispatcher.unregister(self._bound_activation_hotkey_ids)
                self._bound_activation_hotkey_ids = []
            if self.primary_hotkey_enabled and self.activation_hotkey and parse_win32_hotkey(self.activation_hotkey):
                ids = dispatcher.register(self.activation_hotkey, lambda: self.signaler.trigger.emit(0))
                self._bound_activation_hotkey_ids = ids
                self._bound_activation_hotkey = self.activation_hotkey if ids else ""
                if ids:
                    log_debug("HOTKEY", f"Primary activation hotkey bound via RegisterHotKey: '{self.activation_hotkey}'")
                return

        self._bound_activation_hotkey = ""
        log_debug("HOTKEY", "Primary activation hotkey is disabled or empty")

    def rebind_twitch_macros(self):
        if hasattr(self, "input_manager") and self.input_manager:
            for i in range(10):
                aid = f"macro_{i}"
                if i < len(self.twitch_macros):
                    hk = self.twitch_macros[i].get("hotkey", "")
                    if hk and hk not in ["set hotkey...", "Press Key...", "Press key(s)..."]:
                        norm_hk = normalize_hotkey(hk)
                        self.twitch_macros[i]["hotkey"] = norm_hk
                        self.input_manager.set_binding(aid, "keyboard", norm_hk, hold=0.0, enabled=True)
                    else:
                        if aid in self.input_manager.bindings and self.input_manager.bindings[aid].get("binding"):
                            self.input_manager.clear_binding(aid)
                else:
                    if aid in self.input_manager.bindings and self.input_manager.bindings[aid].get("binding"):
                        self.input_manager.clear_binding(aid)
            return

        if sys.platform == "win32":
            from input_manager import get_global_hotkey_dispatcher, parse_win32_hotkey
            dispatcher = get_global_hotkey_dispatcher()
            for hk_ids in getattr(self, "_bound_macro_hotkey_ids", []):
                dispatcher.unregister(hk_ids)
            self._bound_macro_hotkey_ids = []
            for i, m in enumerate(self.twitch_macros):
                hk = m.get("hotkey", "")
                if hk and hk not in ["set hotkey...", "Press Key...", "Press key(s)..."]:
                    norm_hk = normalize_hotkey(hk)
                    m["hotkey"] = norm_hk
                    if parse_win32_hotkey(norm_hk):
                        ids = dispatcher.register(norm_hk, lambda idx=i: self.macro_signaler.trigger.emit(idx))
                        if ids:
                            self._bound_macro_hotkey_ids.append(ids)

    def _handle_input_action(self, action_id):
        log_debug("INPUT", f"Unified input action triggered: {action_id}")
        if action_id.startswith("plugin.") and hasattr(self, "input_manager") and self.input_manager:
            try:
                self.input_manager.trigger_dynamic_callback(action_id)
            except Exception as e:
                log_debug("INPUT_ERR", f"Plugin hotkey callback error ({action_id}): {e}")
            return
        if action_id == "primary_overlay":
            self.signaler.trigger.emit(0)
        elif action_id.startswith("macro_"):
            try:
                idx = int(action_id.split("_")[1])
                self.macro_signaler.trigger.emit(idx)
            except Exception as e:
                log_debug("INPUT_ERR", f"Error dispatching macro {action_id}: {e}")
        elif action_id == "chronos_toggle":
            if hasattr(self, "chronos_engine") and self.chronos_engine:
                self.chronos_engine.toggle_start_pause()
                log_debug("CHRONOS", "Toggled Chronos timer via hotkey/peripheral")
        elif action_id == "chronos_reset":
            if hasattr(self, "chronos_engine") and self.chronos_engine:
                self.chronos_engine.reset()
                log_debug("CHRONOS", "Reset Chronos timer via hotkey/peripheral")
        elif action_id == "cycler_next":
            if hasattr(self, "cycler_engine") and self.cycler_engine:
                self.cycler_engine.next_item()
                log_debug("CYCLER", "Next cycler item via hotkey/peripheral")
        elif action_id == "cycler_prev":
            if hasattr(self, "cycler_engine") and self.cycler_engine:
                self.cycler_engine.prev_item()
                log_debug("CYCLER", "Prev cycler item via hotkey/peripheral")
        elif action_id == "cycler_pause":
            if hasattr(self, "cycler_engine") and self.cycler_engine:
                self.cycler_engine.toggle_start_pause()
                log_debug("CYCLER", "Toggled cycler pause via hotkey/peripheral")
        elif action_id == "director_toggle":
            if hasattr(self, "settings_window") and self.settings_window and hasattr(self.settings_window, "tab_director"):
                self.settings_window.tab_director.toggle_director_panel()
                log_debug("DIRECTOR", "Toggled Director Panel dock via hotkey/peripheral")
        elif action_id.startswith("director_scene_"):
            try:
                sc_idx = int(action_id.split("_")[-1]) - 1
                if hasattr(self, "settings_window") and self.settings_window and hasattr(self.settings_window, "tab_director"):
                    td = self.settings_window.tab_director
                    if 0 <= sc_idx < len(td.scenes):
                        sc = td.scenes[sc_idx]
                        target = sc.get("id") or sc.get("name")
                        if td.slobs_client and td.slobs_client.is_connected():
                            td.slobs_client.make_scene_active(target)
                        if td.panel_window:
                            for btn in td.panel_window.scene_buttons:
                                if btn.scene_id == sc_idx:
                                    td.panel_window._on_scene_clicked(sc_idx, sc.get("name"), btn)
                                    break
                        log_debug("DIRECTOR", f"Switched scene {sc_idx + 1} ({target}) via hotkey/peripheral")
            except Exception as e:
                log_debug("INPUT_ERR", f"Error dispatching scene switch {action_id}: {e}")
        elif action_id.startswith("director_mute_"):
            try:
                aud_idx = int(action_id.split("_")[-1]) - 1
                if hasattr(self, "settings_window") and self.settings_window and hasattr(self.settings_window, "tab_director"):
                    td = self.settings_window.tab_director
                    if 0 <= aud_idx < len(td.audio_toggles):
                        aud = td.audio_toggles[aud_idx]
                        new_state = not aud.get("muted", False)
                        aud["muted"] = new_state
                        target = aud.get("id") or aud.get("name")
                        if td.slobs_client and td.slobs_client.is_connected():
                            td.slobs_client.set_audio_muted(target, new_state)
                        if td.panel_window:
                            for abtn in td.panel_window.audio_buttons:
                                if abtn.audio_id == aud_idx:
                                    abtn.set_muted(new_state)
                                    break
                        log_debug("DIRECTOR", f"Toggled audio mute {aud_idx + 1} ({target} -> {new_state}) via hotkey/peripheral")
            except Exception as e:
                log_debug("INPUT_ERR", f"Error dispatching audio mute {action_id}: {e}")
        elif action_id == "soundboard_stop_all":
            if hasattr(self, "soundboard_engine") and self.soundboard_engine:
                self.soundboard_engine.stop_all()
                log_debug("SOUNDBOARD", "Emergency silence: stopped all soundboard playback via hotkey/peripheral")
        elif action_id.startswith("soundboard_clip_"):
            clip_id = action_id.replace("soundboard_clip_", "")
            if hasattr(self, "soundboard_engine") and self.soundboard_engine:
                self.soundboard_engine.toggle_clip(clip_id)
                log_debug("SOUNDBOARD", f"Toggled soundboard clip {clip_id} via hotkey/peripheral")
        elif action_id == "moment_bookmark":
            self.log_manual_moment("Manual Moment Bookmark", source="Hotkey")

    def log_manual_moment(self, description: str = "Manual Moment Bookmark", source: str = "Hotkey"):
        if hasattr(self, "moments_logger") and self.moments_logger:
            entry = self.moments_logger.log_moment(description=description, source=source)
            try:
                self.flash_temporary_alert(duration_ms=700, color=QColor("#10b981"))
            except Exception:
                pass
            return entry
        return None

    def evaluate_macro_trigger(self, slot_index):
        if slot_index >= len(self.twitch_macros): return
        cmd = self.twitch_macros[slot_index]["command"]
        log_debug("MACRO", f"Triggered macro slot {slot_index}: command='{cmd}'")
        if cmd in ["/marker [username]", "/marker"]:
            # Drop marker across all enabled broadcast destinations without interrupting gameplay
            if hasattr(self, "platform_gateway") and self.platform_gateway:
                self.platform_gateway.dispatch_marker(self.twitch_channel or "Highlight")
            else:
                self.dispatch_twitch_call(cmd, self.twitch_channel)
        elif "[description]" in cmd or "[username]" in cmd:
            if self.streamer_mode:
                log_debug("INPUT", f"Showing transparent in-game HUD overlay for command='{cmd}'")
                self.input_ui = TextInputOverlay(cmd, self)
                self.input_ui.show()
            else:
                log_debug("INPUT", f"Showing standard desktop modal dialog for command='{cmd}'")
                self.modal_ui = StandardInputModal(cmd, self)
                self.modal_ui.exec()
        else:
            self.dispatch_twitch_call(cmd, "")

    def start_twitch_eventsub(self):
        if not getattr(self, "twitch_eventsub", None):
            return
        if not self.twitch_token or not self.twitch_user_id:
            return
        # If broadcaster_type wasn't cached yet, fetch it once from Helix before subscribing
        if not getattr(self, "twitch_broadcaster_type", ""):
            try:
                from settings_ui import fetch_twitch_broadcaster_type
                btype = fetch_twitch_broadcaster_type(self.twitch_token, self.twitch_client_id, self.twitch_login or self.twitch_channel)
                if btype:
                    self.twitch_broadcaster_type = btype
                    self.save_settings()
            except Exception:
                pass
        self.twitch_eventsub.configure(
            token=self.twitch_token,
            client_id=self.twitch_client_id,
            broadcaster_id=self.twitch_user_id,
            user_id=self.twitch_user_id,
            channel=self.twitch_channel,
            broadcaster_type=getattr(self, "twitch_broadcaster_type", ""),
        )
        self.twitch_eventsub.start()

    def dispatch_twitch_call(self, command, argument, silent_success: bool = False, silent_all: bool = False):
        log_debug("TWITCH", f"Dispatching command='{command}', argument='{argument}' (channel='{self.twitch_channel}', user_id='{self.twitch_user_id}')")
        worker = TwitchCommandWorker(
            command=command,
            argument=argument,
            token=self.twitch_token,
            client_id=self.twitch_client_id,
            channel_name=self.twitch_channel,
            user_id=self.twitch_user_id
        )
        self.worker = worker
        if not hasattr(self, "_twitch_workers") or self._twitch_workers is None:
            self._twitch_workers = []
        self._twitch_workers.append(worker)
        worker.finished.connect(
            lambda w=worker: self._twitch_workers.remove(w) if w in self._twitch_workers else None
        )

        def _on_done(message, is_success):
            if silent_all:
                log_debug("TWITCH_RESPONSE", f"Silent(all) Success={is_success} | message='{message}'")
                return
            if silent_success and is_success:
                log_debug("TWITCH_RESPONSE", f"Silent(success) message='{message}'")
                return
            self.on_twitch_worker_result(message, is_success)

        worker.result_signal.connect(_on_done)
        worker.start()

    def show_hud_toast(self, message, is_success):
        try:
            if hasattr(self, "current_toast") and self.current_toast:
                try:
                    self.current_toast.close()
                except Exception:
                    pass
            screens = QApplication.screens()
            target_screen = screens[self.target_monitor_index] if self.target_monitor_index < len(screens) else QApplication.primaryScreen()
            self.current_toast = HUDToastNotification(message, is_success, target_screen)
            self.current_toast.show()
        except Exception as e:
            print(f"Toast display notice: {e}")

    def on_twitch_worker_result(self, message, is_success):
        log_debug("TWITCH_RESPONSE", f"Success={is_success} | message='{message}'")
        msg_lower = message.lower()
        is_offline = any(k in msg_lower for k in ["offline", "not currently live", "not live", "cannot create marker"])

        if self.streamer_mode:
            self.show_hud_toast(message, is_success)
        else:
            if is_offline:
                log_debug("TWITCH_RESPONSE", f"Suppressed blocking modal dialog for offline stream notice: '{message}'")
            else:
                icon = QMessageBox.Icon.Information if is_success else QMessageBox.Icon.Warning
                title = "Twitch Action Complete" if is_success else "Twitch Action Notice"
                msg_box = QMessageBox(icon, title, message)
                msg_box.setWindowIcon(get_app_icon())
                theme_manager.apply_theme_to_window(msg_box, getattr(self, "theme_preference", "system"))
                msg_box.setText(f"<b>{title}</b><br><br>{message}")
                msg_box.setTextFormat(Qt.TextFormat.RichText)
                msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
                msg_box.exec()

        icon = QSystemTrayIcon.MessageIcon.Information if is_success else QSystemTrayIcon.MessageIcon.Warning
        if hasattr(self, "tray_icon") and self.tray_icon.isVisible():
            self.tray_icon.showMessage("Streamer Calyx - Twitch", message, icon, 4000)

    def _handle_auto_clip_marker(self, payload: dict):
        """Handles a primary peak event triggered by AutoClipEngine."""
        log_debug("AUTOCLIP", f"Handling primary peak marker event: {payload}")
        eng = getattr(self, "auto_clip_engine", None)
        play_chime = getattr(eng, "play_chime", True) if eng else True
        flash_overlay = getattr(eng, "flash_overlay", True) if eng else True
        alert_color = getattr(eng, "alert_color", "#f59e0b") if eng else "#f59e0b"
        icon = payload.get("reaction_icon", "🎙️")
        label = payload.get("reaction_label", "Peak Reaction")
        desc = payload.get("formatted_marker") or (eng.format_marker_text(payload) if eng and hasattr(eng, "format_marker_text") else getattr(eng, "marker_description", "Auto-Clip/Markers"))

        # 1. Play audio chime in headphones via Soundboard Engine
        if play_chime and hasattr(self, "soundboard_engine") and self.soundboard_engine:
            try:
                self.soundboard_engine.play_marker_chime()
            except Exception as e:
                log_debug("AUTOCLIP", f"Error playing marker chime: {e}")

        # 2. Flash temporary monitor border alert
        if flash_overlay:
            self.flash_temporary_alert(duration_ms=1500, color=QColor(alert_color))

        # 3. Drop Multi-Platform Stream Marker (Twitch / YouTube Live / Kick)
        if hasattr(self, "platform_gateway") and self.platform_gateway:
            log_debug("AUTOCLIP", f"Dispatching Multi-Platform Stream Marker: '{desc}'")
            self.platform_gateway.dispatch_marker(desc)
        elif self.twitch_token and self.twitch_channel:
            log_debug("AUTOCLIP", f"Dropping Twitch Stream Marker: '{desc}' on channel '{self.twitch_channel}'")
            self.dispatch_twitch_call("/marker", desc)

        # 3a. Trigger Streamlabs / OBS Replay Buffer Save
        if eng and getattr(eng, "save_replay_buffer", True):
            slobs = getattr(eng, "slobs_client", None)
            if slobs and slobs.is_connected() and hasattr(slobs, "save_replay_buffer"):
                slobs.save_replay_buffer()

        # 3b. Log Offline Production Moment (if Content Creator Mode enabled)
        if getattr(self, "content_creator_mode", False) and hasattr(self, "moments_logger") and self.moments_logger:
            self.moments_logger.log_moment(description=f"{icon} {label} ({desc})", source="Auto-Clip")

        # 3c. Fire IFTTT rules & Plugin event listeners for autoclip_peak / marker_created
        if hasattr(self, "ifttt_engine") and self.ifttt_engine:
            self.ifttt_engine.fire_trigger("autoclip_peak", label)
        if hasattr(self, "plugin_manager") and self.plugin_manager:
            self.plugin_manager.dispatch_event("marker_created", {"description": desc, "label": label})

        # 4. Display In-Game HUD Toast notification
        ts_str = payload.get("timestamp_str", "")
        clip_range = payload.get("clip_range_str", "")
        toast_msg = f"{icon} {label}! [{ts_str}]\n{clip_range}"
        self.show_hud_toast(toast_msg, True)

    def _handle_auto_clip_secondary(self, payload: dict):
        """Handles a secondary peak event during cooldown (logged to file)."""
        log_debug("AUTOCLIP", f"Handling cooldown secondary peak logged: {payload}")
        ts_str = payload.get("timestamp_str", "")
        clip_range = payload.get("clip_range_str", "")
        icon = payload.get("reaction_icon", "📝")
        label = payload.get("reaction_label", "Cooldown Clip")
        toast_msg = f"{icon} Cooldown {label}: [{ts_str}]\n{clip_range}"
        self.show_hud_toast(toast_msg, True)

    def _handle_auto_clip_possible(self, payload: dict):
        """Handles an orange possible moment logged to file."""
        log_debug("AUTOCLIP", f"Handling orange possible moment logged: {payload}")

    def show_welcome_message(self):
        msg = QMessageBox()
        msg.setWindowTitle("Streamer Calyx Loaded")
        msg.setWindowIcon(get_app_icon())
        pref = getattr(self, "theme_preference", "system")
        effective = theme_manager.apply_theme_to_window(msg, pref)

        text_color = "#efeff1" if effective == "dark" else "#18181b"
        accent_color = "#a78bfa" if effective == "dark" else "#7c3aed"
        sec_color = theme_manager.get_secondary_text_color(effective)

        formatted_hk = format_hotkey_display(self.activation_hotkey)
        hk_status = f"<b style='color: {accent_color};'>{formatted_hk}</b>"
        if not self.primary_hotkey_enabled:
            hk_status += f" <span style='color: {sec_color}; font-size: 11px;'>(Currently Disabled in Settings)</span>"

        msg.setText(
            f"<div style='color: {text_color}; font-family: Segoe UI, -apple-system, sans-serif; font-size: 13px; line-height: 1.5;'>"
            f"<b style='font-size: 15px; color: {accent_color};'>Thanks for using Streamer Calyx!</b><br><br>"
            "The program is now active and running quietly in your background. You can "
            "find it anytime down in your taskbar's hidden system tray drawer (click the little "
            "<b>^</b> arrow near your system clock).<br><br>"
            "Right-clicking the <b>wizanator icon</b> will allow you to access the setup menu, change "
            "your active monitor layout, or adjust animation parameters.<br><br>"
            f"Activation Hotkey: {hk_status}"
            "</div>"
        )
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        self.welcome_dialog = msg
        msg.finished.connect(lambda res: self.save_settings())
        msg.show()
        msg.raise_()
        msg.activateWindow()

    def update_flash_speed(self, name):
        self.flash_speed_name = name
        self.save_settings()
        if self.is_visible:
            if name == "Always On": self.flash_timer.stop(); self.setWindowOpacity(self.border_opacity)
            elif self.is_flashing: self.flash_timer.start(30)

    def init_system_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(get_app_icon())
        self.tray_icon.setToolTip("Streamer Calyx")
        self.tray_menu = QMenu()
        theme_manager.apply_theme_to_window(self.tray_menu, getattr(self, "theme_preference", "system"))
        self.settings_action = QAction("Settings", self.tray_menu)
        self.settings_action.triggered.connect(self.open_settings)
        self.tray_menu.addAction(self.settings_action)
        self.exit_action = QAction("Exit", self.tray_menu)
        self.exit_action.triggered.connect(self.close_application)
        self.tray_menu.addAction(self.exit_action)
        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()

    def on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_settings()
        elif reason == QSystemTrayIcon.ActivationReason.Context:
            self.tray_menu.popup(QCursor.pos())

    def update_monitor_geometry(self, idx):
        screens = QApplication.screens()
        if 0 <= idx < len(screens):
            screen = screens[idx]
            geom = screen.geometry()
            self.setGeometry(geom)
            if self.isVisible():
                self.winId()
                if self.windowHandle():
                    self.windowHandle().setScreen(screen)
                if sys.platform == "win32":
                    try:
                        import ctypes
                        hwnd = int(self.winId())
                        # HWND_TOPMOST = -1, SWP_NOACTIVATE = 0x0010
                        # Explicitly pass exact monitor coordinates and dimensions to Win32 SetWindowPos
                        ctypes.windll.user32.SetWindowPos(
                            hwnd, -1,
                            geom.x(), geom.y(), geom.width(), geom.height(),
                            0x0010
                        )
                    except Exception as e:
                        log_debug("OVERLAY", f"SetWindowPos geometry error: {e}")
                self.update()
            log_debug("OVERLAY", f"Updated monitor #{idx+1} geometry to ({geom.x()},{geom.y()},{geom.width()}x{geom.height()}) on screen '{screen.name()}'")

    def identify_monitors(self):
        self.id_windows.clear()
        for i, s in enumerate(QApplication.screens()):
            win = IdentificationOverlay(i + 1, s.geometry(), s)
            win.show()
            self.id_windows.append(win)

    def paintEvent(self, event):
        painter = QPainter(self)
        w = self.width()
        h = self.height()
        t = max(1, int(self.border_thickness))
        c = self.border_color

        # 4 pixel-perfect solid bars to eliminate half-pixel pen rounding or DPI scaling offset gaps
        # Top bar
        painter.fillRect(0, 0, w, t, c)
        # Bottom bar
        painter.fillRect(0, max(0, h - t), w, t, c)
        # Left bar
        painter.fillRect(0, t, t, max(0, h - 2 * t), c)
        # Right bar
        painter.fillRect(max(0, w - t), t, t, max(0, h - 2 * t), c)

    def toggle_visibility(self):
        now = time.time()
        last_t = getattr(self, "_last_toggle_time", 0.0)
        if (now - last_t) < 0.25:
            log_debug("OVERLAY", f"Debounced rapid toggle call ({now - last_t:.3f}s)")
            return
        self._last_toggle_time = now

        if self.is_visible:
            self.hide()
            self.flash_timer.stop()
            log_debug("OVERLAY", "Overlay hidden")
        else:
            self.update_monitor_geometry(self.target_monitor_index)
            self.setWindowOpacity(self.border_opacity)
            self.show()
            self.raise_()
            if sys.platform == "win32":
                try:
                    import ctypes
                    hwnd = int(self.winId())
                    screens = QApplication.screens()
                    if 0 <= self.target_monitor_index < len(screens):
                        geom = screens[self.target_monitor_index].geometry()
                        ctypes.windll.user32.SetWindowPos(
                            hwnd, -1,
                            geom.x(), geom.y(), geom.width(), geom.height(),
                            0x0010 | 0x0040
                        )
                except Exception:
                    pass
            if self.is_flashing and self.flash_speed_name != "Always On":
                self.flash_timer.start(30)
            log_debug("OVERLAY", f"Overlay displayed on monitor #{self.target_monitor_index + 1} (thickness={self.border_thickness}, opacity={self.border_opacity}, flashing={self.is_flashing})")
        self.is_visible = not self.is_visible

    def start_flash(self):
        self.is_flashing = True
        if self.is_visible and self.flash_speed_name != "Always On":
            self.flash_timer.start(30)

    def stop_flash(self):
        self.is_flashing = False
        self.flash_timer.stop()
        if self.is_visible:
            self.setWindowOpacity(self.border_opacity)

    def process_flash_step(self):
        if self.flash_speed_name == "Always On":
            return
        step = SPEED_MAPPING.get(self.flash_speed_name, 0.04)
        phase = getattr(self, "_flash_phase", 1.0) + (self.flash_direction * step)
        if phase <= 0.15:
            phase = 0.15
            self.flash_direction = 1
        elif phase >= 1.0:
            phase = 1.0
            self.flash_direction = -1
        self._flash_phase = phase
        self.setWindowOpacity(phase * self.border_opacity)

    def flash_temporary_alert(self, duration_ms=1500, color=None):
        """
        Temporarily flashes the border overlay in a specific highlight color (e.g. Marker Alert Gold)
        without permanently modifying the streamer's saved border color or overlay visibility state.
        """
        if self._saved_overlay_state is None:
            self._saved_overlay_state = {
                "color": QColor(self.border_color),
                "is_visible": self.is_visible,
                "is_flashing": self.is_flashing,
                "opacity": self.windowOpacity()
            }

        self.update_monitor_geometry(self.target_monitor_index)
        if color:
            self.border_color = QColor(color)

        self.setWindowOpacity(self.border_opacity)
        self.show()
        self.raise_()
        if sys.platform == "win32":
            try:
                import ctypes
                hwnd = int(self.winId())
                screens = QApplication.screens()
                if 0 <= self.target_monitor_index < len(screens):
                    geom = screens[self.target_monitor_index].geometry()
                    ctypes.windll.user32.SetWindowPos(
                        hwnd, -1,
                        geom.x(), geom.y(), geom.width(), geom.height(),
                        0x0010 | 0x0040
                    )
            except Exception:
                pass
        self.update()

        self._temp_alert_timer.stop()
        self._temp_alert_timer.start(duration_ms)

    def _restore_from_temporary_alert(self):
        """Restores the border overlay to its pre-alert color and visibility state."""
        if not self._saved_overlay_state:
            return
        state = self._saved_overlay_state
        self._saved_overlay_state = None
        self.border_color = state["color"]
        if not state["is_visible"]:
            self.hide()
            self.flash_timer.stop()
        else:
            self.setWindowOpacity(state["opacity"])
            if state["is_flashing"] and self.flash_speed_name != "Always On":
                self.flash_timer.start(30)
        self.update()

    def open_settings(self):
        if not getattr(self, "settings_window", None):
            return
        if hasattr(self.settings_window, "tab_monitor"):
            self.settings_window.tab_monitor.refresh_monitors()
            self.settings_window.tab_monitor.monitor_combo.setCurrentIndex(self.target_monitor_index)
        elif hasattr(self.settings_window, "view_visual"):
            self.settings_window.view_visual.monitor_combo.setCurrentIndex(self.target_monitor_index)
        if hasattr(self.settings_window, "tab_director"):
            self.settings_window.tab_director.refresh_monitors_list()
        if hasattr(self.settings_window, "tab_audio"):
            self.settings_window.tab_audio.refresh_devices(force=False)
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()
        if not getattr(self, "setup_wizard_completed", False) and not getattr(self, "_wizard_prompted_this_session", False):
            self._wizard_prompted_this_session = True
            QTimer.singleShot(250, self._launch_first_run_wizard)

    def _launch_first_run_wizard(self):
        try:
            from setup_wizard import SetupWizardDialog
            SetupWizardDialog(self.settings_window).exec()
        except Exception as e:
            log_debug("ERROR", f"First-run SetupWizard error: {e}")

    def close_application(self):
        global lock_file_handle
        if hasattr(self, "soundboard_engine") and self.soundboard_engine and hasattr(self.soundboard_engine, "flush_pending_save"):
            try:
                self.soundboard_engine.flush_pending_save()
            except Exception:
                pass
        if hasattr(self, "auto_clip_engine") and self.auto_clip_engine:
            try:
                self.auto_clip_engine.stop_monitoring()
            except Exception:
                pass
        if hasattr(self, "input_manager") and self.input_manager:
            try:
                self.input_manager.shutdown()
            except Exception:
                pass
        if hasattr(self, "plugin_manager") and self.plugin_manager and hasattr(self.plugin_manager, "shutdown"):
            try:
                self.plugin_manager.shutdown()
            except Exception:
                pass
        kb_mod = sys.modules.get("keyboard")
        if kb_mod is not None:
            try:
                kb_mod.unhook_all()
            except Exception:
                pass
        self.tray_icon.hide()
        if hasattr(self, "settings_window") and self.settings_window:
            if hasattr(self.settings_window, "tab_director") and self.settings_window.tab_director:
                try:
                    if hasattr(self.settings_window.tab_director, "shutdown"):
                        self.settings_window.tab_director.shutdown()
                    elif hasattr(self.settings_window.tab_director, "soundboard_lan_server") and self.settings_window.tab_director.soundboard_lan_server:
                        self.settings_window.tab_director.soundboard_lan_server.stop()
                except Exception:
                    pass
        if getattr(self, "brain_api_server", None):
            try:
                self.brain_api_server.stop()
            except Exception:
                pass
        if hasattr(self, "settings_window") and self.settings_window and hasattr(self.settings_window, "tab_director") and self.settings_window.tab_director:
            if True:
                if getattr(self.settings_window.tab_director, "panel_window", None):
                    try:
                        self.settings_window.tab_director.panel_window.close()
                    except Exception:
                        pass
            try:
                self.settings_window.close()
            except Exception:
                pass
        if lock_file_handle:
            lock_file_handle.close()
        try:
            os.remove(LOCK_FILE)
        except Exception:
            pass
        self.app.quit()

class WheelScrollGuard(QObject):
    """Global Mouse-Wheel Guard: ignore wheel events on unfocused inputs/sliders/dropdowns and forward to parent scroll area."""
    _WHEEL_EVENT = QEvent.Type.Wheel

    @staticmethod
    def _forward_to_scroll_area(obj, event):
        event.ignore()
        p = obj.parentWidget() if hasattr(obj, "parentWidget") else None
        while p is not None:
            if isinstance(p, QAbstractScrollArea):
                QApplication.sendEvent(p.viewport(), event)
                break
            p = p.parentWidget()

    def eventFilter(self, obj, event):
        if event.type() != self._WHEEL_EVENT:
            return False
        if not isinstance(obj, QWidget):
            return False
        if isinstance(obj, QComboBox):
            popup_open = bool(obj.view() and obj.view().isVisible())
            if not popup_open:
                self._forward_to_scroll_area(obj, event)
                return True
        elif isinstance(obj, (QSlider, QDial)):
            if obj.focusPolicy() in (Qt.FocusPolicy.NoFocus, Qt.FocusPolicy.WheelFocus):
                obj.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            if not obj.hasFocus():
                self._forward_to_scroll_area(obj, event)
                return True
        else:
            spin_target = None
            if isinstance(obj, QAbstractSpinBox):
                spin_target = obj
            elif obj is not None and isinstance(obj.parentWidget(), QAbstractSpinBox):
                spin_target = obj.parentWidget()
            if spin_target is not None:
                if spin_target.focusPolicy() in (Qt.FocusPolicy.NoFocus, Qt.FocusPolicy.WheelFocus):
                    spin_target.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
                le = spin_target.lineEdit() if hasattr(spin_target, "lineEdit") else None
                is_focused = spin_target.hasFocus() or obj.hasFocus() or bool(le and le.hasFocus())
                if not is_focused:
                    self._forward_to_scroll_area(spin_target, event)
                    return True
        return False


if __name__ == '__main__':
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setWindowIcon(get_app_icon())

    _wheel_scroll_guard = WheelScrollGuard(app)
    app.installEventFilter(_wheel_scroll_guard)

    if not check_single_instance():
        msg = QMessageBox()
        msg.setWindowIcon(get_app_icon())
        msg.setText("Application is already running! Check hidden system tray icons.")
        msg.exec()
        sys.exit(0)

    # Initialize and display loading splash screen immediately
    from splash_screen import LoadingSplashScreen, get_resource_path
    splash_img = get_resource_path("splash-image.png")
    splash = LoadingSplashScreen(splash_img, min_duration_sec=1.5)
    splash.show()
    splash.set_status("Starting up...", 10)
    app.processEvents()

    app.setQuitOnLastWindowClosed(False)
    overlay = RedBorderOverlay(app, splash=splash)
    sys.exit(app.exec())