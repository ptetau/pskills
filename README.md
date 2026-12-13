# pskills

pskills is a collection of agent skills and three Claude Code plugins. The skills clarify a
request, design a system, check a text, and test a skill. The plugin `pdlc` runs a full
development lifecycle. The plugin `slice` is a lighter harness that builds a specification
one slice at a time. The plugin `a2h` sets how an agent talks to you: typed turns, HTML
pages for large work, and trace IDs that you quote back.

All text in the repository follows `WRITING-GUIDELINES.md`. Short sentences, active voice,
and the answer first.

## Start here

| You want to | Use | Page |
|---|---|---|
| Clarify a request with a few questions | `/quiz` | [skills/quiz/README.md](skills/quiz/README.md) |
| Clarify a request with a visual page | `/quiz-visual` | [skills/quiz-visual/README.md](skills/quiz-visual/README.md) |
| Plan a change, then run the plan | `/quiz-plan`, `/quiz-plan-execute` | [skills/quiz-plan/README.md](skills/quiz-plan/README.md), [skills/quiz-plan-execute/README.md](skills/quiz-plan-execute/README.md) |
| Design a system | `/decompose` | [skills/decompose/README.md](skills/decompose/README.md) |
| Turn a design into a spec that an agent can build | `/blueprint` | [skills/blueprint/README.md](skills/blueprint/README.md) |
| Turn a spec into code, with the full lifecycle | `pdlc` | [plugins/pdlc/README.md](plugins/pdlc/README.md) |
| Turn a spec into code, with a light harness | `slice` | [plugins/slice/README.md](plugins/slice/README.md) |
| Find contradictions in a text | `/argue` | [skills/argue/README.md](skills/argue/README.md) |
| Rewrite a text to the writing guidelines | `/improve-writing` | [skills/improve-writing/README.md](skills/improve-writing/README.md) |
| Hunt for bugs in a running app | `/probe` | [skills/probe/README.md](skills/probe/README.md) |
| Find the functions that are hard to read, in a program or a change | `/codescore` | [skills/codescore/README.md](skills/codescore/README.md) |
| Keep a short backlog of issues for the worst code of a repository | `/code-triage` | [skills/code-triage/README.md](skills/code-triage/README.md) |
| Review a pull request by risk, and gate its merge | `/risk-review` | [skills/risk-review/README.md](skills/risk-review/README.md) |
| Show data, findings, or a diff as a checked page | `/soft-ui` | [skills/soft-ui/README.md](skills/soft-ui/README.md) |
| Check a skill for quality and stability | `/vet` | [skills/vet/README.md](skills/vet/README.md) |
| Make agents talk to you in a fixed, quick-to-check form | `a2h` | [plugins/a2h/README.md](plugins/a2h/README.md) (for persons), [plugins/a2h/PROTOCOL.md](plugins/a2h/PROTOCOL.md) (for agents) |

Words that you do not know are in [docs/GLOSSARY.md](docs/GLOSSARY.md).

## Install

