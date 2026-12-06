"""
Input Manager for Streamer Calyx (Phase 5)
Provides unified peripheral shortcut management across Keyboards, Mouse Buttons,
and Gamepads (Xbox, PowerA, PlayStation, and standard XInput controllers).
"""

import sys
import os
import time
import json
import struct
import threading
import ctypes
if sys.platform == "win32":
    from ctypes import wintypes, WINFUNCTYPE
else:
    wintypes = None
    WINFUNCTYPE = None
from PyQt6.QtCore import QObject, QThread, pyqtSignal, QTimer, QCoreApplication, QAbstractNativeEventFilter
from debug_logger import log_debug

# Windows User32 for mouse and keyboard modifier polling
user32 = ctypes.windll.user32 if sys.platform == "win32" else None
if user32 is not None:
    try:
        user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        user32.RegisterHotKey.restype = wintypes.BOOL
        user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        user32.UnregisterHotKey.restype = wintypes.BOOL
    except Exception:
        pass

# Load Windows XInput library dynamically
xinput = None
_xinput_get_state = None
if sys.platform == "win32":
    for dll_name in ['xinput1_4.dll', 'xinput1_3.dll', 'xinput9_1_0.dll']:
        try:
            xinput = ctypes.windll.LoadLibrary(dll_name)
            break
        except Exception:
            pass

    if xinput:
        # Ordinal 100 on XInput DLLs is XInputGetStateEx (includes Xbox Guide button bit 0x0400)
        try:
            proto = WINFUNCTYPE(wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p)
            _xinput_get_state = proto((100, xinput))
        except Exception:
            _xinput_get_state = getattr(xinput, "XInputGetState", None)


class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [
        ('wButtons', ctypes.c_ushort),
        ('bLeftTrigger', ctypes.c_ubyte),
        ('bRightTrigger', ctypes.c_ubyte),
        ('sThumbLX', ctypes.c_short),
        ('sThumbLY', ctypes.c_short),
        ('sThumbRX', ctypes.c_short),
        ('sThumbRY', ctypes.c_short),
    ]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [
        ('dwPacketNumber', ctypes.c_uint32),
        ('Gamepad', XINPUT_GAMEPAD),
    ]


# XInput Bitmask Map
XINPUT_BUTTON_MAP = {
    0x0001: "D-Pad Up",
    0x0002: "D-Pad Down",
    0x0004: "D-Pad Left",
    0x0008: "D-Pad Right",
    0x0010: "Start",
    0x0020: "Back",
    0x0040: "LS Click",
    0x0080: "RS Click",
    0x00100: "LB",
    0x00200: "RB",
    0x00400: "Guide",
    0x1000: "A",
    0x2000: "B",
    0x4000: "X",
    0x8000: "Y",
}

# Mouse Virtual Keys
VK_MBUTTON = 0x04
VK_XBUTTON1 = 0x05  # Mouse 4 (Back)
VK_XBUTTON2 = 0x06  # Mouse 5 (Forward)

VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_MENU = 0x12  # Alt

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_WIN32_MOD_MAP = {
    "ctrl": MOD_CONTROL,
    "control": MOD_CONTROL,
    "left ctrl": MOD_CONTROL,
    "right ctrl": MOD_CONTROL,
    "alt": MOD_ALT,
    "left alt": MOD_ALT,
    "right alt": MOD_ALT,
    "shift": MOD_SHIFT,
    "left shift": MOD_SHIFT,
    "right shift": MOD_SHIFT,
    "win": MOD_WIN,
    "windows": MOD_WIN,
    "meta": MOD_WIN,
    "super": MOD_WIN,
}

_WIN32_VK_MAP = {
    "space": [0x20],
    "enter": [0x0D],
    "return": [0x0D],
    "tab": [0x09],
    "esc": [0x1B],
    "escape": [0x1B],
    "backspace": [0x08],
    "delete": [0x2E],
    "del": [0x2E],
    "insert": [0x2D],
    "ins": [0x2D],
    "home": [0x24],
    "end": [0x23],
    "page up": [0x21],
    "pageup": [0x21],
    "page down": [0x22],
    "pagedown": [0x22],
    "up": [0x26],
    "down": [0x28],
    "left": [0x25],
    "right": [0x27],
    "caps lock": [0x14],
    "capslock": [0x14],
    "num lock": [0x90],
    "numlock": [0x90],
    "scroll lock": [0x91],
    "scrolllock": [0x91],
    "pause": [0x13],
    "print screen": [0x2C],
    "printscreen": [0x2C],
    "snapshot": [0x2C],
    "add": [0x6B, 0xBB],
    "plus": [0xBB, 0x6B],
    "num +": [0x6B],
    "=": [0xBB],
    "equal": [0xBB],
    "subtract": [0xBD, 0x6D],
    "minus": [0xBD, 0x6D],
    "num -": [0x6D],
    "-": [0xBD, 0x6D],
    "multiply": [0x6A],
    "asterisk": [0x6A],
    "star": [0x6A],
    "num *": [0x6A],
    "*": [0x6A],
    "divide": [0xBF, 0x6F],
    "num /": [0x6F],
    "/": [0xBF, 0x6F],
    "slash": [0xBF],
    ",": [0xBC],
    "comma": [0xBC],
    ".": [0xBE],
    "period": [0xBE],
    "decimal": [0x6E],
    ";": [0xBA],
    "semicolon": [0xBA],
    "'": [0xDE],
    "apostrophe": [0xDE],
    "[": [0xDB],
    "]": [0xDD],
    "\\": [0xDC],
    "backslash": [0xDC],
    "`": [0xC0],
    "grave": [0xC0],
    "volume up": [0xAF],
    "volume down": [0xAE],
    "volume mute": [0xAD],
    "play/pause media": [0xB3],
    "play/pause": [0xB3],
    "next track": [0xB0],
    "previous track": [0xB1],
    "stop media": [0xB2],
}
for _ch in "abcdefghijklmnopqrstuvwxyz":
    _WIN32_VK_MAP[_ch] = [ord(_ch.upper())]
for _d in "0123456789":
    _WIN32_VK_MAP[_d] = [ord(_d)]
    _WIN32_VK_MAP[f"numpad{_d}"] = [0x60 + int(_d)]
    _WIN32_VK_MAP[f"num {_d}"] = [0x60 + int(_d)]
for _fn in range(1, 25):
    _WIN32_VK_MAP[f"f{_fn}"] = [0x70 + (_fn - 1)]


