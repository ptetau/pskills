#!/usr/bin/env python3
"""Give each file of a diff the lowest risk tier that a review can give it.

Usage: risk_floor.py DIFF [--rules RULES.json] [--out FLOOR.json]

The script reads only the diff: paths and changed lines. A review can raise a tier above the
floor, and cannot lower it. Thus text in a pull request cannot talk the gate into a low tier.

RULES.json (optional, read it from the base commit) adds path patterns of the repository:
  {"high": ["billing/**"], "medium": ["docs/api/**"]}

Output: {"floor": TIER, "files": {PATH: {"floor": TIER, "factors": [NAME, ...]}}}
Exit 0: done. Exit 2: usage error.
"""

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diffs  # noqa: E402

TIERS = ["low", "medium", "high"]
LARGE = 400   # changed lines in one file

# name: (tier, what it means). references/rubric.md gives the same list to the reviewer.
FACTORS = {
    "schema-or-migration": ("high", "changes stored data or a wire format"),
    "auth-or-secrets": ("high", "changes who can do what, or how a secret is kept"),
    "ci-or-build": ("high", "changes the checks or the gate that guard a merge"),
    "test-weakened": ("high", "deletes, skips, or shrinks a test"),
    "repo-rule": ("high", "matches a high pattern of the repository rules"),
    "public-interface": ("medium", "removes or changes an exported name"),
    "concurrency": ("medium", "changes code that runs in parallel"),
    "dependency": ("medium", "changes which outside code the build pulls in"),
    "security-words": ("medium", "changed lines name auth, tokens, or crypto"),
    "large-change": ("medium", "more than %d changed lines in one file" % LARGE),
    "repo-rule-medium": ("medium", "matches a medium pattern of the repository rules"),
}

PATHS = {
    "schema-or-migration": r"(^|/)(migrations?|schema|schemas)(/|\.)|\.(sql|proto|avsc|graphql)$|(^|/)openapi[^/]*\.(ya?ml|json)$",
    "auth-or-secrets": r"(^|/|_|-)(auth|authn|authz|oauth|login|session|password|secrets?|crypto|permissions?|rbac|acl)(/|_|-|\.|s?$)",
    "ci-or-build": r"^\.github/|(^|/)(\.gitlab-ci\.yml|Jenkinsfile|CODEOWNERS|\.risk-review\.json)$",
    "dependency": r"(^|/)(package\.json|package-lock\.json|yarn\.lock|pnpm-lock\.yaml|requirements[^/]*\.txt|pyproject\.toml|poetry\.lock|go\.(mod|sum)|Cargo\.(toml|lock)|Gemfile(\.lock)?|[^/]+\.csproj|pom\.xml|build\.gradle(\.kts)?|Dockerfile[^/]*)$",
}
TEST_PATH = re.compile(r"(^|/)(tests?|specs?|__tests__)/|(^|/)test_[^/]+$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$|Tests?\.(cs|java|kt)$")
PROSE_PATH = re.compile(r"\.(md|mdx|txt|rst|adoc)$", re.I)
SKIP_MARK = re.compile(r"@(pytest\.mark\.)?(skip|xfail|Ignore|Disabled)\b|\b(it|test|describe)\.skip\(|\bxit\(|\bt\.Skip\(|#\[ignore\]")
ASSERT = re.compile(r"\bassert\w*\b|\bexpect\(|\bshould\b|\bEXPECT_|\bASSERT_|\brequire\.")
EXPORTED = re.compile(r"^\s*(export\s+(default\s+)?(async\s+)?(function|class|const|interface|type|enum)\b|pub(\([a-z]+\))?\s+(async\s+)?(fn|struct|enum|trait|const|mod)\b|public\s+[\w<>\[\], ]+\s+\w+\s*\(|def\s+[a-z]\w*\s*\(|func\s+(\(\w+\s+\*?\w+\)\s+)?[A-Z]\w*\s*\()")
CONCURRENT = re.compile(r"\b(thread\w*|mutex|lock\(|unlock\(|synchronized|atomic|goroutine|await|async|Promise\.all|semaphore|asyncio|multiprocessing|tokio::spawn|go func)\b", re.I)
SECURITY = re.compile(r"\b(password|passwd|secret|api[_-]?key|access[_-]?token|bearer|jwt|hmac|encrypt|decrypt|sudo|chmod|authoriz\w*|authenticat\w*)\b", re.I)


def is_test(path):
    return bool(TEST_PATH.search(path))


def file_factors(fd, rules):
    """The factor names that the diff of one file shows."""
    out = []
    prose = bool(PROSE_PATH.search(fd.path))
    for name, pattern in PATHS.items():
        if prose:
            break             # a document about auth or a schema changes no behaviour
        if re.search(pattern, fd.path, re.I) or (fd.old_path and re.search(pattern, fd.old_path, re.I)):
            out.append(name)
    for tier, name in (("high", "repo-rule"), ("medium", "repo-rule-medium")):
        if any(fnmatch.fnmatch(fd.path, glob) for glob in rules.get(tier, [])):
            out.append(name)
    old, new = list(fd.old.values()), list(fd.new.values())
    if is_test(fd.path):
        fewer = sum(bool(ASSERT.search(t)) for t in old) > sum(bool(ASSERT.search(t)) for t in new)
        if fd.status == "deleted" or fewer or any(SKIP_MARK.search(t) for t in new):
            out.append("test-weakened")
    elif not prose:
        if any(EXPORTED.match(t) for t in old):
            out.append("public-interface")
        if any(CONCURRENT.search(t) for t in old + new):
            out.append("concurrency")
        if "auth-or-secrets" not in out and any(SECURITY.search(t) for t in old + new):
            out.append("security-words")
    if fd.changed > LARGE and not prose and not fd.path.endswith((".lock", "-lock.json", "-lock.yaml", ".sum")):
        out.append("large-change")
    return out


def tier_of(factors):
    return max((FACTORS[f][0] for f in factors if f in FACTORS), key=TIERS.index, default="low")


def floor(files, rules=None):
    rules = rules or {}
    out = {}
    for path, fd in files.items():
        factors = file_factors(fd, rules)
        out[path] = {"floor": tier_of(factors), "factors": factors}
    top = max((entry["floor"] for entry in out.values()), key=TIERS.index, default="low")
    return {"floor": top, "files": out}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("diff")
    parser.add_argument("--rules")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    rules = {}
    if args.rules and Path(args.rules).is_file():
        rules = json.loads(Path(args.rules).read_text(encoding="utf-8"))
    text = json.dumps(floor(diffs.read(args.diff), rules), indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
