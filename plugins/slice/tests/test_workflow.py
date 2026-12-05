"""Tests for workflow.json: slice.py and the guard take their order, gates, limits, and barriers from it.

Each test that changes the workflow changes a copy of the plugin folder, because slice.py reads the
workflow at its plugin root."""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import fixture
from fixture import Project

PLUGIN = fixture.PLUGIN
REPO = PLUGIN.parent.parent
ENGINE = REPO / "shared" / "workflow" / "workflow.py"


class Copy:
    """A copy of the plugin folder (bin, hooks, workflow.json), with an edited workflow."""

    def __init__(self, edit=None, text=None):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve() / "slice-plugin"
        for part in ("bin", "hooks"):
            shutil.copytree(PLUGIN / part, self.root / part,
                            ignore=shutil.ignore_patterns("__pycache__"))
        data = json.loads((PLUGIN / "workflow.json").read_text())
        if edit:
            edit(data)
        (self.root / "workflow.json").write_text(text if text is not None else json.dumps(data))

    def slice(self, project, *args):
        return subprocess.run([sys.executable, str(self.root / "bin" / "slice.py"), *args], cwd=project.root,
                              capture_output=True, text=True)

    def guard(self):
        spec = importlib.util.spec_from_file_location("slice_guard_copy", self.root / "hooks" / "guard.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def close(self):
        self._tmp.cleanup()


def rename_stage(data, old, new):
    for stage in data["stages"]:
        if stage["id"] == old:
            stage["id"] = new
    for rules in data["routes"].values():
        for rule in rules:
            if rule["then"] == old:
                rule["then"] = new
    for checkpoint in data["checkpoints"]:
        if checkpoint.get("stage") == old:
            checkpoint["stage"] = new


class Base(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.addCleanup(self.p.close)

    def copy(self, edit=None, text=None):
        c = Copy(edit, text)
        self.addCleanup(c.close)
        return c


class TheFile(unittest.TestCase):
    def test_the_workflow_is_valid(self):
        r = subprocess.run([sys.executable, str(ENGINE), "validate", str(PLUGIN / "workflow.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "valid", r.stdout)

    def test_the_view_is_current(self):
        r = subprocess.run([sys.executable, str(ENGINE), "render", str(PLUGIN / "workflow.json"),
                            "--out", str(PLUGIN / "WORKFLOW.md"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_the_policy_holds_the_limits_and_the_delivery(self):
        data = json.loads((PLUGIN / "workflow.json").read_text())
        self.assertEqual(data["policy"], {"test_rounds": 5, "review_rounds": 3, "delivery": "commit-on-branch",
                                          "test_order": "blind-after", "mutation": "off"})
        self.assertEqual([c["kind"] for c in data["checkpoints"]], ["ratify"])


class Next(Base):
    def test_a_renamed_stage_is_the_name_that_next_prints(self):
        c = self.copy(lambda d: rename_stage(d, "build", "make"))
        r = c.slice(self.p, "next")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "make S1")
        self.p.write("slice/001-wordfreq/spec.md", "# Spec\n\nStatus: draft\n")
        c = self.copy(lambda d: rename_stage(d, "spec", "write-spec"))
        self.assertEqual(c.slice(self.p, "next").stdout.strip(), "write-spec")

    def test_a_workflow_that_cannot_load_is_a_record_error(self):
        c = self.copy(text="{not json")
        r = c.slice(self.p, "next")
        self.assertEqual(r.returncode, 2)
        self.assertIn("workflow", r.stderr)


class Rounds(Base):
    def limit_two(self, data):
        data["policy"]["test_rounds"] = 2

    def test_the_test_round_limit_comes_from_the_policy(self):
        c = self.copy(self.limit_two)
        for n in (1, 2):
            r = c.slice(self.p, "round", "S1", "test")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("S1 test round %d of 2" % n, r.stdout)
        r = c.slice(self.p, "round", "S1", "test")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no test rounds left: 2 used", r.stderr)
        self.assertEqual(c.slice(self.p, "next").stdout.strip(), "stop S1: no test rounds left: 2 used")
        self.assertIn("[test rounds 2/2, review rounds 0/3]", c.slice(self.p, "status").stdout)

    def test_with_no_round_limit_gate_a_round_has_no_limit(self):
        def edit(data):
            self.limit_two(data)
            data["gates"] = [g for g in data["gates"] if g["kind"] != "round-limit"]
        c = self.copy(edit)
        for n in (1, 2, 3):
            self.assertEqual(c.slice(self.p, "round", "S1", "test").returncode, 0)


class Override(Base):
    """slice/workflow.json in the project changes only what it names."""

    def override(self, layer):
        (Path(self.p.root) / "slice/workflow.json").write_text(json.dumps(layer))

    def test_the_project_override_sets_the_round_limit(self):
        self.override({"schema": "pskills-workflow/1", "policy": {"test_rounds": 1}})
        self.assertEqual(self.p.slice("round", "S1", "test").returncode, 0)
        r = self.p.slice("round", "S1", "test")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no test rounds left: 1 used", r.stderr)

    def test_next_json_shows_the_policy_of_the_override(self):
        self.override({"schema": "pskills-workflow/1", "policy": {"review_rounds": 2}})
        found = json.loads(self.p.slice("next", "--json").stdout)
        self.assertEqual(found["effective"]["policy"]["review_rounds"], 2)

    def test_red_first_is_refused_with_the_supported_value(self):
        self.override({"schema": "pskills-workflow/1", "policy": {"test_order": "red-first"}})
        r = self.p.slice("next")
        self.assertEqual(r.returncode, 2)
        self.assertIn("test_order", r.stderr)
        self.assertIn("supports only blind-after", r.stderr)

    def test_an_override_that_breaks_a_barrier_is_a_record_error(self):
        self.override({"schema": "pskills-workflow/1", "barriers": [{"id": "implementer-no-tests", "remove": True}]})
        r = self.p.slice("next")
        self.assertEqual(r.returncode, 2)
        self.assertIn("workflow", r.stderr)


class Gates(Base):
    def setUp(self):
        super().setUp()
        self.p.write("src/wordfreq.py", fixture.GOOD)
        self.p.write("slice/001-wordfreq/review/S1.md", "- major: the count is wrong\n")

    def test_a_removed_gate_is_not_checked(self):
        r = self.p.slice("commit", "S1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("open major finding", r.stderr)
        c = self.copy(lambda d: d.update(gates=[g for g in d["gates"] if g["kind"] != "no-open-major"]))
        r = c.slice(self.p, "commit", "S1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("S1 committed", r.stdout)

    def test_a_gate_kind_that_slice_does_not_run_refuses_the_commit(self):
        c = self.copy(lambda d: d["gates"].append({"id": "approved", "kind": "human-approval", "at": "commit"}))
        self.p.write("slice/001-wordfreq/review/S1.md", "none\n")
        r = c.slice(self.p, "commit", "S1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("human-approval", r.stderr)


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root / "slice").mkdir()
        (self.root / "slice/config.md").write_text(fixture.CONFIG)
        (self.root / "src").mkdir()
        (self.root / "tests").mkdir()

    def ok(self, guard, agent, tool="Read", **tool_input):
        return guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(self.root),
                             "tool_input": tool_input})[0]

    def test_the_guard_fails_closed_when_the_workflow_cannot_load(self):
        c = Copy(text="{not json")
        self.addCleanup(c.close)
        guard = c.guard()
        for agent in ("slice:implementer", "slice:test-writer"):
            self.assertFalse(self.ok(guard, agent, file_path="README.md"), agent)
            self.assertFalse(self.ok(guard, agent, "Bash", command="ls"), agent)
        self.assertTrue(self.ok(guard, "slice:reviewer", file_path="tests/test_a.py"))
        self.assertTrue(self.ok(guard, None, file_path="tests/test_a.py"))

    def test_the_guard_fails_closed_when_the_engine_is_missing(self):
        c = Copy()
        self.addCleanup(c.close)
        (c.root / "bin" / "workflow.py").unlink()
        sys.modules.pop("workflow", None)
        self.addCleanup(sys.modules.pop, "workflow", None)
        saved = list(sys.path)
        self.addCleanup(setattr, sys, "path", saved)
        sys.path[:] = [p for p in sys.path if not p.endswith("bin")]
        guard = c.guard()
        self.assertFalse(self.ok(guard, "slice:implementer", file_path="src/a.py"))
        self.assertTrue(self.ok(guard, None, file_path="tests/test_a.py"))

    def test_a_new_barrier_in_the_workflow_hides_the_folder(self):
        def edit(data):
            data["roles"]["reviewer"]["read"].remove("tests")
            data["barriers"].append({"id": "reviewer-no-tests", "role": "reviewer", "deny": "read",
                                     "paths": "tests"})
        c = Copy(edit)
        self.addCleanup(c.close)
        guard = c.guard()
        self.assertFalse(self.ok(guard, "slice:reviewer", file_path="tests/test_a.py"))
        self.assertTrue(self.ok(guard, "slice:reviewer", file_path="src/a.py"))


if __name__ == "__main__":
    unittest.main()
