"""Tests for the policies review and roles of workflow.json. Each default keeps the behaviour of
the workflow with no such policy. A project sets a value in slice/workflow.json."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import fixture
from fixture import Project

spec = importlib.util.spec_from_file_location("slice_guard_policies", fixture.GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

SPEC = "slice/001-wordfreq/"
# S1 is hard and S2 is standard.
MIXED = fixture.SLICES.replace("- Layers: core\n", "- Layers: core\n- Tier: hard\n").replace(
    "- Layers: core, cli\n", "- Layers: core, cli\n- Tier: standard\n")
REVIEW_OK = "# final\n\nnone\n"


def override(root, **policy):
    (Path(root) / "slice/workflow.json").write_text(json.dumps({"schema": "pskills-workflow/1", "policy": policy}))


class Base(unittest.TestCase):
    slices = MIXED
    policy = {}

    def setUp(self):
        self.p = Project(slices=self.slices)
        self.addCleanup(self.p.close)
        if self.policy:
            override(self.p.root, **self.policy)

    def next(self):
        return self.p.slice("next").stdout.strip()

    def unit(self):
        return json.loads(self.p.slice("next", "--json").stdout)["unit"]

    def build_all(self):
        """Commit S1 and S2 with good code and no review file."""
        self.p.write("src/wordfreq.py", fixture.GOOD)
        for sid in ("S1", "S2"):
            r = self.p.slice("commit", sid)
            self.assertEqual(r.returncode, 0, r.stderr)


class Defaults(Base):
    def test_the_default_policy_names_neither_key(self):
        data = json.loads((fixture.PLUGIN / "workflow.json").read_text())
        self.assertNotIn("review", data["policy"])
        self.assertNotIn("roles", data["policy"])
        self.assertEqual(data["policy_types"]["review"]["values"], ["each-slice", "final"])
        self.assertEqual(data["policy_types"]["roles"]["values"], ["always", "hard-only"])
        self.assertNotIn("session", data["roles"])
        self.assertNotIn("final-review", [s["id"] for s in data["stages"]])

    def test_each_unit_is_reviewed_now_and_the_agents_write(self):
        self.assertEqual(self.unit(), {"tier": "hard", "review_now": True, "session_writes": False})
        self.build_all_but_last()
        self.assertEqual(self.unit(), {"tier": "standard", "review_now": True, "session_writes": False})

    def build_all_but_last(self):
        self.p.write("src/wordfreq.py", fixture.GOOD)
        self.assertEqual(self.p.slice("commit", "S1").returncode, 0)

    def test_the_run_is_done_after_the_last_slice(self):
        self.build_all()
        self.assertEqual(self.next(), "done")
        self.assertNotIn("final review", self.p.slice("status").stdout)

    def test_final_is_not_an_id(self):
        self.build_all()
        self.p.write(SPEC + "review/final.md", REVIEW_OK)
        r = self.p.slice("commit", "final")
        self.assertEqual(r.returncode, 1)
        self.assertIn("the policy review is not final", r.stderr)
        self.assertEqual(self.p.slice("round", "final", "review").returncode, 2)

    def test_the_explicit_default_values_are_the_same(self):
        override(self.p.root, review="each-slice", roles="always")
        self.assertEqual(self.unit(), {"tier": "hard", "review_now": True, "session_writes": False})
        self.build_all()
        self.assertEqual(self.next(), "done")

    def test_an_unknown_value_is_a_record_error(self):
        override(self.p.root, review="never")
        r = self.p.slice("next")
        self.assertEqual(r.returncode, 2)
        self.assertIn("each-slice, final", r.stderr)


class ReviewFinal(Base):
    policy = {"review": "final"}

    def test_a_hard_slice_keeps_its_review_and_a_standard_slice_has_none(self):
        self.assertEqual(self.next(), "build S1")
        self.assertEqual(self.unit(), {"tier": "hard", "review_now": True, "session_writes": False})
        self.p.write("src/wordfreq.py", fixture.GOOD)
        self.assertEqual(self.p.slice("commit", "S1").returncode, 0)
        self.assertEqual(self.next(), "build S2")
        self.assertEqual(self.unit(), {"tier": "standard", "review_now": False, "session_writes": False})

    def test_a_slice_with_no_tier_line_is_standard(self):
        self.p.write(SPEC + "slices.md", fixture.SLICES)
        self.assertEqual(self.unit()["tier"], "standard")
        self.assertFalse(self.unit()["review_now"])

    def test_one_final_review_comes_after_the_last_slice(self):
        self.build_all()
        self.assertEqual(self.next(), "final-review")
        found = json.loads(self.p.slice("next", "--json").stdout)
        self.assertEqual(found["stage"], "final-review")
        self.assertEqual(found["effective"]["skill"], "slice:build")
        base = fixture.git(self.p.root, "rev-parse", "HEAD~2").strip()
        self.assertEqual(found["unit"], {"tier": "hard", "review_now": True, "session_writes": False,
                                         "diff_base": base})
        diff = fixture.git(self.p.root, "diff", "--stat", base)
        self.assertIn("src/wordfreq.py", diff)
        self.assertIn("final review: open  [review rounds 0/3]", self.p.slice("status").stdout)

    def test_commit_final_refuses_before_the_last_slice(self):
        self.p.write(SPEC + "review/final.md", REVIEW_OK)
        r = self.p.slice("commit", "final")
        self.assertEqual(r.returncode, 1)
        self.assertIn("S1 is not done", r.stderr)

    def test_commit_final_needs_the_review_file(self):
        self.build_all()
        r = self.p.slice("commit", "final")
        self.assertEqual(r.returncode, 1)
        self.assertIn("review/final.md is missing", r.stderr)
        self.assertEqual(self.next(), "final-review")

    def test_an_open_major_finding_keeps_the_run_open(self):
        self.build_all()
        self.p.write(SPEC + "review/final.md", "- major: [requirement] src/wordfreq.py:1 wrong\n")
        r = self.p.slice("commit", "final")
        self.assertEqual(r.returncode, 1)
        self.assertIn("open major finding", r.stderr)
        self.p.write(SPEC + "review/final.md", REVIEW_OK)
        self.p.write(SPEC + "review/final.tests.md", "- major: [tests] test_S1_counts_words passes a wrong version\n")
        self.assertEqual(self.p.slice("gate", "final").returncode, 1)
        self.assertEqual(self.next(), "final-review")

    def test_a_failing_test_refuses_commit_final(self):
        self.build_all()
        self.p.write("src/wordfreq.py", fixture.STUB)
        self.p.write(SPEC + "review/final.md", REVIEW_OK)
        r = self.p.slice("commit", "final")
        self.assertEqual(r.returncode, 1)
        self.assertIn("tests outside the slice fail", r.stderr)

    def test_commit_final_ends_the_run_with_one_commit(self):
        self.build_all()
        self.p.write(SPEC + "review/final.md", "# final\n\n- minor: [architecture] src/wordfreq.py:1 a long name\n")
        r = self.p.slice("commit", "final", "--summary", "No major finding.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("final committed: Final review: 001-wordfreq", r.stdout)
        self.assertEqual(self.next(), "done")
        log = fixture.git(self.p.root, "log", "-1", "--format=%s%n%b")
        self.assertIn("Final review: 001-wordfreq", log)
        self.assertIn("Spec: 001-wordfreq", log)
        self.assertNotIn("Slice:", log)
        self.assertEqual(fixture.git(self.p.root, "status", "--porcelain", "--", "slice", "src", "tests"), "")
        self.assertIn("- Final review: done", self.p.read(SPEC + "slices.md"))
        self.assertEqual(self.p.slice("commit", "final").returncode, 1)
        self.assertEqual(self.p.slice("gate", "final").returncode, 0)
        self.assertEqual(json.loads(self.p.slice("outcomes", "--json").stdout)["S1"]["commits"], 1)

    def test_the_review_round_limit_stops_the_final_review(self):
        self.build_all()
        for n in (1, 2, 3):
            r = self.p.slice("round", "final", "review")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("final review round %d of 3" % n, r.stdout)
        r = self.p.slice("round", "final", "review")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(self.next(), "stop final: no review rounds left: 3 used")
        self.assertEqual(self.p.slice("commit", "final").returncode, 1)
        self.assertEqual(self.p.slice("round", "final", "test").returncode, 2)
        self.assertEqual(self.p.slice("resume", "final").returncode, 0)
        self.assertEqual(self.next(), "final-review")
        self.assertIn("[review rounds 0/3]", self.p.slice("status").stdout.splitlines()[-2])
        self.assertEqual(self.p.slice("resume", "final").returncode, 1)

    def test_the_round_lines_do_not_change_a_slice(self):
        before = self.p.read(SPEC + "slices.md")
        self.p.slice("round", "final", "review")
        after = self.p.read(SPEC + "slices.md")
        self.assertEqual(after.replace("- Final review rounds: 1\n\n", ""), before)

    def test_test_final_shows_each_test_with_its_message(self):
        r = self.p.slice("test", "final")
        self.assertEqual(r.returncode, 1)
        self.assertIn("final: 3 tests, 0 passed, 3 not passed", r.stdout)
        self.assertNotIn("regressions", r.stdout)
        self.p.write("src/wordfreq.py", fixture.GOOD)
        self.assertEqual(self.p.slice("test", "final").returncode, 0)

    def test_a_stopped_slice_comes_before_the_final_review(self):
        self.p.write("src/wordfreq.py", fixture.GOOD)
        self.p.slice("commit", "S1")
        self.p.slice("set", "S2", "stopped", "--reason", "a question")
        self.assertEqual(self.next(), "stop S2: a question")

    def test_a_slice_built_after_the_final_review_opens_it_again(self):
        self.build_all()
        self.p.write(SPEC + "review/final.md", REVIEW_OK)
        self.assertEqual(self.p.slice("commit", "final").returncode, 0)
        text = self.p.read(SPEC + "slices.md").replace("- Status: done", "- Status: building", 1)
        self.p.write(SPEC + "slices.md", text)
        self.assertEqual(self.next(), "build S1")
        self.assertEqual(self.p.slice("commit", "S1").returncode, 0)
        self.assertEqual(self.next(), "final-review")


class RolesHardOnly(Base):
    policy = {"roles": "hard-only"}

    def test_the_session_writes_a_standard_slice_and_the_agents_a_hard_slice(self):
        self.assertEqual(self.unit(), {"tier": "hard", "review_now": True, "session_writes": False})
        self.p.write("src/wordfreq.py", fixture.GOOD)
        self.assertEqual(self.p.slice("commit", "S1").returncode, 0)
        self.assertEqual(self.unit(), {"tier": "standard", "review_now": True, "session_writes": True})

    def test_with_both_policies_the_final_review_of_standard_slices_is_for_the_session(self):
        override(self.p.root, roles="hard-only", review="final")
        self.p.write(SPEC + "slices.md", fixture.SLICES)
        self.assertEqual(self.unit(), {"tier": "standard", "review_now": False, "session_writes": True})
        self.build_all()
        found = self.unit()
        self.assertTrue(found.pop("diff_base"))
        self.assertEqual(found, {"tier": "standard", "review_now": True, "session_writes": True})


class Guard(unittest.TestCase):
    """The guard reads the policy roles. It refuses a write of the main session only while a hard
    slice is building or in review."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        for folder in ("slice/001-wordfreq", "src", "tests"):
            (self.root / folder).mkdir(parents=True)
        (self.root / "slice/config.md").write_text(fixture.CONFIG.replace(
            "- source folders: `src`\n", "- source folders: `src`\n- source files: `package.json`\n"))
        self.slices("building", "planned")

    def slices(self, s1, s2):
        text = MIXED.replace("- Status: planned", "- Status: %s" % s1, 1)
        text = text.replace("- Status: planned", "- Status: %s" % s2, 1)
        (self.root / "slice/001-wordfreq/slices.md").write_text(text)

    def ok(self, agent, tool, **tool_input):
        return guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(self.root),
                             "tool_input": tool_input})

    def writes(self, agent=None):
        return [self.ok(agent, "Write", file_path=path)[0]
                for path in ("tests/test_a.py", "src/a.py", "package.json")]

    def test_with_the_default_the_main_session_is_free_on_a_hard_slice(self):
        self.assertEqual(self.writes(), [True, True, True])
        override(self.root, roles="always")
        self.assertEqual(self.writes(), [True, True, True])
        self.assertEqual(self.writes(""), [True, True, True])

    def test_hard_only_refuses_the_main_session_on_a_hard_slice(self):
        override(self.root, roles="hard-only")
        for status in ("building", "review"):
            self.slices(status, "planned")
            self.assertEqual(self.writes(), [False, False, False], status)
            self.assertEqual(self.writes(""), [False, False, False], status)
        allowed, reason = self.ok(None, "Edit", file_path="src/a.py")
        self.assertFalse(allowed)
        self.assertIn("S1 is a hard slice", reason)
        self.assertFalse(self.ok(None, "NotebookEdit", notebook_path="src/a.ipynb")[0])

    def test_hard_only_permits_the_main_session_on_a_standard_slice(self):
        override(self.root, roles="hard-only")
        for s1, s2 in (("planned", "planned"), ("done", "done")):
            self.slices(s1, s2)
            self.assertEqual(self.writes(), [True, True, True], (s1, s2))

    def test_hard_only_keeps_the_main_session_out_of_the_tests_of_a_standard_slice(self):
        override(self.root, roles="hard-only")
        for s1, s2 in (("done", "building"), ("done", "review")):
            self.slices(s1, s2)
            self.assertEqual(self.writes(), [False, True, True], (s1, s2))
        allowed, reason = self.ok(None, "Write", file_path="tests/test_a.py")
        self.assertFalse(allowed)
        self.assertIn("slice:test-writer writes its tests", reason)
        self.assertTrue(self.ok("slice:test-writer", "Write", file_path="tests/test_a.py")[0])

    def test_hard_only_leaves_the_other_paths_and_tools_alone(self):
        override(self.root, roles="hard-only")
        self.assertTrue(self.ok(None, "Write", file_path="README.md")[0])
        self.assertTrue(self.ok(None, "Write", file_path="slice/001-wordfreq/spec.md")[0])
        self.assertTrue(self.ok(None, "Read", file_path="tests/test_a.py")[0])
        self.assertTrue(self.ok(None, "Bash", command="cat tests/test_a.py")[0])

    def test_hard_only_does_not_change_the_agents(self):
        override(self.root, roles="hard-only")
        self.assertTrue(self.ok("slice:implementer", "Write", file_path="src/a.py")[0])
        self.assertFalse(self.ok("slice:implementer", "Write", file_path="tests/test_a.py")[0])
        self.assertTrue(self.ok("slice:test-writer", "Write", file_path="tests/test_a.py")[0])
        self.assertFalse(self.ok("slice:test-writer", "Read", file_path="src/a.py")[0])
        self.assertTrue(self.ok("slice:reviewer", "Write", file_path="slice/001-wordfreq/review/S1.md")[0])
        self.slices("done", "building")
        self.assertFalse(self.ok("slice:implementer", "Read", file_path="tests/test_a.py")[0])

    def test_an_override_that_cannot_load_leaves_the_main_session_free(self):
        (self.root / "slice/workflow.json").write_text("{not json")
        self.assertEqual(self.writes(), [True, True, True])


if __name__ == "__main__":
    unittest.main()
