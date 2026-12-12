"""Tests that check_merge.py and make_packets.py take their gates and remits from the workflow
schema. Each test runs a copy of pdlc/bin with an edited workflow.json, or with a project
override. Run: python3 -m unittest discover plugins/pdlc/tests"""
import importlib.util
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

BIN = Path(__file__).parent.parent / "skills/init/references/bin"
OLD_REMITS = ["tests", "specification", "security", "quality", "compliance", "privacy", "visual"]

CAPABILITY = ("# CAP-email · Sending email\n\nStatus: active\n\n## Requirements\n\n"
              "### CAP-email.R2 · Send from a template\n\nStatus: verified · Intents: IN-0002\n\n"
              "- Given a template, when we send, then the values are filled in.\n")
CHANGE = ("# CH-0001 · Email templates\n\n"
          "Intent: IN-0002 · Scope: CAP-email · Status: in review · Ticket: none · Branch: none · Base: main\n\n"
          "## Requirements\n\n### CAP-email.R2 · Send from a template\n\n"
          "## Relies on\n\n- DES-writing-style\n\n## Check files\n\n- none\n")
INTENT = ("# IN-0002 · Password reset\n\nStatus: building · Ticket: none · Branch: none\n\n"
          "## Changes\n\n- CH-0001 · Email templates\n{more}")
PASS = "Result: pass\n\nProblems: none\n"
MUTANTS = "m.a__mutmut_1: killed\nm.a__mutmut_2: survived\nm.b__mutmut_1: survived\nm.b__mutmut_2: killed\n"
MUTATION_ON = json.dumps({"policy": {"mutation": "on"}})
QUALITY_ON = json.dumps({"policy": {"quality": "on"}})
PROOF_ON = json.dumps({"policy": {"proof": "on"}})
# A stand-in for codescore: prints its base, and fails when the file "worse" exists.
QUALITY = "import os, sys\nprint('compare', sys.argv[1])\nsys.exit(1 if os.path.exists('worse') else 0)\n"
QUALITY_CONFIG = "# pdlc config\n\n## Checks\n\n- quality: `python3 q.py {base}`\n\n## Reviews\n\nNo remits line.\n"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def git(root, *args):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false",
                    *args], cwd=root, check=True, capture_output=True)


