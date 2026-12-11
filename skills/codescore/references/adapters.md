# Build a codescore adapter

An adapter measures the functions of one language. The core (`scripts/codescore.py`) selects the
files, runs the adapter, links the calls, and writes the reports.

| Language | Adapter | Setup |
|---|---|---|
| Python | built into the core | none |
| C# (`.cs`) | `adapters/csharp.py`, on tree-sitter | `pip install tree-sitter tree-sitter-c-sharp` |

The core uses these adapters when `.codescore.json` maps no command for the extension. Each other
language needs an adapter. Put an adapter that many repositories can use in `adapters/`, with its
fixtures in `references/fixtures/<language>/`.

## The contract

- **Command:** the core runs the command with the absolute file paths at the end. The command
  runs in the root of the repository.
- **Output:** JSON on stdout, then exit 0. A file that does not parse goes in `errors`. It does
  not stop the adapter.

```json
{
  "functions": [
    {"name": "Cart.total", "file": "/abs/path/cart.ts", "line": 12, "end_line": 40,
     "lines": 25, "params": 2, "cyclomatic": 6, "cognitive": 9, "nesting": 3,
     "npath": 24, "exits": 3, "calls": ["applyTax", "this.items", "items.map"]}
  ],
  "files": [{"file": "/abs/path/cart.ts", "lines": 180, "tests": 0, "test_lines": 0}],
  "errors": [{"file": "/abs/path/broken.ts", "error": "SyntaxError: line 3"}]
}
```

- **`name`:** the qualified name, with a dot between scopes: `Class.method`, or `outer.inner`
  for a nested function. A nested function is its own row. Its body does not count for the
  function around it.
- **`calls`:** each call as the code writes it: `f`, `self.f` (or `this.f`), `Module.f`,
  `obj.f`, or `.f` when the receiver is not a name. The core links them as
  `metrics.md` ("Fan-in, fan-out and recursion") says.
- **`cognitive`:** without the recursion point. The core adds it.
- **The metric rules:** `metrics.md`.

## Build an adapter

1. Use the parser of the language, not regular expressions. For example, the TypeScript compiler
   API, `go/ast`, `syn` for Rust, or tree-sitter.
2. Port `fixtures/python/examples.py` to the language, one function for each example. Put it in
   `.codescore/fixtures/<language>/`, with an `expected.json` that holds the same values. Omit an
   example that the language cannot express, and record why in a comment.
3. Put the adapter in `.codescore/`, and map the file extension in `.codescore.json`:

   ```json
   {"adapters": {".ts": "node .codescore/ts-adapter.js", ".tsx": "node .codescore/ts-adapter.js"},
    "exclude": ["node_modules/**", "dist/**"]}
   ```

4. Run `codescore.py conform --adapter "node .codescore/ts-adapter.js" .codescore/fixtures/ts`
   until it prints `conform ok`.
5. Run `codescore.py score` on a few real files, and read the worst function. The numbers must
   agree with what you see.

## Language notes

- **Ternary and short-circuit operators:** `?:` counts as a ternary. `??` and `?.` count for
  `cyclomatic` only, as in BAML.
- **`switch` with fall-through:** count it as a `match`. Each `case` after the first is a
  cyclomatic decision.
- **`else if` in C-like languages:** the parser gives an `if` in the `else` branch. Count it as
  an `else if` (`+1`), not as a nested `if`.
- **Closures and arrow functions:** an arrow function that is passed as an argument counts like a
  lambda. It increases the nesting, and it is not its own row. An arrow function that is
  assigned to a name is its own row.
- **A gap in the grammar:** a tree-sitter grammar can fail on valid code, for example `partial`
  as a variable name in C#. tree-sitter parses the rest of the file. Reject the file only when the
  errors cover more than 5% of its lines.
