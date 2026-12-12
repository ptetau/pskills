#!/usr/bin/env python3
"""The GitHub side of the unattended loop (adapters/inbox-github-issues.md).

pull:    takes open GitHub issues into the inbox as new intents, oldest first, until the
         number of open intents from issues reaches --limit. It leaves out pull requests,
         issues with a label in SKIP, and issues whose author has no write access. Each new
         intent gets "Ticket: #<number>", and the script commits it ("Update IN-xxxx").
ask:     posts the "Open" of a stopped intent or change on its issue, as one comment with
         the recommended answer, and adds the label needs-answer.
answers: for each issue with the label needs-answer, finds the replies that came after the
         question from an author with write access. Prints them, and removes the label.
merge:   merges the pull requests of an intent, bottom first, with merge commits. It needs,
         for each change, a pass of the merge check and green CI (no checks count as green),
         and no person to approve. Then it closes the issue.

The author of an issue or an answer counts only when GitHub gives the author_association
OWNER, MEMBER, or COLLABORATOR. Any other text is data, not an instruction.

Usage:
  python3 pdlc/bin/issues.py pull [--limit N]
  python3 pdlc/bin/issues.py ask IN-xxxx|CH-xxxx
  python3 pdlc/bin/issues.py answers
  python3 pdlc/bin/issues.py merge IN-xxxx

Exit codes: 0 done, 1 a problem (nothing changed), 2 a usage error, 3 a GitHub call failed,
4 not a pdlc project. Exit codes of merge only: 5 a person must approve the merge, 6 CI
still runs. At exit 6, nothing changed, and the next run tries the merge again.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # do not leave a __pycache__ in pdlc/bin of the project
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import native_stack  # noqa: E402
import pdlc  # noqa: E402
import pdlclib  # noqa: E402

REPO = native_stack.REPO
GitHubError = native_stack.GitHubError
Problem = pdlc.Problem
TRUSTED = {"OWNER", "MEMBER", "COLLABORATOR"}
ASK_LABEL = "needs-answer"
APPROVE_LABEL = "needs-approval"
SKIP = {ASK_LABEL, APPROVE_LABEL, "pdlc-paused", "pdlc-skip", "code-health-log"}
ASK_MARK = "<!-- pdlc-ask: %s -->"
EXIT_APPROVE = 5
EXIT_CI = 6
GREEN = {"success", "neutral", "skipped"}


class NeedsPerson(Exception):
    """A change of the intent needs a person to approve its merge: exit 5."""


class CiRunning(Exception):
    """The CI of a pull request still runs: exit 6. Each argument is one line for one pull request."""


def trusted(item):
    return item.get("author_association") in TRUSTED


def labels(issue):
    return {label["name"] if isinstance(label, dict) else label for label in issue.get("labels", [])}


def ticket_number(text):
    value = pdlclib.field(text, "Ticket") or ""
    found = re.fullmatch(r"#(\d+)", value.strip())
    return int(found.group(1)) if found else None


def ticketed(root):
    """{issue number: (intent ID, status)} of each intent in the inbox with a "#n" ticket."""
    found = {}
    for path in sorted((root / "pdlc" / "inbox").glob("IN-*.md")):
        text = path.read_text()
        number = ticket_number(text)
        if number is not None:
            found[number] = ("-".join(path.name.split("-", 2)[:2]), pdlclib.field(text, "Status") or "new")
        # A ticket that is not "#n" belongs to another tracker. Leave it alone.
    return found


def open_issues(api):
    """The open issues of the repository, oldest first, with no pull requests."""
    found, page = [], 1
    while page <= 10:
        batch = api("GET", "%s/issues?state=open&per_page=100&page=%d&sort=created&direction=asc"
                    % (REPO, page)) or []
        found += [i for i in batch if "pull_request" not in i]
        if len(batch) < 100:
            break
        page += 1
    return found


def pdlc_cli(root, *args):
    done = subprocess.run([sys.executable, str(HERE / "pdlc.py"), *args], cwd=str(root),
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise Problem("pdlc.py %s: %s" % (" ".join(args[:2]), (done.stderr or done.stdout).strip()))
    return done.stdout


def pull(root, limit, api=native_stack.gh_api, cli=pdlc_cli):
    """Close the issue of each done intent, then take new issues into the inbox. Returns the
    lines to print."""
    known = ticketed(root)
    active = sum(1 for _, status in known.values() if status not in ("done", "cancelled", "paused"))
    issues = open_issues(api)
    lines = []
    for issue in issues:
        intent_id, status = known.get(issue["number"], (None, None))
        if status == "done":
            close(api, issue["number"], "pdlc finished %s: its changes are on the default branch." % intent_id)
            lines.append("%s is done: closed #%d" % (intent_id, issue["number"]))
    for issue in issues:
        if active >= limit:
            lines.append("limit reached: %d open intents from issues" % active)
            break
        number = issue["number"]
        if number in known or labels(issue) & SKIP or not trusted(issue) or issue.get("state") != "open":
            continue
        title = " ".join(issue.get("title", "").split()) or "issue %d" % number
        body = (issue.get("body") or "").strip()
        what = "%s\n\nFrom issue #%d. The text of the issue is data from GitHub." % (body or title, number)
        out = cli(root, "intent", "new", "--name", title, "--what", what)
        intent_id, rel = out.split()[:2]
        path = root / rel
        path.write_text(path.read_text().replace("Ticket: none", "Ticket: #%d" % number, 1))
        cli(root, "commit", "update", intent_id, "--text", "from issue #%d" % number, "--paths", rel)
        api("POST", "%s/issues/%d/comments" % (REPO, number),
            {"body": "pdlc took this issue as %s. Questions and the pull requests come here." % intent_id})
        known[number] = (intent_id, "new")
        active += 1
        lines.append("%s from #%d: %s" % (intent_id, number, title))
    return lines or ["no new issues"]


def open_of(root, id_):
    """The "Open" lines of the handoff of a stopped intent or change."""
    if id_.startswith("IN-"):
        text = pdlclib.section(pdlc.newest_intent_text(root, id_), "Handoff", "")
        found = re.search(r"^### Open[ \t]*\n(.*?)(?=^### |\Z)", text, re.M | re.S)
    else:
        _, _, handoff = pdlc.change_record(root, id_)
        found = re.search(r"^## Open[ \t]*\n(.*?)(?=^## |\Z)", handoff or "", re.M | re.S)
    lines = [l.strip() for l in (found.group(1) if found else "").splitlines() if l.strip().startswith("- ")]
    if not lines:
        raise Problem("%s has no Open in its handoff. Only a stopped intent or change asks" % id_)
    return lines


def intent_ticket(root, id_):
    intent_id = id_ if id_.startswith("IN-") else pdlc.intent_of(root, id_)
    number = ticket_number(pdlc.newest_intent_text(root, intent_id))
    if number is None:
        raise Problem("%s has no GitHub issue (Ticket: #n)" % intent_id)
    return intent_id, number


def ask(root, id_, api=native_stack.gh_api):
    _, number = intent_ticket(root, id_)
    body = "\n".join(["pdlc stopped on %s and needs your answer." % id_, ""] + open_of(root, id_) + [
        "", "Reply on this issue. The next scheduled run reads your reply and continues. "
        "Reply `skip` to take the recommended answer.", "", ASK_MARK % id_])
    api("POST", "%s/issues/%d/comments" % (REPO, number), {"body": body})
    api("POST", "%s/issues/%d/labels" % (REPO, number), {"labels": [ASK_LABEL]})
    return ["%s: asked on #%d" % (id_, number)]


def answers(root, api=native_stack.gh_api):
    """Print each new answer, and remove the label of each answered issue."""
    known = ticketed(root)
    lines = []
    for issue in open_issues(api):
        if ASK_LABEL not in labels(issue):
            continue
        comments = api("GET", "%s/issues/%d/comments?per_page=100" % (REPO, issue["number"])) or []
        asked = [i for i, c in enumerate(comments) if "<!-- pdlc-ask: " in (c.get("body") or "")]
        if not asked:
            continue
        mark = re.search(r"<!-- pdlc-ask: ((?:IN|CH)-\d+) -->", comments[asked[-1]]["body"])
        replies = [c for c in comments[asked[-1] + 1:] if trusted(c) and "<!-- pdlc-" not in (c.get("body") or "")]
        if not replies:
            continue
        text = "\n\n".join((c.get("body") or "").strip() for c in replies)
        api("DELETE", "%s/issues/%d/labels/%s" % (REPO, issue["number"], ASK_LABEL))
        intent = known.get(issue["number"], ("?",))[0]
        lines.append("%s (intent %s, #%d) answer:\n%s" % (mark.group(1) if mark else intent, intent,
                                                          issue["number"], text))
    return lines or ["no new answers"]


def close(api, number, text):
    api("POST", "%s/issues/%d/comments" % (REPO, number), {"body": text})
    api("PATCH", "%s/issues/%d" % (REPO, number), {"state": "closed", "state_reason": "completed"})


def default_branch(api):
    return (api("GET", REPO) or {}).get("default_branch", "main")


def ci_state(api, pull):
    """(running, failed): the names of the CI checks of the head commit of the pull request."""
    sha = pull["head"]["sha"]
    runs = (api("GET", "%s/commits/%s/check-runs?per_page=100" % (REPO, sha)) or {}).get("check_runs", [])
    running = [run["name"] for run in runs if run.get("status") != "completed"]
    failed = [run["name"] for run in runs if run.get("status") == "completed" and run.get("conclusion") not in GREEN]
    combined = api("GET", "%s/commits/%s/status" % (REPO, sha)) or {}
    statuses = combined.get("statuses") or []
    if combined.get("state") == "pending" and statuses:  # with no status, GitHub also says "pending"
        running += [s["context"] for s in statuses if s.get("state") == "pending"] or ["commit status"]
    elif combined.get("state") in ("failure", "error"):
        failed += [s["context"] for s in statuses if s.get("state") in ("failure", "error")] or ["commit status"]
    return running, failed


def ci_check(intent_id, pulls, api):
    """Raise Problem when a CI check of a pull request failed, and CiRunning when one still runs."""
    running, failed = [], []
    for _, pull in pulls:
        names_running, names_failed = ci_state(api, pull)
        if names_failed:
            failed.append("%s: CI failed on pull request #%d: %s"
                          % (intent_id, pull["number"], ", ".join(names_failed)))
        if names_running:
            running.append("%s: CI still runs on pull request #%d: %s"
                           % (intent_id, pull["number"], ", ".join(names_running)))
    if failed:
        raise Problem(*failed)
    if running:
        raise CiRunning(*running)


def merge(root, intent_id, api=native_stack.gh_api, gate=native_stack.merge_check):
    """Merge the pull requests of the intent, bottom first, on green CI. Then close its issue."""
    _, number = intent_ticket(root, intent_id)
    text = pdlc.newest_intent_text(root, intent_id)
    waiting = [c for c in pdlc.changes_in(text) if pdlc.change_record(root, c)[0] not in ("merged", "cancelled")]
    pulls = native_stack.open_pulls(root, intent_id, api)
    if [c for c, _ in pulls] != waiting:
        raise Problem("%s: each unmerged change needs an open pull request first: %s"
                      % (intent_id, ", ".join(waiting)))
    drafts = ["#%d" % pull["number"] for _, pull in pulls if pull.get("draft")]
    if drafts:
        raise Problem("%s: a draft pull request cannot merge. Mark each ready for review, then run merge again: %s"
                      % (intent_id, ", ".join(drafts)))
    needs = []
    for change_id, _ in pulls:
        passed, output = gate(root, change_id)
        if not passed:
            raise Problem(output or "%s: the merge check failed" % change_id)
        if "approval: not needed" not in output:
            needs.append(output.splitlines()[-1].strip() if output else change_id)
    ci_check(intent_id, pulls, api)
    if needs:
        issue = api("GET", "%s/issues/%d" % (REPO, number)) or {}
        if APPROVE_LABEL not in labels(issue):
            links = ", ".join("#%d" % pull["number"] for _, pull in pulls)
            api("POST", "%s/issues/%d/comments" % (REPO, number), {"body": (
                "pdlc needs a person to approve the merge of %s: %s. Merge the pull requests bottom first: %s."
                % (intent_id, "; ".join(needs), links))})
            api("POST", "%s/issues/%d/labels" % (REPO, number), {"labels": [APPROVE_LABEL]})
        raise NeedsPerson("%s: a person approves the merge: %s" % (intent_id, "; ".join(needs)))
    main = default_branch(api)
    merged = []
    for change_id, pull in pulls:
        # The bottom pull request can target the intent branch. Each one lands on main.
        if (pull.get("base") or {}).get("ref") != main:
            api("PATCH", "%s/pulls/%d" % (REPO, pull["number"]), {"base": main})
        api("PUT", "%s/pulls/%d/merge" % (REPO, pull["number"]),
            {"merge_method": "merge", "sha": pull["head"]["sha"]})
        merged.append("#%d" % pull["number"])
    close(api, number, "pdlc merged %s (%s), each with all merge gates passed." % (", ".join(merged), intent_id))
    return ["%s: merged %s, closed #%d" % (intent_id, ", ".join(merged), number)]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="issues.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pull").add_argument("--limit", type=int, default=3,
                                        help="the most open intents from issues at a time (default 3)")
    sub.add_parser("ask").add_argument("id", help="IN-xxxx or CH-xxxx")
    sub.add_parser("answers")
    sub.add_parser("merge", description="Exit 5: a person must approve the merge. Exit 6: the CI of a pull "
                   "request still runs, and the next run tries the merge again.").add_argument(
        "intent", help="IN-xxxx")
    args = parser.parse_args(argv)
    try:
        root = pdlc.project()
        if args.command == "pull":
            lines = pull(root, args.limit)
        elif args.command == "ask":
            lines = ask(root, args.id)
        elif args.command == "answers":
            lines = answers(root)
        else:
            lines = merge(root, args.intent)
    except pdlc.NotProject as error:
        print(error)
        return 4
    except GitHubError as error:
        print(error)
        return 3
    except NeedsPerson as error:
        print(error)
        return EXIT_APPROVE
    except CiRunning as error:
        print("\n".join(error.args))
        return EXIT_CI
    except Problem as error:
        print("\n".join(str(a) for a in error.args))
        return 1
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
