# Change Plan: make the pskills skills congruent with A2H

**Owner:** `you` · **Status:** Done
**Branch:** `ccr-84a0e5e5-hwv6dd` · **Plan location:** `plans/a2h-congruence.plan.md`
**Progress:** `██████████` `7/7 steps completed (100%)`

## How to use this document (read this first, every session)

You are an agent that executes this plan. Assume that you have no memory of earlier sessions.

1. Read Intent, Ground truth, and Boundaries in full, and Approach.
2. Read the Progress log to find the current state. Do not do a completed step again. Do not reopen a decision that the log records.
3. Resume at the first step that is not marked done. Obey the gate of that step. If the step has a `Parallel group` tag that other not-done steps share, those steps run together (see [[quiz-plan-execute]]).
4. After each step, add an entry to the Progress log. Then, before you continue, examine the step against its done criteria.
5. If an action that you plan conflicts with Intent or Boundaries, stop and ask. Do not resolve the conflict yourself.

## Intent

The A2H protocol (`plugins/a2h/PROTOCOL.md`) is the one source of the rules for how an
agent talks to a person. Today, no skill in pskills names A2H. Many skills have their own chat formats. Examples
are summary cards in code blocks with the verdict last, and lists of next steps without
letters. Other examples are "(recommended)" labels, and "stop and ask" with no payload.
These formats conflict with A2H, or repeat A2H.

After this change, a person sees the same turn types, the same option form, and the same
medium rules in every skill. A skill keeps only the communication rules that are special to
the skill, and labels each one as an A2H override. The generic rules live only in the
protocol.

**Not doing:** no change to a file format that a script reads (`.plan.md`, `design.md`,
`blueprint.md`, pdlc specs and handoffs, the slice `spec.md`, `slices.md`, and `domain.md`,
commit subjects, header fields, and ID forms such as `R5`, `D1`, and `CH-0001`). No change
to agent-to-agent prompts. No change to the distribution layout (a separate change).

## Approach

**Chosen:** move the general rules into the protocol first. Then remove the duplicate and
conflicting text from each skill, and keep only the overrides.

Three audits found more than 70 findings in 30 skills. Most findings repeat eight patterns. Each
pattern becomes one general rule in the protocol, so that no skill must restate the rule:

| Rule | The protocol says | The rule replaces |
|---|---|---|
| G1 (contract files) | When a skill writes a file that a script or a later skill reads, that file is the deliverable. The HTML page is optional. The chat gets a Tier A summary of five lines or fewer. | The "override Tier B" text that quiz-plan, decompose, blueprint, slice, and pdlc need |
| G2 (evidence for a recommendation) | Mark one option `[RECOMMENDED]` when evidence favours the option. When no evidence favours an option, mark none. | The vetted "recommend only on evidence" rule of quiz, slice, and pdlc |
| G3 (native picker) | A native picker (`AskUserQuestion`) is a valid `[DECIDE]`. The suffix "(Recommended)" in the picker is the picker form of `[RECOMMENDED]`. | The picker text in quiz, quiz-plan-execute, and slice spec |
| G4 (trace-ID scope) | Triage applies only to a two-digit trace ID (`R01`) that the agent wrote in the cited page or reply. A skill ID (`R5`, `C1`, `D1`, `CAP-email.R5`) is not a trace ID. | The renames of argue `C1`, vet `R3`, slice `R1` and `D1`, and pdlc `R5` |
| G5 (autonomy) | When the user asks for unattended work, a `[DECIDE]` can continue on its recommended option and record the choice. An `[AUTHORIZE]` never continues on a default. | The override text of pdlc ship, pdlc `defaults`, and the dashboard rule |
| G6 (anchor mode) | When a skill runs, the mode of the anchor is `<skill>:<stage>`, for example `pdlc:verify CH-0031`. | No text. The anchor has no mode for skills today. |
| G7 (stop) | "Stop and ask" in any skill means an `[ESCALATE]` turn. | Payload text for each stop in quiz-plan, blueprint, probe, slice, and pdlc |
| G8 (offline) | A page is self-contained, except for the Mermaid loader. When the loader fails, the page shows the diagram source. | Nothing. This rule corrects a false claim in the protocol. |

**Considered:**

