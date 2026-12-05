"""Tests for pdlc's role guard. Run: python3 -m unittest discover plugins/pdlc/tests"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUARD = Path(__file__).parent.parent / "hooks/guard.py"
spec = importlib.util.spec_from_file_location("guard", GUARD)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

CONFIG = """# pdlc config

## Checks

- all: `npm test`
- check folders: `test/`, `e2e/`
"""


class Guard(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = Path(self.tmp.name)
        (self.cwd / "pdlc").mkdir()
        (self.cwd / "pdlc/config.md").write_text(CONFIG)

    def tearDown(self):
        self.tmp.cleanup()

    def ok(self, agent, tool, **tool_input):
        return guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(self.cwd),
                             "tool_input": tool_input})[0]

    # test-writer: never sees app code, writes only checks

    def test_test_writer_reads_specs_and_checks(self):
        self.assertTrue(self.ok("pdlc:test-writer", "Read", file_path="pdlc/changes/CH-0001-x/change.md"))
        self.assertTrue(self.ok("pdlc:test-writer", "Read", file_path="test/greet.test.js"))
        self.assertTrue(self.ok("pdlc:test-writer", "Glob", pattern="**/*.js", path="e2e"))

    def test_test_writer_cannot_read_app_code(self):
        self.assertFalse(self.ok("pdlc:test-writer", "Read", file_path="src/greet.js"))
        self.assertFalse(self.ok("pdlc:test-writer", "Grep", pattern="greet"))
        self.assertFalse(self.ok("pdlc:test-writer", "Glob", pattern="src/**/*.js"))
        self.assertFalse(self.ok("pdlc:test-writer", "Read", file_path="test/../src/greet.js"))

    def test_test_writer_globs_from_the_root_when_the_pattern_lists_only_its_folders(self):
        root = str(self.cwd)
        self.assertTrue(self.ok("pdlc:test-writer", "Glob", pattern=root + "/test/**"))
        self.assertTrue(self.ok("pdlc:test-writer", "Glob",
                                pattern=root + "/{pdlc/changes/*/change.md,pdlc/specs/**/*.md,pdlc/config.md}"))
        self.assertTrue(self.ok("pdlc:test-writer", "Glob", pattern="pdlc/specs/design/DES-pdlc-ids.md"))

    def test_test_writer_cannot_glob_a_pattern_that_lists_app_code(self):
        self.assertFalse(self.ok("pdlc:test-writer", "Glob", pattern="*"))
        self.assertFalse(self.ok("pdlc:test-writer", "Glob", pattern="{test,src}/*.js"))
        self.assertFalse(self.ok("pdlc:test-writer", "Glob", pattern=str(self.cwd) + "/**/*.js"))

    def test_test_writer_cannot_read_reviews(self):
        self.assertFalse(self.ok("pdlc:test-writer", "Read",
                                 file_path="pdlc/changes/CH-0001-x/review/security/packet.md"))

    def test_test_writer_cannot_grep_a_folder_that_holds_reviews(self):
        for folder in ("pdlc", "pdlc/changes", "pdlc/changes/CH-0001-x/review", "pdlc/acceptance"):
            self.assertFalse(self.ok("pdlc:test-writer", "Grep", pattern="Wrong", path=folder), folder)
        self.assertTrue(self.ok("pdlc:test-writer", "Grep", pattern="Wrong", path="pdlc/specs"))
        self.assertTrue(self.ok("pdlc:test-writer", "Glob", pattern="pdlc/changes/*/change.md"))

    def test_test_writer_writes_only_checks(self):
        self.assertTrue(self.ok("pdlc:test-writer", "Write", file_path="test/cli.test.js"))
        self.assertFalse(self.ok("pdlc:test-writer", "Write", file_path="src/cli.js"))
        self.assertFalse(self.ok("pdlc:test-writer", "Edit", file_path="pdlc/specs/jobs/JOB-x.md"))

    # builder: never edits checks or pdlc files

    def test_builder_writes_app_code_but_not_checks(self):
        self.assertTrue(self.ok("pdlc:builder", "Edit", file_path="src/cli.js"))
        self.assertTrue(self.ok("pdlc:builder", "Read", file_path="test/cli.test.js"))
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="test/cli.test.js"))
        self.assertFalse(self.ok("pdlc:builder", "Write", file_path="e2e/flow.spec.js"))
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="pdlc/specs/jobs/JOB-x.md"))

    # reviewer: reads only its packet, writes only its result

    def test_reviewer_reads_only_packets_and_frames(self):
        base = "pdlc/changes/CH-0001-x/"
        self.assertTrue(self.ok("pdlc:reviewer", "Read", file_path=base + "review/security/packet.md"))
        self.assertTrue(self.ok("pdlc:reviewer", "Read", file_path=base + "frames/01.png"))
        self.assertFalse(self.ok("pdlc:reviewer", "Read", file_path=base + "review/quality/result.md"))
        self.assertFalse(self.ok("pdlc:reviewer", "Read", file_path="src/cli.js"))
        self.assertFalse(self.ok("pdlc:reviewer", "Grep", pattern="x", path="src"))

    def test_reviewer_writes_only_a_result(self):
        base = "pdlc/changes/CH-0001-x/review/security/"
        self.assertTrue(self.ok("pdlc:reviewer", "Write", file_path=base + "result.md"))
        self.assertFalse(self.ok("pdlc:reviewer", "Write", file_path=base + "packet.md"))
        self.assertFalse(self.ok("pdlc:reviewer", "Edit", file_path="src/cli.js"))

    # the project is found from the files, not only from the agent's working folder

    def ok_from(self, cwd, agent, tool, **tool_input):
        return guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(cwd),
                             "tool_input": tool_input})[0]

    def test_lanes_hold_when_the_agent_starts_inside_pdlc(self):
        inner = self.cwd / "pdlc"
        spec = str(self.cwd / "pdlc/changes/CH-0001-x/change.md")
        self.assertTrue(self.ok_from(inner, "pdlc:test-writer", "Read", file_path=spec))
        self.assertTrue(self.ok_from(inner, "pdlc:test-writer", "Read", file_path="config.md"))
        self.assertFalse(self.ok_from(inner, "pdlc:test-writer", "Read",
                                      file_path=str(self.cwd / "src/greet.js")))
        self.assertFalse(self.ok_from(inner, "pdlc:builder", "Edit",
                                      file_path=str(self.cwd / "test/greet.test.js")))
        self.assertFalse(self.ok_from(inner, "pdlc:builder", "Edit", file_path="specs/jobs/JOB-x.md"))

    def test_lanes_hold_when_the_agent_starts_outside_the_project(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            spec = str(self.cwd / "pdlc/changes/CH-0001-x/change.md")
            packet = str(self.cwd / "pdlc/changes/CH-0001-x/review/security/packet.md")
            self.assertTrue(self.ok_from(elsewhere, "pdlc:test-writer", "Read", file_path=spec))
            self.assertTrue(self.ok_from(elsewhere, "pdlc:reviewer", "Read", file_path=packet))
            self.assertFalse(self.ok_from(elsewhere, "pdlc:builder", "Write",
                                          file_path=str(self.cwd / "e2e/flow.spec.js")))

    def test_a_path_outside_the_project_says_so(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            allowed, reason = guard.decide({
                "agent_type": "pdlc:test-writer", "tool_name": "Read", "cwd": str(self.cwd),
                "tool_input": {"file_path": str(Path(elsewhere) / "pdlc/changes/CH-0001-x/change.md")}})
        self.assertFalse(allowed)
        self.assertIn("outside the project", reason)

    def test_builder_and_recon_keep_their_lanes_outside_the_project(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            scratch = str(Path(elsewhere) / "scratch.txt")
            self.assertTrue(self.ok("pdlc:builder", "Write", file_path=scratch))
            self.assertTrue(self.ok("pdlc:recon", "Read", file_path=scratch))

    # acceptance files are checks: the test writer writes them, the builder cannot

    def with_acceptance_line(self):
        (self.cwd / "pdlc/config.md").write_text(
            CONFIG + "- acceptance file: `acceptance/{intent}.acceptance.js` (the acceptance checks "
                     "of one intent)\n")

    def test_the_test_writer_reads_and_writes_the_acceptance_file_of_the_config(self):
        self.with_acceptance_line()
        self.assertTrue(self.ok("pdlc:test-writer", "Write", file_path="acceptance/IN-0001.acceptance.js"))
        self.assertTrue(self.ok("pdlc:test-writer", "Read", file_path="acceptance/IN-0002.acceptance.js"))
        self.assertFalse(self.ok("pdlc:test-writer", "Write", file_path="acceptance/helpers.js"))

    def test_the_builder_cannot_change_the_acceptance_file_of_the_config(self):
        self.with_acceptance_line()
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="acceptance/IN-0001.acceptance.js"))
        self.assertTrue(self.ok("pdlc:builder", "Read", file_path="acceptance/IN-0001.acceptance.js"))
        self.assertTrue(self.ok("pdlc:builder", "Edit", file_path="acceptance/helpers.js"))

    def test_a_file_named_for_the_acceptance_of_an_intent_is_a_check_without_the_config_line(self):
        self.assertFalse(self.ok("pdlc:builder", "Write", file_path="acceptance_IN_0001.py"))
        self.assertFalse(self.ok("pdlc:builder", "Write", file_path="e2e2/IN-0003.acceptance.js"))
        self.assertTrue(self.ok("pdlc:test-writer", "Write", file_path="acceptance_IN_0001.py"))
        self.assertTrue(self.ok("pdlc:builder", "Write", file_path="src/acceptance.py"))

    def test_reviewer_reads_the_acceptance_packet_and_writes_its_result(self):
        base = "pdlc/acceptance/IN-0001-reset/review/tests/"
        self.assertTrue(self.ok("pdlc:reviewer", "Read", file_path=base + "packet.md"))
        self.assertTrue(self.ok("pdlc:reviewer", "Write", file_path=base + "result.md"))
        self.assertFalse(self.ok("pdlc:reviewer", "Write", file_path=base + "packet.md"))

    def test_test_writer_cannot_read_the_acceptance_review(self):
        self.assertFalse(self.ok("pdlc:test-writer", "Read",
                                 file_path="pdlc/acceptance/IN-0001-reset/review/tests/result.md"))

    # recon: read only

    def test_recon_never_writes(self):
        self.assertTrue(self.ok("pdlc:recon", "Read", file_path="src/cli.js"))
        self.assertFalse(self.ok("pdlc:recon", "Write", file_path="notes.md"))

    # everyone else is untouched

    def test_other_agents_and_the_main_session_are_allowed(self):
        self.assertTrue(self.ok(None, "Edit", file_path="test/cli.test.js"))
        self.assertTrue(self.ok("general-purpose", "Read", file_path="src/cli.js"))

    def test_default_check_folders_without_config(self):
        (self.cwd / "pdlc/config.md").unlink()
        self.assertTrue(self.ok("pdlc:test-writer", "Write", file_path="tests/test_x.py"))
        self.assertFalse(self.ok("pdlc:builder", "Write", file_path="tests/test_x.py"))

    def test_reads_the_check_folder_line_as_the_template_writes_it(self):
        (self.cwd / "pdlc/config.md").write_text(
            "## Checks\n\n- check folders: `test/` (where checks live; only the test writer may change them)\n")
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="test/a.test.js"))
        self.assertTrue(self.ok("pdlc:test-writer", "Write", file_path="test/a.test.js"))

    def test_an_unwritable_log_still_blocks(self):
        env = dict(__import__("os").environ, PDLC_GUARD_LOG="/nonexistent-dir/guard.log")
        run = subprocess.run([sys.executable, str(GUARD)], capture_output=True, text=True, env=env,
                             input=json.dumps({"agent_type": "pdlc:builder", "tool_name": "Edit",
                                               "cwd": str(self.cwd),
                                               "tool_input": {"file_path": "test/a.js"}}))
        self.assertEqual(run.returncode, 2)

    def test_blocking_exits_2_with_a_reason(self):
        run = subprocess.run([sys.executable, str(GUARD)], capture_output=True, text=True,
                             input=json.dumps({"agent_type": "pdlc:builder", "tool_name": "Edit",
                                               "cwd": str(self.cwd),
                                               "tool_input": {"file_path": "test/a.js"}}))
        self.assertEqual(run.returncode, 2)
        self.assertIn("builder", run.stderr)



# The lanes come from the workflow schema: roles, path sets, and barriers.

BIN = Path(__file__).parent.parent / "skills/init/references/bin"
engine_spec = importlib.util.spec_from_file_location("pdlc_workflow_engine", BIN / "workflow.py")
engine = importlib.util.module_from_spec(engine_spec)
engine_spec.loader.exec_module(engine)


class LanesFromTheWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = Path(self.tmp.name)
        (self.cwd / "pdlc").mkdir()
        (self.cwd / "pdlc/config.md").write_text(CONFIG)

    def tearDown(self):
        self.tmp.cleanup()

    def ok(self, agent, tool, **tool_input):
        return guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(self.cwd),
                             "tool_input": tool_input})[0]

    def override(self, layer):
        path = self.cwd / "pdlc/workflow.json"
        path.write_text(layer if isinstance(layer, str) else json.dumps(layer))
        return path

    def test_the_default_workflow_holds_the_roles_and_barriers(self):
        data = engine.load(BIN / "workflow.json")
        agents = {role["agent"] for role in data["roles"].values()}
        self.assertTrue({"pdlc:test-writer", "pdlc:builder", "pdlc:reviewer", "pdlc:recon"} <= agents)
        barriers = {(b["role"], b["deny"], b["paths"]) for b in data["barriers"]}
        self.assertIn(("builder", "write", "checks"), barriers)
        self.assertIn(("builder", "write", "acceptance"), barriers)
        self.assertIn(("test-writer", "read", "reviews"), barriers)
        self.assertEqual(engine.effective(data, stage="build")["role"], "builder")
        self.assertEqual(engine.effective(data, stage="tests")["role"], "test-writer")
        self.assertEqual(engine.effective(data, stage="acceptance")["role"], "test-writer")
        self.assertEqual(engine.effective(data, stage="verify")["role"], "reviewer")
        for item in list(data["roles"].values()) + data["barriers"]:
            self.assertTrue(item.get("note"), item)

    def test_an_override_cannot_let_the_builder_write_a_check(self):
        layer = self.override({"roles": {"builder": {"write": ["app", "checks"]}}})
        with self.assertRaises(engine.WorkflowError) as refused:
            engine.load(BIN / "workflow.json", layer)
        self.assertIn("barrier", str(refused.exception))
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="test/cli.test.js"))
        self.assertFalse(self.ok("pdlc:builder", "Write", file_path="e2e/flow.spec.js"))

    def test_an_override_cannot_empty_a_path_set_that_a_barrier_names(self):
        self.override({"paths": {"checks": {"globs": ["nothing-here/**"]}}})
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="test/cli.test.js"))

    def test_an_override_cannot_widen_a_protected_role(self):
        # The engine protects each role that a barrier names, so the closed read list of the test
        # writer holds: it never reads app code, also under an override.
        self.assertFalse(self.ok("pdlc:test-writer", "Read", file_path="docs/guide.md"))
        self.override({"paths": {"docs": {"globs": ["docs/**"]}},
                       "roles": {"test-writer": {"read": ["pdlc", "checks", "acceptance", "docs"]}}})
        self.assertFalse(self.ok("pdlc:test-writer", "Read", file_path="docs/guide.md"))
        self.assertFalse(self.ok("pdlc:test-writer", "Read", file_path="src/greet.js"))

    def test_a_broken_workflow_fails_closed_for_the_pdlc_agents(self):
        self.override("{ not json")
        for agent, tool, path in (("pdlc:test-writer", "Read", "pdlc/changes/CH-0001-x/change.md"),
                                  ("pdlc:builder", "Edit", "src/cli.js"),
                                  ("pdlc:recon", "Read", "src/cli.js"),
                                  ("pdlc:reviewer", "Read", "pdlc/changes/CH-0001-x/review/security/packet.md")):
            allowed, reason = guard.decide({"agent_type": agent, "tool_name": tool, "cwd": str(self.cwd),
                                            "tool_input": {"file_path": path}})
            self.assertFalse(allowed, agent)
            self.assertIn("workflow", reason)
        self.assertTrue(self.ok(None, "Edit", file_path="test/cli.test.js"))
        self.assertTrue(self.ok("general-purpose", "Read", file_path="src/cli.js"))

    def test_a_path_set_of_an_unknown_config_field_fails_closed(self):
        self.override({"paths": {"extra": {"config": "no such field"}},
                       "roles": {"recon": {"read": ["anything", "extra"]}}})
        self.assertFalse(self.ok("pdlc:recon", "Read", file_path="src/cli.js"))
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="src/cli.js"))

    def test_a_barrier_of_an_unknown_path_set_fails_closed(self):
        self.override({"barriers": [{"id": "extra", "role": "recon", "deny": "read", "paths": "nowhere"}]})
        self.assertFalse(self.ok("pdlc:recon", "Read", file_path="src/cli.js"))

    def test_the_guard_uses_the_workflow_of_the_project_bin(self):
        bin_dir = self.cwd / "pdlc/bin"
        bin_dir.mkdir()
        for name in ("workflow.py", "workflow.json", "workflow.roles.json"):
            (bin_dir / name).write_text((BIN / name).read_text())
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="pdlc/specs/jobs/JOB-x.md"))
        roles = json.loads((bin_dir / "workflow.roles.json").read_text())
        roles["barriers"] = [b for b in roles["barriers"] if b["paths"] != "pdlc"]
        (bin_dir / "workflow.roles.json").write_text(json.dumps(roles))
        self.assertTrue(self.ok("pdlc:builder", "Edit", file_path="pdlc/specs/jobs/JOB-x.md"))
        self.assertFalse(self.ok("pdlc:builder", "Edit", file_path="test/cli.test.js"))

    def test_the_hook_blocks_the_builder_under_a_weakening_override(self):
        self.override({"roles": {"builder": {"write": ["app", "checks"]}}})
        run = subprocess.run([sys.executable, str(GUARD)], capture_output=True, text=True,
                             input=json.dumps({"agent_type": "pdlc:builder", "tool_name": "Edit",
                                               "cwd": str(self.cwd),
                                               "tool_input": {"file_path": "test/a.js"}}))
        self.assertEqual(run.returncode, 2)
        self.assertIn("barrier", run.stderr)


if __name__ == "__main__":
    unittest.main()
