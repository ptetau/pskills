#!/usr/bin/env python3
"""The shared workflow engine of pdlc and slice.

A harness collects facts (statuses, handoffs, locks) and asks this engine for its next step. The
workflow file (JSON) holds the decisions: the stages, the roles and barriers, the gates, the
reviews, the human checkpoints, the risk rules, the policy, and for each entity an ordered route of
rules. `FORMAT.md` gives the format.

This is the master file. `scripts/sync_shared.py` copies it to each harness. Edit only this file.
Python 3.9 or later, standard library only.

Usage:
  python3 workflow.py validate WORKFLOW_JSON [--override OVERRIDE_JSON]
"""
import argparse
import copy
import json
import sys
from pathlib import Path

SCHEMA = "pskills-workflow/1"

# The primitives. Each kind is code in a harness: the engine only checks that a workflow names
# known kinds. A new kind is added here, in FORMAT.md, and in the harness that runs it.
GATE_KINDS = {
    "checks-pass": "Each check of the requirements passes.",
    "lock-unchanged": "The checks did not change after their lock.",
    "review-passed": "Each review that runs has passed.",
    "interface-in-specs": "Each interface entry of the change is in its spec, and not proposed.",
    "acceptance-passed": "The acceptance checks of the intent are locked, reviewed, and passed.",
    "requirements-verified": "Each requirement that the change touches is verified.",
    "stack-ready": "Each other change of the stack is ready to merge too.",
    "trailers-present": "Each commit carries the required trailers.",
    "human-approval": "A person approved the merge.",
    "tests-pass": "Each acceptance test of the slice passes.",
    "no-regression": "No test of a done slice fails.",
    "security-scan": "The security scan command exits 0.",
    "no-open-major": "No review file has an open major finding.",
    "round-limit": "The rounds that ran are within the limit of the policy.",
}
CHECKPOINT_KINDS = {
    "ratify": "A person confirms the spec before any build.",
    "answer": "A person answers an open question, then the stage runs again.",
    "approve-merge": "A person approves the merge.",
}
DELIVERY_MODES = {
    "stacked-branches": "A branch for each change, stacked on the branch below, with a pull request each.",
    "commit-on-branch": "One commit for each unit of work, on the current branch.",
}
RISK_MATCHES = {
    "paths": "A changed file matches one of these globs.",
    "dependency_files": "true: a changed file declares dependencies.",
    "diff_lines_over": "The diff changes more lines than this number.",
    "tags": "A requirement of the change has one of these tags.",
}
POLICY_TYPES = ("enum", "bool", "int", "delivery")
ACCESS = ("read", "write")


class WorkflowError(Exception):
    """The workflow file is not valid, or a rule gives a result that the workflow does not define."""


# ---------------------------------------------------------------------------------------------
# Layers

def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except ValueError as error:
        raise WorkflowError("%s: not valid JSON: %s" % (path, error))


def merge(base, layer):
    """`layer` merged onto `base`. An object merges by key. A list of objects with an "id" merges by
    id: an item with "remove": true removes the item, a new id goes at the end, and a known id merges.
    Anything else replaces."""
    if isinstance(base, dict) and isinstance(layer, dict):
        out = dict(base)
        for key, value in layer.items():
            out[key] = merge(base[key], value) if key in base else copy.deepcopy(value)
        return out
    if is_id_list(base) and is_id_list(layer):
        out = [copy.deepcopy(item) for item in base]
        for item in layer:
            at = next((i for i, old in enumerate(out) if old["id"] == item["id"]), None)
            if item.get("remove"):
                if at is not None:
                    del out[at]
            elif at is None:
                out.append(copy.deepcopy(item))
            else:
                out[at] = merge(out[at], item)
        return out
    return copy.deepcopy(layer)


def is_id_list(value):
    return isinstance(value, list) and all(isinstance(item, dict) and "id" in item for item in value)


def default_layer(path):
    """The default workflow at `path`, with each part file `<stem>.*.json` beside it merged in, in
    name order."""
    path = Path(path)
    data = read_json(path)
    for part in sorted(path.parent.glob(path.stem + ".*.json")):
        data = merge(data, read_json(part))
    return data


