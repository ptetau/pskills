# risk-review

`/risk-review` prepares a pull request for a human reviewer. The reviewer reads one page and
knows where to look first.

## What the page shows

- **One ranked list.** Each architecture change, behaviour change, non-pure refactoring, and
  convention change is one item. The items are in order from the high risk tier to the low
  risk tier.
- **Plain words.** Each item says what the changed part does before it says what changed. The
  reader needs no knowledge of the code.
- **A reason for each tier.** One sentence gives the damage that a mistake does and the
  evidence against a mistake. The factors that set the tier are listed.
- **Examples.** A behaviour change is a table: the input, the result before, the result after.
- **Diagrams.** An architecture change or a refactoring has a "before" and an "after" diagram.
- **The strategy of a refactoring.** The item names the tests that pin the old behaviour, and
  their result before and after the change. The item also gives the coverage of the changed
  lines before the change.
- **Concerns, not a verdict.** A concern names a specific problem that a cited line shows.
- **A ledger.** Each group of low-risk files gets one line that says why the group is low risk.

## How the review stays correct

The model writes one file, `review.json`. Scripts do each step that must be exact.

| Script | Does this |
|---|---|
| `scripts/risk_floor.py` | Reads the diff and gives each file a minimum tier, for example high for a migration or a deleted test. The review cannot go below the minimum. |
| `scripts/evidence.py` | Runs the tests at the base and at the head, and measures the coverage of the changed lines at the base. Without a test command, each value is "not measured". |
| `scripts/check_review.py` | Rejects a review that omits a changed file, cites a line outside the diff, goes below a floor, or gives a "measured" value that the evidence file does not have. |
| `scripts/render.py` | Makes the HTML page and the pull request comment from the same `review.json`. |

## Use it in a session

```
/risk-review 123
/risk-review my-branch
```

The skill writes the page and tells you the gate state. Ask the skill to post the comment.

## Use it on each pull request

[references/install.md](references/install.md) installs a GitHub Actions workflow. The
workflow reviews each pull request that is ready for review, and each new push. It updates
one comment, and sets the status `human-merge`. A high-risk change blocks GitHub auto-merge
and each agent that merges. You release the gate with an approval or with the comment
`/human-merge`.

## Tests

```
python3 scripts/test_risk_review.py
```
