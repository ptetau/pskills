#!/usr/bin/env python3
"""codescore: structural code quality metrics for a whole program or a part of it.

Usage:
  codescore.py score [PATHS...] [--changed [BASE] | --compare [BASE]] [--files | --functions]
                     [--metrics a,b] [--all] [--format table|json|md] [--fail-on "cognitive>15,nesting>4"]
  codescore.py conform --adapter CMD FIXTURE_DIR
  codescore.py explain

The built-in adapter scores Python (3.10 or later). Another language needs an adapter: a command
that reads source files and prints the adapter JSON (references/adapters.md). Map a file extension
to its command in .codescore.json at the root of the repository:
  {"adapters": {".ts": "node .codescore/ts-adapter.js"}, "exclude": ["vendor/**"]}

The metrics follow references/metrics.md. They point at code worth a second look.
They are not a score to lower.
"""
import argparse
import ast
import fnmatch
import io
import json
import re
import shlex
import subprocess
import sys
import tempfile
import tokenize
from pathlib import Path

METRICS = ["cognitive", "cyclomatic", "npath", "nesting", "exits", "lines", "params", "fan_in", "fan_out"]
NOT_ADDITIVE = {"nesting", "npath"}          # a sum of depths or of path counts means nothing
FILE_METRICS = ["lines", "functions", "tests", "test_lines"]
ADAPTER_KEYS = ["name", "file", "line", "end_line", "lines", "params", "cyclomatic", "cognitive",
                "nesting", "npath", "exits", "calls"]
SELF_NAMES = {"self", "cls", "this"}
STATUS_ORDER = ["worse", "mixed", "new", "removed", "better", "same"]
NOTE = "These metrics point at code worth a second look. They are not a score to lower."
TOP = 10


class UsageError(Exception):
    pass


# ---- the Python adapter -------------------------------------------------------------------

FUNC_OR_CLASS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
TRY_TYPES = (ast.Try,) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


def walk_body(node):
    """ast.walk that stays in one function: it enters lambdas, not nested defs or classes."""
    stack = [] if isinstance(node, FUNC_OR_CLASS) else [node]
    while stack:
        cur = stack.pop()
        yield cur
        stack.extend(c for c in ast.iter_child_nodes(cur) if not isinstance(c, FUNC_OR_CLASS))


def code_lines(src):
    """Line numbers that hold code: not blank, not only a comment."""
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
            tokenize.ENDMARKER, tokenize.ENCODING}
    out = set()
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type not in skip:
            out.update(range(tok.start[0], tok.end[0] + 1))
    return out


def bool_ops(node):
    """The count of `and` / `or` operators in an expression."""
    return sum(len(n.values) - 1 for n in walk_body(node) if isinstance(n, ast.BoolOp)) if node else 0


def call_name(call):
    """A call as written: `f`, `self.f`, `obj.f`, or `.f` for a receiver that is not a name."""
    f = call.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f"{f.value.id}.{f.attr}" if isinstance(f.value, ast.Name) else f".{f.attr}"
    return None


def decisions(n):
    """Cyclomatic decision points in one node."""
    if isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler)):
        return 1
    if isinstance(n, ast.BoolOp):
        return len(n.values) - 1
    if isinstance(n, ast.Match):
        return len(n.cases) - 1 + sum(1 for c in n.cases if c.guard is not None)
    if isinstance(n, ast.comprehension):
        return 1 + len(n.ifs)
    return 0


