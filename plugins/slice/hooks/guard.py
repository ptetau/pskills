#!/usr/bin/env python3
"""slice guard. Claude Code runs this before every file tool call and every Bash call.

Hiding is two-way. The slice:implementer agent never sees the acceptance tests: it gets the run
results from `slice.py test`. The slice:test-writer agent never sees the internal app code or
unit tests: it reads spec.md, domain.md, and any configured `boundary files:` (read-only).
The test writer also writes only in the tests folder. For the implementer, this guard blocks:
  - Read, Glob, Grep, Write, Edit, MultiEdit, and NotebookEdit on any path in the tests
    folder, and a Glob or Grep that can list the folder (a search from the project root).
  - a Bash command that names the tests folder (in the raw text, or in a word after the
    shell removes quotes), a path that a symlink leads into it, a shell wildcard that can
    match it or list it, a recursive search from the project root, a git command that shows
    file content with no path limit, the configured test runner and any un-scoped runner
    (python, python3, and python3.X count the same), and any `slice.py` subcommand but `test`.
  - `slice.py test` with --full (it prints the failure messages that the script withholds).
  - Write, Edit, MultiEdit, and NotebookEdit outside the source folders, the unit tests
    folder (if configured), and the source files.
The source files are the "source files:" line of the config: single paths and globs, relative
to the project root (`package.json, migrations/**`; `*` stays in one folder, `**` crosses
folders). A path in the tests folder or in slice/ is never one of them.
If `unit tests folder:` (or `unit test command:`) is configured, the implementer may read and
write in `unit tests folder` and run test commands scoped to it (or matching `unit test command`).
For the test writer, the same rules hide the source folders ("source folders:" line of the
config; default: src, lib, app), the unit tests folder, and the source files, except that it
may read (never write) files matching `boundary files:`. The runner is not blocked for it.
The review files are hidden the same way, each from the other side: the implementer does not see
slice/NNN-<name>/review/Sn.tests.md (the test findings), and the test writer does not see
review/Sn.md (the code findings). The reviewer writes both.
The roles, their path sets, and the barriers come from workflow.json at the plugin root: a role
that has a barrier is guarded, and every other agent, and the main session, is left alone. When the
workflow cannot load, the guard denies each call of the implementer and the test writer.
With the policy roles: hard-only (slice/workflow.json of the project), the main session writes the
code of a slice that is not `- Tier: hard`. The workflow then has the role session.
While a slice with `- Tier: hard` is building or in review in the current spec folder, the guard
refuses a file-tool write of the main session to the path sets that the role writes: the agents
build that slice. While any slice is building or in review, the guard refuses a file-tool write of
the main session to the tests folder: the test writer writes the tests, blind to the code. With roles: always, the workflow has no such role, and the main session is free.
The check is by name and by
resolved path, so a command that builds the folder name at run time gets through. That is a
known limit.

The project is the nearest folder that holds slice/config.md, found from the file first and
then from the working folder. The tests folders are the "tests folder:" line of the config
(default: test, tests, spec, __tests__). config.md stays at the top of slice/, so the hook
needs no spec folder (slice/NNN-<name>/). Exit 2 blocks the call.
Set SLICE_GUARD_LOG to a file path to log every decision.
"""
import fnmatch
import glob
import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # leave no __pycache__ in the bin folder of the plugin
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = PLUGIN_ROOT / "workflow.json"
sys.path.insert(0, str(PLUGIN_ROOT / "bin"))
try:
    import workflow  # the shared engine; a synced copy of shared/workflow/workflow.py
except Exception:  # noqa: BLE001  (decide() denies the guarded agents when the engine is missing)
    workflow = None

READS = {"Read", "Glob", "Grep"}
WRITES = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
DEFAULT_FOLDERS = ["test", "tests", "spec", "__tests__"]
DEFAULT_SOURCES = ["src", "lib", "app"]
IMPLEMENTER = "slice:implementer"
TEST_WRITER = "slice:test-writer"
PROTECTED = (IMPLEMENTER, TEST_WRITER)  # denied everything when the workflow cannot load
HINTS = {
    IMPLEMENTER: "run `python3 ${CLAUDE_PLUGIN_ROOT}/bin/slice.py test <Sn>` for the results",
    TEST_WRITER: "take the call forms from spec.md, domain.md, and any configured boundary files",
}
OTHER_HINT = "ask the main session for what you need"
RECURSIVE = {"find", "tree", "rg", "ag", "ack", "du", "fd", "grep", "egrep", "fgrep", "ls", "cp", "tar",
             "zip", "xargs", "rsync"}
