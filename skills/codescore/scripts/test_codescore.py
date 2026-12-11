#!/usr/bin/env python3
"""Tests for codescore.py. Run: python3 skills/codescore/scripts/test_codescore.py"""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import codescore as cs  # noqa: E402

FIXTURES = HERE.parent / "references" / "fixtures" / "python"
CS_FIXTURES = HERE.parent / "references" / "fixtures" / "csharp"
CS_ADAPTER = HERE.parent / "adapters" / "csharp.py"
try:
    import tree_sitter_c_sharp  # noqa: F401
    HAS_CS = True
except ImportError:
    HAS_CS = False


def adapter(src, name="m.py"):
    """Score one Python source with the built-in adapter. Return {name: function}."""
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp, name)
        p.write_text(textwrap.dedent(src), encoding="utf-8")
        data = cs.python_adapter([p])
    assert not data["errors"], data["errors"]
    return {f["name"]: f for f in data["functions"]}


def scored(src):
    """Score one source with the core: the adapter, then fan-in, fan-out and recursion."""
    funcs = list(adapter(src).values())
    cs.link_calls(funcs)
    return {f["name"]: f for f in funcs}


def run(argv, cwd):
    """Run the CLI in cwd. Return (exit code, stdout, stderr)."""
    out, err, old = io.StringIO(), io.StringIO(), Path.cwd()
    os.chdir(cwd)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cs.main(argv)
    finally:
        os.chdir(old)
    return code, out.getvalue(), err.getvalue()


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


class Repo:
    """A temporary git repository with a main branch and a feature branch."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        sh(self.root, "git", "init", "-q", "-b", "main")
        sh(self.root, "git", "config", "user.email", "t@example.com")
        sh(self.root, "git", "config", "user.name", "t")

    def write(self, path, src):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(src), encoding="utf-8")

    def commit(self, msg="c"):
        sh(self.root, "git", "add", "-A")
        sh(self.root, "git", "commit", "-q", "-m", msg)

    def branch(self, name):
        sh(self.root, "git", "checkout", "-q", "-b", name)

    def close(self):
        self.tmp.cleanup()


BASE = """\
def stable(x):
    if x:
        return 1
    return 0


def grows(x):
    if x:
        return 1
    return 0


def goes_away(x):
    return x


def already_big(a, b, c):
    if a:
        if b:
            if c:
                return 1
    return 0
"""

HEAD = """\
def stable(x):
    if x:
        return 1
    return 0


def grows(x):
    if x:
        if x > 1:
            if x > 2:
                return 3
        return 1
    return 0


def fresh(x):
    return x


def already_big(a, b, c):
    if a:
        if b:
            if c:
                return 1
    return 0
