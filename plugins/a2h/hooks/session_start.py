#!/usr/bin/env python3
"""A2H session-start hook. Claude Code runs this hook at the start of each session.

The hook prints one JSON object. Its "additionalContext" holds the A2H protocol and the
learned preferences of the user, so that each session obeys the protocol. In the protocol,
the hook writes the real folder of the plugin in place of ${CLAUDE_PLUGIN_ROOT}.

The learned preferences are in ~/.a2h/overrides.md (A2H_HOME overrides ~/.a2h). If that
file does not exist, the hook makes it from the seed file of the plugin.

The hook never blocks. It always exits 0. If it cannot read the protocol, it prints nothing.
"""
import json
import os
import shutil
import sys
from pathlib import Path

TOKEN = "${CLAUDE_PLUGIN_ROOT}"


def plugin_root():
    return Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)


def a2h_home():
    return Path(os.environ.get("A2H_HOME") or Path.home() / ".a2h")


def overrides(root, home):
    """The text of the overrides file. Make the file from the seed if it does not exist."""
    path = home / "overrides.md"
    try:
        if not path.exists():
            home.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / "overrides.md", path)
        return path.read_text(encoding="utf-8")
    except OSError:
        try:
            return (root / "overrides.md").read_text(encoding="utf-8")
        except OSError:
            return ""


def context(root, home):
    protocol = (root / "PROTOCOL.md").read_text(encoding="utf-8").replace(TOKEN, str(root))
    parts = [protocol.rstrip()]
    learned = overrides(root, home).strip()
    if learned:
        parts.append("The learned preferences below come from %s. Obey them as part of the protocol.\n\n%s"
                     % (home / "overrides.md", learned))
    return "\n\n---\n\n".join(parts) + "\n"


def main():
    try:
        sys.stdin.read()
    except Exception:
        pass
    try:
        text = context(plugin_root(), a2h_home())
    except OSError:
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
