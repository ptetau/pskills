#!/usr/bin/env python3
"""Tests for the risk-review scripts. Run: python3 skills/risk-review/scripts/test_risk_review.py"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_review  # noqa: E402
import diffs  # noqa: E402
import evidence  # noqa: E402
import render  # noqa: E402
import risk_floor  # noqa: E402

DIFF = """\
diff --git a/app/pricing.py b/app/pricing.py
index 1111111..2222222 100644
--- a/app/pricing.py
+++ b/app/pricing.py
@@ -10,7 +10,7 @@ def total(items):
     subtotal = sum(i.price for i in items)
-    return round(subtotal * 1.15)
+    return round(subtotal * 1.15, 2)
 
 def label(item):
     return item.name
@@ -40,3 +40,4 @@ def other():
     pass
+# note
 
diff --git a/db/migrations/0007_add_tax.sql b/db/migrations/0007_add_tax.sql
new file mode 100644
index 0000000..3333333
--- /dev/null
+++ b/db/migrations/0007_add_tax.sql
@@ -0,0 +1,2 @@
+ALTER TABLE orders ADD COLUMN tax NUMERIC;
+UPDATE orders SET tax = 0;
diff --git a/README.md b/README.md
index 4444444..5555555 100644
--- a/README.md
+++ b/README.md
@@ -1,2 +1,2 @@
-# Shop
+# The shop
 Text.
