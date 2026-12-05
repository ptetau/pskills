"""Tests that `pdlc.py next` takes its decisions from the workflow schema, not from its code.
Run: python3 -m unittest discover plugins/pdlc/tests"""
import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).parent.parent
BIN = PLUGIN / "skills/init/references/bin"
TRAILERS = PLUGIN / "skills/init/references/defaults/DES-pdlc-commit-trailers.md"
GIT_ENV = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "commit.gpgsign", "GIT_CONFIG_VALUE_0": "false"}
INTENT = ("# IN-0001 · Thing\n\nStatus: new · Ticket: none · Branch: none · Added: 2026-10-10\n\n"
          "## What and why\n\nWords.\n\n## Changes\n\n- none yet\n\n## Acceptance checks\n\n"
          "Acceptance-File: none\nAcceptance-Locked: none\nAcceptance-Passed: none\n\n## Notes\n")


def stage_ids():
    return {stage["id"] for stage in json.loads((BIN / "workflow.json").read_text())["stages"]}


class StagesComeFromTheSchema(unittest.TestCase):
    def test_the_step_functions_name_no_stage(self):
        tree = ast.parse((BIN / "pdlc.py").read_text())
        stages = stage_ids()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in ("intent_step", "change_step"):
                entities = {id(call.args[1]) for call in ast.walk(node) if isinstance(call, ast.Call)
                            and getattr(call.func, "attr", None) == "route" and len(call.args) > 1}
                named = {c.value for c in ast.walk(node) if isinstance(c, ast.Constant) and c.value in stages
                         and id(c) not in entities}
                self.assertEqual(named, set(), "%s names the stages %s" % (node.name, sorted(named)))

    def test_a_renamed_stage_is_what_next_prints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(str(BIN), str(root / "bin"), ignore=shutil.ignore_patterns("__pycache__"))
            path = root / "bin" / "workflow.json"
            text = path.read_text().replace('"intake"', '"take-in"')
            self.assertNotEqual(text, path.read_text())
            path.write_text(text)
            (root / "pdlc/inbox").mkdir(parents=True)
            (root / "pdlc/specs/design").mkdir(parents=True)
            (root / "pdlc/config.md").write_text("# pdlc config\n")
            (root / "pdlc/specs/design/DES-pdlc-commit-trailers.md").write_text(TRAILERS.read_text())
            (root / "pdlc/inbox/IN-0001-thing.md").write_text(INTENT)
            env = dict(os.environ, **GIT_ENV)
            for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "Set up pdlc"]):
                subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=tmp,
                               check=True, capture_output=True, env=env)
            done = subprocess.run([sys.executable, str(root / "bin" / "pdlc.py"), "next"], cwd=tmp,
                                  capture_output=True, text=True)
            self.assertEqual(done.stdout.strip(), "take-in IN-0001", done.stderr)


if __name__ == "__main__":
    unittest.main()
