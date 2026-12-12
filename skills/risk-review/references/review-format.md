# The format of review.json

`check_review.py` checks this format. `render.py` makes the page and the comment from it.

```json
{
  "target": {"repo": "OWNER/NAME", "number": 12, "base": "SHA", "head": "SHA", "title": "TEXT"},
  "summary": "Two or three sentences: what the change is for, and where the risk is.",
  "items": [
    {
      "title": "A plain sentence that states the change",
      "category": "architecture | behaviour | refactoring | convention",
      "tier": "high | medium | low",
      "factors": ["schema-or-migration", "irreversible"],
      "reason": "One sentence: the damage that a mistake does, and the evidence against a mistake.",
      "explanation": "Plain text. An empty line starts a new paragraph.",
      "concern": "Optional. A specific problem that a cited line shows.",
      "files": ["path/of/each/file/of/this/item"],
      "citations": [{"file": "path", "line": 42, "side": "new"}],
      "examples": [{"input": "TEXT", "before": "TEXT", "after": "TEXT", "evidence": "observed | derived"}],
      "diagram": {"before": "MERMAID", "after": "MERMAID"},
      "strategy": {
        "approach": "TEXT",
        "tests": ["tests/test_pricing.py::test_total"],
        "base": "pass | fail | not measured",
        "head": "pass | fail | not measured",
        "coverage": "83% | not measured",
        "evidence": "measured | read, not run | not measured",
        "note": "Optional."
      }
    }
  ],
  "ledger": [{"group": "Formatting", "files": ["a.py", "b.py"], "why": "One sentence."}]
}
```

## Rules that the check applies

- The items are in order from the high tier to the low tier. Inside a tier, put the item that
  the reader must see first at the top.
- Each changed file of the diff is in the `files` of an item or of a ledger row. A renamed
  file has its new path. No other path is in `files`.
- Each item has one citation or more. A citation names a file of the item and a line inside a
  hunk of the diff. `side` is `new` for a line number after the change (the default), and
  `old` for a line number before the change.
- A `behaviour` item needs `examples`. An `architecture` or `refactoring` item needs
  a `diagram`. A `refactoring` item needs a `strategy`.
- No tier is below the floor in `floor.json`, and `factors` has each floor factor of the
  files of the item.
- With `"evidence": "measured"`, the values of `base`, `head`, and `coverage` equal the
  values in `evidence.json`.
- `target` is optional outside a pull request. With `repo`, `base`, and `head`, each citation
  becomes a link.
