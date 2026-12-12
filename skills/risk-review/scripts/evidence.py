#!/usr/bin/env python3
"""Measure the test facts of a change: the tests at the base and at the head, and the coverage
that the base tests give to the lines that the change touches.

Usage: evidence.py --base SHA --head SHA [--repo DIR] [--cmd TEST] [--coverage-cmd COVER]
                   [--timeout SECONDS] [--out EVIDENCE.json]

TEST is a shell command that exits 0 when the tests pass, for example "pytest -q". The script
runs TEST in a clean worktree of the base commit, and then of the head commit.
COVER is a shell command that writes `coverage.json` in the format of coverage.py, for example
"coverage run -m pytest -q && coverage json". The script runs COVER at the base only. A
refactoring is safe when tests ran the old lines before the change, so the base is what counts.

Without --cmd, each value is "not measured". The script does not guess a test command.

Output: {"base": "pass"|"fail"|"not measured", "head": ..., "coverage": "83%"|"not measured",
         "covered_lines": N, "changed_lines": N, "files": {PATH: {"covered": N, "changed": N}},
         "cmd": TEST, "notes": [TEXT, ...]}
Exit 0: done, also when a test fails. Exit 2: usage error, or git cannot make a worktree.

Caution: Run this script only where the code of the change can do no damage. The script runs
the code of a pull request. In GitHub Actions, give the job no secret and a read-only token.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diffs  # noqa: E402

NOT = "not measured"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo)] + list(args), capture_output=True, text=True)


def run(cmd, cwd, timeout):
    """"pass", "fail", or "not measured" (the command did not finish), and a note or None."""
    try:
        done = subprocess.run(cmd, shell=True, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return NOT, "`%s` did not finish in %d seconds" % (cmd, timeout)
    return ("pass" if done.returncode == 0 else "fail"), None


def coverage_of(report, files):
    """Coverage of the old-side changed lines. `report` is a coverage.py JSON object.

    Only lines that the report knows as code count: executed or missing. A changed comment
    or blank line is not in the count. Returns (covered, changed, {path: {...}}).
    """
    covered = changed = 0
    per_file = {}
    known = report.get("files", {})
    for path, fd in files.items():
        entry = known.get(fd.old_path or path) or known.get(path)
        if not entry or not fd.old:
            continue
        executed, missing = set(entry.get("executed_lines", [])), set(entry.get("missing_lines", []))
        lines = set(fd.old) & (executed | missing)
        if not lines:
            continue
        hit = len(lines & executed)
        per_file[path] = {"covered": hit, "changed": len(lines)}
        covered += hit
        changed += len(lines)
    return covered, changed, per_file


def measure(repo, base, head, cmd=None, coverage_cmd=None, timeout=1800):
    out = {"base": NOT, "head": NOT, "coverage": NOT, "covered_lines": 0, "changed_lines": 0,
           "files": {}, "cmd": cmd or "", "notes": []}
    if not cmd:
        out["notes"].append("no test command was given")
        return out
    with tempfile.TemporaryDirectory(prefix="risk-review-") as tmp:
        trees = {}
        for name, sha in (("base", base), ("head", head)):
            tree = Path(tmp) / name
            made = git(repo, "worktree", "add", "--detach", "--force", str(tree), sha)
            if made.returncode != 0:
                raise RuntimeError("git cannot make a worktree of %s: %s" % (sha, made.stderr.strip()))
            trees[name] = tree
        try:
            for name in ("base", "head"):
                out[name], note = run(cmd, trees[name], timeout)
                if note:
                    out["notes"].append("%s: %s" % (name, note))
            if coverage_cmd:
                run(coverage_cmd, trees["base"], timeout)
                report = trees["base"] / "coverage.json"
                diff = git(repo, "diff", "%s...%s" % (base, head)).stdout
                if report.is_file():
                    covered, changed, per_file = coverage_of(json.loads(report.read_text(encoding="utf-8")), diffs.parse(diff))
                    out.update(covered_lines=covered, changed_lines=changed, files=per_file)
                    if changed:
                        out["coverage"] = "%d%%" % (100 * covered // changed)
                    else:
                        out["notes"].append("the coverage report knows no changed line")
                else:
                    out["notes"].append("the coverage command wrote no coverage.json")
        finally:
            for tree in trees.values():
                git(repo, "worktree", "remove", "--force", str(tree))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--cmd")
    parser.add_argument("--coverage-cmd")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        result = measure(args.repo, args.base, args.head, args.cmd, args.coverage_cmd, args.timeout)
    except RuntimeError as error:
        print(error, file=sys.stderr)
        return 2
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
