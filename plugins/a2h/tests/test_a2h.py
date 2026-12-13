"""Tests for the a2h plugin: layout, the session-start hook, and the installer."""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
REPO = PLUGIN.parent.parent
SKILLS = ["debug", "lang", "learn", "plan", "review", "titles"]


def load(path):
    spec = importlib.util.spec_from_file_location(path.stem, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


install = load(PLUGIN / "bin/install.py")


def run_hook(home):
    env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN), A2H_HOME=str(home))
    out = subprocess.run([sys.executable, str(PLUGIN / "hooks/session_start.py")], input="{}",
                         capture_output=True, text=True, env=env, check=True).stdout
    return json.loads(out)["hookSpecificOutput"]


class Layout(unittest.TestCase):
    def test_manifest_and_marketplace(self):
        data = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())
        self.assertEqual(data["name"], "a2h")
        market = json.loads((REPO / ".claude-plugin/marketplace.json").read_text())
        entry = [p for p in market["plugins"] if p["name"] == "a2h"]
        self.assertEqual(entry[0]["source"], "./plugins/a2h")

    def test_skills_are_named_for_their_folders(self):
        self.assertEqual(install.skill_names(), SKILLS)
        for name in SKILLS:
            text = (PLUGIN / "skills" / name / "SKILL.md").read_text()
            self.assertRegex(text, r"(?m)^name: %s$" % name)
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md", text)

    def test_no_text_names_the_old_kit_paths(self):
        for path in PLUGIN.rglob("*.md"):
            text = path.read_text()
            self.assertNotIn("~/.a2h/templates", text, path)
            self.assertNotRegex(text, r"/a2h-(plan|review|debug|learn|lang|titles)\b", path)

    def test_protocol_has_each_general_rule(self):
        text = (PLUGIN / "PROTOCOL.md").read_text()
        for rule in ("G1 (contract files)", "G2 (evidence)", "G3 (native picker)", "G4 (trace-ID scope)",
                     "G5 (autonomy)", "G6 (anchor mode)", "G7 (stop)", "G8 (offline)"):
            self.assertIn("**%s:**" % rule, text)

    def test_protocol_pins_the_chat_layout(self):
        text = (PLUGIN / "PROTOCOL.md").read_text()
        chat = text[text.index("### Tier A: the chat"):text.index("## 3. Trace IDs and feedback")]
        self.assertNotIn("\n#", chat[5:])                     # one heading only: the rules stay one list
        for rule in ("Write a maximum of 15 lines and 150 words.",
                     "Blank lines and the words in a code block do not count.",
                     "Do not use a heading, a nested list, a horizontal rule, or an emoji.",
                     "Do not use a table\n  of more than two columns.",
                     "`**Action Needed:** Reply A, B, or C.`",
                     "`- **A. Name** [RECOMMENDED]: the reason, then the trade-off.`",
                     "Do not put an option\n   in the details list.",
                     "Do not write a trace ID in the chat until the person says `ids on`.",
                     "`ids off` stops the IDs.",
                     "at the end of each block",
                     "of more than 30 characters in a fenced code block",
                     "each line of the block to 40 characters"):
            self.assertIn(rule, chat)
        order = [chat.index(part) for part in ("1. The anchor", "2. The turn type in bold",
                                               "3. A bold **Action Needed** line", "4. The details",
                                               "5. The options")]
        self.assertEqual(order, sorted(order))

    def test_protocol_anchor_fits_a_phone_line(self):
        text = (PLUGIN / "PROTOCOL.md").read_text()
        self.assertIn("`[Repo / Service | Branch or Context | Mode]`. Write a\n  maximum of 40 characters.", text)
        example = re.search(r"for example `(\[pskills \|[^`]+\])`", text).group(1)
        self.assertLessEqual(len(example), 40)
        self.assertEqual(example.count("|"), 2)              # the repository, the context, and the mode

    def test_protocol_stays_short(self):
        self.assertLessEqual(len((PLUGIN / "PROTOCOL.md").read_text().splitlines()), 195)

    def test_readme_gives_the_same_chat_limits(self):
        text = (PLUGIN / "README.md").read_text()
        self.assertIn("## How a chat reply looks", text)
        self.assertIn("a maximum of 15 lines and 150 words", text)
        self.assertIn("a maximum of 40 characters", text)

    def test_protocol_has_no_personal_reader_profile(self):
        self.assertNotIn("engineering manager", (PLUGIN / "PROTOCOL.md").read_text())

    def test_template_has_the_trace_toggle_and_each_section_id(self):
        html = (PLUGIN / "templates/artifact-shell.html").read_text()
        self.assertIn('id="trace-toggle"', html)
        for tid in ("H01", "D01", "C01", "R01", "O01", "X01"):
            self.assertIn("data-id=\"%s\"" % tid, html)

    def test_template_draws_mermaid_after_the_import(self):
        html = (PLUGIN / "templates/artifact-shell.html").read_text()
        self.assertIn("startOnLoad: false", html)   # the import ends after the load event
        self.assertIn("await mermaid.run()", html)


