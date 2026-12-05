# Rule map: the skills follow the workflow engine

This map lists each skill line that named a next stage or repeated a policy, and the new
place of its rule. Step 7 of `plans/archive/workflow-schema.plan.md` (make the skills follow the
engine) made these moves. The old text is in commit 6ef4027.

Words used here:

- pdlc workflow: `plugins/pdlc/skills/init/references/bin/workflow.json`. Init copies it
  to `pdlc/bin/workflow.json`.
- slice workflow: `plugins/slice/workflow.json`.
- README "X": the section "X" of `plugins/pdlc/skills/init/references/templates/README.md`.
- `next` and `sends_back`: the keys of a stage in a workflow file.

## The shared rule

| Old rule | New place |
|---|---|
| Each skill names its next stage in its reply | README "Stages and handoffs": the reply names what `pdlc.py next` prints. The slice README "The workflow": the reply names what `slice.py next` prints |
| Each skill gives the default next stage to `pdlc.py handoff` | The `next` of the stage in the pdlc workflow. `pdlc.py handoff ID STAGE` writes it when the skill gives no next stage |
| `NEXT` in `bin/check_handoff.py` lists the permitted pairs | The `next` and `sends_back` of each stage in the pdlc workflow. `check_handoff.py` builds `NEXT` from them, with `user` last |
| A skill reads its policy from its own text | `pdlc.py next --json` and `slice.py next --json` give the stage, the ID, and the effective policy of the stage |

## pdlc skills

| Skill | Old line | New line |
|---|---|---|
| acceptance | `pdlc.py handoff IN-xxxx acceptance tests`, or `acceptance build` after a send-back | `pdlc.py handoff IN-xxxx acceptance`, or `acceptance build` after a send-back |
| acceptance | The final reply names `/pdlc:tests` as next, or `/pdlc:build` after a send-back | The final reply names what `pdlc.py next` prints |
| build | The handoff `build → verify` | `pdlc.py handoff CH-xxxx build` |
| build | The reply names `/pdlc:verify` | Reply: what `pdlc.py next` prints |
| change | Handoff `change → acceptance`, from `pdlc.py handoff IN-xxxx change acceptance` | The handoff, from `pdlc.py handoff IN-xxxx change` |
| change | The reply: `/pdlc:acceptance` next | The reply names what `pdlc.py next` prints |
| intake | Handoff `intake → ready`, from `pdlc.py handoff IN-xxxx intake ready` | `pdlc.py handoff IN-xxxx intake` |
| intake | Reply: what intake wrote. Next: `/pdlc:ready` | Reply: what intake wrote, and what `pdlc.py next` prints |
| ready | `pdlc.py handoff IN-xxxx ready change` (or `ready user`) | `pdlc.py handoff IN-xxxx ready` (or `ready user`) |
| ready | The reply: what changed, and `/pdlc:change` next | The reply: what changed, and what `pdlc.py next` prints |
| tests | Handoff: `pdlc.py handoff CH-xxxx tests build`. Next: `/pdlc:build` | Handoff: `pdlc.py handoff CH-xxxx tests` |
| tests | The first change needs the handoff `acceptance → tests` | The first change starts only when `pdlc.py next` names tests for it |
| verify | Passed: handoff `verify → show` | Passed: `pdlc.py handoff CH-xxxx verify` |
| show | The first `in review` change with handoff `verify → show` | The change that `pdlc.py next` names for show |
| show | `pdlc.py handoff CH-xxxx show user` | `pdlc.py handoff CH-xxxx show`. The `next` of show is `user` |

Each send-back stays in its skill, for example `build tests` and `verify → acceptance`.
The skill chooses a send-back, and the `sends_back` of the stage permits it.

## slice skills

| Skill | Old line | New line |
|---|---|---|
| spec | The reply names `/slice:plan` | Reply: what `slice.py next` prints |
| plan | The reply lists the slices, and names `/slice:domain` | Reply: the slices, and what `slice.py next` prints |
| domain | The reply names `/slice:build` | Reply: what `slice.py next` prints |
| build | `slice.py round <Sn> test` (max 5), then `slice:reviewer` (max 3) | No limit in the text. The slice workflow holds `test_rounds` and `review_rounds`, and `slice.py round` refuses a round over the limit |

## Tests

- `plugins/pdlc/tests/test_workflow_skills.py` fails when a pdlc skill names a next stage
  in its reply, or gives the default `next` of its stage to a handoff.
- `plugins/slice/tests/test_contracts.py` takes the forms of `slice.py next` from the
  stage IDs of the slice workflow. The docstring of `next_step` no longer copies the routes.
