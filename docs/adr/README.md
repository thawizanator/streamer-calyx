# Architecture Decision Records (ADRs)

This directory documents the key architectural decisions, operational tradeoffs, and design rationales for the **Streamer Calyx Support Bot & Bridge API** and its integration with the **Streamer Calyx Desktop Application**.

## Index of Decisions

| ID | Title | Status | Date | Area |
|---|---|---|---|---|
| [ADR-001](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/adr/ADR-001-outbound-polling-vs-webhooks.md) | Outbound Polling vs. Ingress Tunneling ($0 Cost Architecture) | Accepted | 2026-11-23 | Architecture / Networking |
| [ADR-002](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/adr/ADR-002-windowless-pythonw-stream-handling.md) | Windowless Pythonw Execution and Stream Fallback Handling on Windows 11 | Accepted | 2026-11-23 | Runtime / Windows OS |
| [ADR-003](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/adr/ADR-003-startup-order-fastapi-first.md) | Startup Hook Initialization Ordering (FastAPI Binding Prioritized Before Discord Sync) | Accepted | 2026-11-23 | Lifecycle / Concurrency |
| [ADR-004](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/adr/ADR-004-centralized-api-bridge-security.md) | In-App Desktop Submission Bridge vs. Client-Side GitHub/Gemini Tokens | Accepted | 2026-11-23 | Security / Authentication |
| [ADR-005](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/adr/ADR-005-announcement-studio-zero-autopost.md) | Zero Auto-Post Guarantee and Announcement Studio Human-in-the-Loop Isolation | Accepted | 2026-11-23 | Feature / AI Governance |
| [ADR-006](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/adr/ADR-006-discord-thread-lifecycle.md) | Discord Thread Auto-Archiving Lifecycle (24-Hour Active Window) | Accepted | 2026-11-23 | Community / UX |

---

## Related Documentation
- [API Usage Guide (API_GUIDE_B.md)](file:///e:/_DEV/App-%20Streamer%20Tool%20-%20Hothey%20monitor%20highlight/docs/API_GUIDE_B.md): Comprehensive reference for all FastAPI endpoints, request schemas, and code integration examples.
