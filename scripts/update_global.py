#!/usr/bin/env python3
"""Update the global copies of the pskills skills, and keep each local edit.

Copies each skill of this checkout (skills/<name>/) to the global skill folder
(~/.claude/skills), and updates each installed pskills plugin with the `claude` CLI.

A manifest (.pskills-manifest.json in the skill folder) records the hash of each file that
the script installed. The script uses the manifest to keep your changes:

  - A file that you did not change gets the repo version.
  - A file that you changed stays, and the report says "kept". Use --force to replace it.
  - A file with no manifest entry gets the repo version only if git knows its content,
    because then the file is an old copy and not an edit.
  - A skill folder that you deleted is not installed again.
  - A file that the repo removed is deleted only if you did not change it.

The eval, perf and __pycache__ folders are not copied.

Usage:
  update_global.py                      update from this checkout
  update_global.py --pull               first pull master (only if the checkout is on master)
  update_global.py --dry-run            report only
  update_global.py --force quiz argue   replace the local edits of these skills
  update_global.py --install-schedule   run the update each morning (see --at)
  update_global.py --uninstall-schedule

--install-schedule clones the repo to ~/.pskills/repo, so the daily job does not touch your
working checkout. The job is a crontab line (Linux), a launchd agent (macOS), or a
scheduled task (Windows). The job writes its report to ~/.pskills/update.log.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/ptetau/pskills"
EXCLUDE_DIRS = {"eval", "perf", "__pycache__"}
EXCLUDE_FILES = {".DS_Store"}
MANIFEST = ".pskills-manifest.json"
MARKER = "pskills-update"
LABEL = "com.pskills.update"


def blob_sha(path):
    """The git blob hash of a file, or None if the file does not exist."""
    try:
        data = Path(path).read_bytes()
    except FileNotFoundError:
        return None
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def known_to_git(root, sha):
    """True if the repo holds a blob with this hash: the content came from the repo."""
    try:
        return git(root, "cat-file", "-e", sha).returncode == 0
    except OSError:
        return False


def skill_files(skill_dir):
    """The files of one skill that an install copies, as sorted relative paths."""
    out = []
    for path in sorted(skill_dir.rglob("*")):
        rel = path.relative_to(skill_dir)
        if not path.is_file() or path.name in EXCLUDE_FILES or path.suffix == ".pyc":
            continue
        if EXCLUDE_DIRS.intersection(rel.parts[:-1]):
            continue
        out.append(rel)
    return out


def sync(root, dest, dry_run=False, force=(), add_new=True):
    """Bring dest up to date with root/skills. Return a list of (action, key, note).

    add_new=False leaves a skill alone when dest does not have its folder. Use it when the
    pskills plugin already supplies the standalone skills.
    """
    root, dest = Path(root), Path(dest)
    manifest_path = dest / MANIFEST
    try:
        files = json.loads(manifest_path.read_text())["files"]
    except (FileNotFoundError, ValueError, KeyError):
        files = {}
    report = []

    def copy(src, dst):
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    for skill_md in sorted((root / "skills").glob("*/SKILL.md")):
        skill = skill_md.parent
        name = skill.name
        target = dest / name
        if not target.exists() and name not in force:
            if any(key.startswith(name + "/") for key in files):
                report.append(("kept", name + "/", "you deleted this skill"))
                continue
            if not add_new:
                continue
        for rel in skill_files(skill):
            key = f"{name}/{rel.as_posix()}"
            src, dst = skill / rel, target / rel
            theirs, mine, base = blob_sha(src), blob_sha(dst), files.get(key)
            if mine == theirs:
                files[key] = theirs
            elif mine is None:
                copy(src, dst)
                files[key] = theirs
                report.append(("new", key, ""))
            elif mine == base or name in force or (base is None and known_to_git(root, mine)):
                copy(src, dst)
                files[key] = theirs
                report.append(("updated", key, ""))
            else:
                changed = base is not None and base != theirs
                report.append(("kept", key, "local edit; the repo also changed" if changed
                               else "local edit"))

    for key in sorted(files):
        name, _, rel = key.partition("/")
        src = root / "skills" / name / rel
        if src.is_file() and Path(rel) in skill_files(root / "skills" / name):
            continue
        dst = dest / key
        mine = blob_sha(dst)
        if mine is not None and mine != files[key] and name not in force:
            report.append(("kept", key, "local edit; the repo removed this file"))
            continue
        if mine is not None:
            if not dry_run:
                dst.unlink()
            report.append(("deleted", key, ""))
        del files[key]

    if not dry_run and (files or manifest_path.exists()):
        dest.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps({"files": files}, indent=1, sort_keys=True) + "\n")
    return report


def claude_home():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def installed_plugins():
    """The installed plugins of the pskills marketplace, as {name: version}."""
    try:
        data = json.loads((claude_home() / "plugins" / "installed_plugins.json").read_text())
    except (FileNotFoundError, ValueError):
        return {}
    return {key: (entries[0].get("version", "?") if entries else "?")
            for key, entries in data.get("plugins", {}).items() if key.endswith("@pskills")}


def update_plugins(dry_run=False):
    """Update each installed pskills plugin. Return report lines."""
    before = installed_plugins()
    if not before:
        return []
    if not shutil.which("claude"):
        return [("plugin", "-", "the claude CLI is not on the PATH; no plugin update")]
    if dry_run:
        return [("plugin", key, f"{version} (dry run)") for key, version in before.items()]
    subprocess.run(["claude", "plugin", "marketplace", "update", "pskills"], capture_output=True)
    report = []
    for key in before:
        done = subprocess.run(["claude", "plugin", "update", key], capture_output=True, text=True)
        after = installed_plugins().get(key, "?")
        if done.returncode != 0:
            report.append(("plugin", key, "update failed: " + done.stderr.strip()[-200:]))
        elif after != before[key]:
            report.append(("plugin", key, f"{before[key]} -> {after}"))
    return report


def pull(root):
    """Fast-forward master. Return (HEAD changed, message)."""
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch != "master":
        return False, f"the checkout is on '{branch}', not master; no pull"
    old = git(root, "rev-parse", "HEAD").stdout.strip()
    done = git(root, "pull", "-q", "--ff-only", "origin", "master")
    if done.returncode != 0:
        return False, "the pull failed; the update uses the current checkout: " \
            + done.stderr.strip()[-200:]
    return git(root, "rev-parse", "HEAD").stdout.strip() != old, ""


# The daily job

def cron_line(hour, minute, cmd, log, path):
    quoted = " ".join(f'"{part}"' for part in cmd)
    return f'{minute} {hour} * * * PATH="{path}" {quoted} >> "{log}" 2>&1 # {MARKER}'


def launchd_plist(hour, minute, cmd, log, path):
    args = "".join(f"<string>{part}</string>" for part in cmd)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{LABEL}</string>
<key>ProgramArguments</key><array>{args}</array>
<key>StartCalendarInterval</key><dict>
<key>Hour</key><integer>{hour}</integer><key>Minute</key><integer>{minute}</integer></dict>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>{path}</string></dict>
<key>StandardOutPath</key><string>{log}</string>
<key>StandardErrorPath</key><string>{log}</string>
</dict></plist>
"""


