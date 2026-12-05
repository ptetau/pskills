# Change Plan: one workflow schema for pdlc and slice, and the best-practice changes as policies

**Owner:** `you` · **Status:** Done
**Branch:** `ccr-342177a4-8yqapu` · **Plan location:** `plans/archive/workflow-schema.plan.md`
**Progress:** ████████████ 16/16 steps completed (100%)

## How to use this document (read this first, every session)

You are an agent that executes this plan. Assume that you have no memory of earlier sessions.

1. Read Intent, Approach, Ground truth, and Boundaries in full.
2. Read the Progress log to find the current state. Do not do a completed step again. Do not reopen a decision that the log records.
3. Resume at the first step that is not marked done. Obey the gate of that step. If the step has a `Parallel group` tag that other not-done steps share, those steps run together (see `/quiz-plan-execute`).
4. After each step, add an entry to the Progress log. Then, before you continue, examine the step against its done criteria.
5. If an action that you plan conflicts with Intent or Boundaries, stop and ask. Do not resolve the conflict yourself.

## Intent

Today, the workflow of each harness is in code and in prose. The pdlc harness keeps its stage order in
`pdlc.py`, its merge rules in `check_merge.py`, its remits in `make_packets.py` and
`config.md`, and its barriers in `hooks/guard.py`. The slice harness keeps its order in `slice.py`, its
hand-offs in `contracts.json`, and its barriers in `hooks/guard.py`. Each skill also names
its next stage. Thus, a lesson such as "write the tests after the code" needs edits to
scripts and prompts in several places.

After this change, these things are true:

- One JSON schema gives the workflow of each harness: entities, stages, roles,
  barriers, gates, review remits, human checkpoints, risk rules, test order, trailers, and
  delivery.
- One shared engine reads the schema and decides the next stage and its effective policy.
  Each harness only collects the facts (statuses, handoffs, files) and gives them to the
  engine.
- A generated `WORKFLOW.md` shows each workflow as a Mermaid diagram and tables. The command
  `workflow.py explain` prints the effective policy for one stage or one change.
- A team changes its workflow with a small override file in its project. The eight
  recommendations of `docs/workflow-comparison-2026-12.md` exist as policies that are off
  by default, and as named presets.
- With no override, pdlc and slice behave exactly as they do today.

**Not doing:**

- No bench runs, and no `/vet` runs, in this plan. The pull request says "not measured".
- No change to a default behaviour. A default changes only in a later, measured plan.
- No change to the other skills: quiz, quiz-plan, quiz-plan-execute, quiz-visual, vet,
  probe, argue, decompose, blueprint, and improve-writing.
- No merge of pdlc and slice into one harness.

## Approach

**Chosen:** typed primitives in code, and composition and policy in a JSON schema. The
plugin ships a default workflow. A project overrides only the policies that it changes.
The engine gives each skill its stage and its effective policy.

**Considered:**

- Everything in config (gates as shell strings, prompts from templates). Rejected: logic
  moves into strings that no test covers.
- Order and toggles only. Rejected: most of the eight recommendations would still need code.
- Separate schema formats for each harness. Rejected: a lesson in one harness would need a
  second edit in the other.
- Skills generated from the schema. Rejected: generated prose is hard to vet, and
  `/improve-writing` cannot edit it.
- Skills that read the schema file directly. Rejected: each model run would interpret the
  merge and the conditions again.
- TOML or markdown for the schema. Rejected: the Python standard library reads TOML only
  from version 3.11, and markdown needs a custom parser for nested items.

### The schema in short

The schema version is `pskills-workflow/1`. A workflow file has these top-level keys. Step 2
writes the full format in `shared/workflow/FORMAT.md`.

| Key | Holds |
|---|---|
| `entities` | Each entity (pdlc: intent, change. slice: spec, slice) and its statuses |
| `paths` | Named path sets, for example `checks`, `app`, `reviews`. Each value comes from a `config.md` field or a literal glob |
| `roles` | Each agent role: its agent name, and the path sets that it can read and write |
| `barriers` | Rules that no override can weaken, for example "the builder never writes `checks`" |
| `stages` | Each stage: its entity, its skill, its role, the facts that start it (`when`), and its next stage |
| `gates` | Each gate: a primitive kind, its arguments, and where it applies (`commit`, `merge`) |
| `reviews` | Each remit: when it runs, what its packet holds, and whether it can raise the risk tier |
| `checkpoints` | Each human stop: its kind (`ratify`, `answer`, `approve-merge`) and its `when` |
| `risk` | Ordered rules that match facts (paths, dependency files, diff size, tags) to a tier |
| `policy` | Single switches: `test_order`, `delivery`, `trailers.provenance`, `mutation` |
| `presets` | Named partial overrides, for example `risk-tiered` and `team` |
| `note` | A reason, on any object, because JSON has no comments |

A primitive is a named kind that the engine knows, with a fixed set of arguments. Examples
of gate primitives are `checks-pass`, `lock-unchanged`, `review-passed`,
`interface-in-specs`, `acceptance-passed`, `security-scan`, `mutation-score`,
`trailers-present`, and `human-approval`. A new kind of primitive is code one time. After
that, a team turns the primitive on, orders it, or scopes it with config only.

The merge order is: plugin default, then each preset that the project names, then the
project override. A later layer replaces a scalar, and merges an object by key. A list of
objects merges by `id`. An item with `"remove": true` removes the item. The validator
refuses a result that weakens a `barriers` rule.

## Ground truth

- **Key files:**
  - pdlc engine and gates: `plugins/pdlc/skills/init/references/bin/pdlc.py` (`intent_step`,
    `change_step`, `handle_next`), `check_merge.py` (`DEFAULT_REMITS`, `remits`, the gate
    checks), `make_packets.py` (`DEFAULT_REMITS`, `compliance_applies`), `pdlclib.py`.
  - pdlc hooks: `plugins/pdlc/hooks/guard.py` (barriers), `hooks/commits.py` (trailers).
  - pdlc templates and defaults: `plugins/pdlc/skills/init/references/templates/config.md`,
    `templates/README.md`, `defaults/DES-pdlc-commit-trailers.md`,
    `adapters/delivery-github.md`, `reviews/*.md`.
  - pdlc skills: `plugins/pdlc/skills/*/SKILL.md`. Upgrade:
    `plugins/pdlc/skills/upgrade/scripts/upgrade.py`, `references/known.json`.
  - slice: `plugins/slice/bin/slice.py` (`next_step`), `hooks/guard.py`,
    `contracts.json`, `templates/config.md`, `skills/*/SKILL.md`, `agents/*.md`,
    `workflows/slice-build.js`.
  - Shared files: `scripts/sync_shared.py`. Known pdlc files: `scripts/pdlc_known_files.py`.
  - Bench: `bench/run_bench.py`, `bench/test_bench.py`.
  - New: `shared/workflow/workflow.py` (the master engine), `shared/workflow/FORMAT.md`,
    `shared/workflow/test_workflow.py`. `sync_shared.py` copies the engine to
    `plugins/pdlc/skills/init/references/bin/workflow.py` and `plugins/slice/bin/workflow.py`.
  - New: `plugins/pdlc/workflow.json`, `plugins/slice/workflow.json`, and a generated
    `WORKFLOW.md` next to each.