class Hook(unittest.TestCase):
    def test_hook_gives_the_protocol_with_the_real_plugin_path(self):
        with tempfile.TemporaryDirectory() as home:
            out = run_hook(Path(home))
            self.assertEqual(out["hookEventName"], "SessionStart")
            ctx = out["additionalContext"]
            self.assertIn("Agent-to-Human (A2H) Communication Protocol", ctx)
            self.assertIn(str(PLUGIN / "templates/artifact-shell.html"), ctx)
            self.assertNotIn("${CLAUDE_PLUGIN_ROOT}", ctx)

    def test_hook_seeds_overrides_once_and_then_reads_the_user_file(self):
        with tempfile.TemporaryDirectory() as home:
            run_hook(Path(home))
            path = Path(home) / "overrides.md"
            self.assertTrue(path.is_file())
            path.write_text("# mine\n- Use tables for status.\n")
            ctx = run_hook(Path(home))["additionalContext"]
            self.assertIn("Use tables for status.", ctx)
            self.assertEqual(path.read_text(), "# mine\n- Use tables for status.\n")


class Installer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_global_install_keeps_other_text_and_is_idempotent(self):
        (self.home / ".codex").mkdir()
        rules = self.home / ".codex/AGENTS.md"
        rules.write_text("# My rules\n- Be brief.\n")
        install.main(["--home", str(self.home)])
        install.main(["--home", str(self.home)])
        text = rules.read_text()
        self.assertTrue(text.startswith("# My rules\n- Be brief.\n"))
        self.assertEqual(text.count(install.START), 1)
        self.assertIn("~/.a2h/templates/artifact-shell.html", text)
        skill = (self.home / ".codex/skills/a2h-review/SKILL.md").read_text()
        self.assertRegex(skill, r"(?m)^name: a2h-review$")
        self.assertFalse((self.home / ".gemini").exists())     # only agents that exist
        self.assertFalse((self.home / ".claude").exists())     # Claude only with --claude

    def test_claude_flag_imports_the_protocol(self):
        claude = self.home / ".claude/CLAUDE.md"
        claude.parent.mkdir()
        claude.write_text("Use the cf CLI.\n")
        install.main(["--home", str(self.home), "--claude"])
        text = claude.read_text()
        self.assertTrue(text.startswith("Use the cf CLI.\n"))
        self.assertIn("@~/.a2h/PROTOCOL.md", text)

    def test_uninstall_restores_files_and_keeps_overrides(self):
        (self.home / ".codex").mkdir()
        rules = self.home / ".codex/AGENTS.md"
        rules.write_text("# My rules\n")
        install.main(["--home", str(self.home)])
        (self.home / ".a2h/overrides.md").write_text("mine\n")
        install.main(["--home", str(self.home), "--uninstall"])
        self.assertEqual(rules.read_text(), "# My rules\n")
        self.assertFalse((self.home / ".codex/skills/a2h-plan").exists())
        self.assertEqual((self.home / ".a2h/overrides.md").read_text(), "mine\n")

    def test_workspace_install_and_uninstall(self):
        ws = self.home / "repo"
        ws.mkdir()
        install.main(["--workspace", str(ws)])
        text = (ws / "AGENTS.md").read_text()
        self.assertIn(".a2h/templates/artifact-shell.html", text)
        self.assertTrue((ws / ".a2h/templates/artifact-shell.html").is_file())
        self.assertFalse((ws / ".a2h/overrides.md").exists())
        self.assertTrue((ws / ".agents/skills/a2h-debug/SKILL.md").is_file())
        install.main(["--workspace", str(ws), "--uninstall"])
        self.assertFalse((ws / "AGENTS.md").exists())
        self.assertFalse((ws / ".a2h").exists())


if __name__ == "__main__":
    unittest.main()
