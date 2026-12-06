# ADR-001: Outbound Polling vs. Ingress Tunneling ($0 Cost Architecture)

## Status
Accepted

## Date
2026-11-23

## Context
The Streamer Calyx Support Bot is responsible for bidirectional synchronization between GitHub issues (issue closure events, developer comments, status labels) and Discord support threads.

Standard GitHub integration patterns rely on GitHub sending inbound HTTP Webhooks to a publicly accessible HTTPS endpoint whenever an event occurs. However, because the support bot runs locally on the developer's Windows workstation behind a residential NAT router without a static public IP address, receiving inbound webhooks directly from GitHub requires either:
1. Public ingress tunnels (e.g. Ngrok, Cloudflare Tunnel, LocalTunnel).
2. Port forwarding on the local router combined with Dynamic DNS (DDNS).
3. Cloud hosting on a virtual private server (VPS / AWS / Heroku / Railway).

The project operates under a strict constraint: **maintain 100% zero-cost ($0.00) operation** with minimal maintenance, zero external daemon dependencies, and no security exposure of local network ports.

## Decision
Implement a hybrid architecture where:
1. An asynchronous outbound polling task (`@tasks.loop(seconds=30)`) runs directly within the Discord bot (`StreamerCalyxBot.poll_github_issues_task()`), querying the GitHub REST API via PyGithub (`github_bridge.repo.get_issue()`) for all currently tracked open issues in `calyx_bot.db`.
2. Inbound webhook support (`POST /api/github-webhook`) with HMAC-SHA256 signature verification is preserved within the FastAPI server as an optional secondary mechanism for future deployments behind reverse proxies.
3. Outbound polling is the primary production mechanism for issue resolution and comment synchronization.

## Alternatives Considered

### Ngrok / Cloudflare Tunnels / LocalTunnel
- **Pros:** Instant push delivery of GitHub webhook events with sub-second latency.
- **Cons:** Free tiers assign ephemeral, randomized domain names on each bot restart unless paying for dedicated domains; requires managing a separate tunnel daemon process; exposes a local port to public internet traffic; introduces an external point of failure.
- **Rejected:** Breaches the zero-cost requirement for static domains and adds operational fragility to a desktop service.

### Cloud Server Hosting (VPS / AWS / Railway)
- **Pros:** Static public IP address, 99.9% uptime, native ingress webhook support without tunneling.
- **Cons:** Recurring monthly hosting costs; stores sensitive tokens (`GITHUB_TOKEN`, `DISCORD_TOKEN`, `GEMINI_API_KEY`) on third-party servers; severs the bot's direct tie to the local Windows notification area (System Tray icon) and local desktop app bridge.
- **Rejected:** Unnecessary financial cost and complexity for a single-developer desktop utility.

### High-Frequency Polling (Every 2–5 Seconds)
- **Pros:** Near real-time synchronization between GitHub actions and Discord notifications.
- **Cons:** Rapidly exhausts the authenticated GitHub REST API rate limit (5,000 requests per hour). With 10 open issues polled every 3 seconds, the bot would consume 12,000 requests/hour, resulting in HTTP 403 Rate Limit errors.
- **Rejected:** Exceeds GitHub API quotas.

## Consequences
- **Positive:**
  - Complete $0.00 infrastructure cost with zero recurring subscription fees.
  - Zero router port forwarding, zero DDNS configuration, and zero firewall modifications required.
  - No external tunnel processes to manage or restart.
  - Polling every 30 seconds consumes only ~120 requests/hour per tracked issue, well within GitHub's 5,000 requests/hour limit (<2.5% of quota).
  - Outbound HTTPS traffic avoids exposing the local machine to unsolicited public incoming requests.
- **Negative / Trade-offs:**
  - Up to 30 seconds of latency between a developer closing an issue on GitHub and the Discord thread being notified and renamed.
  - Polling requires the host workstation to be running and connected to the internet.
