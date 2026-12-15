---
name: edit
description: Opens the A2H editor, reads the queue of notes from the user, and changes the protocol and the editor to match. Use when the user says "/a2h:edit", or asks to change how A2H replies or pages look.
---
# Edit the A2H UX

If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.

## Goal

The user sees each A2H screen in the editor, and queues notes on the screens. Then the protocol and the editor change to match each note. The editor is the main way to change the A2H UX.

## Inputs

- `${CLAUDE_PLUGIN_ROOT}/editor/`: `index.html`, `editor.js`, and `surfaces.js` (each screen as data, with the file that defines it).
- The queue: the `notes` collection of the published editor, or the markdown that the user pastes from **Copy as markdown**.

## Outputs

- The editor for the user. With an Artifact tool, publish the three files, and declare `db` and `dictation`. Without one, give the path of `index.html`.
- For each note: a change to `PROTOCOL.md`, `README.md`, or `overrides.md`, and the same change to `surfaces.js`.
- In the store, each applied note gets the status `done`.

## Constraints

- If a note has more than one fix, ask a `[DECIDE]` first (section 3). When the choice is visual, also add each option to the editor as a setting.
- In the pskills repository, run `python3 scripts/sync_shared.py` after a change to `PROTOCOL.md`.

## Done when

- Each open note is applied or answered.
- The plugin tests pass.
