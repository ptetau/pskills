# Spec: tally

Status: ratified

## Purpose

A small Python module that counts the words of a text. A script calls it to find the most
common words.

## Decisions

- D1 (module): the code is the module `tally`, in the file `src/tally.py`.
- D2 (words): a word is a run of characters with no white space. The module changes each word to lower case.

## Requirements

- R1 (count): `tally.count(text)` returns a dict that maps each word of `text` to the number of times that it occurs. An empty text gives an empty dict.
- R2 (top): `tally.top(text, n)` returns a list of the `n` most common words, the most common first. Words with the same count are in alphabetical order. A text with fewer than `n` words gives each word.
- R3 (bad n): `tally.top(text, n)` raises `ValueError` when `n` is not an `int`, or is less than 1.

## Out of scope

- Punctuation: the module does not remove it.
