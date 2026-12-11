# code-triage

`/code-triage` keeps a short backlog of GitHub issues for the worst code of a repository. You fix
the issues. Each run fills the free places in the backlog with the next worst functions.

## How it works

1. `triage.py candidates` scores the checkout with [codescore](../codescore/README.md). It reads
   the issues with the label `code-health`, and prints the free slots and the worst functions
   that have no issue yet. It leaves out test code, generated code, and functions under a
   cognitive score of 15.
2. The agent reads the code of each candidate. It files an issue only for code that a reader
   finds hard to follow, with the cause and one concrete fix. It rejects the other candidates,
   for example a long but flat `switch`.
3. `triage.py file` creates the issues, and adds each rejection to the issue "Code health triage
   log". Later runs skip each function in the log.

## Control the backlog

| You do this | The next run does this |
|---|---|
| Close an issue as completed | Fills the slot with the next worst function. If the function is still among the worst, it can come back, with a link to the old issue. |
| Close an issue as "not planned" | Never files that function again. |
| Delete a line from the triage log | Reads that function again. |
| Run with `--backlog 10` | Keeps 10 issues open. |

## Commands

```
python3 scripts/triage.py candidates --repo OWNER/NAME --root PATH/TO/CHECKOUT --backlog 5
python3 scripts/triage.py file --repo OWNER/NAME drafts.json --dry-run
python3 scripts/triage.py file --repo OWNER/NAME drafts.json
```

The drafts format is in [references/drafts.md](references/drafts.md). Log in to `gh` with an
account that can create issues and labels in the repository.

## Tests

```
python3 skills/code-triage/scripts/test_triage.py
```
