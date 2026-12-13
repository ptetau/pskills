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
  python3 workflow.py render WORKFLOW_JSON --out WORKFLOW_MD [--override OVERRIDE_JSON] [--check]
  python3 workflow.py explain WORKFLOW_JSON [STAGE] [--facts FACTS_JSON] [--override OVERRIDE_JSON] [--json]
"""
import argparse
import copy
import fnmatch
import json
import os
import re
import subprocess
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
    "tests-blind": "The reviewer of the tests saw the checks and the specs, and no app code.",
    "stack-ready": "Each other change of the stack is ready to merge too.",
    "trailers-present": "Each commit carries the required trailers.",
    "human-approval": "A person approved the merge.",
    "tests-pass": "Each acceptance test of the slice passes.",
    "no-regression": "No test of a done slice fails.",
    "security-scan": "The security scan command exits 0.",
    "no-open-major": "No review file has an open major finding.",
    "round-limit": "The rounds that ran are within the limit of the policy.",
    "mutation-score": "The mutation tool kills at least min_score percent of the mutants.",
    "quality-not-worse": "The quality command finds no new or worse function over a limit.",
}
# The output forms that the mutation-score gate reads. The command comes from the config field
# that the gate names in "config".
MUTATION_FORMATS = {
    "mutmut": "One line for each mutant, \"<name>: <status>\", as `mutmut results --all true` prints.",
    "stryker-json": "The JSON report of Stryker, in the mutation testing report schema.",
}
# Files that declare dependencies: the fact "dependency_files" of a risk rule.
DEPENDENCY_FILES = re.compile(
    r"(^|/)(requirements[^/]*\.txt|pyproject\.toml|setup\.py|setup\.cfg|Pipfile(\.lock)?|"
    r"package(-lock)?\.json|yarn\.lock|pnpm-lock\.yaml|go\.(mod|sum)|Cargo\.(toml|lock)|"
    r"Gemfile(\.lock)?|pom\.xml|build\.gradle(\.kts)?|composer\.(json|lock)|[^/]*\.csproj)$")
MUTMUT_CAUGHT = {"killed", "timeout"}
MUTMUT_MISSED = {"survived", "no tests"}
STRYKER_CAUGHT = {"Killed", "Timeout"}
STRYKER_MISSED = {"Survived", "NoCoverage"}
CHECKPOINT_KINDS = {
    "ratify": "A person confirms the spec before any build.",
    "answer": "A person answers an open question, then the stage runs again.",
    "approve-merge": "A person approves the merge.",
}
DELIVERY_MODES = {
    "stacked-branches": "A branch for each change, stacked on the branch below, with a pull request each.",
    "commit-on-branch": "One commit for each unit of work, on the current branch.",
    "pr-per-slice": "A branch for each unit of work, made from the current branch, for one pull request each.",
    "native-stack": "Stacked branches whose pull requests make one GitHub stack, which lands through the merge queue.",
}
RISK_MATCHES = {
    "paths": "A changed file matches one of these globs.",
    "only_paths": "Each changed file matches one of these globs, and the change has a file.",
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
    Anything else replaces, so an empty list clears a list of items."""
    if isinstance(base, dict) and isinstance(layer, dict):
        out = dict(base)
        for key, value in layer.items():
            out[key] = merge(base[key], value) if key in base else copy.deepcopy(value)
        return out
    if is_id_list(base) and is_id_list(layer) and layer:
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
    protected = protected_parts(data)
    layer = read_json(override) if override and Path(override).exists() else {}
    for name in layer.get("presets", []):
        if name not in data.get("presets", {}):
            raise WorkflowError("%s: unknown preset %r" % (override, name))
        data = merge(data, data["presets"][name])
    own = {k: v for k, v in layer.items() if k != "presets"}
    data = merge(policy_layers(data, merge(data, own).get("policy", {})), own)
    if layer:
        data["applied_presets"] = list(layer.get("presets", []))
    found = problems(data) + weakened(protected, data)
    for barrier in barriers:
        now = next((b for b in data.get("barriers", []) if b.get("id") == barrier["id"]), None)
        if now != barrier:
            found.append("barrier %s: an override cannot remove or change a barrier" % barrier["id"])
    if found:
        raise WorkflowError("; ".join(found))
    return data