def parse_win32_hotkey(hotkey_str: str):
    """
    Parses a hotkey string (e.g. 'ctrl+add', 'ctrl+shift+/') into
    (fsModifiers, [vk_code, ...]) for Win32 RegisterHotKey.
    Returns None if the chord cannot be represented via RegisterHotKey.
    """
    if not hotkey_str or not isinstance(hotkey_str, str):
        return None
    raw = hotkey_str.strip().lower()
    if not raw or raw in {"not set", "set hotkey...", "press key...", "press key(s)..."}:
        return None

    # Normalize trailing '++' (e.g. 'ctrl++') into '+plus'
    if raw.endswith("++"):
        raw = raw[:-1] + "plus"
    parts = [p.strip() for p in raw.split("+") if p.strip()]
    if not parts:
        return None

    mods = 0
    keys = []
    for part in parts:
        if part in _WIN32_MOD_MAP:
            mods |= _WIN32_MOD_MAP[part]
        else:
            keys.append(part)

    if len(keys) != 1:
        return None

    vks = _WIN32_VK_MAP.get(keys[0])
    if not vks:
        return None
    return mods, list(dict.fromkeys(vks))


class Win32GlobalHotkeyDispatcher(QAbstractNativeEventFilter):
    """
    Native Win32 RegisterHotKey dispatcher using Qt's nativeEventFilter (WM_HOTKEY).
    Avoids WH_KEYBOARD_LL global keylogger hooks and eliminates AV false positives.
    """

    def __init__(self):
        super().__init__()
        self._next_id = 0x1000
        self._callbacks = {}  # hotkey_id -> callable
        self._filter_installed = False

    def ensure_installed(self):
        if self._filter_installed:
            return
        app = QCoreApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self)
            self._filter_installed = True

    def register(self, hotkey_str: str, callback) -> list:
        if sys.platform != "win32" or not user32:
            return []
        parsed = parse_win32_hotkey(hotkey_str)
        if not parsed:
            return []
        self.ensure_installed()
        mods, vks = parsed
        ids = []
        for vk in vks:
            hk_id = self._allocate_id()
            ok = bool(user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk))
            if not ok:
                ok = bool(user32.RegisterHotKey(None, hk_id, mods, vk))
            if ok:
                self._callbacks[hk_id] = callback
                ids.append(hk_id)
        return ids

    def _allocate_id(self) -> int:
        # Win32 RegisterHotKey application IDs must remain in 0x0000..0xBFFF
        for _ in range(0xB000):
            if self._next_id >= 0xBFFF:
                self._next_id = 0x1000
            candidate = self._next_id
            self._next_id += 1
            if candidate not in self._callbacks:
                return candidate
        return 0x1000

    def unregister(self, hk_ids) -> None:
        if not hk_ids:
            return
        for hk_id in list(hk_ids):
            self._callbacks.pop(hk_id, None)
            if sys.platform == "win32" and user32:
                try:
                    user32.UnregisterHotKey(None, int(hk_id))
                except Exception:
                    pass

    def nativeEventFilter(self, eventType, message):
        try:
            if eventType == b"windows_generic_MSG" and wintypes is not None:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    cb = self._callbacks.get(int(msg.wParam))
                    if cb:
                        cb()
                        return True, 0
        except Exception:
            pass
        return False, 0


_GLOBAL_HOTKEY_DISPATCHER = None


_X11_MOD_MAP = {
    "ctrl": 0x0004,        # ControlMask
    "control": 0x0004,
    "left ctrl": 0x0004,
    "right ctrl": 0x0004,
    "shift": 0x0001,       # ShiftMask
    "left shift": 0x0001,
    "right shift": 0x0001,
    "alt": 0x0008,         # Mod1Mask
    "left alt": 0x0008,
    "right alt": 0x0008,
    "win": 0x0040,         # Mod4Mask (Super)
    "windows": 0x0040,
    "meta": 0x0040,
    "super": 0x0040,
}

_X11_KEYSYM_MAP = {
    "space": [0x0020],
    "enter": [0xFF0D],
    "return": [0xFF0D],
    "tab": [0xFF09],
    "esc": [0xFF1B],
    "escape": [0xFF1B],
    "backspace": [0xFF08],
    "delete": [0xFFFF],
    "del": [0xFFFF],
    "insert": [0xFF63],
    "ins": [0xFF63],
    "home": [0xFF50],
    "end": [0xFF57],
    "page up": [0xFF55],
    "pageup": [0xFF55],
    "page down": [0xFF56],
    "pagedown": [0xFF56],
    "up": [0xFF52],
    "down": [0xFF54],
    "left": [0xFF51],
    "right": [0xFF53],
    "caps lock": [0xFFE5],
    "capslock": [0xFFE5],
    "num lock": [0xFF7F],
    "numlock": [0xFF7F],
    "scroll lock": [0xFF14],
    "scrolllock": [0xFF14],
    "pause": [0xFF13],
    "print screen": [0xFF61],
    "printscreen": [0xFF61],
    "add": [0xFFAB, 0x002B],       # XK_KP_Add, XK_plus
    "plus": [0x002B, 0xFFAB],
    "=": [0x003D],
    "equal": [0x003D],
    "subtract": [0x002D, 0xFFAD],  # XK_minus, XK_KP_Subtract
    "minus": [0x002D, 0xFFAD],
    "-": [0x002D, 0xFFAD],
    "multiply": [0xFFAA],
    "*": [0x002A, 0xFFAA],
    "divide": [0x002F, 0xFFAF],    # XK_slash, XK_KP_Divide
    "/": [0x002F, 0xFFAF],
    "slash": [0x002F],
    ",": [0x002C],
    "comma": [0x002C],
    ".": [0x002E],
    "period": [0x002E],
    "decimal": [0xFFAE],
    ";": [0x003B],
    "semicolon": [0x003B],
    "'": [0x0027],
    "apostrophe": [0x0027],
    "[": [0x005B],
    "]": [0x005D],
    "\\": [0x005C],
    "backslash": [0x005C],
    "`": [0x0060],
    "grave": [0x0060],
    "volume up": [0x1008FF13],
    "volume down": [0x1008FF11],
    "volume mute": [0x1008FF12],
    "play/pause media": [0x1008FF14],
    "play/pause": [0x1008FF14],
    "next track": [0x1008FF17],
    "previous track": [0x1008FF16],
    "stop media": [0x1008FF15],
}
for _xch in "abcdefghijklmnopqrstuvwxyz":
    _X11_KEYSYM_MAP[_xch] = [ord(_xch)]
for _xd in "0123456789":
    _X11_KEYSYM_MAP[_xd] = [ord(_xd)]
    _X11_KEYSYM_MAP[f"numpad{_xd}"] = [0xFFB0 + int(_xd)]
    _X11_KEYSYM_MAP[f"num {_xd}"] = [0xFFB0 + int(_xd)]