class Cognitive:
    """Cognitive complexity and the deepest nesting of one function body (Sonar rules)."""

    def __init__(self, lines):
        self.lines = lines
        self.score = 0
        self.depth = 0

    def enter(self, nest):
        self.depth = max(self.depth, nest)

    def body(self, stmts, nest):
        for s in stmts:
            self.stmt(s, nest)

    def stmt(self, s, nest):
        if isinstance(s, FUNC_OR_CLASS):
            return
        handler = {ast.If: self.if_chain, ast.For: self.loop, ast.AsyncFor: self.loop, ast.While: self.loop,
                   ast.Match: self.match}.get(type(s))
        if handler:
            handler(s, nest)
        elif isinstance(s, TRY_TYPES):
            self.try_(s, nest)
        else:
            for child in ast.iter_child_nodes(s):
                self.child(child, nest)

    def child(self, node, nest):
        if isinstance(node, ast.expr):
            self.expr(node, nest)
        elif isinstance(node, ast.stmt):
            self.stmt(node, nest)
        elif isinstance(node, ast.withitem):
            self.expr(node.context_expr, nest)
        else:
            for c in ast.iter_child_nodes(node):
                self.child(c, nest)

    def if_chain(self, s, nest, is_elif=False):
        self.score += 1 if is_elif else 1 + nest
        self.expr(s.test, nest)
        self.enter(nest + 1)
        self.body(s.body, nest + 1)
        if self.is_elif(s.orelse):
            self.if_chain(s.orelse[0], nest, is_elif=True)
        elif s.orelse:
            self.score += 1
            self.body(s.orelse, nest + 1)

    def is_elif(self, orelse):
        if len(orelse) != 1 or not isinstance(orelse[0], ast.If):
            return False
        n = orelse[0]
        return self.lines[n.lineno - 1][n.col_offset:n.col_offset + 4] == "elif"

    def loop(self, s, nest):
        self.score += 1 + nest
        self.expr(s.test if isinstance(s, ast.While) else s.iter, nest)
        self.enter(nest + 1)
        self.body(s.body, nest + 1)
        if s.orelse:
            self.score += 1
            self.body(s.orelse, nest + 1)

    def try_(self, s, nest):
        self.body(s.body, nest)
        for h in s.handlers:
            self.score += 1 + nest
            self.enter(nest + 1)
            self.body(h.body, nest + 1)
        self.body(s.orelse, nest)
        self.body(s.finalbody, nest)

    def match(self, s, nest):
        self.score += 1 + nest
        self.expr(s.subject, nest)
        self.enter(nest + 1)
        for c in s.cases:
            self.expr(c.guard, nest + 1)
            self.body(c.body, nest + 1)

    def expr(self, e, nest, run_op=None):
        """Ternaries, runs of one boolean operator, lambdas, and comprehensions."""
        if e is None:
            return
        if isinstance(e, ast.BoolOp):
            self.score += type(e.op) is not run_op
            for v in e.values:
                self.expr(v, nest, type(e.op))
        elif isinstance(e, ast.IfExp):
            self.score += 1 + nest
            self.enter(nest + 1)
            self.expr(e.test, nest)
            self.expr(e.body, nest + 1)
            self.expr(e.orelse, nest + 1)
        elif isinstance(e, ast.Lambda):
            self.enter(nest + 1)
            self.expr(e.body, nest + 1)
        elif isinstance(e, COMPREHENSIONS):
            self.comprehension(e, nest)
        else:
            for c in ast.iter_child_nodes(e):
                self.child(c, nest)

    def comprehension(self, e, nest):
        self.enter(nest + 1)
        for g in e.generators:
            self.expr(g.iter, nest)
            self.score += len(g.ifs)
            for cond in g.ifs:
                self.expr(cond, nest + 1)
        for part in (e.key, e.value) if isinstance(e, ast.DictComp) else (e.elt,):
            self.expr(part, nest + 1)


def npath(stmts):
    """NPath of a statement list: statements in a row multiply (PMD rules)."""
    total = 1
    for s in stmts:
        total *= npath_stmt(s)
    return total


def npath_or_one(stmts):
    return npath(stmts) if stmts else 1


def npath_stmt(s):
    if isinstance(s, FUNC_OR_CLASS):
        return 1
    if isinstance(s, ast.If):
        return npath(s.body) + npath_or_one(s.orelse) + bool_ops(s.test)
    if isinstance(s, (ast.For, ast.AsyncFor, ast.While)):
        return npath(s.body) + npath_or_one(s.orelse) + bool_ops(getattr(s, "test", None))
    if isinstance(s, TRY_TYPES):
        paths = npath(s.body) * npath_or_one(s.orelse) + sum(npath(h.body) for h in s.handlers)
        return paths * npath_or_one(s.finalbody)
    if isinstance(s, ast.Match):
        return npath_match(s)
    if isinstance(s, (ast.With, ast.AsyncWith)):
        return npath(s.body)
    return npath_ternaries(s)