def policy_layers(data, policy):
    """Merge the layer of each policy value that has one. A policy type can name a layer for each
    of its values in "layers". The layers go before the override, so the override still wins."""
    for name, spec in sorted(data.get("policy_types", {}).items()):
        part = spec.get("layers", {}).get(policy.get(name)) if isinstance(spec.get("layers"), dict) else None
        if isinstance(part, dict):
            data = merge(data, part)
    return data


def protected_parts(data):
    """The parts of the default that no later layer can widen: each role that a barrier names, and
    each path set that a barrier or such a role names. Without this, an override could weaken a
    barrier by a side door: a new agent for the role, a wider read list, or a new glob for a set."""
    roles = {}
    for barrier in data.get("barriers", []):
        role = data.get("roles", {}).get(barrier.get("role"))
        if role is not None:
            roles[barrier["role"]] = copy.deepcopy(role)
    names = {b.get("paths") for b in data.get("barriers", [])}
    for role in roles.values():
        for access in ACCESS:
            names.update(role.get(access, []))
    paths = {n: copy.deepcopy(data.get("paths", {}).get(n)) for n in names if n in data.get("paths", {})}
    return {"roles": roles, "paths": paths}


def weakened(protected, data):
    """The problems of a merged workflow that widens a protected part. Narrowing is permitted."""
    found = []
    for name, old in protected["roles"].items():
        new = data.get("roles", {}).get(name)
        if new is None:
            found.append("role %s: an override cannot remove a role that a barrier names" % name)
            continue
        if new.get("agent") != old.get("agent"):
            found.append("role %s: an override cannot change the agent of a role that a barrier names" % name)
        for access in ACCESS:
            extra = set(new.get(access, [])) - set(old.get(access, []))
            if extra:
                found.append("role %s: an override cannot widen %s to %s" % (name, access, ", ".join(sorted(extra))))
    for name, old in protected["paths"].items():
        if data.get("paths", {}).get(name) != old:
            found.append("path set %s: an override cannot change a path set that a barrier relies on" % name)
    return found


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
        if barrier.get("paths") not in paths:
            found.append("barrier %s: unknown path set %s" % (bid, barrier.get("paths")))
        if role not in roles:
            found.append("barrier %s: unknown role %s" % (bid, role))
        elif deny not in ACCESS:
            found.append("barrier %s: deny must be read or write" % bid)
        elif barrier.get("paths") in roles[role].get(deny, []) or \
                (deny == "read" and barrier.get("paths") in roles[role].get("write", [])):
            found.append("barrier %s: role %s can %s %s" % (bid, role, deny, barrier.get("paths")))
    for stage in data.get("stages", []):
        if stage.get("next") is not None and stage["next"] not in stages | {"user"}:
            found.append("stage %s: next names the unknown stage %s" % (stage.get("id"), stage["next"]))
        for back in stage.get("sends_back", []):
            if back not in stages:
                found.append("stage %s: sends_back names the unknown stage %s" % (stage.get("id"), back))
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
        if gate.get("kind") == "mutation-score":
            found.extend(mutation_gate_problems(gate))
        if gate.get("kind") == "trailers-present":
            found.extend(trailer_gate_problems(gate))
    for checkpoint in data.get("checkpoints", []):
        if checkpoint.get("kind") not in CHECKPOINT_KINDS:
            found.append("checkpoint %s: unknown kind %s" % (checkpoint.get("id"), checkpoint.get("kind")))
        if checkpoint.get("stage") and checkpoint["stage"] not in stages:
            found.append("checkpoint %s: unknown stage %s" % (checkpoint.get("id"), checkpoint["stage"]))
    found.extend(risk_problems(data.get("risk")))
    found.extend(policy_problems(data.get("policy_types", {}), data.get("policy", {})))
    found.extend(outcome_problems(data.get("outcomes", {})))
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


def mutation_gate_problems(gate):
    found = []
    if not isinstance(gate.get("config"), str) or not gate.get("config"):
        found.append("gate %s: config must name the config field that holds the mutation command" % gate.get("id"))
    if gate.get("format") not in MUTATION_FORMATS:
        found.append("gate %s: format must be one of %s" % (gate.get("id"), ", ".join(MUTATION_FORMATS)))
    score = gate.get("min_score")
    if not isinstance(score, int) or isinstance(score, bool) or not 0 <= score <= 100:
        found.append("gate %s: min_score must be a whole number from 0 to 100" % gate.get("id"))
    return found


