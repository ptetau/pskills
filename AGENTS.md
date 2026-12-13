# Agent instructions for pskills

## Writing

Write all text to `WRITING-GUIDELINES.md`. This includes these types of text:

- Your replies to the user.
- Each file that you write, for example a spec, a plan, a report, or a web page.
- The text of a skill, an agent definition, or a prompt for a different agent.
- Commit messages and pull request text.

The A2H protocol (`plugins/a2h/PROTOCOL.md`) sets the shape of each reply. The guidelines
set the words. `WRITING-GUIDELINES.md` gives the order when the two apply.

The three most important rules for a conversation are these:

- Write short sentences in the active voice. Give the answer first.
- Make each reply clear alone. A pronoun refers only to a noun in the same paragraph.
- Give each ID a short description in the same sentence, for example "B2 (cache the
  results)".

## Change the writing guidelines

1. Edit only `WRITING-GUIDELINES.md` at the root of the repository. Do not edit a copy.
2. Run `python3 scripts/sync_shared.py` to update each copy.
3. Before you commit, run `python3 scripts/sync_shared.py --check`.

The same script keeps the shared copies of `check_writing.py` and `c4.md` the same as
their master files.

## Write a skill, an agent, a plugin, or a prompt

State the goal and the limits. Trust the model to plan the steps. Use these sections, in
this order:

- `## Goal`: the end state, in 2 to 4 sentences.
- `## Inputs`: what the text reads, and how it selects an item.
- `## Outputs`: each file, status, and commit that the text makes.
- `## Constraints`: at most 8 rules. Each rule is one that the model cannot infer.
- `## Stages`: only for internal stages. Each `###` stage has the labels Goal, Inputs,
  Outputs, Done when, and (if needed) Constraints, in this order, in at most 6 lines.
- `## Done when`: the end conditions that a reader can check.

Do not put these in the text:

- A step-by-step procedure.
- A rule that a shared reference already states. Name the reference section instead.
- An example that the reference already has.
- A reason, unless it stops a known failure (one sentence at most).
- A list of the cases that a rubric item tests. State the outcome in Goal or Done when.
- The text of a prompt for an agent. The agent file owns it.
- A rule that repeats an Outputs or Done-when item.

The pdlc agents (`plugins/pdlc/agents/`, and the dashboard builder) and the pdlc
rulebook (`templates/README.md` of pdlc init) have one exception. They follow Anthropic's
prompting guidelines:

- Give a short reason for each hard rule.
- Write a rule as what to do, where a positive form exists.
- Put each example in `<example>` tags, and each fixed output format in a named tag.

Keep each hard contract exact. A hard contract is a file name, a commit subject, a header
field, or a format that a script reads. Write each commit subject in double quotes.

A skill body targets 200 words and holds only critical rules. A critical rule is a
contract that a script or another skill reads, or a rule that a model gets wrong without
being told. A body above 200 words must earn each extra rule: a vet shows the failure,
and the rule fixes it. Record the rule under "earned" in `scripts/skill_budgets.json`,
with its words and its evidence. Only the user can raise the 200 target.

`scripts/check_skill_form.py` checks the form and the budget (200 plus the earned
words). It checks each skill in the `enforced` list of `scripts/skill_budgets.json`.
Each rewrite adds its skill to the `enforced` list. The check does not run on the other
skills yet.

## Rewrite a skill

1. Run `/improve-writing <skill>`. To rewrite a skill in the declarative form, run
   `/improve-writing <skill> --declarative`.
2. Do not merge a rewrite if `compare_vet.py` shows "REGRESSION".
3. If `/vet` did not run, write "not measured" in the pull request. Do not write "no
   regression".

## Tests

Run these tests before you commit:

```
python3 skills/improve-writing/scripts/test_check_writing.py
python3 skills/improve-writing/scripts/test_compare_vet.py
python3 scripts/test_check_skill_form.py
python3 scripts/check_skill_form.py
python3 scripts/test_update_global.py
python3 scripts/test_check_pipeline.py
python3 scripts/check_pipeline.py
python3 skills/vet/scripts/test_fingerprint.py
python3 skills/vet/scripts/test_suite_check.py
python3 skills/vet/scripts/test_snapshot.py
python3 scripts/sync_shared.py --check
python3 skills/quiz-visual/scripts/test_quiz_visual.py
python3 skills/soft-ui/scripts/test_softui.py
python3 skills/codescore/scripts/test_codescore.py
python3 skills/code-triage/scripts/test_triage.py
python3 skills/risk-review/scripts/test_risk_review.py
python3 bench/test_bench.py
python3 scripts/pdlc_known_files.py --check
(cd plugins/pdlc && python3 -m unittest discover -s tests)
(cd plugins/slice && python3 -m unittest discover -s tests)
(cd plugins/a2h && python3 -m unittest discover -s tests)
python3 shared/workflow/test_workflow.py
python3 shared/workflow/workflow.py render plugins/pdlc/skills/init/references/bin/workflow.json \
  --out plugins/pdlc/WORKFLOW.md --check
python3 shared/workflow/workflow.py render plugins/slice/workflow.json \
  --out plugins/slice/WORKFLOW.md --check
python3 skills/blueprint/scripts/check_blueprint.py skills/blueprint/references/notifications.blueprint.md \
  --design skills/decompose/references/notifications.design.md
```
