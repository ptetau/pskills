---
name: quiz-plan-execute
description: >
  Executes a `.plan.md` that /quiz-plan wrote. Takes each step to completion test-first:
  the test of a step fails before the code exists, and then passes. Each step ends in its
  own commit, and the plan file records the progress. Steps that share a `Parallel group`
  tag run at the same time, with one agent for each step in its own git worktree. A GATED
  step stops for a human review. At the start, the skill asks one question: make a new
  branch for the work or not. At the end, the skill offers a local squash-merge or a PR.
  Use when the user says "/quiz-plan-execute", "execute the plan", "run my plan.md", or
  "build from the quiz-plan".
---

# Quiz plan execute

## Goal

Each remaining step of a plan from [[quiz-plan]] is done, meets its `Done when`, and is one
commit. The run stops for a person only where the plan asks.

## Inputs

- The plan path, else the one match of `plans/*.plan.md`, else ask.
- The plan: Intent and Boundaries bind you. The Progress log gives the first step that is
  not done.
- `references/execution.md`: formats, parallel groups, the finish.

## Outputs

- Before any change: the branch question. Status becomes `In progress`.
- For each step: one commit, with the updated plan file.
- After an AUTO step: one status line. After a GATED step: the commit and the criteria
  met, then wait.

## Constraints

- Write the test of a step first, and quote its failure before you write the code.
- Stop and ask on a dirty tree at the start, and on a `Done when` that cannot fail.
  Boundaries gives the other stops.

## Done when

- For each step: its `Done when` holds, the full test command passes, and
  `git diff --stat` is inside `May modify`.
- The tracker shows 100%, or the run stopped with a question.
