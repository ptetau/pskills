#!/usr/bin/env python3
"""Tests for check_skill_form.py. Run: python3 scripts/test_check_skill_form.py"""

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_skill_form as csf  # noqa: E402

FM = "---\nname: demo\ndescription: x\n---\n\n"
GOOD = FM + """# pdlc demo

## Goal

The thing is done.

## Inputs

- The item.

## Outputs

- A file.

## Constraints

- One rule.

## Done when

- The file exists.
"""

STAGE_BLOCK = """- Goal: write it.
- Inputs: the spec.
- Outputs: the file.
- Done when: the file exists.
"""

STAGES = GOOD.replace("## Done when", "## Stages\n\n### 1. Write\n\n" + STAGE_BLOCK + "\n## Done when")


def problems(text, budgets=None):
    return csf.check("/x/demo/SKILL.md", text, budgets or {})


class Form(unittest.TestCase):
    def test_good(self):
        self.assertEqual(problems(GOOD), [])

    def test_good_with_stages(self):
        self.assertEqual(problems(STAGES), [])

    def test_missing_section(self):
        out = problems(GOOD.replace("## Inputs\n\n- The item.\n\n", ""))
        self.assertTrue(any('missing section "## Inputs"' in p for p in out))

    def test_wrong_order(self):
        text = GOOD.replace("## Inputs", "## TMP").replace("## Outputs", "## Inputs").replace("## TMP", "## Outputs")
        self.assertTrue(any("out of order" in p for p in problems(text)))

    def test_unknown_section(self):
        self.assertTrue(any("unknown section" in p for p in problems(GOOD + "\n## Notes\n\nx\n")))

    def test_heading_in_code_fence_ignored(self):
        self.assertEqual(problems(GOOD + "\n```\n## Notes\n```\n"), [])

    def test_constraints_limit(self):
        nine = GOOD.replace("- One rule.\n", "".join(f"- Rule {i}.\n" for i in range(9)))
        self.assertTrue(any("9 items" in p for p in problems(nine)))
        eight = GOOD.replace("- One rule.\n", "".join(f"- Rule {i}.\n" for i in range(8)))
        self.assertEqual(problems(eight), [])

    def test_stage_without_labels(self):
        self.assertTrue(any("no labels" in p for p in problems(STAGES.replace(STAGE_BLOCK, "Write it.\n"))))

    def test_stage_missing_label(self):
        out = problems(STAGES.replace("- Inputs: the spec.\n", ""))
        self.assertTrue(any('missing label "Inputs"' in p for p in out))

    def test_stage_label_order(self):
        out = problems(STAGES.replace("- Goal: write it.\n- Inputs: the spec.", "- Inputs: the spec.\n- Goal: write it."))
        self.assertTrue(any("out of order" in p for p in out))

    def test_stage_too_long(self):
        extra = "- Constraints: a.\n\nMore.\n\nEven more.\n"
        out = problems(STAGES.replace(STAGE_BLOCK, STAGE_BLOCK + extra))
        self.assertTrue(any("at most 6" in p for p in out))

    def test_stage_wrapped_lines_count_once(self):
        out = problems(STAGES.replace("- Goal: write it.\n", "- Goal: write it\n" + "  and more\n" * 5))
        self.assertEqual(out, [])

    def test_repeated_section(self):
        self.assertTrue(any("a section repeats" in p for p in problems(GOOD + "\n## Goal\n\nx\n")))

    def test_section_before_title(self):
        out = problems(GOOD.replace("# pdlc demo\n\n", "## Goal\n\nx\n\n# pdlc demo\n\n", 1))
        self.assertTrue(any("must come first" in p for p in out))

    def test_second_title(self):
        self.assertTrue(any("found 2" in p for p in problems(GOOD + "\n# Another\n")))

    def test_stage_missing_done_when(self):
        out = problems(STAGES.replace("- Done when: the file exists.\n\n## Done when", "\n## Done when"))
        self.assertTrue(any('missing label "Done when"' in p for p in out))

    def test_stage_heading_outside_stages(self):
        out = problems(GOOD.replace("- One rule.", "- One rule.\n\n### 1. Loose"))
        self.assertTrue(any("outside" in p for p in out))

    def test_fenced_lines_not_counted(self):
        fence = "```\n" + "".join(f"- Rule {i}.\n" for i in range(9)) + "```\n"
        self.assertEqual(problems(GOOD.replace("- One rule.\n", "- One rule.\n" + fence)), [])
        tilde = fence.replace("```", "~~~")
        self.assertEqual(problems(GOOD.replace("- One rule.\n", "- One rule.\n" + tilde)), [])
        stage = "```\n- Goal: x\n- Goal: y\n```\n"
        self.assertEqual(problems(STAGES.replace(STAGE_BLOCK, STAGE_BLOCK + stage)), [])

    def test_other_fence_marker_does_not_close_fence(self):
        text = GOOD + "\n```\n~~~\n## Notes\n```\n"
        self.assertEqual(problems(text), [])
        text = GOOD + "\n~~~\n```\n## Notes\n~~~\n"
        self.assertEqual(problems(text), [])

    def test_tilde_fence_hides_headings(self):
        self.assertEqual(problems(GOOD + "\n~~~\n## Notes\n~~~\n"), [])

    def test_no_front_matter(self):
        self.assertIn("no front matter", problems(GOOD[len(FM):]))

    def test_empty_stages_section(self):
        out = problems(GOOD.replace("## Done when", "## Stages\n\nNone.\n\n## Done when"))
        self.assertTrue(any('no "###" stage' in p for p in out))


