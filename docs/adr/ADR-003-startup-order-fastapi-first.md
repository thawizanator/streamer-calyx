# ADR-003: Startup Hook Initialization Ordering (FastAPI Binding Prioritized Before Discord Gateway Sync)

## Status
Accepted

## Date
2026-11-23

## Context
The bot application (`StreamerCalyxBot` in `bot.py`) serves two primary networking roles:
1. An internal ASGI HTTP server (FastAPI running under Uvicorn on `http://127.0.0.1:8000`), which listens for in-app bug reports from the desktop application and provides endpoints for the local Announcement Studio.
2. A Discord gateway client that connects to Discord's WebSocket API, registers event listeners, and synchronizes the application command tree (`self.tree.sync()`).

During startup, `discord.py` executes `setup_hook()` before connecting to the Discord Gateway. If the application command tree synchronization (`self.tree.sync()`) is called first, network latency, Discord API rate limits (HTTP 429), or temporary ISP connectivity issues can block or delay `setup_hook()`. During this delay, the FastAPI server remains unstarted, causing the local desktop application to encounter connection refused errors (`Errno 10061`) when attempting to submit crash reports or check health.

Additionally, restarting the bot on Windows can occasionally leave orphaned socket handles bound to port 8000, triggering `OSError: [Errno 10048] error while attempting to bind on address ('127.0.0.1', 8000)`.

## Decision
Order initialization in `setup_hook()` to prioritize local service availability:
1. **Pre-flight Socket Cleanup:** Call `ensure_port_available(config.PORT, config.HOST)` to detect and terminate any stale zombie Python processes currently occupying port 8000.
2. **FastAPI Initialization First:** Configure and start Uvicorn asynchronously via `asyncio.create_task(server.serve())` before attempting any external network calls to Discord.
3. **Tray Manager Initialization:** Start the Windows system tray manager so status indicators (`Connecting...`) are immediately visible.
4. **Discord Gateway & Tree Sync:** Only after the local server is bound and serving requests, proceed to `self.tree.sync()`. Guild-level sync is prioritized if `DISCORD_GUILD_ID` is set to ensure instant slash command availability without waiting for global cache propagation.

## Alternatives Considered

### Starting FastAPI inside `on_ready()`
- **Pros:** Guarantees that the bot is authenticated and connected to Discord before receiving bug reports that require thread creation.
- **Cons:** `on_ready()` can fire multiple times throughout the bot's lifecycle whenever the Discord WebSocket reconnects after a disconnect. Binding the server inside `on_ready()` causes port collision exceptions (`Errno 10048`) on reconnect. Furthermore, `on_ready()` delays local server availability until Discord handshake finishes.
- **Rejected:** `setup_hook()` is designed specifically for one-time asynchronous initialization.

### Running FastAPI and Discord Bot in Separate OS Processes
- **Pros:** Complete process isolation; a crash in the Discord client would not affect FastAPI.
- **Cons:** Requires inter-process communication (IPC), shared memory, or a local Redis/broker to pass bug report payloads from the FastAPI process to the Discord bot process; doubles memory footprint and process management complexity.
- **Rejected:** Excessive complexity; `bot.py` already manages both cleanly within Python's unified `asyncio` event loop.

## Consequences
- **Positive:**
  - `http://127.0.0.1:8000` is guaranteed to be available within milliseconds of process start.
  - Desktop client can submit crash reports and ping `/health` even if Discord's API is experiencing gateway latency.
  - Zombie process conflicts on port 8000 are automatically resolved upon startup.
  - Reconnects to Discord do not re-bind FastAPI.
- **Negative / Trade-offs:**
  - If a bug report is submitted to `/api/submit-report` before Discord gateway connects, the API server handles it gracefully (stores in SQLite and logs a warning if the bot instance is not yet ready to dispatch a thread).