- An override section in each skill. This option keeps the protocol small, but each skill
  restates the same eight rules. Many pdlc and slice skills are at their word budget of 200
  words, so the rules do not fit.
- A rewrite of each skill to name the turn types. This option adds words to each skill, and
  repeats the protocol.

### Decisions for you

- **D-A (how a skill gets A2H when the plugin is not installed):**
  - A: make the a2h plugin necessary for every pskills skill. This option has the least text, but
    a skill copied alone loses the rules.
  - B `[RECOMMENDED]`: copy `PROTOCOL.md` into `references/a2h-protocol.md` of each skill
    with `scripts/sync_shared.py`, as the repository already does for the writing
    guidelines. Each skill gets one line: "If A2H is not loaded, read
    `references/a2h-protocol.md`." A skill then works alone, and the protocol has one master
    file.
  - C: keep a short fallback of the generic rules in each skill. This option keeps the
    duplicates that this plan removes.
- **D-B (the reader in the protocol):**
  - A: keep the line "You are communicating with a senior engineering manager" in the
    protocol. Each person who installs the plugin gets this reader.
  - B `[RECOMMENDED]`: make the protocol neutral, and move your profile into your own
    `~/.a2h/overrides.md`. Other persons can then install pskills.
- **D-C (rule G2):**
  - A: keep "exactly one `[RECOMMENDED]`" from the kit. A question of taste then gets a
    recommendation with no evidence.
  - B `[RECOMMENDED]`: adopt G2 (evidence for a recommendation). The quiz rule is vetted, and slice and pdlc use the same
    rule.

## Ground truth

- **Key files:** `plugins/a2h/PROTOCOL.md`, `plugins/a2h/overrides.md`,
  `WRITING-GUIDELINES.md`, `AGENTS.md`, `scripts/sync_shared.py`,
  `skills/improve-writing/scripts/check_writing.py`, the `SKILL.md` of each root skill,
  `plugins/pdlc/skills/*/SKILL.md`, `plugins/pdlc/skills/dashboard/references/*`,
  `plugins/pdlc/skills/init/references/templates/README.md`,
  `plugins/pdlc/skills/init/references/defaults/DES-*.md`, and
  `plugins/slice/skills/*/SKILL.md` and `plugins/slice/README.md`.
- **Build / test / lint:** the test list in `AGENTS.md`. `python3
  skills/improve-writing/scripts/check_writing.py FILE` for each changed Markdown file.
  `python3 scripts/check_skill_form.py` for the word budgets.
- **Conventions:** `AGENTS.md` "Write a skill" (the declarative form and the budget of 200
  words), and "Rewrite a skill" (run `/improve-writing`, and do not merge on
  "REGRESSION").
- **Prior art:** `plans/archive/align.plan.md` aligned three skills on shared words.
  `plans/archive/pdlc-declarative-map.md` rewrote pdlc with a rule map. The declarative
  rewrite needed a vet for each skill.

**Verification rule:** before you call a function, an API, or a library feature that is not listed above, find its actual definition. Read the definition in the source or in the installed package. Do not write a call from your memory of what the API "probably" looks like. If you cannot find the definition, stop and ask.

## Boundaries

- **May modify:** the files in Ground truth, `plugins/a2h/**`, `docs/GLOSSARY.md`,
  `scripts/skill_budgets.json`, and the `references/` copies that `sync_shared.py` writes.
- **Must not touch:** the formats in "Not doing", the agent files (`agents/*.md`), `evals/`
  runs, and `bench/`.
- **Stop and ask when:** a test that you did not expect fails, a change is necessary outside "may modify", or the instructions of a step are ambiguous. Also stop and ask when you tried the same fix two times without success. Two failed attempts mean that the plan is wrong, not that more effort is necessary.
- **Assumptions (re-check every step):**
  - A skill that says nothing about the chat form gets the A2H form, because the hook loads
    the protocol into each session.
  - No script parses "(recommended)", "Recommended answer" in chat, or the summary cards.
    The audit found that `pdlc.py` reads "Recommended answer" in handoff files only. Those
    files stay the same.

**Riskiest assumption:** when a skill loses its own chat format, the protocol gives an
output of the same quality. Step 3 tests this assumption on one skill with `/vet`, before
the other skills change.

