#!/usr/bin/env python3
"""The shared workflow engine of pdlc and slice.

A harness collects facts (statuses, handoffs, locks) and asks this engine for its next step. The
workflow file (JSON) holds the decisions: the stages, and for each entity an ordered route of rules.
The first rule whose `when` matches the facts gives the result.

This is the master file. `scripts/sync_shared.py` copies it to each harness. Edit only this file.
Python 3.9 or later, standard library only.
"""
import json
from pathlib import Path

SCHEMA = "pskills-workflow/1"


class WorkflowError(Exception):
    """The workflow file is not valid, or a rule gives a result that the workflow does not define."""


def load(path):
    """The workflow at `path`, as a dictionary."""
    workflow = json.loads(Path(path).read_text(encoding="utf-8"))
    if workflow.get("schema") != SCHEMA:
        raise WorkflowError("%s: schema must be %r" % (path, SCHEMA))
    return workflow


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


def stage_ids(workflow):
    return {stage["id"] for stage in workflow.get("stages", [])}


def result_of(workflow, rule, facts, each):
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
    if then not in stage_ids(workflow):
        raise WorkflowError("rule %r gives %r, which is not a stage" % (rule.get("id"), then))
    return ("stage", then, target)


def route(workflow, entity, facts, each=None):
    """The next step of one entity: None (nothing to do), ("stage", id, target), or
    ("stop", None, target). `target` is None for the entity itself, or the name of another entity.
    `each(entity)` runs the route of each child entity in order, for a rule {"each": entity}."""
    routes = workflow.get("routes", {})
    if entity not in routes:
        raise WorkflowError("no route for the entity %r" % entity)
    for rule in routes[entity]:
        if applies(rule.get("when"), facts):
            return result_of(workflow, rule, facts, each)
    return None