The repository uses the common layout for agent skills. Each standalone skill is a folder
in `skills/`, with a `SKILL.md` that follows the [Agent Skills](https://agentskills.io)
specification. Each plugin is a folder in `plugins/`. The marketplace file
`.claude-plugin/marketplace.json` lists all of them.

### Claude Code

Add the marketplace one time. Then install what you want:

```
/plugin marketplace add ptetau/pskills
/plugin install pskills@pskills          # the 13 standalone skills
/plugin install a2h@pskills              # the agent-to-human protocol
/plugin install pdlc@pskills             # the full lifecycle
/plugin install slice@pskills            # the light harness
```

A plugin installs in the user scope. To add a plugin to one repository for each person who
opens the repository, add `--scope project`. The plugin names each skill with a prefix,
for example `/pskills:quiz`.

### Claude Cowork and claude.ai

In "Customize > Plugins", add the marketplace `ptetau/pskills`. Then install the plugins that
you want. To add one skill alone, upload a ZIP file of its folder, for example
`skills/quiz/`.

### Other agents

Codex, Gemini CLI, GitHub Copilot, Cursor, and other agents read the same `skills/`
folder. Use one of these installers:

```
npx skills add ptetau/pskills                 # all standalone skills
npx skills add ptetau/pskills --skill quiz    # one skill
gh skill install ptetau/pskills quiz          # GitHub CLI
```

Codex and the Copilot CLI also read the marketplace file:
`codex plugin marketplace add ptetau/pskills`, or
`copilot plugin marketplace add ptetau/pskills`.

### By copy

Each skill folder is complete. Copy the folder into the skills folder of your agent, for
example:

```
cp -r skills/quiz ~/.claude/skills/      # Claude Code: the skill is /quiz
cp -r skills/quiz ~/.agents/skills/      # Codex, Gemini CLI, Copilot
```

### Daily update

`scripts/update_global.py` brings `~/.claude/skills` and each installed pskills plugin up to
the latest master. The script keeps each file that you changed, and reports the file as
"kept". To run the update each morning at 07:00, do this one time:

```
python3 scripts/update_global.py --install-schedule
```

The daily job uses its own clone in `~/.pskills/repo`, and writes its report to
`~/.pskills/update.log`. Use `--at HH:MM` for a different time, `--force <skill>` to
replace your changes to a skill, and `--uninstall-schedule` to stop the job.

### Plugin notes

Install only the plugins that you want. `plugins/pdlc/INSTALL.md` gives the full steps for
`pdlc`. The `a2h` plugin applies to each session, so install it in the user scope.
`plugins/a2h/README.md` gives the steps for one repository and for agents that do not use
plugins.

## pdlc or slice?

| | `pdlc` | `slice` |
|---|---|---|
| Size | The full lifecycle: 15 skills and 4 agents | The light harness: 5 skills and 3 agents |
| Unit of work | A change: one job or one capability | A slice: one user story through every layer |
| Records | Intents, specs, changes, and traces in `pdlc/` | A spec folder in `slice/` |
| Your stops | Each merge, and each question that pdlc cannot answer | One: ratify the spec |
| Extras | Board, dashboard, merge check for CI, GIF review | Security scan, workflow script for the build |

Use `slice` when you have a specification and want committed code fast. Use `pdlc` when
you need an inbox, traceability from code to intent, and independent reviews.

## The chain: decompose, blueprint, pdlc

For a new system, the tools work as a chain. Each tool takes the output of the tool before
it. You can also use each tool alone.

```
/decompose a notifications service
/blueprint notifications.design.md
/pdlc:init
/pdlc:intake notifications.blueprint.md
```

The design and the blueprint are frozen inputs. After intake, the pdlc specs lead. To
change the design later, run `/decompose` on the real code, then `/blueprint`, then
`/pdlc:intake` again. For the mapping between the blueprint and pdlc, and the four rules that keep the chain consistent, read [docs/CHAIN.md](docs/CHAIN.md).

## Writing guidelines

`WRITING-GUIDELINES.md` is the standard for all text in the repository, and for the text
that the skills write. It has the 53 rules of ASD-STE100 Simplified Technical English
(Issue 9) in short form, the local-references rule, and the described-IDs rule. To check a
file, run:

```
python3 skills/improve-writing/scripts/check_writing.py FILE.md
```

Each skill has a copy of the guidelines in `references/writing-guidelines.md`. Edit only
the root file, then run `python3 scripts/sync_shared.py`. To make the guidelines your
default style, run:

```
cp WRITING-GUIDELINES.md ~/.claude/WRITING-GUIDELINES.md
echo '@~/.claude/WRITING-GUIDELINES.md' >> ~/.claude/CLAUDE.md
```

## Map of the repository

| Folder | Holds |
|---|---|
| `skills/` | The 13 standalone skills, one folder each, with its own `README.md` |
| `plugins/pdlc/` | The pdlc plugin |
| `plugins/slice/` | The slice plugin |
| `plugins/a2h/` | The a2h plugin: the agent-to-human protocol |
| `.claude-plugin/` | The marketplace file |
| `docs/` | The glossary, and the notes on the chain |
| `plans/` | Plans for changes to this repository. See `plans/README.md` |
| `evals/` | Saved `/vet` suites and runs. See `evals/README.md` |
| `bench/` | The pdlc benchmark. See `bench/README.md` |
| `scripts/` | Repository checks, and the script that syncs the shared files |

## For contributors and agents

- [AGENTS.md](AGENTS.md): the rules for contributors and agents, and the list of tests to
  run before each commit.
- [WRITING-GUIDELINES.md](WRITING-GUIDELINES.md): the writing standard.
