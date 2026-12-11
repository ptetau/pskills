#!/usr/bin/env python3
"""Tests for triage.py. A fake `gh` holds the issues in memory. Run: python3 skills/code-triage/scripts/test_triage.py"""
import contextlib
import io
import json
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import triage  # noqa: E402

REPO = "me/app"


def deep(name, depth):
    """A Python function with nested ifs: cognitive 1 + 2 + ... + depth."""
    body, pad = [], "    "
    for i in range(depth):
        body.append(f"{pad * (i + 1)}if x > {i}:")
    body.append(f"{pad * (depth + 1)}return {depth}")
    return f"def {name}(x):\n" + "\n".join(body) + "\n    return 0\n"


class FakeGitHub:
    def __init__(self):
        self.issues, self.labels = [], []

    def add(self, body, label=triage.LABEL, state="open", reason=None, title="t"):
        n = len(self.issues) + 1
        self.issues.append({"number": n, "title": title, "body": body, "labels": [{"name": label}],
                            "state": state, "state_reason": reason})
        return n

    def __call__(self, *args, payload=None):
        path, method = args[0], args[2] if len(args) > 2 and args[1] == "-X" else "GET"
        m = re.fullmatch(r"repos/[^/]+/[^/]+/issues\?labels=([^&]+)&state=all&per_page=100&page=(\d+)", path)
        if m:
            return [i for i in self.issues if m.group(1) in {lbl["name"] for lbl in i["labels"]}] if m.group(2) == "1" else []
        if path.endswith("/labels?per_page=100"):
            return [{"name": n} for n in self.labels]
        if path.endswith("/labels") and method == "POST":
            self.labels.append(payload["name"])
            return {}
        if path.endswith("/issues") and method == "POST":
            n = self.add(payload["body"], payload["labels"][0], title=payload["title"])
            return {"number": n}
        m = re.search(r"/issues/(\d+)$", path)
        if m:
            issue = self.issues[int(m.group(1)) - 1]
            if method == "PATCH":
                issue["body"] = payload["body"]
            return issue
        raise AssertionError(f"unexpected gh call {args}")


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = triage.main(argv)
    return code, out.getvalue(), err.getvalue()