def mutation_result(text, form):
    """(score, survivors, total) from the output of a mutation tool. The score is the percent of
    the counted mutants that the tests caught, rounded down. A survivor is a mutant that no test
    caught. Raises WorkflowError when the output holds no counted mutant."""
    caught, survivors = 0, []
    if form == "mutmut":
        for name, status in re.findall(r"^\s*(\S+):\s*([a-z][a-z ]*?)\s*$", text, re.M):
            if status in MUTMUT_CAUGHT:
                caught += 1
            elif status in MUTMUT_MISSED:
                survivors.append("%s (%s)" % (name, status))
    elif form == "stryker-json":
        try:
            report = json.loads(text)
        except ValueError as e:
            raise WorkflowError("the mutation report is not JSON: %s" % e)
        for path, entry in sorted(report.get("files", {}).items()):
            for mutant in entry.get("mutants", []):
                status = mutant.get("status")
                if status in STRYKER_CAUGHT:
                    caught += 1
                elif status in STRYKER_MISSED:
                    line = mutant.get("location", {}).get("start", {}).get("line", "?")
                    survivors.append("%s:%s %s (%s)" % (path, line, mutant.get("mutatorName", "mutant"),
                                                        "survived" if status == "Survived" else "no coverage"))
    else:
        raise WorkflowError("unknown mutation format %r" % form)
    total = caught + len(survivors)
    if not total:
        raise WorkflowError("the mutation output holds no mutant in the %s format" % form)
    return caught * 100 // total, survivors, total


def trailer_gate_problems(gate):
    """A trailers-present gate names each trailer and its shape: {"Assisted-by": "<agent>:<model>"}."""
    trailers = gate.get("trailers")
    if not isinstance(trailers, dict) or not trailers or not all(isinstance(v, str) for v in trailers.values()):
        return ["gate %s: trailers must map each trailer name to its shape" % gate.get("id")]
    return []


def trailer_shape(shape):
    """The regex of a trailer shape. A placeholder such as <agent> matches text with no space or
    colon. Other text matches as it is."""
    parts = re.split(r"(<[^>]+>)", shape)
    return re.compile("^%s$" % "".join(r"[^\s:]+" if p.startswith("<") else re.escape(p) for p in parts if p))


def missing_trailers(gate, trailers):
    """The "Name: shape" of each trailer of the gate that the commit lacks or writes in another shape.
    `trailers` maps each name to its values."""
    out = []
    for name, shape in gate.get("trailers", {}).items():
        if not any(trailer_shape(shape).match(v) for v in trailers.get(name, [])):
            out.append("%s: %s" % (name, shape))
    return out


# ---------------------------------------------------------------------------------------------
# Outcomes: what happened to the work after it was done

REVERTS = re.compile(r"This reverts commit ([0-9a-f]{4,40})")
FIX = re.compile(r"^fix\b", re.I)


def read_commits(root, ref="HEAD"):
    """The commits of `ref`, oldest first: [{sha, subject, body, trailers: {name: [values]}}]."""
    out = subprocess.run(["git", "log", "--reverse", "--format=%H%x1f%s%x1f%b%x1f%(trailers:only,unfold)%x1e", ref],
                         cwd=root, capture_output=True, text=True)
    commits = []
    for record in out.stdout.split("\x1e"):
        parts = record.strip("\n").split("\x1f")
        if len(parts) < 4:
            continue
        trailers = {}
        for name, value in re.findall(r"^([\w-]+):\s*(.*?)\s*$", parts[3], re.M):
            trailers.setdefault(name, []).append(value)
        commits.append({"sha": parts[0], "subject": parts[1], "body": parts[2], "trailers": trailers})
    return commits


def scoped(trailers, name, within):
    """The values of the trailer `name`. With `within`, each value is "<within value>/<value>", for
    example 001-wordfreq/S1, so that two specs with a slice S1 stay apart."""
    values = trailers.get(name, [])
    scope = trailers.get(within, []) if within else []
    return ["%s/%s" % (scope[0], v) for v in values] if scope else values