def npath_match(s):
    catch_all = any(isinstance(c.pattern, ast.MatchAs) and c.pattern.pattern is None and c.guard is None
                    for c in s.cases)
    return sum(npath(c.body) + bool_ops(c.guard) for c in s.cases) + (0 if catch_all else 1)


def npath_ternaries(s):
    """A simple statement: each ternary in it gives 2 paths, plus its boolean operators."""
    total = 1
    for n in walk_body(s):
        if isinstance(n, ast.IfExp):
            total *= 2 + bool_ops(n.test)
    return total


def is_test_path(path):
    p = Path(path)
    return p.name.startswith("test_") or p.stem.endswith("_test") or bool({"tests", "test"} & set(p.parts))


def measure_function(fn, lines, code, in_class):
    cog = Cognitive(lines)
    cog.body(fn.body, 0)
    nodes = [n for s in fn.body for n in walk_body(s)]
    a = fn.args
    params = [x.arg for x in a.posonlyargs + a.args + a.kwonlyargs] + [x.arg for x in (a.vararg, a.kwarg) if x]
    if in_class and params[:1] in (["self"], ["cls"]):
        params = params[1:]
    end = getattr(fn, "end_lineno", fn.lineno)
    return {"line": fn.lineno, "end_line": end, "lines": sum(1 for i in range(fn.lineno, end + 1) if i in code),
            "params": len(params), "cyclomatic": 1 + sum(decisions(n) for n in nodes), "cognitive": cog.score,
            "nesting": cog.depth, "npath": npath(fn.body),
            "exits": 1 + sum(1 for n in nodes if isinstance(n, (ast.Return, ast.Raise))),
            "calls": sorted({c for n in nodes if isinstance(n, ast.Call) for c in [call_name(n)] if c})}


def python_file(path):
    """The functions and the file row of one Python file."""
    src = Path(path).read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    lines, code, funcs = src.splitlines(), code_lines(src), []

    def visit(node, prefix, in_class):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.", True)
            elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs.append({"name": prefix + child.name, "file": str(path)} | measure_function(child, lines, code, in_class))
                visit(child, f"{prefix}{child.name}.", False)
            else:
                visit(child, prefix, in_class)
    visit(tree, "", False)
    tests = [f for f in funcs if is_test_path(path) and f["name"].split(".")[-1].startswith("test")]
    return funcs, {"file": str(path), "lines": len(code), "tests": len(tests), "test_lines": sum(f["lines"] for f in tests)}


def python_adapter(paths):
    """Score Python files. Return the adapter JSON (a dict)."""
    out = {"functions": [], "files": [], "errors": []}
    for path in paths:
        try:
            funcs, row = python_file(path)
        except (OSError, UnicodeDecodeError, SyntaxError, ValueError, tokenize.TokenError) as e:
            out["errors"].append({"file": str(path), "error": f"{type(e).__name__}: {e}"})
            continue
        out["functions"] += funcs
        out["files"].append(row)
    return out


# ---- adapters, scope and git ----------------------------------------------------------------