# These recurse only with a flag. tar and rsync always recurse, and find and the rest too.
NO_DEFAULT = ("tar", "rsync", "zip", "cp")  # with no folder word, these read nothing from here
FLAGGED = ("grep", "egrep", "fgrep", "ls", "cp", "zip", "xargs")
# Test runners that the implementer may not start, with or without the configured command.
RUNNER_PROGRAMS = {"pytest", "py.test", "nose2", "nose", "tox", "jest", "vitest"}
RUNNER_MODULES = {"pytest", "unittest", "nose2", "nose", "tox"}
PACKAGE_MANAGERS = {"npm", "yarn", "pnpm"}
WRAPPERS = {"npx", "uvx", "uv", "poetry", "pipenv", "pipx", "run", "exec", "env", "sudo", "time", "nice",
            "command", "nohup", "xvfb-run"}
SHELLS = {"sh", "bash", "zsh", "dash"}
GIT_SHOWS = {"diff", "show", "log", "grep", "blame", "cat-file", "stash", "archive", "format-patch",
             "whatchanged", "difftool", "restore", "checkout"}


class Rules:
    """What the workflow lets one agent do: the path sets of its role that a barrier hides (deny read),
    and the path sets that the role can read and write."""

    def __init__(self, agent, role, paths, hidden, read, write):
        self.agent, self.role, self.paths = agent, role, paths
        self.hidden, self.read, self.write = hidden, read, write

    def configs(self, names):
        return [self.paths[n].get("config") for n in names if n in self.paths]

    def hides(self, key):
        """True when a barrier hides the path set of this config field."""
        return key in self.configs(self.hidden)

    def hides_set(self, name):
        return name in self.hidden


def rules_for(agent):
    """The Rules of an agent, or None when no barrier of the workflow names its role. Raises an
    error when the workflow cannot load."""
    if workflow is None:
        raise ImportError("the engine bin/workflow.py is missing")
    data = workflow.load(WORKFLOW)
    for name, role in data.get("roles", {}).items():
        if role.get("agent") != agent:
            continue
        barriers = [b for b in data.get("barriers", []) if b.get("role") == name]
        if not barriers:
            return None
        hidden = [b["paths"] for b in barriers if b.get("deny") == "read"]
        return Rules(agent, name, data.get("paths", {}), hidden, role.get("read", []), role.get("write", []))
    return None