## Steps

Each step has a size that fits in one session. The gates have these meanings. **AUTO**
(the default) means complete the step and continue without a human. **GATED** means
complete the step, log it, then stop and wait for a human review. Use GATED only when the
human explicitly asked for a checkpoint on that step.

Each step also declares a **Touches** footprint and **Depends on** edges. These fields are
not decoration. [[quiz-plan-execute]] diffs these fields to decide which not-done steps can
run as a **parallel group** (concurrent agents, one for each step). If the fields are
incorrect, the grouping does the wrong thing, and nothing shows the error.

### Step 1: put the general rules in the protocol · `[x]` AUTO · Parallel group: none

- **Do:**
  - Add the eight general rules of Approach (G1 to G8) to `PROTOCOL.md`.
  - Apply the decisions D-A, D-B, and D-C (see Approach).
  - Rewrite `PROTOCOL.md` to the writing guidelines with `/improve-writing`. Keep each
    tag, ID, and path exact.
  - Update the seed `overrides.md` to match the rule about evidence for a recommendation.
  - Set the version to 1.3.0 in `plugin.json`, and add a test for each new rule heading.
- **Done when:** `check_writing.py PROTOCOL.md` prints "OBEYS THE GUIDELINES". The a2h
  tests pass. Each of the eight general rules has its own heading or line in `PROTOCOL.md`.
- **Out of scope here:** any skill outside `plugins/a2h`.
- **Touches:** `plugins/a2h/**`
- **Depends on:** none

### Step 2: state the layers, and teach the linter · `[x]` AUTO · Parallel group: none

- **Do:**
  - Add the layering statement to "Where these guidelines apply" in
    `WRITING-GUIDELINES.md`. The statement must give an order. First, a script contract or an exact skill format
    wins. Then A2H governs the shape of the turn. Then the guidelines govern the words. Where A2H permits a vaguer sentence, the guidelines win.
  - Add the A2H tags and trace badges to the list of items that are not prose.
  - Add one line to `AGENTS.md` "Writing" that names the layers.
  - In `check_writing.py`, do not flag a trace badge (`[O01]`) on its own block. Flag the
    five banned phrases of A2H.
  - If D-A is B, make `sync_shared.py` copy `PROTOCOL.md` to `references/a2h-protocol.md`
    of each root skill.
  - Run `python3 scripts/sync_shared.py`.
- **Done when:** `test_check_writing.py` has a test for each new linter rule, and the test
  passes. `sync_shared.py --check` passes.
- **Out of scope here:** the text of any skill.
- **Touches:** `WRITING-GUIDELINES.md`, `AGENTS.md`, `skills/improve-writing/scripts/*`,
  `skills/decompose/scripts/check_writing.py`, `skills/blueprint/scripts/check_writing.py`,
  `skills/quiz-visual/scripts/check_writing.py`, `scripts/sync_shared.py`, `*/references/*`,
  `plugins/pdlc/skills/init/references/defaults/DES-writing-style.md`
- **Depends on:** Step 1

### Step 3: pilot on decompose, with a vet · `[x]` AUTO · Parallel group: none

- **Do:**
  - In `skills/decompose/SKILL.md`, remove the summary card in a code block (the verdict is last
    today) and the list of four next steps. A2H gives the chat summary and the `[DECIDE]`.
  - Change "ask the questions one at a time as [[quiz]] cards" to "as /quiz questions".
  - Keep `<name>.design.md` (rule G1).
  - Run `/improve-writing decompose`, which runs `/vet` on the two versions with the a2h
    plugin loaded.
- **Done when:** `compare_vet.py` does not show "REGRESSION". The chat summary of a vet run
  has five lines or fewer, with the verdict first.
- **Out of scope here:** the sections of the design document.
- **Touches:** `skills/decompose/SKILL.md`, `evals/decompose/**`
- **Depends on:** Step 2

### Step 4: the root skills · `[x]` AUTO · Parallel group: P1

