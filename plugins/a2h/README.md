# a2h

A2H (agent-to-human) is a protocol for how an agent talks to you. The protocol makes each
reply quick to read, quick to check, and quick to answer. This plugin loads the protocol
into each Claude Code session. It gives five skills that write HTML pages, and an editor
for the A2H screens.

This page is for persons. The text for agents is [PROTOCOL.md](PROTOCOL.md).

## What A2H does

- **Each turn has a type.** The agent gives one of five types at the start of each reply.
  The type tells you what the agent needs from you.
- **The agent selects the medium.** A short question or status goes in the chat, in a
  maximum of 15 lines and 150 words. A plan, a review, or a debug report goes in an HTML
  page, with a chat summary of a maximum of five lines.
- **A chat reply fits a phone.** The reply reads well on a narrow screen and in a terminal.
- **The diagram comes first.** Each HTML page shows the shape of the system before the
  text, so that you can check the shape first.
- **The agent shows little code.** You see code only in a review (the changed interfaces)
  and in language work (the grammar and the examples).
- **Each block of a page has a trace ID.** To give feedback on a block, quote its ID in the
  chat. A chat reply has no IDs: you quote its words or an option letter.
- **An editor shows each screen.** Run `/a2h:edit` to see each A2H screen, and to queue
  notes that change the protocol.
- **The agent learns.** The agent can save a change that you ask for as a rule for all
  later sessions.

## Install

### Claude Code, for all your projects

Run these commands in Claude Code:

```
/plugin marketplace add ptetau/pskills
/plugin install a2h@pskills
```

The plugin installs in the user scope. If you keep your settings in a file, add
`"a2h@pskills": true` to `enabledPlugins`, next to the other pskills plugins.

### Claude Code, for one repository

Run this command in the repository:

```
claude plugin install a2h@pskills --scope project
```

The command writes the plugin into `.claude/settings.json`. Commit that file. Then each
person who opens the repository gets the plugin.

### Claude Cowork

In Cowork, add the marketplace `ptetau/pskills`, then install `a2h`. If Cowork does not
run the hook of the plugin, the skills still work. Each skill reads `PROTOCOL.md`
when the protocol is not in the context.

### Other agents

Codex, Gemini CLI, Antigravity, opencode, GitHub Copilot, and Cursor do not use Claude Code
plugins. For these agents, run the installer of the kit:

```
python3 plugins/a2h/bin/install.py                       # all agents in your home folder
python3 plugins/a2h/bin/install.py --workspace PATH      # one repository, through AGENTS.md
python3 plugins/a2h/bin/install.py --uninstall           # remove the global install
```

The installer adds a marked block to each instruction file. The installer does not replace
the file, and keeps all your other text. The installer changes only the agents whose home
folder exists. Add `--claude` only if you use Claude Code without the plugin.

## The five types of turn

| Type | The agent uses it when | The reply gives |
|---|---|---|
| `[AUTHORIZE]` | An action cannot be undone, or can do much damage | The exact command, what it changes, and a yes-or-no choice |
| `[DECIDE]` | The spec is not clear, or a design has trade-offs | Two or three options (`A`, `B`, `C`), each with a reason, and one `[RECOMMENDED]` |
| `[COLLECT]` | The agent needs an input, a key, or a limit | Each missing input, and why the work cannot continue without it |
| `[INFORM]` | The agent gives a status or a result | The result, the proof (for example, the test output), and each open problem |
| `[ESCALATE]` | The agent cannot continue | What the agent tried, what failed, the current state, and the decision that you must make |

## How a chat reply looks

The agent writes each chat reply to read well on a phone and in a terminal. A reply has
these parts, in this order:

1. The anchor: `repository/branch ▸ mode`, in a maximum of 40 characters. The anchor
   tells you which project the reply is about. The agent shortens a long name with `…`.
2. The type of the turn in bold capitals, then one sentence that gives the answer.
3. The details, for example the context, as a short list. Each item starts with a bold
   label.
4. A bold **Action Needed** line with the shortest answer that you can type, for example
   "Reply A, B, or C".
5. The options. Each option is its own paragraph, with its letter, its reason, and its
   trade-off. The options are not in the list, so they stand apart from the details.

A reply has a maximum of 15 lines and 150 words. A reply of that length fills one screen
of a phone. The agent does not use headings, emoji, or tables of more than two columns, because these
items break on a narrow screen. A list can nest one level, for example the options of one
group under its label.

A long command or path goes in a
code block, with short lines. A chat reply has no trace IDs. To answer, you type an option
letter or quote the words.

An example of a reply:

```
pskills/ccr-84a0…hwv6dd ▸ build

**DECIDE** The spec does not give the cache location.

- **Context:** a restart happens about once a week.

**Action Needed:** Reply A or B.

**A. Memory** (recommended): no new service. A restart empties the cache.

**B. Redis:** the cache stays after a restart. You must operate one more service.
```

## When you get an HTML page

The agent writes an HTML page for these types of work:

1. A plan with more than one step.
2. A review of three or more modules that work together.
3. A debug report that covers more than one module.
4. The design of a language, a DSL, a static analyser, or a compiler add-on.
5. The explanation of a concept that has a topology, a state machine, or a control flow.

