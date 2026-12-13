# Adapter: delivery-github

The delivery-github adapter fills the delivery port with git and GitHub pull requests.

- **start**: run `git switch -c <branch> <start>`. Name the branch as
  `specs/design/DES-pdlc-branches.md` tells you (by default `pdlc/<ID>-<short-name>`).
  The start is one of these:
  - For a change, the start is the `Base:` of the change. For the first change of an
    intent, the start is the `Branch:` of the intent, if the intent has one.
  - For an intent, the start is the newest unmerged branch.

  If the start is main and there is a remote, pull main before you create the branch.
- **commit**: run `python3 pdlc/bin/pdlc.py commit <kind>`. Put the trailers at the end of the message, after a blank
  line, with one trailer on each line. Put other trailers in the same block, with no
  blank line between them. Make sure that pdlc's trailers show in the output of
  `git log -1 --format=%(trailers)`.
- **propose**: push the branch. Use the GitHub tool that this session has (the `gh` CLI
  or GitHub tools) to open a pull request against the base of the change.
  - Use the description from `pdlc/templates/proposal.md` as the body of the pull
    request. Embed the GIF with its full address, so that the GIF plays in the pull
    request:
    `![visual review](https://github.com/<owner>/<repo>/blob/<branch>/pdlc/changes/<folder>/review.gif?raw=true)`.
  - This pull request can have a different pull request as its base. When that base pull
    request merges, retarget this pull request to the base of the merged pull request.
  - Under "Merge together", list the other changes of the intent in stack order, with
    their pull requests where the pull requests exist. Tell the user to merge the changes
    together, with the bottom change first. Also tell the user to point each next pull
    request at main when the pull request below it merges. On GitHub, deleting the merged
    branch does that.
- **gate**: run `python3 pdlc/bin/check_merge.py <change-id>`.
- **merged?**: find if the pull request is merged. If there is no pull request, and
  `git merge-base --is-ancestor <branch> main` succeeds, the branch counts as merged.
- **merge**: run `python3 pdlc/bin/issues.py merge IN-xxxx`. The script runs the merge
  check of each change. Then it points each pull request at main and merges it, bottom
  first, with a merge commit, which keeps the trace trailers on main. Then it closes the
  issue. The script merges only on green CI: each check run and commit status of each
  pull request passed, or the pull request has none. In these cases, nothing merges:
  - Exit 5: a person must approve. The script labels the issue `needs-approval`.
  - Exit 6: CI still runs. The next run tries again.
  - Exit 1: a CI check failed, a merge check failed, or a pull request is a draft. Mark
    a draft ready for review, then run merge again.

## Delivery modes

The policy `delivery` selects the mode. To read it, run `python3 pdlc/bin/workflow.py
explain pdlc/bin/workflow.json --override pdlc/workflow.json`, and read the `policy:` line.

- `stacked-branches` (the default): the operations above.
- `native-stack`: the same branches and pull requests make one GitHub stack. The stack lands
  through the merge queue. Each operation above applies, with these changes:
  - **propose**: after you open the pull request, run `python3 pdlc/bin/native_stack.py
    stack IN-xxxx` (the intent of the change). The script makes the stack from the open
    pull requests of the intent, bottom first, or adds the new pull requests to the top.
  - Do not retarget a pull request when the pull request below it merges. GitHub rebases
    the stack and retargets it.
  - Under "Merge together", tell the user that the changes are one GitHub stack. After a
    person approves the merge, the person runs `python3 pdlc/bin/native_stack.py queue
    IN-xxxx`, or tells you to run it. The script runs the merge check of each change. Then
    it adds the top pull request to the merge queue, and the full stack lands as one merge
    group. Do not run `queue` without the approval of a person.
  - When `native_stack.py` exits with 3 (a GitHub call failed), tell the user its message.
    Then continue as for `stacked-branches`. A call fails, for example, when stacked pull
    requests are off in the repository, or when its base branch has no merge queue.

If you do not have GitHub access, push the branch and then stop. Tell the user the name of
the branch.

If the repository has no remote, do not push. **propose** writes the description to
`pdlc/changes/<folder>/proposal.md`. The show stage commits that file with its handoff
("Propose CH-xxxx"). The change then counts as proposed. The user merges the branches of
the intent into main locally, together, with the bottom branch first. **merged?** then
uses `merge-base`.