def outcomes(commits, unit, link, within=None):
    """{unit value: {commits, reverts, fixes}} from commits, oldest first. A commit of a unit has the
    trailer `unit` (for example Change: CH-0002) and a subject that does not start with "Fix". A
    revert counts for the unit of the commit that it reverts. A fix commit (its subject starts with
    "Fix") counts once for each unit with an earlier commit that has the same `link` trailer. With
    `within`, the trailer of that name scopes each unit and link value (see scoped)."""
    found, by_sha, links = {}, {}, {}
    for commit in commits:
        trailers = commit.get("trailers", {})
        if FIX.match(commit["subject"]):
            values = set(scoped(trailers, link, within))
            for name, seen in links.items():
                if values & seen:
                    found[name]["fixes"] += 1
            continue
        reverted = REVERTS.search(commit.get("body", ""))
        if reverted:
            for sha, names in by_sha.items():
                if sha.startswith(reverted.group(1)) or reverted.group(1).startswith(sha):
                    for name in names:
                        found[name]["reverts"] += 1
            continue
        names = scoped(trailers, unit, within)
        by_sha[commit["sha"]] = names
        for name in names:
            found.setdefault(name, {"commits": 0, "reverts": 0, "fixes": 0})["commits"] += 1
            links.setdefault(name, set()).update(scoped(trailers, link, within))
    return found


def outcome_counts(data, commits):
    """{name: outcomes} for each entry of the workflow's "outcomes": its unit trailer and its link
    trailer."""
    return {name: outcomes(commits, spec["unit"], spec["link"], spec.get("within"))
            for name, spec in data.get("outcomes", {}).items()}


def outcome_problems(groups):
    """The problems of the "outcomes" key: each entry names a unit trailer and a link trailer."""
    return ["outcomes %s: give \"unit\" and \"link\", each a trailer name" % name
            for name, spec in groups.items()
            if not isinstance(spec, dict) or not all(isinstance(spec.get(k), str) and spec[k] for k in ("unit", "link"))
            or not isinstance(spec.get("within", ""), str)]


def policy_problems(types, policy):
    found = []
    for name, spec in types.items():
        if spec.get("type") not in POLICY_TYPES:
            found.append("policy type %s: unknown type %s" % (name, spec.get("type")))
        layers = spec.get("layers", {})
        if not isinstance(layers, dict):
            found.append("policy type %s: layers must be an object" % name)
            continue
        for value in layers:
            if spec.get("type") != "enum" or value not in spec.get("values", []):
                found.append("policy type %s: a layer needs a value of an enum, not %r" % (name, value))
        if spec.get("type") == "delivery":
            found.extend("policy type %s: %r is not a delivery mode" % (name, mode)
                         for mode in spec.get("values", []) if mode not in DELIVERY_MODES)
    for name, value in policy.items():
        spec = types.get(name)
        if spec is None:
            found.append("policy %s: not declared in policy_types" % name)
        elif (spec.get("type") == "enum" or "values" in spec) and not fits(spec, value):
            found.append("policy %s: %r is not a permitted value. This workflow supports only %s"
                         % (name, value, ", ".join(spec.get("values", []))))
        elif not fits(spec, value):
            found.append("policy %s: %r does not fit the type %s" % (name, value, spec.get("type")))
        needs = spec.get("needs", {}).get(value, {}) if spec and isinstance(value, str) else {}
        for other, want in sorted(needs.items()):
            if policy.get(other) != want:
                found.append("policy %s: %r needs the policy %s to be %r, not %r"
                             % (name, value, other, want, policy.get(other)))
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
        return value in DELIVERY_MODES and value in spec.get("values", [value])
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
    """True when each fact named in `when` meets its matcher. A fact that is missing is None.

    Two keys are conditions, not facts: "any" holds a list of conditions, and holds when one of them
    holds. "unless" holds one condition, and holds when that condition does not hold."""
    for name, want in (when or {}).items():
        if name == "any":
            if not any(applies(part, facts) for part in want):
                return False
        elif name == "unless":
            if applies(want, facts):
                return False
        elif not matches(want, facts.get(name)):
            return False
    return True


