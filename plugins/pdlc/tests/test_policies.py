"""Tests for the policies `reviews` and `roles`, for `pdlc.py done`, and for the limits that
`pdlc.py next` and a check run show. The defaults keep the stage order and the reviews of today.
Run: python3 -m unittest discover plugins/pdlc/tests"""
import io
import json
import re
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest import mock

import test_guard
import test_next
import test_pdlc_cli as cli
from test_workflow_gates import BIN, OLD_REMITS, PASS, CopiedBin, git, load

engine = load(BIN / "workflow.py", "policies_engine")
LEAN = {"policy": {"reviews": "lean"}}
DIRECT = json.dumps({"policy": {"roles": "low-risk-direct"}})
STAGES = [("intake", "ready"), ("ready", "change"), ("change", "acceptance"), ("acceptance", "tests"),
          ("tests", "build"), ("build", "verify"), ("verify", "show"), ("show", "user")]
CHANGE = ("# CH-0001 · Greeting\n\n"
          "Intent: IN-0002 · Scope: {scope} · Status: in review · Ticket: none · Branch: pdlc/CH-0001 · Base: main\n"
          "Tests-Locked: none\n\n"
          "## Requirements\n\n### CAP-email.R2 · Send from a template\n\n"
          "## Relies on\n\n- DES-writing-style\n\n## Files\n\n- {file}\n\n## Check files\n\n- tests/test_a.py\n")


class Workflow(CopiedBin):
    def workflow(self, override=None):
        path = self.base / "override.json"
        if override:
            path.write_text(json.dumps(override))
        return engine.load(self.bin / "workflow.json", path)

    def reviews(self, override, **facts):
        data = self.workflow(override)
        made = dict({"policy.%s" % k: v for k, v in data["policy"].items()}, for_change=True, **facts)
        return engine.effective(data, facts=made)["reviews"]

    def test_the_defaults_give_the_stage_order_and_the_reviews_of_today(self):
        data = self.workflow()
        self.assertEqual([(s["id"], s["next"]) for s in data["stages"]], STAGES)
        self.assertEqual(data["policy"]["reviews"], "full")
        self.assertEqual(data["policy"]["roles"], "always")
        self.assertEqual(self.reviews(None, ui_files=False, rules_listed=True), OLD_REMITS)
        self.assertEqual(engine.effective(data)["reviews"], OLD_REMITS)

    def test_lean_keeps_the_stage_order(self):
        self.assertEqual([(s["id"], s["next"]) for s in self.workflow(LEAN)["stages"]], STAGES)

    def test_lean_joins_the_remits_of_a_change(self):
        self.assertEqual(self.reviews(LEAN, ui_files=False), ["specification-tests", "security-privacy"])

    def test_lean_runs_quality_and_proof_only_with_their_policies(self):
        both = {"policy": {"reviews": "lean", "quality": "on", "proof": "on"}}
        self.assertEqual(self.reviews(both, ui_files=False),
                         ["quality", "proof", "specification-tests", "security-privacy"])

    def test_lean_runs_the_visual_review_only_for_a_user_interface_file(self):
        self.assertIn("visual", self.reviews(LEAN, ui_files=True))
        self.assertNotIn("visual", self.reviews(LEAN, ui_files=False))

    def test_lean_with_blind_after_is_refused(self):
        with self.assertRaises(engine.WorkflowError) as caught:
            self.workflow({"policy": {"reviews": "lean", "test_order": "blind-after"}})
        self.assertIn("needs the policy test_order to be 'red-first'", str(caught.exception))
        self.assertEqual(self.workflow({"policy": {"test_order": "blind-after"}})["policy"]["reviews"], "full")

    def test_lean_keeps_the_acceptance_review_of_an_intent(self):
        self.assertIn("tests", engine.effective(self.workflow(LEAN))["reviews"])


