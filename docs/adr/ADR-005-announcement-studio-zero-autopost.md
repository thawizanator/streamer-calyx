# ADR-005: Zero Auto-Post Guarantee and Announcement Studio Human-in-the-Loop Isolation

## Status
Accepted

## Date
2026-11-23

## Context
The developer requested functionality enabling the support bot to publish community announcements and release notes to the Discord channel `#💾streamer-calyx` (Channel ID: `1562475048814645372`), using Google Gemini AI to assist with curating rough developer notes into professional Discord markdown embeds.

During requirements analysis, several critical risks and UX constraints were identified:
1. **Accidental / Rogue AI Broadcasts:** Fully autonomous LLM systems can hallucinate features, disclose unfinished internal roadmaps, or generate inappropriate phrasing. Allowing an LLM to post directly to a public announcement channel without prior human review is dangerous.
2. **Access Control Leakage:** If announcement broadcasting was exposed via a button in the main desktop application, every user downloading Streamer Calyx would possess the interface to dispatch messages to the official server's announcement channel.
3. **Developer Confirmation Requirement:** The user explicitly mandated: *"the only time messages/notices/updates are posted is when we tell it to"*, and explicitly rejected any broadcast buttons inside the public client software.

## Decision
Implement a strict Human-in-the-Loop (HITL) architecture with zero automated posting:
1. **Decoupled Two-Step Workflow:**
   - **Step 1 (Curate / Preview):** Calling `POST /api/curate-announcement` or typing `/announce` invokes Gemini to structure and polish raw notes into embed JSON (`title`, `description`, `fields`, `color`, `footer_text`). **This endpoint NEVER dispatches to Discord.** It only returns a draft for preview.
   - **Step 2 (Publish / Confirmation):** Only an explicit call to `POST /api/publish-announcement` (or clicking the explicit "Post Announcement" button in the web UI) will dispatch the payload to `#💾streamer-calyx`.
2. **Local System Tray / Studio Isolation:** The Announcement Studio UI is hosted locally at `http://127.0.0.1:8000/announcements` and launched strictly via the Windows notification area tray menu (`📢 Create Announcement...`). It is completely absent from the distributed client application binary.
3. **Discord Admin Role Restrictions:** The `/announce` Discord slash command requires Discord `Administrator` permissions (`default_permissions=discord.Permissions(administrator=True)`) and presents all AI drafts inside an ephemeral (private) message visible only to the invoking administrator, complete with an interactive `Post to #💾streamer-calyx` confirmation button.

## Alternatives Considered

### Autonomous One-Step Posting (`/announce <notes>` -> Direct Post)
- **Pros:** Fast and effortless; one command immediately posts to the channel.
- **Cons:** High probability of AI hallucination, incorrect markdown rendering, or formatting errors appearing permanently in public community channels.
- **Rejected:** Violates developer requirement for zero unauthorized automated posts.

### In-App Announcement Studio Button in Desktop App
- **Pros:** Convenient to access while testing the app.
- **Cons:** Increases client binary footprint; risks exposing administrative broadcast controls to end users.
- **Rejected:** Explicitly rejected by user: *"i do not like the idea of a button on the Calyx app cause then anyone and everyone could possibly post messages, if we were to add it to an application, i say add it to the server app that we have in the hidden app icon drawer on the task bar"*.

## Consequences
- **Positive:**
  - 100% guarantee that no announcement is ever published to Discord without the developer reviewing and confirming the preview.
  - Complete isolation from end-user binaries; broadcast tooling exists only on developer's workstation tray or Discord admin role.
  - Live interactive preview in the browser allows fine-tuning markdown, colors, tags, and fields before sending.
  - Ephemeral slash command flow prevents public chat clutter during drafting.
- **Negative / Trade-offs:**
  - Requires a two-step action (Curate -> Publish) rather than instant one-click posting.
