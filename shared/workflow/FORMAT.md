# The workflow format: pskills-workflow/1

A workflow file tells a harness what to do. It gives the order of the stages and the agent of each
stage. It also gives what each agent can see, which gates must pass, and where a person must
decide. The pdlc and slice harnesses use the same format and the same engine, `workflow.py`.
The harness collects facts, and the engine makes the decisions from the workflow file.

## Words used here

- **Harness**: pdlc or slice. A harness runs the stages, and collects the facts.
- **Entity**: a unit of work that has a status, for example a pdlc intent or a slice.
- **Fact**: a value that the harness reads from its records, for example `status` or
  `handoff.next`.
- **Primitive**: a named kind of gate, checkpoint, delivery mode, or risk match. Its code is in a
  harness, and the engine knows its name.
- **Layer**: one JSON object that merges onto the workflow, for example a preset or a project
  override.
- **Mutation**: a small change to the code, made by a mutation tool. A mutant that no test
  fails on "survives". The score is the percent of mutants that a test caught.

## The layers

The engine makes the effective workflow from these layers, in this order:

1. The default `workflow.json` of the harness.
2. Each part file beside the default, `workflow.<part>.json`, in name order.
3. Each preset that the project override names in `presets`, in the given order.
4. The layer of each policy value that has one (see "Policy layers").
5. The project override, for example `pdlc/workflow.json`.

The merge has four rules:

- An object merges key by key.
- A list of objects that each have an `id` merges by `id`. A new `id` goes at the end. A known `id`
  merges into the old item.
- An item with `"remove": true` removes the item with the same `id`.
- Any other value replaces the old value. Thus an empty list, for example `"checkpoints": []`,
  clears the list.

An override cannot remove or change a barrier of the default. The engine refuses such a workflow.
A barrier also protects its side doors:

- A role that a barrier names is protected. A later layer can narrow its `read` and `write` lists,
  but cannot widen them, change its `agent`, or remove the role.
- A path set that a barrier names, or that a protected role reads or writes, is protected. A
  later layer cannot change it.

Thus, a rule such as "the test writer never reads app code" holds, because the read list of the
test writer cannot grow.

## The keys

Each object can have a `note`: the reason for the object, because JSON has no comments. The
generated `WORKFLOW.md` shows each note.

| Key | Holds |
|---|---|
| `schema` | Always `pskills-workflow/1` |
| `harness` | The name of the harness |
| `entities` | Each entity, and its `statuses` |
| `paths` | Named path sets. Each set has `config` (a field of the config file of the project) or `globs` |
| `roles` | Each agent role: `agent`, and the path sets that it can `read` and `write` |
| `barriers` | Rules that no override can weaken: `role`, `deny` (`read` or `write`), and `paths` |
| `stages` | Each stage: `id`, `entity`, `skill`, `role`, `next` (a stage or `user`), and `sends_back` (the stages that it can send work back to) |
| `routes` | For each entity, an ordered list of rules. The first rule that matches gives the next step |
| `gates` | Each gate: `id`, `kind`, `at` (`commit` or `merge`), optional `when` and `args` |
| `reviews` | Each review remit: `id`, optional `when`, and optional `raises_risk` (its "Risk:" line can raise the tier) |
| `checkpoints` | Each human stop: `id`, `kind`, optional `stage` and `when` |
| `risk` | `tiers`, the `default` tier, `reviewer_can_raise`, and ordered `rules` with a `tier` and a `match` |
| `policy_types` | The type of each policy key: `enum` (with `values`), `bool`, `int`, or `delivery` (with optional `values`). An `enum` can have `layers` |
| `policy` | The value of each policy key |
| `outcomes` | Each group of outcome counts: its `unit` trailer, its `link` trailer, and an optional `within` trailer that scopes both, for example the spec of a slice |
| `presets` | Named layers that a project can apply |

A barrier with `deny: read` also stops a write, because a role that writes a file can read it.

## Policy layers