def load(default, override=None):
    """The effective workflow: the default (with its parts), then each preset that the override names,
    in order, then the override. A missing override file is no override. Raises WorkflowError when the
    result is not valid."""
    data = default_layer(default)
    if data.get("schema") != SCHEMA:
        raise WorkflowError("%s: schema must be %r" % (default, SCHEMA))
    barriers = copy.deepcopy(data.get("barriers", []))
    if override and Path(override).exists():
        layer = read_json(override)
        for name in layer.get("presets", []):
            if name not in data.get("presets", {}):
                raise WorkflowError("%s: unknown preset %r" % (override, name))
            data = merge(data, data["presets"][name])
        data = merge(data, {k: v for k, v in layer.items() if k != "presets"})
        data["applied_presets"] = list(layer.get("presets", []))
    found = problems(data)
    for barrier in barriers:
        now = next((b for b in data.get("barriers", []) if b.get("id") == barrier["id"]), None)
        if now != barrier:
            found.append("barrier %s: an override cannot remove or change a barrier" % barrier["id"])
    if found:
        raise WorkflowError("; ".join(found))
    return data


# ---------------------------------------------------------------------------------------------
# Validation

def problems(data):
    """The list of problems of one workflow, as sentences. An empty list means the workflow is valid."""
    found = []
    if data.get("schema") != SCHEMA:
        found.append("schema must be %r" % SCHEMA)
    entities = data.get("entities", {})
    paths = data.get("paths", {})
    roles = data.get("roles", {})
    stages = stage_ids(data)
    for name, spec in paths.items():
        if set(spec) - {"config", "globs", "note"} or not (set(spec) & {"config", "globs"}):
            found.append("path set %s: give \"config\" or \"globs\"" % name)
    for name, role in roles.items():
        for access in ACCESS:
            for path_set in role.get(access, []):
                if path_set not in paths:
                    found.append("role %s: %s names the unknown path set %s" % (name, access, path_set))
    for barrier in data.get("barriers", []):
        bid, role, deny = barrier.get("id"), barrier.get("role"), barrier.get("deny")
        if role not in roles:
            found.append("barrier %s: unknown role %s" % (bid, role))
        elif deny not in ACCESS:
            found.append("barrier %s: deny must be read or write" % bid)
        elif barrier.get("paths") in roles[role].get(deny, []) or \
                (deny == "read" and barrier.get("paths") in roles[role].get("write", [])):
            found.append("barrier %s: role %s can %s %s" % (bid, role, deny, barrier.get("paths")))
    for stage in data.get("stages", []):
        if stage.get("entity") not in entities:
            found.append("stage %s: unknown entity %s" % (stage.get("id"), stage.get("entity")))
        if stage.get("role") and stage["role"] not in roles:
            found.append("stage %s: unknown role %s" % (stage.get("id"), stage["role"]))
    for entity, rules in data.get("routes", {}).items():
        if entity not in entities:
            found.append("route %s: unknown entity" % entity)
        for rule in rules:
            found.extend(rule_problems(rule, entities, stages))
    for gate in data.get("gates", []):
        if gate.get("kind") not in GATE_KINDS:
            found.append("gate %s: unknown kind %s" % (gate.get("id"), gate.get("kind")))
        if gate.get("at") not in ("commit", "merge"):
            found.append("gate %s: at must be commit or merge" % gate.get("id"))
    for checkpoint in data.get("checkpoints", []):
        if checkpoint.get("kind") not in CHECKPOINT_KINDS:
            found.append("checkpoint %s: unknown kind %s" % (checkpoint.get("id"), checkpoint.get("kind")))
        if checkpoint.get("stage") and checkpoint["stage"] not in stages:
            found.append("checkpoint %s: unknown stage %s" % (checkpoint.get("id"), checkpoint["stage"]))
    found.extend(risk_problems(data.get("risk")))
    found.extend(policy_problems(data.get("policy_types", {}), data.get("policy", {})))
    return found


