# DES-pdlc-commit-trailers · What every pdlc commit carries

Status: agreed · Default: yes · Ask at init: no

## Rule

Each commit that pdlc makes has a subject from the list below. The commit ends with these
lines, in the last paragraph of the message, after a blank line:

```
Intent: IN-0012
Change: CH-0031
Req: CAP-email.R3
Ticket: PROJ-88
```

`Req` is permitted to list more than one ID, with commas between the IDs. If there is no ticket, omit
`Ticket`.

- Every commit carries `Intent`.
- On the branch of a change, every commit also carries `Change`. This includes a commit
  that only sets the status of the intent.
- A commit carries `Req` exactly when the commit changes files outside `pdlc/` (code,
  checks, the README). A commit that changes only files in `pdlc/` has no `Req`.
  Examples are a commit that starts a branch, logs progress, or sets statuses.

When the policy `provenance` of the workflow is `on`, every pdlc commit also carries
`Assisted-by: <agent>:<model>`, for example `Assisted-by: claude-code:claude-sonnet-5-5`.
The hook checks it. Add it to each commit with `git config pdlc.trailer "Assisted-by: ..."`.

`pdlc.py outcomes` reads these trailers. For each change, it counts the reverts of its commits.
It also counts the later "Fix" commits that name one of its requirements.

Keep all trailers in one block at the end of the message. Put the trailers in this order:
`Intent`, `Change`, `Req`, `Ticket`, `Review` (the GIF of the visual review), and `Assisted-by`.
Put any other trailers after them, for example `Co-Authored-By`. Then git shows them all as trailers.
For the trace, the important point is that the lines are in the message.

## Subjects

The first line of each commit must be one of the subjects below, exactly. In a subject,
`<change>` is the ID of the change (`CH-0031`), `<intent>` is the ID of the intent
(`IN-0012`), and `<n>` is a number. Any other `<...>` is a few words. A merge keeps the
subject that git gives, unless it is the merge of a base into a change (below). On a pdlc
branch, a hook in the pdlc plugin checks each new commit against this list and the
trailers above.

On any branch, the hook also checks each commit with one of these subjects. Its pdlc
trailers must be in the last paragraph. Fix each problem that the hook names at once,
with `git commit --amend`.

- `Specify <intent>: <intent name>` (intake)
- `Ready <intent>: <intent name>` (ready)
- `Plan <intent>: <change names>` (change)
- `Acceptance <intent>` (acceptance: the acceptance checks)
- `Lock acceptance <intent>` (acceptance: the lock line)
- `Review acceptance <intent>` (acceptance: the packet and result)
- `Acceptance reviewed <intent>` (acceptance: status and handoff)
- `Convention <design spec>` (conventions)
- `Start <change>` (tests: branch, base and statuses)
- `Tests <change>` (tests: the checks)
- `Lock tests <change>` (tests: the lock line)
- `Review tests <change>` (tests: the packet and result)
- `Tests reviewed <change>` (tests: status and handoff)
- `Build <change>: <what changed>` (build: the app files)
- `Built <change>` (build: steps, statuses and handoff)
- `Merge <base> into <change>` (build: the merge of a new base; `pdlc.py message merge`)
- `Visual review <change>` (show)
- `Verify <change>: round <n>` (verify: packets, results, new intents)
- `Send back <change>: <stage>` (verify or show: the handoff after a failed round)
- `Verified <change>` (verify)
- `Propose <change>` (show)
- `Update <change>: <what>` or `Update <intent>: <what>` (any other record: a base, a
  "Files" entry, a fix that the merge check requests)
- `Stop <change>: <why>` or `Stop <intent>: <why>` (ship, when it stops)
- `Set up pdlc`, `Upgrade pdlc`, `Record merges`, `Board: record card keys` (on main, or on the branch of an unmerged item)

## Why

These lines connect each line of code to its requirement and its intent. One subject for
each step makes the history of every project read the same way.
