# Glossary

This page defines the words that a newcomer meets first. Each word has one line. The
words are in two groups: the general words, then the words of this repository.

## General words

- **Decomposition**: the division of a system into components.
- **Deterministic**: gives the same result each time for the same input.
- **Invariant**: a rule that must always be true in the system.
- **Orthogonal**: independent. A change to one part does not change a different part.
- **Primitive**: a small, basic part that does one job.
- **Volatility**: how likely an item is to change.

## pdlc words

- **Intent**: something that you want to be true, but that is not true yet. Each intent
  enters through the inbox of pdlc.
- **Spec**: a file that says what the system does. A job spec tells what a user tries to
  do. A capability spec tells what the system can do. A design spec tells a convention.
- **Requirement**: one numbered line of a spec, with its acceptance lines.
- **Change**: a small unit of work that covers exactly one job or one capability. Each
  change has a change spec.
- **Check**: a test that proves a requirement. pdlc locks each check before the builder
  starts, so the builder cannot change it.
- **Handoff**: the file that one pdlc stage writes for the next stage. It lists what is
  done, what is open, and what the next stage must not redo.
- **Trace**: the link from a line of code to its commit, its requirement, and its intent.

## slice words

- **Slice**: a user story that cuts through every layer of an app. The `slice` plugin
  builds one slice at a time.
- **Interface**: the one test surface that all the slices share, for example the HTTP
  endpoints or the public functions of a module. The user approves it.
- **Red**: a test that fails because the behaviour is missing, not because the test is
  broken. In `slice`, each slice must be red before the build starts.
- **Implementer**: the agent that writes the code of a slice. A hook keeps the
  implementer out of the tests.

## Evaluation words

- **Vet**: the `/vet` skill. It scores another skill on quality and stability.
- **Suite**: the saved test prompts and rubric of one skill, in `evals/<skill>/`.
- **Run**: one execution of a suite. Its folder is in `evals/<skill>/runs/`.
- **Bench**: the pdlc benchmark in `bench/`. It runs pdlc end to end on small fixture
  projects, and records the cost and the quality of each run.
- **Fixture**: a small sample project that the bench uses as input.

## a2h words

- **A2H**: agent to human. The protocol that sets how an agent writes to you.
- **Turn type**: the label at the start of an A2H reply, for example `[DECIDE]`. The label
  tells you what the agent needs from you.
- **Trace ID**: a short code that names one block of an A2H reply, for example `O01` (the
  first decision option). Quote the code to give feedback on the block.
- **Override**: a learned preference in `~/.a2h/overrides.md`. Each session obeys the
  overrides together with the protocol.
- **Contract file** (A2H rule G1): a file that a script or a later skill reads, for example
  a `.plan.md`. The file is the deliverable, and the chat gets a short summary.
- **Evidence rule** (A2H rule G2): an option gets `[RECOMMENDED]` only when a fact favours
  the option.
- **Native picker** (A2H rule G3): the question tool of the app. Its "(Recommended)" label
  counts as `[RECOMMENDED]`.
- **Skill ID** (A2H rule G4): an ID of a skill, for example `R5` (a requirement). A skill
  ID is not a trace ID.
- **Autonomy rule** (A2H rule G5): in unattended work, a question continues on its
  recommended answer. An action that cannot be undone still waits for a yes.
- **Anchor mode** (A2H rule G6): the skill and the stage, for example `pdlc:verify CH-0031`.
- **Stop rule** (A2H rule G7): "stop and ask" means an `[ESCALATE]` turn.
- **Offline rule** (A2H rule G8): a page needs only the Mermaid loader from the network.
