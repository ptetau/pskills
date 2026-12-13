#!/usr/bin/env python3
"""pdlc role guard. Claude Code runs this before every file tool call.

It keeps pdlc's agents in their lanes. The lanes are in the workflow schema, not here: the
roles, the path sets, and the barriers of workflow.roles.json (see FORMAT.md of the engine).
  - The agent type of the call gives its role (the "agent" of the role). An agent with no
    role, and the main session, are left alone.
  - A call can read a path when the path is in a "read" set of the role, and write it when
    it is in a "write" set.
  - A barrier of the role always wins. A barrier that denies "read" also denies a write.
    The guard takes a barrier's path set from the default workflow, so a project override
    cannot empty it. The engine refuses an override that gives a role a barrier's set.
  - A path outside the project is in a "globs" set only when a glob matches its relative
    name ("../x"), and in a "config" set only on the deny side of a barrier.
  - A reviewer may not search (Glob or Grep): it reads only its packet and the frames.
If the workflow cannot load, or an override breaks a barrier, each pdlc agent is blocked.

With the policy `roles: low-risk-direct`, the main session also has a lane, on the branch of a
change. It writes an app file only when the change has one requirement and the lowest risk
tier (pdlclib.direct_build), and only a file under "Files" of the change spec. On such a
change it writes no check file. It still writes each pdlc/ file. With `roles: always`, the
default, the main session is left alone.

The guard loads the engine and the workflow from pdlc/bin/ of the project when the copy is
there, else from this plugin. The override is pdlc/workflow.json. The project is the nearest
folder holding pdlc/config.md. The guard looks for that folder from the file first, then
from the agent's working folder. So the lanes hold wherever the agent started.

A path set has "globs" (relative to the project; "*" stays in one folder, "**" crosses
folders) or "config", a field of pdlc/config.md:
  - "check folders": a file in one of the folders.
  - "acceptance file": a file that matches the path of the line ("{intent}" stands for any
    intent ID), or whose name holds "acceptance" and an intent ID (acceptance_IN_0001.py,
    IN-0001.acceptance.js).
A Glob counts as a read of each folder that its pattern can list. A Grep reads each file under
its folder, so a barrier that denies "read" also denies a Grep of a folder that could hold its
files, for example a Grep of pdlc/changes for the test writer.
Exit 2 blocks the call.
Set PDLC_GUARD_LOG to a file path to log every decision.
"""
import importlib.util
import json
import os
import re
import sys

READS = {"Read", "Glob", "Grep"}
WRITES = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SEARCHES = {"Glob", "Grep"}
DEFAULT_CHECK_FOLDERS = ["test", "tests", "spec", "__tests__"]
# A file name that holds the word "acceptance" and an intent ID is an acceptance file, also
# when pdlc/config.md has no "acceptance file:" line.
ACCEPTANCE_NAME = re.compile(r"(?=.*acceptance)(?=.*(?<![a-z0-9])in[-_]?\d{4}(?!\d))", re.I)
# The fields of pdlc/config.md that a path set can name.
CONFIG_FIELDS = ("check folders", "acceptance file")
# The roles that read only single files, so they may not search.
NO_SEARCH = {"reviewer"}
PLUGIN_BIN = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "skills", "init", "references", "bin")