class LeanPackets(CopiedBin):
    """make_packets.py and check_merge.py with the policy `reviews: lean`."""

    def setUp(self):
        super().setUp()
        r = self.root
        self.put("pdlc/config.md", "# pdlc config\n\n## Adapters\n\n- visual: visual-web\n\n## Reviews\n\nNo remits line.\n")
        self.put("pdlc/workflow.json", json.dumps(LEAN))
        self.put("pdlc/reviews/compliance.md", "# Remit: compliance\n\n- Rules: none listed yet.\n")
        self.put("pdlc/specs/capabilities/CAP-email.md",
                 "# CAP-email · Sending email\n\nStatus: active\n\n## Requirements\n\n"
                 "### CAP-email.R2 · Send from a template\n\nStatus: verified · Intents: IN-0002\n\n- A line.\n")
        self.put("pdlc/inbox/IN-0002-password-reset.md",
                 "# IN-0002 · Password reset\n\nStatus: building\n\n## Changes\n\n- CH-0001 · Greeting\n")
        git(r, "init", "-q", "-b", "main"); git(r, "add", "-A"); git(r, "commit", "-qm", "base")
        git(r, "switch", "-q", "-c", "pdlc/CH-0001")
        self.folder = "pdlc/changes/CH-0001-greeting"
        self.spec(file="src/a.py")
        self.put("src/a.py", "CODE = 1\n")
        self.put("tests/test_a.py", "CHECK = 1\n")
        git(r, "add", "-A"); git(r, "commit", "-qm", "work")

    def spec(self, file, scope="CAP-email"):
        self.put(self.folder + "/change.md", CHANGE.format(file=file, scope=scope))

    def packets(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = self.script("make_packets").main(["make_packets.py", "CH-0001", *args], root=self.root)
        self.assertEqual(code, 0, out.getvalue())
        return out.getvalue()

    def review(self, remit, name="packet.md"):
        return self.root / self.folder / "review" / remit / name

    def test_verify_writes_one_packet_for_each_joined_remit(self):
        self.packets("--verify")
        found = sorted(p.parent.name for p in (self.root / self.folder / "review").glob("*/packet.md"))
        self.assertEqual(found, ["security-privacy", "specification-tests"])

    def test_the_specification_tests_packet_holds_the_code_and_the_checks(self):
        self.packets("--verify")
        text = self.review("specification-tests").read_text()
        for part in ("# Remit: specification", "# Remit: tests", "## The code", "CODE = 1", "## The checks",
                     "CHECK = 1", "## Writing check", "Remit: specification-tests"):
            self.assertIn(part, text)

    def test_compliance_joins_security_and_privacy_only_when_its_facts_hold(self):
        self.packets("--verify")
        text = self.review("security-privacy").read_text()
        self.assertIn("# Remit: security", text)
        self.assertIn("# Remit: privacy", text)
        self.assertNotIn("Remit: compliance", text)
        self.put("pdlc/reviews/compliance.md", "# Remit: compliance\n\n- Rules: keep the audit log.\n")
        self.packets("--verify")
        self.assertIn("keep the audit log", self.review("security-privacy").read_text())

    def test_the_quality_packet_needs_the_quality_policy(self):
        self.put("pdlc/workflow.json", json.dumps({"policy": {"reviews": "lean", "quality": "on"}}))
        self.packets("--verify")
        self.assertTrue(self.review("quality").exists())

    def test_the_tests_remit_of_a_change_gets_a_pass_result_and_no_packet(self):
        out = self.packets("tests")
        self.assertIn("Start no reviewer", out)
        self.assertFalse(self.review("tests").exists())
        self.assertIn("Result: pass", self.review("tests", "result.md").read_text())

    def test_no_visual_packet_without_a_user_interface_file(self):
        self.put(self.folder + "/frames/1.png", "x")
        out = self.packets("visual")
        self.assertIn("Start no reviewer", out)
        self.assertFalse(self.review("visual").exists())

    def test_a_visual_packet_for_a_user_interface_file(self):
        self.put(self.folder + "/frames/1.png", "x")
        self.spec(file="src/page.html")
        self.packets("visual")
        self.assertTrue(self.review("visual").exists())

    def test_the_user_interface_test(self):
        make_packets = self.script("make_packets")
        data = make_packets.load_workflow(self.root)
        folder = self.root / self.folder

        def ui(changed=()):
            return make_packets.ui_files(self.root, folder, data, list(changed))
        self.assertFalse(ui(["src/a.py", "tests/test_a.py"]))
        self.assertTrue(ui(["web/templates/home.txt"]))
        self.spec(file="src/a.py", scope="JOB-greet")
        self.assertFalse(ui())  # visual-web: only a file that matches ui_paths counts
        self.put("pdlc/config.md", "# pdlc config\n\n## Adapters\n\n- visual: visual-terminal\n")
        self.assertTrue(ui())  # visual-terminal: a job owns the commands of the user
        self.spec(file="src/a.py", scope="CAP-email")
        self.assertFalse(ui())

    def merge(self):
        check_merge = self.script("check_merge")
        out = io.StringIO()
        with mock.patch.object(check_merge, "acceptance_problems", return_value=[]), \
                mock.patch.dict(check_merge.GATES, {"lock-unchanged": lambda change: []}), \
                mock.patch.object(check_merge, "conflicts_with_main", return_value=[]), redirect_stdout(out):
            code = check_merge.main(["check_merge.py", "CH-0001"], root=self.root)
        return code, out.getvalue()

    def test_the_merge_needs_only_the_joined_reviews(self):
        code, out = self.merge()
        self.assertEqual(code, 1, out)
        self.assertIn("specification-tests review has no result", out)
        self.assertIn("security-privacy review has no result", out)
        self.assertNotIn("tests review has no result. Run python3 pdlc/bin/make_packets.py CH-0001 tests", out)
        self.assertNotIn("visual review", out)
        for remit in ("specification-tests", "security-privacy"):
            self.put("%s/review/%s/result.md" % (self.folder, remit), PASS)
        code, out = self.merge()
        self.assertEqual(code, 0, out)


class DirectGuard(unittest.TestCase):
    """The guard with the policy `roles: low-risk-direct`: the lane of the main session."""
    guard = test_guard.guard

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.put("pdlc/config.md", test_guard.CONFIG)
        self.put("pdlc/workflow.json", DIRECT)
        self.spec()
        git(self.root, "init", "-q", "-b", "main"); git(self.root, "add", "-A")
        git(self.root, "commit", "-qm", "base"); git(self.root, "switch", "-q", "-c", "pdlc/CH-0001")

    def put(self, path, text):
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text)

    def spec(self, files=("docs/guide.md",), reqs=1):
        text = CHANGE.format(file="\n- ".join(files), scope="CAP-email")
        more = "".join("### CAP-email.R%d · More\n\n" % (n + 3) for n in range(reqs - 1))
        self.put("pdlc/changes/CH-0001-greeting/change.md", text.replace("## Relies on", more + "## Relies on", 1))

    def ok(self, path, agent="", tool="Write"):
        return self.guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(self.root),
                                  "tool_input": {"file_path": path}})

    def test_the_main_session_writes_a_listed_file_of_a_low_risk_change(self):
        self.assertTrue(self.ok("docs/guide.md")[0])
        self.assertTrue(self.ok("docs/guide.md", tool="Edit")[0])

    def test_the_main_session_writes_no_other_app_file(self):
        allowed, reason = self.ok("docs/other.md")
        self.assertFalse(allowed)
        self.assertIn("Files", reason)

    def test_the_main_session_changes_no_check_of_its_own_build(self):
        self.assertFalse(self.ok("test/a.test.js")[0])

    def test_the_main_session_still_keeps_the_records(self):
        self.assertTrue(self.ok("pdlc/changes/CH-0001-greeting/handoff.md")[0])

    def test_a_change_with_two_requirements_needs_the_builder(self):
        self.spec(reqs=2)
        allowed, reason = self.ok("docs/guide.md")
        self.assertFalse(allowed)
        self.assertIn("pdlc:builder", reason)

    def test_a_change_above_the_lowest_tier_needs_the_builder(self):
        self.spec(files=("src/a.py",))
        self.assertFalse(self.ok("src/a.py")[0])
        self.spec(files=("docs/guide.md", "auth/login.md"))
        self.assertFalse(self.ok("docs/guide.md")[0])

    def test_the_builder_keeps_its_lane(self):
        self.spec(files=("src/a.py",))
        self.assertTrue(self.ok("src/a.py", agent="pdlc:builder")[0])
        self.assertFalse(self.ok("test/a.test.js", agent="pdlc:builder")[0])

    def test_off_a_change_branch_the_main_session_is_left_alone(self):
        git(self.root, "switch", "-q", "main")
        self.assertTrue(self.ok("src/a.py")[0])

    def test_with_the_default_policy_the_main_session_is_left_alone(self):
        (self.root / "pdlc/workflow.json").unlink()
        self.spec(files=("src/a.py",), reqs=2)
        for path in ("src/a.py", "docs/other.md", "test/a.test.js"):
            self.assertTrue(self.ok(path)[0], path)


