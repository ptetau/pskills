---
name: titles
description: Renames the sessions of the user to the A2H session-title form. The session list then shows the kind of work, the goal, and the state of each session. Use when the user says "/a2h:titles", or asks to rename, retitle, or tidy their sessions. Pass "dry-run" to see the new titles with no rename.
---
# Session titles

If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.

## Goal

Each session that the user can list has a title in the form that section 5 of the protocol gives. The state in each title agrees with the latest summary of that session.

## Inputs

- The session tools of the harness: one lists the sessions, and one sets a title.
- The argument `dry-run`, if the user gives it.

## Outputs

- One rename for each session whose title must change.
- An `[INFORM]` reply with the count of renames, each failure, and three example titles.

## Constraints

- Read each page of the session list.
- Take the state from the summary or the status of the session.
- Keep the kind of a title that already has the form.
- Only rename. Do not message, archive, or change a session.
- A rename result is large. Run the renames in a subagent that returns only the count and the failures.
- With `dry-run`, show the old and the new title of each session, and rename nothing.
- If no tool sets a title, stop (rule G7).

## Done when

- Each listed session has a title in the form, or is in the list of failures.
