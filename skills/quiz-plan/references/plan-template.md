# The change plan

`/quiz-plan` writes this file. [[quiz-plan-execute]] reads it. Keep each heading and each field
name exact, because the executor finds the fields by name.

## File

`plans/<kebab-case-name>.plan.md` at the project root, with the name from the change. For
example, "Add OAuth login to the API" gives `plans/add-oauth-login.plan.md`. Create `plans/`
if it does not exist.

## Template

````markdown
# Change Plan: [a name from the change]

**Owner:** `[current user from git config, or "you"]` · **Status:** Draft | Agreed | In progress | Done
**Branch:** `[the branch]` · **Plan location:** `[path to this file]`
**Progress:** [visual bar] `[X]/[N] steps completed ([P]%)`

## How to use this document (read this first, every session)

You are an agent that executes this plan. Assume that you have no memory of earlier sessions.

1. Read Intent, Ground truth, and Boundaries in full (and Approach, if the plan has it).
2. Read the Progress log to find the current state. Do not do a completed step again. Do not reopen a decision that the log records.
3. Resume at the first step that is not marked done. Obey the gate of that step. If the step has a `Parallel group` tag that other not-done steps share, those steps run together (see [[quiz-plan-execute]]).
4. After each step, add an entry to the Progress log.
5. If an action that you plan conflicts with Intent or Boundaries, stop and ask. Do not resolve the conflict yourself.

## Intent

[what is wrong now, and what will be different that a person can observe]

[the scope exclusions]

**Not doing:** [what the user excluded]

## Approach

**Chosen:** [one line: the approach that this plan implements]
**Considered:** [the front-running alternatives, and why you rejected each one. If only one sensible approach existed, omit this full section. Do not invent alternatives to look thorough.]

## Ground truth

- **Key files:** [the files and packages that the change touches]
- **Build / test / lint:** [the exact commands]
- **Conventions:** [the style guides, the naming patterns, and the documents to read]
- **Prior art:** [the closest past change, its approximate number of steps, and what broke the last time. "None known" is a valid answer.]

**Verification rule:** before you call a function, an API, or a library feature that is not listed above, find its actual definition. Read the definition in the source or in the installed package. Do not write a call from your memory of what the API "probably" looks like. If you cannot find the definition, stop and ask.

## Boundaries

- **May modify:** [inferred from the key files and the exclusions]
- **Must not touch:** [what the user excluded]
- **Stop and ask when:** a test you didn't expect fails, a change is necessary outside "may modify", or the instructions of a step are ambiguous. Also stop and ask when you tried the same fix two times without success. Two failed attempts mean that the plan is wrong, not that more effort is necessary.
- **Assumptions:** [the things that this plan takes as true. If one of these things is false, the plan is not valid. For example: "the ORM emits one query per row". If the execution shows that an item here is false, stop and ask. Do not add a workaround.]

**Riskiest assumption:** [the part that is most likely to break or to surprise]. Step [1] tests this assumption, so step [1] comes first.

## Steps

Each step has a size that fits in one session. The gates have these meanings. **AUTO**
(the default) means complete the step and continue without a human. **GATED** means
complete the step, log it, then stop and wait for a human review. Use GATED only when the
human explicitly asked for a checkpoint on that step.

Each step also declares a **Touches** footprint and **Depends on** edges. These fields are
not decoration. [[quiz-plan-execute]] diffs these fields to decide which not-done steps can
run as a **parallel group** (concurrent agents, one for each step). If the fields are
incorrect, the grouping does the wrong thing, and nothing shows the error.

[Make the steps for the change. Try to make each step concrete enough that two different readers produce the same change.]

### Step 1: [name] · `[ ]` AUTO | GATED · Parallel group: [none | P1, P2, ...]

- **Do:** [precise instructions]
- **Done when:** [falsifiable criteria]
- **Out of scope here:** [tempting adjacent work to exclude]
- **Touches:** [the files or globs that this step actually edits. Do not include the plan
  file. The commit of each step updates the plan file, so the group rule excludes it.]
- **Depends on:** [the numbers of the steps that the correctness of this step relies on,
  also when the `Touches` sets do not overlap. For example, "Step 2" if this step reads a
  config flag that Step 2 adds. Write `none` if the step is really independent.]

[Add more steps as necessary...]

**Parallel group assignment rule:** two steps are permitted to share a group only if
their `Touches` sets are disjoint **and** neither step depends on the other, directly or
transitively. The step that tests the **Riskiest assumption** does not join a group. That step
always runs alone, first. Any step marked **GATED** also does not join a group. An explicit
human checkpoint runs alone, so that the pause point stays predictable. Thus, each group
contains only AUTO steps.

## Verification and rollback

- **Human verifies by:** [what the user will examine, with the edge cases]
- **Failing looks like:** [the signals that mean stop and roll back]
- **Rollback:** [how to undo the change: a git revert, a feature flag, or a database rollback]
- **Kill criteria:** [the conditions in which the human abandons this change]

## Progress log

The log has one entry for each step. Add each entry at execution time, not before. The newest entry is last. This log is the only memory that survives between sessions, so record the decisions, not only the actions.

```
[date] Step 1: pending | in progress | done | blocked
Changed: [the files that you touched, in one line]
Decided: [the choices that you made and why, so that the next session does not argue them again]
Surprises: [each thing that did not match the ground truth or the plan]
```
````

## Rules of the fields

- **Progress bar.** The bar has exactly 12 characters: `█` for done and `░` for remaining,
  rounded to the nearest character. A new plan has `░░░░░░░░░░░░ 0/N steps completed (0%)`.
  With 1 of 4 steps done, the bar is `███░░░░░░░░░ 1/4 steps completed (25%)`.
- **Approach.** Write the section only when two or more approaches were possible. Select one
  before you write the steps. The steps implement only the selected approach.
- **Step 1** tests the riskiest assumption. If Step 1 fails, the plan is not valid, so Step 1
  comes first and runs alone.
- **Each step** fits in one session and has a result that a command can examine: a passing
  test, a rendered route, a command that works. Split a step that changes about 20 files.
- **Order.** A step does not need an output that a later step makes. Infrastructure comes
  before the code that uses it.
- **The last step** runs the build, test, and lint commands of Ground truth.
- **Gates.** Each step is AUTO. A step is GATED only when the user asked for a checkpoint on
  that step, by name or by a general instruction such as "gate the risky ones".
- **Parallel groups.** Give a group id (`P1`, `P2`) to two or more AUTO steps only when the
  group rule in the template holds. A step with no groupmate has `Parallel group: none`. When
  you are not sure that two steps are independent, write `none`. A missed group costs time.
  An incorrect group breaks the merge.
- **Depends on** also holds a dependency that the file sets do not show. For example, one
  step reads a flag, a schema, or a contract that a different step adds in a different file.
