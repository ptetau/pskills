#!/usr/bin/env python3
"""Tests for update_global.py. Run: python3 scripts/test_update_global.py"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import update_global as ug  # noqa: E402


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


class SyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.root, self.dest = base / "repo", base / "home" / "skills"
        (self.root / "skills").mkdir(parents=True)
        git(self.root, "init", "-q", "-b", "master")
        self.put("quiz/SKILL.md", "quiz v1\n")
        self.put("quiz/references/a.md", "a v1\n")
        self.put("argue/SKILL.md", "argue v1\n")
        self.commit()

    def tearDown(self):
        self.tmp.cleanup()

    def put(self, rel, text):
        path = self.root / "skills" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "x")

    def sync(self, **kw):
        return ug.sync(self.root, self.dest, **kw)

    def actions(self, report):
        return {key: action for action, key, _ in report}

    def test_first_run_installs_each_file(self):
        report = self.sync()
        self.assertEqual(set(self.actions(report).values()), {"new"})
        self.assertEqual((self.dest / "quiz/references/a.md").read_text(), "a v1\n")
        self.assertEqual(len(json.loads((self.dest / ug.MANIFEST).read_text())["files"]), 3)

    def test_second_run_changes_nothing(self):
        self.sync()
        self.assertEqual(self.sync(), [])

    def test_unchanged_file_gets_the_repo_version(self):
        self.sync()
        self.put("quiz/SKILL.md", "quiz v2\n")
        self.assertEqual(self.actions(self.sync()), {"quiz/SKILL.md": "updated"})
        self.assertEqual((self.dest / "quiz/SKILL.md").read_text(), "quiz v2\n")

    def test_local_edit_stays(self):
        self.sync()
        (self.dest / "quiz/SKILL.md").write_text("my edit\n")
        self.put("quiz/SKILL.md", "quiz v2\n")
        self.put("quiz/references/a.md", "a v2\n")
        for _ in range(2):  # the edit also stays on each later run
            report = self.sync()
            self.assertEqual(self.actions(report)["quiz/SKILL.md"], "kept")
            self.assertEqual((self.dest / "quiz/SKILL.md").read_text(), "my edit\n")
        self.assertEqual((self.dest / "quiz/references/a.md").read_text(), "a v2\n")

    def test_force_replaces_a_local_edit(self):
        self.sync()
        (self.dest / "quiz/SKILL.md").write_text("my edit\n")
        self.sync(force={"quiz"})
        self.assertEqual((self.dest / "quiz/SKILL.md").read_text(), "quiz v1\n")

    def test_old_copy_with_no_manifest_is_updated(self):
        (self.dest / "quiz").mkdir(parents=True)
        (self.dest / "quiz/SKILL.md").write_text("quiz v1\n")  # git knows this content
        self.put("quiz/SKILL.md", "quiz v2\n")
        self.commit()
        self.assertEqual(self.actions(self.sync())["quiz/SKILL.md"], "updated")

    def test_edit_with_no_manifest_stays(self):
        (self.dest / "quiz").mkdir(parents=True)
        (self.dest / "quiz/SKILL.md").write_text("never in git\n")
        self.assertEqual(self.actions(self.sync())["quiz/SKILL.md"], "kept")
        self.assertEqual((self.dest / "quiz/SKILL.md").read_text(), "never in git\n")

    def test_deleted_skill_is_not_installed_again(self):
        self.sync()
        import shutil
        shutil.rmtree(self.dest / "argue")
        self.assertEqual(self.actions(self.sync()), {"argue/": "kept"})
        self.assertFalse((self.dest / "argue").exists())
        self.sync(force={"argue"})
        self.assertTrue((self.dest / "argue/SKILL.md").exists())

    def test_file_removed_from_the_repo(self):
        self.put("quiz/b.md", "b\n")
        self.sync()
        (self.dest / "quiz/b.md").write_text("my edit\n")
        (self.root / "skills/quiz/b.md").unlink()
        (self.root / "skills/quiz/references/a.md").unlink()
        actions = self.actions(self.sync())
        self.assertEqual(actions, {"quiz/b.md": "kept", "quiz/references/a.md": "deleted"})
        self.assertTrue((self.dest / "quiz/b.md").exists())
        self.assertFalse((self.dest / "quiz/references/a.md").exists())

    def test_other_local_files_stay(self):
        (self.dest / "mine").mkdir(parents=True)
        (self.dest / "mine/SKILL.md").write_text("mine\n")
        self.sync()
        self.assertEqual((self.dest / "mine/SKILL.md").read_text(), "mine\n")

    def test_eval_and_perf_folders_are_not_copied(self):
        self.put("quiz/eval/suite.json", "{}")
        self.put("quiz/perf/x.txt", "x")
        self.put("quiz/scripts/__pycache__/x.pyc", "x")
        self.sync()
        self.assertFalse((self.dest / "quiz/eval").exists())
        self.assertFalse((self.dest / "quiz/perf").exists())
        self.assertFalse((self.dest / "quiz/scripts").exists())

    def test_dry_run_writes_nothing(self):
        report = self.sync(dry_run=True)
        self.assertEqual(len(report), 3)
        self.assertFalse(self.dest.exists())

    def test_add_new_false_refreshes_only_existing_skills(self):
        (self.dest / "quiz").mkdir(parents=True)
        self.sync(add_new=False)
        self.assertTrue((self.dest / "quiz/SKILL.md").exists())
        self.assertFalse((self.dest / "argue").exists())


class ScheduleTest(unittest.TestCase):
    CMD = ["/usr/bin/python3", "/home/me/.pskills/repo/scripts/update_global.py", "--pull"]

    def test_cron_line(self):
        line = ug.cron_line(7, 5, self.CMD, "/home/me/.pskills/update.log", "/usr/bin:/bin")
        self.assertTrue(line.startswith('5 7 * * * PATH="/usr/bin:/bin" "/usr/bin/python3" '))
        self.assertTrue(line.endswith('>> "/home/me/.pskills/update.log" 2>&1 # pskills-update'))

    def test_launchd_plist(self):
        import plistlib
        data = plistlib.loads(ug.launchd_plist(7, 5, self.CMD, "/l.log", "/usr/bin").encode())
        self.assertEqual(data["ProgramArguments"], self.CMD)
        self.assertEqual(data["StartCalendarInterval"], {"Hour": 7, "Minute": 5})
        self.assertEqual(data["EnvironmentVariables"]["PATH"], "/usr/bin")

    def test_schtasks_args(self):
        args = ug.schtasks_args(7, 5, self.CMD, "C:\\l.log")
        self.assertEqual(args[args.index("/ST") + 1], "07:05")
        self.assertIn("--pull", args[-1])


if __name__ == "__main__":
    unittest.main()
