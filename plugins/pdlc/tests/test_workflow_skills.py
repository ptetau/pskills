"""Tests that the pdlc skills follow the workflow schema: no skill names its next stage, the
handoff takes its default next stage from the schema, and `next --json` gives the effective policy.
Run: python3 -m unittest discover plugins/pdlc/tests"""
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_pdlc_cli import Project  # noqa: E402
from test_workflow_next import INTENT, TRAILERS, GIT_ENV  # noqa: E402

PLUGIN = Path(__file__).parent.parent
BIN = PLUGIN / "skills/init/references/bin"
WORKFLOW = json.loads((BIN / "workflow.json").read_text())
STAGES = [s["id"] for s in WORKFLOW["stages"]]
NAMES_NEXT = [
    re.compile(r"(?:[Nn]ext:?|names) `/pdlc:(%s)`" % "|".join(STAGES)),
    re.compile(r"`/pdlc:(%s)` next" % "|".join(STAGES)),
]
# A handoff that names the default next stage of its stage. A send-back is a choice of the skill.
PAIRS = [re.compile(r"pdlc\.py handoff \S+ (\w+) (\w+)\b"), re.compile(r"handoff `(\w+) → (\w+)`", re.I)]
DEFAULT_NEXT = {s["id"]: s["next"] for s in WORKFLOW["stages"]}


class SkillsNameNoNextStage(unittest.TestCase):
    def test_no_skill_names_the_next_stage(self):
        for skill in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            text = skill.read_text()
            for pattern in NAMES_NEXT:
                found = pattern.search(text)
                self.assertIsNone(found, "%s: %s" % (skill.parent.name, found and found.group(0)))
            for pattern in PAIRS:
                for stage, next_ in pattern.findall(text):
                    self.assertNotEqual(DEFAULT_NEXT.get(stage), next_,
                                        "%s names the default pair %s → %s" % (skill.parent.name, stage, next_))


class PermittedPairs(unittest.TestCase):
    def test_the_permitted_pairs_come_from_the_workflow(self):
        spec = importlib.util.spec_from_file_location("check_handoff", BIN / "check_handoff.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for stage in WORKFLOW["stages"]:
            want = []
            for name in [stage["next"]] + stage.get("sends_back", []) + ["user"]:
                if name not in want:
                    want.append(name)
            self.assertEqual(module.NEXT[stage["id"]], want, stage["id"])


class DefaultNext(Project):
    def handoff_text(self):
        return self.read("pdlc/changes/CH-0001-email/handoff.md")

    def test_a_handoff_without_next_takes_the_next_of_the_stage(self):
        done = self.pdlc("handoff", "CH-0001", "build", "--json", "-",
                         input=json.dumps({"passed": 4, "total": 5, "next": "Verify it.", "done": ["Built it."]}))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.handoff_text().splitlines()[0], "# Handoff · CH-0001 · build → verify")


class NextJson(unittest.TestCase):
    def test_next_json_gives_the_stage_and_its_policy(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pdlc/inbox").mkdir(parents=True)
            (root / "pdlc/specs/design").mkdir(parents=True)
            (root / "pdlc/config.md").write_text("# pdlc config\n")
            (root / "pdlc/specs/design/DES-pdlc-commit-trailers.md").write_text(TRAILERS.read_text())
            (root / "pdlc/inbox/IN-0001-thing.md").write_text(INTENT)
            env = dict(__import__("os").environ, **GIT_ENV)
            for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "Set up pdlc"]):
                subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=tmp,
                               check=True, capture_output=True, env=env)
            done = subprocess.run([sys.executable, str(BIN / "pdlc.py"), "next", "--json"], cwd=tmp,
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            found = json.loads(done.stdout)
            self.assertEqual((found["next"], found["stage"], found["id"]), ("intake IN-0001", "intake", "IN-0001"))
            self.assertEqual(found["effective"]["skill"], "pdlc:intake")
            self.assertIn("next_stage", found["effective"])


if __name__ == "__main__":
    unittest.main()
