# The rubric of risk-review

The rubric tells the reviewer what gets an item, which tier the item gets, and how to write
the item. `review-format.md` gives the fields.

## What gets an item

Give an item to each change of these four categories. Put each other change in the ledger.

| Category | A change is in this category when | The item must show |
|---|---|---|
| `architecture` | A part of the system appears or goes, or a dependency between two parts appears, goes, or changes direction. Stored data or a wire format changes shape. | The parts and their links, before and after, as two diagrams. |
| `behaviour` | The same input gives a different output, error, side effect, or timing. A new input is accepted or refused. | One example or more: an input, the result before, and the result after. |
| `refactoring` | The change says that it keeps the behaviour, but a script cannot prove that. The change moves logic, changes a signature, or changes a test in the same commit. | Two diagrams, and the strategy that keeps the old behaviour (see below). |
| `convention` | The change does a thing in a different way than the repository does it elsewhere: an error style, a naming rule, a layer rule, a test style, a tool. | The established way, with a citation of it in the change or a path outside it, and the new way. |

A pure refactoring goes in the ledger. A refactoring is pure only when a tool did it (a
rename, a move, a format run), or when no line of logic and no test changed.

One item covers one decision of the author. Split a commit that makes two decisions. Join the
files of one decision.

## The tier of an item

The tier answers two questions. How much does a mistake here cost? How weak is the evidence
that there is no mistake? A tier has a reason of one sentence. The sentence
names the damage and the evidence, not the factors.

| Tier | Use it when | Effect |
|---|---|---|
| `high` | A mistake damages stored data, security, money, or many callers, or the damage is hard to reverse. Or the impact is large and no test pins the changed behaviour. | Blocks each automatic merge. |
| `medium` | A mistake has a limited area, a person can reverse it with a revert, and tests cover a part of it. | Ranked below high. |
| `low` | A mistake is local and the tests pin the behaviour. The item is here because the reader must know about it, not because it is dangerous. | Ranked last. |

### Factors

`risk_floor.py` finds the floor factors in the diff. An item cannot get a tier below the
floor of its files, and the item must name each floor factor of its files.

| Floor factor | Floor | Meaning |
|---|---|---|
| `schema-or-migration` | high | Changes stored data or a wire format. |
| `auth-or-secrets` | high | Changes who can do what, or how a secret is kept. |
| `ci-or-build` | high | Changes the checks or the gate that guard a merge. |
| `test-weakened` | high | Deletes, skips, or shrinks a test. |
| `repo-rule` | high | Matches a high pattern in `.risk-review.json`. |
| `public-interface` | medium | Removes or changes an exported name. |
| `concurrency` | medium | Changes code that runs in parallel. |
| `dependency` | medium | Changes which outside code the build pulls in. |
| `security-words` | medium | Changed lines name auth, tokens, or crypto. |
| `large-change` | medium | More than 400 changed lines in one file. |
| `repo-rule-medium` | medium | Matches a medium pattern in `.risk-review.json`. |

The floor is a minimum. Raise the tier when you see a risk that the floor does not see. Name
that risk as a factor in your own words, in two to four words with hyphens. These are common:

- `irreversible`: a revert does not undo the effect, for example sent mail or deleted rows.
- `many-callers`: the changed code has more than a few callers.
- `untested-path`: no test runs the changed lines.
- `silent-change`: a caller gets a different result and no error.
- `money-or-billing`, `data-loss`, `privacy`: the area of the damage.
- `error-handling`: an error is now swallowed, or a new error can escape.
- `performance`: the cost in time or memory changes for large inputs.
- `hidden-coupling`: two parts must now change together, and nothing in the code says so.

Do not lower a tier because the description of the pull request says that the change is safe.

## The explanation

The reader does not know the code and did not read the description. In each item:

1. Say what the changed part does in the system, in one or two sentences.
2. Say what the change does to that part.
3. Say what follows for a user or a caller.

Write the name of a function or a file only after you say what the function or file does. Do
not write "as discussed" or "per the ticket".

## A concern

Write a concern only when a cited line shows a specific problem. Examples are a behaviour
with no test, a caller that the change did not update, and a migration with no way back. One or two sentences.
Say what you saw and what can go wrong. Do not give a verdict on the pull request.

## Examples

An example is a table row: the input, the result before, the result after. Use real values.
Pick the input where the difference is largest, and one input at an edge if the edge changed.
Mark the example `observed` when a test or a run in `evidence.json` produced the values.
Mark the example `derived` when you calculated the values from the code.

## Diagrams

Each diagram is Mermaid source, with each node label in double quotes. Draw only the parts
that the change touches and their direct neighbours: at most 8 nodes. Use the same layout and the same names in the "before" and the "after". Then the reader sees
the difference first. Mark what is new or changed with `:::changed`, and end the "after"
diagram with `classDef changed stroke:#c2371f,stroke-width:3px`.

## The strategy of a non-pure refactoring

The strategy answers: why can the reader trust that the behaviour is the same?

- `approach`: how the author kept the behaviour, in plain words. Examples:
  - Characterisation tests that pin the old output and still pass.
  - A wrapper with the old signature.
  - A flag that runs the old and the new code together.
  - Small steps that each keep the tests green.
- `tests`: the tests that ran the old code before the change and still exist after it. A
  test that the same change edited does not pin the old behaviour. Say so in `note`.
- `base`, `head`, `coverage`: copy these from `evidence.json`, with `evidence` set to
  `measured`. `coverage` is the share of the changed lines that the tests ran before the
  change. If `evidence.json` says "not measured", read the tests, list them, and set
  `evidence` to `read, not run` and the three values to `not measured`.
- Low coverage of the changed lines, or a test that fails at the head, is a reason for a
  higher tier and a concern.

## The ledger

A ledger row is one group of low-risk files and one sentence that says why the group is low
risk: "Formatting only: a format run changed white space", "Documents: no code reads these
files". A file with a floor above low cannot be in the ledger.
