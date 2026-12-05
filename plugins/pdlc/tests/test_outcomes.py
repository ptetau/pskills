"""Tests for `pdlc.py outcomes`: the reverts and the fix commits of each change and intent, from
the trailers and git log. Run: python3 -m unittest discover plugins/pdlc/tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).parent.parent
SCRIPT = PLUGIN / "skills/init/references/bin/pdlc.py"


def git(root, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", *args],
                          cwd=root, capture_output=True, text=True, check=True).stdout


class Outcomes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "pdlc").mkdir()
        (self.root / "pdlc/config.md").write_text("# pdlc config\n")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "Set up pdlc")

    def commit(self, path, message):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(message)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", message)

    def outcomes(self, *args):
        done = subprocess.run([sys.executable, str(SCRIPT), "outcomes", *args], cwd=self.root,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def test_a_revert_of_a_change_commit_counts_for_the_change(self):
        self.commit("src/a.py", "Build CH-0002: send mail\n\nIntent: IN-0001\nChange: CH-0002\nReq: CAP-mail.R1")
        self.commit("src/b.py", "Build CH-0003: list mail\n\nIntent: IN-0001\nChange: CH-0003\nReq: CAP-mail.R2")
        git(self.root, "revert", "--no-edit", "HEAD~1")
        out = self.outcomes()
        self.assertIn("CH-0002 · commits 1 · reverts 1 · fixes 0", out)
        self.assertIn("CH-0003 · commits 1 · reverts 0 · fixes 0", out)
        self.assertIn("IN-0001 · commits 2 · reverts 1 · fixes 0", out)

    def test_a_fix_commit_with_the_same_requirement_counts(self):
        self.commit("src/a.py", "Build CH-0002: send mail\n\nIntent: IN-0001\nChange: CH-0002\nReq: CAP-mail.R1")
        self.commit("src/a2.py", "Fix the mail header\n\nReq: CAP-mail.R1")
        found = json.loads(self.outcomes("--json"))
        self.assertEqual(found["changes"]["CH-0002"], {"commits": 1, "reverts": 0, "fixes": 1})


if __name__ == "__main__":
    unittest.main()
