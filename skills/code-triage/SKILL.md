---
name: code-triage
description: >
  Keeps a short backlog of GitHub issues for the worst code of a repository. Scores the code
  with /codescore, and reads each of the worst functions. Files one issue for each function
  that is truly hard to read, with the cause and a concrete fix. Each run tops the backlog up
  to N open issues, so fixing an issue brings in the next worst function. Skips functions
  that already have an issue, or that a person or an earlier run rejected. Use when the user
  says "/code-triage", or asks to find the worst code and make issues for it. Also use for a
  scheduled code-health loop.
---

# Code triage

## Goal

The repository has N open issues with the label `code-health` (default 5), each for one of the
worst functions that a reader finds hard to follow. Each issue says why, and gives one fix.

## Inputs

- A checkout of the repository, and its `OWNER/NAME`.
- `python3 scripts/triage.py candidates --repo OWNER/NAME --root DIR [--backlog N]`.

## Outputs

- A drafts file (`references/drafts.md`), then `triage.py file --repo OWNER/NAME DRAFTS.json`.
- The reply: each new issue with its link, and each rejected function.

## Constraints

- Read the full code of each candidate before you judge it. Reject complexity that a reader
  follows with ease, for example a flat lookup `switch`.
- Base each fix on that code, for example guard clauses or one named method for each case. Do
  not split a function only to lower a number.
- On the first run in a repository, run `file --dry-run`. Show the drafts, and file them only
  after the user agrees.

## Done when

- The open `code-health` issues equal N, or `candidates` lists no function to file.
- `file` printed a line for each issue and each rejection.