def git(root, *args):
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if r.returncode:
        raise UsageError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def repo_root(start):
    r = subprocess.run(["git", "-C", str(start), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(r.stdout.strip()) if r.returncode == 0 else None


def load_config(root):
    p = Path(root) / ".codescore.json"
    if not p.exists():
        return {"adapters": {}, "exclude": []}
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        raise UsageError(f".codescore.json is not valid JSON: {e}")
    if not isinstance(cfg.get("adapters", {}), dict):
        raise UsageError('.codescore.json: "adapters" maps a file extension to a command, for example {".ts": "node ts.js"}')
    return {"adapters": cfg.get("adapters", {}), "exclude": list(cfg.get("exclude", []))}


def run_adapter(cmd, files, cwd):
    """Run an external adapter on files (absolute paths), in cwd. Return its JSON."""
    try:
        r = subprocess.run(shlex.split(cmd) + [str(f) for f in files], capture_output=True, text=True, cwd=cwd)
    except OSError as e:
        raise UsageError(f'adapter "{cmd}" did not start: {e}')
    if r.returncode:
        raise UsageError(f'adapter "{cmd}" failed with exit {r.returncode}: {r.stderr.strip()[:400]}')
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise UsageError(f'adapter "{cmd}" did not print JSON. It printed: {r.stdout[:200]!r}')
    for f in data.get("functions", []):
        missing = [k for k in ADAPTER_KEYS if k not in f]
        if missing:
            raise UsageError(f'adapter "{cmd}": function {f.get("name")!r} has no {", ".join(missing)}')
    return {"functions": data.get("functions", []), "files": data.get("files", []), "errors": data.get("errors", [])}


def repo_path(root, p):
    """A path that the user typed, as a path from the root of the repository."""
    path = Path(p).resolve()
    try:
        return str(path.relative_to(root)) or "."
    except ValueError:
        raise UsageError(f"{p} is outside the repository {root}")


def list_files(root, paths, exclude):
    """The files under each path: tracked and new files in a repository, else each file on disk."""
    if root is not None:
        spec = [repo_path(root, p) for p in paths or [Path.cwd()]]
        files = git(root, "ls-files", "--cached", "--others", "--exclude-standard", "--", *spec).splitlines()
    else:
        files = [str(x) for p in map(Path, paths or ["."]) for x in ([p] if p.is_file() else p.rglob("*")) if x.is_file()]
    return sorted(f for f in set(files) if f and not any(fnmatch.fnmatch(f, pat) for pat in exclude))


def changed(root, base):
    """The merge base with base, and each changed file with its changed lines (None means all lines)."""
    mb = git(root, "merge-base", base, "HEAD").strip()
    out, cur = {}, None
    for ln in git(root, "diff", "-U0", "--no-color", "--find-renames", mb, "--").splitlines():
        if ln.startswith("+++ "):
            cur = None if ln == "+++ /dev/null" else ln[6:] if ln.startswith("+++ b/") else ln[4:]
            if cur:
                out.setdefault(cur, set())
        elif ln.startswith("@@") and cur:
            m = re.search(r"\+(\d+)(?:,(\d+))?", ln)
            start, count = int(m.group(1)), int(m.group(2) or 1)
            out[cur].update(range(start, start + max(count, 1)))
    for f in git(root, "ls-files", "--others", "--exclude-standard").splitlines():
        out[f] = None
    return mb, out


def default_base(root):
    for ref in ("origin/HEAD", "origin/main", "origin/master", "main", "master"):
        if subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "-q", ref], capture_output=True).returncode == 0:
            return ref
    raise UsageError("no base branch found; give one, for example --changed origin/main")


def rel(path, base):
    try:
        return str(Path(path).resolve().relative_to(Path(base).resolve()))
    except ValueError:
        return str(path)


NOT_CODE = {".md", ".txt", ".rst", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".xml", ".csv",
            ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".pdf", ".lock", ".csproj", ".props", ".targets",
            ".sln", ".editorconfig", ".gitignore", ".gitattributes", ".license", ".html", ".css"}
BUNDLED = {".cs": "csharp.py"}     # adapters in ../adapters, used when .codescore.json maps no command
# A copy of this script beside the adapters, as pdlc/bin keeps it, finds each one as codescore_<name>.


def adapter_for(ext, cfg):
    if ext in cfg["adapters"]:
        return cfg["adapters"][ext]
    if ext == ".py":
        return "python"
    if ext in BUNDLED:
        here = Path(__file__).resolve().parent
        script = here.parent / "adapters" / BUNDLED[ext]
        if not script.exists():
            script = here / ("codescore_" + BUNDLED[ext])
        return f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}"
    return None


