# The drafts file

`triage.py file --repo OWNER/NAME DRAFTS.json` reads this file. It files one issue for each item in
`issues`, and adds one line to the triage log for each item in `rejected`.

```json
{
  "commit": "c44ad46...",
  "issues": [
    {"file": "src/Query/Program.cs", "name": "Program.Run", "line": 141, "end_line": 790,
     "title": "Split the command dispatch out of Program.Run",
     "problem": ["One method parses the arguments, runs 14 commands, and formats each result.",
                 "The `query` branch nests 5 levels deep, with the error handling at each level."],
     "fix": "Move each command into its own method behind a dictionary from command name to handler. Keep the argument parsing in Run.",
     "metrics": {"cognitive": 228, "nesting": 5, "lines": 643},
     "fixed_before": null}
  ],
  "rejected": [
    {"file": "src/Smt/Opcodes.cs", "name": "Opcodes.Name", "reason": "a flat switch from opcode to name; easy to read"}
  ]
}
```

- **`commit`, `file`, `name`, `line`, `end_line`, `metrics`, `fixed_before`:** copy them from the
  output of `candidates`.
- **`title`:** the change to make, in the imperative, in at most 70 characters.
- **`problem`:** 1 to 3 sentences. Each sentence names a part of the code and what makes it hard
  to read.
- **`fix`:** one concrete change for this function, in 1 to 3 sentences.
- **`reason`:** why the function is not worth an issue, in at most 15 words.
- **Rank:** reject a candidate only on its merit. Later runs skip each rejected function. Omit a
  candidate that is worth an issue but has no free slot. A later run files it.
