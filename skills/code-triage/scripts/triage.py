#!/usr/bin/env python3
"""code-triage: keep a short backlog of GitHub issues for the worst code of a repository.

Usage:
  triage.py candidates --repo OWNER/NAME [--root DIR] [--backlog 5] [--floor 15] [--include-tests]
  triage.py file --repo OWNER/NAME DRAFTS.json [--dry-run]

`candidates` scores the checkout in DIR with codescore, reads the issues with the label
`code-health`, and prints JSON: the free slots (backlog minus open issues) and, worst first, up to
twice that many functions that have no open issue, no "not planned" issue, and no line in the
triage log. `file` creates one issue for each draft, and adds each rejected candidate to the
triage log issue. The drafts format is in references/drafts.md.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

LABEL = "code-health"
LOG_LABEL = "code-health-log"
LOG_TITLE = "Code health triage log"
MARKER = re.compile(r"<!-- code-triage: (.+?) -->")
METRICS = ["cognitive", "nesting", "npath", "cyclomatic", "lines", "exits", "params", "fan_in", "fan_out"]
GENERATED = re.compile(r"(\.g\.cs|\.designer\.cs|_pb2\.py|\.generated\.\w+)$|(^|/)(obj|bin|migrations|vendor)/", re.I)
TEST_PATH = re.compile(r"(?i:(^|/)tests?(/|$)|(^|/)test_[^/]*\.py$|_test\.py$|\.tests?/)|(^|/|[a-z0-9])Tests?\.cs$")
ISSUE_METRICS = ["cognitive", "nesting", "cyclomatic", "npath", "lines", "params"]
CODESCORE = Path(__file__).resolve().parents[2] / "codescore" / "scripts" / "codescore.py"


class UsageError(Exception):
    pass


def gh(*args, payload=None):
    """Call the GitHub REST API through `gh api`. Return the parsed JSON."""
    cmd = ["gh", "api", *args]
    if payload is not None:
        cmd += ["--input", "-"]
    r = subprocess.run(cmd, input=json.dumps(payload) if payload is not None else None, capture_output=True, text=True)
    if r.returncode:
        raise UsageError(f"gh api {' '.join(args)}: {(r.stderr or r.stdout).strip()[:300]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def key(file, name):
    return f"{file}::{name}"


def issues(repo, label):
    """Each issue (not pull request) with label, open and closed."""
    out, page = [], 1
    while True:
        batch = gh(f"repos/{repo}/issues?labels={label}&state=all&per_page=100&page={page}")
        out += [i for i in batch if "pull_request" not in i]
        if len(batch) < 100:
            return out
        page += 1


def known(repo):
    """The functions that the backlog already covers: open, not planned, completed, and logged."""
    state = {"open": {}, "not_planned": {}, "completed": {}, "logged": set(), "log_issue": None}
    for i in issues(repo, LABEL):
        for m in MARKER.findall(i.get("body") or ""):
            bucket = "open" if i["state"] == "open" else "not_planned" if i.get("state_reason") == "not_planned" else "completed"
            state[bucket][m] = i["number"]
    for i in issues(repo, LOG_LABEL):
        if i["state"] == "open":
            state["log_issue"] = state["log_issue"] or i["number"]
            state["logged"] |= set(MARKER.findall(i.get("body") or ""))
    return state


def score(root):
    r = subprocess.run([sys.executable, str(CODESCORE), "score", "--all", "--format", "json"],
                       cwd=root, capture_output=True, text=True)
    if r.returncode not in (0, 1):
        raise UsageError(f"codescore failed: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout)


def head(root):
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or None


def rank(functions, floor, include_tests, skip):
    """The functions at or over the floor, worst first, without tests, generated code, or skip."""
    keep = [f for f in functions
            if f["cognitive"] >= floor and key(f["file"], f["name"]) not in skip
            and not GENERATED.search(f["file"]) and (include_tests or not TEST_PATH.search(f["file"]))]
    return sorted(keep, key=lambda f: (-f["cognitive"], -f["nesting"], -f["lines"], f["file"], f["line"]))


def cmd_candidates(args):
    state = known(args.repo)
    report = score(args.root)
    slots = max(0, args.backlog - len(state["open"]))
    skip = set(state["open"]) | set(state["not_planned"]) | state["logged"]
    ranked = rank(report["functions"], args.floor, args.include_tests, skip)
    out = {"repo": args.repo, "commit": head(args.root), "backlog": args.backlog, "open": len(state["open"]),
           "slots": slots, "floor": args.floor,
           "candidates": [{"file": f["file"], "name": f["name"], "line": f["line"], "end_line": f["end_line"],
                           "metrics": {m: f[m] for m in METRICS}, "fixed_before": state["completed"].get(key(f["file"], f["name"]))}
                          for f in ranked[:slots * 2]],
           "over_floor": len(ranked), "not_scored": report["unsupported"], "not_parsed": report["errors"]}
    print(json.dumps(out, indent=2))
    return 0


def short_num(v):
    return f"{v:.1e}" if v >= 1_000_000 else f"{v:,}"


def permalink(repo, commit, d):
    ref = commit or "HEAD"
    return f"https://github.com/{repo}/blob/{ref}/{d['file']}#L{d['line']}-L{d['end_line']}"


def issue_body(repo, commit, d):
    m = d.get("metrics", {})
    cols = [c for c in ISSUE_METRICS if c in m]
    lines = [f"**Where:** [`{d['file']}:{d['line']}-{d['end_line']}`]({permalink(repo, commit, d)}) · `{d['name']}`", "",
             "**Why it is hard to read**", ""]
    lines += [f"- {p}" for p in d["problem"]]
    lines += ["", "**Suggested fix**", "", d["fix"], "", "**Done when**", "",
              "- The behaviour does not change: the tests pass.",
              "- A reader can follow the function in one pass. Do not split it only to lower a number.", ""]
    if cols:
        lines += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols), "| " + " | ".join(short_num(m[c]) for c in cols) + " |", ""]
    if d.get("fixed_before"):
        lines += [f"An earlier issue for this function, #{d['fixed_before']}, is closed, but the function is still among the worst.", ""]
    lines += [f"<!-- code-triage: {key(d['file'], d['name'])} -->",
              '_Filed by the code-triage loop (codescore metrics, read by an agent). Close it as "not planned" to keep it out of the backlog._']
    return "\n".join(lines)


def log_line(r):
    return f"- `{r['name']}` in `{r['file']}`: {r['reason']} <!-- code-triage: {key(r['file'], r['name'])} -->"


def check_drafts(drafts):
    for d in drafts.get("issues", []):
        missing = [k for k in ("file", "name", "line", "end_line", "title", "problem", "fix") if not d.get(k)]
        if missing:
            raise UsageError(f"draft {d.get('name')!r} has no {', '.join(missing)} (references/drafts.md)")
        if not isinstance(d["problem"], list):
            raise UsageError(f"draft {d['name']!r}: \"problem\" is a list of sentences")
    for r in drafts.get("rejected", []):
        if not all(r.get(k) for k in ("file", "name", "reason")):
            raise UsageError("each rejected candidate has a file, a name and a reason")


def ensure_labels(repo):
    have = {lbl["name"] for lbl in gh(f"repos/{repo}/labels?per_page=100")}
    for name, color, text in ((LABEL, "d93f0b", "Code that is hard to read, found by the code-triage loop"),
                              (LOG_LABEL, "bfd4f2", "The log of the code-triage loop")):
        if name not in have:
            gh(f"repos/{repo}/labels", "-X", "POST", payload={"name": name, "color": color, "description": text})


def cmd_file(args):
    drafts = json.loads(Path(args.drafts).read_text(encoding="utf-8"))
    check_drafts(drafts)
    commit = drafts.get("commit")
    new, rejected = drafts.get("issues", []), drafts.get("rejected", [])
    if args.dry_run:
        for d in new:
            print(f"--- issue: {d['title']}\n{issue_body(args.repo, commit, d)}\n")
        for r in rejected:
            print(f"--- log: {log_line(r)}")
        print(f"dry run · {len(new)} issues · {len(rejected)} log lines · nothing filed")
        return 0
    ensure_labels(args.repo)
    state = known(args.repo)
    filed = []
    for d in new:
        k = key(d["file"], d["name"])
        if k in state["open"]:
            print(f"skipped: {k} already has #{state['open'][k]}")
            continue
        i = gh(f"repos/{args.repo}/issues", "-X", "POST",
               payload={"title": d["title"], "body": issue_body(args.repo, commit, d), "labels": [LABEL]})
        filed.append(i["number"])
        print(f"filed #{i['number']}: {d['title']}")
    if rejected:
        add_to_log(args.repo, state, rejected)
    print(f"filed {len(filed)} issues · logged {len(rejected)} rejected candidates")
    return 0


def add_to_log(repo, state, rejected):
    lines = [log_line(r) for r in rejected if key(r["file"], r["name"]) not in state["logged"]]
    if not lines:
        return
    if state["log_issue"] is None:
        body = ("The code-triage loop read these functions and did not file an issue. It skips them in later runs. "
                "Delete a line to let the loop read that function again.\n\n" + "\n".join(lines))
        gh(f"repos/{repo}/issues", "-X", "POST", payload={"title": LOG_TITLE, "body": body, "labels": [LOG_LABEL]})
        return
    old = gh(f"repos/{repo}/issues/{state['log_issue']}")["body"] or ""
    gh(f"repos/{repo}/issues/{state['log_issue']}", "-X", "PATCH", payload={"body": old.rstrip() + "\n" + "\n".join(lines)})


def main(argv=None):
    ap = argparse.ArgumentParser(prog="triage", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("candidates", help="rank the functions that need an issue")
    c.add_argument("--repo", required=True, help="OWNER/NAME on GitHub")
    c.add_argument("--root", default=".", help="the checkout to score (default: the current folder)")
    c.add_argument("--backlog", type=int, default=5, help="the number of open issues to keep (default 5)")
    c.add_argument("--floor", type=int, default=15, help="the lowest cognitive score to consider (default 15)")
    c.add_argument("--include-tests", action="store_true", help="also rank test code")
    f = sub.add_parser("file", help="create the issues of a drafts file")
    f.add_argument("--repo", required=True)
    f.add_argument("drafts")
    f.add_argument("--dry-run", action="store_true", help="print the issues; file nothing")
    args = ap.parse_args(argv)
    try:
        return cmd_candidates(args) if args.cmd == "candidates" else cmd_file(args)
    except UsageError as e:
        print(f"triage error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
