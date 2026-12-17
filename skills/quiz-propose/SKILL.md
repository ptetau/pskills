---
name: quiz-propose
description: >
  Quick clarifier that proposes answers and does not ask questions. Plans the same decisions
  as /quiz, answers each decision itself, and shows all the answers as one numbered list,
  with the most consequential answer first. The user replies "go" to start the work, or the
  numbers to expand. Each expanded number gets the reasons for its proposal and lettered
  alternatives. Use when the user says "/quiz-propose", "propose answers", or "tell me what
  you would pick". Best when the user wants to approve the answers, not to give them.
---

# Quiz propose

## Goal

The user sees each open decision as one proposed answer, and changes only the answers that
they dispute. One word, `go`, starts the work.

## Inputs

- The words of the user, and the codebase when it settles a decision.
- `references/format.md`: the layout of the list, the expansion, and the replies.

## Outputs

- One reply with at most 7 numbered proposals, most consequential first.
- For each number that the user disputes: the reasons, and lettered alternatives.
- After `go`: one sentence on what the answers mean, then the work.

## Constraints

- Plan the decisions as `/quiz` does (purpose, style, scope, focus, next step). Skip each
  decision that the request or the code settles.
- Rank by the rework that a wrong answer causes.
- Mark a proposal `(guess)` when nothing that the user said or the code shows points to it.
  Then recommend no option for that number.
- Do not start the work before `go`.
- After a change, show the full list again. Flag each line that the change made wrong.

## Done when

- The user said `go`.
- The last list shows each final answer.
