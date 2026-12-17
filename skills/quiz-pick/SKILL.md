---
name: quiz-pick
description: >
  Visual twin of /quiz-propose. Plans the same decisions as /quiz, and answers each one itself.
  Shows all the answers on one phone page, built with /soft-ui in the android theme.
  The page is a ranked list, most consequential first. The user taps a line to see the
  reasons and the lettered options, taps an option to change the answer, and presses Send.
  Send is the "go". Use when the user says "/quiz-pick", "show me your picks", or "propose
  answers on a page". Best on a phone, when the user wants to approve, not to answer.
---

# Quiz pick

## Goal

The user sees each open decision as a proposed answer on a page, taps only the answers that
they dispute, and presses Send. Send starts the work.

## Inputs

- The words of the user, and the codebase when it settles a decision.
- `references/format.md`: the rows, the page spec, and how to read the answers.
- `/soft-ui` (`scripts/softui.py`), with the `android` theme.

## Outputs

- `<name>.proposals.json` and `<name>.page.yaml`.
- The page: an Artifact when the session has the tool, otherwise an `--inline` file.
- The reply: an A2H `[DECIDE]` of five lines or fewer, with the page link.
- After the answers: one sentence on what they mean, then the work.

## Constraints

- Choose the decisions, their rank, and the `guess` marks by `references/format.md`. Recommend
  no option in a `guess` row.
- Write each option of each row now. Option A is the proposal.
- Do not start the work before the answers arrive. A row that the user did not change keeps
  its proposal.
- If `/soft-ui` is missing, stop and say so.

## Done when

- The user sent the answers with `go`.
- The page shows each final answer.