def rule_problems(rule, entities, stages):
    then, rid = rule.get("then"), rule.get("id")
    if isinstance(then, dict):
        if "each" in then and then["each"] not in entities:
            return ["rule %s: each names the unknown entity %s" % (rid, then["each"])]
        if not set(then) & {"each", "fact"}:
            return ["rule %s: then must be a stage, skip, stop, {\"fact\"}, or {\"each\"}" % rid]
    elif then not in ("skip", "stop") and then not in stages:
        return ["rule %s: then names the unknown stage %s" % (rid, then)]
    if rule.get("target") and rule["target"] not in entities:
        return ["rule %s: unknown target %s" % (rid, rule["target"])]
    return []


def risk_problems(risk):
    if not risk:
        return []
    found = []
    tiers = risk.get("tiers", [])
    if risk.get("default") not in tiers:
        found.append("risk: the default tier %s is not in tiers" % risk.get("default"))
    for rule in risk.get("rules", []):
        if rule.get("tier") not in tiers:
            found.append("risk rule %s: unknown tier %s" % (rule.get("id"), rule.get("tier")))
        for key in rule.get("match", {}):
            if key not in RISK_MATCHES:
                found.append("risk rule %s: unknown match %s" % (rule.get("id"), key))
    return found


def policy_problems(types, policy):
    found = []
    for name, spec in types.items():
        if spec.get("type") not in POLICY_TYPES:
            found.append("policy type %s: unknown type %s" % (name, spec.get("type")))
    for name, value in policy.items():
        spec = types.get(name)
        if spec is None:
            found.append("policy %s: not declared in policy_types" % name)
        elif not fits(spec, value):
            found.append("policy %s: %r does not fit the type %s" % (name, value, spec.get("type")))
    return found


def fits(spec, value):
    kind = spec.get("type")
    if kind == "enum":
        return value in spec.get("values", [])
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "delivery":
        return value in DELIVERY_MODES
    return False


# ---------------------------------------------------------------------------------------------
# Routes

def matches(want, have):
    """True when the fact value `have` meets the matcher `want`.

    A scalar matches an equal value. A list matches any of its items. {"not": x} matches what x
    does not match.
    """
    if isinstance(want, dict):
        if set(want) != {"not"}:
            raise WorkflowError("unknown matcher %r" % (want,))
        return not matches(want["not"], have)
    if isinstance(want, list):
        return have in want
    return have == want


def applies(when, facts):
    """True when each fact named in `when` meets its matcher. A fact that is missing is None."""
    return all(matches(want, facts.get(name)) for name, want in (when or {}).items())


def stage_ids(data):
    return {stage["id"] for stage in data.get("stages", [])}


def result_of(data, rule, facts, each):
    """The result of a rule that matched: None (skip), or (kind, stage, target)."""
    then = rule["then"]
    target = rule.get("target")
    if then == "skip":
        return None
    if then == "stop":
        return ("stop", None, target)
    if isinstance(then, dict) and "each" in then:
        return each(then["each"])
    if isinstance(then, dict) and "fact" in then:
        then = facts.get(then["fact"])
    if then not in stage_ids(data):
        raise WorkflowError("rule %r gives %r, which is not a stage" % (rule.get("id"), then))
    return ("stage", then, target)


def route(data, entity, facts, each=None):
    """The next step of one entity: None (nothing to do), ("stage", id, target), or
    ("stop", None, target). `target` is None for the entity itself, or the name of another entity.
    `each(entity)` runs the route of each child entity in order, for a rule {"each": entity}."""
    routes = data.get("routes", {})
    if entity not in routes:
        raise WorkflowError("no route for the entity %r" % entity)
    for rule in routes[entity]:
        if applies(rule.get("when"), facts):
            return result_of(data, rule, facts, each)
    return None


# ---------------------------------------------------------------------------------------------
# Command line

def main(argv=None):
    parser = argparse.ArgumentParser(description="The shared workflow engine of pdlc and slice.")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate", help="exit 1 and list each problem when the workflow is not valid")
    check.add_argument("workflow")
    check.add_argument("--override")
    args = parser.parse_args(argv)
    try:
        load(args.workflow, args.override)
    except WorkflowError as error:
        for problem in str(error).split("; "):
            print(problem)
        return 1
    print("valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
