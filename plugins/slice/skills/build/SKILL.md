---
name: build
description: >
  Builds one slice, then runs the test-writer against the boundary and spec, then runs the reviewer on both code and tests. Use when the user says "/slice:build", or when the domain is mapped.
model: claude-sonnet-5-5
effort: medium
---

# slice build

## Goal

One slice is built, passes its acceptance tests, has no open major finding, and is one commit.

## Inputs

- `Sn` from `slice.py next` (`build Sn`) and `slices.md`, or the user. Build that slice only.
- `unit` from `slice.py next --json`. For `final-review`, `Sn` is `final`.

## Outputs

- Code and unit tests from `slice:implementer` in source folders, `source files`, and `unit tests folder`. Read by `slice.py` and `slice:reviewer`.
- Acceptance tests from `slice:test-writer` in the tests folder, and reviews from `slice:reviewer`. Read by `slice.py` and agents.
- `slice.py commit <Sn> [--summary TEXT]`: subject "Slice Sn: <title>", clear summary, trailers `Spec: NNN-name` and `Slice: Sn`.
- A line that says what starts, and an `[INFORM]` recap with the test count and the commit.

## Constraints

- `slice.py` is `python3 ${CLAUDE_PLUGIN_ROOT}/bin/slice.py`. Run `slice.py set <Sn> building`, then `slice:implementer`.
- Run `slice:test-writer` (tests `test_NNN_Sn_Rn_<what>`), then `slice.py test <Sn>`.
- Run `slice.py set <Sn> review`, `slice.py round <Sn> review`, and `slice:reviewer` right away.
- Open findings in `review/<Sn>.tests.md` go to `slice:test-writer` and not to the implementer. Then re-run `slice.py test <Sn>`.
- Failing tests or `review/<Sn>.md` findings go to `slice:implementer`: `slice.py round <Sn> test`, `slice.py test <Sn>`, then `slice:reviewer`.
- A refused round stops the slice: `[ESCALATE]`, then `slice.py resume <Sn>`. Run agents in the foreground.
- With `session_writes`, write the code yourself, in place of `slice:implementer`. Without `review_now`, skip the review. For `final`, start at `slice.py round final review`: `slice:reviewer` judges `git diff <diff_base>`.
- Outputs give each reader exactly what it reads: see `contracts.json`.

## Done when

- That slice is `done`, or `stopped` and the user is asked.
