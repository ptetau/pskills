---
name: run
description: >
  Runs the slice stages from the state in slice/, in the order that `slice.py next` gives: spec, plan, domain, build. Continues where it stopped. Use when the user says "/slice:run", or wants a specification built all the way.
model: claude-sonnet-5-5
effort: medium
---

# slice run

## Goal

A specification becomes committed slices, with the fewest stops. It stops only for a question to the user or a limit.

## Inputs

- The output of `python3 ${CLAUDE_PLUGIN_ROOT}/bin/slice.py next`: a stage (`spec`, `plan`, `domain`), `build <Sn>`, `stop <Sn>: <reason>`, or `done`.
- With `review: final`, also `final-review`: run `/slice:build final-review`.
- The specification, for a first run: a file path or the words of the user.

## Outputs

- Each stage runs through its own skill: `/slice:spec`, `/slice:plan`, `/slice:domain`, `/slice:build`.
- Before each stage, one line that names the stage and why it starts. At the end, a short recap: the slices done, the commits, and the slice or question that stopped the run.

## Constraints

- Loop on `slice.py next`. Run what it prints, then run it again. Do not choose or reorder the stages.
- The user ratifies the spec. Do not skip that stop.
- `stop <Sn>: <reason>` ends the run: `[ESCALATE]`, then `slice.py resume <Sn>`.
- Start no stage twice for the same state.
- Outputs give each reader exactly what it reads: see `contracts.json`.

## Done when

- `slice.py next` prints `done`, or the run stopped with a question.