def score_files(files, src_dir, cfg, run_dir):
    """Score files (paths from src_dir) with the adapter of each extension. Adapters run in run_dir."""
    groups, unsupported = {}, {}
    for f in files:
        ext = Path(f).suffix
        cmd = adapter_for(ext, cfg)
        if cmd:
            groups.setdefault(cmd, []).append(Path(src_dir, f).resolve())
        elif ext and ext.lower() not in NOT_CODE:
            unsupported[ext] = unsupported.get(ext, 0) + 1
    data = {"functions": [], "files": [], "errors": []}
    for cmd, group in groups.items():
        part = python_adapter(group) if cmd == "python" else run_adapter(cmd, group, run_dir)
        for key in data:
            for row in part[key]:
                row["file"] = rel(row["file"], src_dir)
            data[key] += part[key]
    link_calls(data["functions"])
    for fr in data["files"]:
        fr["functions"] = sum(1 for fn in data["functions"] if fn["file"] == fr["file"])
    return data["functions"], data["files"], data["errors"], unsupported


def short(name):
    return name.rsplit(".", 1)[-1]


def prefixes(name):
    """The enclosing scopes of a qualified name: `A.b.c` gives `A.b` and `A`."""
    parts = name.split(".")[:-1]
    return {".".join(parts[:i]) for i in range(1, len(parts) + 1)}


def parent(name):
    return name.rpartition(".")[0]


def resolve(call, caller, index):
    """The scored functions that a call can reach (references/adapters.md, "Calls")."""
    recv, _, name = call.rpartition(".")
    if call.startswith("."):
        return set()
    if recv and recv not in SELF_NAMES:
        return {i for i, f in index.get(name, [])
                if f["name"] == call or (f["name"] == name and Path(f["file"]).stem == recv)}
    scopes = prefixes(caller["name"]) | ({""} if not recv else set())
    near = [(i, f) for i, f in index.get(name, []) if f["file"] == caller["file"] and parent(f["name"]) in scopes]
    if near:
        depth = (max if not recv else min)(f["name"].count(".") for _, f in near)
        return {i for i, f in near if f["name"].count(".") == depth}
    top = {i for i, f in index.get(name, []) if "." not in f["name"]}
    return top if not recv and len(top) == 1 else set()    # another file: only a unique name links


def link_calls(funcs):
    """Fan-in, fan-out, and +1 cognitive for each function on a call cycle."""
    index = {}
    for i, f in enumerate(funcs):
        index.setdefault(short(f["name"]), []).append((i, f))
    edges = {i: set() for i in range(len(funcs))}
    for i, f in enumerate(funcs):
        own = set()
        for c in f["calls"]:
            reach = resolve(c, f, index)
            edges[i] |= reach
            if i in reach:
                own.add(c)
        f["fan_out"] = len(set(f["calls"]) - own)
    callers = {i: set() for i in edges}
    for i, outs in edges.items():
        for j in outs - {i}:
            callers[j].add(i)
    for i, f in enumerate(funcs):
        f["fan_in"] = len(callers[i])
    for i in in_cycles(edges):
        funcs[i]["cognitive"] += 1
        funcs[i]["recursive"] = True


def in_cycles(edges):
    """The nodes on a cycle: Tarjan's strongly connected components, without recursion."""
    index, low, on, stack, out = {}, {}, set(), [], set()
    for root in edges:
        if root in index:
            continue
        work = [(root, iter(edges[root]))]
        index[root] = low[root] = len(index)
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            w = next(it, None)
            if w is None:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[v])
                if low[v] == index[v]:
                    comp = stack[stack.index(v):]
                    del stack[stack.index(v):]
                    on.difference_update(comp)
                    if len(comp) > 1 or v in edges[v]:
                        out.update(comp)
            elif w not in index:
                index[w] = low[w] = len(index)
                stack.append(w)
                on.add(w)
                work.append((w, iter(edges[w])))
            elif w in on:
                low[v] = min(low[v], index[w])
    return out


def score_at(root, commit, files, cfg):
    """Score files as they were at commit, from a temporary folder. Adapters still run in root."""
    with tempfile.TemporaryDirectory() as tmp:
        present = []
        for f in files:
            r = subprocess.run(["git", "-C", str(root), "show", f"{commit}:{f}"], capture_output=True)
            if r.returncode == 0:
                dest = Path(tmp, f)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(r.stdout)
                present.append(f)
        return score_files(present, tmp, cfg, root)


# ---- comparison and limits ------------------------------------------------------------------