for _xfn in range(1, 25):
    _X11_KEYSYM_MAP[f"f{_xfn}"] = [0xFFBE + (_xfn - 1)]


def parse_x11_hotkey(hotkey_str: str):
    """
    Parses a hotkey string (e.g. 'ctrl+add', 'ctrl+shift+/') into
    (x11_modifier_mask, [keysym, ...]) for Linux X11 XGrabKey.
    """
    if not hotkey_str or not isinstance(hotkey_str, str):
        return None
    raw = hotkey_str.strip().lower()
    if not raw or raw in {"not set", "set hotkey...", "press key...", "press key(s)..."}:
        return None
    if raw.endswith("++"):
        raw = raw[:-1] + "plus"
    parts = [p.strip() for p in raw.split("+") if p.strip()]
    if not parts:
        return None
    mods = 0
    keys = []
    for part in parts:
        if part in _X11_MOD_MAP:
            mods |= _X11_MOD_MAP[part]
        else:
            keys.append(part)
    if len(keys) != 1:
        return None
    ksyms = _X11_KEYSYM_MAP.get(keys[0])
    if not ksyms:
        return None
    return mods, list(dict.fromkeys(ksyms))


class X11GlobalHotkeyDispatcher(QObject):
    """
    Linux X11 global hotkey dispatcher via libX11.so.6 (XGrabKey / XNextEvent).
    Works on Fedora X11 and XWayland without root privileges or keyboard hooks.
    """

    _triggered_signal = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self._x11 = None
        self._display = None
        self._root = None
        self._next_id = 1
        self._callbacks = {}  # id -> callback
        self._grabs = {}      # id -> list of (keycode, mod_mask)
        self._combo_map = {}  # (keycode, base_mod_mask) -> id
        self._lock = threading.Lock()
        self._running = False
        self._thread = None
        self._triggered_signal.connect(self._on_qt_triggered)

    def _init_x11(self) -> bool:
        if self._display is not None:
            return True
        if not sys.platform.startswith("linux") or not os.environ.get("DISPLAY"):
            return False
        try:
            x11 = ctypes.CDLL("libX11.so.6")
            x11.XInitThreads()
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            disp = x11.XOpenDisplay(None)
            if not disp:
                return False
            x11.XDefaultRootWindow.restype = ctypes.c_ulong
            x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            x11.XKeysymToKeycode.restype = ctypes.c_uint
            x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            x11.XGrabKey.argtypes = [
                ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_ulong,
                ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ]
            x11.XUngrabKey.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint, ctypes.c_ulong]
            x11.XPending.restype = ctypes.c_int
            x11.XPending.argtypes = [ctypes.c_void_p]
            x11.XNextEvent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            x11.XFlush.argtypes = [ctypes.c_void_p]
            self._x11 = x11
            self._display = disp
            self._root = x11.XDefaultRootWindow(disp)
            self._running = True
            self._thread = threading.Thread(target=self._event_loop, daemon=True, name="X11HotkeyThread")
            self._thread.start()
            return True
        except Exception:
            return False

    def register(self, hotkey_str: str, callback) -> list:
        parsed = parse_x11_hotkey(hotkey_str)
        if not parsed or not self._init_x11():
            return []
        mods, ksyms = parsed
        ids = []
        # Ignore NumLock (Mod2 = 0x10) and CapsLock (Lock = 0x02)
        ignore_masks = (0x00, 0x10, 0x02, 0x12)
        with self._lock:
            for ksym in ksyms:
                keycode = int(self._x11.XKeysymToKeycode(self._display, int(ksym)))
                if keycode == 0:
                    continue
                hk_id = self._next_id
                self._next_id += 1
                grabbed = []
                for ign in ignore_masks:
                    self._x11.XGrabKey(self._display, keycode, mods | ign, self._root, 0, 1, 1)
                    grabbed.append((keycode, mods | ign))
                self._x11.XFlush(self._display)
                self._callbacks[hk_id] = callback
                self._grabs[hk_id] = grabbed
                self._combo_map[(keycode, mods)] = hk_id
                ids.append(hk_id)
        return ids

    def unregister(self, hk_ids) -> None:
        if not hk_ids or not self._x11 or not self._display:
            return
        with self._lock:
            for hk_id in list(hk_ids):
                self._callbacks.pop(hk_id, None)
                grab_list = self._grabs.pop(hk_id, [])
                for keycode, mod_mask in grab_list:
                    try:
                        self._x11.XUngrabKey(self._display, keycode, mod_mask, self._root)
                    except Exception:
                        pass
                for k, v in list(self._combo_map.items()):
                    if v == hk_id:
                        self._combo_map.pop(k, None)
            try:
                self._x11.XFlush(self._display)
            except Exception:
                pass

    def _event_loop(self):
        # XEvent buffer (192 bytes covers union XEvent on 64-bit Linux)
        buf = (ctypes.c_ubyte * 192)()
        while self._running and self._display and self._x11:
            try:
                if self._x11.XPending(self._display) > 0:
                    self._x11.XNextEvent(self._display, ctypes.byref(buf))
                    ev_type = ctypes.c_int.from_buffer(buf, 0).value
                    if ev_type == 2:  # KeyPress
                        # On 64-bit Xlib XKeyEvent: state is at offset 80 (uint), keycode at offset 84 (uint)
                        state = ctypes.c_uint.from_buffer(buf, 80).value
                        keycode = ctypes.c_uint.from_buffer(buf, 84).value
                        clean_state = state & (0x01 | 0x04 | 0x08 | 0x40)
                        with self._lock:
                            hk_id = self._combo_map.get((int(keycode), int(clean_state)))
                        if hk_id is not None:
                            self._triggered_signal.emit(hk_id)
                    continue
            except Exception:
                pass
            time.sleep(0.015)

    def _on_qt_triggered(self, hk_id: int):
        cb = self._callbacks.get(hk_id)
        if cb:
            cb()


def get_hotkey_backend_info() -> str:
    if sys.platform == "win32":
        return "Windows Native RegisterHotKey (WM_HOTKEY)"
    if sys.platform.startswith("linux"):
        stype = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
        if stype == "wayland" and not os.environ.get("DISPLAY"):
            return "Linux Wayland (XWayland/X11 DISPLAY not present for XGrabKey)"
        if os.environ.get("DISPLAY"):
            return f"Linux X11 Native XGrabKey ({stype or 'x11'})"
        return "Linux (no active graphical display)"
    return "Generic"


def get_global_hotkey_dispatcher():
    global _GLOBAL_HOTKEY_DISPATCHER
    if _GLOBAL_HOTKEY_DISPATCHER is None:
        if sys.platform == "win32":
            _GLOBAL_HOTKEY_DISPATCHER = Win32GlobalHotkeyDispatcher()
        else:
            _GLOBAL_HOTKEY_DISPATCHER = X11GlobalHotkeyDispatcher()
    return _GLOBAL_HOTKEY_DISPATCHER


