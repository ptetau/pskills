#!/usr/bin/env python3
"""The GitHub calls of the delivery mode native-stack (adapters/delivery-github.md).

stack: makes the open pull requests of an intent into one GitHub stack, bottom first, or adds
       the new ones to the top of the stack that holds them. With one pull request, it makes no
       stack. Run it again after each proposal: when the stack is complete, it changes nothing.
queue: adds the stack to the merge queue, through the asynchronous merge of its top pull
       request. Run it only after a person approved the merge. It first runs the merge check
       (check_merge.py) of each change in the stack. The stack lands as one merge group.

The stack order is the order of the "Changes" list of the intent. A merged or closed pull
request is left out. The first change with no branch or no pull request ends the list. Each
call goes through `gh api`, with the API version of the stacked pull requests.

Usage:
  python3 pdlc/bin/native_stack.py stack IN-xxxx
  python3 pdlc/bin/native_stack.py queue IN-xxxx

Exit codes: 0 done, 1 a problem (nothing changed), 2 a usage error, 3 a GitHub call failed,
4 not a pdlc project.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True  # do not leave a __pycache__ in pdlc/bin of the project
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import pdlc  # noqa: E402
import pdlclib  # noqa: E402

API_VERSION = "2026-03-10"
REPO = "repos/{owner}/{repo}"  # gh api fills in the owner and the repository of the checkout
Problem = pdlc.Problem


class GitHubError(Exception):
    """A gh api call failed: exit 3."""


def gh_command(method, path, body):
    command = ["gh", "api", "-X", method, "-H", "X-GitHub-Api-Version: " + API_VERSION, path]
    return command + ["--input", "-"] if body is not None else command


def gh_api(method, path, body=None):
    """The parsed JSON answer of one GitHub REST call, or None for an empty answer."""
    try:
        done = subprocess.run(gh_command(method, path, body), capture_output=True, text=True, timeout=120,
                              input=json.dumps(body) if body is not None else None)
    except (OSError, subprocess.SubprocessError) as error:
        raise GitHubError("gh api %s %s: %s" % (method, path, error))
    if done.returncode != 0:
        raise GitHubError("gh api %s %s: %s" % (method, path, (done.stderr or done.stdout).strip()))
    return json.loads(done.stdout) if done.stdout.strip() else None


def open_pulls(root, intent_id, api):
    """[(change ID, pull request)] of the open pull requests of the intent, bottom first."""
    found = []
    for change_id in pdlc.changes_in(pdlc.newest_intent_text(root, intent_id)):
        status, text, _ = pdlc.change_record(root, change_id)
        if status in ("merged", "cancelled"):
            continue
        branch = pdlclib.field(text, "Branch")
        if status == "planned" or not branch or branch == "none":
            break
        pulls = api("GET", "%s/pulls?head={owner}:%s&state=all" % (REPO, quote(branch, safe="/")))
        if not pulls:
            break
        pull = pulls[0]
        if pull.get("state") == "open" and not pull.get("merged_at"):
            found.append((change_id, pull))
    return found


def stack_holding(api, number):
    """The open stack that holds the pull request `number`, or None."""
    stacks = api("GET", "%s/stacks?pull_request=%d" % (REPO, number)) or []
    return next((s for s in stacks if s.get("open", True)), None)


def members(stack):
    return [p["number"] for p in stack.get("pull_requests", []) if p.get("state", "open") == "open"]


def stack(root, intent_id, api=gh_api):
    """Make or grow the stack of the intent. Returns the lines to print."""
    numbers = [pull["number"] for _, pull in open_pulls(root, intent_id, api)]
    if len(numbers) < 2:
        return ["%s: one pull request or none; a stack needs two" % intent_id]
    held = stack_holding(api, numbers[0])
    if held is None:
        made = api("POST", REPO + "/stacks", {"pull_requests": numbers})
        return ["%s: stack %s made: %s" % (intent_id, made.get("number"), listing(numbers))]
    have = members(held)
    if have != numbers[:len(have)]:
        raise Problem("%s: stack %s holds %s, not the bottom of %s. Change the stack on GitHub, then run this again"
                      % (intent_id, held["number"], listing(have), listing(numbers)))
    new = numbers[len(have):]
    if not new:
        return ["%s: stack %s is complete: %s" % (intent_id, held["number"], listing(numbers))]
    api("POST", "%s/stacks/%d/add" % (REPO, held["number"]), {"pull_requests": new})
    return ["%s: stack %s grew at the top: %s" % (intent_id, held["number"], listing(numbers))]


def merge_check(root, change_id):
    """(passed, output) of check_merge.py for one change."""
    done = subprocess.run([sys.executable, str(HERE / "check_merge.py"), change_id], cwd=str(root),
                          capture_output=True, text=True)
    return done.returncode == 0, (done.stdout + done.stderr).strip()


def queue(root, intent_id, api=gh_api, gate=merge_check):
    """Add the complete stack of the intent to the merge queue. Returns the lines to print."""
    pulls = open_pulls(root, intent_id, api)
    numbers = [pull["number"] for _, pull in pulls]
    held = stack_holding(api, numbers[0]) if len(numbers) > 1 else None
    if held is None or members(held) != numbers:
        raise Problem("%s: no stack holds exactly %s. Run native_stack.py stack %s first"
                      % (intent_id, listing(numbers) or "a pull request", intent_id))
    failed = []
    for change_id, _ in pulls:
        passed, output = gate(root, change_id)
        if not passed:
            failed.append(output or "%s: the merge check failed" % change_id)
    if failed:
        raise Problem(*failed)
    top = pulls[-1][1]
    answer = api("PUT", "%s/pulls/%d/merge-async" % (REPO, top["number"]),
                 {"merge_action": "merge_queue", "sha": top["head"]["sha"]}) or {}
    message = (answer.get("details") or {}).get("message", "")
    if answer.get("status") == "failed":
        raise Problem("%s: the merge queue refused pull request %d: %s" % (intent_id, top["number"], message))
    return ["%s: stack %s %s through pull request %d. %s" % (
        intent_id, held["number"], answer.get("status", "sent"), top["number"], message)]


def listing(numbers):
    return ", ".join("#%d" % n for n in numbers)


def main(argv=None):
    parser = argparse.ArgumentParser(description="The GitHub calls of the delivery mode native-stack.")
    parser.add_argument("command", choices=("stack", "queue"))
    parser.add_argument("intent", help="IN-xxxx")
    args = parser.parse_args(argv)
    if not args.intent.startswith("IN-"):
        print("native_stack.py: the ID must be IN-xxxx", file=sys.stderr)
        return 2
    try:
        root = pdlc.project()
        lines = (stack if args.command == "stack" else queue)(root, args.intent)
    except Problem as problem:
        print("\n".join(problem.lines))
        return 1
    except (GitHubError, pdlc.GitError) as error:
        print("native_stack.py: %s" % error, file=sys.stderr)
        return 3
    except pdlc.NotProject as error:
        print("native_stack.py: %s" % error, file=sys.stderr)
        return 4
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
