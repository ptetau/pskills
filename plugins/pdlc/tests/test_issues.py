"""Tests for issues.py: the GitHub side of the unattended loop. Each GitHub call goes to a fake.
Run: python3 -m unittest discover plugins/pdlc/tests"""
import importlib.util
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
sys.path.insert(0, str(BIN))
spec = importlib.util.spec_from_file_location("issues", BIN / "issues.py")
issues = importlib.util.module_from_spec(spec)
spec.loader.exec_module(issues)

REPO = "repos/{owner}/{repo}"


def issue(number, title="Fix it", association="OWNER", labels=(), body="Please fix it."):
    return {"number": number, "title": title, "body": body, "state": "open", "author_association": association,
            "labels": [{"name": l} for l in labels]}


def comment(body, association="OWNER"):
    return {"body": body, "author_association": association}


def run(name, status="completed", conclusion="success"):
    return {"name": name, "status": status, "conclusion": conclusion if status == "completed" else None}


class FakeGitHub:
    """Answers each call from its records, and keeps each call in order."""

    def __init__(self, issues=(), comments=None, pulls=None, checks=None, statuses=None, bases=None, drafts=()):
        self.issues = list(issues)
        self.comments = comments or {}
        self.pulls = pulls or {}
        self.bases = bases or {}  # pull number: base branch, else main
        self.drafts = set(drafts)  # the numbers of the draft pull requests
        self.checks = checks or {}  # head sha: [check run]
        self.statuses = statuses or {}  # head sha: [commit status]
        self.calls = []

    def writes(self):
        return [c for c in self.calls if c[0] != "GET"]

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "GET" and path.startswith(REPO + "/issues?state=open"):
            return self.issues if "page=1&" in path else []
        if method == "GET" and "/comments" in path:
            return self.comments.get(int(path.split("/issues/")[1].split("/")[0]), [])
        if method == "GET" and path.startswith(REPO + "/issues/"):
            number = int(path.rsplit("/", 1)[1])
            return next(i for i in self.issues if i["number"] == number)
        if method == "GET" and path.startswith(REPO + "/pulls?head="):
            branch = path.split("{owner}:", 1)[1].split("&", 1)[0]
            number = self.pulls.get(branch)
            return [{"number": number, "state": "open", "merged_at": None, "head": {"sha": "sha%d" % number},
                     "base": {"ref": self.bases.get(number, "main")}, "draft": number in self.drafts}] \
                if number else []
        if method == "GET" and path.startswith(REPO + "/commits/") and "/check-runs?" in path:
            runs = self.checks.get(path.split("/commits/")[1].split("/")[0], [])
            return {"total_count": len(runs), "check_runs": runs}
        if method == "GET" and path.startswith(REPO + "/commits/") and path.endswith("/status"):
            statuses = self.statuses.get(path.split("/commits/")[1].split("/")[0], [])
            states = {s["state"] for s in statuses}
            state = next((s for s in ("error", "failure", "pending") if s in states),
                         "success" if statuses else "pending")
            return {"state": state, "statuses": statuses}
        if method == "GET" and path == REPO:
            return {"default_branch": "main"}
        if method in ("POST", "PATCH", "PUT", "DELETE"):
            return {}
        raise AssertionError("unexpected call %s %s" % (method, path))