def compare(before, after, metrics):
    """Join the functions by (file, name). Each row: status, after, before."""
    old = {(f["file"], f["name"]): f for f in before}
    rows = []
    for f in after:
        b = old.pop((f["file"], f["name"]), None)
        rows.append({"status": status(b, f, metrics), "after": f, "before": b})
    return rows + [{"status": "removed", "after": None, "before": b} for b in old.values()]


def status(b, f, metrics):
    if b is None:
        return "new"
    worse = any(f[m] > b[m] for m in metrics)
    better = any(f[m] < b[m] for m in metrics)
    return {(True, False): "worse", (False, True): "better", (True, True): "mixed"}.get((worse, better), "same")


def parse_limits(text):
    limits = {}
    for part in filter(None, (p.strip() for p in (text or "").split(","))):
        m = re.fullmatch(r"([a-z_]+)\s*>\s*(\d+)", part)
        if not m or m.group(1) not in METRICS:
            raise UsageError(f'--fail-on "{part}": write METRIC>N, for example cognitive>15. Metrics: {", ".join(METRICS)}')
        limits[m.group(1)] = int(m.group(2))
    return limits


def breaches(scoped, rows, limits):
    """Each function over a limit. With a comparison, only a new function or a rise counts."""
    before = {id(r["after"]): r["before"] for r in rows or []}
    out = []
    for f in scoped:
        b = before.get(id(f))
        for m, lim in limits.items():
            if f[m] > lim and (rows is None or b is None or f[m] > b[m]):
                out.append({"name": f["name"], "file": f["file"], "line": f["line"], "metric": m, "value": f[m], "limit": lim})
    return out


# ---- reports --------------------------------------------------------------------------------

def num(v):
    if isinstance(v, float):
        return f"{v:,.1f}" if abs(v) < 1000 else f"{v:,.0f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def text_table(heads, rows, right):
    widths = [max([len(str(h))] + [len(str(r[i])) for r in rows]) for i, h in enumerate(heads)]

    def line(cells):
        return "  ".join(str(c).rjust(w) if i in right else str(c).ljust(w)
                         for i, (c, w) in enumerate(zip(cells, widths))).rstrip()
    return "\n".join([line(heads)] + [line(r) for r in rows])


def md_table(heads, rows):
    esc = lambda c: str(c).replace("|", "\\|")
    return "\n".join(["| " + " | ".join(map(esc, heads)) + " |", "|" + "---|" * len(heads)]
                     + ["| " + " | ".join(map(esc, r)) + " |" for r in rows])


def plural(n, word):
    return f"{n:,} {word}" + ("" if n == 1 else "s")


def where(f):
    return f'{f["file"]}:{f["line"]}'


def summary_view(ctx):
    funcs, files = ctx["scoped"], ctx["files"]
    head = " · ".join([f'{plural(len(funcs), "function")} in {plural(len(files), "file")}',
                       plural(sum(f["lines"] for f in files), "code line"), plural(sum(f["tests"] for f in files), "test")])
    rows = []
    for m in ctx["metrics"]:
        vals = [f[m] for f in funcs]
        if vals:
            worst = max(funcs, key=lambda f: f[m])
            rows.append([m, "-" if m in NOT_ADDITIVE else num(sum(vals)), num(sum(vals) / len(vals)), num(max(vals)),
                         worst["name"], where(worst)])
    return head, ["metric", "total", "avg", "max", "worst", "location"], rows, {1, 2, 3}


def functions_view(ctx):
    key, metrics = ctx["metrics"][0], ctx["metrics"]
    rows = sorted(ctx["scoped"], key=lambda f: (-f[key], f["file"], f["line"]))
    cut = ctx["limit"] is not None and len(rows) > ctx["limit"]
    head = f"Functions, worst {key} first" + (f" ({TOP} of {len(rows)}; --all shows each)" if cut else "")
    body = [[num(f[m]) for m in metrics] + [f["name"], where(f)] for f in rows[:ctx["limit"]]]
    return head, metrics + ["function", "location"], body, set(range(len(metrics)))


