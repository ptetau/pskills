# slice: script, hook, and test names

This page holds the details of `bin/slice.py`, the guard hook, and the test names. For the overview, read `README.md`.

## Script and hook

- `bin/slice.py`: `status`, `next`, `set`, `round`, `resume`, `test`, `scan`, and `commit`. Run it with
  `python3 ${CLAUDE_PLUGIN_ROOT}/bin/slice.py`. It gives 5 test rounds and 3 review rounds
  for each slice. A slice commit has the subject "Slice Sn: <title>", a body from `--summary` or
  the slice's story and requirements, and the trailers `Spec: NNN-name` and `Slice: Sn`. It holds the records, the
  source folders, the unit tests folder, the source files, and the tests folder.
- `commit Sn` refuses when tests are missing or fail, or when a regression or security scan
  fails. It also refuses when a major finding is open in `review/Sn.md` or `review/Sn.tests.md`.
  `test Sn` lists the regressions.
- `test Sn` prints, for each failing test, the acceptance lines of the requirement that its name
  cites. An assertion failure withholds its message for 2 test rounds, so the implementer works
  from the spec. An error (an exception, an import error) prints at once. `test Sn --full` prints
  every message.
- `slice.py scan` runs the optional config line `- security scan: <command>` (for example
  `bandit -q -r src`, `semgrep --error --config auto src`, `npm audit --audit-level=high`; default
  `none`). It exits 1 when the command fails or runs over 300 seconds. The reviewer runs it and
  reports a failure as a major security finding.
- `hooks/guard.py`: blocks the implementer from reading, searching, or editing the acceptance
  `tests folder` (also through quotes, wildcards, and symlinks). It also blocks acceptance test
  runners, `test --full`, and `slice.py` except `test`. The implementer writes only in
  `source folders`, `unit tests folder`, and `source files`, and cannot read `review/Sn.tests.md`.
- `hooks/guard.py` blocks `slice:test-writer` from `source folders` (except read-only `boundary files`),
  `unit tests folder`, `source files`, and `review/Sn.md`. It limits its writes to `tests folder`.
  The check is by name and by path, so it is a guard, not a sandbox.

## The policies `review` and `roles`

A project sets a policy in `slice/workflow.json`, for example
`{"policy": {"review": "final", "roles": "hard-only"}}`. A policy that the workflow does not name
has its default.

| Policy | Value | Result |
|---|---|---|
| `review` | `each-slice` (default) | The reviewer judges each slice after its build. |
| `review` | `final` | A hard slice keeps its review. Each other slice has none. After the last slice, `slice.py next` prints `final-review`: the reviewer judges the full diff of the run once. Only after `slice.py commit final` does `next` print `done`. |
| `roles` | `always` (default) | The three agents build each slice. |
| `roles` | `hard-only` | The agents build a hard slice. The main session writes the code of each other slice, in place of the implementer. The test writer and the reviewer are agents with each value, so the tests stay blind to the code. |

- `slice.py next --json` gives `unit` for a slice and for the final review. `tier` is `hard` for
  a slice with the line `- Tier: hard`, and `standard` for each other slice. `review_now` is true
  when the reviewer judges the unit now. `session_writes` is true when the main session writes
  the code. `slice:test-writer` still writes the tests after the code, and does not see the code. `/slice:build` reads these values.
- With `review: final`, `final` is an ID like `Sn`. `round final review` counts the review
  rounds of the final review, with the limit of 3. A refused round prints `stop final: <reason>`
  on `next`, and `resume final` opens the review again. `test final` shows each test of the
  project. `gate final` checks the gates and commits nothing.
- The reviewer writes `review/final.md` and `review/final.tests.md`. The `unit` of the final
  review has `diff_base`: `git diff <diff_base>` is the full diff of the run.
- `commit final` makes the commit "Final review: NNN-name" with the trailer `Spec: NNN-name`. It
  refuses when a slice is not done, `review/final.md` is missing, a test fails, a major finding
  is open, or the security scan fails. A slice that commits after it opens the final review again.
- `slices.md` holds the state of the final review above its first slice, on the lines
  `- Final review:` and `- Final review rounds:`. The script writes them.
- The final review is `hard` when one slice of the spec is hard. Then the agents fix its
  findings. With `roles: hard-only` and no hard slice, the main session fixes the code findings, and
  `slice:test-writer` fixes the test findings.
- With `roles: hard-only`, `hooks/guard.py` refuses some file-tool writes of the main session
  while a slice is `building` or in `review`. For a hard slice, these are the writes to the tests
  folder, the source folders, the unit tests folder, and the source files. For each other slice,
  these are the writes to the tests folder only, so the tests stay blind to the code. At each other time, and with `roles: always`, the guard
  leaves the main session alone. The guard reads the policy from `slice/workflow.json`, and
  the slices from the spec folder with the highest number. It does not check a Bash command of
  the main session.
- The Workflow script `workflows/slice-build.js` runs only the default of each policy.

## Test names

Each test name holds its spec number, slice ID, and requirement ID: `test_NNN_Sn_Rn_<what>`,
for example `test_002_S1_R2_counts_words`. A name with no number belongs to the only spec of
a project. It belongs to no slice when there are two specs.
