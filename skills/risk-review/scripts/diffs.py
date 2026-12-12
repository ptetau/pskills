#!/usr/bin/env python3
"""Parse a unified diff (the output of `git diff BASE...HEAD`) for the risk-review scripts."""

import re

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class FileDiff:
    """One file of a diff. `old` and `new` map a line number to its text, for changed lines only."""

    def __init__(self, path):
        self.path = path
        self.old_path = None
        self.status = "modified"          # added, deleted, renamed, modified
        self.binary = False
        self.old = {}                      # removed lines: old line number -> text
        self.new = {}                      # added lines: new line number -> text
        self.old_ranges = []               # (first, last) of each hunk on the old side
        self.new_ranges = []               # (first, last) of each hunk on the new side

    @property
    def changed(self):
        return len(self.old) + len(self.new)

    def in_hunk(self, line, side):
        ranges = self.old_ranges if side == "old" else self.new_ranges
        return any(first <= line <= last for first, last in ranges)


def _unquote(path):
    if path.startswith('"') and path.endswith('"'):
        path = path[1:-1].encode("latin-1", "backslashreplace").decode("unicode_escape")
        path = path.encode("latin-1").decode("utf-8", "replace")
    return path


def parse(text):
    """Return {path: FileDiff} in the order of the diff. A deleted file keeps its old path."""
    files, cur, old_no, new_no, in_hunk = {}, None, 0, 0, False
    for line in text.split("\n"):
        if line.startswith("diff --git "):
            m = re.match(r'diff --git (?:"a/(.+?)"|a/(.+?)) (?:"b/(.+)"|b/(.+))$', line)
            path = _unquote((m.group(3) or m.group(4))) if m else line.split(" b/", 1)[-1]
            cur = FileDiff(path)
            if m:
                cur.old_path = _unquote(m.group(1) or m.group(2))
            files[path] = cur
            in_hunk = False
            continue
        if cur is None:
            continue
        if not in_hunk or line.startswith("@@"):
            m = HUNK.match(line)
            if m:
                old_no, old_len = int(m.group(1)), int(m.group(2) or 1)
                new_no, new_len = int(m.group(3)), int(m.group(4) or 1)
                if old_len:
                    cur.old_ranges.append((old_no, old_no + old_len - 1))
                if new_len:
                    cur.new_ranges.append((new_no, new_no + new_len - 1))
                in_hunk = True
            elif line.startswith("new file mode"):
                cur.status = "added"
            elif line.startswith("deleted file mode"):
                cur.status = "deleted"
            elif line.startswith("rename from "):
                cur.status, cur.old_path = "renamed", _unquote(line[len("rename from "):])
            elif line.startswith(("Binary files ", "GIT binary patch")):
                cur.binary = True
            continue
        if line.startswith("+"):
            cur.new[new_no] = line[1:]
            new_no += 1
        elif line.startswith("-"):
            cur.old[old_no] = line[1:]
            old_no += 1
        elif line.startswith(" ") or line == "":
            old_no += 1
            new_no += 1
        # a line that starts with a backslash ("\ No newline at end of file") has no number
    return files


def read(path):
    with open(path, encoding="utf-8", errors="replace") as handle:
        return parse(handle.read())
