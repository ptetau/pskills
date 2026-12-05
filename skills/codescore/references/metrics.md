# The codescore metrics

Each metric is for one function. The metrics follow the BAML `codequality` command, which uses
SonarSource, McCabe, and PMD. The metrics show code to read again. They are not a score to make
lower. A split of one function into many small functions lowers each number. It does not make the
code easier to read.

## Per function

| Metric | What it counts |
|---|---|
| `cognitive` | The effort to read the function (SonarSource, Campbell 2017). See the rules below. |
| `cyclomatic` | 1, plus 1 for each decision: `if`, `elif`, loop, `catch` or `except` arm, ternary, `and`, `or`, each `match` arm after the first, each guard, and each comprehension `for` and `if`. |
| `npath` | The number of paths through the function, without loops (Nejmeh 1988, PMD rules). See the rules below. The count has no upper limit. |
| `nesting` | The deepest stack of `if`, loop, `catch`, `match`, ternary, lambda, and comprehension. |
| `exits` | 1 for the normal end, plus each `return` and each `throw` or `raise`. |
| `lines` | The lines with code, from the first line of the function to its last. Blank and comment lines do not count. |
| `params` | The parameter count. `self`, `cls`, and `this` do not count. |
| `fan_in` | The number of different scored functions that call this function. |
| `fan_out` | The number of different calls that this function makes. A call to the function itself does not count. |

## Cognitive complexity

- **Structures:** `+1 + N` for each `if`, loop, `catch` or `except`, `match` or `switch`, and
  ternary. N is the nesting level of the structure.
- **Branches:** `+1` for each `else` and each `elif` or `else if`. The nesting level does not
  increase these.
- **Boolean operators:** `+1` for each run of the same operator. `a and b and c` gives 1.
  `a and b or c` gives 2.
- **Recursion:** `+1` for a function on a call cycle. The core adds this point, not the adapter.
- **Free:** `break`, `continue`, `finally`, and `with`. A `match` gives `+1 + N` one time, for
  all of its arms.
- **Nesting only:** a lambda and a comprehension increase N for the code in them, but give no
  point. Each comprehension `if` filter gives `+1`.

## NPath

- Statements in a sequence multiply. A simple statement gives 1, and each ternary in it gives
  2 (plus its boolean operators).
- `if`: the paths of the `then` block, plus the paths of the `else` block (1 when there is no
  `else`), plus the boolean operators in the condition.
- Loop: the paths of the body, plus 1, plus the boolean operators in a `while` condition.
- `try`: the paths of the body, plus the paths of each handler, then multiplied by the paths of
  the `finally` block.
- `match`: the sum of the paths of each arm, plus 1 when no arm catches all values.

## Fan-in, fan-out and recursion

The core links the calls that each adapter reports. A call links to a function in these cases:

- `f()`: the nearest function `f` in the same file. If the file has none, the one top-level
  function `f` in the scored files. If more than one file has an `f`, the call links to none.
- `self.f()`, `cls.f()`, `this.f()`: a method `f` of the same class.
- `X.f()`: a function with the name `X.f`, or a function `f` in a file with the name `X`.
- A call on another object, for example `items.get()`, links to no function.

Fan-in counts only the callers in the scored files. With `--changed`, those are only the changed
files.

## Per file

`lines` (code lines), `functions`, `tests` (test functions in test files), and `test_lines`. A
test count is not line coverage.

## Reference examples

`fixtures/python/examples.py` holds one example for each rule. `fixtures/python/expected.json`
holds the values that an adapter reports, before the core adds the recursion point. These are the
main examples:

| Example | cognitive | cyclomatic | npath | nesting | exits |
|---|---|---|---|---|---|
| `cost_nested`: 3 nested `if`, 2 `else` | 8 | 4 | 4 | 3 | 5 |
| `cost_guarded`: the same logic, with 3 guard clauses | 3 | 4 | 8 | 1 | 5 |
| `mixed_operators`: `a and b or c and d` | 3 | 4 | 1 | 0 | 2 |
| `else_if_chain`: `if`, 2 `elif`, `else` | 4 | 4 | 4 | 1 | 5 |
| `dispatch`: `match` with 3 arms, one catches all | 1 | 3 | 3 | 1 | 2 |
| `lambda_ternary`: a ternary in a lambda | 2 | 2 | 2 | 2 | 2 |
| `factorial`: calls itself (the core adds 1) | 1 | 2 | 2 | 1 | 3 |

`cost_nested` and `cost_guarded` have the same cyclomatic value. Cognitive complexity and nesting
show that the guard clauses are easier to read. NPath is higher for the guard clauses, because
3 `if` statements in a row multiply.