class Triage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        src = "\n\n".join([deep("worst", 7), deep("bad", 6), deep("meh", 5), deep("fine", 2)])
        (self.root / "app.py").write_text(src)
        (self.root / "tests").mkdir()
        (self.root / "tests" / "test_app.py").write_text(deep("test_huge", 9))
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.gh = FakeGitHub()
        self.real_gh, triage.gh = triage.gh, self.gh

    def tearDown(self):
        triage.gh = self.real_gh
        self.tmp.cleanup()

    def candidates(self, *extra):
        code, out, err = run(["candidates", "--repo", REPO, "--root", str(self.root), *extra])
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_ranks_worst_first_without_tests_or_small_functions(self):
        c = self.candidates("--backlog", "5")
        self.assertEqual(c["slots"], 5)
        self.assertEqual([x["name"] for x in c["candidates"]], ["worst", "bad", "meh"])
        self.assertEqual(c["candidates"][0]["metrics"]["cognitive"], 28)

    def test_open_issues_take_slots_and_are_not_candidates(self):
        self.gh.add("x <!-- code-triage: app.py::worst -->")
        c = self.candidates("--backlog", "2")
        self.assertEqual((c["open"], c["slots"]), (1, 1))
        self.assertEqual([x["name"] for x in c["candidates"]], ["bad", "meh"])   # 2 per slot

    def test_full_backlog_gives_no_candidates(self):
        self.gh.add("<!-- code-triage: app.py::worst -->")
        c = self.candidates("--backlog", "1")
        self.assertEqual((c["slots"], c["candidates"]), (0, []))

    def test_not_planned_and_logged_functions_stay_out(self):
        self.gh.add("<!-- code-triage: app.py::worst -->", state="closed", reason="not_planned")
        self.gh.add("- `bad`: a flat table <!-- code-triage: app.py::bad -->", label=triage.LOG_LABEL)
        c = self.candidates()
        self.assertEqual([x["name"] for x in c["candidates"]], ["meh"])

    def test_a_fixed_function_that_is_still_bad_comes_back_with_a_note(self):
        n = self.gh.add("<!-- code-triage: app.py::worst -->", state="closed", reason="completed")
        c = self.candidates()
        self.assertEqual(c["candidates"][0]["fixed_before"], n)

    def test_file_creates_issues_labels_and_the_log(self):
        drafts = {"commit": "abc123", "issues": [
            {"file": "app.py", "name": "worst", "line": 1, "end_line": 9, "title": "Flatten worst",
             "problem": ["Seven nested ifs."], "fix": "Use guard clauses.", "metrics": {"cognitive": 28, "nesting": 7, "npath": 10 ** 20, "fan_in": 3}}],
            "rejected": [{"file": "app.py", "name": "bad", "reason": "a lookup table; flat to read"}]}
        path = self.root / "drafts.json"
        path.write_text(json.dumps(drafts))
        code, out, err = run(["file", "--repo", REPO, str(path)])
        self.assertEqual(code, 0, err)
        self.assertEqual(set(self.gh.labels), {triage.LABEL, triage.LOG_LABEL})
        issue, log = self.gh.issues
        self.assertIn("<!-- code-triage: app.py::worst -->", issue["body"])
        self.assertIn("https://github.com/me/app/blob/abc123/app.py#L1-L9", issue["body"])
        self.assertIn("| cognitive | nesting | npath |", issue["body"])
        self.assertIn("| 28 | 7 | 1.0e+20 |", issue["body"])
        self.assertNotIn("fan_in", issue["body"])
        self.assertEqual(log["title"], triage.LOG_TITLE)
        self.assertIn("app.py::bad", log["body"])
        # A second run adds to the same log, and does not file the same function twice.
        drafts["rejected"] = [{"file": "app.py", "name": "meh", "reason": "fine"}]
        path.write_text(json.dumps(drafts))
        code, out, _ = run(["file", "--repo", REPO, str(path)])
        self.assertIn("skipped: app.py::worst already has #1", out)
        self.assertEqual(len(self.gh.issues), 2)
        self.assertIn("app.py::meh", self.gh.issues[1]["body"])
        c = self.candidates()
        self.assertEqual(c["candidates"], [])

    def test_dry_run_files_nothing(self):
        path = self.root / "drafts.json"
        path.write_text(json.dumps({"issues": [{"file": "app.py", "name": "worst", "line": 1, "end_line": 9,
                                                "title": "T", "problem": ["p"], "fix": "f"}]}))
        code, out, _ = run(["file", "--repo", REPO, str(path), "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("--- issue: T", out)
        self.assertIn("nothing filed", out)
        self.assertEqual(self.gh.issues, [])

    def test_a_bad_draft_is_a_clear_error(self):
        path = self.root / "drafts.json"
        path.write_text(json.dumps({"issues": [{"file": "app.py", "name": "worst", "title": "T"}]}))
        code, _, err = run(["file", "--repo", REPO, str(path), "--dry-run"])
        self.assertEqual(code, 2)
        self.assertIn("has no line, end_line, problem, fix", err)

    def test_generated_and_test_paths(self):
        for path in ("obj/Debug/X.cs", "src/Foo.g.cs", "Api.Designer.cs"):
            self.assertTrue(triage.GENERATED.search(path), path)
        for path in ("tests/x.py", "src/App.Tests/FooTests.cs", "test_a.py", "pkg/a_test.py"):
            self.assertTrue(triage.TEST_PATH.search(path), path)
        self.assertFalse(triage.TEST_PATH.search("src/Contest.cs"))
        self.assertFalse(triage.TEST_PATH.search("src/Attestation/Store.cs"))


if __name__ == "__main__":
    unittest.main()