def files_view(ctx):
    key = ctx["metrics"][0]
    worst = {}
    for f in ctx["scoped"]:
        worst[f["file"]] = max(worst.get(f["file"], 0), f[key])
    rows = sorted(ctx["files"], key=lambda r: (-worst.get(r["file"], 0), r["file"]))
    body = [[num(r[m]) for m in FILE_METRICS] + [num(worst.get(r["file"], 0)), r["file"]] for r in rows[:ctx["limit"]]]
    return f"Files, worst {key} first", FILE_METRICS + [f"max {key}", "file"], body, set(range(len(FILE_METRICS) + 1))


def compare_view(ctx):
    metrics = ctx["metrics"]
    rows = sorted((r for r in ctx["compare"] if r["status"] != "same"), key=lambda r: STATUS_ORDER.index(r["status"]))
    counts = [f'{sum(1 for r in ctx["compare"] if r["status"] == s)} {s}' for s in STATUS_ORDER]
    head = ", ".join(c for c in counts if not c.startswith("0 ")) or "no functions in scope"

    def cell(r, m):
        a, b = r["after"], r["before"]
        if a is None or b is None:
            return f"{num(b[m])} → -" if a is None else num(a[m])
        return num(a[m]) if a[m] == b[m] else f"{num(b[m])} → {num(a[m])}"
    body = [[r["status"], (r["after"] or r["before"])["name"]] + [cell(r, m) for m in metrics]
            + [where(r["after"] or r["before"])] for r in rows[:ctx["limit"]]]
    return head, ["status", "function"] + metrics + ["location"], body, set(range(2, 2 + len(metrics)))


VIEWS = {"summary": summary_view, "functions": functions_view, "files": files_view, "compare": compare_view}


def render(ctx, fmt):
    md = fmt == "md"
    head, heads, rows, right = VIEWS[ctx["view"]](ctx)
    out = [("### " if md else "") + f'codescore · {ctx["scope"]}', head]
    if rows:
        out.append(md_table(heads, rows) if md else text_table(heads, rows, right))
    if ctx["unsupported"]:
        top = sorted(ctx["unsupported"].items(), key=lambda kv: -kv[1])[:6]
        out.append("not scored, no adapter: " + ", ".join(f"{n} {ext}" for ext, n in top)
                   + " (build one: references/adapters.md)")
    out += [f'not parsed: {e["file"]}: {e["error"]}' for e in ctx["errors"][:5]]
    out += [f'over limit: {b["name"]} {b["metric"]} {b["value"]} > {b["limit"]} ({b["file"]}:{b["line"]})'
            for b in ctx["breaches"]]
    out.append(NOTE)
    return ("\n\n" if md else "\n").join(out)


def to_json(ctx):
    keep = ["scope", "view", "metrics", "unsupported", "errors", "breaches", "files"]
    out = {k: ctx[k] for k in keep} | {"functions": ctx["scoped"]}
    if ctx["compare"] is not None:
        out["compare"] = ctx["compare"]
    return json.dumps(out, indent=2)


# ---- commands -------------------------------------------------------------------------------

def scope_of(args, root, cfg):
    """The files to score, the changed lines (or None), the base commit, and a scope label."""
    base_ref = args.compare if args.compare is not None else args.changed
    files = list_files(root, args.paths, cfg["exclude"])
    if base_ref is None:
        return files, None, None, " ".join(args.paths) if args.paths else "whole program"
    if root is None:
        raise UsageError("--changed and --compare need a git repository")
    base_ref = base_ref or default_base(root)
    commit, lines = changed(root, base_ref)
    files = [f for f in files if f in lines]
    return files, lines, commit, f"changed since {base_ref} ({commit[:7]}), {plural(len(files), 'file')}"


def touches(f, lines):
    if f["file"] not in lines:
        return False
    span = lines[f["file"]]
    return span is None or bool(span & set(range(f["line"], f["end_line"] + 1)))


