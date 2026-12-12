# Install risk-review in a repository

The workflow reviews each pull request that is not a draft, posts the review as one comment,
and sets the commit status `human-merge`. A pull request with a high-risk change cannot merge
until a person releases it.

## Install

1. Copy `workflow.yml` to `.github/workflows/risk-review.yml` on the default branch.
2. Add one secret to the repository (Settings, Secrets and variables, Actions):
   `ANTHROPIC_API_KEY`, or `CLAUDE_CODE_OAUTH_TOKEN` from `claude setup-token`.
3. Make the status necessary for a merge. In Settings, Branches (or Rules), protect the
   default branch, select "Require status checks to pass", and add the check `human-merge`. GitHub lists the check
   after the workflow ran one time.
4. Optional: select "Allow auto-merge" in Settings, General.

Until step 3, the workflow only reports. After step 3, the gate holds GitHub auto-merge and
each agent that merges through the API.

## Options

| Setting | Where | Effect |
|---|---|---|
| `RISK_REVIEW_TEST_CMD` | Actions variable | The command that runs the tests, for example `pip install -e . && pytest -q`. Without it, test facts are "not measured". |
| `RISK_REVIEW_COVERAGE_CMD` | Actions variable | A command that writes `coverage.json` in the format of coverage.py, for example `coverage run -m pytest -q && coverage json`. |
| `.risk-review.json` | Repository root | More paths for the risk floor: `{"high": ["billing/**"], "medium": ["docs/api/**"]}`. The workflow reads the file from the base branch. |
| `SKILL_REF` | `env` of the workflow | The branch, tag, or commit of `ptetau/pskills` that gives the scripts. Pin a commit for a fixed version. |

## The gate

| State of `human-merge` | Meaning |
|---|---|
| Pending or absent | The review of the newest commit did not finish. Nothing merges. |
| Success | No high-risk change, or a person released the gate. |
| Failure | A high-risk change, or the review failed. The pull request has the label `human-merge-required`. |

To release a blocked gate, approve the pull request, or comment `/human-merge`. The person must
be the owner, a member, or a collaborator. A new push closes the gate again until its review
is done.

Agents must not post `/human-merge` and must not approve. Put that rule in the instructions
of each agent that works in the repository.

## Limits

- GitHub cannot tell a person from an agent that uses the token of that person. The rule for
  agents above is what keeps the release with a person.
- A pull request from a branch of the same repository can add a workflow that sets the status
  itself. The risk floor makes each change under `.github/` high risk, so the review shows it.
  To close the gap, protect `.github/` with a ruleset or with CODEOWNERS.
- The `evidence` job runs the tests of the pull request, with no secret and a read-only token.
  A test can still write a false `evidence.json`. The risk floor and the gate do not use that
  file.
- The first run happens after the workflow is on the default branch. The pull request that
  adds the workflow gets no review.