class CopiedBin(unittest.TestCase):
    """A copy of pdlc/bin in a temporary folder, so a test can edit its workflow.json."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.bin = self.base / "bin"
        shutil.copytree(BIN, self.bin, ignore=shutil.ignore_patterns("__pycache__"))
        self.root = self.base / "project"
        self.root.mkdir()

    def edit_workflow(self, change):
        path = self.bin / "workflow.json"
        data = json.loads(path.read_text())
        change(data)
        path.write_text(json.dumps(data, indent=2))

    def script(self, name):
        return load(self.bin / (name + ".py"), "copied_%s_%s" % (name, id(self)))

    def put(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)


def remove(key, item_id):
    def change(data):
        data[key] = [item for item in data[key] if item["id"] != item_id]
    return change


class TheDefaultWorkflow(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((BIN / "workflow.json").read_text())

    def test_the_reviews_are_the_remits_of_before(self):
        self.assertEqual([r["id"] for r in self.data["reviews"]], OLD_REMITS)

    def test_each_gate_and_review_has_a_note(self):
        for item in self.data["gates"] + self.data["reviews"]:
            self.assertTrue(item.get("note"), item["id"])

    def test_each_merge_gate_has_code_in_check_merge(self):
        check_merge = load(BIN / "check_merge.py", "check_merge_for_gates")
        for gate in self.data["gates"]:
            if gate["at"] == "merge":
                self.assertIn(gate["kind"], check_merge.GATES, gate["id"])

    def test_the_workflow_is_valid(self):
        workflow = load(BIN / "workflow.py", "workflow_for_gates")
        out = io.StringIO()
        with redirect_stdout(out):
            code = workflow.main(["validate", str(BIN / "workflow.json")])
        self.assertEqual((code, out.getvalue().strip()), (0, "valid"))

    def test_the_scripts_hold_no_list_of_remits(self):
        for name in ("check_merge.py", "make_packets.py"):
            self.assertNotIn('"compliance", "privacy", "visual"', (BIN / name).read_text(), name)


class MergeGates(CopiedBin):
    """check_merge.py runs the gates and requires the reviews that the workflow names."""

    def setUp(self):
        super().setUp()
        self.put("pdlc/specs/capabilities/CAP-email.md", CAPABILITY)
        self.put("pdlc/changes/CH-0001-email-templates/change.md", CHANGE)
        self.put("pdlc/inbox/IN-0002-password-reset.md", INTENT.format(more=""))
        self.put("pdlc/config.md", "# pdlc config\n\n## Reviews\n\nNo remits line.\n")
        for remit in OLD_REMITS:
            self.put("pdlc/changes/CH-0001-email-templates/review/%s/result.md" % remit, PASS)

    def run_check(self):
        check_merge = self.script("check_merge")
        out = io.StringIO()
        with mock.patch.object(check_merge, "acceptance_problems", return_value=[]), redirect_stdout(out):
            code = check_merge.main(["check_merge.py", "CH-0001"], root=self.root)
        return code, out.getvalue()

    def drop_result(self, remit):
        (self.root / "pdlc/changes/CH-0001-email-templates/review" / remit / "result.md").unlink()

    def test_the_change_passes_with_each_review(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_each_review_of_the_workflow_is_needed_when_the_config_names_no_remits(self):
        self.drop_result("privacy")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("privacy review has no result", out)

    def test_a_review_removed_from_the_workflow_is_not_needed(self):
        self.drop_result("privacy")
        self.edit_workflow(remove("reviews", "privacy"))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_a_review_removed_by_the_project_override_is_not_needed(self):
        self.drop_result("privacy")
        self.put("pdlc/workflow.json", json.dumps({"reviews": [{"id": "privacy", "remove": True}]}))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_the_remits_line_of_the_config_still_selects_the_remits(self):
        self.drop_result("privacy")
        self.put("pdlc/config.md", "# pdlc config\n\n## Reviews\n\n- remits: tests, security\n")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_a_gate_removed_from_the_workflow_does_not_run(self):
        self.put("pdlc/inbox/IN-0002-password-reset.md", INTENT.format(more="- CH-0002 · Send the reset\n"))
        code, out = self.run_check()
        self.assertIn("CH-0002 of IN-0002 is not ready", out)
        self.edit_workflow(remove("gates", "stack-ready"))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_the_requirements_gate_comes_from_the_workflow(self):
        self.put("pdlc/specs/capabilities/CAP-email.md", CAPABILITY.replace("Status: verified", "Status: built"))
        code, out = self.run_check()
        self.assertIn("CAP-email.R2 is built, not verified", out)
        self.edit_workflow(remove("gates", "requirements-verified"))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_blind_after_needs_a_tests_packet_with_no_app_code(self):
        self.put("pdlc/workflow.json", json.dumps({"policy": {"test_order": "blind-after"}}))
        self.put("pdlc/changes/CH-0001-email-templates/change.md", CHANGE + "\n## Files\n\n- `src/mail.py`\n")
        packet = "pdlc/changes/CH-0001-email-templates/review/tests/packet.md"
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("tests-blind", out)
        self.put(packet, "# Review packet\n\n## The checks\n\ntests/test_mail.py\n")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.put(packet, "# Review packet\n\n## The checks\n\nsrc/mail.py\n")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("src/mail.py", out)

    def test_blind_after_ignores_the_change_spec_in_the_packet(self):
        self.put("pdlc/workflow.json", json.dumps({"policy": {"test_order": "blind-after"}}))
        self.put("pdlc/changes/CH-0001-email-templates/change.md",
                 CHANGE + "\n## Files\n\n- `src/mail.py`: the mail sender\n")
        packet = "pdlc/changes/CH-0001-email-templates/review/tests/packet.md"
        spec = "## The change spec\n\n```\n## Files\n\n- `src/mail.py`: the mail sender\n```\n"
        self.put(packet, "# Review packet\n\n" + spec + "\n## The checks\n\ntests/test_mail.py\n")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.put(packet, "# Review packet\n\n" + spec + "\n## The checks\n\nsrc/mail.py\n")
        code, out = self.run_check()
        self.assertIn("tests-blind: the tests packet shows the app file src/mail.py", out)

    def test_red_first_has_no_blind_gate(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("tests-blind", out)

    def test_mutation_on_needs_a_score_over_the_minimum(self):
        self.put("pdlc/workflow.json", MUTATION_ON)
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("mutation-score: no mutation result", out)
        result = "pdlc/changes/CH-0001-email-templates/review/tests/mutation.json"
        self.put(result, json.dumps({"score": 50, "survivors": ["a", "b"], "total": 4}))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("50% of 4 mutants, under 80%: 2 survived", out)
        self.put(result, json.dumps({"score": 90, "survivors": ["a"], "total": 10}))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_mutation_off_runs_no_mutation_gate(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertNotIn("mutation", out)

    def test_quality_on_needs_a_quality_command(self):
        self.put("pdlc/workflow.json", QUALITY_ON)
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("quality-not-worse: config.md has no `quality:` command", out)

    def test_quality_on_runs_the_command_against_the_base(self):
        self.put("pdlc/workflow.json", QUALITY_ON)
        self.put("pdlc/config.md", QUALITY_CONFIG)
        self.put("q.py", QUALITY)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.put("worse", "")
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("quality-not-worse: a new or worse function is over a limit", out)
        self.assertIn("compare main", out)

    def test_proof_on_needs_a_passed_proof_review(self):
        self.put("pdlc/workflow.json", PROOF_ON)
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("proof", out)
        self.put("pdlc/changes/CH-0001-email-templates/review/proof/result.md", PASS)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_the_unattended_preset_turns_on_quality_and_proof_and_needs_no_approval(self):
        self.put("pdlc/workflow.json", json.dumps({"presets": ["unattended"]}))
        self.put("pdlc/config.md", QUALITY_CONFIG)
        self.put("q.py", QUALITY)
        self.put("pdlc/changes/CH-0001-email-templates/review/proof/result.md", PASS)
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("approval: not needed", out)
        self.put("worse", "")
        self.assertEqual(self.run_check()[0], 1)

    def test_a_merge_gate_with_no_code_fails_the_merge(self):
        self.edit_workflow(lambda data: data["gates"].append(
            {"id": "approved", "kind": "human-approval", "at": "merge", "note": "A person approves."}))
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("approved", out)
        self.assertIn("human-approval", out)


class PacketReviews(CopiedBin):
    """make_packets.py makes a packet for each review that the workflow names, and skips a review
    whose `when` does not match the facts of the change."""

    def setUp(self):
        super().setUp()
        r = self.root
        self.put("pdlc/config.md", "## Reviews\n\nNo remits line.\n")
        for remit in OLD_REMITS:
            self.put("pdlc/reviews/%s.md" % remit, "# Remit: %s\nJudge it.\n" % remit)
        self.put("pdlc/reviews/compliance.md", "# Remit: compliance\n\n- Rules: none listed yet.\n")
        self.put("pdlc/specs/capabilities/CAP-email.md", CAPABILITY)
        self.put("src/email.js", "export const send = () => 1;\n")
        git(r, "init", "-q", "-b", "main"); git(r, "add", "-A"); git(r, "commit", "-qm", "base")
        git(r, "switch", "-q", "-c", "pdlc/CH-0001")
        self.put("pdlc/changes/CH-0001-email-templates/change.md", CHANGE)
        self.put("src/email.js", "export const send = () => 2;\n")
        git(r, "add", "-A"); git(r, "commit", "-qm", "work")
        self.folder = r / "pdlc/changes/CH-0001-email-templates/review"

    def make(self, *args):
        make_packets = self.script("make_packets")
        with redirect_stdout(io.StringIO()):
            return make_packets.main(["make_packets.py", "CH-0001", *args], root=self.root)

    def test_each_review_of_the_workflow_gets_a_packet_when_the_config_names_no_remits(self):
        self.assertEqual(self.make("--verify"), 0)
        made = sorted(p.name for p in self.folder.iterdir())
        self.assertEqual(made, ["compliance", "privacy", "quality", "security", "specification"])

    def test_a_review_removed_from_the_workflow_gets_no_packet(self):
        self.edit_workflow(remove("reviews", "security"))
        self.assertEqual(self.make("--verify"), 0)
        self.assertFalse((self.folder / "security").exists())

    def test_compliance_is_skipped_by_the_when_of_its_review(self):
        self.make("compliance")
        self.assertFalse((self.folder / "compliance/packet.md").exists())
        self.assertIn("Result: pass", (self.folder / "compliance/result.md").read_text())

    def test_compliance_with_no_when_always_gets_a_packet(self):
        def change(data):
            for review in data["reviews"]:
                review.pop("when", None)
        self.edit_workflow(change)
        self.make("compliance")
        self.assertTrue((self.folder / "compliance/packet.md").exists())
        self.assertFalse((self.folder / "compliance/result.md").exists())


    def test_with_quality_on_the_quality_packet_shows_the_scores(self):
        self.put("pdlc/config.md", QUALITY_CONFIG)
        self.put("q.py", QUALITY)
        self.put("pdlc/workflow.json", QUALITY_ON)
        self.assertEqual(self.make("quality"), 0)
        packet = (self.folder / "quality/packet.md").read_text()
        self.assertIn("## Code scores", packet)
        self.assertIn("compare main", packet)
        self.assertIn("finds no new or worse function over a limit", packet)

    def test_with_quality_off_the_quality_packet_has_no_scores(self):
        self.assertEqual(self.make("quality"), 0)
        self.assertNotIn("Code scores", (self.folder / "quality/packet.md").read_text())

    def test_with_proof_on_verify_makes_a_proof_packet_with_the_proof(self):
        self.put("pdlc/workflow.json", PROOF_ON)
        self.put("pdlc/reviews/proof.md", "# Remit: proof\nJudge the proof.\n")
        self.assertEqual(self.make("--verify"), 0)
        self.assertIn("has no proof.md", (self.folder / "proof/packet.md").read_text())
        self.put("pdlc/changes/CH-0001-email-templates/proof.md", "## CAP-email.R2 (send)\n- Path: src/email.js:1\n")
        self.assertEqual(self.make("proof"), 0)
        self.assertIn("- Path: src/email.js:1", (self.folder / "proof/packet.md").read_text())

    def mutation_project(self):
        self.put("mut.py", "print(%r)\n" % MUTANTS)
        self.put("pdlc/config.md", "## Checks\n\n- mutation: `python3 mut.py`\n\n## Reviews\n\nNo remits line.\n")

    def test_with_mutation_on_the_tests_packet_lists_the_survivors(self):
        self.mutation_project()
        self.put("pdlc/workflow.json", MUTATION_ON)
        self.assertEqual(self.make("tests"), 0)
        packet = (self.folder / "tests/packet.md").read_text()
        self.assertIn("## Surviving mutants", packet)
        self.assertIn("m.a__mutmut_2 (survived)", packet)
        self.assertIn("m.b__mutmut_1 (survived)", packet)
        result = json.loads((self.folder / "tests/mutation.json").read_text())
        self.assertEqual((result["score"], result["total"], len(result["survivors"])), (50, 4, 2))

    def test_with_mutation_off_the_tests_packet_has_no_mutants(self):
        self.mutation_project()
        self.assertEqual(self.make("tests"), 0)
        self.assertNotIn("Surviving mutants", (self.folder / "tests/packet.md").read_text())
        self.assertFalse((self.folder / "tests/mutation.json").exists())

    def test_verify_with_mutation_on_writes_the_result(self):
        self.mutation_project()
        self.put("pdlc/workflow.json", MUTATION_ON)
        self.assertEqual(self.make("--verify"), 0)
        self.assertEqual(json.loads((self.folder / "tests/mutation.json").read_text())["score"], 50)


if __name__ == "__main__":
    unittest.main()