class Project(unittest.TestCase):
    """A pdlc project in a temporary git repository."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write("pdlc/config.md", "# pdlc config\n")
        self.write("pdlc/inbox/.keep", "")
        self.git("init", "-q", "-b", "main")
        self.commit("Set up pdlc")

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

    def intent(self, id_, status="new", ticket="none", extra=""):
        self.write("pdlc/inbox/%s-thing.md" % id_,
                   "# %s · Thing\n\nStatus: %s · Ticket: %s · Branch: none · Added: 2026-12-01\n\n"
                   "## What and why\n\nx\n\n## Changes\n\n- none yet\n\n%s" % (id_, status, ticket, extra))


class FakeCli:
    """Stands in for pdlc.py: "intent new" writes an intent file, "commit" records the call."""

    def __init__(self, project):
        self.project, self.calls, self.next = project, [], 1

    def __call__(self, root, *args):
        self.calls.append(args)
        if args[:2] == ("intent", "new"):
            id_ = "IN-%04d" % self.next
            self.next += 1
            rel = "pdlc/inbox/%s-x.md" % id_
            self.project.write(rel, "# %s · %s\n\nStatus: new · Ticket: none · Branch: none\n" % (id_, args[3]))
            return "%s %s\n" % (id_, rel)
        return ""


class Pull(Project):
    def test_an_issue_from_a_person_with_write_access_becomes_an_intent_with_its_ticket(self):
        github, cli = FakeGitHub([issue(7, "Split Check")]), FakeCli(self)
        lines = issues.pull(self.root, 3, github, cli)
        self.assertEqual(lines, ["IN-0001 from #7: Split Check"])
        self.assertIn("Ticket: #7", (self.root / "pdlc/inbox/IN-0001-x.md").read_text())
        self.assertEqual(cli.calls[1], ("commit", "update", "IN-0001", "--text", "from issue #7",
                                        "--paths", "pdlc/inbox/IN-0001-x.md"))
        self.assertEqual(github.writes()[0][1], REPO + "/issues/7/comments")

    def test_issues_from_strangers_with_skip_labels_and_already_taken_are_left_out(self):
        self.intent("IN-0001", ticket="#3")
        github = FakeGitHub([issue(3), issue(4, association="NONE"), issue(5, labels=["needs-answer"]),
                             issue(6, labels=["code-health-log"]), issue(8, association="COLLABORATOR")])
        lines = issues.pull(self.root, 5, github, FakeCli(self))
        self.assertEqual(lines, ["IN-0001 from #8: Fix it"])

    def test_the_limit_counts_the_open_intents_from_issues(self):
        self.intent("IN-0001", status="building", ticket="#1")
        self.intent("IN-0002", status="done", ticket="#2")
        github = FakeGitHub([issue(10), issue(11), issue(12)])
        lines = issues.pull(self.root, 2, github, FakeCli(self))
        self.assertEqual(lines, ["IN-0001 from #10: Fix it", "limit reached: 2 open intents from issues"])

    def test_the_issue_of_a_done_intent_is_closed(self):
        self.intent("IN-0001", status="done", ticket="#2")
        github = FakeGitHub([issue(2)])
        lines = issues.pull(self.root, 3, github, FakeCli(self))
        self.assertEqual(lines, ["IN-0001 is done: closed #2"])
        self.assertIn(("PATCH", REPO + "/issues/2", {"state": "closed", "state_reason": "completed"}), github.calls)


class AskAndAnswer(Project):
    OPEN = ("## Handoff\n\nHandoff · IN-0001 · ready → user\n\n### Open\n\n- Reason: two lines clash.\n"
            "- Decision: which line wins?\n- Recommended answer: A, the newer line.\n")

    def test_ask_posts_the_open_of_the_stop_and_labels_the_issue(self):
        self.intent("IN-0001", status="specifying", ticket="#4", extra=self.OPEN)
        github = FakeGitHub()
        self.assertEqual(issues.ask(self.root, "IN-0001", github), ["IN-0001: asked on #4"])
        body = github.writes()[0][2]["body"]
        self.assertIn("- Recommended answer: A, the newer line.", body)
        self.assertIn("<!-- pdlc-ask: IN-0001 -->", body)
        self.assertEqual(github.writes()[1], ("POST", REPO + "/issues/4/labels", {"labels": ["needs-answer"]}))

    def test_ask_refuses_an_intent_with_no_open(self):
        self.intent("IN-0001", ticket="#4")
        with self.assertRaises(issues.Problem):
            issues.ask(self.root, "IN-0001", FakeGitHub())

    def test_only_a_trusted_reply_after_the_question_is_an_answer(self):
        self.intent("IN-0001", status="specifying", ticket="#4")
        github = FakeGitHub([issue(4, labels=["needs-answer"])], {4: [
            comment("before the question"), comment("q\n<!-- pdlc-ask: IN-0001 -->"),
            comment("B, keep the old line", association="NONE"), comment("A please")]})
        lines = issues.answers(self.root, github)
        self.assertEqual(lines, ["IN-0001 (intent IN-0001, #4) answer:\nA please"])
        self.assertEqual(github.writes(), [("DELETE", REPO + "/issues/4/labels/needs-answer", None)])

    def test_no_reply_keeps_the_label(self):
        self.intent("IN-0001", status="specifying", ticket="#4")
        github = FakeGitHub([issue(4, labels=["needs-answer"])], {4: [comment("q\n<!-- pdlc-ask: IN-0001 -->")]})
        self.assertEqual(issues.answers(self.root, github), ["no new answers"])
        self.assertEqual(github.writes(), [])


class Merge(Project):
    def setUp(self):
        super().setUp()
        self.intent("IN-0001", status="in review", ticket="#9")
        text = (self.root / "pdlc/inbox/IN-0001-thing.md").read_text().replace(
            "- none yet", "- CH-0001 · a\n- CH-0002 · b")
        self.write("pdlc/inbox/IN-0001-thing.md", text)
        for change_id in ("CH-0001", "CH-0002"):
            self.write("pdlc/changes/%s-x/change.md" % change_id,
                       "# %s · x\n\nIntent: IN-0001 · Scope: CAP-x · Status: planned · Ticket: none · "
                       "Branch: none · Base: main\n" % change_id)
        self.commit("Plan")
        for change_id in ("CH-0001", "CH-0002"):
            self.git("switch", "-q", "-c", "pdlc/%s-x" % change_id)
            path = self.root / ("pdlc/changes/%s-x/change.md" % change_id)
            path.write_text(path.read_text().replace("Status: planned", "Status: in review").replace(
                "Branch: none", "Branch: pdlc/%s-x" % change_id))
            self.commit("Propose " + change_id)
        self.git("switch", "-q", "main")
        self.github = FakeGitHub([issue(9)], pulls={"pdlc/CH-0001-x": 21, "pdlc/CH-0002-x": 22},
                                 bases={22: "pdlc/CH-0001-x"})

    def test_each_gate_passing_with_no_ci_checks_merges_bottom_first_and_closes_the_issue(self):
        ok = lambda root, change_id: (True, "ok   %s\n  approval: not needed (risk standard, rule default)" % change_id)
        lines = issues.merge(self.root, "IN-0001", self.github, ok)
        self.assertEqual(lines, ["IN-0001: merged #21, #22, closed #9"])
        writes = [(m, p) for m, p, _ in self.github.writes()]
        self.assertEqual(writes, [("PUT", REPO + "/pulls/21/merge"), ("PATCH", REPO + "/pulls/22"),
                                  ("PUT", REPO + "/pulls/22/merge"), ("POST", REPO + "/issues/9/comments"),
                                  ("PATCH", REPO + "/issues/9")])
        self.assertEqual(self.github.writes()[0][2], {"merge_method": "merge", "sha": "sha21"})

    def test_a_bottom_pull_request_on_the_intent_branch_is_pointed_at_main_first(self):
        self.github.bases[21] = "pdlc/IN-0001-x"
        ok = lambda root, change_id: (True, "ok   %s\n  approval: not needed" % change_id)
        issues.merge(self.root, "IN-0001", self.github, ok)
        writes = [(m, p, b) for m, p, b in self.github.writes()][:2]
        self.assertEqual(writes, [("PATCH", REPO + "/pulls/21", {"base": "main"}),
                                  ("PUT", REPO + "/pulls/21/merge", {"merge_method": "merge", "sha": "sha21"})])

    def test_a_draft_pull_request_merges_nothing(self):
        self.github.drafts = {22}
        ok = lambda root, change_id: (True, "ok   %s\n  approval: not needed" % change_id)
        with self.assertRaisesRegex(issues.Problem, "draft.*#22"):
            issues.merge(self.root, "IN-0001", self.github, ok)
        self.assertEqual(self.github.writes(), [])

    OK = staticmethod(lambda root, change_id: (True, "ok   %s\n  approval: not needed" % change_id))

    def test_green_ci_merges(self):
        self.github.checks = {"sha21": [run("test"), run("lint", conclusion="skipped")],
                              "sha22": [run("test", conclusion="neutral")]}
        self.github.statuses = {"sha22": [{"context": "ci/legacy", "state": "success"}]}
        self.assertEqual(issues.merge(self.root, "IN-0001", self.github, self.OK),
                         ["IN-0001: merged #21, #22, closed #9"])
        self.assertIn(("GET", REPO + "/commits/sha22/check-runs?per_page=100", None), self.github.calls)

    def test_a_running_check_merges_nothing_and_exits_6(self):
        self.github.checks = {"sha22": [run("test", status="in_progress")]}
        with self.assertRaises(issues.CiRunning) as raised:
            issues.merge(self.root, "IN-0001", self.github, self.OK)
        self.assertEqual(raised.exception.args, ("IN-0001: CI still runs on pull request #22: test",))
        self.assertEqual(self.github.writes(), [])
        self.assertEqual(issues.EXIT_CI, 6)

    def test_a_pending_commit_status_merges_nothing(self):
        self.github.statuses = {"sha21": [{"context": "ci/legacy", "state": "pending"}]}
        with self.assertRaises(issues.CiRunning):
            issues.merge(self.root, "IN-0001", self.github, self.OK)
        self.assertEqual(self.github.writes(), [])

    def test_a_failed_check_merges_nothing_and_posts_nothing(self):
        self.github.checks = {"sha21": [run("test", conclusion="failure"), run("lint")],
                              "sha22": [run("build", status="queued")]}
        high = lambda root, change_id: (True, "ok   %s\n  approval: a person approves the merge" % change_id)
        with self.assertRaises(issues.Problem) as raised:
            issues.merge(self.root, "IN-0001", self.github, high)
        self.assertEqual(raised.exception.args, ("IN-0001: CI failed on pull request #21: test",))
        self.assertEqual(self.github.writes(), [])

    def test_a_failed_commit_status_merges_nothing(self):
        self.github.statuses = {"sha22": [{"context": "ci/legacy", "state": "error"}]}
        with self.assertRaises(issues.Problem) as raised:
            issues.merge(self.root, "IN-0001", self.github, self.OK)
        self.assertIn("#22: ci/legacy", raised.exception.args[0])
        self.assertEqual(self.github.writes(), [])

    def test_a_failed_gate_merges_nothing(self):
        bad = lambda root, change_id: (change_id == "CH-0001", "FAIL %s\n  - quality-not-worse" % change_id)
        with self.assertRaises(issues.Problem):
            issues.merge(self.root, "IN-0001", self.github, bad)
        self.assertEqual(self.github.writes(), [])

    def test_a_high_risk_change_waits_for_a_person(self):
        high = lambda root, change_id: (True, "ok   %s\n  approval: a person approves the merge (risk high, "
                                              "rule large)" % change_id)
        with self.assertRaises(issues.NeedsPerson):
            issues.merge(self.root, "IN-0001", self.github, high)
        self.assertEqual([p for _, p, _ in self.github.writes()],
                         [REPO + "/issues/9/comments", REPO + "/issues/9/labels"])

    def test_a_change_with_no_pull_request_merges_nothing(self):
        self.github.pulls.pop("pdlc/CH-0002-x")
        ok = lambda root, change_id: (True, "approval: not needed")
        with self.assertRaises(issues.Problem):
            issues.merge(self.root, "IN-0001", self.github, ok)
        self.assertEqual(self.github.writes(), [])


if __name__ == "__main__":
    unittest.main()
