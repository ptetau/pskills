#!/usr/bin/env python3
"""codescore adapter for C#, on the tree-sitter C# parser.

Usage: csharp.py FILE...   prints the adapter JSON (references/adapters.md) on stdout.
Needs: pip install tree-sitter tree-sitter-c-sharp

The rules are the ones of references/metrics.md, as the built-in Python adapter applies them.
C# details: `else if` is flat; `??` and `?.` count for cyclomatic only; a `switch` statement or
expression counts once for cognitive; a lambda adds nesting, and a local function is its own row.
"""
import json
import sys
from pathlib import Path

try:
    import tree_sitter as ts
    import tree_sitter_c_sharp as tcs
except ImportError:
    print("codescore C# adapter: run `pip install tree-sitter tree-sitter-c-sharp`", file=sys.stderr)
    sys.exit(3)

PARSER = ts.Parser(ts.Language(tcs.language()))

TYPES = {"class_declaration", "struct_declaration", "record_declaration", "interface_declaration",
         "record_struct_declaration", "enum_declaration"}
FUNCS = {"method_declaration", "constructor_declaration", "destructor_declaration", "operator_declaration",
         "conversion_operator_declaration", "local_function_statement"}
LAMBDAS = {"lambda_expression", "anonymous_method_expression"}
LOOPS = {"for_statement", "foreach_statement", "while_statement", "do_statement"}
SWITCHES = {"switch_statement", "switch_expression"}
EXITS = {"return_statement", "throw_statement", "throw_expression"}
TEST_ATTRS = {"Fact", "Theory", "Test", "TestMethod", "TestCase", "Property"}


def text(node):
    return node.text.decode("utf-8", "replace")


def op(node):
    """The operator of a binary expression."""
    o = node.child_by_field_name("operator")
    return text(o) if o is not None else None


def is_bool_op(node):
    return node.type == "binary_expression" and op(node) in ("&&", "||")


def walk(node, enter_lambdas=True):
    """Each node under node in one function: never into a local function or a type."""
    stack = list(node.children)
    while stack:
        cur = stack.pop()
        if cur.type in FUNCS or cur.type in TYPES or (not enter_lambdas and cur.type in LAMBDAS):
            continue
        yield cur
        stack.extend(cur.children)


def bool_ops(node):
    return 0 if node is None else sum(1 for n in [node, *walk(node)] if is_bool_op(n))


def decisions(n):
    """Cyclomatic decision points in one node."""
    if n.type in ("if_statement", "catch_clause", "conditional_expression", "conditional_access_expression") \
            or n.type in LOOPS or n.type == "when_clause":
        return 1
    if n.type == "binary_expression":
        return 1 if op(n) in ("&&", "||", "??") else 0
    if n.type == "switch_body":
        return max(0, sum(1 for c in n.children if c.type == "switch_section") - 1)
    if n.type == "switch_expression":
        return max(0, sum(1 for c in n.children if c.type == "switch_expression_arm") - 1)
    return 0


class Cognitive:
    """Cognitive complexity and the deepest nesting of one function body (Sonar rules)."""

    def __init__(self):
        self.score = 0
        self.depth = 0

    def visit(self, node, nest):
        t = node.type
        if t in FUNCS or t in TYPES:
            return
        if t == "if_statement":
            return self.if_chain(node, nest, is_else_if=False)
        if t in LOOPS or t in SWITCHES or t == "conditional_expression":
            self.score += 1 + nest
            return self.nested(node, nest)
        if t == "catch_clause":
            self.score += 1 + nest
            return self.nested(node, nest)
        if t in LAMBDAS:
            return self.nested(node, nest)
        if is_bool_op(node):
            parent = node.parent
            if not (parent is not None and parent.type == "binary_expression" and op(parent) == op(node)):
                self.score += 1
        for c in node.children:
            self.visit(c, nest)

    def nested(self, node, nest):
        """Visit the children of a structure: its condition at nest, its body at nest + 1."""
        self.depth = max(self.depth, nest + 1)
        cond = node.child_by_field_name("condition")
        for c in node.children:
            self.visit(c, nest if c == cond else nest + 1)

    def if_chain(self, node, nest, is_else_if):
        self.score += 1 if is_else_if else 1 + nest
        self.depth = max(self.depth, nest + 1)
        self.visit(node.child_by_field_name("condition"), nest)
        self.visit(node.child_by_field_name("consequence"), nest + 1)
        alt = node.child_by_field_name("alternative")
        if alt is None:
            return
        if alt.type == "if_statement":
            return self.if_chain(alt, nest, is_else_if=True)
        self.score += 1
        self.visit(alt, nest + 1)


