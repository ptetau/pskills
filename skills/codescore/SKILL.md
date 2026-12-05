---
name: codescore
description: >
  Scores the structure of code for each function: cognitive complexity, cyclomatic
  complexity, NPath, nesting, exits, lines, parameters, fan-in, and fan-out, as BAML
  codequality does. Scores all of a program, some paths, or only the functions that a
  branch changed, and compares each changed function with the base branch. Scores Python
  with no setup. For a different language, builds an adapter on the parser of that
  language and checks the adapter against reference examples. Can fail a CI job on a
  limit. Use when the user says "/codescore", or asks for code quality metrics, a
  complexity report, or the worst functions. Also use when the user asks whether a change
  made the code more complex, or asks for a quality gate on a pull request.
---

# Codescore

## Goal

Show which functions are hard to read, in the scope that the user asks for. `scripts/codescore.py`
scores the code. Each language other than Python gets an adapter, built one time and kept in the
repository.

## Inputs

- The scope: all of the program, paths, or a branch against its base (`--changed`, `--compare`).
- `.codescore.json`: the adapter for each file extension, and the excluded paths.
- `python3 scripts/codescore.py --help`, and `explain` for the metric rules.

## Outputs

- The `score` report: a table, `--format md` for a pull request, or `--format json`.
- For a new language: an adapter and its fixtures in `.codescore/`, and its line in
  `.codescore.json`.

## Constraints

- Build an adapter on the parser of the language, as `references/adapters.md` says.
- Do not split a function only to lower a number.
- Use `--fail-on` only when the user asks for a limit.

## Done when

- `conform` prints `conform ok` for each new adapter.
- The report lists no file of a scored language as "not scored" or "not parsed".
- The reply names the worst functions, each with its location and its cause.
