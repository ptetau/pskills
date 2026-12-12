# Slices

## S1: Count the words

- Story: As a script author, I count the words of a text, so that I know how often each word occurs.
- Requirements: R1 (count)
- Acceptance:
  - Given the text "a B a", when the caller calls `tally.count`, then the result is `{"a": 2, "b": 1}`. (R1)
  - Given the text "", when the caller calls `tally.count`, then the result is `{}`. (R1)
- Layers: module
- Tier: standard
- Status: planned
- Test rounds: 0
- Review rounds: 0

## S2: Show the most common words

- Story: As a script author, I get the most common words, so that I can show a short list.
- Requirements: R2 (top), R3 (bad n)
- Acceptance:
  - Given the text "b a c a b d", when the caller calls `tally.top` with `n` 2, then the result is `["a", "b"]`. (R2)
  - Given the text "b a", when the caller calls `tally.top` with `n` 5, then the result is `["a", "b"]`. (R2)
  - Given any text, when the caller calls `tally.top` with `n` 0 or with `n` "2", then the call raises `ValueError`. (R3)
- Layers: module
- Tier: standard
- Status: planned
- Test rounds: 0
- Review rounds: 0
