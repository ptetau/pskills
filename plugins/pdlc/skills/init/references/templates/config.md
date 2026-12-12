# pdlc config

## Adapters

Each port has one adapter. The name of an adapter is a file in `pdlc/adapters/`.

- inbox: inbox-files (or inbox-github-issues, for `/pdlc:loop`)
- checks: checks-command
- review: review-agent
- visual: visual-terminal (or visual-web)
- delivery: delivery-github
- tracker: none (or tracker-github-projects, tracker-linear)

## Checks

This section gives the command that runs the checks of this project, and the command that
runs only the checks for one requirement. Init writes this section. A project with no
checks yet keeps its checks in `tests/`.

- all: `...`
- one requirement: `...` (use {req} where the requirement ID goes)
- check folders: `tests/` (where the checks live. Only the test writer is permitted to
  change the checks)
- acceptance file: `...` (the acceptance checks of one intent. Use {intent} where the
  intent ID goes. The "all" command must not run this file)
- acceptance: `...` (the command that runs acceptance files. Use {files} where the files
  go)
- mutation: none (a command that prints the result of a mutation tool, for example
  `mutmut run; mutmut results --all true`. pdlc runs it only when the policy `mutation`
    is `on`)
- quality: none (a command that scores the changed functions against `{base}`, the base of
  the change, for example `python3 pdlc/bin/codescore.py score --compare {base} --fail-on
  "cognitive>15,nesting>4"`. pdlc runs it only when the policy `quality` is `on`)
- ID form in check names: `dotted` (`CAP-email.R3`) or `underscored` (`CAP_email_R3`). Use
  `underscored` for runners that do not accept `.` or `-` in names. Write only one of the
  two words.

## Reviews

Each remit is a separate, independent review. The files in `pdlc/reviews/` give the
details of each remit. The `reviews` of `pdlc/workflow.json` choose the remits that run. An
old `- remits:` line here still wins, and `/pdlc:upgrade` moves it to `pdlc/workflow.json`.

## Visual

This section tells how to run the app for the visual review. Init writes this section.

- start: none (a command that starts the app, for web apps)
- url: none (where the app answers after it starts)

## Board columns

pdlc uses this section only when a tracker adapter is set. Each line gives a pdlc status
and its board column, for intents and changes.

- new: Backlog
- specifying: Backlog
- paused: Backlog
- ready: Ready
- planned: Ready
- testing: In progress
- building: In progress
- in review: In review
- done: Done
- merged: Done

## Tracker settings

This section is necessary only when a tracker adapter is set. The file of the adapter
tells what goes here.

- none