- **Build / test / lint:** the full list in `AGENTS.md` ("Tests"). The pdlc tests take about
  two minutes (704 tests). `scripts/pdlc_known_files.py --check` needs the full git history:
  run `git fetch --unshallow origin` first in a shallow clone.
- **Conventions:**
  - `AGENTS.md`: the writing rules, the skill form (Goal, Inputs, Outputs, Constraints,
    Stages, Done when), and the 200-word skill budget that `scripts/check_skill_form.py`
    checks.
  - `WRITING-GUIDELINES.md` for all text, and `improve-writing/scripts/check_writing.py` to
    check it.
  - The scripts use the Python standard library only.
  - pdlc init copies `references/bin/` into each project as `pdlc/bin/`.
  - pdlc core rules: `plugins/pdlc/OUTLINE.md` section 2.
- **Prior art:**
  - PR #27 (declarative pdlc skills with scripts that write the structured outputs) moved
    procedure out of the prose and into scripts. It is the closest change in shape.
    `plans/archive/pdlc-declarative-map.md` maps each old rule to its new place. Do the
    same here for each rule that moves into the schema.
  - `plans/archive/pdlc-speed.plan.md`, round 1: a gate passed while the runs stopped early,
    because the gate did not check that pdlc finished. Lesson: an equivalence check must
    compare the full decision, not only a pass or fail.
  - PR #34 (slice tests after the slice) changed the slice test order with a code and
    prompt rewrite. This plan makes that kind of change a policy.

**Verification rule:** before you call a function, an API, or a library feature that is not
listed above, find its actual definition. Read the definition in the source or in the
installed package. Do not write a call from your memory of what the API "probably" looks
like. If you cannot find the definition, stop and ask.

## Boundaries

- **May modify:** `plugins/pdlc/**`, `plugins/slice/**`, `shared/workflow/**` (new),
  `scripts/sync_shared.py`, `scripts/pdlc_known_files.py`, `scripts/skill_budgets.json`
  (only to add a skill to `enforced`), `bench/**`, `AGENTS.md` (the "Tests" list only),
  `docs/**`, `plans/**`, `README.md`, `.claude-plugin/marketplace.json` (descriptions only).
- **Must not touch:** the other skills (`quiz`, `quiz-plan`, `quiz-plan-execute`,
  `quiz-visual`, `vet`, `probe`, `argue`, `decompose`, `blueprint`, `improve-writing`), and
  the "earned" words in `scripts/skill_budgets.json`. Do not run the bench or `/vet`. They
  spend money.
- **Stop and ask when:** an unexpected test fails, a change is necessary outside "may
  modify", or the instructions of a step are ambiguous. Also stop and ask when you tried the
  same fix two times without success. Two failed attempts mean that the plan is wrong, not
  that more effort is necessary.
- **Assumptions (re-check every step):**
  - The next stage of each harness depends only on facts that a script can read. These facts
    are statuses, handoff titles, lock lines, and files. Nothing depends on hidden state.
  - With no project override, the engine gives the same decisions as today's code, for
    each fixture in the existing tests.
  - The engine runs on Python 3.9: no `match`, no `X | Y` type syntax, and no `tomllib`.
  - The hooks still get `agent_type` from Claude Code, as `hooks/guard.py` reads it today.
  - GitHub renders Mermaid in a markdown file and in a pull request diff.
  - This session cannot reach the GitHub API for stacked pull requests. Tests mock each
    GitHub call. Read the GitHub changelog of 6 October 2026 for the real API shape before
    you write the adapter.

**Riskiest assumption:** a schema-driven engine reproduces today's pdlc `next` decisions
exactly. The hard cases are resume after a stop, the acceptance hand-back, the approval hold, and the order of
the changes in a stack. Step 1 tests this assumption, so step 1 comes first.

## Steps

Each step has a size that fits in one session. The gates have these meanings. **AUTO**
(the default) means complete the step and continue without a human. **GATED** means
complete the step, log it, then stop and wait for a human review.

Each step also declares a **Touches** footprint and **Depends on** edges.
`/quiz-plan-execute` diffs these fields to decide which not-done steps can run as a
parallel group.

### Step 1: Prove that the engine can drive pdlc `next` · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Write the smallest form of `shared/workflow/workflow.py`. It loads one JSON workflow,
     and evaluates `stages[].when` conditions against a dictionary of facts, in order. It
     returns the first stage that matches.
  2. Write `plugins/pdlc/workflow.json` with only `entities` and `stages`. The stages encode
     the decisions of `intent_step` and `change_step` in `pdlc.py`.
  3. Change `pdlc.py` so that `intent_step` and `change_step` only collect facts (statuses,
     the last handoff, the approval hold, the acceptance lock, the newer hand-back) and ask
     the engine. Copy the engine to `references/bin/workflow.py` by hand for now.
  4. Count the condition operators and the special facts that the encoding needed. Record
     them in the Progress log.
- **Done when:** `(cd plugins/pdlc && python3 -m unittest tests.test_next tests.test_pdlc_cli)`
  passes with no edit to a test. `intent_step` and `change_step` return no stage name that
  is written in the code: each stage name comes from `workflow.json`. A test that renames a
  stage in a copy of `workflow.json` sees `next` print the new name. The Progress log lists each operator and fact. Stop and ask if
  the encoding needs a fact that hides a full decision (for example `next_stage_is_show`).
  The kill criterion then applies.
- **Out of scope here:** gates, roles, remits, slice, the renderer, and the format document.
- **Touches:** `shared/workflow/workflow.py`, `plugins/pdlc/workflow.json`,
  `plugins/pdlc/skills/init/references/bin/pdlc.py`,
  `plugins/pdlc/skills/init/references/bin/workflow.py`
- **Depends on:** none

### Step 2: Complete the schema format, the layers, and the validator · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Write `shared/workflow/FORMAT.md`. It gives each top-level key of "The schema in
     short", each primitive kind and its arguments, the condition operators, and the merge
     order of the layers.
  2. Extend the engine with these parts:
     - `load(default, presets, override)`, which merges the layers in the documented order.
       The default layer can be one `workflow.json` plus parts named `workflow.*.json`, so
       that parallel steps edit different files.
     - `validate`, which checks types, unknown primitive kinds, references to missing
       stages, roles, or path sets, and any result that weakens a `barriers` rule.
     - A primitive registry for gates, checkpoints, delivery modes, and risk rules. The
       registry holds each primitive that steps 4, 5, and 6 need, so that those steps do not
       edit the engine. For pdlc: `checks-pass`, `lock-unchanged`, `review-passed`,
       `interface-in-specs`, `acceptance-passed`, `requirements-verified`,
       `stack-ready`, `trailers-present`, and `human-approval`. For slice: `tests-pass`,
       `no-regression`, `security-scan`, `no-open-major`, and `round-limit`.
     - Typed `policy` keys that each workflow file declares.
  3. Write `shared/workflow/test_workflow.py` for the merge, the validator, and each
     primitive kind.
  4. Add the engine to `scripts/sync_shared.py`, with the two copies.
