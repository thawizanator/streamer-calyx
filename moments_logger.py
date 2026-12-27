import os
import json
import time
import datetime
import ctypes
from PyQt6.QtCore import QObject, pyqtSignal
from debug_logger import log_debug


def get_active_window_title() -> str:
    """Returns the foreground window title on Windows, or 'Desktop' if unavailable."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "Desktop"
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return "Desktop"
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        return title if title else "Desktop"
    except Exception:
        return "Desktop"


class MomentsLogger(QObject):
    """
    Offline Production Moments Logger (Phase 9.2).
    Writes timestamped bookmarks to both:
      - %APPDATA%\\StreamerCalyx\\recording_moments.txt (human-readable editor log)
      - %APPDATA%\\StreamerCalyx\\recording_moments.json (structured timeline data)
    """
    moment_logged = pyqtSignal(dict)

    def __init__(self, app_dir: str, parent=None):
        super().__init__(parent)
        self.app_dir = app_dir
        self.logs_dir = os.path.join(self.app_dir, "moments_logs")
        os.makedirs(self.logs_dir, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        session_dir = os.path.join(self.logs_dir, f"session_{stamp}")
        os.makedirs(session_dir, exist_ok=True)
        self.txt_path = os.path.join(session_dir, f"moments_{stamp}.txt")
        self.json_path = os.path.join(session_dir, f"moments_{stamp}.json")
        self.session_start_ts: float = time.time()
        self._session_items: list[dict] = []

    def set_logs_root_dir(self, root_dir: str = "") -> bool:
        """Updates the root filing-cabinet folder where moments_logs/session_* folders are stored."""
        base = str(root_dir or "").strip() or self.app_dir
        new_logs_dir = os.path.join(base, "moments_logs")
        try:
            os.makedirs(new_logs_dir, exist_ok=True)
        except OSError as e:
            log_debug("MOMENTS", f"Invalid moments logs root directory '{new_logs_dir}': {e}")
            return False
        self.logs_dir = new_logs_dir
        return True

    def prune_old_session_logs(self, max_days: int = 0, max_sessions: int = 0) -> int:
        """Deletes old session_* folders in self.logs_dir according to retention settings."""
        days = int(max_days or 0)
        cap = int(max_sessions or 0)
        if days <= 0 and cap <= 0 or not os.path.isdir(self.logs_dir):
            return 0
        import shutil
        active_dir = os.path.normcase(os.path.abspath(os.path.dirname(self.txt_path))) if self.txt_path else ""
        candidates = []
        for entry in os.scandir(self.logs_dir):
            if not entry.is_dir() or not entry.name.startswith("session_"):
                continue
            full = os.path.abspath(entry.path)
            if active_dir and os.path.normcase(full) == active_dir:
                continue
            try:
                candidates.append((entry.stat().st_mtime, full))
            except OSError:
                continue
        candidates.sort(key=lambda item: item[0], reverse=True)
        cutoff = time.time() - (days * 86400) if days > 0 else 0.0
        to_delete = set()
        for idx, (mtime, full) in enumerate(candidates):
            if days > 0 and mtime < cutoff:
                to_delete.add(full)
            if cap > 0 and idx >= cap:
                to_delete.add(full)
        removed = 0
        for full in to_delete:
            try:
                shutil.rmtree(full, ignore_errors=False)
                removed += 1
            except OSError:
                pass
        return removed

    def reset_session(self):
        """Starts a fresh timestamped moments log folder/file and resets the elapsed session clock."""
        self.session_start_ts = time.time()
        self._session_items = []
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        session_dir = os.path.join(self.logs_dir, f"session_{stamp}")
        os.makedirs(session_dir, exist_ok=True)
        self.txt_path = os.path.join(session_dir, f"moments_{stamp}.txt")
        self.json_path = os.path.join(session_dir, f"moments_{stamp}.json")
        log_debug("MOMENTS", f"Started new session moments log: {self.txt_path}")

    def _format_elapsed(self, seconds: float) -> str:
        secs = max(0, int(seconds))
        hrs, rem = divmod(secs, 3600)
        mins, s = divmod(rem, 60)
        return f"{hrs:02d}:{mins:02d}:{s:02d}"

    def log_moment(self, description: str = "Manual Moment Bookmark", source: str = "Hotkey") -> dict:
        """Appends a timestamped moment entry to recording_moments.txt and recording_moments.json."""
        now = datetime.datetime.now()
        elapsed_sec = time.time() - self.session_start_ts
        elapsed_str = self._format_elapsed(elapsed_sec)
        window_title = get_active_window_title()

        entry = {
            "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
            "elapsed": elapsed_str,
            "elapsed_seconds": round(elapsed_sec, 2),
            "source": source,
            "window": window_title,
            "description": description.strip() or "Moment Bookmark",
        }

        # 1. Append to recording_moments.txt
        line = f"[{entry['timestamp']}] [T+{elapsed_str}] [{source}] [{window_title}] {entry['description']}\n"
        try:
            with open(self.txt_path, "a", encoding="utf-8") as f:
                f.write(line)
        except Exception as e:
            log_debug("ERROR", f"Failed writing recording_moments.txt: {e}")

        # 2. Append to recording_moments.json (cached in memory to avoid O(N^2) re-reads)
        try:
            if not self._session_items and os.path.exists(self.json_path):
                with open(self.json_path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    if isinstance(loaded, list):
                        self._session_items = loaded
            self._session_items.append(entry)
            with open(self.json_path, "w", encoding="utf-8") as f:
                json.dump(self._session_items, f, indent=2)
        except Exception as e:
            log_debug("ERROR", f"Failed writing recording_moments.json: {e}")

        log_debug("MOMENTS", f"Logged moment: T+{elapsed_str} | {window_title} | {entry['description']}")
        self.moment_logged.emit(entry)
        return entry
