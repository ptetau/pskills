# Domain: tally

This design document holds no code.

## Entities and value objects

- Text (value object): the string that the caller gives.
- WordCount (value object): the map from each lower-case word to its count.

## Invariants

- I1 (case): each key of a WordCount is lower case.
- I2 (order): a ranking puts a higher count first, and then the words in alphabetical order.

## State machines

- Machines: none

## Bounded contexts and boundary

- Inside: the module `tally`.
- Outside: the files and the output of the caller.
- Actors: a Python caller, through `tally.count(text)` and `tally.top(text, n)`.

## Requirement map

- R1: Text, WordCount, I1; boundary: `tally.count(text)`
- R2: WordCount, I2; boundary: `tally.top(text, n)`
- R3: boundary: `tally.top(text, n)` raises `ValueError`