def stage_ids(data):
    return {stage["id"] for stage in data.get("stages", [])}


def permitted_next(data):
    """For each stage, the stages that its handoff can name: its "next", then each stage of its
    "sends_back", then "user" (a stop). A stage with no "next" can name the stage after it."""
    out = {}
    stages = data.get("stages", [])
    for i, stage in enumerate(stages):
        default = stage.get("next") or (stages[i + 1]["id"] if i + 1 < len(stages) else "user")
        names = []
        for name in [default] + stage.get("sends_back", []) + ["user"]:
            if name not in names:
                names.append(name)
        out[stage["id"]] = names
    return out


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
# Effective policy

def risk_tier(data, facts):
    """(tier, rule id) of the facts. The first risk rule whose match holds gives the tier, else the
    default. A reviewer can raise the tier (the fact "reviewer_risk") when the workflow permits it, and
    nothing lowers a tier."""
    risk = data.get("risk")
    if not risk:
        return None, None
    tier, rule_id = risk["default"], "default"
    for rule in risk.get("rules", []):
        if risk_match(rule.get("match", {}), facts):
            tier, rule_id = rule["tier"], rule["id"]
            break
    raised = facts.get("reviewer_risk")
    tiers = risk["tiers"]
    if risk.get("reviewer_can_raise") and raised in tiers and tiers.index(raised) > tiers.index(tier):
        tier, rule_id = raised, "reviewer"
    return tier, rule_id


def risk_match(match, facts):
    files = facts.get("changed_files") or []
    for key, want in match.items():
        if key == "paths" and not any(fnmatch.fnmatch(f, glob) for f in files for glob in want):
            return False
        if key == "only_paths" and not (files and all(any(fnmatch.fnmatch(f, glob) for glob in want)
                                                      for f in files)):
            return False
        if key == "dependency_files" and bool(facts.get("dependency_files")) != bool(want):
            return False
        if key == "diff_lines_over" and not (facts.get("diff_lines") or 0) > want:
            return False
        if key == "tags" and not set(facts.get("tags") or []) & set(want):
            return False
    return True


def effective(data, entity=None, facts=None, stage=None):
    """The effective policy for one stage, as a dictionary. With `entity` and `facts`, the route
    chooses the stage. With `stage`, that stage. Gates, reviews, and checkpoints whose `when` does not
    match the facts are left out. The fact "risk" holds the risk tier for those `when` rules."""
    facts = dict(facts or {})
    tier, tier_rule = risk_tier(data, facts)
    facts["risk"] = tier
    out = {"stage": stage, "rule": None, "target": None}
    if entity and stage is None:
        for rule in data.get("routes", {}).get(entity, []):
            if applies(rule.get("when"), facts):
                result = result_of(data, rule, facts, lambda child: ("each", child, None))
                out["rule"] = rule.get("id")
                if result:
                    out["stage"] = result[1] if result[0] == "stage" else result[0]
                    out["target"] = result[2]
                break
    found = next((s for s in data.get("stages", []) if s["id"] == out["stage"]), {})
    role = data.get("roles", {}).get(found.get("role"), {})
    out.update({
        "next_stage": permitted_next(data).get(out["stage"], [None])[0],
        "sends_back": found.get("sends_back", []),
        "skill": found.get("skill"),
        "role": found.get("role"),
        "read": role.get("read", []),
        "write": role.get("write", []),
        "barriers": [b["id"] for b in data.get("barriers", []) if b.get("role") == found.get("role")],
        "gates": [g["id"] for g in data.get("gates", []) if applies(g.get("when"), facts)],
        "reviews": [r["id"] for r in data.get("reviews", []) if applies(r.get("when"), facts)],
        "checkpoints": [c["id"] for c in data.get("checkpoints", [])
                        if applies(c.get("when"), facts) and c.get("stage") in (None, out["stage"])],
        "risk": {"tier": tier, "rule": tier_rule} if tier else None,
        "policy": data.get("policy", {}),
        "presets": data.get("applied_presets", []),
    })
    return out