def statements(node):
    """The statements of a block, or the one statement of a body without braces."""
    if node is None:
        return []
    if node.type == "block":
        return [c for c in node.named_children if c.type != "comment"]
    return [node]


def npath(stmts):
    total = 1
    for s in stmts:
        total *= npath_stmt(s)
    return total


def npath_stmt(s):
    t = s.type
    if t == "block":
        return npath(statements(s))
    if t == "if_statement":
        alt = s.child_by_field_name("alternative")
        return (npath(statements(s.child_by_field_name("consequence"))) + (npath(statements(alt)) if alt else 1)
                + bool_ops(s.child_by_field_name("condition")))
    if t in LOOPS:
        return npath(statements(s.child_by_field_name("body"))) + 1 + bool_ops(s.child_by_field_name("condition"))
    if t == "try_statement":
        body = npath(statements(s.child_by_field_name("body")))
        catches = sum(npath(statements(c.child_by_field_name("body"))) for c in s.children if c.type == "catch_clause")
        fin = [c for c in s.children if c.type == "finally_clause"]
        return (body + catches) * (npath(statements(fin[0].named_children[-1])) if fin else 1)
    if t == "switch_statement":
        return npath_switch(s)
    if t in FUNCS:
        return 1
    total = 1
    for n in walk(s):
        if n.type == "conditional_expression":
            total *= 2 + bool_ops(n.child_by_field_name("condition"))
    return total


def npath_switch(s):
    body = s.child_by_field_name("body")
    sections = [c for c in body.children if c.type == "switch_section"] if body else []
    paths, catch_all = 0, False
    for sec in sections:
        labels = [c for c in sec.named_children if c.type in ("constant_pattern", "default_switch_label")
                  or c.type.endswith("pattern") or c.type.endswith("label")]
        catch_all |= any(c.type in ("default_switch_label", "discard") for c in labels) or \
            any(text(c) == "default" for c in sec.children if not c.is_named)
        paths += npath([c for c in sec.named_children if c.type.endswith("statement") or c.type == "block"])
    return paths + (0 if catch_all else 1)


def call_name(inv):
    f = inv.child_by_field_name("function")
    if f is None:
        return None
    if f.type == "identifier":
        return text(f)
    if f.type == "generic_name":
        return text(f.named_children[0])
    if f.type == "member_access_expression":
        name = f.child_by_field_name("name")
        name = text(name.named_children[0]) if name.type == "generic_name" else text(name)
        recv = f.child_by_field_name("expression")
        if recv is None or recv.type == "this_expression" or text(recv) == "this":
            return f"this.{name}"
        return f"{text(recv)}.{name}" if recv.type == "identifier" else f".{name}"
    if f.type == "conditional_access_expression":
        binding = [c for c in f.named_children if c.type == "member_binding_expression"]
        return f".{text(binding[0].named_children[-1])}" if binding else None
    return None


def body_of(node):
    b = node.child_by_field_name("body")
    if b is not None:
        return b
    arrow = [c for c in node.named_children if c.type == "arrow_expression_clause"]
    return arrow[0] if arrow else None


def name_of(node):
    if node.type == "operator_declaration":
        o = node.child_by_field_name("operator")
        return "operator" + (text(o) if o is not None else "")
    if node.type == "conversion_operator_declaration":
        return "operator " + text(node.child_by_field_name("type"))
    if node.type == "destructor_declaration":
        return "~" + text(node.child_by_field_name("name"))
    return text(node.child_by_field_name("name"))


