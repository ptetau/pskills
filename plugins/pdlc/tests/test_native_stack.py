"""Tests for the native-stack delivery mode: the policy, and the GitHub calls of native_stack.py.
Each GitHub call goes to a fake. Run: python3 -m unittest discover plugins/pdlc/tests"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).parent.parent
BIN = PLUGIN / "skills/init/references/bin"
GIT_ENV = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "commit.gpgsign", "GIT_CONFIG_VALUE_0": "false"}

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("native_stack", BIN / "native_stack.py")
native_stack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native_stack)

REPO = "repos/{owner}/{repo}"
CHANGES = ("CH-0001", "CH-0002", "CH-0003")


def intent_text():
    return ("# IN-0001 · Thing\n\nStatus: in review · Ticket: none · Branch: none · Added: 2026-10-10\n\n"
            "## Changes\n\n" + "".join("- %s · part\n" % c for c in CHANGES))


def change_text(change_id, status, branch):
    return ("# %s · part\n\nIntent: IN-0001 · Scope: CAP-x · Status: %s · Ticket: none · Branch: %s · "
            "Base: main\n\n## Requirements\n" % (change_id, status, branch))


def branch_of(change_id):
    return "pdlc/%s-part" % change_id


def pulls_call(change_id):
    return ("GET", "%s/pulls?head={owner}:%s&state=all" % (REPO, branch_of(change_id)), None)


class FakeGitHub:
    """Answers each call from its records, and keeps each call in order."""

    def __init__(self, pulls, stacks=()):
        self.pulls = pulls      # branch -> pull request number, or (number, merged)
        self.stacks = list(stacks)
        self.calls = []

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if path.startswith(REPO + "/pulls?head="):
            branch = path.split("{owner}:", 1)[1].split("&", 1)[0]
            found = self.pulls.get(branch)
            if found is None:
                return []
            number, merged = found if isinstance(found, tuple) else (found, False)
            return [{"number": number, "state": "closed" if merged else "open",
                     "merged_at": "2026-12-01T00:00:00Z" if merged else None, "head": {"sha": "sha%d" % number}}]
        if path.startswith(REPO + "/stacks?pull_request="):
            number = int(path.split("=", 1)[1])
            return [s for s in self.stacks if number in [p["number"] for p in s["pull_requests"]]]
        if method == "POST" and path == REPO + "/stacks":
            return {"number": 9, "open": True, "pull_requests": [{"number": n} for n in body["pull_requests"]]}
        if method == "POST" and path.endswith("/add"):
            return {"number": 7, "open": True}
        if method == "PUT" and path.endswith("/merge-async"):
            return {"status": "enqueued", "details": {"message": "The stack is in the merge queue."}}
        raise AssertionError("unexpected call %s %s" % (method, path))


def stack_of(number, *pulls):
    return {"number": number, "open": True, "pull_requests": [{"number": n, "state": "open"} for n in pulls]}


class Project(unittest.TestCase):
    """A pdlc project with one intent of three stacked changes, each on its own branch."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write("pdlc/config.md", "# pdlc config\n")
        self.write("pdlc/inbox/IN-0001-thing.md", intent_text())
        for change_id in CHANGES:
            self.write("pdlc/changes/%s-part/change.md" % change_id, change_text(change_id, "planned", "none"))
        self.git("init", "-q", "-b", "main")
        self.commit("Set up pdlc")
        for change_id in CHANGES:
            self.git("switch", "-q", "-c", branch_of(change_id))
            self.write("pdlc/changes/%s-part/change.md" % change_id,
                       change_text(change_id, "in review", branch_of(change_id)))
            self.commit("Propose " + change_id)
        self.git("switch", "-q", "main")

    def write(self, path, text):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def git(self, *args):
        env = dict(os.environ, **GIT_ENV)
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=str(self.root),
                       check=True, capture_output=True, env=env)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def stack(self, github):
        return native_stack.stack(self.root, "IN-0001", github)


