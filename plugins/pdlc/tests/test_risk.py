"""Tests for the risk tiers of pdlc: the rules of the workflow set the tier, a reviewer can raise
it, and the preset risk-tiered asks a person to approve only a high-risk merge.
Run: python3 -m unittest discover plugins/pdlc/tests"""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from test_workflow_gates import BIN, CAPABILITY, CHANGE, OLD_REMITS, PASS, CopiedBin, git

PRESET = json.dumps({"presets": ["risk-tiered"]})


class Approval(CopiedBin):
    """check_merge.py says if a person must approve the merge, with the tier and its rule."""

    def setUp(self):
        super().setUp()
        r = self.root
        self.put("pdlc/config.md", "# pdlc config\n\n## Reviews\n\nNo remits line.\n")
        self.put("pdlc/specs/capabilities/CAP-email.md", CAPABILITY)
        self.put("pdlc/inbox/IN-0002-password-reset.md",
                 "# IN-0002 · Password reset\n\nStatus: building\n\n## Changes\n\n- CH-0001 · Email templates\n")
        self.put("README.md", "base\n")
        git(r, "init", "-q", "-b", "main"); git(r, "add", "-A"); git(r, "commit", "-qm", "base")
        git(r, "switch", "-q", "-c", "pdlc/CH-0001")
        self.put("pdlc/changes/CH-0001-email-templates/change.md", CHANGE)
        for remit in OLD_REMITS:
            self.put("pdlc/changes/CH-0001-email-templates/review/%s/result.md" % remit, PASS)

    def change(self, path):
        self.put(path, "changed\n")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "work")

    def run_check(self):
        check_merge = self.script("check_merge")
        out = io.StringIO()
        with mock.patch.object(check_merge, "acceptance_problems", return_value=[]), \
                mock.patch.object(check_merge, "conflicts_with_main", return_value=[]), redirect_stdout(out):
            code = check_merge.main(["check_merge.py", "CH-0001"], root=self.root)
        return code, out.getvalue()

    def test_by_default_a_person_approves_each_merge(self):
        self.change("docs/x.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("approval: a person approves the merge (risk low, rule docs-only)", out)

    def test_with_the_preset_an_auth_change_needs_approval(self):
        self.put("pdlc/workflow.json", PRESET)
        self.change("auth/login.py")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("approval: a person approves the merge (risk high, rule sensitive-paths)", out)

    def test_with_the_preset_a_docs_change_needs_no_approval(self):
        self.put("pdlc/workflow.json", PRESET)
        self.change("docs/x.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("approval: not needed (risk low, rule docs-only)", out)

    def test_a_reviewer_can_raise_the_tier(self):
        self.put("pdlc/workflow.json", PRESET)
        self.put("pdlc/changes/CH-0001-email-templates/review/security/result.md",
                 "Result: pass\n\nRemit: security\n\nRisk: high\n\nProblems: none\n")
        self.change("docs/x.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("approval: a person approves the merge (risk high, rule reviewer)", out)

    def test_a_reviewer_cannot_lower_the_tier(self):
        self.put("pdlc/workflow.json", PRESET)
        self.put("pdlc/changes/CH-0001-email-templates/review/security/result.md",
                 "Result: pass\n\nRemit: security\n\nRisk: low\n\nProblems: none\n")
        self.change("auth/login.py")
        code, out = self.run_check()
        self.assertIn("(risk high, rule sensitive-paths)", out)

    def test_a_high_risk_review_runs_only_on_a_high_risk_change(self):
        self.put("pdlc/workflow.json", json.dumps({"reviews": [{"id": "security-deep", "when": {"risk": "high"}}]}))
        self.change("auth/login.py")
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertIn("security-deep", out)

    def test_a_high_risk_review_is_not_needed_on_a_low_risk_change(self):
        self.put("pdlc/workflow.json", json.dumps({"reviews": [{"id": "security-deep", "when": {"risk": "high"}}]}))
        self.change("docs/x.md")
        code, out = self.run_check()
        self.assertEqual(code, 0, out)

    def test_make_packets_skips_a_high_risk_review_only_on_a_low_risk_change(self):
        self.put("pdlc/workflow.json", json.dumps({"reviews": [{"id": "security-deep", "when": {"risk": "high"}}]}))
        self.change("auth/login.py")
        make_packets = self.script("make_packets")
        data = make_packets.load_workflow(self.root)
        folder = self.root / "pdlc/changes/CH-0001-email-templates"
        facts = make_packets.change_facts(self.root, folder, data, ["auth/login.py"])
        self.assertNotIn("security-deep", make_packets.skipped_reviews(data, facts))


class Explain(unittest.TestCase):
    def test_explain_names_the_rule_of_the_tier(self):
        for files, want in ((["auth/login.py"], "risk: high (rule sensitive-paths)"),
                            (["docs/x.md"], "risk: low (rule docs-only)"),
                            (["src/a.py"], "risk: standard (rule default)")):
            with tempfile.TemporaryDirectory() as tmp:
                facts = Path(tmp) / "facts.json"
                facts.write_text(json.dumps({"facts": {"changed_files": files}}))
                done = subprocess.run([sys.executable, str(BIN / "workflow.py"), "explain",
                                       str(BIN / "workflow.json"), "show", "--facts", str(facts)],
                                      capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn(want, done.stdout)


if __name__ == "__main__":
    unittest.main()
