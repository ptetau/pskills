#!/usr/bin/env python3
"""The fixtures of the slice-run eval suite.

Usage: fixture.py prepare NAME --dest DIR [--policy KEY=VALUE ...]
       fixture.py report NAME --dest DIR --plugin PLUGIN

NAME is tally (two standard slices) or ledger (one hard slice, then one standard slice).
"prepare" copies fixtures/NAME to DIR as a git project. The spec is ratified, the slices are planned,
and the domain is mapped, so `slice.py next` prints `build S1`. Each --policy goes into
slice/workflow.json, for example --policy review=final --policy roles=hard-only. The commit of
this state has the tag `start`.
"report" prints the facts that the rubric of suite.json scores: what `slice.py next` prints, the
commits after `start` and the number for each slice, the tests of the run, the held-out tests of
fixtures/holdout/NAME (the run never sees them), the review files, and the diff of the run.
Python 3.9 or later, standard library only.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = ("tally", "ledger")


def run(args, cwd, **more):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, **more)


def git(dest, *args):
    done = run(["git", *args], dest)
    if done.returncode:
        sys.exit("git %s failed: %s" % (args[0], done.stderr.strip()))
    return done.stdout


def prepare(name, dest, policies):
    if dest.exists():
        sys.exit("%s exists: give a new folder" % dest)
    shutil.copytree(HERE / "fixtures" / name, dest)
    policy = {}
    for item in policies:
        key, _, value = item.partition("=")
        if not key or not value:
            sys.exit("a policy is KEY=VALUE, not %r" % item)
        policy[key] = int(value) if value.isdigit() else value
    if policy:
        (dest / "slice" / "workflow.json").write_text(
            json.dumps({"schema": "pskills-workflow/1", "policy": policy}, indent=2) + "\n", encoding="utf-8")
    for folder in ("src", "tests"):
        (dest / folder).mkdir()
        (dest / folder / ".gitkeep").write_text("", encoding="utf-8")
    git(dest, "init", "-q")
    git(dest, "config", "user.email", "eval@example.com")
    git(dest, "config", "user.name", "Eval")
    git(dest, "config", "commit.gpgsign", "false")
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", "The fixture %s" % name)
    git(dest, "tag", "start")
    print("prepared %s in %s with the policy %s" % (name, dest, json.dumps(policy, sort_keys=True) if policy else "default"))
    return 0


def section(title, text):
    print("## %s\n\n%s\n" % (title, text.strip() or "(nothing)"))


def report(name, dest, plugin):
    script = [sys.executable, str(Path(plugin).resolve() / "bin" / "slice.py"), "--root", str(dest)]
    override = dest / "slice" / "workflow.json"
    section("Policy", override.read_text(encoding="utf-8") if override.exists() else "default")
    section("slice.py next", run(script + ["next"], dest).stdout)
    section("slice.py status", run(script + ["status"], dest).stdout)
    section("Commits after start", git(dest, "log", "--reverse", "--format=%h %s%n%(trailers:only,unfold)", "start..HEAD"))
    done = run(script + ["outcomes"], dest)
    section("Commits for each slice", done.stdout + done.stderr)
    section("Files not committed", git(dest, "status", "--porcelain"))
    env = {**os.environ, "PYTHONPATH": str(dest / "src"), "PYTHONDONTWRITEBYTECODE": "1"}
    own = run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], dest, env=env)
    section("Tests of the run (exit %d)" % own.returncode, own.stderr[-6000:])
    held = run([sys.executable, "-m", "unittest", "discover", "-s", str(HERE / "fixtures" / "holdout" / name), "-v"],
               dest, env=env)
    section("Held-out tests (exit %d)" % held.returncode, held.stderr[-6000:])
    reviews = sorted((dest / "slice").glob("*/review/*.md"))
    section("Review files", "\n\n".join("### %s\n\n%s" % (p.relative_to(dest), p.read_text(encoding="utf-8").strip())
                                        for p in reviews))
    section("Diff of the run", git(dest, "diff", "start", "--", "src", "tests")[-30000:])
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="The fixtures of the slice-run eval suite.")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("prepare", "report"):
        part = sub.add_parser(command)
        part.add_argument("name", choices=NAMES)
        part.add_argument("--dest", required=True)
        if command == "prepare":
            part.add_argument("--policy", action="append", default=[], metavar="KEY=VALUE")
        else:
            part.add_argument("--plugin", required=True)
    args = parser.parse_args(argv)
    dest = Path(args.dest).resolve()
    if args.command == "prepare":
        return prepare(args.name, dest, args.policy)
    return report(args.name, dest, args.plugin)


if __name__ == "__main__":
    sys.exit(main())
