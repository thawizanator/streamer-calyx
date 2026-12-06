import sys
import os
import json
import time
import subprocess
import urllib.request
import urllib.error
from PyQt6.QtCore import QThread, pyqtSignal

CURRENT_VERSION = "4.0.0-beta.2"
BUILD_COMMIT = "d91f99f"
BUILD_DATE = "2026-12-04"

def _load_frozen_build_meta():
    """Loads optional build_meta.json bundled during frozen release builds."""
    candidates = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(os.path.join(meipass, "build_meta.json"))
    candidates.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_meta.json"))
    for path in candidates:
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return str(data.get("commit", "") or ""), str(data.get("date", "") or "")
            except Exception:
                pass
    return "", ""

_meta_commit, _meta_date = _load_frozen_build_meta()
if _meta_commit:
    BUILD_COMMIT = _meta_commit
if _meta_date:
    BUILD_DATE = _meta_date

_cached_build_commit = None

def get_build_commit():
    """Returns short git commit hash, checking live git first with fallback to baked BUILD_COMMIT."""
    global _cached_build_commit
    if _cached_build_commit is not None:
        return _cached_build_commit

    if getattr(sys, "frozen", False):
        _cached_build_commit = BUILD_COMMIT
        return _cached_build_commit

    try:
        cur_dir = os.path.dirname(os.path.abspath(__file__))
        flags = 0
        if sys.platform == "win32":
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        res = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=cur_dir,
            capture_output=True,
            text=True,
            timeout=2,
            creationflags=flags
        )
        if res.returncode == 0 and res.stdout.strip():
            _cached_build_commit = res.stdout.strip()
            return _cached_build_commit
    except Exception:
        pass
    _cached_build_commit = BUILD_COMMIT
    return _cached_build_commit

def get_full_version_string():
    """Returns formatted version string with commit, e.g. 'v3.0.0-beta.2 (207ecc5)'."""
    commit = get_build_commit()
    if commit:
        return f"v{CURRENT_VERSION} ({commit})"
    return f"v{CURRENT_VERSION}"

GITHUB_REPO = "thawizanator/streamer-calyx"
API_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

def get_commit_url():
    """Returns direct GitHub URL to the current build commit."""
    commit = get_build_commit()
    if commit:
        return f"https://github.com/{GITHUB_REPO}/commit/{commit}"
    return f"https://github.com/{GITHUB_REPO}"

def get_clickable_version_html(color="#a1a1aa", underline=True):
    """Returns HTML link to the exact GitHub commit for this build."""
    commit = get_build_commit()
    style = f"color: {color};" + (" text-decoration: underline;" if underline else " text-decoration: none;")
    if commit:
        url = get_commit_url()
        return f"<a href='{url}' style='{style}' title='View commit {commit} on GitHub'>v{CURRENT_VERSION} ({commit})</a>"
    return f"<span style='color: {color};'>v{CURRENT_VERSION}</span>"

import re

def parse_version(v_str):
    if not v_str:
        return (0, 0, 0, 0, 0)
    cleaned = v_str.strip().lstrip("vV")
    
    pre_tag = ""
    if "-" in cleaned:
        main_part, pre_tag = cleaned.split("-", 1)
    else:
        main_part = cleaned
        
    parts = []
    for p in main_part.split("."):
        digits = "".join(c for c in p if c.isdigit())
        parts.append(int(digits) if digits else 0)
    while len(parts) < 3:
        parts.append(0)
    major, minor, patch = parts[:3]
    
    if not pre_tag:
        return (major, minor, patch, 999, 0, 0)
        
    pre_lower = pre_tag.lower()
    pre_type = 1
    if "rc" in pre_lower:
        pre_type = 3
    elif "beta" in pre_lower:
        pre_type = 2
    elif "dev" in pre_lower:
        pre_type = 0
    elif "alpha" in pre_lower or "preview" in pre_lower:
        pre_type = 1
        
    pre_nums = tuple(int(x) for x in re.findall(r'\d+', pre_lower)) or (0,)
    while len(pre_nums) < 2:
        pre_nums = pre_nums + (0,)
    return (major, minor, patch, pre_type) + pre_nums[:2]

