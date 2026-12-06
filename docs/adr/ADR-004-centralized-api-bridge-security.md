# ADR-004: In-App Desktop Submission Bridge vs. Client-Side GitHub/Gemini Tokens

## Status
Accepted

## Date
2026-11-23

## Context
The Streamer Calyx desktop application (`App- Streamer Tool - Hothey monitor highlight`) includes diagnostic tools, an error handler, and user-facing bug reporting features. When users encounter an error or wish to submit feedback, the software can bundle stack traces, system specs, and logs into a bug report.

Creating GitHub issues and generating AI triage summaries directly from the desktop client application presents major architectural and security hazards:
1. **API Token Exposure:** If the desktop application communicated directly with the GitHub API or Gemini API, the developer's GitHub Personal Access Token (PAT) and Gemini API Key would have to be compiled or bundled into the client executable or its local assets. Any user could easily extract these tokens using decompilers, memory dumpers, or packet sniffers (Wireshark/Fiddler).
2. **Repository Abuse:** A compromised GitHub PAT with issue creation permissions could be used by malicious actors to flood the repository, delete issues, or exhaust API quotas.
3. **User Friction:** Requiring individual end users (mostly game streamers) to create their own GitHub accounts and generate tokens would create an impassable barrier to bug reporting.

## Decision
Implement a decoupled, centralized bridge architecture:
1. The desktop application only transmits bug reports locally to `POST http://127.0.0.1:8000/api/submit-report` (or via Discord slash commands).
2. All third-party credentials (`GITHUB_TOKEN`, `GEMINI_API_KEY`, `DISCORD_TOKEN`, `GITHUB_WEBHOOK_SECRET`) reside exclusively on the support bot server within an uncommitted `.env` file.
3. The bridge server performs all privileged operations:
   - Sanitizes sensitive environment data and personal paths (`sanitizer.py`).
   - Runs automated AI classification and labeling via Google Gemini 2.5 Flash (`ai_triage.py`).
   - Creates the GitHub issue in `thawizanator/streamer-calyx` using PyGithub (`github_sync.py`).
   - Creates the associated Discord thread and tracks the relationship in SQLite (`database.py`).
4. Optional API key authentication (`X-Calyx-Secret` header verified against `WEBHOOK_API_KEY`) is supported to prevent unauthorized local process submissions.

## Alternatives Considered

### Direct Client-Side GitHub API Integration
- **Pros:** No intermediate server or bridge application required.
- **Cons:** Inevitable token leak via binary reverse engineering; gives untrusted clients direct access to GitHub repository APIs.
- **Rejected:** Unacceptable security vulnerability.

### Requiring End-User GitHub OAuth / Personal Tokens
- **Pros:** No developer token needed; actions are attributable to each user.
- **Cons:** Massive friction for casual users and non-developer streamers; requires complex OAuth redirects and storage.
- **Rejected:** Will severely degrade the volume and quality of reported bugs.

### Direct Discord Webhook Calls from Desktop Client
- **Pros:** Extremely simple to implement via HTTP POST.
- **Cons:** Exposes Discord webhook URLs in the client binary. If leaked, anyone can post arbitrary spam into the Discord server. Webhooks cannot create interactive Discord threads or sync with GitHub issues.
- **Rejected:** Insecure and lacks required bidirectional sync capabilities.

## Consequences
- **Positive:**
  - Developer secrets remain 100% confidential and are never distributed in client software.
  - Automated AI triage ensures every reported bug is cleanly formatted, sanitized, and labeled before reaching GitHub.
  - Clean separation of concerns: desktop app focuses on UI and streaming performance; support bot manages integrations.
  - Streamers can submit reports in one click without authenticating to third-party services.
- **Negative / Trade-offs:**
  - Requires the local support bot or central bridge service to be running to receive in-app HTTP submissions. If unreachable, desktop client falls back to directing users to the Discord server.