def cmd_score(args):
    root = repo_root(Path.cwd())
    base_dir = root or Path.cwd()
    cfg = load_config(base_dir)
    metrics = [m.strip() for m in args.metrics.split(",")] if args.metrics else METRICS
    bad = [m for m in metrics if m not in METRICS]
    if bad:
        raise UsageError(f'unknown metric {", ".join(bad)}. Metrics: {", ".join(METRICS)}')
    limits = parse_limits(args.fail_on)
    files, lines, commit, scope = scope_of(args, root, cfg)
    funcs, filerows, errors, unsupported = score_files(files, base_dir, cfg, base_dir)
    scoped = funcs if lines is None else [f for f in funcs if touches(f, lines)]
    rows = None
    if args.compare is not None:
        before = score_at(root, commit, files, cfg)[0]
        touched = {id(f) for f in scoped}
        rows = [r for r in compare(before, funcs, metrics) if r["after"] is None or id(r["after"]) in touched]
    view = "compare" if rows is not None else "files" if args.files else \
        "functions" if args.functions or lines is not None else "summary"
    ctx = {"scope": scope, "view": view, "metrics": metrics, "files": filerows, "scoped": scoped, "compare": rows,
           "unsupported": unsupported, "errors": errors, "breaches": breaches(scoped, rows, limits),
           "limit": None if args.all else TOP}
    print(to_json(ctx) if args.format == "json" else render(ctx, args.format))
    return 1 if ctx["breaches"] else 0


def cmd_conform(args):
    """Run an adapter on a fixture folder and compare its output with expected.json."""
    fx = Path(args.fixtures)
    exp_path = fx / "expected.json"
    if not exp_path.exists():
        raise UsageError(f"{exp_path} not found. It maps each fixture file to its functions and their expected metrics")
    expected = json.loads(exp_path.read_text(encoding="utf-8"))
    paths = [(fx / f).resolve() for f in sorted(expected)]
    data = python_adapter(paths) if args.adapter == "python" else run_adapter(args.adapter, paths, Path.cwd())
    got = {(rel(f["file"], fx), f["name"]): f for f in data["functions"]}
    problems, checked = [f'{e["file"]}: not parsed: {e["error"]}' for e in data["errors"]], 0
    for file, fns in expected.items():
        for name, want in fns.items():
            f = got.get((file, name))
            if f is None:
                problems.append(f"{file}: no function {name!r} in the adapter output")
                continue
            for m, v in want.items():
                checked += 1
                if f.get(m) != v:
                    problems.append(f"{file}: {name} {m} is {f.get(m)}, expected {v}")
    for p in problems:
        print("conform error: " + p)
    print(f"conform {'ok' if not problems else 'failed'} · {checked} values checked · {len(problems)} problems")
    return 1 if problems else 0


def parser():
    ap = argparse.ArgumentParser(prog="codescore", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("score", help="score the whole program, some paths, or the changes since a base")
    s.add_argument("paths", nargs="*", help="files or folders (default: the current folder)")
    base = s.add_mutually_exclusive_group()
    base.add_argument("--changed", nargs="?", const="", metavar="BASE", help="only the functions changed since BASE")
    base.add_argument("--compare", nargs="?", const="", metavar="BASE", help="as --changed, with each function before and after")
    view = s.add_mutually_exclusive_group()
    view.add_argument("--files", action="store_true", help="one row for each file")
    view.add_argument("--functions", action="store_true", help="one row for each function")
    s.add_argument("--metrics", help="comma-separated; rows sort worst first by the first one")
    s.add_argument("--all", action="store_true", help=f"every row, not the worst {TOP}")
    s.add_argument("--format", choices=["table", "json", "md"], default="table")
    s.add_argument("--fail-on", help='exit 1 when a function in scope is over a limit, e.g. "cognitive>15,nesting>4"')
    c = sub.add_parser("conform", help="check an adapter against fixtures with expected metrics")
    c.add_argument("--adapter", required=True, help='the adapter command, or "python" for the built-in one')
    c.add_argument("fixtures")
    sub.add_parser("explain", help="print the metric rules")
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.cmd == "score":
            return cmd_score(args)
        if args.cmd == "conform":
            return cmd_conform(args)
        print((Path(__file__).resolve().parent.parent / "references" / "metrics.md").read_text(encoding="utf-8"))
        return 0
    except UsageError as e:
        print(f"codescore error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
