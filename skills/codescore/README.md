# codescore

`/codescore` finds the functions that are hard to read. It scores each function on nine
structural metrics, as the BAML `codequality` command does. It scores all of a program, some
paths, or only the functions that a branch changed. Python needs no setup. For a different
language, the skill builds an adapter once and keeps it in the repository.

## Commands

```
python3 scripts/codescore.py score                        # the whole program: a summary
python3 scripts/codescore.py score src/ --functions       # the 10 worst functions in src/
python3 scripts/codescore.py score --changed              # the functions that this branch changed
python3 scripts/codescore.py score --compare origin/main  # each changed function, before and after
python3 scripts/codescore.py score --compare --format md --fail-on "cognitive>15"   # for CI
python3 scripts/codescore.py conform --adapter "node .codescore/ts.js" .codescore/fixtures/ts
python3 scripts/codescore.py explain                      # the metric rules
```

- **Views:** the summary gives the total, average, maximum, and worst function for each metric.
  `--functions` and `--files` show the 10 worst rows, and `--all` shows each row. `--metrics a,b`
  selects the columns, and sorts by the first one.
- **Changed code:** `--changed` scores the files in the diff against the merge base, plus new
  files. It shows only the functions whose lines changed.
- **Compare:** `--compare` also scores each changed file at the merge base. It marks each function
  `new`, `removed`, `worse`, `better`, or `mixed`.
- **Limits:** `--fail-on` exits 1 when a function in scope is over a limit. With `--compare`,
  only a new function or a function that got worse can fail. Old code does not block a change.

## Example

```
$ codescore.py score --compare main --metrics cognitive,cyclomatic,npath,nesting,exits
codescore · changed since main (9851c7a), 1 file
1 worse, 1 new, 1 removed
status   function   cognitive  cyclomatic  npath  nesting  exits  location
worse    grows          1 → 6       2 → 4  2 → 4    1 → 3  3 → 4  pkg/code.py:7
new      fresh              0           1      1        0      2  pkg/code.py:16
removed  goes_away      0 → -       1 → -  1 → -    0 → -  2 → -  pkg/code.py:13
```

## The metrics

`cognitive`, `cyclomatic`, `npath`, `nesting`, `exits`, `lines`, `params`, `fan_in`, and
`fan_out`. [references/metrics.md](references/metrics.md) gives the rules and the reference
examples. The metrics show code to read again. They are not a score to make lower.

## Other languages

An adapter is a command that reads source files and prints JSON. The skill builds it on the
parser of the language, and ports the reference examples to the language. Then it runs `conform`
until each value agrees. [references/adapters.md](references/adapters.md) gives the contract.

## Tests

```
python3 skills/codescore/scripts/test_codescore.py
```