def attributes(node):
    return {text(n.child_by_field_name("name")).split(".")[-1].removesuffix("Attribute")
            for lst in node.children if lst.type == "attribute_list"
            for n in lst.named_children if n.type == "attribute"}


def measure(node, name, path, code):
    body = body_of(node)
    cog = Cognitive()
    if body is not None:
        cog.visit(body, 0)
    nodes = list(walk(body)) if body is not None else []
    params = node.child_by_field_name("parameters")
    start, end = node.start_point[0] + 1, node.end_point[0] + 1
    return {"name": name, "file": str(path), "line": start, "end_line": end,
            "lines": sum(1 for i in range(start, end + 1) if i in code),
            "params": sum(1 for c in params.named_children if c.type == "parameter") if params else 0,
            "cyclomatic": 1 + sum(decisions(n) for n in nodes), "cognitive": cog.score, "nesting": cog.depth,
            "npath": npath(statements(body)) if body is not None and body.type == "block" else npath_stmt(body) if body else 1,
            "exits": 1 + sum(1 for n in (walk(body, enter_lambdas=False) if body is not None else []) if n.type in EXITS),
            "calls": sorted({c for n in nodes if n.type == "invocation_expression" for c in [call_name(n)] if c})}


def error_lines(root):
    """The lines that a syntax error covers. tree-sitter recovers from an error and parses the rest."""
    out, stack = set(), [root]
    while stack:
        n = stack.pop()
        if n.type == "ERROR" or n.is_missing:
            out.update(range(n.start_point[0] + 1, n.end_point[0] + 2))
        elif n.has_error:
            stack.extend(n.children)
    return out


def code_lines(root):
    out = set()
    stack = [root]
    while stack:
        n = stack.pop()
        if n.type == "comment":
            continue
        if n.child_count == 0:
            out.update(range(n.start_point[0] + 1, n.end_point[0] + 2))
        stack.extend(n.children)
    return out


def score_file(path):
    src = Path(path).read_bytes()
    tree = PARSER.parse(src)
    bad = error_lines(tree.root_node)
    if len(bad) > max(1, 0.05 * (src.count(b"\n") + 1)):     # a gap in the grammar spoils a few lines, not 5%
        raise SyntaxError(f"syntax errors on {len(bad)} lines, from line {min(bad)}")
    code, funcs, tests = code_lines(tree.root_node), [], []

    def visit(node, prefix):
        for c in node.named_children:
            if c.type in TYPES:
                visit(c, f"{prefix}{name_of(c)}.")
            elif c.type in FUNCS:
                row = measure(c, prefix + name_of(c), path, code)
                funcs.append(row)
                if attributes(c) & TEST_ATTRS:
                    tests.append(row)
                visit(c, f"{prefix}{name_of(c)}.")
            elif c.type in ("property_declaration", "indexer_declaration"):
                visit_property(c, prefix)
            else:
                visit(c, prefix)

    def visit_property(prop, prefix):
        pname = "this[]" if prop.type == "indexer_declaration" else name_of(prop)
        arrow = [c for c in prop.named_children if c.type == "arrow_expression_clause"]
        if arrow:
            funcs.append(measure(prop, prefix + pname, path, code))
        accessors = prop.child_by_field_name("accessors")
        for acc in accessors.named_children if accessors else []:
            if acc.type == "accessor_declaration" and body_of(acc) is not None:
                kind = text(acc.child_by_field_name("name")) if acc.child_by_field_name("name") else "get"
                funcs.append(measure(acc, f"{prefix}{pname}.{kind}", path, code))

    visit(tree.root_node, "")
    return funcs, {"file": str(path), "lines": len(code), "tests": len(tests), "test_lines": sum(t["lines"] for t in tests)}


def main(paths):
    out = {"functions": [], "files": [], "errors": []}
    for p in paths:
        try:
            funcs, row = score_file(p)
        except (OSError, SyntaxError, ValueError) as e:
            out["errors"].append({"file": p, "error": f"{type(e).__name__}: {e}"})
            continue
        out["functions"] += funcs
        out["files"].append(row)
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