"""


class PythonAdapter(unittest.TestCase):
    def test_reference_examples_conform(self):
        code, out, _ = run(["conform", "--adapter", "python", str(FIXTURES)], HERE)
        self.assertEqual(code, 0, out)
        self.assertIn("conform ok", out)

    def test_cost_examples(self):
        f = adapter((FIXTURES / "examples.py").read_text())
        nested, guarded = f["cost_nested"], f["cost_guarded"]
        self.assertEqual((nested["cognitive"], nested["nesting"], nested["npath"]), (8, 3, 4))
        self.assertEqual((guarded["cognitive"], guarded["nesting"], guarded["npath"]), (3, 1, 8))
        self.assertEqual(nested["cyclomatic"], guarded["cyclomatic"])

    def test_else_if_is_flat_but_nested_if_is_not(self):
        f = adapter("""
            def flat(x):
                if x == 1:
                    return 1
                elif x == 2:
                    return 2

            def nested(x):
                if x == 1:
                    return 1
                else:
                    if x == 2:
                        return 2
            """)
        self.assertEqual(f["flat"]["cognitive"], 2)
        self.assertEqual(f["nested"]["cognitive"], 4)      # if 1, else 1, nested if 1 + 1

    def test_boolean_runs(self):
        f = adapter("""
            def run(a, b, c):
                return a and b and c

            def switch(a, b, c):
                return a and b or c
            """)
        self.assertEqual(f["run"]["cognitive"], 1)
        self.assertEqual(f["switch"]["cognitive"], 2)
        self.assertEqual(f["run"]["cyclomatic"], 3)

    def test_nested_function_is_separate(self):
        f = adapter("""
            def outer():
                def inner(x):
                    if x:
                        raise ValueError
                return inner
            """)
        self.assertEqual(f["outer"]["cognitive"], 0)
        self.assertEqual(f["outer"]["exits"], 2)
        self.assertEqual(f["outer.inner"]["exits"], 2)
        self.assertEqual(f["outer.inner"]["cognitive"], 1)

    def test_params_skip_self(self):
        f = adapter("""
            class A:
                def m(self, a, *rest, key=None, **kw):
                    pass

                @classmethod
                def c(cls, a):
                    pass
            """)
        self.assertEqual(f["A.m"]["params"], 4)
        self.assertEqual(f["A.c"]["params"], 1)

    def test_lines_skip_blank_and_comments(self):
        f = adapter('''
            def f():
                # a comment

                x = 1
                return """two
                lines"""
            ''')
        self.assertEqual(f["f"]["lines"], 4)

    def test_npath_ternary_in_statement(self):
        f = adapter("""
            def f(a, b):
                x = 1 if a else 2
                y = 3 if b else 4
                return x + y
            """)
        self.assertEqual(f["f"]["npath"], 4)
        self.assertEqual(f["f"]["cognitive"], 2)

    def test_syntax_error_is_reported_not_raised(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp, "bad.py")
            p.write_text("def f(:\n")
            data = cs.python_adapter([p])
        self.assertEqual(data["functions"], [])
        self.assertIn("SyntaxError", data["errors"][0]["error"])


class Linking(unittest.TestCase):
    def test_direct_and_mutual_recursion_add_one(self):
        f = scored("""
            def fact(n):
                if n < 2:
                    return 1
                return n * fact(n - 1)

            def even(n):
                return n == 0 or odd(n - 1)

            def odd(n):
                return n != 0 and even(n - 1)

            def plain(n):
                return n
            """)
        self.assertEqual(f["fact"]["cognitive"], 2)
        self.assertTrue(f["even"].get("recursive") and f["odd"].get("recursive"))
        self.assertNotIn("recursive", f["plain"])

    def test_call_on_another_object_is_not_recursion(self):
        f = scored("""
            class Store:
                def get(self, key):
                    return self.data.get(key) or cache.get(key)

                def write(self, text):
                    def write():
                        self.write(text)
                    return write
            """)
        self.assertNotIn("recursive", f["Store.get"])
        self.assertNotIn("recursive", f["Store.write.write"])
        self.assertEqual(f["Store.write"]["fan_in"], 1)      # self.write in the inner write is the method

    def test_fan_in_and_fan_out(self):
        f = scored("""
            def helper():
                return 1

            def a():
                return helper() + helper() + len([])

            def b():
                return helper()
            """)
        self.assertEqual(f["helper"]["fan_in"], 2)
        self.assertEqual(f["a"]["fan_out"], 2)
        self.assertEqual(f["b"]["fan_in"], 0)

    def test_same_name_in_two_files_links_locally(self):
        funcs = [
            {"name": "git", "file": "a.py", "calls": []},
            {"name": "run", "file": "a.py", "calls": ["git"]},
            {"name": "git", "file": "b.py", "calls": []},
            {"name": "main", "file": "b.py", "calls": ["git", "run"]},
        ]
        for f in funcs:
            f["cognitive"] = 0
        cs.link_calls(funcs)
        self.assertEqual([f["fan_in"] for f in funcs], [1, 1, 1, 0])


class Cli(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.repo.write("pkg/code.py", BASE)
        self.repo.write("pkg/test_code.py", "def test_one():\n    assert True\n")
        self.repo.write("notes.md", "# notes\n")
        self.repo.write("tool/main.go", "package main\n")
        self.repo.commit("base")
        self.repo.branch("feature")
        self.repo.write("pkg/code.py", HEAD)
        self.repo.commit("feature")

    def tearDown(self):
        self.repo.close()

    def test_whole_program_summary(self):
        code, out, _ = run(["score"], self.repo.root)
        self.assertEqual(code, 0)
        self.assertIn("whole program", out)
        self.assertIn("5 functions in 2 files", out)
        self.assertIn("1 test", out)
        self.assertIn("not scored, no adapter: 1 .go", out)
        self.assertNotIn("1 .md", out)
        self.assertIn("not a score to lower", out)

    def test_paths_limit_the_scope(self):
        code, out, _ = run(["score", "pkg/test_code.py", "--functions"], self.repo.root)
        self.assertIn("test_one", out)
        self.assertNotIn("already_big", out)

    def test_changed_scores_only_touched_functions(self):
        code, out, _ = run(["score", "--changed", "main", "--format", "json"], self.repo.root)
        names = {f["name"] for f in json.loads(out)["functions"]}
        self.assertEqual(names, {"grows", "fresh"})

    def test_compare_marks_each_function(self):
        code, out, _ = run(["score", "--compare", "main", "--format", "json"], self.repo.root)
        rows = {(r["after"] or r["before"])["name"]: r["status"] for r in json.loads(out)["compare"]}
        self.assertEqual(rows, {"grows": "worse", "fresh": "new", "goes_away": "removed"})
        code, out, _ = run(["score", "--compare", "main"], self.repo.root)
        self.assertIn("1 worse, 1 new, 1 removed", out)
        self.assertIn("1 → 6", out)                  # grows: cognitive before → after

    def test_fail_on_in_compare_only_counts_a_rise(self):
        code, out, _ = run(["score", "--compare", "main", "--fail-on", "cognitive>5"], self.repo.root)
        self.assertEqual(code, 1)
        self.assertIn("over limit: grows cognitive 6 > 5", out)
        self.assertNotIn("already_big cognitive", out)    # over the limit, but not changed

    def test_fail_on_whole_program(self):
        code, out, _ = run(["score", "--fail-on", "nesting>2"], self.repo.root)
        self.assertEqual(code, 1)
        self.assertIn("already_big nesting 3 > 2", out)
        code, _, _ = run(["score", "--fail-on", "nesting>3"], self.repo.root)
        self.assertEqual(code, 0)

    def test_bad_input_gives_exit_2_and_a_fix(self):
        code, _, err = run(["score", "--fail-on", "speed>3"], self.repo.root)
        self.assertEqual(code, 2)
        self.assertIn("write METRIC>N", err)
        code, _, err = run(["score", "--metrics", "beauty"], self.repo.root)
        self.assertEqual(code, 2)
        self.assertIn("unknown metric beauty", err)

    def test_markdown_for_a_pr_comment(self):
        code, out, _ = run(["score", "--compare", "main", "--format", "md"], self.repo.root)
        self.assertTrue(out.startswith("### codescore"))
        self.assertIn("| status | function |", out)

    def test_files_view_and_metric_order(self):
        code, out, _ = run(["score", "--files", "--metrics", "nesting"], self.repo.root)
        self.assertIn("max nesting", out)
        self.assertLess(out.index("pkg/code.py"), out.index("pkg/test_code.py"))

    def test_uncommitted_new_file_counts_as_changed(self):
        self.repo.write("pkg/new.py", "def brand_new():\n    return 1\n")
        code, out, _ = run(["score", "--changed", "main", "--functions"], self.repo.root)
        self.assertIn("brand_new", out)

    def test_external_adapter_from_config(self):
        self.repo.write("fake_adapter.py", """\
            import json, sys
            fns = [{"name": "jsfn", "file": p, "line": 1, "end_line": 3, "lines": 3, "params": 0, "cyclomatic": 2,
                    "cognitive": 7, "nesting": 1, "npath": 2, "exits": 1, "calls": []} for p in sys.argv[1:]]
            print(json.dumps({"functions": fns, "files": [{"file": p, "lines": 3, "tests": 0, "test_lines": 0}
                                                          for p in sys.argv[1:]]}))
            """)
        self.repo.write("web/app.js", "function jsfn() {}\n")
        self.repo.write(".codescore.json", json.dumps({"adapters": {".js": f"{sys.executable} fake_adapter.py"}}))
        code, out, _ = run(["score", "web", "--functions"], self.repo.root)
        self.assertEqual(code, 0, out)
        self.assertIn("jsfn", out)
        self.assertIn("web/app.js:1", out)

    def test_broken_adapter_is_a_clear_error(self):
        self.repo.write("web/app.js", "x\n")
        self.repo.write(".codescore.json", json.dumps({"adapters": {".js": f"{sys.executable} -c print(1+)"}}))
        code, _, err = run(["score", "web"], self.repo.root)
        self.assertEqual(code, 2)
        self.assertIn("adapter", err)

    def test_conform_reports_each_wrong_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "x.py").write_text("def f(a):\n    if a:\n        return 1\n")
            Path(tmp, "expected.json").write_text(json.dumps({"x.py": {"f": {"cognitive": 5}, "g": {"lines": 1}}}))
            code, out, _ = run(["conform", "--adapter", "python", tmp], HERE)
        self.assertEqual(code, 1)
        self.assertIn("f cognitive is 1, expected 5", out)
        self.assertIn("no function 'g'", out)

    def test_explain_prints_the_rules(self):
        code, out, _ = run(["explain"], HERE)
        self.assertEqual(code, 0)
        self.assertIn("Cognitive", out)

    def test_outside_git_scores_files_on_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.py").write_text("def f():\n    return 1\n")
            code, out, _ = run(["score", "--functions"], tmp)
            self.assertIn("f ", out)
            code, _, err = run(["score", "--changed"], tmp)
        self.assertEqual(code, 2)
        self.assertIn("git repository", err)


@unittest.skipUnless(HAS_CS, "pip install tree-sitter tree-sitter-c-sharp")
class CSharpAdapter(unittest.TestCase):
    def cs(self, src):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.cs").write_text(textwrap.dedent(src))
            r = subprocess.run([sys.executable, str(CS_ADAPTER), str(Path(tmp, "a.cs"))], capture_output=True, text=True)
        data = json.loads(r.stdout)
        return {f["name"]: f for f in data["functions"]}, data["errors"]

    def test_reference_examples_conform(self):
        code, out, _ = run(["conform", "--adapter", f"{sys.executable} {CS_ADAPTER}", str(CS_FIXTURES)], HERE)
        self.assertEqual(code, 0, out)

    def test_switch_expression_coalesce_and_conditional_access(self):
        f, _ = self.cs("""
            class A {
                int M(int k, string s) {
                    var r = k switch { 1 => 1, 2 => 2, _ => 0 };
                    return s?.Length ?? r;
                }
            }
            """)
        m = f["A.M"]
        self.assertEqual(m["cognitive"], 1)          # the switch; ?? and ?. are free
        self.assertEqual(m["cyclomatic"], 5)         # 2 extra arms, ?., ??

    def test_properties_and_nested_types_get_rows(self):
        f, _ = self.cs("""
            class A {
                class B { int X { get { return 1; } } }
                int Y => 2;
                int Auto { get; set; }
            }
            """)
        self.assertIn("A.B.X.get", f)
        self.assertIn("A.Y", f)
        self.assertNotIn("A.Auto.get", f)

    def test_test_methods_are_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "T.cs").write_text("class T {\n  [Fact]\n  public void One() { }\n  [Theory]\n  public void Two() { }\n}\n")
            r = subprocess.run([sys.executable, str(CS_ADAPTER), str(Path(tmp, "T.cs"))], capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout)["files"][0]["tests"], 2)

    def test_a_small_grammar_gap_still_scores_the_file(self):
        body = "\n".join(f"        int v{i} = {i};" for i in range(40))
        f, errors = self.cs(f"""
            class A {{
                void M() {{
                    var partial = 1;
                    partial = $"{{partial}} x";
            {body}
                }}
            }}
            """)
        self.assertEqual(errors, [])
        self.assertIn("A.M", f)

    def test_score_uses_the_bundled_adapter_for_cs(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "a.cs").write_text("class A { int M(bool a) { if (a) return 1; return 0; } }\n")
            code, out, _ = run(["score", "--functions"], tmp)
        self.assertIn("A.M", out)
        self.assertNotIn("not scored", out)


if __name__ == "__main__":
    unittest.main()