def is_newer_version(latest_tag, current_ver=CURRENT_VERSION):
    return parse_version(latest_tag) > parse_version(current_ver)

def _select_release_asset_url(assets) -> str:
    """Selects the most appropriate release asset URL for the current platform."""
    if sys.platform == "win32":
        exts = (".exe",)
    else:
        exts = (".appimage", ".rpm", ".tar.gz", ".deb")
    fallback = ""
    for asset in assets or []:
        name = str(asset.get("name", "")).lower()
        url = asset.get("browser_download_url", "")
        if any(name.endswith(ext) for ext in exts):
            if not fallback:
                fallback = url
            if "streamercalyx" in name or "hotkeyoverlayalert" in name:
                return url
    return fallback


class UpdateCheckWorker(QThread):
    update_available = pyqtSignal(str, str, str, str)  # latest_tag, release_url, download_url, release_notes
    up_to_date = pyqtSignal(str, str)                  # current_version, latest_channel_version
    check_error = pyqtSignal(str)                      # error message

    def __init__(self, current_version=CURRENT_VERSION, channel="stable"):
        super().__init__()
        self.current_version = current_version
        self.channel = str(channel or "stable").lower()

    def run(self):
        try:
            if self.channel == "beta":
                api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases?per_page=50"
                req = urllib.request.Request(api_url, headers={"User-Agent": "StreamerCalyx"})
                with urllib.request.urlopen(req, timeout=10) as res:
                    releases = json.loads(res.read().decode("utf-8"))
                    if not isinstance(releases, list) or not releases:
                        self.up_to_date.emit(self.current_version, "")
                        return
                    valid = [r for r in releases if not r.get("draft", False)]
                    if not valid:
                        self.up_to_date.emit(self.current_version, "")
                        return
                    newest = max(valid, key=lambda r: parse_version(r.get("tag_name", "")))
                    tag_name = newest.get("tag_name", "")
                    release_url = newest.get("html_url", "")
                    notes = newest.get("body", "")
                    download_url = _select_release_asset_url(newest.get("assets", []))
                    if is_newer_version(tag_name, self.current_version):
                        self.update_available.emit(tag_name, release_url, download_url, notes)
                    else:
                        self.up_to_date.emit(self.current_version, tag_name)
            else:
                # Stable channel: GitHub's /releases/latest automatically filters out pre-releases
                api_url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
                req = urllib.request.Request(api_url, headers={"User-Agent": "StreamerCalyx"})
                with urllib.request.urlopen(req, timeout=10) as res:
                    data = json.loads(res.read().decode("utf-8"))
                    tag_name = data.get("tag_name", "")
                    release_url = data.get("html_url", "")
                    notes = data.get("body", "")
                    download_url = _select_release_asset_url(data.get("assets", []))
                    if is_newer_version(tag_name, self.current_version):
                        self.update_available.emit(tag_name, release_url, download_url, notes)
                    else:
                        self.up_to_date.emit(self.current_version, tag_name)
        except Exception as e:
            self.check_error.emit(str(e))

class DownloadWorker(QThread):
    progress = pyqtSignal(int)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)

    def __init__(self, download_url, target_path):
        super().__init__()
        self.download_url = download_url
        self.target_path = target_path
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        try:
            req = urllib.request.Request(self.download_url, headers={"User-Agent": "StreamerCalyx"})
            with urllib.request.urlopen(req, timeout=30) as response:
                total_size = int(response.headers.get("content-length", 0))
                downloaded = 0
                block_size = 65536

                with open(self.target_path, "wb") as f:
                    while not self._is_cancelled:
                        buffer = response.read(block_size)
                        if not buffer:
                            break
                        downloaded += len(buffer)
                        f.write(buffer)
                        if total_size > 0:
                            percent = int((downloaded / total_size) * 100)
                            self.progress.emit(percent)

                if self._is_cancelled:
                    try: 
                        os.remove(self.target_path)
                    except Exception: 
                        pass
                    return

                self.progress.emit(100)
                self.finished.emit(self.target_path)
        except Exception as e:
            self.error.emit(str(e))