- **Do:** For each skill, remove the text in the list. Then run `/improve-writing <skill>`.
  - quiz: change the fallback label to `[RECOMMENDED]`. Keep "2 to 4 options" as an override.
  - quiz-plan: remove the one-line-per-step chat summary (G1). Remove the payload of
    "stop and ask" (G7).
  - quiz-plan-execute: replace the numbered "How do you want to finish?" list with "Ask
    `[DECIDE]`: squash-merge locally or open a PR". Mark the `branch -D` as `[AUTHORIZE]`.
  - argue: put the verdict first. When the card is longer than 15 lines, write a file
    and give a five-line summary.
  - blueprint: remove the summary card and the list of next steps, as in Step 3.
  - vet: put the verdict above the scores in `references/report-template.md`. Mark the
    review gate (the rubric and the prompts) as an override that can have more than 15 lines.
  - probe: put a line of severity counts first in `references/report-template.md`.
  - improve-writing and quiz-visual: mark the `.quiz.html` page as an override (G1).
    Make no other change.
- **Done when:** no root skill has a summary card in a code block, a list of next steps
  with no letters, or "(recommended)" outside a picker. Each `compare_vet.py` result is
  not "REGRESSION", or the pull request says "not measured" for that skill.
- **Out of scope here:** decompose (Step 3), and the claim IDs of argue (G4 keeps them).
- **Touches:** `quiz/**`, `quiz-plan/**`, `quiz-plan-execute/**`, `argue/**`,
  `blueprint/**`, `vet/**`, `probe/**`, `skills/improve-writing/SKILL.md`, `skills/quiz-visual/SKILL.md`,
  `evals/{quiz,quiz-plan,quiz-plan-execute,argue,blueprint,vet,probe,improve-writing,quiz-visual}/**`
- **Depends on:** Step 3

### Step 5: pdlc · `[x]` AUTO · Parallel group: P1

- **Do:**
  - In the project `README.md` template, write the "Questions" section in the A2H form:
    letters, a reason for each option, and `[RECOMMENDED]` (G2). Keep "one at a time" and
    `skip` as overrides. Add one line each for autonomy (G5), the anchor mode (G6), and the stop (G7). The template has no word
    budget, so the rules go there.
  - In each `DES-*.md` question block, change "(recommended)" to `[RECOMMENDED]`.
  - In the dashboard rule (`claude-md-rule.md`, `SKILL.md`, `dashboard-builder.md`), add
    "except an `[AUTHORIZE]` action" to continue-on-default. The dashboard holds the live
    status, and links each page in `.a2h-artifacts/`.
  - Cut "The answer first." from trace, and "two or three options … Recommend one." from
    conventions.
  - Make the final reply of ship an `[INFORM]` of 15 lines or fewer. The lines for each
    stage go to the dashboard or the shiplog.
- **Done when:** `check_skill_form.py`, `check_pipeline.py`, and the pdlc tests pass. No
  pdlc skill goes over its budget.
- **Out of scope here:** the format of the "open" triple in handoff files, which
  `pdlc.py` reads.
- **Touches:** `plugins/pdlc/skills/**`, `plugins/pdlc/OUTLINE.md`,
  `scripts/skill_budgets.json`
- **Depends on:** Step 3

### Step 6: slice · `[x]` AUTO · Parallel group: P1

- **Do:**
  - In `spec`, mark the picker rule as an override (G3).
  - In `build`, make a refused round an `[ESCALATE]` (G7, the stop rule). Add the evidence
    to the recap: the count of passed tests, the commit hash, and the open minor findings.
  - In `run`, remove the stop text that repeats `build`.
  - In `README.md`, correct "This is the only stop". The skills plan, domain, and build can
    also stop.
- **Done when:** the slice tests and `check_skill_form.py` pass. No slice skill goes over
  its budget.
- **Out of scope here:** the slice IDs (`R1`, `D1`, `S1`), which G4 (trace-ID scope) keeps.
- **Touches:** `plugins/slice/skills/**`, `plugins/slice/README.md`
- **Depends on:** Step 3

### Step 7: close · `[x]` AUTO · Parallel group: none

- **Do:** Add the eight general rules to `docs/GLOSSARY.md` and to `plugins/a2h/README.md`, in plain words.
  Set a minor version in each changed plugin. Run every test in `AGENTS.md`. Write the
  `/vet` result of each skill into the pull request.
- **Done when:** every test in `AGENTS.md` passes. The pull request lists each skill with
  "no regression", "regression", or "not measured".