class Stack(Project):
    def test_a_new_stack_lists_the_pull_requests_bottom_first(self):
        github = FakeGitHub({branch_of("CH-0001"): 11, branch_of("CH-0002"): 12, branch_of("CH-0003"): 13})
        self.stack(github)
        self.assertEqual(github.calls, [
            pulls_call("CH-0001"), pulls_call("CH-0002"), pulls_call("CH-0003"),
            ("GET", REPO + "/stacks?pull_request=11", None),
            ("POST", REPO + "/stacks", {"pull_requests": [11, 12, 13]})])

    def test_a_stack_grows_at_the_top(self):
        github = FakeGitHub({branch_of("CH-0001"): 11, branch_of("CH-0002"): 12, branch_of("CH-0003"): 13},
                            [stack_of(7, 11, 12)])
        self.stack(github)
        self.assertEqual(github.calls[-1], ("POST", REPO + "/stacks/7/add", {"pull_requests": [13]}))

    def test_a_full_stack_needs_no_write(self):
        github = FakeGitHub({branch_of("CH-0001"): 11, branch_of("CH-0002"): 12, branch_of("CH-0003"): 13},
                            [stack_of(7, 11, 12, 13)])
        self.stack(github)
        self.assertEqual([c[0] for c in github.calls], ["GET"] * 4)

    def test_a_merged_pull_request_is_left_out(self):
        github = FakeGitHub({branch_of("CH-0001"): (11, True), branch_of("CH-0002"): 12,
                             branch_of("CH-0003"): 13})
        self.stack(github)
        self.assertEqual(github.calls[-2:], [("GET", REPO + "/stacks?pull_request=12", None),
                                             ("POST", REPO + "/stacks", {"pull_requests": [12, 13]})])

    def test_a_change_with_no_pull_request_ends_the_stack(self):
        github = FakeGitHub({branch_of("CH-0001"): 11, branch_of("CH-0003"): 13})
        lines = self.stack(github)
        self.assertEqual(github.calls, [pulls_call("CH-0001"), pulls_call("CH-0002")])
        self.assertIn("one pull request", " ".join(lines))

    def test_a_stack_that_holds_a_pull_request_out_of_order_is_refused(self):
        github = FakeGitHub({branch_of("CH-0001"): 11, branch_of("CH-0002"): 12, branch_of("CH-0003"): 13},
                            [stack_of(7, 11, 13)])
        with self.assertRaises(native_stack.Problem):
            self.stack(github)
        self.assertEqual([c[0] for c in github.calls], ["GET"] * 4)


class Queue(Project):
    def queue(self, github, failing=()):
        self.gated = []

        def gate(root, change_id):
            self.gated.append(change_id)
            return change_id not in failing, "%s: a requirement is not verified" % change_id

        return native_stack.queue(self.root, "IN-0001", github, gate)

    def pulls(self):
        return {branch_of("CH-0001"): 11, branch_of("CH-0002"): 12, branch_of("CH-0003"): 13}

    def test_the_top_pull_request_goes_to_the_merge_queue(self):
        github = FakeGitHub(self.pulls(), [stack_of(7, 11, 12, 13)])
        self.queue(github)
        self.assertEqual(self.gated, list(CHANGES))
        self.assertEqual(github.calls[-1], ("PUT", REPO + "/pulls/13/merge-async",
                                            {"merge_action": "merge_queue", "sha": "sha13"}))

    def test_a_failed_gate_queues_nothing(self):
        github = FakeGitHub(self.pulls(), [stack_of(7, 11, 12, 13)])
        with self.assertRaises(native_stack.Problem):
            self.queue(github, failing=("CH-0002",))
        self.assertNotIn("PUT", [c[0] for c in github.calls])

    def test_a_stack_that_lacks_a_pull_request_queues_nothing(self):
        github = FakeGitHub(self.pulls(), [stack_of(7, 11, 12)])
        with self.assertRaises(native_stack.Problem):
            self.queue(github)
        self.assertNotIn("PUT", [c[0] for c in github.calls])


class GhCommand(unittest.TestCase):
    def test_a_call_with_a_body_sends_it_on_stdin_with_the_api_version(self):
        self.assertEqual(native_stack.gh_command("POST", REPO + "/stacks", {"pull_requests": [1, 2]}),
                         ["gh", "api", "-X", "POST", "-H", "X-GitHub-Api-Version: 2026-03-10",
                          REPO + "/stacks", "--input", "-"])

    def test_a_call_with_no_body_reads_no_stdin(self):
        self.assertNotIn("--input", native_stack.gh_command("GET", REPO + "/stacks", None))


class Policy(unittest.TestCase):
    """The delivery policy of pdlc: stacked-branches by default, native-stack by an override."""

    def explain(self, override=None):
        args = [sys.executable, str(BIN / "workflow.py"), "explain", str(BIN / "workflow.json"), "show"]
        with tempfile.TemporaryDirectory() as tmp:
            if override is not None:
                path = Path(tmp) / "workflow.json"
                path.write_text(json.dumps(override))
                args += ["--override", str(path)]
            return subprocess.run(args, capture_output=True, text=True)

    def test_the_default_is_stacked_branches(self):
        done = self.explain()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("delivery=stacked-branches", done.stdout)

    def test_explain_shows_native_stack_when_the_override_selects_it(self):
        done = self.explain({"schema": "pskills-workflow/1", "policy": {"delivery": "native-stack"}})
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("delivery=native-stack", done.stdout)

    def test_a_mode_that_pdlc_does_not_run_is_refused(self):
        done = self.explain({"schema": "pskills-workflow/1", "policy": {"delivery": "pr-per-slice"}})
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("supports only stacked-branches, native-stack", done.stdout)


if __name__ == "__main__":
    unittest.main()