def explain_text(found):
    lines = ["stage: %s%s" % (found["stage"] or "none", " (rule %s)" % found["rule"] if found["rule"] else "")]
    if found.get("target"):
        lines.append("acts on: the %s" % found["target"])
    lines.append("skill: %s · role: %s" % (found["skill"] or "none", found["role"] or "none"))
    lines.append("can read: %s · can write: %s" % (", ".join(found["read"]) or "nothing",
                                                    ", ".join(found["write"]) or "nothing"))
    for key in ("barriers", "gates", "reviews", "checkpoints"):
        lines.append("%s: %s" % (key, ", ".join(found[key]) or "none"))
    if found["risk"]:
        lines.append("risk: %s (rule %s)" % (found["risk"]["tier"], found["risk"]["rule"]))
    lines.append("policy: %s" % ", ".join("%s=%s" % kv for kv in sorted(found["policy"].items())))
    lines.append("presets: %s" % (", ".join(found["presets"]) or "none"))
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------
# The view: WORKFLOW.md

def cell(value):
    if value is None or value == "" or value == []:
        return "-"
    if isinstance(value, (dict, list)):
        value = json.dumps(value, sort_keys=True)
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headings, rows):
    out = ["| " + " | ".join(headings) + " |", "|" + "---|" * len(headings)]
    out += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return out if rows else ["None."]


def node(name):
    return "n_" + "".join(c if c.isalnum() else "_" for c in name)


def diagram(data):
    stages = data.get("stages", [])
    lines = ["```mermaid", "flowchart LR"]
    for stage in stages:
        lines.append('  %s["%s<br/>%s"]' % (node(stage["id"]), stage["id"], stage.get("role") or stage.get("skill") or ""))
    for i, stage in enumerate(stages):
        following = stage.get("next")
        if following is None and i + 1 < len(stages):
            following = stages[i + 1]["id"]
        if following and following != "user":
            lines.append("  %s --> %s" % (node(stage["id"]), node(following)))
        for back in stage.get("sends_back", []):
            lines.append("  %s -. send back .-> %s" % (node(stage["id"]), node(back)))
    for checkpoint in data.get("checkpoints", []):
        lines.append('  %s{{"person: %s"}}' % (node("cp_" + checkpoint["id"]), checkpoint["kind"]))
        at = checkpoint.get("stage") or (stages[-1]["id"] if stages else None)
        if at:
            lines.append("  %s -.-> %s" % (node(at), node("cp_" + checkpoint["id"])))
    gates = [g for g in data.get("gates", []) if g.get("at") == "merge"]
    if gates and stages:
        lines.append('  n__merge(("merge: %d gates"))' % len(gates))
        lines.append("  %s --> n__merge" % node(stages[-1]["id"]))
    lines.append("```")
    return lines