class Budget(unittest.TestCase):
    def test_under(self):
        self.assertEqual(problems(GOOD, {"demo": 500}), [])

    def test_over(self):
        self.assertTrue(any("budget 10 (10 + earned 0)" in p for p in problems(GOOD, {"demo": 10})))

    def test_earned_raises_budget(self):
        words = len(GOOD[len(FM):].split())
        earned = {"demo": [{"rule": "r", "words": 30, "evidence": "run: R7"}]}
        b = {"demo": words - 20, "earned": earned}
        self.assertEqual(problems(GOOD, b), [])
        b = {"demo": words - 31, "earned": earned}
        self.assertTrue(any(f"budget {words - 1} ({words - 31} + earned 30)" in p
                            for p in problems(GOOD, b)))

    def test_earned_sums_entries(self):
        e = [{"rule": "a", "words": 5, "evidence": "x"}, {"rule": "b", "words": 7, "evidence": "y"}]
        self.assertEqual(csf.effective_budget({"demo": 200, "earned": {"demo": e}}, "demo"), (212, 12))
        self.assertEqual(csf.effective_budget({"demo": 200}, "demo"), (200, 0))

    def test_validate_budgets(self):
        ok = {"demo": 200, "enforced": [], "earned": {"demo": [{"rule": "r", "words": 1, "evidence": "e"}]}}
        self.assertEqual(csf.validate_budgets(ok), [])
        self.assertEqual(csf.validate_budgets({"demo": 200}), [])
        bad = [
            {"demo": 200, "earned": []},
            {"demo": 200, "earned": {"demo": {}}},
            {"demo": 200, "earned": {"other": [{"rule": "r", "words": 1, "evidence": "e"}]}},
            {"demo": 200, "earned": {"demo": ["x"]}},
            {"demo": 200, "earned": {"demo": [{"rule": "", "words": 1, "evidence": "e"}]}},
            {"demo": 200, "earned": {"demo": [{"words": 1, "evidence": "e"}]}},
            {"demo": 200, "earned": {"demo": [{"rule": "r", "words": 0, "evidence": "e"}]}},
            {"demo": 200, "earned": {"demo": [{"rule": "r", "words": "5", "evidence": "e"}]}},
            {"demo": 200, "earned": {"demo": [{"rule": "r", "words": True, "evidence": "e"}]}},
            {"demo": 200, "earned": {"demo": [{"rule": "r", "words": 1, "evidence": " "}]}},
            {"demo": 200, "earned": {"demo": [{"rule": "r", "words": 1}]}},
        ]
        for b in bad:
            self.assertTrue(csf.validate_budgets(b), b)

    def test_every_pdlc_skill_targets_200(self):
        with open(os.path.join(HERE, "skill_budgets.json")) as f:
            budgets = json.load(f)
        skills = os.path.join(HERE, "..", "plugins", "pdlc", "skills")
        raised = budgets.get("raised", {})
        for name in os.listdir(skills):
            # Only the user can raise the target; each raise names its reason.
            if name in raised:
                self.assertTrue(raised[name].strip(), name)
                self.assertGreater(budgets[name], 200, name)
            else:
                self.assertEqual(budgets[name], 200, name)
        self.assertEqual(csf.validate_budgets(budgets), [])

    def test_no_budget_only_form(self):
        self.assertEqual(problems(GOOD, {"other": 1}), [])

    def test_front_matter_not_counted(self):
        words = len(GOOD[len(FM):].split())
        self.assertEqual(problems(GOOD, {"demo": words}), [])
        self.assertTrue(problems(GOOD, {"demo": words - 1}))

    def test_enforced_list_is_in_budgets(self):
        with open(os.path.join(HERE, "skill_budgets.json")) as f:
            budgets = json.load(f)
        self.assertIsInstance(budgets["enforced"], list)
        for name in budgets["enforced"]:
            self.assertIn(name, budgets)

    def test_budget_file_covers_pdlc_skills(self):
        with open(os.path.join(HERE, "skill_budgets.json")) as f:
            budgets = json.load(f)
        skills = os.path.join(HERE, "..", "plugins", "pdlc", "skills")
        for name in os.listdir(skills):
            self.assertIn(name, budgets)


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, "check_skill_form.py"), *args],
                              capture_output=True, text=True)

    def test_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "demo"))
            path = os.path.join(d, "demo", "SKILL.md")
            with open(path, "w") as f:
                f.write(GOOD)
            self.assertEqual(self.run_cli(path).returncode, 0)
            with open(path, "w") as f:
                f.write(GOOD.replace("## Goal", "## Aim"))
            r = self.run_cli(path)
            self.assertEqual(r.returncode, 1)
            self.assertIn("missing section", r.stdout)
        self.assertEqual(self.run_cli("--nope", "x").returncode, 2)
        self.assertEqual(self.run_cli("/no/such/file").returncode, 2)
        self.assertEqual(self.run_cli("--budgets", "/no/such.json", "x").returncode, 2)
        self.assertEqual(self.run_cli("--budgets").returncode, 2)

    def test_bad_earned_exits_2(self):
        with tempfile.TemporaryDirectory() as d:
            b = os.path.join(d, "b.json")
            with open(b, "w") as f:
                json.dump({"demo": 200, "earned": {"demo": [{"rule": "r", "words": 0, "evidence": "e"}]}}, f)
            r = self.run_cli("--budgets", b)
            self.assertEqual(r.returncode, 2)
            self.assertIn("earned", r.stderr)

    def test_no_argument_run_uses_enforced_list(self):
        with tempfile.TemporaryDirectory() as d:
            b = os.path.join(d, "b.json")
            with open(b, "w") as f:
                json.dump({"trace": 1, "enforced": ["trace"]}, f)
            self.assertEqual(self.run_cli("--budgets", b).returncode, 1)

    def test_no_argument_checks_enforced_skills(self):
        with tempfile.TemporaryDirectory() as d:
            skills = os.path.join(d, "plugins", "pdlc", "skills", "demo")
            os.makedirs(skills)
            path = os.path.join(skills, "SKILL.md")
            budgets = os.path.join(d, "b.json")
            with open(path, "w") as f:
                f.write(GOOD)
            with open(budgets, "w") as f:
                json.dump({"demo": 500, "enforced": []}, f)
            self.assertEqual(csf.run_enforced(json.loads(open(budgets).read()), d), 0)
            with open(budgets, "w") as f:
                json.dump({"demo": 500, "enforced": ["demo"]}, f)
            self.assertEqual(csf.run_enforced(json.loads(open(budgets).read()), d), 0)
            with open(path, "w") as f:
                f.write(GOOD.replace("## Goal", "## Aim"))
            self.assertEqual(csf.run_enforced(json.loads(open(budgets).read()), d), 1)

    def test_enforced_name_with_a_plugin_prefix_checks_that_plugin(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "plugins", "slice", "skills", "demo")
            os.makedirs(folder)
            path = os.path.join(folder, "SKILL.md")
            with open(path, "w") as f:
                f.write(GOOD)
            budgets = {"slice:demo": 500, "demo": 1, "enforced": ["slice:demo"]}
            self.assertEqual(csf.run_enforced(budgets, d), 0)
            # The budget of "slice:demo" applies, not the one of "demo".
            budgets["slice:demo"] = 1
            self.assertEqual(csf.run_enforced(budgets, d), 1)
            with open(path, "w") as f:
                f.write(GOOD.replace("## Goal", "## Aim"))
            budgets["slice:demo"] = 500
            self.assertEqual(csf.run_enforced(budgets, d), 1)

    def test_enforced_standalone_skill_is_found_in_skills(self):
        with tempfile.TemporaryDirectory() as d:
            folder = os.path.join(d, "skills", "solo")
            os.makedirs(folder)
            path = os.path.join(folder, "SKILL.md")
            with open(path, "w") as f:
                f.write(GOOD)
            budgets = {"solo": 500, "enforced": ["solo"]}
            self.assertEqual(csf.run_enforced(budgets, d), 0)
            budgets["solo"] = 1
            self.assertEqual(csf.run_enforced(budgets, d), 1)

    def test_every_slice_skill_is_enforced_with_a_budget_of_200(self):
        with open(os.path.join(HERE, "skill_budgets.json")) as f:
            budgets = json.load(f)
        skills = os.path.join(HERE, "..", "plugins", "slice", "skills")
        for name in os.listdir(skills):
            self.assertIn("slice:" + name, budgets["enforced"])
            self.assertEqual(budgets["slice:" + name], 200)

    def test_no_argument_run_passes_in_repo(self):
        self.assertEqual(self.run_cli().returncode, 0)


if __name__ == "__main__":
    unittest.main()
