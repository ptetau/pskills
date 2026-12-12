#!/usr/bin/env python3
"""Check a review.json against the diff that it describes, and print the gate state.

Usage: check_review.py REVIEW.json --diff DIFF [--floor FLOOR.json] [--evidence EVIDENCE.json]
       check_review.py --gate REVIEW.json --diff DIFF [...]     print "blocked" or "clear" only

The check makes a review correct where a script can measure it:
- each changed file is in one item or in the ledger, and no other file is named;
- each item cites lines that are in the diff;
- no tier is below the floor of risk_floor.py, and no floored file hides in the ledger;
- a behaviour item has an example, an architecture or refactoring item has two diagrams,
  and a refactoring item states its test strategy;
- a "measured" fact equals the value in the evidence file.

Exit 0: no problems. Exit 1: problems, one line each. Exit 2: usage error.
With --gate, the exit is 0 and the one line is "blocked: REASON" or "clear: REASON". A review
with problems is "blocked", because the gate fails closed.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diffs  # noqa: E402
import risk_floor  # noqa: E402

TIERS = risk_floor.TIERS
CATEGORIES = ["architecture", "behaviour", "refactoring", "convention"]
LABELS = ["measured", "read, not run", "not measured"]
EXAMPLE_LABELS = ["observed", "derived"]
RESULTS = ["pass", "fail", "not measured"]


def text(value):
    return isinstance(value, str) and value.strip() != ""


def check_item(n, item, files, floors, evidence, problems):
    where = "item %d" % n
    def bad(message):
        problems.append("%s: %s" % (where, message))
    if not isinstance(item, dict):
        return bad("is not an object")
    for key in ("title", "reason", "explanation"):
        if not text(item.get(key)):
            bad('"%s" is empty' % key)
    category, tier = item.get("category"), item.get("tier")
    if category not in CATEGORIES:
        bad('"category" must be one of %s' % ", ".join(CATEGORIES))
    if tier not in TIERS:
        return bad('"tier" must be one of %s' % ", ".join(TIERS))
    factors = item.get("factors") or []
    if not factors or not all(text(f) for f in factors):
        bad('"factors" must name each factor that sets the tier')
    paths = item.get("files") or []
    if not paths:
        bad('"files" is empty')
    for path in paths:
        entry = floors.get(path)
        if path not in files or not entry:
            continue          # the account check reports a file that is not in the diff
        if TIERS.index(tier) < TIERS.index(entry["floor"]):
            bad("tier %s is below the floor %s of %s (%s)" % (tier, entry["floor"], path, ", ".join(entry["factors"])))
        missing = [f for f in entry["factors"] if f not in factors]
        if missing:
            bad('"factors" omits %s, which the diff of %s shows' % (", ".join(missing), path))
    citations = item.get("citations") or []
    if not citations:
        bad("has no citation")
    for cite in citations:
        path, line, side = cite.get("file"), cite.get("line"), cite.get("side", "new")
        if path not in files:
            bad("cites %s, which is not in the diff" % path)
        elif path not in paths:
            bad('cites %s, which is not in the "files" of the item' % path)
        elif side not in ("old", "new") or not isinstance(line, int):
            bad("citation of %s needs a line number and the side old or new" % path)
        elif not files[path].binary and not files[path].in_hunk(line, side):
            bad("cites %s line %d (%s side), which is outside the diff" % (path, line, side))
    examples = item.get("examples") or []
    if category == "behaviour" and not examples:
        bad("a behaviour change needs an example with input, before, and after")
    for example in examples:
        if not all(text(example.get(k)) for k in ("input", "before", "after")):
            bad("an example needs input, before, and after")
        if example.get("evidence") not in EXAMPLE_LABELS:
            bad('the "evidence" of an example must be one of %s' % ", ".join(EXAMPLE_LABELS))
    if category in ("architecture", "refactoring"):
        diagram = item.get("diagram") or {}
        if not (text(diagram.get("before")) and text(diagram.get("after"))):
            bad("needs a diagram with before and after")
    if category == "refactoring":
        check_strategy(item.get("strategy"), evidence, bad)


def check_strategy(strategy, evidence, bad):
    if not isinstance(strategy, dict):
        return bad('a non-pure refactoring needs a "strategy"')
    if not text(strategy.get("approach")):
        bad('strategy "approach" must say how the change keeps the old behaviour')
    if not isinstance(strategy.get("tests"), list):
        bad('strategy "tests" must list the tests that pin the old behaviour (an empty list if none)')
    label = strategy.get("evidence")
    if label not in LABELS:
        return bad('strategy "evidence" must be one of %s' % ", ".join(LABELS))
    for key in ("base", "head"):
        if strategy.get(key) not in RESULTS:
            bad('strategy "%s" must be one of %s' % (key, ", ".join(RESULTS)))
    if not text(strategy.get("coverage")):
        bad('strategy "coverage" must be a percentage or "not measured"')
    if label != "measured":
        measured = [k for k in ("base", "head", "coverage") if strategy.get(k) != "not measured"]
        if label == "not measured" and measured:
            bad('strategy is "not measured" but gives a value for %s' % ", ".join(measured))
        return
    if evidence is None:
        return bad('strategy says "measured", but no evidence file gives the values')
    for key in ("base", "head", "coverage"):
        if strategy.get(key) != evidence.get(key):
            bad('strategy "%s" is %r, but the evidence file says %r' % (key, strategy.get(key), evidence.get(key)))


def check(review, files, floors=None, evidence=None):
    """Return the list of problems. `files` is diffs.parse(...). `floors` is the "files" of a floor."""
    problems = []
    if floors is None:
        floors = risk_floor.floor(files)["files"]
    if not isinstance(review, dict):
        return ["the review is not a JSON object"]
    if not text(review.get("summary")):
        problems.append('"summary" is empty')
    items, ledger = review.get("items"), review.get("ledger")
    if not isinstance(items, list) or not isinstance(ledger, list):
        return problems + ['"items" and "ledger" must be lists']
    for n, item in enumerate(items, 1):
        check_item(n, item, files, floors, evidence, problems)
    order = [TIERS.index(i["tier"]) for i in items if isinstance(i, dict) and i.get("tier") in TIERS]
    if order != sorted(order, reverse=True):
        problems.append("the items are not in order from the high tier to the low tier")
    seen = {}
    for n, item in enumerate(items, 1):
        for path in (item.get("files") or []) if isinstance(item, dict) else []:
            seen.setdefault(path, "item %d" % n)
    for n, row in enumerate(ledger, 1):
        where = "ledger row %d" % n
        if not isinstance(row, dict) or not text(row.get("group")) or not text(row.get("why")):
            problems.append('%s: needs a "group" and a "why"' % where)
            continue
        for path in row.get("files") or []:
            entry = floors.get(path)
            if entry and entry["floor"] != "low":
                problems.append("%s: %s has the floor %s (%s), so an item must explain it"
                                % (where, path, entry["floor"], ", ".join(entry["factors"])))
            seen.setdefault(path, where)
    for path in files:
        if path not in seen:
            problems.append("the changed file %s is in no item and in no ledger row" % path)
    for path, where in seen.items():
        if path not in files:
            problems.append("%s: %s is not in the diff" % (where, path))
    return problems


def gate(review, problems):
    """("blocked" | "clear", reason). A review with problems blocks: the gate fails closed."""
    if problems:
        return "blocked", "the review did not pass its check"
    high = [i["title"] for i in review["items"] if i["tier"] == "high"]
    if high:
        return "blocked", "%d high-risk change%s: a person must merge" % (len(high), "" if len(high) == 1 else "s")
    return "clear", "no high-risk change"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("review")
    parser.add_argument("--diff", required=True)
    parser.add_argument("--floor")
    parser.add_argument("--evidence")
    parser.add_argument("--gate", action="store_true")
    args = parser.parse_args(argv)
    try:
        files = diffs.read(args.diff)
        floors = json.loads(Path(args.floor).read_text(encoding="utf-8"))["files"] if args.floor else None
        evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8")) if args.evidence else None
    except (OSError, ValueError, KeyError) as error:
        if args.gate:
            print("blocked: cannot read an input of the check")
            return 0
        print("cannot read an input: %s" % error, file=sys.stderr)
        return 2
    try:
        review = json.loads(Path(args.review).read_text(encoding="utf-8"))
        problems = check(review, files, floors, evidence)
    except (OSError, ValueError) as error:
        review, problems = None, ["cannot read the review: %s" % error]
    if args.gate:
        print("%s: %s" % gate(review, problems))
        return 0
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
