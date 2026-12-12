#!/usr/bin/env python3
"""Tests for the shared workflow engine: layers, validation, primitives, and routes.
Run: python3 shared/workflow/test_workflow.py"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

import workflow  # noqa: E402

BASE = {
    "schema": "pskills-workflow/1",
    "harness": "test",
    "entities": {"item": {"statuses": ["new", "done"]}},
    "paths": {"checks": {"config": "check folders"}, "app": {"globs": ["src/**"]}},
    "roles": {
        "builder": {"agent": "t:builder", "read": ["app", "checks"], "write": ["app"]},
        "test-writer": {"agent": "t:test-writer", "read": ["checks"], "write": ["checks"]},
    },
    "barriers": [
        {"id": "builder-no-checks", "role": "builder", "deny": "write", "paths": "checks",
         "note": "The builder cannot change the checks."},
        {"id": "writer-no-app", "role": "test-writer", "deny": "read", "paths": "app"},
    ],
    "stages": [{"id": "make", "entity": "item", "role": "builder"},
               {"id": "check", "entity": "item", "role": "test-writer"}],
    "routes": {"item": [{"id": "new", "when": {"status": "new"}, "then": "check"},
                        {"id": "rest", "then": "make"}]},
    "gates": [{"id": "pass", "kind": "checks-pass", "at": "merge"}],
    "reviews": [{"id": "security"}, {"id": "privacy", "when": {"touches_personal_data": True}}],
    "checkpoints": [{"id": "approve", "kind": "approve-merge"}],
    "risk": {"tiers": ["low", "standard", "high"], "default": "standard", "reviewer_can_raise": True,
             "rules": [{"id": "auth", "tier": "high", "match": {"paths": ["auth/**"]}}]},
    "policy_types": {"test_order": {"type": "enum", "values": ["red-first", "blind-after"]},
                     "delivery": {"type": "delivery"}, "rounds": {"type": "int"}},
    "policy": {"test_order": "red-first", "delivery": "stacked-branches", "rounds": 3},
    "presets": {"fast": {"policy": {"rounds": 1}}, "lean": {"reviews": [{"id": "privacy", "remove": True}]}},
}


def write(folder, name, data):
    path = Path(folder) / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


class Layers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.default = write(self.tmp.name, "workflow.json", BASE)

    def test_the_default_alone_loads(self):
        self.assertEqual(workflow.load(self.default)["policy"]["rounds"], 3)

    def test_a_part_file_merges_into_the_default(self):
        write(self.tmp.name, "workflow.extra.json", {"gates": [{"id": "scan", "kind": "security-scan", "at": "commit"}]})
        gates = [g["id"] for g in workflow.load(self.default)["gates"]]
        self.assertEqual(gates, ["pass", "scan"])

    def test_an_override_replaces_a_scalar_and_merges_a_list_by_id(self):
        override = write(self.tmp.name, "override.json",
                         {"policy": {"rounds": 5}, "gates": [{"id": "pass", "at": "commit"}]})
        loaded = workflow.load(self.default, override)
        self.assertEqual(loaded["policy"]["rounds"], 5)
        self.assertEqual(loaded["policy"]["test_order"], "red-first")
        self.assertEqual(loaded["gates"], [{"id": "pass", "kind": "checks-pass", "at": "commit"}])

    def test_remove_drops_an_item(self):
        override = write(self.tmp.name, "override.json", {"reviews": [{"id": "privacy", "remove": True}]})
        self.assertEqual([r["id"] for r in workflow.load(self.default, override)["reviews"]], ["security"])

    def test_presets_apply_in_order_before_the_override(self):
        override = write(self.tmp.name, "override.json", {"presets": ["fast", "lean"], "policy": {"test_order": "blind-after"}})
        loaded = workflow.load(self.default, override)
        self.assertEqual(loaded["policy"], {"test_order": "blind-after", "delivery": "stacked-branches", "rounds": 1})
        self.assertEqual([r["id"] for r in loaded["reviews"]], ["security"])

    def test_an_unknown_preset_is_an_error(self):
        override = write(self.tmp.name, "override.json", {"presets": ["nope"]})
        with self.assertRaisesRegex(workflow.WorkflowError, "nope"):
            workflow.load(self.default, override)

    def test_a_missing_override_file_is_no_override(self):
        self.assertEqual(workflow.load(self.default, Path(self.tmp.name) / "absent.json")["policy"]["rounds"], 3)


class Validate(unittest.TestCase):
    def problems(self, change):
        data = copy.deepcopy(BASE)
        change(data)
        return workflow.problems(data)

    def test_the_base_is_valid(self):
        self.assertEqual(workflow.problems(BASE), [])

    def test_a_role_that_breaks_a_barrier_is_refused(self):
        found = self.problems(lambda d: d["roles"]["builder"]["write"].append("checks"))
        self.assertTrue(any("builder-no-checks" in p for p in found), found)

    def test_a_read_barrier_is_refused_too(self):
        found = self.problems(lambda d: d["roles"]["test-writer"]["read"].append("app"))
        self.assertTrue(any("writer-no-app" in p for p in found), found)

    def test_an_override_cannot_remove_a_barrier(self):
        with tempfile.TemporaryDirectory() as tmp:
            default = write(tmp, "workflow.json", BASE)
            override = write(tmp, "override.json", {"barriers": [{"id": "builder-no-checks", "remove": True}],
                                                    "roles": {"builder": {"write": ["app", "checks"]}}})
            with self.assertRaisesRegex(workflow.WorkflowError, "builder-no-checks"):
                workflow.load(default, override)

    def test_an_override_cannot_change_a_barrier(self):
        with tempfile.TemporaryDirectory() as tmp:
            default = write(tmp, "workflow.json", BASE)
            override = write(tmp, "override.json", {"barriers": [{"id": "builder-no-checks", "paths": "app"}]})
            with self.assertRaisesRegex(workflow.WorkflowError, "builder-no-checks"):
                workflow.load(default, override)

    def test_an_unknown_gate_kind_is_refused(self):
        found = self.problems(lambda d: d["gates"].append({"id": "x", "kind": "vibes", "at": "merge"}))
        self.assertTrue(any("vibes" in p for p in found), found)

    def test_an_unknown_checkpoint_kind_is_refused(self):
        found = self.problems(lambda d: d["checkpoints"].append({"id": "x", "kind": "wave"}))
        self.assertTrue(any("wave" in p for p in found), found)

    def test_a_route_to_a_missing_stage_is_refused(self):
        found = self.problems(lambda d: d["routes"]["item"].append({"id": "x", "then": "ship"}))
        self.assertTrue(any("ship" in p for p in found), found)

    def test_a_role_with_a_missing_path_set_is_refused(self):
        found = self.problems(lambda d: d["roles"]["builder"]["read"].append("docs"))
        self.assertTrue(any("docs" in p for p in found), found)

    def test_a_stage_with_a_missing_role_is_refused(self):
        found = self.problems(lambda d: d["stages"].append({"id": "x", "entity": "item", "role": "ghost"}))
        self.assertTrue(any("ghost" in p for p in found), found)

    def test_a_policy_value_must_fit_its_type(self):
        found = self.problems(lambda d: d["policy"].update(test_order="sideways"))
        self.assertTrue(any("sideways" in p for p in found), found)
        found = self.problems(lambda d: d["policy"].update(rounds="three"))
        self.assertTrue(any("rounds" in p for p in found), found)

    def test_an_undeclared_policy_key_is_refused(self):
        found = self.problems(lambda d: d["policy"].update(speed="max"))
        self.assertTrue(any("speed" in p for p in found), found)

    def test_a_delivery_policy_must_name_a_known_mode(self):
        found = self.problems(lambda d: d["policy"].update(delivery="carrier-pigeon"))
        self.assertTrue(any("carrier-pigeon" in p for p in found), found)

    def test_a_risk_rule_must_name_a_tier_and_known_matches(self):
        found = self.problems(lambda d: d["risk"]["rules"].append({"id": "x", "tier": "huge", "match": {"moon": 1}}))
        self.assertTrue(any("huge" in p for p in found), found)
        self.assertTrue(any("moon" in p for p in found), found)


class Handoffs(unittest.TestCase):
    def data(self, **make):
        data = copy.deepcopy(BASE)
        data["stages"][0].update(make)
        return data

    def test_with_no_next_a_stage_hands_off_to_the_stage_after_it(self):
        self.assertEqual(workflow.permitted_next(BASE), {"make": ["check", "user"], "check": ["user"]})

    def test_next_comes_first_then_the_send_backs_then_user(self):
        data = self.data(next="check", sends_back=["make"])
        self.assertEqual(workflow.permitted_next(data)["make"], ["check", "make", "user"])

    def test_an_unknown_next_or_send_back_is_refused(self):
        found = workflow.problems(self.data(next="ship", sends_back=["plan"]))
        self.assertIn("stage make: next names the unknown stage ship", found)
        self.assertIn("stage make: sends_back names the unknown stage plan", found)

    def test_effective_gives_the_next_stage_and_the_send_backs(self):
        found = workflow.effective(self.data(next="check", sends_back=["make"]), stage="make")
        self.assertEqual((found["next_stage"], found["sends_back"]), ("check", ["make"]))


class PolicyLayers(unittest.TestCase):
    def data(self):
        data = copy.deepcopy(BASE)
        data["policy_types"]["test_order"]["layers"] = {
            "blind-after": {"routes": {"item": [{"id": "new", "then": "make"}]},
                            "gates": [{"id": "blind", "kind": "tests-blind", "at": "merge"}]}}
        return data

    def load(self, data, override=None):
        with tempfile.TemporaryDirectory() as tmp:
            default = write(tmp, "workflow.json", data)
            layer = write(tmp, "override.json", override) if override is not None else None
            return workflow.load(default, layer)

    def test_the_default_value_applies_no_layer(self):
        data = self.load(self.data())
        self.assertEqual(workflow.route(data, "item", {"status": "new"}), ("stage", "check", None))
        self.assertNotIn("blind", [g["id"] for g in data["gates"]])

    def test_an_override_value_applies_its_layer(self):
        data = self.load(self.data(), {"policy": {"test_order": "blind-after"}})
        self.assertEqual(workflow.route(data, "item", {"status": "new"}), ("stage", "make", None))
        self.assertIn("blind", [g["id"] for g in data["gates"]])

    def test_the_override_wins_over_the_layer(self):
        data = self.load(self.data(), {"policy": {"test_order": "blind-after"},
                                       "routes": {"item": [{"id": "new", "then": "check"}]}})
        self.assertEqual(workflow.route(data, "item", {"status": "new"}), ("stage", "check", None))

    def test_a_layer_for_an_unknown_value_is_refused(self):
        data = self.data()
        data["policy_types"]["test_order"]["layers"]["green-first"] = {}
        self.assertTrue(any("green-first" in p for p in workflow.problems(data)))

    def test_the_view_shows_what_each_layer_changes(self):
        text = workflow.render(self.data(), "workflow.json")
        self.assertIn("### Policy layers", text)
        self.assertIn("| test_order | blind-after |", text)
        self.assertIn("tests-blind", text)

    def test_an_unsupported_value_names_the_supported_ones(self):
        data = self.data()
        data["policy"]["test_order"] = "sideways"
        found = workflow.problems(data)
        self.assertIn("policy test_order: 'sideways' is not a permitted value. This workflow supports only "
                      "red-first, blind-after", found)


MUTMUT = "m.a__mutmut_1: killed\nm.a__mutmut_2: survived\nm.b__mutmut_1: no tests\nm.b__mutmut_2: timeout\n"
STRYKER = {"schemaVersion": "1", "files": {"src/a.js": {"mutants": [
    {"id": "1", "mutatorName": "Equality", "status": "Killed", "location": {"start": {"line": 3}}},
    {"id": "2", "mutatorName": "Boolean", "status": "Survived", "location": {"start": {"line": 7}}},
    {"id": "3", "mutatorName": "Block", "status": "CompileError", "location": {"start": {"line": 9}}}]}}}


class Mutation(unittest.TestCase):
    GATE = {"id": "mutants", "kind": "mutation-score", "at": "merge", "config": "mutation",
            "format": "mutmut", "min_score": 80}

    def gate_problems(self, **change):
        data = copy.deepcopy(BASE)
        data["gates"].append(dict(self.GATE, **change))
        return workflow.problems(data)

    def test_a_complete_gate_is_valid(self):
        self.assertEqual(self.gate_problems(), [])

    def test_the_gate_needs_a_known_format_and_a_score_in_range(self):
        self.assertTrue(any("format" in p for p in self.gate_problems(format="pitest")))
        self.assertTrue(any("min_score" in p for p in self.gate_problems(min_score=120)))
        self.assertTrue(any("config" in p for p in self.gate_problems(config="")))

    def test_mutmut_lines_give_the_score_and_the_survivors(self):
        score, survivors, total = workflow.mutation_result(MUTMUT, "mutmut")
        self.assertEqual((score, total), (50, 4))
        self.assertEqual(survivors, ["m.a__mutmut_2 (survived)", "m.b__mutmut_1 (no tests)"])

    def test_a_stryker_report_gives_the_score_and_the_survivors(self):
        score, survivors, total = workflow.mutation_result(json.dumps(STRYKER), "stryker-json")
        self.assertEqual((score, total), (50, 2))
        self.assertEqual(survivors, ["src/a.js:7 Boolean (survived)"])

    def test_output_with_no_mutants_is_an_error(self):
        with self.assertRaises(workflow.WorkflowError):
            workflow.mutation_result("nothing here\n", "mutmut")


class Risk(unittest.TestCase):
    def tier(self, match, files):
        data = copy.deepcopy(BASE)
        data["risk"]["rules"] = [{"id": "r", "tier": "low", "match": match}]
        return workflow.risk_tier(data, {"changed_files": files})

    def test_only_paths_needs_each_changed_file_to_match(self):
        self.assertEqual(self.tier({"only_paths": ["docs/*"]}, ["docs/a.md"]), ("low", "r"))
        self.assertEqual(self.tier({"only_paths": ["docs/*"]}, ["docs/a.md", "src/b.py"]), ("standard", "default"))
        self.assertEqual(self.tier({"only_paths": ["docs/*"]}, []), ("standard", "default"))

    def test_paths_needs_one_changed_file_to_match(self):
        self.assertEqual(self.tier({"paths": ["auth/*"]}, ["docs/a.md", "auth/b.py"]), ("low", "r"))


HISTORY = [
    {"sha": "a1a1", "subject": "Build CH-0002: x", "body": "",
     "trailers": {"Intent": ["IN-0001"], "Change": ["CH-0002"], "Req": ["CAP-x.R1"]}},
    {"sha": "b2b2", "subject": "Build CH-0003: y", "body": "",
     "trailers": {"Intent": ["IN-0001"], "Change": ["CH-0003"], "Req": ["CAP-x.R2"]}},
    {"sha": "c3c3", "subject": "Fix the count of words", "body": "", "trailers": {"Req": ["CAP-x.R1"]}},
    {"sha": "d4d4", "subject": "Revert \"Build CH-0002: x\"", "body": "This reverts commit a1a1.", "trailers": {}},
]


class Outcomes(unittest.TestCase):
    def test_a_revert_and_a_fix_count_for_the_change(self):
        found = workflow.outcomes(HISTORY, "Change", "Req")
        self.assertEqual(found["CH-0002"], {"commits": 1, "reverts": 1, "fixes": 1})
        self.assertEqual(found["CH-0003"], {"commits": 1, "reverts": 0, "fixes": 0})

    def test_the_counts_add_up_for_the_intent(self):
        self.assertEqual(workflow.outcomes(HISTORY, "Intent", "Req")["IN-0001"],
                         {"commits": 2, "reverts": 1, "fixes": 1})

    def test_a_fix_before_the_work_does_not_count(self):
        early = [HISTORY[2], HISTORY[0]]
        self.assertEqual(workflow.outcomes(early, "Change", "Req")["CH-0002"]["fixes"], 0)

    def test_a_slice_fix_names_the_same_slice(self):
        history = [{"sha": "e5", "subject": "Slice S1: Count", "body": "", "trailers": {"Slice": ["S1"]}},
                   {"sha": "f6", "subject": "Fix S1 for empty text", "body": "", "trailers": {"Slice": ["S1"]}}]
        self.assertEqual(workflow.outcomes(history, "Slice", "Slice")["S1"], {"commits": 1, "reverts": 0, "fixes": 1})


class Primitives(unittest.TestCase):
    def test_the_registry_holds_the_gates_that_the_harnesses_need(self):
        needed = {"checks-pass", "lock-unchanged", "review-passed", "interface-in-specs", "acceptance-passed",
                  "requirements-verified", "stack-ready", "trailers-present", "human-approval",
                  "tests-pass", "no-regression", "security-scan", "no-open-major", "round-limit"}
        self.assertEqual(needed - set(workflow.GATE_KINDS), set())

    def test_the_registry_holds_the_checkpoints_and_delivery_modes(self):
        self.assertEqual({"ratify", "answer", "approve-merge"} - set(workflow.CHECKPOINT_KINDS), set())
        self.assertEqual({"stacked-branches", "commit-on-branch", "pr-per-slice", "native-stack"}
                         - set(workflow.DELIVERY_MODES), set())


class DeliveryValues(unittest.TestCase):
    """A delivery type can list the modes that its harness supports, in `values`."""

    def data(self, values, chosen):
        data = copy.deepcopy(BASE)
        data["policy_types"]["delivery"]["values"] = values
        data["policy"]["delivery"] = chosen
        return data

    def test_a_listed_mode_is_valid(self):
        self.assertEqual(workflow.problems(self.data(["stacked-branches", "native-stack"], "native-stack")), [])

    def test_a_known_mode_that_is_not_listed_names_the_supported_ones(self):
        found = workflow.problems(self.data(["stacked-branches", "native-stack"], "pr-per-slice"))
        self.assertIn("policy delivery: 'pr-per-slice' is not a permitted value. This workflow supports only "
                      "stacked-branches, native-stack", found)

    def test_each_listed_value_must_be_a_known_mode(self):
        found = workflow.problems(self.data(["stacked-branches", "carrier-pigeon"], "stacked-branches"))
        self.assertTrue(any("carrier-pigeon" in p for p in found), found)

    def test_with_no_values_any_known_mode_fits(self):
        data = copy.deepcopy(BASE)
        data["policy"]["delivery"] = "native-stack"
        self.assertEqual(workflow.problems(data), [])


class Routes(unittest.TestCase):
    def test_the_first_matching_rule_wins(self):
        self.assertEqual(workflow.route(BASE, "item", {"status": "new"}), ("stage", "check", None))
        self.assertEqual(workflow.route(BASE, "item", {"status": "done"}), ("stage", "make", None))


class Cli(unittest.TestCase):
    def test_validate_exits_1_on_a_problem(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = copy.deepcopy(BASE)
            bad["roles"]["builder"]["write"].append("checks")
            path = write(tmp, "workflow.json", bad)
            done = subprocess.run([sys.executable, str(HERE / "workflow.py"), "validate", str(path)],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("builder-no-checks", done.stdout)
            path = write(tmp, "workflow.json", BASE)
            done = subprocess.run([sys.executable, str(HERE / "workflow.py"), "validate", str(path)],
                                  capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


def run(*args):
    return subprocess.run([sys.executable, str(HERE / "workflow.py"), *map(str, args)], capture_output=True, text=True)


class Render(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = write(self.tmp.name, "workflow.json", BASE)
        self.out = Path(self.tmp.name) / "WORKFLOW.md"

    def test_render_writes_a_diagram_and_tables(self):
        done = run("render", self.path, "--out", self.out)
        self.assertEqual(done.returncode, 0, done.stderr)
        text = self.out.read_text()
        self.assertIn("```mermaid", text)
        self.assertIn("make", text)
        self.assertIn("The builder cannot change the checks.", text)
        for heading in ("## Stages", "## Roles and barriers", "## Gates", "## Reviews", "## Checkpoints",
                        "## Risk", "## Policy", "## Presets"):
            self.assertIn(heading, text)

    def test_check_passes_when_the_view_is_current_and_fails_after_a_change(self):
        run("render", self.path, "--out", self.out)
        self.assertEqual(run("render", self.path, "--out", self.out, "--check").returncode, 0)
        changed = copy.deepcopy(BASE)
        changed["stages"].append({"id": "ship", "entity": "item"})
        write(self.tmp.name, "workflow.json", changed)
        done = run("render", self.path, "--out", self.out, "--check")
        self.assertEqual(done.returncode, 1, done.stdout)
        self.assertIn("run workflow.py render %s --out %s" % (self.path, self.out), done.stdout)


class Explain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = write(self.tmp.name, "workflow.json", BASE)

    def explain(self, facts, *extra):
        facts_path = write(self.tmp.name, "facts.json", facts)
        done = run("explain", self.path, "--facts", facts_path, "--json", *extra)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def test_explain_gives_the_stage_and_the_rule_that_chose_it(self):
        found = self.explain({"entity": "item", "facts": {"status": "new"}})
        self.assertEqual((found["stage"], found["rule"]), ("check", "new"))
        self.assertEqual(found["role"], "test-writer")
        self.assertEqual(found["gates"], ["pass"])

    def test_a_review_with_a_when_runs_only_when_its_facts_match(self):
        self.assertEqual(self.explain({"entity": "item", "facts": {}})["reviews"], ["security"])
        found = self.explain({"entity": "item", "facts": {"touches_personal_data": True}})
        self.assertEqual(found["reviews"], ["security", "privacy"])

    def test_the_risk_tier_names_its_rule(self):
        found = self.explain({"entity": "item", "facts": {"changed_files": ["auth/login.py"]}})
        self.assertEqual(found["risk"], {"tier": "high", "rule": "auth"})
        found = self.explain({"entity": "item", "facts": {"changed_files": ["docs/x.md"]}})
        self.assertEqual(found["risk"], {"tier": "standard", "rule": "default"})

    def test_a_named_stage_needs_no_facts(self):
        done = run("explain", self.path, "make", "--json")
        self.assertEqual(json.loads(done.stdout)["role"], "builder", done.stderr)

    def test_the_text_form_names_the_stage(self):
        facts_path = write(self.tmp.name, "facts.json", {"entity": "item", "facts": {"status": "new"}})
        done = run("explain", self.path, "--facts", facts_path)
        self.assertIn("check", done.stdout)
        self.assertIn("new", done.stdout)


class Hardening(unittest.TestCase):
    """An override cannot weaken a barrier by a side door."""

    def load_with(self, override):
        with tempfile.TemporaryDirectory() as tmp:
            default = write(tmp, "workflow.json", BASE)
            return workflow.load(default, write(tmp, "override.json", override))

    def test_a_barrier_must_name_a_known_path_set(self):
        data = copy.deepcopy(BASE)
        data["barriers"].append({"id": "x", "role": "builder", "deny": "write", "paths": "nowhere"})
        self.assertTrue(any("nowhere" in p for p in workflow.problems(data)))

    def test_an_override_cannot_redefine_a_protected_path_set(self):
        with self.assertRaisesRegex(workflow.WorkflowError, "checks"):
            self.load_with({"paths": {"checks": {"globs": ["nothing/**"]}}})

    def test_an_override_cannot_move_a_protected_role_to_another_agent(self):
        with self.assertRaisesRegex(workflow.WorkflowError, "builder"):
            self.load_with({"roles": {"builder": {"agent": "t:someone-else"}}})

    def test_an_override_cannot_widen_a_protected_role(self):
        data = copy.deepcopy(BASE)
        data["paths"]["docs"] = {"globs": ["docs/**"]}
        with tempfile.TemporaryDirectory() as tmp:
            default = write(tmp, "workflow.json", data)
            override = write(tmp, "override.json", {"roles": {"test-writer": {"read": ["checks", "docs"]}}})
            with self.assertRaisesRegex(workflow.WorkflowError, "test-writer"):
                workflow.load(default, override)

    def test_an_override_can_narrow_a_protected_role(self):
        loaded = self.load_with({"roles": {"builder": {"read": ["app"]}}})
        self.assertEqual(loaded["roles"]["builder"]["read"], ["app"])

    def test_an_override_can_add_a_path_set_and_an_unprotected_role(self):
        loaded = self.load_with({"paths": {"docs": {"globs": ["docs/**"]}},
                                 "roles": {"writer": {"agent": "t:writer", "read": ["docs"], "write": ["docs"]}}})
        self.assertIn("writer", loaded["roles"])


class Conditions(unittest.TestCase):
    def test_any_holds_when_one_part_holds(self):
        when = {"any": [{"a": True}, {"b": True}]}
        self.assertTrue(workflow.applies(when, {"b": True}))
        self.assertFalse(workflow.applies(when, {}))

    def test_unless_holds_when_its_part_does_not(self):
        when = {"unless": {"rules_listed": False, "dependency_files": False}}
        self.assertFalse(workflow.applies(when, {"rules_listed": False, "dependency_files": False}))
        self.assertTrue(workflow.applies(when, {"rules_listed": True, "dependency_files": False}))
        self.assertTrue(workflow.applies(when, {}), "with no facts, the item applies")


REPO = HERE.parent.parent
PDLC = REPO / "plugins/pdlc/skills/init/references/bin/workflow.json"
SLICE = REPO / "plugins/slice/workflow.json"
LESSON_COMMITS = [
    {"sha": "a1", "subject": "Build CH-0001", "body": "", "trailers": {"Change": ["CH-0001"], "Ticket": ["T-1"]}},
    {"sha": "b2", "subject": "Fix the reset mail", "body": "", "trailers": {"Ticket": ["T-1"]}},
]


class LessonAsConfig(unittest.TestCase):
    """Each of the eight recommendations of docs/workflow-comparison-2026-12.md is a change to a
    project override or a preset only. Each test loads the default, then the same default with one
    override, and sees the behaviour change."""

    def flow(self, default, override=None):
        if override is None:
            return workflow.load(default)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "workflow.json"
            path.write_text(json.dumps(override))
            return workflow.load(default, path)

    def test_1_mutation_testing_is_one_policy(self):
        for default in (PDLC, SLICE):
            self.assertNotIn("mutation-score", workflow.effective(self.flow(default), stage="build")["gates"])
            on = self.flow(default, {"policy": {"mutation": "on"}})
            self.assertIn("mutation-score", workflow.effective(on, stage="build")["gates"])

    def test_2_tests_after_the_build_is_one_policy(self):
        self.assertEqual(workflow.permitted_next(self.flow(PDLC))["acceptance"][0], "tests")
        after = self.flow(PDLC, {"policy": {"test_order": "blind-after"}})
        self.assertEqual(workflow.permitted_next(after)["acceptance"][0], "build")
        self.assertIn("tests-blind", workflow.effective(after, stage="build")["gates"])

    def test_3_risk_tiers_are_one_preset(self):
        docs = {"changed_files": ["docs/x.md"]}
        auth = {"changed_files": ["auth/login.py"]}
        self.assertIn("approve-merge", workflow.effective(self.flow(PDLC), stage="show", facts=docs)["checkpoints"])
        tiered = self.flow(PDLC, {"presets": ["risk-tiered"]})
        self.assertNotIn("approve-merge", workflow.effective(tiered, stage="show", facts=docs)["checkpoints"])
        self.assertIn("approve-merge", workflow.effective(tiered, stage="show", facts=auth)["checkpoints"])

    def test_4_slice_team_mode_is_one_preset(self):
        auth = {"changed_files": ["auth/login.py"]}
        self.assertEqual(self.flow(SLICE)["policy"]["delivery"], "commit-on-branch")
        team = self.flow(SLICE, {"presets": ["team"]})
        self.assertEqual(team["policy"]["delivery"], "pr-per-slice")
        self.assertIn("approve-merge", workflow.effective(team, stage="build", facts=auth)["checkpoints"])

    def test_5_the_outcome_link_is_config(self):
        self.assertEqual(workflow.outcome_counts(self.flow(PDLC), LESSON_COMMITS)["changes"]["CH-0001"]["fixes"], 0)
        by_ticket = self.flow(PDLC, {"outcomes": {"changes": {"link": "Ticket"}}})
        self.assertEqual(workflow.outcome_counts(by_ticket, LESSON_COMMITS)["changes"]["CH-0001"]["fixes"], 1)

    def test_6_the_provenance_trailer_is_one_policy(self):
        self.assertNotIn("provenance", [g["id"] for g in self.flow(PDLC)["gates"]])
        on = self.flow(PDLC, {"policy": {"provenance": "on"}})
        gate = next(g for g in on["gates"] if g["id"] == "provenance")
        self.assertEqual(workflow.missing_trailers(gate, {}), ["Assisted-by: <agent>:<model>"])
        self.assertEqual(workflow.missing_trailers(gate, {"Assisted-by": ["claude-code:claude-x"]}), [])

    def test_an_empty_list_clears_a_list_of_items(self):
        self.assertEqual(workflow.merge({"checkpoints": [{"id": "approve"}]}, {"checkpoints": []}), {"checkpoints": []})
        self.assertEqual(self.flow(PDLC, {"checkpoints": []})["checkpoints"], [])
        with self.assertRaises(workflow.WorkflowError):
            self.flow(PDLC, {"barriers": []})

    def test_within_keeps_the_units_of_two_scopes_apart(self):
        commits = [
            {"sha": "a1", "subject": "Slice S1: a", "body": "", "trailers": {"Spec": ["001-a"], "Slice": ["S1"]}},
            {"sha": "b2", "subject": "Slice S1: b", "body": "", "trailers": {"Spec": ["002-b"], "Slice": ["S1"]}},
            {"sha": "c3", "subject": "Fix b", "body": "", "trailers": {"Spec": ["002-b"], "Slice": ["S1"]}},
        ]
        found = workflow.outcomes(commits, "Slice", "Slice", within="Spec")
        self.assertEqual(found["001-a/S1"], {"commits": 1, "reverts": 0, "fixes": 0})
        self.assertEqual(found["002-b/S1"], {"commits": 1, "reverts": 0, "fixes": 1})

    def test_an_outcome_entry_needs_a_unit_and_a_link(self):
        found = workflow.problems(dict(BASE, outcomes={"items": {"unit": "Item"}}))
        self.assertIn('outcomes items: give "unit" and "link", each a trailer name', found)

    def test_7_native_stacks_are_one_policy(self):
        self.assertEqual(self.flow(PDLC)["policy"]["delivery"], "stacked-branches")
        native = self.flow(PDLC, {"policy": {"delivery": "native-stack"}})
        self.assertEqual(workflow.effective(native, stage="show")["policy"]["delivery"], "native-stack")

    def test_8_the_bench_reads_the_stages_of_the_slice_workflow(self):
        sys.path.insert(0, str(REPO / "bench"))
        import run_bench
        data = json.loads(SLICE.read_text())
        data["stages"].append({"id": "deploy", "entity": data["stages"][-1]["entity"]})
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "workflow.json").write_text(json.dumps(data))
            stages = run_bench.harness_stages("slice", tmp)
        self.assertTrue(stages["skill_file"].search("skills/deploy/SKILL.md"))
        self.assertFalse(run_bench.harness_stages("slice")["skill_file"].search("skills/deploy/SKILL.md"))


class PolicyNeeds(unittest.TestCase):
    """A policy value can need a value of a different policy."""

    TYPES = {"reviews": {"type": "enum", "values": ["full", "lean"],
                         "needs": {"lean": {"test_order": "red-first"}}},
             "test_order": {"type": "enum", "values": ["red-first", "blind-after"]}}

    def found(self, **policy):
        return workflow.policy_problems(self.TYPES, policy)

    def test_a_value_with_its_need_met_has_no_problem(self):
        self.assertEqual(self.found(reviews="lean", test_order="red-first"), [])
        self.assertEqual(self.found(reviews="full", test_order="blind-after"), [])

    def test_a_value_with_its_need_not_met_is_a_problem(self):
        for policy in ({"reviews": "lean", "test_order": "blind-after"}, {"reviews": "lean"}):
            found = self.found(**policy)
            self.assertEqual(len(found), 1, policy)
            self.assertIn("needs the policy test_order to be 'red-first'", found[0])


if __name__ == "__main__":
    unittest.main()