class Done(cli.SetTests):
    """`pdlc.py done` gives the fields, the handoff, and the commit of the three separate calls."""
    HANDOFF = {"passed": 4, "total": 4, "next": "Verify it.", "done": ["Built CAP-email.R1 (send)."]}
    FILES = ["pdlc/changes/CH-0001-email/change.md", "pdlc/specs/capabilities/CAP-email.md",
             "pdlc/changes/CH-0001-email/handoff.md", "pdlc/inbox/IN-0001-reset.md"]

    def state(self):
        texts = [re.sub(r"^Time: .*$", "Time: x", self.read(path), flags=re.M) for path in self.FILES]
        files = cli.git(self.root, "show", "--name-only", "--format=", "HEAD")
        return texts, self.log("%B"), files, cli.git(self.root, "status", "--porcelain")

    def test_done_equals_set_handoff_and_commit(self):
        start = self.head()
        for args in (["set", "CH-0001", "--reqs", "built"], ["handoff", "CH-0001", "build", "--json", "-"],
                     ["commit", "built", "CH-0001", "--trailer", "Co-Authored-By: A <a@b.c>"]):
            done = self.pdlc(*args, input=json.dumps(self.HANDOFF))
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        separate = self.state()
        cli.git(self.root, "reset", "-q", "--hard", start)
        done = self.pdlc("done", "build", "CH-0001", "--json", "-", "--trailer", "Co-Authored-By: A <a@b.c>",
                         input=json.dumps(self.HANDOFF))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(self.state(), separate)
        self.assertTrue(self.log("%s").startswith("Built CH-0001"))
        self.assertIn("Status: built", self.read("pdlc/specs/capabilities/CAP-email.md"))

    def test_a_problem_of_the_handoff_writes_nothing(self):
        start, before = self.head(), self.read("pdlc/specs/capabilities/CAP-email.md")
        done = self.pdlc("done", "build", "CH-0001", "--json", "-", input=json.dumps({"next": "Go."}))
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertEqual(self.head(), start)
        self.assertEqual(self.read("pdlc/specs/capabilities/CAP-email.md"), before)
        self.assertEqual(cli.git(self.root, "status", "--porcelain"), "")

    def test_a_stop_is_not_done(self):
        done = self.pdlc("done", "build", "CH-0001", "user", "--json", "-", input=json.dumps(self.HANDOFF))
        self.assertEqual(done.returncode, 1)
        self.assertIn("pdlc.py stop", done.stdout)

    def test_timed_shows_the_time_against_the_limit_and_keeps_the_exit_code(self):
        done = self.pdlc("timed", "--", "echo", "ran")
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertEqual(done.stdout.splitlines(), ["ran", "time: 0 s of the 300 s limit"])
        done = self.pdlc("timed", "--limit", "0", "sleep 1.1; exit 3")
        self.assertEqual(done.returncode, 3)
        self.assertIn("s of the 0 s limit (over the limit)", done.stdout)


