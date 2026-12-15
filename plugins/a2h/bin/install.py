#!/usr/bin/env python3
"""Install the A2H kit for coding agents that do not use the Claude Code plugin.

Claude Code and Claude Cowork use the plugin (a2h@pskills). This script is for the other
agents: Codex, Gemini CLI, Antigravity, opencode, GitHub Copilot, and Cursor. It also puts
the kit into one repository, for any agent that reads AGENTS.md.

Global install (no --workspace):
  - Copies the kit to ~/.a2h: PROTOCOL.md, templates/, and the seed overrides.md (only if
    ~/.a2h/overrides.md does not exist).
  - For each agent whose home folder exists, adds an A2H block to the instruction file of
    the agent, and copies the skills (as a2h-plan, a2h-review, ...) to its skill folders.
  - With --claude, also adds "@~/.a2h/PROTOCOL.md" to ~/.claude/CLAUDE.md and copies the
    skills to ~/.claude/skills. Use this only if you do not use the plugin.

Workspace install (--workspace DIR):
  - Copies the kit to DIR/.a2h, adds an A2H block to DIR/AGENTS.md, and copies the skills
    to DIR/.agents/skills.

The A2H block is the text between "<!-- a2h:start -->" and "<!-- a2h:end -->". The script
replaces only that block, so the other text of each file stays. --uninstall removes the
blocks, the a2h-* skill folders, and the kit. It keeps ~/.a2h/overrides.md.

Usage: install.py [--workspace DIR] [--claude] [--uninstall] [--home DIR]
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
TOKEN = "${CLAUDE_PLUGIN_ROOT}"
START, END = "<!-- a2h:start -->", "<!-- a2h:end -->"
BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.S)

# (home folder of the agent, instruction file, skill folders), relative to the user's home.
AGENTS = [
    (".codex", ".codex/AGENTS.md", [".codex/skills"]),
    (".config/opencode", ".config/opencode/AGENTS.md", [".config/opencode/skills"]),
    (".gemini", ".gemini/GEMINI.md", [".gemini/skills", ".gemini/config/skills",
                                      ".gemini/antigravity/skills", ".gemini/antigravity-cli/skills"]),
    (".copilot", ".copilot/copilot-instructions.md", []),
    (".cursor", None, [".cursor/skills"]),
]


def render(text, kit_path):
    """Write the kit path in place of the plugin token, and the plain skill names."""
    text = text.replace(TOKEN, kit_path)
    return re.sub(r"/a2h:(plan|review|debug|learn|lang|edit)\b", r"/a2h-\1", text)


def skill_names():
    return sorted(p.parent.name for p in (KIT / "skills").glob("*/SKILL.md"))


def write_kit(dest, kit_path):
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "PROTOCOL.md").write_text(render((KIT / "PROTOCOL.md").read_text(), kit_path))
    shutil.copytree(KIT / "templates", dest / "templates", dirs_exist_ok=True)
    shutil.copytree(KIT / "editor", dest / "editor", dirs_exist_ok=True)
    if not (dest / "overrides.md").exists():
        shutil.copyfile(KIT / "overrides.md", dest / "overrides.md")


def write_skills(folder, kit_path):
    for name in skill_names():
        text = (KIT / "skills" / name / "SKILL.md").read_text()
        text = re.sub(r"^name: %s$" % name, "name: a2h-" + name, text, count=1, flags=re.M)
        out = folder / ("a2h-" + name)
        out.mkdir(parents=True, exist_ok=True)
        (out / "SKILL.md").write_text(render(text, kit_path))


def remove_skills(folder):
    for name in skill_names():
        shutil.rmtree(folder / ("a2h-" + name), ignore_errors=True)


def set_block(path, body):
    """Put body between the markers in path. Keep all other text. Make the file if needed."""
    old = path.read_text() if path.exists() else ""
    block = "%s\n%s\n%s\n" % (START, body.rstrip(), END)
    if BLOCK.search(old):
        new = BLOCK.sub(lambda m: block, old, count=1)
    else:
        new = old + ("\n" if old and not old.endswith("\n") else "") + ("\n" if old else "") + block
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new)


def clear_block(path):
    if not path.exists():
        return
    old = path.read_text()
    new = BLOCK.sub("", old)
    if new != old:
        new = new.rstrip("\n") + "\n" if new.strip() else ""
        if new:
            path.write_text(new)
        else:
            path.unlink()


def inline_protocol(kit_path):
    return render((KIT / "PROTOCOL.md").read_text(), kit_path)


def install_global(home, claude):
    kit = home / ".a2h"
    write_kit(kit, "~/.a2h")
    done = ["kit: %s" % kit]
    for folder, rules, skill_dirs in AGENTS:
        if not (home / folder).is_dir():
            continue
        if rules:
            set_block(home / rules, inline_protocol("~/.a2h"))
        for d in skill_dirs:
            write_skills(home / d, "~/.a2h")
        done.append("agent: %s" % folder)
    if claude:
        set_block(home / ".claude/CLAUDE.md", "@~/.a2h/PROTOCOL.md\n@~/.a2h/overrides.md")
        write_skills(home / ".claude/skills", "~/.a2h")
        done.append("agent: .claude")
    return done


def uninstall_global(home):
    for folder, rules, skill_dirs in AGENTS + [(".claude", ".claude/CLAUDE.md", [".claude/skills"])]:
        if rules:
            clear_block(home / rules)
        for d in skill_dirs:
            remove_skills(home / d)
    kit = home / ".a2h"
    (kit / "PROTOCOL.md").unlink(missing_ok=True)
    shutil.rmtree(kit / "templates", ignore_errors=True)
    return ["removed; kept %s" % (kit / "overrides.md")]


def install_workspace(ws):
    write_kit(ws / ".a2h", ".a2h")
    (ws / ".a2h" / "overrides.md").unlink(missing_ok=True)   # learned preferences stay in ~/.a2h
    set_block(ws / "AGENTS.md", inline_protocol(".a2h"))
    write_skills(ws / ".agents/skills", ".a2h")
    return ["workspace: %s" % ws]


def uninstall_workspace(ws):
    clear_block(ws / "AGENTS.md")
    remove_skills(ws / ".agents/skills")
    shutil.rmtree(ws / ".a2h", ignore_errors=True)
    return ["removed from %s" % ws]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--workspace", type=Path)
    p.add_argument("--claude", action="store_true")
    p.add_argument("--uninstall", action="store_true")
    p.add_argument("--home", type=Path, default=Path.home())
    a = p.parse_args(argv)
    if a.workspace:
        ws = a.workspace.resolve()
        lines = uninstall_workspace(ws) if a.uninstall else install_workspace(ws)
    else:
        lines = uninstall_global(a.home) if a.uninstall else install_global(a.home, a.claude)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