def project_root(path):
    path = os.path.realpath(path)
    while True:
        if os.path.isfile(os.path.join(path, "slice", "config.md")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent


def config_value(root, key):
    try:
        with open(os.path.join(root, "slice", "config.md"), encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return None
    line = re.search(r"^- %s:\s*(.+)$" % re.escape(key), text, re.M | re.I)
    if not line:
        return None
    value = line.group(1)
    quoted = re.findall(r"`([^`]+)`", value)
    return ", ".join(quoted) if quoted else value.strip()


def test_folders(root):
    value = config_value(root, "tests folder")
    found = [f.strip(" `/") for f in (value or "").split(",") if f.strip(" `/")]
    return found or DEFAULT_FOLDERS


def source_folders(root):
    value = config_value(root, "source folders")
    found = [f.strip(" `/") for f in (value or "").split(",") if f.strip(" `/")]
    return found or DEFAULT_SOURCES


def optional_entries(root, key):
    value = config_value(root, key)
    found = [f.strip(" `/") for f in (value or "").split(",") if f.strip(" `/")]
    return [f for f in found if f != "none" and not f.startswith("<")]


def source_files(root):
    return optional_entries(root, "source files")


def unit_test_folders(root):
    return [f for f in optional_entries(root, "unit tests folder")
            if not any(f == t or f.startswith(t + "/") for t in test_folders(root))]


def boundary_files(root):
    return optional_entries(root, "boundary files")

def glob_regex(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out, i = out + "(?:.*/)?", i + 3
        elif pattern.startswith("**", i):
            out, i = out + ".*", i + 2
        elif pattern[i] == "*":
            out, i = out + "[^/]*", i + 1
        elif pattern[i] == "?":
            out, i = out + "[^/]", i + 1
        else:
            out, i = out + re.escape(pattern[i]), i + 1
    return re.compile(out + r"\Z")


def barred(rel, root):
    """True for a path inside slice/, tests folder, or unit tests folder."""
    blocked = ["slice"] + test_folders(root) + unit_test_folders(root)
    return any(rel == b or rel.startswith(b + "/") for b in blocked)


def source_file_match(path, root):
    """True when the resolved path is one of the `source files:` of the config."""
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if rel == "." or rel.startswith("..") or barred(rel, root):
        return False
    return any(glob_regex(p).match(rel) for p in source_files(root))


def boundary_file_match(path, root):
    """True when the resolved path is one of the read-only `boundary files:` of the config."""
    rel = os.path.relpath(path, root).replace(os.sep, "/")
    if rel == "." or rel.startswith("..") or barred(rel, root):
        return False
    return any(glob_regex(p).match(rel) for p in boundary_files(root))

def source_file_folders(root):
    """The folders (or single paths) that the source files name before any wildcard."""
    out = []
    for p in source_files(root):
        literal = re.split(r"[*?\[]", p, maxsplit=1)[0]
        entry = p if literal == p else literal.rsplit("/", 1)[0] if "/" in literal else ""
        if entry and not barred(entry, root):
            out.append(entry)
    return out


def test_command(root):
    return config_value(root, "test command") or ""


def unit_test_command(root):
    cmd = (config_value(root, "unit test command") or "").strip()
    return "" if not cmd or cmd.lower() == "none" or cmd.startswith("<") else cmd

def under(path, top):
    return path == top or path.startswith(top + os.sep)


def hits(path, root, folders):
    """True when path is inside a tests folder, or can list one (a folder above it)."""
    for f in folders:
        top = os.path.realpath(os.path.join(root, f))
        if under(path, top) or under(top, path):
            return True
    return False


def inside(path, root, folders):
    return any(under(path, os.path.realpath(os.path.join(root, f))) for f in folders)


def expand_braces(pattern):
    found = re.search(r"\{([^{}]*)\}", pattern)
    if not found:
        return [pattern]
    head, tail = pattern[:found.start()], pattern[found.end():]
    return [p for part in found.group(1).split(",") for p in expand_braces(head + part + tail)]


def glob_folders(base, pattern):
    """The folders that a pattern can list: the part before the first wildcard, for each
    alternative."""
    out = []
    for alt in expand_braces(os.path.join(base, os.path.expanduser(pattern))):
        literal = re.split(r"[*?\[]", alt, maxsplit=1)[0]
        if literal != alt and not literal.endswith(os.sep):
            literal = os.path.dirname(literal)
        out.append(os.path.realpath(literal))
    return out


def owner_set(rel, paths):
    """The glob path set that owns a file: the set with the longest glob that matches it."""
    found = [(len(g), name) for name, spec in paths.items() for g in spec.get("globs", [])
             if fnmatch.fnmatch(rel, g)]
    return max(found)[1] if found else None


def glob_files(root, name, paths):
    """The files of the glob path set `name` that exist now, as paths relative to the project. The
    review files are such sets: the test findings (review/Sn.tests.md) and the code findings
    (review/Sn.md). The reviewer writes them before another agent reads."""
    out = []
    for pattern in paths[name]["globs"]:
        for path in sorted(glob.glob(os.path.join(root, pattern))):
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if rel not in out and owner_set(rel, paths) == name:
                out.append(rel)
    return out


# The folders of the path sets that a config field gives.
CONFIG_FOLDERS = {"tests folder": test_folders, "source folders": source_folders,
                  "unit tests folder": unit_test_folders, "source files": source_file_folders}


def set_folders(root, name, paths):
    spec = paths.get(name, {})
    key = spec.get("config")
    if key:
        return CONFIG_FOLDERS[key](root) if key in CONFIG_FOLDERS else optional_entries(root, key)
    return glob_files(root, name, paths)


def hidden_folders(rules, root):
    """The folders and files that a barrier hides from this agent: the config path sets first, in the
    order of the barriers, then the files of the glob path sets."""
    config_sets = [n for n in rules.hidden if rules.paths.get(n, {}).get("config")]
    glob_sets = [n for n in rules.hidden if n not in config_sets]
    return [f for n in config_sets + glob_sets for f in set_folders(root, n, rules.paths)]


def may_write(path, root, rules):
    """True when the path is in a path set that the role can write."""
    for name in rules.write:
        key = rules.paths.get(name, {}).get("config")
        if key == "source files":
            if source_file_match(path, root):
                return True
        elif key:
            if inside(path, root, set_folders(root, name, rules.paths)):
                return True
        else:
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if any(fnmatch.fnmatch(rel, g) for g in rules.paths.get(name, {}).get("globs", [])):
                return True
    return False


def hint_of(rules):
    return HINTS.get(rules.agent, OTHER_HINT)


def label(rules):
    return rules.role.replace("-", " ")


def what(rules):
    return "tests" if rules.hides("tests folder") else "app code"  # the review files of each side count too


def file_decision(call, cwd, root, folders, rules):
    tool, args = call.get("tool_name"), call.get("tool_input") or {}
    base = args.get("file_path") or args.get("notebook_path") or args.get("path") or cwd
    base = os.path.realpath(os.path.join(cwd, os.path.expanduser(base)))
    if tool == "Glob" and args.get("pattern"):
        paths = glob_folders(base, args["pattern"])
    elif tool == "Grep" and args.get("glob") and hits(base, root, folders) and not inside(base, root, folders):
        # A glob that starts with a folder narrows a search from above the tests.
        paths = glob_folders(base, args["glob"])
        if not all(re.match(r"[^*?\[{]+/", g) for g in expand_braces(args["glob"])):
            paths = [base]
    else:
        paths = [base]
    for path in paths:
        root_of = project_root(path) or root
        if tool in READS and "boundary files" in rules.configs(rules.read) and boundary_file_match(path, root_of):
            continue
        hidden = hidden_folders(rules, root_of)
        if hits(path, root_of, hidden) or (rules.hides("source files") and source_file_match(path, root_of)):
            return False, "the %s may not use the %s (%s): %s" % (
                label(rules), what(rules), os.path.relpath(path, root_of), hint_of(rules))
    if tool in WRITES and not may_write(base, root, rules):
        return False, "the %s writes only in the %s folders (%s): %s" % (
            label(rules), "tests" if "tests folder" in rules.configs(rules.write) else "source",
            os.path.relpath(base, root), hint_of(rules))
    return True, ""

def words(command):
    try:
        return shlex.split(command, posix=True)
    except ValueError:
        return command.split()


def split_flags(tokens):
    """Write a joined flag as two words: `-munittest` becomes `-m unittest`."""
    out = []
    for t in tokens:
        m = re.match(r"^-m([A-Za-z_][\w.]*)$", t)
        out += ["-m", m.group(1)] if m else [t]
    return out


def runner_signature(command):
    tokens = [t for t in split_flags(words(command)) if not re.match(r"^[A-Za-z_]\w*=", t)]
    tokens = [t for t in tokens if "{" not in t]
    if not tokens:
        return ""
    sig = [tokens[0]]
    if len(tokens) > 1 and tokens[1] == "-m" and len(tokens) > 2:
        sig += tokens[1:3]
    elif len(tokens) > 1 and not tokens[1].startswith("-") and "/" not in tokens[1]:
        sig.append(tokens[1])
    return " ".join(sig)


def is_python(program):
    return re.match(r"^python[\d.]*$", os.path.basename(program)) is not None


def starts_runner(tokens, depth=0):
    """True when one command (a list of words) starts a known test runner."""
    toks = [t for t in split_flags(tokens) if not re.match(r"^[A-Za-z_]\w*=", t)]
    while toks and (os.path.basename(toks[0]) in WRAPPERS):
        toks = toks[1:]
    if not toks:
        return False
    prog = os.path.basename(toks[0])
    rest = [t for t in toks[1:] if not t.startswith("-")]
    if prog in RUNNER_PROGRAMS:
        return True
    if is_python(prog):
        module = toks[toks.index("-m") + 1] if "-m" in toks[:-1] else ""
        return module.split(".")[0] in RUNNER_MODULES
    if prog == "make":
        return bool(rest) and rest[0] in ("test", "tests", "check")
    if prog in PACKAGE_MANAGERS:
        return bool(rest) and (rest[0] in ("test", "t") or rest[:2] in (["run", "test"], ["run-script", "test"]))
    if prog in ("go", "cargo"):
        return bool(rest) and rest[0] == "test"
    if prog in SHELLS and "-c" in toks[:-1] and depth < 3:
        inner = toks[toks.index("-c") + 1]
        return any(starts_runner(words(seg), depth + 1) for seg in re.split(r"\|\||&&|[|;&\n]", inner)
                   if seg.strip())
    return False


def names_folder(text, folders):
    for f in folders:
        pattern = r"(?<![\w.\-])" + r"/+".join(re.escape(p) for p in f.split("/")) + r"(?![\w.\-])"
        if re.search(pattern, text):
            return f
    return None


def wildcard_hit(token, here, root, folders, files=False):
    """True when a shell wildcard in a word can match, or list, a hidden folder."""
    for alt in expand_braces(token.replace("\\", "/") if "/" in token else token):
        parts = alt.split("/")
        wild = [i for i, part in enumerate(parts) if re.search(r"[*?\[]", part)]
        if not wild:
            continue
        first = wild[0]
        literal = "/".join(parts[:first]) or ("/" if alt.startswith("/") else ".")
        folder = os.path.realpath(os.path.join(here, os.path.expanduser(literal)))
        if inside(folder, root, folders):
            return True
        if parts[first] == "*" and hits(folder, root, folders):
            return True
        if any(fnmatch.fnmatch(os.path.basename(f), parts[first]) and parts[first] != "*" for f in folders
               if os.path.dirname(os.path.join(root, f)) == folder or "/" not in f):
            return True
        for found in glob.glob(os.path.join(here, os.path.expanduser(alt)))[:500]:
            if inside(os.path.realpath(found), root, folders) or (
                    files and source_file_match(os.path.realpath(found), root)):
                return True
    return False


def path_args(toks, here):
    """The words of one command that look like paths: they hold a slash or a dot, or they exist."""
    out = []
    for t in toks:
        if t.startswith("-") and "=" in t:
            t = t.split("=", 1)[1]
        t = re.sub(r"^[<>]+", "", t)
        if not t or t.startswith(("-", "$")) or re.search(r"[*?\[{]", t):
            continue
        if "/" in t or "." in t or os.path.lexists(os.path.join(here, os.path.expanduser(t))):
            out.append(t)
    return out


def allows_unit_runner(seg, toks, here, root):
    """True when an implementer test command targets only unit tests (never acceptance tests)."""
    tests = test_folders(root)
    for a in path_args(toks[1:], here):
        target = os.path.realpath(os.path.join(here, os.path.expanduser(a)))
        if hits(target, root, tests):
            return False
    unit_cmd = unit_test_command(root)
    if unit_cmd and " ".join(seg.split()) == " ".join(unit_cmd.split()):
        return True
    unit_folders = unit_test_folders(root)
    if not unit_folders:
        return False
    for a in path_args(toks[1:], here):
        target = os.path.realpath(os.path.join(here, os.path.expanduser(a)))
        if inside(target, root, unit_folders):
            return True
    return names_folder(seg, unit_folders) is not None


def segment_matches_test_cmd(seg, toks, root):
    sig = runner_signature(test_command(root))
    if not sig:
        return False
    flat_seg = re.sub(r"(?<![\w.\-])(?:[\w./-]*/)?python[\d.]*(?![\w.\-])", "python", " ".join(seg.split()))
    normal = " ".join(split_flags(toks))
    normal = re.sub(r"(?<![\w.\-])(?:[\w./-]*/)?python[\d.]*(?![\w.\-])", "python", normal)
    sig = re.sub(r"^(?:[\w./-]*/)?python[\d.]*", "python", sig)
    return sig in flat_seg or sig in normal


def bash_decision(call, cwd, root, folders, rules):
    command = (call.get("tool_input") or {}).get("command") or ""
    hint, noun = hint_of(rules), what(rules)
    no_tests = rules.hides("tests folder")  # no direct test run, and slice.py test only
    if rules.hides_set("test_findings") and ".tests.md" in command:
        return False, "the %s does not read the test findings: %s" % (label(rules), hint)
    tops = [os.path.realpath(os.path.join(root, f)) for f in folders]
    tokens = words(command)
    # The folder name, in the raw text and in each word after the shell removes quotes.
    found = names_folder(command, folders) or next(
        (n for n in (names_folder(t, folders) for t in tokens) if n), None)
    if found:
        return False, "the command names the %s folder (%s): %s" % (noun, found, hint)
    # A shell wildcard that can match or list a hidden folder, in a path word.
    for token in tokens:
        if re.search(r"[*?\[]", token) and wildcard_hit(token, cwd, root, folders, rules.hides("source files")):
            return False, "a wildcard in the command can match or list the %s folder: %s" % (noun, hint)
    # Paths, recursive search, and git content commands, judged by where they point.
    segments = [s for s in re.split(r"\|\||&&|[|;&\n]", command) if s.strip()]
    here = cwd
    if inside(here, root, folders):
        return False, "the working folder is the %s folder: %s" % (noun, hint)
    for seg in segments:
        toks = words(seg)
        toks = [t for t in toks if not re.match(r"^[A-Za-z_]\w*=", t)]
        if not toks:
            continue
        if toks[0] == "cd" and len(toks) > 1:
            here = os.path.realpath(os.path.join(here, os.path.expanduser(toks[1])))
            if inside(here, root, folders):
                return False, "cd leads into the %s folder: %s" % (noun, hint)
            continue
        prog = os.path.basename(toks[0])
        if no_tests and (segment_matches_test_cmd(seg, toks, root) or starts_runner(toks)):
            if not allows_unit_runner(seg, toks, here, root):
                return False, "the %s does not run the tests directly: %s" % (label(rules), hint)
        if no_tests and any(os.path.basename(t) == "slice.py" for t in toks):
            after = toks[[os.path.basename(t) for t in toks].index("slice.py") + 1:]
            sub = []
            skip = False
            for t in after:
                if skip:
                    skip = False
                elif t in ("--root", "--spec"):
                    skip = True
                elif not t.startswith("-"):
                    sub.append(t)
                    break
            if sub != ["test"]:
                return False, "the %s runs only `slice.py test`: %s" % (label(rules), hint)
            if any(t == "--full" for t in after):
                return False, "the %s may not use --full: it prints the withheld messages: %s" % (label(rules), hint)
        if not any(os.path.basename(t) == "slice.py" for t in toks):
            for a in path_args(toks if "/" in toks[0] else toks[1:], here):
                target = os.path.realpath(os.path.join(here, os.path.expanduser(a)))
                if inside(target, root, folders) or (rules.hides("source files") and source_file_match(target, root)):
                    return False, "a path in the command leads into the %s folder (%s): %s" % (noun, a, hint)
        args = [t for t in toks[1:] if not t.startswith("-")]
        paths = [os.path.realpath(os.path.join(here, os.path.expanduser(a))) for a in args
                 if not a.startswith("$") and not re.match(r"^[\w+]*$", a) or os.path.exists(os.path.join(here, a))]
        recursive = prog in RECURSIVE and (
            prog not in FLAGGED
            or any(re.match(r"^-\w*[rR]|^--recursive|^-d$", t) for t in toks[1:] if t.startswith("-")))
        if recursive:
            targets = [p for p in paths if os.path.isdir(p)] or ([] if prog in NO_DEFAULT else [here])
            if any(any(under(top, t) for top in tops) for t in targets):
                return False, "a recursive search from %s reaches the %s: name another folder" % (
                    os.path.relpath(targets[0], root), noun)
        if prog == "git" and len(toks) > 1:
            sub = next((t for t in toks[1:] if not t.startswith("-")), "")
            if sub in GIT_SHOWS:
                rest = toks[toks.index("--") + 1:] if "--" in toks else []
                limited = rest and all(not any(under(top, os.path.realpath(os.path.join(here, p)))
                                               or under(os.path.realpath(os.path.join(here, p)), top)
                                               for top in tops) for p in rest)
                if not limited:
                    return False, "git %s can show the %s: limit it with `-- <folder>`" % (sub, noun)
    return True, ""


SESSION = "session"  # the role of the main session, which only the policy roles: hard-only gives
SLICE_HEAD = re.compile(r"^## (S\d+):.*$", re.M)


def open_slice(root):
    """(ID, hard) of the first slice that is building or in review, in the spec folder with the
    highest number. hard is true for a slice with `- Tier: hard`. None when there is none."""
    top = os.path.join(root, "slice")
    try:
        specs = sorted(n for n in os.listdir(top) if re.match(r"^\d{3}-", n) and os.path.isdir(os.path.join(top, n)))
        with open(os.path.join(top, specs[-1], "slices.md"), encoding="utf-8") as f:
            text = f.read()
    except (OSError, IndexError):
        return None
    heads = list(SLICE_HEAD.finditer(text))
    for i, head in enumerate(heads):
        block = text[head.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        tier = re.search(r"^- Tier:[ \t]*`?(\w+)", block, re.M)
        status = re.search(r"^- Status:[ \t]*(\w+)", block, re.M)
        if status and status.group(1) in ("building", "review"):
            return head.group(1), bool(tier and tier.group(1).lower() == "hard")
    return None


def session_decision(call):
    """(allowed, reason) for a file-tool write of the main session. It is refused only with the
    policy roles: hard-only, while a slice is open. On a hard slice, each path set that the role
    session writes is refused. On each open slice, the tests folder is refused, so that the test
    writer stays the only author of the tests and stays blind to the code."""
    args = call.get("tool_input") or {}
    target = args.get("file_path") or args.get("notebook_path")
    if workflow is None or not target:
        return True, ""
    cwd = os.path.realpath(call.get("cwd") or os.getcwd())
    path = os.path.realpath(os.path.join(cwd, os.path.expanduser(target)))
    root = project_root(path) or project_root(cwd)
    if root is None:
        return True, ""
    try:
        data = workflow.load(WORKFLOW, os.path.join(root, "slice", "workflow.json"))
    except Exception:  # noqa: BLE001  (the main session is not a guarded agent: slice.py reports the error)
        return True, ""
    role = data.get("roles", {}).get(SESSION)
    if not role:
        return True, ""
    found = open_slice(root)
    if not found:
        return True, ""
    sid, hard = found
    paths = data.get("paths", {})
    if may_write(path, root, Rules(None, SESSION, paths, [], [], ["tests"])):
        return False, "%s is open, so slice:test-writer writes its tests (%s), not the main session" % (
            sid, os.path.relpath(path, root))
    if hard and may_write(path, root, Rules(None, SESSION, paths, [], role.get("read", []), role.get("write", []))):
        return False, "%s is a hard slice, so its agents write the tests and the code (%s), not the main session" % (
            sid, os.path.relpath(path, root))
    return True, ""


def decide(call):
    """(allowed, reason) for one tool call."""
    tool = call.get("tool_name") or ""
    agent = call.get("agent_type")
    if tool not in READS | WRITES | {"Bash"}:
        return True, ""
    if not agent:
        return session_decision(call) if tool in WRITES else (True, "")
    try:
        rules = rules_for(agent)
    except Exception as error:  # noqa: BLE001  (fail closed: any load error denies a guarded agent)
        if agent in PROTECTED:
            return False, "the workflow cannot load, so the guard denies each call: %s" % error
        return True, ""
    if rules is None:
        return True, ""
    cwd = os.path.realpath(call.get("cwd") or os.getcwd())
    args = call.get("tool_input") or {}
    probe = args.get("file_path") or args.get("notebook_path") or args.get("path") or ""
    probe = os.path.realpath(os.path.join(cwd, os.path.expanduser(probe))) if probe else cwd
    root = project_root(probe) or project_root(cwd) or cwd
    folders = hidden_folders(rules, root)
    if tool == "Bash":
        return bash_decision(call, cwd, root, folders, rules)
    return file_decision(call, cwd, root, folders, rules)


def main():
    try:
        call = json.load(sys.stdin)
    except ValueError:
        return 0
    try:
        allowed, reason = decide(call)
    except Exception as error:  # noqa: BLE001  (a crash exits 1, which does not block: fail closed)
        allowed = call.get("agent_type") not in PROTECTED
        reason = "the guard failed, so it denies the call: %s" % error
    log = os.environ.get("SLICE_GUARD_LOG")
    if log:
        try:
            with open(log, "a") as f:
                f.write(json.dumps({"agent": call.get("agent_type"), "tool": call.get("tool_name"),
                                    "input": call.get("tool_input"), "allowed": allowed,
                                    "reason": reason}) + "\n")
        except OSError:
            pass
    if not allowed:
        print("slice guard: " + reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