def render(data, source):
    out = ["# Workflow: %s" % data.get("harness", "unknown"), "",
           "<!-- Generated by workflow.py render from %s. Do not edit: edit the JSON, then render. -->" % source, ""]
    if data.get("note"):
        out += [data["note"], ""]
    out += ["## Stages", ""] + diagram(data) + [""]
    out += table(["Stage", "Entity", "Skill", "Role", "Note"],
                 [(s["id"], s.get("entity"), s.get("skill"), s.get("role"), s.get("note")) for s in data.get("stages", [])])
    for entity, rules in data.get("routes", {}).items():
        out += ["", "### The route of each %s" % entity, "",
                "The first rule whose facts match gives the next step.", ""]
        out += table(["Rule", "When", "Then", "Note"],
                     [(r.get("id"), r.get("when") or "always", r.get("then"), r.get("note")) for r in rules])
    out += ["", "## Roles and barriers", ""]
    out += table(["Role", "Agent", "Reads", "Writes", "Note"],
                 [(name, r.get("agent"), r.get("read"), r.get("write"), r.get("note"))
                  for name, r in data.get("roles", {}).items()])
    out += [""] + table(["Barrier", "Role", "Denies", "Paths", "Note"],
                        [(b["id"], b.get("role"), b.get("deny"), b.get("paths"), b.get("note"))
                         for b in data.get("barriers", [])])
    out += [""] + table(["Path set", "From", "Note"],
                        [(name, p.get("config") and "config: " + p["config"] or p.get("globs"), p.get("note"))
                         for name, p in data.get("paths", {}).items()])
    out += ["", "## Gates", ""]
    out += table(["Gate", "Kind", "At", "When", "Note"],
                 [(g["id"], g.get("kind"), g.get("at"), g.get("when") or "always", g.get("note") or GATE_KINDS.get(g.get("kind")))
                  for g in data.get("gates", [])])
    out += ["", "## Reviews", ""]
    out += table(["Remit", "When", "Raises risk", "Note"],
                 [(r["id"], r.get("when") or "always", r.get("raises_risk", False), r.get("note"))
                  for r in data.get("reviews", [])])
    out += ["", "## Checkpoints", ""]
    out += table(["Checkpoint", "Kind", "Stage", "When", "Note"],
                 [(c["id"], c.get("kind"), c.get("stage") or "any", c.get("when") or "always",
                   c.get("note") or CHECKPOINT_KINDS.get(c.get("kind"))) for c in data.get("checkpoints", [])])
    out += ["", "## Risk", ""]
    risk = data.get("risk")
    if risk:
        out += ["Tiers: %s. Default: %s. A reviewer can raise the tier: %s." % (
            ", ".join(risk["tiers"]), risk["default"], "yes" if risk.get("reviewer_can_raise") else "no"), ""]
        out += table(["Rule", "Tier", "Match", "Note"],
                     [(r["id"], r.get("tier"), r.get("match"), r.get("note")) for r in risk.get("rules", [])])
    else:
        out += ["None."]
    out += ["", "## Policy", ""]
    types = data.get("policy_types", {})
    out += table(["Key", "Value", "Type", "Note"],
                 [(k, v, types.get(k, {}).get("values") or types.get(k, {}).get("type"), types.get(k, {}).get("note"))
                  for k, v in data.get("policy", {}).items()])
    layers = [(k, value, layer) for k, spec in sorted(types.items()) if isinstance(spec.get("layers"), dict)
              for value, layer in spec["layers"].items()]
    if layers:
        out += ["", "### Policy layers", "",
                "A policy value with a layer changes the workflow when a project chooses that value.", ""]
        out += table(["Key", "Value", "Changes"], layers)
    out += ["", "## Presets", "",
            "A project applies a preset with `\"presets\": [\"<name>\"]` in its override file.", ""]
    out += table(["Preset", "Note", "Changes"],
                 [(name, p.get("note"), {k: v for k, v in p.items() if k != "note"})
                  for name, p in data.get("presets", {}).items()])
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------
# Command line

def main(argv=None):
    parser = argparse.ArgumentParser(description="The shared workflow engine of pdlc and slice.")
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("validate", help="exit 1 and list each problem when the workflow is not valid")
    check.add_argument("workflow")
    check.add_argument("--override")
    view = sub.add_parser("render", help="write the WORKFLOW.md view of the workflow")
    view.add_argument("workflow")
    view.add_argument("--out", required=True)
    view.add_argument("--override")
    view.add_argument("--check", action="store_true", help="write nothing; exit 1 when the view is out of date")
    tell = sub.add_parser("explain", help="print the effective policy for one stage, or for the facts")
    tell.add_argument("workflow")
    tell.add_argument("stage", nargs="?")
    tell.add_argument("--facts", help='a JSON file: {"entity": name, "facts": {...}}')
    tell.add_argument("--override")
    tell.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        data = load(args.workflow, args.override)
    except WorkflowError as error:
        for problem in str(error).split("; "):
            print(problem)
        return 1
    if args.command == "validate":
        print("valid")
        return 0
    if args.command == "render":
        out = Path(args.out)
        source = Path(os.path.relpath(Path(args.workflow).resolve(), out.resolve().parent)).as_posix()
        text = render(data, source)
        if args.check:
            if not out.exists() or out.read_text(encoding="utf-8") != text:
                again = " --override %s" % args.override if args.override else ""
                print("%s is out of date: run workflow.py render %s --out %s%s" % (out, args.workflow, out, again))
                return 1
            print("%s is current" % out)
            return 0
        out.write_text(text, encoding="utf-8")
        print("wrote %s" % out)
        return 0
    given = read_json(args.facts) if args.facts else {}
    found = effective(data, given.get("entity"), given.get("facts"), args.stage)
    print(json.dumps(found, indent=2, sort_keys=True) if args.json else explain_text(found))
    return 0


if __name__ == "__main__":
    sys.exit(main())