def schtasks_args(hour, minute, cmd, log):
    run = " ".join(f'"{part}"' for part in cmd)
    return ["schtasks", "/Create", "/F", "/SC", "DAILY", "/TN", MARKER,
            "/ST", f"{hour:02d}:{minute:02d}", "/TR", f'cmd /c {run} >> "{log}" 2>&1']


def crontab_without_job():
    current = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    lines = current.stdout.splitlines() if current.returncode == 0 else []
    return [line for line in lines if not line.rstrip().endswith("# " + MARKER)]


def write_crontab(lines):
    subprocess.run(["crontab", "-"], input="\n".join(lines) + "\n", text=True, check=True)


def plist_path():
    return Path.home() / "Library" / "LaunchAgents" / (LABEL + ".plist")


def install_schedule(at):
    hour, minute = (int(part) for part in at.split(":"))
    state = Path.home() / ".pskills"
    cache, log = state / "repo", state / "update.log"
    state.mkdir(exist_ok=True)
    if not (cache / ".git").exists():
        url = git(ROOT, "remote", "get-url", "origin").stdout.strip() or REPO_URL
        subprocess.run(["git", "clone", "-q", "--branch", "master", url, str(cache)], check=True)
    cmd = [sys.executable, str(cache / "scripts" / "update_global.py"), "--pull"]
    path = os.environ.get("PATH", "")
    if sys.platform == "darwin":
        plist = plist_path()
        plist.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
        plist.write_text(launchd_plist(hour, minute, cmd, log, path))
        subprocess.run(["launchctl", "load", "-w", str(plist)], check=True)
    elif sys.platform == "win32":
        subprocess.run(schtasks_args(hour, minute, cmd, log), check=True)
    else:
        write_crontab(crontab_without_job() + [cron_line(hour, minute, cmd, log, path)])
    print(f"The update runs each day at {hour:02d}:{minute:02d}. Report: {log}")


def uninstall_schedule():
    if sys.platform == "darwin":
        subprocess.run(["launchctl", "unload", str(plist_path())], capture_output=True)
        plist_path().unlink(missing_ok=True)
    elif sys.platform == "win32":
        subprocess.run(["schtasks", "/Delete", "/F", "/TN", MARKER], capture_output=True)
    else:
        write_crontab(crontab_without_job())
    print("The daily update is removed. ~/.pskills stays.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--dest", type=Path, help="the skill folder (default ~/.claude/skills)")
    parser.add_argument("--pull", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", nargs="+", default=[], metavar="SKILL")
    parser.add_argument("--no-plugins", action="store_true")
    parser.add_argument("--install-schedule", action="store_true")
    parser.add_argument("--uninstall-schedule", action="store_true")
    parser.add_argument("--at", default="07:00", metavar="HH:MM")
    parser.add_argument("--pulled", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.uninstall_schedule:
        return uninstall_schedule()
    if args.install_schedule:
        return install_schedule(args.at)
    if args.pull and not args.pulled:
        changed, message = pull(ROOT)
        if message:
            print("note     " + message)
        if changed:  # run the new version of this script
            os.execv(sys.executable, [sys.executable, __file__, *sys.argv[1:], "--pulled"])

    head = git(ROOT, "rev-parse", "--short", "HEAD").stdout.strip() or "?"
    print(f"pskills update from {ROOT} at {head}" + (" (dry run)" if args.dry_run else ""))
    dest = args.dest or claude_home() / "skills"
    report = sync(ROOT, dest, args.dry_run, set(args.force),
                  add_new="pskills@pskills" not in installed_plugins())
    if not args.no_plugins:
        report += update_plugins(args.dry_run)
    for action, key, note in report:
        print(f"{action:<8} {key}" + (f"  ({note})" if note else ""))
    counts = {name: sum(1 for row in report if row[0] == name)
              for name in ("new", "updated", "deleted", "kept")}
    print("Summary: " + ", ".join(f"{count} {name}" for name, count in counts.items()) + ".")
    if counts["kept"]:
        print("To replace a kept file with the repo version: --force <skill>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