diff --git a/old name.txt b/new name.txt
similarity index 100%
rename from old name.txt
rename to new name.txt
"""


def review():
    return {
        "target": {"repo": "me/shop", "number": 7, "base": "a" * 40, "head": "b" * 40, "title": "Keep cents in totals"},
        "summary": "Order totals now keep cents, and a migration adds a tax column.",
        "items": [
            {"title": "A migration adds a tax column to orders", "category": "architecture", "tier": "high",
             "factors": ["schema-or-migration"], "reason": "The migration rewrites each stored order.",
             "explanation": "The orders table holds one row for each order.\n\nThe migration adds a column.",
             "files": ["db/migrations/0007_add_tax.sql"],
             "citations": [{"file": "db/migrations/0007_add_tax.sql", "line": 2, "side": "new"}],
             "diagram": {"before": 'flowchart LR\n  A["orders"]', "after": 'flowchart LR\n  A["orders + tax"]'},
             "concern": "The UPDATE locks the table | for <all> rows."},
            {"title": "Totals keep cents", "category": "behaviour", "tier": "medium",
             "factors": ["caller-visible"], "reason": "Each caller of total() gets a different number.",
             "explanation": "total() adds the prices of a basket and adds 15% tax.",
             "files": ["app/pricing.py"],
             "citations": [{"file": "app/pricing.py", "line": 11, "side": "new"}, {"file": "app/pricing.py", "line": 11, "side": "old"}],
             "examples": [{"input": "one item at 9.99", "before": "11", "after": "11.49", "evidence": "derived"}]},
        ],
        "ledger": [{"group": "Documents and renames", "files": ["README.md", "new name.txt"], "why": "No code reads these files."}],
    }


class DiffTest(unittest.TestCase):
    def test_parse(self):
        files = diffs.parse(DIFF)
        self.assertEqual(list(files), ["app/pricing.py", "db/migrations/0007_add_tax.sql", "README.md", "new name.txt"])
        pricing = files["app/pricing.py"]
        self.assertEqual(pricing.old, {11: "    return round(subtotal * 1.15)"})
        self.assertEqual(pricing.new, {11: "    return round(subtotal * 1.15, 2)", 41: "# note"})
        self.assertTrue(pricing.in_hunk(16, "new") and pricing.in_hunk(43, "new"))
        self.assertFalse(pricing.in_hunk(30, "new"))
        self.assertEqual(files["db/migrations/0007_add_tax.sql"].status, "added")
        self.assertEqual(files["db/migrations/0007_add_tax.sql"].old_ranges, [])
        self.assertEqual((files["new name.txt"].status, files["new name.txt"].old_path), ("renamed", "old name.txt"))


def one(path, old=(), new=(), status="modified"):
    fd = diffs.FileDiff(path)
    fd.status = status
    fd.old = dict(enumerate(old, 1))
    fd.new = dict(enumerate(new, 1))
    return fd


class FloorTest(unittest.TestCase):
    def factors(self, *args, **kwargs):
        return risk_floor.file_factors(one(*args, **kwargs), {})

    def test_paths(self):
        self.assertEqual(self.factors("db/migrations/0001.py"), ["schema-or-migration"])
        self.assertEqual(self.factors("src/auth/tokens.ts"), ["auth-or-secrets"])
        self.assertEqual(self.factors(".github/workflows/ci.yml"), ["ci-or-build"])
        self.assertEqual(self.factors("package.json"), ["dependency"])
        self.assertEqual(self.factors("src/author.py"), [])
        self.assertEqual(self.factors("docs/auth.md", new=["the password and the token"]), [])

    def test_tests(self):
        self.assertEqual(self.factors("tests/test_a.py", status="deleted"), ["test-weakened"])
        self.assertEqual(self.factors("tests/test_a.py", old=["assert a == 1", "assert b"], new=["assert a"]), ["test-weakened"])
        self.assertEqual(self.factors("src/a.test.ts", new=["it.skip('x', () => {})"]), ["test-weakened"])
        self.assertEqual(self.factors("tests/test_a.py", new=["assert a == 1"]), [])

    def test_content(self):
        self.assertEqual(self.factors("a.py", old=["def total(items):"]), ["public-interface"])
        self.assertEqual(self.factors("a.py", old=["def _private(items):"]), [])
        self.assertEqual(self.factors("a.go", new=["mu.Lock()", "go func() {"]), ["concurrency"])
        self.assertEqual(self.factors("a.py", new=["headers['x'] = api_key"]), ["security-words"])
        self.assertEqual(self.factors("a.py", new=["x = 1"] * 401), ["large-change"])

    def test_floor(self):
        result = risk_floor.floor(diffs.parse(DIFF), {"medium": ["README*"]})
        self.assertEqual(result["floor"], "high")
        self.assertEqual(result["files"]["db/migrations/0007_add_tax.sql"], {"floor": "high", "factors": ["schema-or-migration"]})
        self.assertEqual(result["files"]["app/pricing.py"]["floor"], "low")
        self.assertEqual(result["files"]["README.md"], {"floor": "medium", "factors": ["repo-rule-medium"]})


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.files = diffs.parse(DIFF)

    def problems(self, change=None, evidence=None):
        r = review()
        if change:
            change(r)
        return check_review.check(r, self.files, None, evidence)

    def assertProblem(self, words, change, evidence=None):
        problems = self.problems(change, evidence)
        self.assertTrue(any(words in p for p in problems), "no problem has %r in %r" % (words, problems))

    def test_good(self):
        self.assertEqual(self.problems(), [])

    def test_account(self):
        self.assertProblem("README.md is in no item", lambda r: r["ledger"][0]["files"].remove("README.md"))
        self.assertProblem("ghost.py is not in the diff", lambda r: r["ledger"][0]["files"].append("ghost.py"))

    def test_citations(self):
        self.assertProblem("line 30 (new side), which is outside the diff",
                           lambda r: r["items"][1]["citations"].append({"file": "app/pricing.py", "line": 30, "side": "new"}))
        self.assertProblem("has no citation", lambda r: r["items"][1].update(citations=[]))
        self.assertProblem('not in the "files" of the item',
                           lambda r: r["items"][1]["citations"].append({"file": "README.md", "line": 1}))

    def test_floor(self):
        def lower(r):
            r["items"][0]["tier"] = "medium"
        self.assertProblem("tier medium is below the floor high", lower)
        self.assertProblem('"factors" omits schema-or-migration', lambda r: r["items"][0].update(factors=["other"]))

        def hide(r):
            r["ledger"][0]["files"].append(r["items"].pop(0)["files"][0])
        self.assertProblem("has the floor high (schema-or-migration), so an item must explain it", hide)

    def test_order_and_shape(self):
        self.assertProblem("not in order", lambda r: r["items"].reverse())
        self.assertProblem("needs an example", lambda r: r["items"][1].pop("examples"))
        self.assertProblem("needs a diagram", lambda r: r["items"][0].pop("diagram"))
        self.assertProblem('"category" must be one of', lambda r: r["items"][0].update(category="style"))
        self.assertProblem('"summary" is empty', lambda r: r.update(summary=" "))

    def refactor(self, **strategy):
        base = {"approach": "The old function stays as a wrapper.", "tests": ["tests/test_pricing.py::test_total"],
                "base": "pass", "head": "pass", "coverage": "83%", "evidence": "measured"}
        base.update(strategy)

        def change(r):
            r["items"][1].update(category="refactoring", strategy=base,
                                 diagram={"before": "flowchart LR\n A", "after": "flowchart LR\n B"})
        return change

    def test_strategy(self):
        measured = {"base": "pass", "head": "pass", "coverage": "83%"}
        self.assertEqual(self.problems(self.refactor(), measured), [])
        self.assertProblem("no evidence file", self.refactor())
        self.assertProblem("\"coverage\" is '83%', but the evidence file says '40%'", self.refactor(), dict(measured, coverage="40%"))
        self.assertProblem('is "not measured" but gives a value for base', self.refactor(evidence="not measured"))
        self.assertEqual(self.problems(self.refactor(evidence="read, not run", base="not measured", head="not measured",
                                                     coverage="not measured")), [])
        self.assertProblem('needs a "strategy"', lambda r: r["items"][1].update(
            category="refactoring", diagram={"before": "a", "after": "b"}))

    def test_gate(self):
        r = review()
        self.assertEqual(check_review.gate(r, []), ("blocked", "1 high-risk change: a person must merge"))
        r["items"].pop(0)
        self.assertEqual(check_review.gate(r, []), ("clear", "no high-risk change"))
        self.assertEqual(check_review.gate(None, ["x"])[0], "blocked")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            diff, good, bad = Path(tmp, "d.diff"), Path(tmp, "r.json"), Path(tmp, "bad.json")
            diff.write_text(DIFF)
            good.write_text(json.dumps(review()))
            bad.write_text("{not json")
            run = lambda *a: subprocess.run([sys.executable, str(HERE / "check_review.py")] + [str(x) for x in a],
                                            capture_output=True, text=True)
            self.assertEqual(run(good, "--diff", diff).returncode, 0)
            self.assertEqual(run(good, "--diff", diff, "--gate").stdout.strip(), "blocked: 1 high-risk change: a person must merge")
            self.assertEqual(run(bad, "--diff", diff).returncode, 1)
            self.assertEqual(run(bad, "--diff", diff, "--gate").stdout.strip(), "blocked: the review did not pass its check")
            self.assertEqual(run(Path(tmp, "none.json"), "--diff", diff, "--gate").stdout.split(":")[0], "blocked")


class RenderTest(unittest.TestCase):
    def test_html(self):
        page = render.to_html(review())
        for words in ("MERGE BLOCKED", "Keep cents in totals", "A migration adds a tax column", "11.49",
                      'class="mermaid">flowchart LR', "https://github.com/me/shop/blob/" + "a" * 40 + "/app/pricing.py#L11",
                      "for &lt;all&gt; rows", "No code reads these files."):
            self.assertIn(words, page)
        self.assertNotIn("<all>", page)
        self.assertEqual(page.count("https://"), 4)      # three citations and the Mermaid loader

    def test_md(self):
        text = render.comment(review(), "https://example.test/page")
        self.assertTrue(text.startswith(render.MARKER + "\n## Risk review: merge blocked"))
        for words in ("comment `/human-merge`", "| 1 | A migration adds a tax column to orders | Architecture | **high** |",
                      "```mermaid\nflowchart LR", "| one item at 9.99 | 11 | 11.49 | derived |",
                      "locks the table | for &lt;all&gt; rows", "Low-risk changes, not ranked (2 files)",
                      "Reviewed commit `bbbbbbbbb`.", "[Open the full page](https://example.test/page)."):
            self.assertIn(words, text)

    def test_md_clear_and_long(self):
        r = review()
        r["items"].pop(0)
        self.assertIn("## Risk review: auto-merge allowed", render.comment(r))
        self.assertNotIn("/human-merge", render.comment(r))
        r["items"][0]["explanation"] = "word " * 20000
        text = render.comment(r)
        self.assertLessEqual(len(text), render.MD_LIMIT)
        self.assertIn("The page has the full explanation", text)

    def test_failed(self):
        text = render.failed("The model wrote no review.json.")
        self.assertIn("**The review did not finish.** The model wrote no review.json.", text)
        self.assertIn("merge blocked", text)


class WorkflowTest(unittest.TestCase):
    def test_installed_copy(self):
        installed = HERE.parents[2] / ".github/workflows/risk-review.yml"
        if installed.is_file():      # only in the pskills repository
            self.assertEqual(installed.read_text(), (HERE.parent / "references/workflow.yml").read_text())


class EvidenceTest(unittest.TestCase):
    def test_coverage_of(self):
        files = diffs.parse(DIFF)
        report = {"files": {"app/pricing.py": {"executed_lines": [10, 11, 12], "missing_lines": [13]}}}
        self.assertEqual(evidence.coverage_of(report, files), (1, 1, {"app/pricing.py": {"covered": 1, "changed": 1}}))
        report["files"]["app/pricing.py"] = {"executed_lines": [10], "missing_lines": [11]}
        self.assertEqual(evidence.coverage_of(report, files)[:2], (0, 1))

    def test_not_measured(self):
        result = evidence.measure(".", "a", "b")
        self.assertEqual((result["base"], result["head"], result["coverage"]), ("not measured",) * 3)

    def test_measure(self):
        with tempfile.TemporaryDirectory() as tmp:
            git = lambda *a: subprocess.run(["git", "-C", tmp, "-c", "user.name=t", "-c", "user.email=t@t", "-c",
                                             "commit.gpgsign=false"] + list(a), check=True, capture_output=True, text=True)
            git("init", "-q")
            Path(tmp, "calc.py").write_text("def double(x):\n    return x * 2\n\n\ndef unused(x):\n    return x\n")
            Path(tmp, "check.py").write_text("import calc\nassert calc.double(2) == 4\n")
            git("add", "."); git("commit", "-qm", "base")
            base = git("rev-parse", "HEAD").stdout.strip()
            Path(tmp, "calc.py").write_text("def double(x):\n    return x + x + 1\n\n\ndef unused(x):\n    return -x\n")
            git("commit", "-qam", "head")
            head = git("rev-parse", "HEAD").stdout.strip()
            cover = ("%s -c \"import json; json.dump({'files': {'calc.py': {'executed_lines': [1, 2, 5], "
                     "'missing_lines': [6]}}}, open('coverage.json', 'w'))\"" % sys.executable)
            result = evidence.measure(tmp, base, head, "%s check.py" % sys.executable, cover)
            self.assertEqual((result["base"], result["head"], result["coverage"]), ("pass", "fail", "50%"))
            self.assertEqual(result["files"], {"calc.py": {"covered": 1, "changed": 2}})
            self.assertEqual(git("worktree", "list").stdout.count("\n"), 1)


if __name__ == "__main__":
    unittest.main()