An `enum` policy type can have `layers`: one layer for each value that changes the workflow. The
engine finds the effective value of the policy, with the override. Then it merges the layer of
that value before the override, so the override still wins. A layer has the same keys as a
preset. A layer for a value that is not in `values` is refused.

An example is `test_order` in pdlc. The value `blind-after` moves the `tests` stage after the
`build` stage, and adds the `tests-blind` gate.

## Handoffs

A stage ends with a handoff that names the next stage. The handoff can name the `next` of the
stage, a stage in its `sends_back` list, or `user` (a stop). When a skill gives no next stage, the
harness writes the `next` of the stage. A stage with no `next` goes to the stage after it in the
list.

## Routes

A rule has an `id`, a `when`, and a `then`. All the facts in `when` must match.

A matcher in `when` is one of these:

- A scalar: the fact is equal to the scalar.
- A list: the fact is one of the items.
- `{"not": matcher}`: the fact does not match.

A fact that the harness does not give is `null`.

Two keys in `when` are conditions, not facts:

- `"any": [condition, ...]` holds when one of the conditions holds.
- `"unless": condition` holds when the condition does not hold. For example, `"unless":
  {"rules_listed": false, "dependency_files": false}` skips an item only when both facts are
  false. With no facts, the item applies.

`then` is one of these:

- A stage `id`: run that stage.
- `"skip"`: this entity has nothing to do now.
- `"stop"`: this entity waits for the user. The harness reports the reason.
- `{"fact": name}`: run the stage that the fact names, for example the next stage of a handoff.
- `{"each": entity}`: run the route of each child entity in order. The first child with a step
  gives the result.

An optional `target` names the entity that the stage acts on, for example the intent of a change.

## The primitives

The engine checks each name against these lists. `workflow.py` holds the same lists with one line
for each kind.

| Group | Kinds |
|---|---|
| Gates | `checks-pass`, `lock-unchanged`, `review-passed`, `interface-in-specs`, `acceptance-passed`, `requirements-verified`, `stack-ready`, `trailers-present`, `human-approval`, `tests-pass`, `no-regression`, `security-scan`, `no-open-major`, `round-limit`, `tests-blind`, `mutation-score`, `quality-not-worse` |
| Checkpoints | `ratify`, `answer`, `approve-merge` |
| Mutation formats | `mutmut`, `stryker-json` |
| Delivery modes | `stacked-branches`, `commit-on-branch`, `pr-per-slice`, `native-stack` |
| Risk matches | `paths`, `only_paths`, `dependency_files`, `diff_lines_over`, `tags` |

A `mutation-score` gate has three more keys. `config` names the config field that holds the
mutation command. `format` is a mutation format. `min_score` is the lowest score that passes,
from 0 to 100.

A `quality-not-worse` gate has one more key. `config` names the config field that holds the
quality command. The command gets `{base}`, the base of the change. It exits 1 when a new function, or a
function that got worse, is over a limit.

A `delivery` policy type can have `values`: the delivery modes that the harness runs. Each
value must be a delivery mode. Then the policy can select only a listed mode. With no `values`,
the policy can select any delivery mode. For example, pdlc lists `stacked-branches` and
`native-stack`.

A `trailers-present` gate has the key `trailers`. It maps each trailer name to the shape of its
value, for example `{"Assisted-by": "<agent>:<model>"}`. Each `<part>` in a shape is one part
of the value, and a part has no space and no colon.

`workflow.py` also reads the outcomes of each unit of work from the git log. Each group of the
`outcomes` key names a unit trailer and a link trailer. For each unit, the engine counts its
commits and the reverts of those commits. It also counts the later "Fix" commits that share a
`link` value with the unit. For example, the override
`{"outcomes": {"changes": {"link": "Ticket"}}}` counts the fixes of each change by ticket.

To add a kind, add it to `workflow.py` and to this table. Then add its code to the harness that
runs it. After that, a team turns the kind on or off with a layer.

## The commands

- `python3 workflow.py validate WORKFLOW_JSON [--override OVERRIDE_JSON]`: list each problem of
  the effective workflow, and exit 1 when the workflow is not valid.