- **Done when:** `python3 shared/workflow/test_workflow.py` passes. A test proves that an
  override which lets the builder role write `checks` fails validation.
  `python3 scripts/sync_shared.py --check` passes. Step 1's tests still pass.
- **Out of scope here:** encoding the gates, roles, and remits of each harness (steps 4, 5,
  and 6).
- **Touches:** `shared/workflow/**`, `scripts/sync_shared.py`,
  `plugins/pdlc/skills/init/references/bin/workflow.py`, `plugins/slice/bin/workflow.py`
- **Depends on:** Step 1

### Step 3: Generate WORKFLOW.md and add the explain command · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add `workflow.py render WORKFLOW_JSON`. It writes a markdown file with a Mermaid state diagram of the stages. The file also has
     tables of roles and barriers, gates, remits, checkpoints, risk rules, policy, and presets. Each row shows its `note`.
  2. Add `workflow.py render --check`, which exits 1 when the committed file is out of date.
  3. Add `workflow.py explain [STAGE] [--facts FILE] [--json]`. It prints the effective
     stage, role, gates, remits, checkpoints, and risk tier, with the rule that caused each
     item.
- **Done when:** `render` writes `plugins/pdlc/WORKFLOW.md` from the Step 1 workflow, and
  `render --check` passes on it. A test changes one stage and sees `render --check` fail.
  `explain --json` output parses as JSON in a test.
- **Out of scope here:** an interactive HTML page.
- **Touches:** `shared/workflow/**`, `plugins/pdlc/WORKFLOW.md`, the two engine copies
- **Depends on:** Step 2

### Step 4: Move the pdlc gates and remits into the schema · `[x]` AUTO · Parallel group: P1

- **Do:**
  1. Encode the gates of `check_merge.py` and the remits of `make_packets.py` as `gates`
     and `reviews` in `plugins/pdlc/workflow.json`. The compliance skip of
     `compliance_applies` becomes a `when` condition.
  2. Change both scripts to read the gate list and the remit list from the engine. The
     gate logic of each check stays in the script as the code of its primitive.
  3. Remove both copies of `DEFAULT_REMITS`.
- **Done when:** `tests.test_check_merge` and `tests.test_make_packets` pass with no edit to
  a test. `grep -n DEFAULT_REMITS` finds nothing in `plugins/pdlc`. `workflow.py validate`
  passes on the pdlc workflow. Step 7 regenerates `WORKFLOW.md` after steps 4 and 5 merge.
- **Out of scope here:** risk tiers and mutation testing (steps 10 and 11).
  Do not edit the engine. If a primitive is missing, stop and ask.
- **Touches:** `plugins/pdlc/skills/init/references/bin/check_merge.py`,
  `plugins/pdlc/skills/init/references/bin/make_packets.py`, `plugins/pdlc/workflow.json`
  (the `gates` and `reviews` keys)
- **Depends on:** Step 3

### Step 5: Move the pdlc barriers into the schema · `[x]` AUTO · Parallel group: P1

- **Do:**
  1. Encode the "Who does what" table of `OUTLINE.md` section 7 as `roles`, `paths`, and
     `barriers` in a separate file, `plugins/pdlc/workflow.roles.json`. The engine loads
     this file as part of the default layer. A separate file lets steps 4 and 5 run
     together.
  2. Change `plugins/pdlc/hooks/guard.py` to ask the engine whether an agent can read or
     write a path. The hook loads the engine from the project's `pdlc/bin/`, or from the
     plugin when the project has no copy.
- **Done when:** `tests.test_guard` and `tests.test_dashboard_guard` pass with no edit to a
  test. A new test proves that an override cannot let `pdlc:builder` write a check file.
- **Out of scope here:** slice barriers (step 6).
  Do not edit the engine. If a primitive is missing, stop and ask.
- **Touches:** `plugins/pdlc/hooks/guard.py`, `plugins/pdlc/workflow.roles.json`,
  `plugins/pdlc/tests/test_guard.py` (new tests only)
- **Depends on:** Step 3

### Step 6: Move slice onto the engine · `[x]` AUTO · Parallel group: P1

- **Do:**
  1. Write `plugins/slice/workflow.json`. The file holds these items:
     - The stages of `next_step` in `slice.py`.
     - The roles and barriers of `hooks/guard.py`.
     - The refusals of `slice.py commit`, as gates.
     - The round limits (5 test rounds and 3 review rounds), as policy.
     - The one human checkpoint (`ratify`).
  2. Change `slice.py next_step`, `slice.py commit`, and `hooks/guard.py` to collect facts
     and ask the engine.
  3. Make `tests/test_contracts.py` check that `contracts.json` and `workflow.json` name
     the same stages and statuses.
  4. Generate `plugins/slice/WORKFLOW.md`.
- **Done when:** `(cd plugins/slice && python3 -m unittest discover -s tests)` passes with no
  edit to an existing test. `render --check` passes for slice.
- **Out of scope here:** team mode (step 12).
  Do not edit the engine. If a primitive is missing, stop and ask.
- **Touches:** `plugins/slice/**`
- **Depends on:** Step 3

### Step 7: Make the skills follow the engine · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add `next --json` to `pdlc.py` and `slice.py`. It prints the stage, the ID, and the
     effective policy from `workflow.py explain`. `pdlc.py handoff ID STAGE` fills in the
     next stage from the engine when the skill does not give one.
  2. Change each pdlc and slice skill to read its policy from that output. Remove each place
     where a skill names its next stage or repeats a policy that is now in the schema. Move
     the shared rule to the pdlc README "Stages and handoffs" section and the slice README.
  3. Write `plans/archive/workflow-schema-map.md`, as PR #27 (declarative pdlc skills) did: each moved rule and its
     new place in the schema.
  4. Add each changed skill to `enforced` in `scripts/skill_budgets.json`.
  5. Regenerate `plugins/pdlc/WORKFLOW.md`.
- **Done when:** `python3 scripts/check_skill_form.py` passes with no new earned words. The
  map file lists each line that named a next stage, and each line is gone. Today these lines
  are in the pdlc skills acceptance, build, change, intake, ready, and tests, and in the
  slice skills spec, plan, and domain. `render --check` passes for both harnesses. All
  plugin tests pass.
