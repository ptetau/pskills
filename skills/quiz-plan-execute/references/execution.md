# How /quiz-plan-execute records and finishes the work

`plan-template.md` of [[quiz-plan]] gives the plan file. This file gives the formats that the
executor writes, and the rules for parallel groups.

## The branch question

Ask one question in the form of [[quiz]], before any change. Record the current branch first
(`git rev-parse --abbrev-ref HEAD`), because the finish needs it as the base.

- **header:** `Branch`
- **question:** `Create a new branch for <plan-name> (<N> steps)?`
- **option A:** `Yes, use <branch>`. It creates the branch from the current HEAD, so that
  each step's commit stays apart from other work in progress, and costs nothing to undo.
- **option B:** `No, use the current branch`. It is the fastest option if you are already
  on a throwaway branch. But it mixes the plan commits with the other commits on that branch.

`<branch>` is the branch of the plan header, if the header names one. The user can also type
a branch name. The fallback uses the layout of [[quiz]], with the heading
`**Question 1 of 1 · Branch**` and the last line `Reply A or B, or type a branch name.`

Recommend A when you are on the default branch, or when the plan has more than one step.
Recommend B when the name of the current branch already refers to this plan. In all other
conditions, recommend nothing. After the reply, confirm the selection in one line.

## The commit of a step

One commit for each step. The commit holds the changes of the step and the plan file. If the
plan defines a lint command, the lint command passes before the commit.

```
<type>(<scope>): <step name>

<one line: what changed and why, with a reference to the plan step>

Plan: <plan-file> · Step <n>
```

The subject is in the Conventional Commits format. In the same commit, the plan file gets
these changes:

- The checkbox of the step changes to `[x]`.
- The header shows the new bar of 12 `█` and `░` characters, and the `X/N (P%)` count.
- The Progress log gets a new last entry:

```
[date] Step <n>: done
Changed: <the changed files>
Decided: <each decision and its reason>
Surprises: <each difference from the ground truth>
```

## Parallel groups

A run of not-done steps with the same `Parallel group` id runs at the same time. Each step of
a group is AUTO, so no pause occurs inside a group.

- Each step gets one agent in its own git worktree, from the current HEAD. Use the Workflow
  tool of the harness with `isolation: 'worktree'` when the session has it. If not, make the
  worktrees yourself (`git worktree add ../<repo>-step-<n> -b step-<n>`) and start a
  maximum of 4 agents at a time.
- An agent gets Ground truth, Boundaries, and the `Do`, `Done when`, `Out of scope here`, and
  `Touches` of its own step. An agent does not get the other steps.
- An agent does the step and its tests. An agent does not commit and does not edit the plan
  file. Two agents that edit the tracker of the plan file always conflict.
- Wait for each step of the group. Then the main session merges the steps in the order of
  the step numbers, not in the order in which the agents finish. For each step, the main
  session applies the diff, updates the plan file, makes the commit of the step, and removes
  the worktree and its branch.
- A step that fails stays in its worktree and is not merged. The other steps still merge.
- If the diff of a step conflicts with an earlier step of the merge, the `Touches` sets were
  incorrect. Do that step one time on the plan branch, in sequence, and record it in the
  "Surprises" line. A second failure is the "two failed attempts" stop.

## The finish

When each step is done:

1. Set the header Status to `Done`.
2. Move the plan file to `plans/completed/<name>.plan.md` (with `git mv` if git tracks the
   file), and update the Plan location field.
3. Ask an A2H `[DECIDE]` (`a2h-protocol.md`): all `<N>` steps are complete on `<branch>`.
   - Option A, **Squash-merge locally**: one commit on `<base>`, then delete `<branch>`.
   - Option B, **Open a PR**: push `<branch>`, and open a pull request with `gh`.

   Mark an option `[RECOMMENDED]` only on evidence, for example a remote that takes pull
   requests.

Each option is an `[AUTHORIZE]` action: do not merge or push before the user selects one.
For option A, show the squash message, which comes from the Intent and the step list, and
get a yes before the commit. Say that `git branch -D` deletes the branch. For option B, if
`gh` is missing, push the branch and give the compare URL. End with the last commit or the
URL of the pull request.