BUTTON_PRIORITY = {
    # Keyboard modifiers
    "Ctrl": 1, "Alt": 2, "Shift": 3, "Win": 4, "Windows": 4,
    # Gamepad triggers & bumpers (primary chord modifiers)
    "LT": 10, "RT": 11, "LB": 12, "RB": 13,
    # Gamepad stick clicks & special buttons
    "LS Click": 20, "RS Click": 21, "Guide": 22, "Back": 23, "Start": 24,
    # D-Pad
    "D-Pad Up": 30, "D-Pad Down": 31, "D-Pad Left": 32, "D-Pad Right": 33,
    # Face buttons
    "X": 40, "Y": 41, "A": 42, "B": 43,
    # Mouse buttons
    "Middle Click": 50, "Mouse 4": 51, "Mouse 5": 52,
}


def normalize_chord(btn_list):
    """Returns canonical, sorted string of button names (e.g., 'LT+LS Click+Y')."""
    if not btn_list:
        return ""
    clean = sorted(
        list(set(b.strip() for b in btn_list if b.strip())),
        key=lambda x: (BUTTON_PRIORITY.get(x, 100), x)
    )
    return "+".join(clean)


class PeripheralWorker(QThread):
    """
    Dedicated 60Hz background thread for non-blocking gamepad and mouse button polling.
    Zero external dependencies, highly responsive with negligible CPU usage (<0.1%).
    """
    # Signals
    gamepad_status_signal = pyqtSignal(int, bool, list, int, int) # slot, connected, pressed_buttons, LT, RT
    mouse_status_signal = pyqtSignal(list, bool, bool, bool)       # pressed_buttons, ctrl, shift, alt
    action_triggered_signal = pyqtSignal(str)                     # action_id
    raw_input_captured_signal = pyqtSignal(str, str)              # device_type ("gamepad"/"mouse"), formatted_binding

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True
        self._bindings = {}  # action_id -> dict(device, binding, hold, enabled)
        
        # State tracking for gamepads
        self._last_gamepad_state = {}     # slot -> set(buttons)
        self._gamepad_press_time = {}     # (slot, chord) -> timestamp
        self._gamepad_fired = set()       # set of (slot, chord) already triggered while held
        self._gamepad_chord_active = {}   # slot -> bool (True if chord was reached during current press gesture)
        
        # State tracking for mouse
        self._last_mouse_state = set()
        self._mouse_press_time = {}       # chord -> timestamp
        self._mouse_fired = set()
        self._mouse_chord_active = False
        
        # Recording mode state (Peak chord accumulator)
        self.recording_mode = False
        self._rec_gamepad_accum = {}      # slot -> set(button names)
        self._rec_gamepad_active = {}     # slot -> bool
        self._rec_mouse_accum = set()
        self._rec_mouse_active = False
        self._last_emitted_rec_chord = ""

        # HUD throttling state
        self._last_hud_state = {}
        self._hud_tick = 0
        self._has_mouse_bindings = False

        # Linux /dev/input/js* joystick state (slot -> fd, pressed_set, lt, rt)
        self._linux_js_fds = {}
        self._linux_js_buttons = {}
        self._linux_js_triggers = {}

    def update_bindings(self, bindings):
        """Thread-safe update of active bindings."""
        bmap = dict(bindings)
        self._bindings = bmap
        self._has_mouse_bindings = any(
            b.get("enabled", True) and b.get("device") == "mouse"
            for b in bmap.values()
        )

    def set_recording_mode(self, enabled):
        self.recording_mode = bool(enabled)
        self._rec_gamepad_accum.clear()
        self._rec_gamepad_active.clear()
        self._rec_mouse_accum.clear()
        self._rec_mouse_active = False
        self._last_emitted_rec_chord = ""

    def stop(self):
        self._running = False
        for fd in list(getattr(self, "_linux_js_fds", {}).values()):
            if fd is not None:
                try:
                    os.close(fd)
                except Exception:
                    pass
        if hasattr(self, "_linux_js_fds"):
            self._linux_js_fds.clear()

    def _poll_linux_gamepads(self, now):
        """Non-blocking Linux kernel Joystick API (/dev/input/js0..3) polling for Fedora."""
        _JS_BTN_MAP = {
            0: "A", 1: "B", 2: "X", 3: "Y",
            4: "LB", 5: "RB", 6: "Back", 7: "Start",
            8: "Guide", 9: "LS Click", 10: "RS Click",
        }
        for slot in range(4):
            dev_path = f"/dev/input/js{slot}"
            fd = self._linux_js_fds.get(slot)
            if fd is None:
                if os.path.exists(dev_path):
                    try:
                        fd = os.open(dev_path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0))
                        self._linux_js_fds[slot] = fd
                        self._linux_js_buttons.setdefault(slot, set())
                        self._linux_js_triggers.setdefault(slot, [0, 0])
                    except Exception:
                        fd = None
            if fd is None:
                hud_sig = (False, (), False, False)
                if self._last_hud_state.get(slot) != hud_sig:
                    self._last_hud_state[slot] = hud_sig
                    self.gamepad_status_signal.emit(slot, False, [], 0, 0)
                    self._last_gamepad_state[slot] = ""
                continue

            btns = self._linux_js_buttons.setdefault(slot, set())
            trigs = self._linux_js_triggers.setdefault(slot, [0, 0])
            disconnected = False
            while True:
                try:
                    raw = os.read(fd, 8)
                    if len(raw) < 8:
                        break
                    _, val, ev_type, num = struct.unpack("IhBB", raw)
                    base_type = ev_type & ~0x80
                    if base_type == 1:  # JS_EVENT_BUTTON
                        bname = _JS_BTN_MAP.get(num)
                        if bname:
                            if val:
                                btns.add(bname)
                            else:
                                btns.discard(bname)
                    elif base_type == 2:  # JS_EVENT_AXIS
                        if num == 2:  # LT (-32767..32767 -> 0..255)
                            trigs[0] = max(0, min(255, int((val + 32767) * 255 / 65534)))
                        elif num == 5:  # RT
                            trigs[1] = max(0, min(255, int((val + 32767) * 255 / 65534)))
                        elif num == 6:  # D-Pad X
                            btns.discard("D-Pad Left")
                            btns.discard("D-Pad Right")
                            if val < -16000:
                                btns.add("D-Pad Left")
                            elif val > 16000:
                                btns.add("D-Pad Right")
                        elif num == 7:  # D-Pad Y
                            btns.discard("D-Pad Up")
                            btns.discard("D-Pad Down")
                            if val < -16000:
                                btns.add("D-Pad Up")
                            elif val > 16000:
                                btns.add("D-Pad Down")
                except BlockingIOError:
                    break
                except OSError:
                    disconnected = True
                    break

            if disconnected:
                try:
                    os.close(fd)
                except Exception:
                    pass
                self._linux_js_fds.pop(slot, None)
                self._linux_js_buttons.pop(slot, None)
                self._linux_js_triggers.pop(slot, None)
                continue

            pressed = list(btns)
            lt, rt = trigs[0], trigs[1]
            if lt > 60:
                pressed.append("LT")
            if rt > 60:
                pressed.append("RT")

            hud_sig = (True, tuple(sorted(pressed)), lt > 60, rt > 60)
            if self._last_hud_state.get(slot) != hud_sig or (self._hud_tick % 60 == 0):
                self._last_hud_state[slot] = hud_sig
                self.gamepad_status_signal.emit(slot, True, pressed, lt, rt)

            if self.recording_mode:
                if pressed:
                    if not self._rec_gamepad_active.get(slot, False):
                        self._rec_gamepad_accum[slot] = set(pressed)
                        self._rec_gamepad_active[slot] = True
                        self._last_emitted_rec_chord = ""
                    else:
                        self._rec_gamepad_accum[slot].update(pressed)
                    chord = normalize_chord(self._rec_gamepad_accum[slot])
                    if chord and chord != self._last_emitted_rec_chord:
                        self._last_emitted_rec_chord = chord
                        self.raw_input_captured_signal.emit("gamepad", chord)
                else:
                    self._rec_gamepad_active[slot] = False
            else:
                chord = normalize_chord(pressed)
                self._process_gamepad_inputs(slot, chord, now)

    def run(self):
        while self._running:
            now = time.time()
            
            # 1. POLL GAMEPADS (Windows XInput or Linux /dev/input/js*)
            if _xinput_get_state:
                for slot in range(4):
                    state = XINPUT_STATE()
                    res = _xinput_get_state(slot, ctypes.byref(state))
                    if res == 0:
                        pressed = []
                        w = state.Gamepad.wButtons
                        for bit, name in XINPUT_BUTTON_MAP.items():
                            if w & bit:
                                pressed.append(name)
                        
                        lt = state.Gamepad.bLeftTrigger
                        rt = state.Gamepad.bRightTrigger
                        if lt > 60:
                            pressed.append("LT")
                        if rt > 60:
                            pressed.append("RT")
                            
                        # Emit status for UI visualizer only when changed or on ~1s heartbeat
                        hud_sig = (True, tuple(pressed), lt > 60, rt > 60)
                        if self._last_hud_state.get(slot) != hud_sig or (self._hud_tick % 60 == 0):
                            self._last_hud_state[slot] = hud_sig
                            self.gamepad_status_signal.emit(slot, True, pressed, lt, rt)
                        
                        # Process recording or runtime binding triggers
                        if self.recording_mode:
                            if pressed:
                                if not self._rec_gamepad_active.get(slot, False):
                                    # Start fresh gesture on this controller
                                    self._rec_gamepad_accum[slot] = set(pressed)
                                    self._rec_gamepad_active[slot] = True
                                    self._last_emitted_rec_chord = ""
                                else:
                                    # Accumulate chord additions into peak set
                                    self._rec_gamepad_accum[slot].update(pressed)

                                chord = normalize_chord(self._rec_gamepad_accum[slot])
                                if chord and chord != self._last_emitted_rec_chord:
                                    self._last_emitted_rec_chord = chord
                                    self.raw_input_captured_signal.emit("gamepad", chord)
                            else:
                                self._rec_gamepad_active[slot] = False
                        else:
                            chord = normalize_chord(pressed)
                            self._process_gamepad_inputs(slot, chord, now)
                    else:
                        hud_sig = (False, (), False, False)
                        if self._last_hud_state.get(slot) != hud_sig:
                            self._last_hud_state[slot] = hud_sig
                            self.gamepad_status_signal.emit(slot, False, [], 0, 0)
                            self._last_gamepad_state[slot] = ""
            elif sys.platform.startswith("linux"):
                self._poll_linux_gamepads(now)
            
            # 2. POLL MOUSE BUTTONS ONLY WHEN MOUSE BINDINGS OR RECORDING MODE ACTIVE
            # (Avoids unnecessary continuous GetAsyncKeyState polling when no mouse shortcuts exist)
            if user32 and (self.recording_mode or self._has_mouse_bindings):
                ctrl = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0
                shift = (user32.GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0
                alt = (user32.GetAsyncKeyState(VK_MENU) & 0x8000) != 0
                
                m_pressed = []
                if (user32.GetAsyncKeyState(VK_MBUTTON) & 0x8000) != 0:
                    m_pressed.append("Middle Click")
                if (user32.GetAsyncKeyState(VK_XBUTTON1) & 0x8000) != 0:
                    m_pressed.append("Mouse 4")
                if (user32.GetAsyncKeyState(VK_XBUTTON2) & 0x8000) != 0:
                    m_pressed.append("Mouse 5")
                
                if m_pressed:
                    self.mouse_status_signal.emit(m_pressed, ctrl, shift, alt)
                    
                    # Build chord with modifiers
                    mods = []
                    if ctrl: mods.append("Ctrl")
                    if shift: mods.append("Shift")
                    if alt: mods.append("Alt")

                    if self.recording_mode:
                        current_mouse_keys = mods + m_pressed
                        if not self._rec_mouse_active:
                            self._rec_mouse_accum = set(current_mouse_keys)
                            self._rec_mouse_active = True
                            self._last_emitted_rec_chord = ""
                        else:
                            self._rec_mouse_accum.update(current_mouse_keys)

                        m_chord = normalize_chord(self._rec_mouse_accum)
                        if m_chord and m_chord != self._last_emitted_rec_chord:
                            self._last_emitted_rec_chord = m_chord
                            self.raw_input_captured_signal.emit("mouse", m_chord)
                    else:
                        m_chord = normalize_chord(mods + m_pressed)
                        self._process_mouse_inputs(m_chord, now)
                else:
                    self._rec_mouse_active = False
                    self._last_mouse_state.clear()
                    self._mouse_press_time.clear()
                    self._mouse_fired.clear()

            # Tick at ~60Hz
            time.sleep(0.016)
            self._hud_tick = (self._hud_tick + 1) % 60000

    def _process_gamepad_inputs(self, slot, chord, now):
        last_chord = self._last_gamepad_state.get(slot, "")
        self._last_gamepad_state[slot] = chord

        if not chord:
            # All buttons released on this controller
            self._gamepad_chord_active[slot] = False
            keys_to_del = [k for k in self._gamepad_press_time if k[0] == slot]
            for k in keys_to_del:
                self._gamepad_press_time.pop(k, None)
            fired_to_del = [f for f in self._gamepad_fired if f[0] == slot]
            for f in fired_to_del:
                self._gamepad_fired.discard(f)
            return

        if "+" in chord:
            self._gamepad_chord_active[slot] = True

        is_chord_gesture = self._gamepad_chord_active.get(slot, False)

        # Check all matching bindings for gamepads
        for action_id, b_info in self._bindings.items():
            if not b_info.get("enabled", True):
                continue
            if b_info.get("device") != "gamepad":
                continue

            target_chord = normalize_chord(b_info.get("binding", "").split("+"))
            if not target_chord:
                continue

            # Shield single-button bindings if releasing from a chord gesture
            if is_chord_gesture and ("+" not in target_chord):
                continue

            # Does current controller state match the target chord?
            if chord == target_chord:
                hold_thresh = float(b_info.get("hold", 0.0))
                tracker_key = (slot, target_chord)

                if tracker_key not in self._gamepad_press_time:
                    self._gamepad_press_time[tracker_key] = now

                duration = now - self._gamepad_press_time[tracker_key]

                if tracker_key not in self._gamepad_fired:
                    if duration >= hold_thresh:
                        self.action_triggered_signal.emit(action_id)
                        self._gamepad_fired.add(tracker_key)

    def _process_mouse_inputs(self, chord, now):
        if not chord:
            self._mouse_chord_active = False
            self._mouse_press_time.clear()
            self._mouse_fired.clear()
            return

        if "+" in chord:
            self._mouse_chord_active = True

        for action_id, b_info in self._bindings.items():
            if not b_info.get("enabled", True):
                continue
            if b_info.get("device") != "mouse":
                continue

            target_chord = normalize_chord(b_info.get("binding", "").split("+"))
            if not target_chord:
                continue

            # Shield single-button bindings if releasing from a chord gesture
            if self._mouse_chord_active and ("+" not in target_chord):
                continue

            if chord == target_chord:
                hold_thresh = float(b_info.get("hold", 0.0))
                if target_chord not in self._mouse_press_time:
                    self._mouse_press_time[target_chord] = now

                duration = now - self._mouse_press_time[target_chord]

                if target_chord not in self._mouse_fired:
                    if duration >= hold_thresh:
                        self.action_triggered_signal.emit(action_id)
                        self._mouse_fired.add(target_chord)


class InputManager(QObject):
    """
    Unified manager for keyboard, mouse, and gamepad shortcuts.
    Coordinates between Python's keyboard library and the PeripheralWorker.
    """
    # High-level dispatch signals
    trigger_action = pyqtSignal(str) # action_id
    binding_changed = pyqtSignal(str) # action_id (empty string = full reload)

    # Master Action Definitions
    ACTION_DEFINITIONS = [
        {"id": "primary_overlay", "name": "Primary Alert Overlay", "category": "Alerts & Highlights", "default_key": "ctrl+add"},
        {"id": "macro_0", "name": "Twitch Macro 1", "category": "Twitch Macros", "default_key": ""},
        {"id": "macro_1", "name": "Twitch Macro 2", "category": "Twitch Macros", "default_key": ""},
        {"id": "macro_2", "name": "Twitch Macro 3", "category": "Twitch Macros", "default_key": ""},
        {"id": "macro_3", "name": "Twitch Macro 4", "category": "Twitch Macros", "default_key": ""},
        {"id": "macro_4", "name": "Twitch Macro 5", "category": "Twitch Macros", "default_key": ""},
        {"id": "chronos_toggle", "name": "Chronos Timer Start / Stop", "category": "Stream Timing", "default_key": ""},
        {"id": "chronos_reset", "name": "Chronos Timer Reset", "category": "Stream Timing", "default_key": ""},
        {"id": "cycler_next", "name": "Text Cycler Next Item", "category": "Trivia & Text", "default_key": ""},
        {"id": "cycler_prev", "name": "Text Cycler Previous Item", "category": "Trivia & Text", "default_key": ""},
        {"id": "cycler_pause", "name": "Text Cycler Pause / Resume", "category": "Trivia & Text", "default_key": ""},
        {"id": "director_toggle", "name": "Stream Director Dock Toggle", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_1", "name": "Switch Scene 1", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_2", "name": "Switch Scene 2", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_3", "name": "Switch Scene 3", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_4", "name": "Switch Scene 4", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_5", "name": "Switch Scene 5", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_6", "name": "Switch Scene 6", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_7", "name": "Switch Scene 7", "category": "Stream Director", "default_key": ""},
        {"id": "director_scene_8", "name": "Switch Scene 8", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_1", "name": "Toggle Mute Audio 1 (Mic)", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_2", "name": "Toggle Mute Audio 2 (Game)", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_3", "name": "Toggle Mute Audio 3 (Music)", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_4", "name": "Toggle Mute Audio 4 (Discord)", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_5", "name": "Toggle Mute Audio 5 (Alerts)", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_6", "name": "Toggle Mute Audio 6", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_7", "name": "Toggle Mute Audio 7", "category": "Stream Director", "default_key": ""},
        {"id": "director_mute_8", "name": "Toggle Mute Audio 8", "category": "Stream Director", "default_key": ""},
        {"id": "soundboard_stop_all", "name": "Soundboard Emergency Silence (Stop All)", "category": "Soundboard", "default_key": ""},
        {"id": "moment_bookmark", "name": "Drop Recording Moment Bookmark", "category": "Content Creator", "default_key": ""},
    ]

    def __init__(self, overlay=None, parent=None):
        super().__init__(parent)
        self.overlay = overlay
        self.bindings = {}
        self.bound_keyboard_hooks = {} # action_id -> hook_ref
        self._last_trigger_times = {} # action_id -> timestamp for debounce
        self._dynamic_actions = []    # plugin-registered action defs
        self._dynamic_callbacks = {}  # action_id -> callable
        
        # Initialize background worker for mouse & gamepad
        self.worker = PeripheralWorker()
        self.worker.action_triggered_signal.connect(self._on_peripheral_action)
        self.worker.start()

    def get_action_definitions(self):
        """Returns action definitions with enriched display names reflecting active settings."""
        defs = []
        for item in self.ACTION_DEFINITIONS:
            act = dict(item)
            aid = act["id"]
            if aid.startswith("macro_") and self.overlay and hasattr(self.overlay, "twitch_macros"):
                try:
                    idx = int(aid.split("_")[1])
                    if idx < len(self.overlay.twitch_macros):
                        cmd = self.overlay.twitch_macros[idx].get("command", "")
                        if cmd:
                            act["name"] = f"Twitch Macro {idx + 1} ({cmd})"
                except Exception:
                    pass
            elif aid.startswith("director_scene_") and self.overlay:
                try:
                    idx = int(aid.split("_")[-1]) - 1
                    sw = getattr(self.overlay, "settings_window", None)
                    if sw and hasattr(sw, "tab_director") and idx < len(sw.tab_director.scenes):
                        sc_name = sw.tab_director.scenes[idx].get("name", "")
                        if sc_name:
                            act["name"] = f"Switch Scene {idx + 1} ({sc_name})"
                except Exception:
                    pass
            elif aid.startswith("director_mute_") and self.overlay:
                try:
                    idx = int(aid.split("_")[-1]) - 1
                    sw = getattr(self.overlay, "settings_window", None)
                    if sw and hasattr(sw, "tab_director") and idx < len(sw.tab_director.audio_toggles):
                        aud_name = sw.tab_director.audio_toggles[idx].get("name", "")
                        if aud_name:
                            act["name"] = f"Toggle Mute Audio {idx + 1} ({aud_name})"
                except Exception:
                    pass
            defs.append(act)
        for dyn in self._dynamic_actions:
            defs.append(dict(dyn))
        return defs

    def shutdown(self):
        """Unregisters all hooks and stops the worker thread cleanly."""
        self.unbind_all_keyboard()
        if self.worker.isRunning():
            self.worker.stop()
            self.worker.wait(1000)

    def load_bindings(self, config_dict=None):
        """Loads bindings from configuration, migrating legacy keys if necessary."""
        self.unbind_all_keyboard()
        self.bindings = {}

        saved_bindings = config_dict.get("bindings", {}) if config_dict else {}

        for act in self.ACTION_DEFINITIONS:
            act_id = act["id"]
            if act_id in saved_bindings:
                b = dict(saved_bindings[act_id])
            else:
                # Fallback / Migration logic for existing primary & macro hotkeys
                if act_id == "primary_overlay" and config_dict:
                    b = {
                        "device": "keyboard",
                        "binding": config_dict.get("activation_hotkey", act["default_key"]),
                        "hold": 0.0,
                        "enabled": config_dict.get("primary_hotkey_enabled", True)
                    }
                elif act_id.startswith("macro_") and config_dict:
                    macros = config_dict.get("twitch_macros", config_dict.get("macro_hotkeys", []))
                    try:
                        idx = int(act_id.split("_")[1])
                        if idx < len(macros):
                            m = macros[idx]
                            b = {
                                "device": "keyboard",
                                "binding": m.get("hotkey", ""),
                                "hold": 0.0,
                                "enabled": bool(m.get("hotkey", ""))
                            }
                        else:
                            b = {"device": "keyboard", "binding": "", "hold": 0.0, "enabled": False}
                    except Exception:
                        b = {"device": "keyboard", "binding": "", "hold": 0.0, "enabled": False}
                else:
                    b = {
                        "device": "keyboard",
                        "binding": act["default_key"],
                        "hold": 0.0,
                        "enabled": bool(act["default_key"])
                    }
            self.bindings[act_id] = b

        # Register keyboard hooks
        self._sync_keyboard_hooks()

        # Update peripheral worker bindings
        self.worker.update_bindings(self.bindings)
        self.binding_changed.emit("")

    def save_bindings_to_config(self, config_dict):
        """Serializes bindings back to the configuration dictionary."""
        config_dict["bindings"] = self.bindings
        
        # Maintain sync with legacy keys for external consumers
        if "primary_overlay" in self.bindings:
            b = self.bindings["primary_overlay"]
            if b.get("device") == "keyboard":
                config_dict["activation_hotkey"] = b.get("binding", "")
                if self.overlay and hasattr(self.overlay, "activation_hotkey"):
                    self.overlay.activation_hotkey = b.get("binding", "")
            config_dict["primary_hotkey_enabled"] = b.get("enabled", True)
            if self.overlay and hasattr(self.overlay, "primary_hotkey_enabled"):
                self.overlay.primary_hotkey_enabled = b.get("enabled", True)

        for mlk in ["twitch_macros", "macro_hotkeys"]:
            if mlk in config_dict:
                for idx, m in enumerate(config_dict[mlk]):
                    act_id = f"macro_{idx}"
                    if act_id in self.bindings:
                        b = self.bindings[act_id]
                        if b.get("device") == "keyboard":
                            m["hotkey"] = b.get("binding", "")

        if self.overlay and hasattr(self.overlay, "twitch_macros"):
            for idx, m in enumerate(self.overlay.twitch_macros):
                act_id = f"macro_{idx}"
                if act_id in self.bindings:
                    b = self.bindings[act_id]
                    if b.get("device") == "keyboard":
                        m["hotkey"] = b.get("binding", "")

    def set_binding(self, action_id, device, binding_str, hold=0.0, enabled=True):
        """Updates a single binding, rebinding keyboard hooks and notifying worker."""
        self.bindings[action_id] = {
            "device": device,
            "binding": binding_str,
            "hold": float(hold),
            "enabled": bool(enabled)
        }
        if action_id == "primary_overlay" and self.overlay:
            if device == "keyboard" and hasattr(self.overlay, "activation_hotkey"):
                self.overlay.activation_hotkey = binding_str
            if hasattr(self.overlay, "primary_hotkey_enabled"):
                self.overlay.primary_hotkey_enabled = bool(enabled)
        elif action_id.startswith("macro_") and self.overlay and hasattr(self.overlay, "twitch_macros"):
            try:
                idx = int(action_id.split("_")[1])
                if idx < len(self.overlay.twitch_macros):
                    if device == "keyboard":
                        self.overlay.twitch_macros[idx]["hotkey"] = binding_str
            except Exception:
                pass

        self._sync_keyboard_hooks()
        self.worker.update_bindings(self.bindings)
        self.binding_changed.emit(action_id)

    def clear_binding(self, action_id):
        if action_id in self.bindings:
            self.bindings[action_id]["binding"] = ""
            self.bindings[action_id]["enabled"] = False
            if action_id == "primary_overlay" and self.overlay:
                if hasattr(self.overlay, "activation_hotkey"):
                    self.overlay.activation_hotkey = ""
                if hasattr(self.overlay, "primary_hotkey_enabled"):
                    self.overlay.primary_hotkey_enabled = False
            elif action_id.startswith("macro_") and self.overlay and hasattr(self.overlay, "twitch_macros"):
                try:
                    idx = int(action_id.split("_")[1])
                    if idx < len(self.overlay.twitch_macros):
                        self.overlay.twitch_macros[idx]["hotkey"] = ""
                except Exception:
                    pass
            self._sync_keyboard_hooks()
            self.worker.update_bindings(self.bindings)
            self.binding_changed.emit(action_id)

    def check_conflict(self, new_device, new_binding, exclude_action_id=None):
        """Returns action definition dict if a conflict exists, otherwise None."""
        if not new_binding or new_binding.lower() in ["not set", "none", ""]:
            return None
        norm_new = normalize_chord(new_binding.split("+"))
        for act in self.get_action_definitions():
            act_id = act["id"]
            if act_id == exclude_action_id:
                continue
            b = self.bindings.get(act_id)
            if not b or not b.get("enabled", True):
                continue
            if b.get("device") == new_device:
                cur_norm = normalize_chord(b.get("binding", "").split("+"))
                if cur_norm == norm_new:
                    return act
        return None

    def register_dynamic_action(
        self,
        action_id: str,
        name: str,
        default_key: str = "",
        callback=None,
        category: str = "Plugins",
    ):
        """
        Registers a plugin-provided hotkey action into InputManager & HotkeysTab.
        Returns (bound_ok: bool, conflict_action: dict | None).
        """
        self._dynamic_actions = [a for a in self._dynamic_actions if a["id"] != action_id]
        self._dynamic_actions.append({
            "id": action_id,
            "name": name,
            "category": category or "Plugins",
            "default_key": default_key or "",
        })
        if callback is not None:
            self._dynamic_callbacks[action_id] = callback

        if action_id in self.bindings:
            cur = self.bindings[action_id]
            conflict = self.check_conflict(cur.get("device", "keyboard"), cur.get("binding", ""), exclude_action_id=action_id) if cur.get("enabled", True) else None
            if conflict:
                return False, conflict
            self._sync_keyboard_hooks()
            self.worker.update_bindings(self.bindings)
            return True, None

        norm_def = normalize_chord(default_key.split("+")) if default_key else ""
        conflict = self.check_conflict("keyboard", norm_def, exclude_action_id=action_id) if norm_def else None
        if conflict:
            self.bindings[action_id] = {
                "device": "keyboard",
                "binding": "",
                "hold": 0.0,
                "enabled": False,
            }
            return False, conflict

        self.bindings[action_id] = {
            "device": "keyboard",
            "binding": norm_def,
            "hold": 0.0,
            "enabled": bool(norm_def),
        }
        self._sync_keyboard_hooks()
        self.worker.update_bindings(self.bindings)
        return True, None

    def unregister_dynamic_actions_by_prefix(self, prefix: str):
        self._dynamic_actions = [a for a in self._dynamic_actions if not a["id"].startswith(prefix)]
        for k in [k for k in self._dynamic_callbacks if k.startswith(prefix)]:
            self._dynamic_callbacks.pop(k, None)
        self._sync_keyboard_hooks()

    def trigger_dynamic_callback(self, action_id: str) -> bool:
        cb = self._dynamic_callbacks.get(action_id)
        if cb:
            cb()
            return True
        return False

    def _sync_keyboard_hooks(self):
        """
        Registers global keyboard shortcuts via native OS APIs:
          - Windows: Win32 RegisterHotKey (no WH_KEYBOARD_LL keylogger hook)
          - Linux:   X11 XGrabKey via libX11.so.6
        """
        self.unbind_all_keyboard()
        dispatcher = get_global_hotkey_dispatcher()

        for action_id, b in self.bindings.items():
            if not b.get("enabled", True) or b.get("device") != "keyboard":
                continue
            k_str = b.get("binding", "").strip()
            if not k_str or k_str.lower() in ["not set", "set hotkey...", "press key...", "press key(s)..."]:
                continue

            if sys.platform == "win32" and parse_win32_hotkey(k_str):
                def make_callback(aid=action_id, key_name=k_str):
                    return lambda: self._on_keyboard_triggered(aid, key_name)

                hk_ids = dispatcher.register(k_str, make_callback(action_id, k_str))
                if hk_ids:
                    self.bound_keyboard_hooks[action_id] = hk_ids
                    log_debug("INPUT", f"Registered native Win32 RegisterHotKey: action='{action_id}', key='{k_str}', ids={hk_ids}")
                else:
                    log_debug("INPUT_ERR", f"RegisterHotKey declined '{k_str}' for {action_id} (likely bound by another app)")
            elif sys.platform.startswith("linux") and parse_x11_hotkey(k_str):
                def make_linux_cb(aid=action_id, key_name=k_str):
                    return lambda: self._on_keyboard_triggered(aid, key_name)

                hk_ids = dispatcher.register(k_str, make_linux_cb(action_id, k_str))
                if hk_ids:
                    self.bound_keyboard_hooks[action_id] = hk_ids
                    log_debug("INPUT", f"Registered Linux X11 XGrabKey: action='{action_id}', key='{k_str}', ids={hk_ids}")
                else:
                    log_debug("INPUT", f"Linux XGrabKey skipped/unavailable for '{k_str}' ({get_hotkey_backend_info()})")
            elif sys.platform == "win32":
                log_debug("INPUT_ERR", f"Unsupported Win32 hotkey chord '{k_str}' for {action_id} (skipped to avoid WH_KEYBOARD_LL hook)")
            else:
                log_debug("INPUT", f"Unsupported global hotkey chord '{k_str}' on {sys.platform}")

    def _on_keyboard_triggered(self, action_id, key_name):
        now = time.time()
        last_t = getattr(self, "_last_trigger_times", {}).get(action_id, 0.0)
        if (now - last_t) < 0.25:
            log_debug("INPUT", f"Debounced duplicate hotkey: action='{action_id}', key='{key_name}' (interval={now - last_t:.3f}s)")
            return
        if not hasattr(self, "_last_trigger_times"):
            self._last_trigger_times = {}
        self._last_trigger_times[action_id] = now
        log_debug("INPUT", f"Keyboard hotkey triggered: action_id='{action_id}', key='{key_name}'")
        self.trigger_action.emit(action_id)

    def unbind_all_keyboard(self):
        dispatcher = get_global_hotkey_dispatcher()
        kb_mod = sys.modules.get("keyboard")
        for aid, hooks in list(self.bound_keyboard_hooks.items()):
            if not isinstance(hooks, list):
                hooks = [hooks]
            int_ids = [h for h in hooks if isinstance(h, int)]
            str_keys = [h for h in hooks if isinstance(h, str)]
            if int_ids:
                dispatcher.unregister(int_ids)
            if str_keys and kb_mod is not None:
                for k_str in str_keys:
                    try:
                        kb_mod.remove_hotkey(k_str)
                    except Exception:
                        pass
        self.bound_keyboard_hooks.clear()

    def _on_peripheral_action(self, action_id):
        """Dispatches action triggered by mouse or gamepad."""
        self.trigger_action.emit(action_id)