- **Out of scope here:** new features.
- **Touches:** `plugins/pdlc/skills/*/SKILL.md`, `plugins/slice/skills/*/SKILL.md`,
  `plugins/pdlc/skills/init/references/templates/README.md`, `plugins/slice/README.md`,
  `plugins/pdlc/skills/init/references/bin/pdlc.py`, `plugins/slice/bin/slice.py`,
  `scripts/skill_budgets.json`, `plans/archive/workflow-schema-map.md`,
  `plugins/pdlc/WORKFLOW.md`, `plugins/slice/WORKFLOW.md`
- **Depends on:** Steps 4, 5, and 6

### Step 8: Add the project override, and migrate existing projects · `[x]` AUTO · Parallel group: none

- **Do:**
  1. pdlc init writes an empty `pdlc/workflow.json` override, with `"presets": []`. Init
     also copies the engine into `pdlc/bin/`.
  2. slice reads an optional `slice/workflow.json` override.
  3. `/pdlc:upgrade` moves the `remits:` line of `config.md` into the override, when the
     line differs from the default. Upgrade also adds the engine to an old project.
  4. Update `known.json` with `scripts/pdlc_known_files.py`.
- **Done when:** `tests.test_upgrade` has a new test: an old project has
  `remits: tests, security`. The upgrade writes an override that removes the other remits.
  Then `explain` shows only those two remits. `python3 scripts/pdlc_known_files.py --check`
  passes.
- **Out of scope here:** any preset content (steps 9 to 14 add the presets).
- **Touches:** `plugins/pdlc/skills/init/**`, `plugins/pdlc/skills/upgrade/**`,
  `plugins/slice/bin/slice.py`, `plugins/pdlc/tests/test_upgrade.py`, `scripts/pdlc_known_files.py`
- **Depends on:** Step 7

### Step 9: Test order as a policy · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add `policy.test_order` with two values. `red-first` is the pdlc default: checks are
     locked before code. `blind-after` is the slice default: code first, then a test writer
     that cannot see the code.
  2. In pdlc, `blind-after` moves the component checks after `build`. The acceptance checks
     stay first, because a person approved their scenarios. The merge gate then checks that
     the tests reviewer saw no app code, in place of the red-first lock.
  3. slice declares `blind-after` as its only supported value, and the validator refuses the
     other value with a clear message.
- **Done when:** a pdlc test sets `test_order: blind-after` in an override only, and `next`
  gives `build` before `tests` for a planned change. With no override, `test_next` passes
  unchanged.
- **Out of scope here:** a measurement of which order is better.
- **Touches:** `shared/workflow/**`, the two engine copies, `plugins/pdlc/workflow.json`,
  `plugins/pdlc/skills/init/references/bin/check_merge.py`, `plugins/pdlc/tests/**`,
  `plugins/slice/workflow.json`
- **Depends on:** Step 8

### Step 10: Mutation testing as a gate · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add the `mutation-score` gate primitive. Its arguments are a command (from a
     `mutation` field in `config.md`, for example `mutmut run` or `npx stryker run`), a
     result format, and a minimum score.
  2. Give the surviving mutants to the tests reviewer: the pdlc tests packet, and
     `review/Sn.tests.md` in slice.
  3. The gate is off by default in both harnesses.
- **Done when:** a test project has a stub mutation command that reports 2 survivors. The
  project fails the gate when the policy is on, and passes when the policy is off. The tests packet lists
  the survivors.
- **Out of scope here:** installing a mutation tool for a project.
- **Touches:** `shared/workflow/**`, the two engine copies, `plugins/pdlc/workflow.json`,
  `plugins/pdlc/skills/init/references/bin/make_packets.py`,
  `plugins/pdlc/skills/init/references/bin/check_merge.py`,
  `plugins/pdlc/skills/init/references/templates/config.md`, `plugins/slice/bin/slice.py`,
  `plugins/slice/workflow.json`, `plugins/slice/templates/config.md`, tests of both plugins
- **Depends on:** Step 9

### Step 11: Risk tiers and the human approval checkpoint · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add the `risk` rules (paths, dependency files, diff size, requirement tags) and the
     tiers `low`, `standard`, and `high`.
  2. A reviewer can write `Risk: high` in its result, and the engine raises the tier.
     Nothing can lower a tier.
  3. Make the `approve-merge` checkpoint conditional on the tier.
  4. Add the preset `risk-tiered`: a person approves `high` changes only. Other changes
     merge when each gate passes.
  5. The default keeps today's behaviour: a person approves each pdlc merge.
- **Done when:** with the preset, a change that touches `auth/login.py` needs approval, and a
  change that touches `docs/x.md` does not. A reviewer result `Risk: high` on the second
  change makes it need approval. `explain` names the rule of each tier.
- **Out of scope here:** auto-merge on GitHub. The adapter only proposes or marks the change.
- **Touches:** `shared/workflow/**`, the two engine copies, `plugins/pdlc/workflow.json`,
  `plugins/pdlc/skills/init/references/reviews/*.md`, `plugins/pdlc/agents/reviewer.md`,
  `plugins/pdlc/skills/init/references/bin/check_merge.py`, `plugins/pdlc/tests/**`,
  `plugins/slice/workflow.json`
- **Depends on:** Step 10

### Step 12: slice team mode · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add the delivery mode `pr-per-slice` to slice: a branch and a pull request for each
     slice.
  2. Add `slice.py gate Sn`, which runs the refusals of `slice.py commit` for CI.
  3. Add the preset `team`: `pr-per-slice`, plus the `risk-tiered` approval. The slice
     reviewer can write `Risk: high`, as the pdlc reviewers can.
  4. Remove the paths of one project from `workflows/slice-build.js`. The script reads them
     from `slice/config.md`.
  5. Document the CI line in `plugins/slice/README.md`.
- **Done when:** a test with the preset `team` sees `slice.py commit` create a branch per
  slice. `slice.py gate Sn` exits 1 on an open major finding, and exits 0 when the slice is
  clean. `grep -n 'Rail.Tests' plugins/slice/workflows/slice-build.js` finds nothing.
- **Out of scope here:** native stacks (step 14).
- **Touches:** `plugins/slice/**`, `shared/workflow/**`, the two engine copies
- **Depends on:** Step 11

### Step 13: Provenance trailer and outcome data · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Add `policy.trailers.provenance`. When it is on, each commit carries
     `Assisted-by: <agent>:<model>`, and `hooks/commits.py` checks it. It is off by default.
  2. Add `pdlc.py outcomes` and `slice.py outcomes`. Each command counts the reverts and the
     fix commits for each intent, change, or slice from the existing trailers and
     `git log`. A fix commit is a later commit with a subject that starts with "Fix". In
     pdlc, the fix commit names the same requirement (`Req`). In slice, the fix commit names
     the same slice (`Slice`).
  3. The pdlc board shows the counts when a tracker is set.
