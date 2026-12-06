# ADR-002: Windowless Pythonw Execution and Stream Fallback Handling on Windows 11

## Status
Accepted

## Date
2026-11-23

## Context
Streamer Calyx Support Bot is designed to run silently on the developer's Windows 11 desktop, residing in the Windows notification area (System Tray via `pystray`). The bot must remain completely invisible to the desktop user unless explicitly interacted with via the tray icon or the browser-based Announcement Studio.

Executing the bot via standard `python.exe` or standard batch scripts spawns a persistent console window (`cmd.exe` / Windows Terminal). Furthermore, running on Windows 11 introduces two specific platform hazards:
1. **Windowless Stream Initialization:** Launching Python using `pythonw.exe` initializes `sys.stdout` and `sys.stderr` to `None` because Windows does not allocate a standard console (`CONOUT$`). When third-party libraries (specifically `uvicorn` and `discord.py`) execute, Uvicorn's color logging module (`uvicorn/logging.py`) crashes upon startup with:
   ```
   AttributeError: 'NoneType' object has no attribute 'isatty'
   ```
   Similarly, standard `print()` calls in the application raise `AttributeError: 'NoneType' object has no attribute 'write'`.
2. **Windows Terminal (`wt.exe`) Window Hijacking:** Starting scripts with `start /min cmd /c "run_bot.bat"` on Windows 11 is frequently intercepted by Windows Terminal, which forces a visible tab to open on the user's active monitor regardless of minimized flags.
3. **Pystray Win32 Hangs:** Triggering Windows notification balloons via `pystray`'s `self.icon.notify()` can hang or deadlock the Win32 message loop on modern Windows 11 notification center builds.

## Decision
1. **Stream Fallback Guarantees:** At the top of `config.py` and `bot.py` (prior to importing `uvicorn`, `discord`, or other third-party modules), inject stream fallback handlers:
   ```python
   if sys.stdout is None:
       sys.stdout = open(os.devnull, "w", encoding="utf-8")
   if sys.stderr is None:
       sys.stderr = open(os.devnull, "w", encoding="utf-8")
   ```
   Furthermore, reconfigure streams with line buffering and UTF-8 encoding:
   ```python
   if hasattr(sys.stdout, "reconfigure"):
       sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
   ```
2. **Direct Windows Shell Launcher:** Implement silent launchers (`run_bot_silent.vbs` and Windows COM shortcuts) that invoke `pythonw.exe` directly with `WindowStyle = 7` (hidden/minimized), bypassing `cmd.exe` and `wt.exe`.
3. **Pystray Thread Decoupling:** Remove blocking `self.icon.notify()` calls from `tray_manager.py` to prevent deadlocks in the Windows message pump.
4. **Crash Reporting Excepthook:** Bind `sys.excepthook` to write any uncaught exceptions directly to `crash_report.log`.

## Alternatives Considered

### Running in a Persistent Console Window (`python.exe`)
- **Pros:** Standard stdout/stderr streams exist; trivial console logging.
- **Cons:** Leaves an unwanted terminal window cluttering the taskbar and desktop workspace during live streaming sessions.
- **Rejected:** Unacceptable user experience for a continuous desktop service.

### Windows Service Daemon (via `pywin32` / NSSM)
- **Pros:** Native OS service management, starts on Windows boot before login.
- **Cons:** Windows services run in Session 0 (isolated from the desktop interactive session), making it impossible for `pystray` to render the notification area icon or open browser URLs.
- **Rejected:** Incompatible with desktop GUI requirements.

## Consequences
- **Positive:**
  - 100% silent, zero-window background execution on Windows 11.
  - Zero crashes from `sys.stdout.isatty()` in Uvicorn or other ASGI dependencies.
  - Comprehensive logging persisted to `calyx_bot.log` and `crash_report.log`.
  - Pystray system tray loop runs smoothly without thread deadlocks.
- **Negative / Trade-offs:**
  - Standard console debugging requires inspecting `calyx_bot.log` or launching via manual debug script (`run_bot.bat`).
