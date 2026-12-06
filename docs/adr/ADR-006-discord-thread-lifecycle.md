# ADR-006: Discord Thread Auto-Archiving Lifecycle (24-Hour Active Window)

## Status
Accepted

## Date
2026-11-23

## Context
When an in-app bug report or slash command report is processed, the support bot creates an issue on GitHub and opens a corresponding public Discord thread under `#streamer-calyx-bugs` (`1562473755861717082`).

When a developer subsequently resolves and closes the issue on GitHub, the bot must determine how to handle the active Discord thread. Multiple options exist in Discord's thread lifecycle API:
1. **Immediate Deletion:** Permanently delete the thread channel.
2. **Immediate Archive & Lock:** Archive the thread and set `locked=True`, preventing any further messages from anyone except administrators.
3. **Notify & Rename, Retaining Inactivity Auto-Archive:** Post resolution details and mention the user, rename the thread to `Resolved #<num>: <title>`, and allow Discord's natural inactivity auto-archive timer (`auto_archive_duration=1440` minutes / 24 hours) to archive the thread once discussion concludes.

When consulted on this decision, the user explicitly chose option 3: *"keep it the way it is for now"*, prioritizing transparent user visibility over aggressive channel purging.

## Decision
Configure all spawned bug threads with an active 24-hour window (`auto_archive_duration=1440` minutes) and adopt the following resolution lifecycle:
1. **Thread Creation:**
   - Threads are spawned directly from the bot's root triage message with `name="Issue #<num>: <title>"` and `auto_archive_duration=1440`.
2. **On Issue Resolution (GitHub Closed):**
   - The bot inspects the closing event and fetches the last comment on GitHub to extract resolution details.
   - The bot dispatches a green Discord Embed (`✅ GitHub Issue #<num> Closed`) into the thread, tagging the original reporting user (`🔔 <@author_id> Your issue has been marked resolved!`).
   - The bot renames the thread title to prefix `Resolved #<num>: <title>` (e.g. `Resolved #12: Border overlay flickers...`), providing clear visual status in Discord's thread drawer.
3. **Inactivity Transition:**
   - The thread remains unlocked, allowing the reporting user to verify the fix or reply with follow-up feedback.
   - After 24 hours of inactivity (no new messages), Discord automatically archives the thread without deleting its message history.
   - If a user sends a message in an archived thread, Discord automatically unarchives it, allowing seamless re-engagement if a regression occurs.

## Alternatives Considered

### Immediate Thread Deletion (`thread.delete()`)
- **Pros:** Keeps the bug channel completely clean with zero old threads.
- **Cons:** Irrevocably destroys context, troubleshooting steps, and workarounds; leaves users confused about what happened to their report.
- **Rejected:** Detrimental to community transparency and troubleshooting.

### Immediate Thread Locking (`thread.edit(locked=True, archived=True)`)
- **Pros:** Prevents users from reviving ("necro-posting") old resolved issues months later.
- **Cons:** Prevents the user from confirming whether the fix actually solved their issue; feels punitive and dismissive to users.
- **Rejected:** User chose to keep threads open for user verification.

## Consequences
- **Positive:**
  - Streamers and community members receive an explicit notification and explanation when their bug has been addressed.
  - The `Resolved #<num>` prefix provides instant visual distinction between open and closed issues in the Discord UI.
  - Channels naturally clean themselves up after 24 hours of inactivity without administrative intervention.
  - Searchable resolution history is preserved for future users experiencing similar problems.
- **Negative / Trade-offs:**
  - Resolved threads remain visible in the active channel list for up to 24 hours following the resolution notice before auto-archiving.