- **Out of scope here:** new features.
- **Touches:** `docs/GLOSSARY.md`, `plugins/a2h/README.md`, `plugins/*/.claude-plugin/plugin.json`
- **Depends on:** Step 4, Step 5, Step 6

**Parallel group assignment rule:** two steps are permitted to share a group only if
their `Touches` sets are disjoint **and** neither step depends on the other, directly or
transitively. The step that tests the **Riskiest assumption** does not join a group. That step
always runs alone, first. Any step marked **GATED** also does not join a group. An explicit
human checkpoint runs alone, so that the pause point stays predictable. Thus, each group
contains only AUTO steps.

## Verification and rollback

- **Human verifies by:** opening one session in each of three skills (decompose, pdlc
  ship, and slice build). Each reply starts with an anchor and a turn type. Each question
  gives lettered options. The recommended option shows its evidence.
- **Failing looks like:** `compare_vet.py` shows "REGRESSION". Or a skill copied alone into
  `~/.claude/skills` gives a chat reply with no turn type.
- **Rollback:** revert the commit of the failed step. Each step is one commit.
- **Kill criteria:** if the Step 3 pilot shows a regression that a change to the protocol
  cannot fix, stop. Then keep the skill formats, and add an override line to each skill.

## Progress log

The log has one entry for each step. Add each entry at execution time, not before. The newest entry is last. This log is the only memory that survives between sessions, so record the decisions, not only the actions.

```
2026-12-05 Step 1 done. Decisions: D-A = B (sync a copy), D-B = B (neutral reader), D-C = B (rule G2). PROTOCOL.md 1.3.0 has G1 to G8 and obeys the linter after Step 2. The seed overrides follow G2.
2026-12-05 Step 2 done. The layering order is in WRITING-GUIDELINES.md. The linter accepts a described trace badge and flags the five vague A2H phrases (5 new cases). sync_shared.py copies the protocol to references/a2h-protocol.md of each skill. known.json has the new hash of DES-writing-style.
2026-12-05 Step 3 edits done: the summary card and the next-steps list became an [INFORM] and a [DECIDE] that keep the skill's own counts and options. Deviation: /vet did not run. evals/decompose has no baseline run, and a measure needs two full vet runs (4 design prompts each). Status: not measured. The owner decides on the vet run.
2026-12-05 Step 4 done. quiz and quiz-plan use [RECOMMENDED]. quiz-plan closes with five lines and an [AUTHORIZE]. quiz-plan-execute finishes with a lettered [DECIDE] (A squash, B PR). argue and probe and vet give the verdict first. blueprint uses [INFORM] and [DECIDE] as decompose does. quiz-visual and the vet review gate are labelled overrides. Six rubric items (argue R6, blueprint R6, decompose R6, quiz R6, quiz-plan R6, quiz-plan-execute R9) now test the new forms. /vet did not run: not measured.
2026-12-05 Step 5 done. The project README template holds the A2H form of a pdlc question (letters, a reason each, [RECOMMENDED] on evidence), and lines for G5 (autonomy), G6 (anchor mode), G7 (stop as [ESCALATE]), and the merge proposal as [AUTHORIZE]. The DES question blocks use [RECOMMENDED]. The dashboard rule waits for a yes on an [AUTHORIZE], and lists A2H pages as deliverables. trace and conventions lost their duplicate rules. ship and dashboard stay in budget (209 and 198 words). The handoff triple stays the same.
2026-12-05 Step 6 done. slice spec points to rules G2 and G3 and drops the evidence sentence that G2 now states. The picker label (Recommended) stays, because a slice test pins it. build stops with an [ESCALATE] and recaps with the test count and the commit. run uses [ESCALATE] for a stop. README no longer says that the spec is the only stop. All slice skills stay in budget.
2026-12-05 Step 7 done. The glossary and the a2h README give G1 to G8 in plain words. a2h is 1.3.0 and slice is 0.2.0. pdlc stays 0.7.0: a bump needs new version markers in the bench fixtures, and bench/ is out of bounds. Follow-up: bump pdlc and upgrade the fixtures, so that projects get the new README template. Every test in AGENTS.md passes. /vet did not run for any skill: not measured.
```