class Limits(test_next.Records):
    """`pdlc.py next` shows the rounds that a stage used, and the main session as the builder."""

    def building(self, handoff=("verify", "build")):
        self.put_intent(1, status="building", changes=["CH-0001"], locked="abc123")
        self.put_change(1, 1, "building", handoff)

    def test_no_failure_gives_one_line(self):
        self.building(("tests", "build"))
        self.assertEqual(self.next(), "build CH-0001")

    def test_a_failure_adds_the_round_line_under_the_step(self):
        self.building()
        self.commit_all("Send back CH-0001: build")
        self.assertEqual(self.next().splitlines(), ["build CH-0001", "rounds: 1 of 2 used at build of CH-0001"])
        self.commit_all("Send back CH-0001: build")
        self.assertIn("rounds: 2 of 2 used", self.next())

    def test_a_stop_starts_the_count_again(self):
        self.building()
        self.commit_all("Send back CH-0001: build")
        self.commit_all("Stop CH-0001: the third failure")
        self.assertEqual(self.next(), "build CH-0001")

    def test_the_first_tests_review_is_no_round(self):
        self.building(("build", "tests"))
        self.commit_all("Review tests CH-0001")
        self.assertEqual(self.next(), "tests CH-0001")
        self.commit_all("Review tests CH-0001")
        self.assertIn("rounds: 1 of 2 used at tests of CH-0001", self.next())

    def test_json_gives_the_limits_and_the_builder(self):
        self.building()
        self.commit_all("Send back CH-0001: build")
        found = json.loads(self.next("--json"))
        self.assertEqual(found["next"], "build CH-0001")
        self.assertEqual(found["limits"], {"rounds": {"used": 1, "limit": 2}, "check_seconds": 300})
        self.assertEqual(found["builder"], "pdlc:builder")

    def direct_change(self):
        self.building(("tests", "build"))
        text = test_next.change(1, 1, "building", "pdlc/CH-0001-name") + "\n### CAP-x.R1 · One\n\n## Files\n\n- docs/a.md\n"
        self.on_branch("pdlc/CH-0001-name", "main", lambda: self.write("pdlc/changes/CH-0001-name/change.md", text))

    def test_the_direct_build_line_needs_the_policy(self):
        self.direct_change()
        self.assertEqual(self.next(), "build CH-0001")
        self.write("pdlc/workflow.json", DIRECT)
        lines = self.next().splitlines()
        self.assertEqual(lines[0], "build CH-0001")
        self.assertTrue(lines[1].startswith("build: direct (one requirement, risk low"), lines)
        self.assertEqual(json.loads(self.next("--json"))["builder"], "main session")


if __name__ == "__main__":
    unittest.main()