- **Done when:** a test repository with one revert of a `Change: CH-0002` commit makes
  `outcomes` report 1 revert for CH-0002 (the test change). A test with provenance on
  rejects a commit with no `Assisted-by`.
- **Out of scope here:** incident data from outside git.
- **Touches:** `shared/workflow/**`, the two engine copies, `plugins/pdlc/hooks/commits.py`,
  `plugins/pdlc/skills/init/references/bin/pdlc.py`,
  `plugins/pdlc/skills/init/references/defaults/DES-pdlc-commit-trailers.md`,
  `plugins/pdlc/skills/board/SKILL.md`, `plugins/slice/bin/slice.py`, tests of both plugins
- **Depends on:** Step 12

### Step 14: Native stacked pull requests · `[x]` AUTO · Parallel group: P2

- **Do:**
  1. Read the GitHub changelog of 6 October 2026 for the stacked pull request API.
  2. Add the delivery mode `native-stack` to `adapters/delivery-github.md`, with the merge
     queue.
  3. Keep `stacked-branches` (today's behaviour) as the default.
  4. Register the mode in the engine registry. Each GitHub call is mocked in the tests.
- **Done when:** `explain` shows `native-stack` when an override selects it. A mocked test
  shows the adapter's calls in stack order, bottom first.
- **Out of scope here:** a live test on GitHub.
- **Touches:** `plugins/pdlc/skills/init/references/adapters/delivery-github.md`,
  `plugins/pdlc/workflow.json` (the `policy.delivery` key), `shared/workflow/**`, the two
  engine copies, `plugins/pdlc/tests/**`
- **Depends on:** Step 13

### Step 15: Bench support for slice · `[x]` AUTO · Parallel group: P2

- **Do:**
  1. Add `--harness slice` to `bench/run_bench.py e2e`. The bench runs `/slice:run` on the
     same fixtures, and gives the scripted answers to the spec questions.
  2. Record the same totals and stages as for pdlc.
  3. Add a dry-run mode that prints the commands and spends nothing.
- **Done when:** `python3 bench/test_bench.py` passes with new tests for the slice harness.
  `run_bench.py e2e --harness slice --dry-run` prints the plan of the run and exits 0.
- **Out of scope here:** any paid run.
- **Touches:** `bench/run_bench.py`, `bench/test_bench.py`, `bench/README.md`
- **Depends on:** Step 6

### Step 16: Presets, documents, and the full test run · `[x]` AUTO · Parallel group: none

- **Do:**
  1. Write a "lesson as config" test for each of the eight features. Each test changes only
     a project override or a preset, and sees the behaviour change.
  2. Regenerate both `WORKFLOW.md` files.
  3. Update `plugins/pdlc/OUTLINE.md`, `plugins/pdlc/README.md`, `plugins/slice/README.md`,
     and `docs/workflow-comparison-2026-12.md` (a short "Status" note for each
     recommendation).
  4. Add these commands to the "Tests" list of `AGENTS.md`:
     - `python3 shared/workflow/test_workflow.py`
     - `python3 shared/workflow/workflow.py render --check plugins/pdlc/workflow.json`
     - `python3 shared/workflow/workflow.py render --check plugins/slice/workflow.json`
  5. Run `check_writing.py` on each new or changed document.
  6. Move this plan to `plans/archive/`, and update `plans/README.md`.
- **Done when:** each command in the `AGENTS.md` "Tests" list passes, after
  `git fetch --unshallow origin` in a shallow clone. The eight "lesson as config" tests
  pass.
- **Out of scope here:** changing a default.
- **Touches:** `shared/workflow/test_workflow.py`, `plugins/pdlc/WORKFLOW.md`,
  `plugins/slice/WORKFLOW.md`, `plugins/pdlc/OUTLINE.md`, `plugins/pdlc/README.md`,
  `plugins/slice/README.md`, `docs/**`, `AGENTS.md`, `plans/**`
- **Depends on:** Steps 14 and 15

## Verification and rollback

- **A person checks the result by:**
  - Reading `plugins/pdlc/WORKFLOW.md` and `plugins/slice/WORKFLOW.md`. Each one shows
    today's workflow, and the presets that are off.
  - Running `workflow.py explain` on a sample change, with and without the preset
    `risk-tiered`.
  - Checking that the full `AGENTS.md` test list passes, and that the eight "lesson as
    config" tests pass.
- **Failing looks like:**
  - An existing pdlc or slice test needs an edit to pass.
  - `render --check` or `sync_shared.py --check` fails after a step.
  - A skill needs earned words.
  - The schema needs a fact or a primitive that only one stage uses and that hides a full decision.
- **Rollback:** each step is one commit on `ccr-342177a4-8yqapu`. Run `git revert` on the
  commits of the failed steps, newest first. The defaults keep today's behaviour, so the
  commits before the failed step leave pdlc and slice working.
- **Kill criteria:**
  - Step 1 cannot pass `test_next` without a fact that hides a full decision.
  - Step 6 needs more than three primitives that only slice uses. Then a shared format does
    not fit, and the plan goes back to the quiz.

## Progress log

The log has one entry for each step. Add each entry at execution time, not before. The newest entry is last. This log is the only memory that survives between sessions, so record the decisions, not only the actions.

```
[date] Step 1: pending | in progress | done | blocked
Changed: [the files that you touched, in one line]
Decided: [the choices that you made and why, so that the next session does not argue them again]
Surprises: [each thing that did not match the ground truth or the plan]
```

```
[2026-12-05] Step 1: done
Changed: shared/workflow/workflow.py (new), plugins/pdlc/skills/init/references/bin/workflow.py
  (copy), bin/workflow.json (new), bin/pdlc.py, tests/test_workflow_next.py (new),
  skills/upgrade/references/known.json
Decided: the pdlc default workflow lives at plugins/pdlc/skills/init/references/bin/workflow.json,
  not plugins/pdlc/workflow.json. Init copies bin/ into each project as pdlc/bin/, so the default
  must be there. Later steps that name plugins/pdlc/workflow.json mean this file. The same holds
  for workflow.roles.json in step 5.
Decided: the schema has "routes" (an ordered rule list for each entity) next to "stages". A rule
  has "when" and "then". "then" is a stage id, "skip", "stop", {"fact": name}, or {"each": entity}.
  An optional "target" names the entity that the stage acts on (a change can send back to the
  acceptance stage of its intent).
Decided: matchers are three: equals a scalar, is one of a list, and {"not": matcher}. A missing
  fact is null.
Decided: the facts are status, resume, awaits_approval, has_changes, acceptance_locked,
  handoff.stage, handoff.next, handoff.has_reason, intent_handoff.stage, intent_handoff.next, and
  intent_handoff.newer. No fact hides a decision, so the kill criterion does not apply.
Surprises: each new file in bin/ needs a known.json update (scripts/pdlc_known_files.py), or
  test_upgrade.KnownFiles fails. Each later step that changes bin/ must run it.
Surprises: the entity name "change" is also a stage name. The no-stage-names test ignores the
  entity argument of workflow.route.
```

```
[2026-12-05] Step 2: done
Changed: shared/workflow/workflow.py, shared/workflow/test_workflow.py (new),
  shared/workflow/FORMAT.md (new), scripts/sync_shared.py, the two engine copies
  (plugins/pdlc/skills/init/references/bin/workflow.py, plugins/slice/bin/workflow.py),
  plugins/pdlc/skills/upgrade/references/known.json
Decided: load(default, override) is the signature. The default layer is workflow.json plus each
  workflow.<part>.json beside it, in name order. The presets come from the default's "presets", in
  the order that the override lists them. The result records "applied_presets".
Decided: the validator also treats a role that can write a path set as able to read it, so a
  read barrier also refuses write access.
Decided: an override cannot remove or change a barrier of the default: load() compares each
  default barrier with the effective one.
Decided: the policy types are enum, bool, int, and delivery (a known delivery mode).
Surprises: none.
```

```
[2026-12-05] Step 3: done
Changed: shared/workflow/workflow.py, shared/workflow/test_workflow.py, the two engine copies,
  plugins/pdlc/WORKFLOW.md (new), plugins/pdlc/skills/upgrade/references/known.json
Decided: render needs --out. The command for pdlc is
  `python3 shared/workflow/workflow.py render plugins/pdlc/skills/init/references/bin/workflow.json
  --out plugins/pdlc/WORKFLOW.md [--check]`. The "Generated from" line holds the path relative to
  the output file, so --check gives the same result from any folder.
Decided: the diagram follows each stage's optional "next", else the order of the stages list.
  Checkpoints show as person nodes, and the merge gates as one merge node.
Decided: explain takes --facts {"entity", "facts"}. The fact "risk" holds the computed tier, so a
  gate, review, or checkpoint can use "when": {"risk": ...}. Risk evaluation (risk_tier) is in the
  engine now, with the reviewer raise. Step 11 adds the policy and the presets on top of it.
Surprises: none.
```

```
[2026-12-05] Step 4: done (parallel group P1, run by an agent in a worktree)
Changed: bin/check_merge.py, bin/make_packets.py, bin/workflow.json (gates and reviews),
  tests/test_workflow_gates.py (new, 17 tests), skills/upgrade/references/known.json
Decided: six merge gates: requirements-verified (it also checks the assumption markers),
  interface-in-specs, lock-unchanged, review-passed, stack-ready, and acceptance-passed. Each gate
  kind maps to its check function in a GATES table. A merge gate whose kind has no code fails the
  merge.
Decided: the remits: line of config.md still wins when it exists. Step 8 migrates it.
Decided: both scripts load the project override pdlc/workflow.json when it exists. pdlc.py next does
  not yet. Step 8 aligns them.
Decided: the engine import in check_merge.py is lazy, because test_check_order copies
  check_merge.py into a project with no workflow.py.
Surprises: the compliance skip needs "rules listed OR a dependency file changed". The engine has
  only AND, so the agent wrote it as a dict fact inside a not-list. The main thread replaces this
  with an "any" condition in the engine fix after this group.
Surprises: two checks have no gate kind: a conflict with main, and a change that is already
  merged. They always run, after the gates.
```

```
[2026-12-05] Step 5: done (parallel group P1, run by an agent in a worktree)
Changed: bin/workflow.roles.json (new), hooks/guard.py, tests/test_guard.py (9 new tests in a new
  class, no existing line changed), skills/upgrade/references/known.json
Decided: path sets pdlc, reviews, packets, results, frames, checks (config "check folders"),
  acceptance (config "acceptance file"), app, and anything. Roles test-writer, builder, reviewer,
  and recon. Six barriers. Stage roles: acceptance and tests use the test-writer, build the
  builder, verify and show the reviewer.
Decided: the guard reads each barrier's path set and each role's agent from the default layer, so an
  override cannot empty a barrier or move an agent off its role. It fails closed for pdlc:* agents
  when the workflow cannot load or a barrier is broken.
Decided: "a reviewer may not search" stays in guard code (NO_SEARCH). The format has no key for it.
Surprises: an old-versus-new sweep of 30,024 guard calls showed 0 differences. A hook call takes
  about 27 ms, up from about 19 ms.
Surprises: the engine let an override redefine the path set that a barrier names, or change a role's
  agent, and did not check that a barrier names a known path set. The main thread fixes the engine
  after this group.
Surprises: "the test writer never reads app code" cannot be a barrier, because a path set cannot
  give a complement. It rests on the closed read list of the role, which an override can widen.
```

```
[2026-12-05] Step 6: done (parallel group P1, run by an agent in a worktree)
Changed: plugins/slice/workflow.json (new), plugins/slice/WORKFLOW.md (new), bin/slice.py,
  hooks/guard.py, tests/test_contracts.py (1 new test), tests/test_workflow.py (new, 12 tests)
Decided: spec facts are status, has_slices, requirements_uncovered, domain_exists, domain_gaps, and
  domain_problems. Slice facts are status and any_stopped.
Decided: commit runs the commit gates in workflow order. An unknown kind refuses the commit. The
  check "a done or stopped slice cannot be committed" stays in code. The round-limit gate is
  checked by slice.py round, from the policy keys test_rounds (5) and review_rounds (3).
Decided: boundary is not in the implementer's read list, so the boundary-file exception cannot
  unhide a folder above the tests folder.
Surprises: kill criterion not met. Slice needed no primitive beyond the registry. An old-versus-new
  comparison of next and status on 400 random project states showed 0 differences.
Surprises: the existing contract test test_the_forms_of_next_are_the_ones_the_script_prints looks
  for the strings return "spec" and "build %s" in next_step. The agent put them in the docstring.
  That keeps the letter of the test, not its purpose. Step 7 changes the contract of next, and fixes
  this test there.
Surprises: the guard keeps slice-only conventions in code: the config field of each folder, "the
  longest glob owns a file", and the path set name test_findings.
```

```
[2026-12-05] Fix after group P1: harden the engine (not a plan step)
Changed: shared/workflow/workflow.py, shared/workflow/test_workflow.py, shared/workflow/FORMAT.md,
  the two engine copies, bin/workflow.json, bin/make_packets.py, tests/test_guard.py,
  skills/upgrade/references/known.json
Decided: a role that a default barrier names is protected. A later layer can narrow its read and
  write lists, but cannot widen them, change its agent, or remove it. A path set that a barrier or a
  protected role names cannot change. This closes the three side doors that step 5 found, and
  makes "the test writer never reads app code" hold under an override.
Decided: a barrier must name a known path set.
Decided: "when" has two condition keys, "any" (a list) and "unless" (one condition). The compliance
  review uses "unless": {"rules_listed": false, "dependency_files": false}, and make_packets.py gives
  the two flat facts.
Surprises: the step 5 test test_an_override_can_widen_a_role_without_a_barrier recorded the hole.
  It is now test_an_override_cannot_widen_a_protected_role, and asserts the opposite.
```

```
[2026-12-05] Step 7: done
Changed: shared/workflow/workflow.py, test_workflow.py, FORMAT.md, the two engine copies,
  bin/workflow.json, bin/check_handoff.py, bin/pdlc.py, templates/README.md, the pdlc skills
  acceptance, build, change, intake, ready, show, tests, and verify, tests/test_workflow_skills.py,
  known.json, plugins/pdlc/WORKFLOW.md, bin/slice.py, the slice skills spec, plan, domain, and
  build, the slice README, tests/test_contracts.py, tests/test_slice_cli.py,
  scripts/check_pipeline.py, scripts/test_check_pipeline.py, plans/archive/workflow-schema-map.md
Decided: each stage of a workflow has "next" (the default handoff) and "sends_back" (the stages
  that it can send work back to). The engine builds the permitted pairs from them: next, then the
  send-backs, then "user". check_handoff.py takes NEXT from the engine, and the pairs are the same.
Decided: a skill still names a send-back or a stop, because the skill chooses it. A skill does
  not name its default next stage. Its reply names what "next" prints.
Decided: "next --json" prints {next, stage, id, effective} for pdlc.py and slice.py.
Decided: the slice build skill no longer states the round limits. slice.py round enforces the
  policy test_rounds and review_rounds.
Decided: check_pipeline.py counts a handoff with no next stage as the default pair of its stage.
Decided: the slice contract test takes the forms of next from the stage IDs of workflow.json.
  The docstring of next_step no longer copies the routes.
Surprises: the new handoff lines pushed the intake, build, verify, and slice spec skills over
  their word budgets. Shorter reply lines fixed it, with no new earned words.
Surprises: check_pipeline.py required each skill to name each default pair. It needed the
  change above.
```

```
[2026-12-05] Step 8: done
Changed: init/references/templates/workflow.json (new), templates/config.md, templates/README.md,
  skills/init/SKILL.md, upgrade/scripts/upgrade.py, upgrade/references/known.json,
  tests/test_upgrade.py, plugins/slice/bin/slice.py, plugins/slice/tests/test_workflow.py,
  plugins/slice/README.md
Decided: the override template is references/templates/workflow.json. Init copies it to
  pdlc/workflow.json. Upgrade does not manage it like a pdlc file: upgrade writes it only when it
  is missing, or when the remits line moves into it.
Decided: upgrade moves the "remits:" line out of config.md in all cases. A line with the default
  remits leaves the override with no reviews key. A narrower line adds a "remove" entry for each
  missing remit, and a remit that the default lacks becomes a new review.
Decided: the config template has no remits line now. The line still wins in an old project until
  the upgrade moves it, so check_merge.py and make_packets.py did not change.
Decided: slice.py loads slice/workflow.json from the project root. The slice guard still loads only
  the default: an override cannot widen a protected role or weaken a barrier, so the guard result
  is the same.
Surprises: init already copied the engine, because the engine lives in bin/. Upgrade already adds
  each new bin/ file to an old project, so the engine needed no new code there.
```

```
[2026-12-05] Step 9: done
Changed: shared/workflow/workflow.py, test_workflow.py, FORMAT.md, the two engine copies,
  bin/workflow.json, bin/check_merge.py, templates/README.md, the pdlc skills build and tests,
  tests/test_next.py, tests/test_workflow_gates.py, known.json, plugins/pdlc/WORKFLOW.md,
  plugins/slice/tests/test_workflow.py
Decided: a new primitive, the policy layer. An enum policy type can name a layer for each value.
  The engine merges the layer of the effective value after the presets and before the override,
  so the override still wins. This keeps test order a configuration change: the blind-after
  layer of pdlc changes the next of three stages, the "planned" route, and adds a gate.
Decided: a new gate kind, tests-blind. It passes when the tests packet has no code section and
  names no app file from the "Files" section of the change.
Decided: an enum value that a workflow does not support gives "This workflow supports only ...".
  The slice workflow lists only blind-after, so red-first gets that message.
Decided: WORKFLOW.md shows a "Policy layers" table with what each layer changes.
Surprises: the pdlc build and tests skills assumed red-first, and no step of the plan touched
  them. Without an edit, blind-after routed to build, and build stopped for want of a lock. The
  shared rule went to README "Checks before code", and each skill line now says "with
  red-first". No new earned words.
Surprises: test_next.py had one class. Its helpers moved to a base class, Records, so the new
  BlindAfter class does not run the red-first tests again.
```

```
[2026-12-05] Step 10: done
Changed: shared/workflow/workflow.py, test_workflow.py, FORMAT.md, the two engine copies,
  bin/workflow.json, bin/make_packets.py, bin/check_merge.py, templates/config.md (pdlc),
  tests/test_workflow_gates.py, known.json, plugins/pdlc/WORKFLOW.md, plugins/slice/workflow.json,
  plugins/slice/bin/slice.py, plugins/slice/templates/config.md, plugins/slice/tests/test_workflow.py,
  plugins/slice/tests/test_slice_cli.py, plugins/slice/WORKFLOW.md
Decided: a new gate kind, mutation-score, with three keys: config (the config field of the
  command), format, and min_score. The engine checks the keys, and parses two formats: mutmut
  lines ("<name>: <status>") and the Stryker JSON report. The parser lives in the engine, so
  pdlc and slice share it.
Decided: each harness has the policy mutation, off or on. The on value has a layer that adds the
  gate (pdlc at merge, slice at commit), with format mutmut and min_score 80.
Decided: pdlc runs the command in make_packets.py, for the tests packet and for --verify. It
  writes review/tests/mutation.json, and check_merge.py reads that file. The merge does not run
  the tool again. A low score at the merge says "Send them to tests", so the tests stage gets a
  new packet that lists the survivors.
Decided: slice runs the command at commit. Each survivor becomes a "- major: [tests]" line in
  review/Sn.tests.md, which the test writer reads and the implementer cannot.
Decided: the slice gate functions take the gate as a fourth argument, so a gate can read its keys.
Surprises: FORMAT.md lacked tests-blind from step 9. It now lists tests-blind and mutation-score.
```

```
[2026-12-05] Step 11: done
Changed: shared/workflow/workflow.py, test_workflow.py, FORMAT.md, the two engine copies,
  bin/workflow.json, bin/check_merge.py, templates/proposal.md, agents/reviewer.md,
  tests/test_risk.py (new), known.json, plugins/pdlc/WORKFLOW.md
Decided: a new risk match, only_paths: each changed file matches. "paths" needs only one file,
  so a "docs only" rule could not be written with it.
Decided: the pdlc default has four risk rules in order: sensitive-paths (high), dependencies
  (high), large (high, over 400 changed lines), and docs-only (low). The first match wins, so a
  change to docs and auth is high.
Decided: the approve-merge checkpoint is at the show stage with no "when", so a person still
  approves each merge. The preset risk-tiered adds "when": {"risk": "high"}.
Decided: the "Risk:" line of a review result raises the tier only for a review with
  "raises_risk": true. The six code and checks reviews have it. The visual review does not.
Decided: check_merge.py prints an approval line after "ok": if a person approves, the tier, and
  the rule. The proposal gets a "Risk" section with that line. Nothing merges on its own: the
  delivery adapter only proposes, as the plan says.
Surprises: the explain command reads facts from a file, {"facts": {...}}, not from stdin.
Surprises: the slice workflow needed no change. slice has no merge, so it has no approval to tier.
```

```
[2026-12-05] Step 12: done
Changed: shared/workflow/workflow.py, FORMAT.md, the two engine copies, plugins/slice/workflow.json,
  bin/slice.py, contracts.json, templates/config.md, agents/reviewer.md, workflows/slice-build.js,
  README.md, WORKFLOW.md, tests/test_slice_cli.py, tests/test_plugin.py, known.json,
  plugins/pdlc/WORKFLOW.md
Decided: a new delivery mode, pr-per-slice. slice.py commit then makes the branch slice/NNN-Sn
  from the current branch, commits there, and prints the push and pull request line. It runs no
  network command: the plan keeps the adapter to "propose".
Decided: slice.py gate Sn runs the same refusals as commit through one function, check_commit,
  and commits nothing. With an approve-merge checkpoint, gate and commit print an approval line.
Decided: the slice workflow has the same risk rules as pdlc, minus "large". The preset team sets
  the delivery and adds the checkpoint with "when": {"risk": "high"}. The default has no
  checkpoint, so its output did not change.
Decided: the list of dependency files moved into the engine (DEPENDENCY_FILES), for slice. pdlc
  still uses its copy in make_packets.py.
Decided: slice.py config [--json] prints the config fields. The Workflow script reads the tests
  folder and three new optional fields: build command, test build command, and references. The
  script no longer names Rail, dotnet, or C# files.
Surprises: contracts.json lists each config field and subcommand, and its tests check the
  templates and the usage. Both needed the new names.

[2026-12-05] Step 13: done
Changed: shared/workflow/workflow.py (and its copies), shared/workflow/test_workflow.py,
  shared/workflow/FORMAT.md, pdlc workflow.json, hooks/commits.py, pdlc.py, the board skill,
  DES-pdlc-commit-trailers.md, the WORKFLOW.md views, known.json, slice.py, contracts.json,
  and the tests test_commits_hook.py, test_outcomes.py, test_slice_cli.py.
Decided: provenance is a policy type with an "on" layer. The layer adds a trailers-present gate
  at commit, with the trailer Assisted-by in the shape "<agent>:<model>". The default is "off".
Decided: the commit hook loads the engine from the project's pdlc/bin, else from the plugin, and
  adds the problems of each commit gate to its own problems.
Decided: the engine owns the outcome counts (read_commits, outcomes). pdlc.py outcomes and
  slice.py outcomes print them. A revert counts for the unit of the commit that it reverts. A
  "Fix" commit counts for each unit with an earlier commit that shares a link value.
Decided: the board shows the counts of pdlc.py outcomes on each card.
Surprises: the bench counts the writing findings of the default specs. One more trailer in the
  order sentence made it 26 words, so the sentence was split.

[2026-12-05] Step 14: done
Changed: shared/workflow/workflow.py (and its copies), shared/workflow/FORMAT.md,
  shared/workflow/test_workflow.py, pdlc workflow.json, adapters/delivery-github.md, the new
  bin/native_stack.py and tests/test_native_stack.py, plugins/pdlc/WORKFLOW.md, known.json.
Decided: the API shape comes from the GitHub REST docs that the changelog links to: the
  stacks endpoints (version 2026-03-10) and merge-async with merge_action merge_queue.
Decided: delivery is a policy of type "delivery" with a "values" list, not an enum. Thus the
  engine checks each value against its registry and against the list of the workflow.
Decided: native_stack.py stack makes the stack from the "Changes" list of the intent, bottom
  first, or adds new pull requests at the top. native_stack.py queue runs the merge check of
  each change, then queues the top pull request. Only a person runs queue, or tells the agent
  to run it. When a GitHub call fails (exit 3), the adapter falls back to stacked-branches.
Surprises: the agent worktree started at an old commit, so the agent fast-forwarded it to the
  plan branch. The slice delivery type has no "values" list, so a slice override can select
  native-stack. slice.py commit then refuses it.

[2026-12-05] Step 15: done
Changed: bench/run_bench.py, bench/test_bench.py, bench/README.md.
Decided: e2e takes --harness pdlc|slice (pdlc is the default) and --dry-run. A dry run needs
  no label, starts no process, and writes no file.
Decided: a slice run takes at most 8 turns in one session. After each turn, slice.py next
  selects the reply: a scripted answer at spec, "continue" at plan, domain and build, and the
  end at done or stop. Thus a script chooses each reply, not a model.
Decided: slice turns disallow AskUserQuestion, so that the spec skill asks in its reply. Only a
  paid run can check this guess.
Decided: the stages of a slice run come from plugins/slice/workflow.json. The outcome records
  the slice commits and the output of slice.py outcomes.
Surprises: bench/run_experiment.py calls command_e2e with no fixture field. This fault is
  older than this step, and the new code reads its new fields safely.

[2026-12-05] Step 16: done
Changed: shared/workflow/test_workflow.py (the class LessonAsConfig), shared/workflow/workflow.py
  (and its copies), shared/workflow/FORMAT.md, both workflow.json files, pdlc.py, slice.py,
  known.json, plugins/pdlc/OUTLINE.md, plugins/pdlc/README.md, plugins/slice/README.md,
  docs/workflow-comparison-2026-12.md, AGENTS.md, plans/README.md, and the rule map.
Decided: the eight lessons are tests in shared/workflow/test_workflow.py. Seven of them passed at
  once, because steps 9 to 15 built each feature as a policy or a preset.
Decided: the outcome counts had their trailers in code. A new "outcomes" key in each workflow now
  names them, so a project can count the fixes of a change by ticket with an override. The
  default keys give the same counts as before.
Decided: the bench lesson changes the slice workflow file, not a project override. The bench
  measures a harness, so its config is the workflow file of that harness.
Decided: the AGENTS.md render commands use the real paths and --out. The plan text named
  plugins/pdlc/workflow.json, which does not exist.
Surprises: none.
```
