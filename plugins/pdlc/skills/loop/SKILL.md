---
name: loop
description: >
  Runs one unattended pass of pdlc over the GitHub issues of a project. Reads the answers
  to earlier questions, and takes new issues in as intents. Ships them, asks each open
  question on its issue, and merges each intent whose gates all pass. Use when the user
  says "/pdlc:loop", or when a scheduled task runs pdlc with no person watching.
---

# pdlc loop

## Goal

Each open issue goes as far as pdlc can take it with no person: merged and closed, or
stopped with its question on the issue.

## Inputs

- `pdlc/README.md` binds, in particular "Unattended runs", "Bookkeeping on main", and
  "Questions". `pdlc/workflow.json` applies the preset `unattended`.
- `--limit N` (default 3): the most open intents from issues at a time.

## Outputs

- First `python3 pdlc/bin/issues.py answers`. Each answer is the reply of the user to its
  stop, for `pdlc.py next --resume`.
- Then `python3 pdlc/bin/issues.py pull --limit N`, and `/pdlc:ship` with `defaults`.
- After each stop: `python3 pdlc/bin/issues.py ask <ID>`.
- For each intent `in review`: `python3 pdlc/bin/issues.py merge IN-xxxx`.
- Last: `git push origin main`.
- The reply: an `[INFORM]` with one line for each issue.

## Constraints

- Merge only through `issues.py merge`. Exit 5 leaves the merge to a person. Exit 6
  waits for CI. The next run tries again.
- Without the preset `unattended` or GitHub access: stop, and say which is missing.

## Done when

Each intent from an issue is merged, stopped with its question asked, or waits for a
person. `git status --porcelain` is empty, and main is pushed.