For all other turns, the agent replies in the chat. The agent saves each page to
`.a2h-artifacts/` in the repository, or publishes the page as an artifact. Add
`.a2h-artifacts/` to `.gitignore` if you do not want to commit the pages.

Each page loads Mermaid from a CDN to draw the diagrams, and its fonts from Google Fonts.
Without a network, the page shows the diagram source as text, and uses system fonts.

## Trace IDs and feedback

Each block of a page has a trace ID. The IDs are hidden until you click **Trace IDs: OFF**
in the header, or press `I`. Then click an ID to copy the ID.

| ID | Block |
|---|---|
| `H01` | The header, with the action that the agent needs from you |
| `D01` | A diagram |
| `C01` | A contract or an invariant |
| `O01` | A decision option |
| `R01` | A risk, or a hypothesis that the agent ruled out |
| `X01` | A code slice (review and language work only) |

To give feedback, quote the ID, for example `O01: option B costs too much`. The agent then
does these steps:

1. The agent finds the block, and decides if your feedback is about the presentation, the
   content, or the scope.
2. If more than one fix is possible, the agent asks you with lettered options.
3. The agent changes the page or the reply. Then the agent asks if the change is for this
   task only, or a rule for all later sessions.

## The rules for skills

The protocol has eight general rules for skills, so that no skill must repeat them. A
skill keeps only the rules that are special to it, and labels each one as an A2H override.

| Rule | What it says |
|---|---|
| G1 (contract files) | A file that a script or a later skill reads is the deliverable. The chat gets five lines or fewer. |
| G2 (evidence) | An option gets `[RECOMMENDED]` only when a fact favours it. A question of taste gets no recommendation. |
| G3 (native picker) | A question in the picker of the app is a valid `[DECIDE]`. |
| G4 (trace-ID scope) | Only a two-digit ID that the agent wrote, for example `R01` (the first risk), is a trace ID. |
| G5 (autonomy) | In unattended work, a question continues on its recommended answer. An `[AUTHORIZE]` always waits for a yes. |
| G6 (anchor mode) | The mode of the anchor is the skill and the stage, for example `pdlc:verify CH-0031`. |
| G7 (stop) | "Stop and ask" means an `[ESCALATE]` turn. |
| G8 (offline) | A page loads only Mermaid and its fonts from the network. |

The A2H protocol sets the shape of a reply. The writing guidelines of a project set the
words. In pskills, `WRITING-GUIDELINES.md` gives the order when the two apply.

## Learned preferences

A rule for all later sessions goes into `~/.a2h/overrides.md`. This file is yours. The
plugin makes the file the first time that a session starts, and does not change it after
that. You can edit the file yourself. Each session reads the file together with the
protocol.

## Skills

| Skill | Writes |
|---|---|
| `/a2h:plan` | A plan or an architecture review, with the boundaries, the invariants, the risks, and the steps to roll back |
| `/a2h:review` | A code review, with a diagram of the changed modules and only the code slices that matter. The chat gives the verdict. |
| `/a2h:debug` | A root-cause report, with the causal chain and a table of the hypotheses that the agent ruled out |
| `/a2h:lang` | A language or DSL spec, with the grammar, the AST shapes, and valid and invalid examples |
| `/a2h:learn` | An explanation of a concept, compared to systems that you know |
| `/a2h:edit` | Opens the editor, reads your queue of notes, and changes the protocol to match |

## Files

| File | Holds |
|---|---|
| `PROTOCOL.md` | The protocol, for agents. The hook loads this file into each session. |
| `overrides.md` | The seed of your learned preferences |
| `templates/artifact-shell.html` | The base of each HTML page |
| `skills/` | The six skills |
| `hooks/session_start.py` | The hook that loads the protocol and your preferences |
| `bin/install.py` | The installer for other agents |
| `editor/` | The editor page and the data of each screen |

## The editor

`editor/index.html` shows each A2H screen on one page. The page shows the chat turns on a
phone and in a terminal. It also shows the feedback flow, the picker, the five page modes,
and the replies of each skill. You can compare option layouts and anchor styles, and show
or hide the trace IDs of the pages.

Click **Annotate**, then click a block to write a note. Each note goes into a queue, so
you send all the notes together. The published artifact saves the queue. A local copy saves
the queue in your browser, and **Copy as markdown** gives the queue to the agent.

In the published artifact, you can also speak a note. The **Dictate** button in the note
box types what you say. In **Dictation mode**, you talk and click as you look. Each click
starts a new note on the block that you clicked. Press Esc to stop.

`editor/surfaces.js` holds each screen as data, with the file that defines it. When you
change a prompt, change the matching surface in `surfaces.js`.

## Words used here

- **Artifact**: a page that the agent publishes for you to open, for example an HTML page.
- **Hook**: a script that Claude Code runs at a fixed event, for example the start of a
  session.
- **Mermaid**: a text format for diagrams that a browser draws.
- **Topology**: the shape of a system: its parts, and the links between the parts.
- **Trace ID**: a short code that names one block of a reply, for example `O01` (the first decision option).