def project_root(path):
    """The nearest folder at or above path that holds pdlc/config.md, or None."""
    path = os.path.realpath(path)
    while True:
        if os.path.isfile(os.path.join(path, "pdlc", "config.md")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent


def config(root):
    try:
        with open(os.path.join(root, "pdlc", "config.md")) as text:
            return text.read()
    except OSError:
        return None


def check_folders(root):
    text = config(root)
    if text is None:
        return DEFAULT_CHECK_FOLDERS
    line = re.search(r"^- check folders:\s*(.+)$", text, re.M)
    if not line:
        return DEFAULT_CHECK_FOLDERS
    value = line.group(1)
    quoted = re.findall(r"`([^`]+)`", value)
    # When the line has backticked folders, take only those. Then a trailing note such as
    # "(where checks live; ...)" doesn't become part of a folder name.
    items = quoted if quoted else re.sub(r"\s*\(.*$", "", value).split(",")
    return [f.strip(" `/") for f in items if f.strip(" `/")] or DEFAULT_CHECK_FOLDERS


def acceptance_file(root):
    """A regex for the path of an acceptance file, from "acceptance file:" in the config, or
    None. "{intent}" in the path stands for any intent ID."""
    line = re.search(r"^- acceptance file:\s*`([^`]+)`", config(root) or "", re.M)
    if not line or "{intent}" not in line.group(1):
        return None
    parts = line.group(1).strip("/ ").split("{intent}")
    return re.compile("^%s$" % r"IN[-_]?\d+".join(re.escape(part) for part in parts), re.I)


# ---------------------------------------------------------------------------------------------
# The workflow: the engine, the roles, and the path sets

class Policy:
    """The lanes of one project, from its effective workflow."""

    def __init__(self, root):
        self.root = root
        self.error = None
        self.by_agent = {}
        self.config_values = {}
        try:
            self.load()
        except Exception as error:  # A broken workflow or engine blocks: the guard fails closed.
            self.error = "%s: %s" % (type(error).__name__, error)

    def load(self):
        here = os.path.join(self.root, "pdlc", "bin")
        bin_dir = here if all(os.path.isfile(os.path.join(here, name))
                              for name in ("workflow.py", "workflow.json")) else PLUGIN_BIN
        spec = importlib.util.spec_from_file_location("pdlc_guard_workflow", os.path.join(bin_dir, "workflow.py"))
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        default = os.path.join(bin_dir, "workflow.json")
        data = engine.load(default, os.path.join(self.root, "pdlc", "workflow.json"))
        base = engine.default_layer(default)
        self.engine, self.data, self.bin_dir = engine, data, bin_dir
        self.paths = data.get("paths", {})
        # A barrier and the agent of a role come from the default workflow, so an override can
        # neither empty a barrier's path set nor move a protected agent off its role.
        self.barrier_paths = dict(self.paths, **base.get("paths", {}))
        self.roles = data.get("roles", {})
        self.barriers = data.get("barriers", [])
        for spec in list(self.paths.values()) + list(self.barrier_paths.values()):
            if "config" in spec and spec["config"] not in CONFIG_FIELDS:
                raise ValueError("no path set can read the config field %r" % spec["config"])
        for barrier in self.barriers:
            if barrier.get("paths") not in self.barrier_paths:
                raise ValueError("barrier %s names the unknown path set %s" % (barrier.get("id"), barrier.get("paths")))
        for source in (data.get("roles", {}), base.get("roles", {})):
            for name, role in source.items():
                if role.get("agent"):
                    self.by_agent[role["agent"]] = name

    def has(self, sets, name, path, deny_side):
        """True when the path is in the path set `name` of `sets`."""
        spec = sets.get(name)
        if spec is None:
            return False
        outside = rel(path, self.root).startswith("../")
        if "config" in spec:
            return (deny_side or not outside) and self.in_config(spec["config"], path)
        return any(glob_match(glob, rel(path, self.root)) for glob in spec.get("globs", []))

    def could_hold(self, sets, name, folder):
        """True when a Grep of the folder could read a file of the path set `name`: the folder
        matches the start of one of its globs."""
        spec = sets.get(name) or {}
        return any(glob_could_hold(glob, rel(folder, self.root)) for glob in spec.get("globs", []))

    def in_config(self, field, path):
        """True when the path is in the path set of a config field: a check folder, or an
        acceptance file."""
        if field not in self.config_values:
            read = check_folders if field == "check folders" else acceptance_file
            self.config_values[field] = read(self.root)
        value = self.config_values[field]
        if field == "check folders":
            return inside(path, self.root, *value)
        return bool(value and value.match(rel(path, self.root))) or \
            bool(ACCEPTANCE_NAME.match(os.path.basename(path)))


def glob_match(glob, name):
    """True when the relative name matches the glob. "*" and "?" stay in one folder, "**" crosses
    folders."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return re.fullmatch("".join(out), name) is not None


def glob_could_hold(glob, folder):
    """True when a file under the relative folder could match the glob."""
    if folder in ("", "."):
        return True
    parts = glob.split("/")
    for i, name in enumerate(folder.split("/")):
        if i >= len(parts) or not (parts[i] == "**" or glob_match(parts[i], name)):
            return False
        if parts[i] == "**":
            return True
    return True


def expand_braces(pattern):
    """Each pattern that a glob with {a,b} groups stands for."""
    found = re.search(r"\{([^{}]*)\}", pattern)
    if not found:
        return [pattern]
    head, tail = pattern[:found.start()], pattern[found.end():]
    return [p for part in found.group(1).split(",") for p in expand_braces(head + part + tail)]


def glob_folders(base, pattern):
    """The folders that a Glob can list: for each alternative of the pattern, the part before
    its first wildcard. A pattern with no wildcard names one file."""
    out = []
    for alternative in expand_braces(os.path.join(base, os.path.expanduser(pattern))):
        literal = re.split(r"[*?\[]", alternative, 1)[0]
        if literal != alternative and not literal.endswith(os.sep):
            literal = os.path.dirname(literal)
        out.append(os.path.realpath(literal))
    return out


def targets(cwd, tool, args):
    """Every path this call could touch, made absolute. A Glob only lists file names, so its
    targets are the folders that its pattern can list, not the folder that it starts from."""
    base = args.get("file_path") or args.get("notebook_path") or args.get("path") or cwd
    base = os.path.realpath(os.path.join(cwd, os.path.expanduser(base)))
    if tool == "Glob" and args.get("pattern"):
        return glob_folders(base, args["pattern"])
    return [base]


def inside(path, root, *folders):
    for folder in folders:
        top = os.path.realpath(os.path.join(root, folder))
        if path == top or path.startswith(top + os.sep):
            return True
    return False


def rel(path, root):
    return os.path.relpath(path, root).replace(os.sep, "/")


def decide(call):
    """(allowed, reason) for one tool call."""
    agent = call.get("agent_type") or ""
    tool = call.get("tool_name") or ""
    cwd = call.get("cwd") or os.getcwd()
    args = call.get("tool_input") or {}
    if not agent and tool in WRITES:
        return direct_lane(call.get("cwd") or os.getcwd(), tool, call.get("tool_input") or {})
    if tool not in READS | WRITES or not agent:
        return True, ""
    access = "read" if tool in READS else "write"
    home = project_root(cwd) or os.path.realpath(cwd)
    policies = {}  # One load for each project of this call.

    for path in targets(cwd, tool, args):
        root = project_root(path) or home
        lanes = policies.get(root) or policies.setdefault(root, Policy(root))
        if lanes.error:
            if agent.startswith("pdlc:"):
                return False, ("the workflow of pdlc cannot load, so each pdlc agent is blocked until "
                               "it is fixed (%s)" % lanes.error)
            continue
        role = lanes.by_agent.get(agent)
        if role is None:
            continue
        try:
            allowed, reason = lane(lanes, role, tool, access, path)
        except Exception as error:  # A path set that cannot resolve blocks: fail closed.
            allowed, reason = False, "the workflow of pdlc has a path set that cannot resolve (%s)" % error
        if not allowed:
            return False, reason
    return True, ""


def shared_lib(bin_dir):
    """pdlclib.py of the project when it has direct_build, else the copy of this plugin."""
    for folder in (bin_dir, PLUGIN_BIN):
        path = os.path.join(folder, "pdlclib.py")
        if not os.path.isfile(path):
            continue
        spec = importlib.util.spec_from_file_location("pdlc_guard_lib", path)
        lib = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lib)
        if hasattr(lib, "direct_build"):
            return lib
    raise ValueError("no pdlclib.py with direct_build")


def branch_change(root, lib):
    """The text of the change spec whose "Branch:" is the current branch, or None."""
    branch = lib.git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if not branch or branch == "HEAD":
        return None
    changes = os.path.join(root, "pdlc", "changes")
    for folder in sorted(os.listdir(changes) if os.path.isdir(changes) else []):
        try:
            with open(os.path.join(changes, folder, "change.md")) as text:
                found = text.read()
        except OSError:
            continue
        if lib.field(found, "Branch") == branch:
            return found
    return None


def direct_lane(cwd, tool, args):
    """(allowed, reason) for a write of the main session. Only the policy `roles:
    low-risk-direct` gives the main session a lane. Any other project leaves it alone."""
    for path in targets(cwd, tool, args):
        root = project_root(path) or project_root(cwd)
        if not root:
            continue
        lanes = Policy(root)
        if lanes.error or lanes.data.get("policy", {}).get("roles") != "low-risk-direct":
            continue
        name = rel(path, root)
        if name.startswith("../") or name == "pdlc" or name.startswith("pdlc/"):
            continue
        try:  # From here the policy is on, so a fault blocks: the guard fails closed.
            lib = shared_lib(lanes.bin_dir)
            change = branch_change(root, lib)
            if change is None:
                continue
            direct, why = lib.direct_build(lanes.engine, lanes.data, change)
            check = lanes.in_config("check folders", path) or lanes.in_config("acceptance file", path)
            files = lib.planned_files(change)
        except Exception as error:
            return False, "the guard cannot read the change of this branch (%s)" % error
        if check and direct:
            return False, ("the main session builds this change, so it may not change the check %s. "
                           "If a check looks wrong, stop and say why" % name)
        if check:
            continue
        if not direct:
            return False, ("the main session may not write the app file %s: %s. Start pdlc:builder "
                           "for this change" % (name, why))
        if name not in files:
            return False, ("the main session may write only the app files under \"Files\" of the "
                           "change, not %s. Ask the user about another file" % name)
    return True, ""


def lane(lanes, role, tool, access, path):
    """(allowed, reason) for one role and one path."""
    name = rel(path, lanes.root)
    for barrier in lanes.barriers:
        if barrier.get("role") == role and barrier.get("deny") in ("read", access) and \
                (lanes.has(lanes.barrier_paths, barrier.get("paths"), path, deny_side=True) or
                 (tool == "Grep" and barrier.get("deny") == "read" and
                  lanes.could_hold(lanes.barrier_paths, barrier.get("paths"), path))):
            return False, "the %s may not %s %s: barrier %s. %s" % (
                role, access, name, barrier.get("id"), barrier.get("note", ""))
    if role in NO_SEARCH and tool in SEARCHES:
        return False, "a %s reads only its packet; it may not search the project" % role
    sets = lanes.roles.get(role, {}).get(access, [])
    if any(lanes.has(lanes.paths, each, path, deny_side=False) for each in sets):
        return True, ""
    if name.startswith("../"):
        return False, "%s is outside the project (%s): use the absolute path inside it" % (path, lanes.root)
    return False, "the %s may %s only %s, not %s" % (role, access, ", ".join(sets) or "nothing", name)


if __name__ == "__main__":
    call = json.load(sys.stdin)
    allowed, reason = decide(call)
    if os.environ.get("PDLC_GUARD_LOG"):
        # If the log can't be written, a block must still block.
        try:
            with open(os.environ["PDLC_GUARD_LOG"], "a") as log:
                log.write(json.dumps({"agent": call.get("agent_type"), "tool": call.get("tool_name"),
                                      "input": call.get("tool_input"), "allowed": allowed,
                                      "reason": reason}) + "\n")
        except OSError:
            pass
    if not allowed:
        print("pdlc guard: " + reason, file=sys.stderr)
        sys.exit(2)
