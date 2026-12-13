---
name: quiz-plan
description: Interactive quiz-driven planning. Asks one question at a time until nothing remains to clarify. Then writes a Change Plan document with Intent, Approach, Ground truth, Boundaries, Steps, Verification, and Progress log. Each step declares a `Touches` file footprint and `Depends on` edges, so that the executor [[quiz-plan-execute]] can run independent steps in parallel. Each step is AUTO by default. A step is GATED (a human checkpoint) only when the user explicitly asks for a checkpoint. Before the skill shows the draft, a red-team pass looks for the ways that the plan can fail. Use for any non-trivial code change that needs a clear plan before the implementation. Use when the user says "/quiz-plan", or asks to "make a plan" or "plan this change".
license: MIT license
metadata:
    skill-author: K-Dense Inc.
---

# Quiz plan

## Goal

A plan file exists that a coding agent with no memory of this session can execute without a
guess. The user answered only what the plan still needed.

## Inputs

- The words of the user, and the codebase.
- `references/plan-template.md`: the plan file and its field rules.
- `references/questions.md`: the question form, and what to ask.

## Outputs

- The plan file, with Status `Draft`.
- The reply, in five lines or fewer: the path, the number of steps, what the red-team pass
  found, and an `[AUTHORIZE]` to run `/quiz-plan-execute <path>`.

## Constraints

- The user confirms the answers before you write the plan.
- Before you show the plan, try to break it (the red-team pass). Correct what the answers or
  the code settle. Each other problem becomes one more question.

## Done when

- Each `Done when` is a result that a command can show to be false.
- Step 1 fails if the riskiest assumption is false.
- No step goes outside `May modify`, or needs a later step.
- The steps cover all the work that the answers imply.
- The rollback works after a failure in mid-plan.