def _is_nsis_installer(exe_path: str) -> bool:
    """Detects whether a downloaded executable is an NSIS setup installer."""
    name = os.path.basename(exe_path or "").lower()
    if "setup" in name or "installer" in name:
        return True
    try:
        with open(exe_path, "rb") as f:
            chunk = f.read(262144)
        return b"NullsoftInst" in chunk
    except Exception:
        return False


def _clean_pyinstaller_env() -> dict:
    clean_env = os.environ.copy()
    for key in list(clean_env.keys()):
        k_upper = key.upper()
        if k_upper.startswith(("_PYI", "_MEI", "QT_", "QML2_")) or k_upper in ("PYTHONPATH", "PYTHONHOME"):
            clean_env.pop(key, None)
    clean_env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    path_dirs = clean_env.get("PATH", "").split(os.pathsep)
    clean_env["PATH"] = os.pathsep.join([d for d in path_dirs if "_MEI" not in d.upper()])
    return clean_env


def apply_update_and_restart(downloaded_exe, current_exe=None):
    """
    Applies a downloaded update cleanly:
    - If the asset is the signed NSIS Setup installer, launches it directly so the
      installer can cleanly close/upgrade the onedir installation.
    - Otherwise (standalone portable build), performs a clean post-exit swap.
    Cleans PyInstaller-specific environment variables (_MEIPASS2, PYTHONPATH, PYTHONHOME).
    """
    if not current_exe:
        current_exe = sys.executable

    if not getattr(sys, "frozen", False):
        return False, "Application is running from Python source, not a standalone binary."

    if not downloaded_exe or not os.path.exists(downloaded_exe):
        return False, "Downloaded update file could not be found."

    clean_env = _clean_pyinstaller_env()

    if _is_nsis_installer(downloaded_exe):
        try:
            subprocess.Popen(
                [downloaded_exe],
                env=clean_env,
                cwd=os.path.dirname(downloaded_exe),
                close_fds=True,
            )
            return True, "Update installer launched"
        except Exception as e:
            return False, f"Failed to launch update installer: {e}"

    # Standalone binary swap via standard batch helper (avoids hidden PowerShell bypass heuristics)
    if sys.platform == "win32":
        batch_path = os.path.join(os.path.dirname(downloaded_exe), "apply_update.cmd")
        work_dir = os.path.dirname(current_exe)
        script_content = (
            "@echo off\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            f'move /y "{downloaded_exe}" "{current_exe}" >nul 2>&1\r\n'
            f'if exist "{current_exe}" start "" /d "{work_dir}" "{current_exe}"\r\n'
            'del "%~f0" >nul 2>&1\r\n'
        )
        with open(batch_path, "w", encoding="utf-8") as f:
            f.write(script_content)
        subprocess.Popen(
            ["cmd.exe", "/c", batch_path],
            env=clean_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return True, "Update scheduled"

    # Linux / POSIX replacement (AppImage direct swap or open archive/RPM in file manager)
    low_dl = downloaded_exe.lower()
    if low_dl.endswith((".rpm", ".deb", ".tar.gz")):
        from platform_utils import reveal_file_in_file_manager
        reveal_file_in_file_manager(downloaded_exe)
        return False, f"Downloaded Linux package saved to {downloaded_exe}"
    try:
        os.chmod(downloaded_exe, 0o755)
        os.replace(downloaded_exe, current_exe)
        subprocess.Popen([current_exe], env=clean_env, cwd=os.path.dirname(current_exe), close_fds=True)
        return True, "Update applied"
    except Exception as e:
        return False, f"Failed to apply update: {e}"

