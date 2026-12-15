// Every UI of the A2H system, as data. Each surface names the file that defines it.
// When a prompt changes, change the matching surface here. editor.js renders each kind.
//
// Chat blocks:
//   {lead:'DECIDE', md}        -> **[DECIDE]** md
//   {action:'Reply A or B.'}   -> **Action Needed:** ...
//   {items:[{label, md, id}]}  -> flat list with bold labels
//   {options:[{k, name, rec, why, id}]} -> rendered by the "Option layout" setting
//   {code:[lines]}             -> fenced code block
//   {md:'text'}                -> a paragraph or a raw markdown block (tables, echoes)
window.A2H_GROUPS = [
  {id: 'chat', title: 'Chat turns', blurb: 'Tier A replies. Each turn type, as a phone shows it and as a terminal shows it.'},
  {id: 'flow', title: 'Feedback and IDs', blurb: 'How you quote a block, how the agent saves a rule, and the proposed "ids on" switch.'},
  {id: 'picker', title: 'Picker', blurb: 'Rule G3 (native picker): a [DECIDE] in the app picker.'},
  {id: 'pages', title: 'Pages', blurb: 'Tier B pages from the five /a2h skills, on the artifact shell. Press Trace IDs in a page header, or use the page ID switch at the top.'},
  {id: 'skills', title: 'Skills', blurb: 'The pskills skills that carry a copy of the protocol, and the A2H overrides that each skill adds.'}
];

window.A2H_SURFACES = [
  // ───────────────────────── Chat turns
  {group: 'chat', id: 'chat-authorize', title: '[AUTHORIZE]', source: 'PROTOCOL.md §1 Turn types, §2 Tier A',
    what: 'An action that cannot be undone. The exact command, what it changes, if it can be undone, and a yes or no.',
    type: 'chat', blocks: [
      {anchor: '[pskills | a2h-editor | build]'},
      {lead: 'AUTHORIZE', md: 'I want to force push 3 rewritten commits to a2h-editor.'},
      {action: 'Reply yes or no.'},
      {items: [
        {label: 'Changes', md: 'The remote branch loses the 3 old commits.', id: 'M01'},
        {label: 'Undo', md: 'Possible for 90 days, from the reflog on this machine.', id: 'M02'}
      ]},
      {code: ['git push --force-with-lease \\', '  origin a2h-editor']}
    ]},
  {group: 'chat', id: 'chat-decide', title: '[DECIDE]', source: 'PROTOCOL.md §1 Turn types, §2 Tier A, §7 G2',
    what: 'A spec that is not clear, or a design with trade-offs. 2 or 3 lettered options, each with a reason, and [RECOMMENDED] only on evidence.',
    type: 'chat', blocks: [
      {anchor: '[pskills | a2h-editor | build]'},
      {lead: 'DECIDE', md: 'The spec does not give the cache location.'},
      {action: 'Reply A or B.'},
      {items: [
        {label: 'Context', md: 'The editor reloads notes on each visit, so a cache saves one read.', id: 'M01'}
      ]},
      {options: [
        {k: 'A', name: 'Memory', rec: true, why: 'no new service. A restart empties the cache.', id: 'O01'},
        {k: 'B', name: 'Redis', why: 'the cache stays after a restart. You must operate one more service.', id: 'O02'}
      ]}
    ]},
  {group: 'chat', id: 'chat-collect', title: '[COLLECT]', source: 'PROTOCOL.md §1 Turn types, §2 Tier A',
    what: 'A missing input, key, or limit. Each missing input, and why the work cannot continue without it.',
    type: 'chat', blocks: [
      {anchor: '[ai-accounting | 1099-prep | build]'},
      {lead: 'COLLECT', md: 'I need two inputs before I can call the Xero API.'},
      {action: 'Paste the client ID, then name the org.'},
      {items: [
        {label: 'Client ID', md: 'the OAuth app sends it with each token request.', id: 'M01'},
        {label: 'Test org', md: 'the first sync writes contacts, so it must not be a live org.', id: 'M02'}
      ]}
    ]},
  {group: 'chat', id: 'chat-inform', title: '[INFORM]', source: 'PROTOCOL.md §1 Turn types, §2 Tier A',
    what: 'A status or a result. The result, the proof, and each open problem.',
    type: 'chat', blocks: [
      {anchor: '[pskills | a2h-editor | test]'},
      {lead: 'INFORM', md: 'All 23 A2H tests pass on a2h-editor.'},
      {action: 'None.'},
      {items: [
        {label: 'Proof', md: 'the unittest run below.', id: 'M01'},
        {label: 'Open', md: 'sync_shared.py --check fails on 2 old copies of the protocol.', id: 'M02'}
      ]},
      {code: ['$ python3 -m unittest discover -s tests', 'Ran 23 tests in 0.41s', 'OK']}
    ]},
  {group: 'chat', id: 'chat-escalate', title: '[ESCALATE]', source: 'PROTOCOL.md §1 Turn types, §7 G7',
    what: 'The agent cannot continue, or two rules conflict. What it tried, what failed, the current state, and the decision that you must make.',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | quiz]'},
      {lead: 'ESCALATE', md: 'Two rules give a different maximum for options.'},
      {action: 'Reply A or B.'},
      {items: [
        {label: 'Tried', md: 'a quiz question with 4 options.', id: 'M01'},
        {label: 'Conflict', md: 'A2H §1 gives 2 or 3 options. /quiz gives 2 to 4.', id: 'M02'},
        {label: 'State', md: 'no question is sent yet.', id: 'M03'}
      ]},
      {options: [
        {k: 'A', name: 'Keep the /quiz rule', rec: true, why: '/quiz labels it an A2H override, so the skill format wins (§7). One more option to read.', id: 'O01'},
        {k: 'B', name: 'Cut to 3 options', why: 'obeys the protocol. The 4th choice moves to "Other".', id: 'O02'}
      ]}
    ]},
  {group: 'chat', id: 'chat-page-summary', title: 'Page summary', source: 'PROTOCOL.md §2 Tier B (chat summary of a page), §7 G1',
    what: 'The chat part of a Tier B turn: five lines or fewer, with the path of the page and the decision.',
    type: 'chat', blocks: [
      {anchor: '[pskills | a2h-editor | a2h:plan]'},
      {lead: 'DECIDE', md: 'The plan for opt-in trace IDs is ready.'},
      {action: 'Reply A or B (options in the page).'},
      {code: ['.a2h-artifacts/20261215-1340-ids.html']}
    ]},

  // ───────────────────────── Feedback and IDs
  {group: 'flow', id: 'flow-quote', title: 'Quote a trace ID', source: 'PROTOCOL.md §3 Trace IDs and feedback, §7 G4',
    what: 'You quote an ID. The agent finds the block, asks only when more than one fix is possible, changes it, then asks: this task only, or a rule?',
    type: 'convo', turns: [
      {who: 'user', md: 'O02: Redis costs too much here'},
      {who: 'agent', blocks: [
        {anchor: '[pskills | a2h-editor | build]'},
        {lead: 'DECIDE', md: 'Two fixes are possible for option B (Redis).'},
        {action: 'Reply A or B.'},
        {options: [
          {k: 'A', name: 'Remove Redis', rec: true, why: 'you said it costs too much. One option is left.', id: 'O01'},
          {k: 'B', name: 'Add the cost', why: 'keeps the choice. The reply gets longer.', id: 'O02'}
        ]}
      ]},
      {who: 'user', md: 'A'},
      {who: 'agent', blocks: [
        {anchor: '[pskills | a2h-editor | build]'},
        {lead: 'DECIDE', md: 'I removed Redis. Keep this for this task only, or for all sessions?'},
        {action: 'Reply A or B.'},
        {options: [
          {k: 'A', name: 'This task', why: 'nothing is saved.', id: 'O01'},
          {k: 'B', name: 'All sessions', why: 'adds a rule to ~/.a2h/overrides.md.', id: 'O02'}
        ]}
      ]}
    ]},
  {group: 'flow', id: 'flow-ids-on', title: '"ids on" switch', proposed: true,
    source: 'Proposed for PROTOCOL.md §2 Tier A and §3. Not in the protocol yet.',
    what: 'Chat IDs are off by default. You say "ids on" when you want to edit, and they stay on for the session. Set "Chat IDs" at the top to see each chat with and without them.',
    type: 'convo', turns: [
      {who: 'user', md: 'ids on'},
      {who: 'agent', forceIds: true, blocks: [
        {anchor: '[pskills | a2h-editor | build]'},
        {lead: 'INFORM', md: 'Trace IDs are on for this session.'},
        {action: 'Say "ids off" to hide them.'},
        {items: [
          {label: 'Where', md: 'at the end of each block that you can act on.', id: 'M01'}
        ]}
      ]}
    ]},
  {group: 'flow', id: 'flow-overrides', title: 'overrides.md', source: 'plugins/a2h/overrides.md, PROTOCOL.md §5',
    what: 'The seed of your learned rules. The hook reads it at the start of each session.',
    type: 'file', lang: 'markdown', text: [
      '# A2H learned preferences',
      '',
      'This file holds the rules that you promoted from feedback on a trace ID. Agents obey these',
      'rules in all modes, together with the A2H protocol (`PROTOCOL.md`). Edit the file when you',
      'want. The plugin makes this file one time, and does not change it after that.',
      '',
      '## Active overrides',
      '',
      '- **[O01 / All decision blocks]:** Give the options with the capital letters `A`, `B`, and',
      '  `C`. In each option, write one **Rationale** sentence that gives the trade-off. Mark an',
      '  option `[RECOMMENDED]` only when evidence favours it (rule G2).'
    ]},

  // ───────────────────────── Picker
  {group: 'picker', id: 'picker-decide', title: 'Picker question', source: 'PROTOCOL.md §7 G3, skills/quiz/SKILL.md Step 3',
    what: 'A [DECIDE] in the app picker. "(Recommended)" stands for [RECOMMENDED]. You can always type "Other".',
    type: 'picker', header: 'ID toggle', question: 'How do you want to turn the chat trace IDs on and off? (1 of 4)', options: [
      {label: 'Chat phrase (Recommended)', desc: 'You say "ids on" or "ids off" and it holds for the session, since you want IDs only when you edit. Each new session starts with IDs off.'},
      {label: 'Overrides file', desc: 'A line in ~/.a2h/overrides.md turns IDs on or off for all sessions. You must edit a file to change it.'},
      {label: 'Both', desc: 'The overrides file sets the default and a chat phrase changes it for one session. The protocol gets one more rule to carry.'}
    ]},
  {group: 'picker', id: 'picker-confirm', title: 'Picker confirm', source: 'skills/quiz/SKILL.md Step 5',
    what: 'The last picker of a quiz. No recommendation, because nothing that you said selects one.',
    type: 'picker', header: 'Confirm', question: 'Go with these answers?', options: [
      {label: 'Go', desc: 'Start with these answers.'},
      {label: 'Change one', desc: 'Tell me which answer to change.'}
    ]},

  // ───────────────────────── Pages
  {group: 'pages', id: 'page-plan', title: 'PLAN', source: 'skills/plan/SKILL.md, templates/artifact-shell.html',
    what: 'A plan or an architecture review. Boundaries, invariants, risks, rollback, and lettered options.',
    type: 'page', mode: 'PLAN', repo: 'pskills', branch: 'a2h-editor', status: 'DRAFT',
    h1: 'Make chat trace IDs opt-in',
    action: 'Pick A or B in section 4. Then I change PROTOCOL.md and the 14 copies.',
    diagram: [
      'flowchart LR',
      '  H["Session start hook"] --> P["PROTOCOL.md + overrides"]',
      '  U["You say ids on"] --> F["Session flag: ids"]',
      '  P --> R["Chat reply"]',
      '  F --> R',
      '  R --> T{"ids on?"}',
      '  T -- "yes" --> W["Blocks end in [O01]"]',
      '  T -- "no" --> N["No IDs"]'
    ],
    contracts: [
      ['Chat reply', 'With IDs off, no trace ID shows in a chat reply.', 'ok', 'NEW'],
      ['Page', 'A page keeps its hidden badges and the Trace IDs button.', 'ok', 'PRESERVED'],
      ['Feedback', 'A quoted ID still works for each ID that the agent wrote (G4).', 'ok', 'PRESERVED'],
      ['Protocol copies', 'sync_shared.py writes the same text to 14 skills.', 'warn', 'CHECK']
    ],
    risks: [
      ['You quote an ID while IDs are off', 'warn', 'RISK', 'The agent reads the ID from its last reply. If no block matches, it asks.'],
      ['An old session keeps IDs on', 'ok', 'LOW', 'The flag lives only in the session. A new session starts with IDs off.'],
      ['Rollback', 'ok', 'STEP', 'Revert the protocol commit and run sync_shared.py.']
    ],
    options: [
      {k: 'A', name: 'Session phrase', rec: true, why: 'You asked to turn IDs on only when you edit. Each new session starts with IDs off.'},
      {k: 'B', name: 'Overrides line', why: 'One line in ~/.a2h/overrides.md. You must edit a file to change it.'}
    ]},
  {group: 'pages', id: 'page-review', title: 'REVIEW', source: 'skills/review/SKILL.md, templates/artifact-shell.html',
    what: 'A code review. The changed modules, the contract checks, and only the code slices that matter. The chat gives the verdict.',
    type: 'page', mode: 'REVIEW', repo: 'pskills', branch: 'sync-a2h', status: 'APPROVE WITH NOTES',
    h1: 'sync_shared.py writes each copy of the protocol',
    action: 'Add a test for the copy path, then merge.',
    diagram: [
      'flowchart LR',
      '  M["PROTOCOL.md"] --> S["sync_shared.py"]',
      '  I["install.py render()"] --> S',
      '  S --> C1["skills/quiz/references/a2h-protocol.md"]',
      '  S --> C2["skills/vet/references/a2h-protocol.md"]',
      '  S --> CN["12 more copies"]',
      '  style I stroke:#d29922,stroke-width:2px'
    ],
    contracts: [
      ['sync_shared.py', 'Each copy equals render(PROTOCOL.md, "~/.a2h").', 'ok', 'PRESERVED'],
      ['--check', 'Exits 1 when one copy differs.', 'ok', 'PRESERVED'],
      ['install.py', 'New import from a script. The path of a copy install changes.', 'warn', 'NEW EDGE']
    ],
    risks: [
      ['No test for the path rewrite', 'bad', 'MISSING', 'Add a case for ${CLAUDE_PLUGIN_ROOT} to ~/.a2h.'],
      ['A new skill has no references folder', 'warn', 'EDGE', 'The script makes the folder.']
    ],
    code: [
      'def a2h_protocol():',
      '    spec = importlib.util.spec_from_file_location(',
      '        "a2h_install", ROOT / "plugins/a2h/bin/install.py")',
      '    ...',
      '    return module.render(PROTOCOL.read_text(), "~/.a2h")'
    ]},
  {group: 'pages', id: 'page-debug', title: 'DEBUG', source: 'skills/debug/SKILL.md, templates/artifact-shell.html',
    what: 'A root-cause report. The causal chain, the violated invariant, and each ruled-out hypothesis.',
    type: 'page', mode: 'DEBUG', repo: 'pskills', branch: 'main', status: 'ROOT CAUSE FOUND',
    h1: 'Options merge with the details list',
    action: 'Pick an option layout in the editor. Then I add it to PROTOCOL.md §2.',
    diagram: [
      'flowchart LR',
      '  S["Symptom: options look like details"] --> A["Both are flat lists"]',
      '  A --> B["Same bold label at the start"]',
      '  B --> R["Root cause: §2 item 4 puts options in the details list"]',
      '  style R stroke:#f85149,stroke-width:2px'
    ],
    contracts: [
      ['PROTOCOL.md §2 item 4', 'Each option is one item of the details list.', 'bad', 'VIOLATED'],
      ['PROTOCOL.md §2 limits', 'No heading, no nested list, no rule.', 'ok', 'PRESERVED']
    ],
    risks: [
      ['The phone strips the bold', 'ok', 'RULED OUT', 'The Claude app shows the bold on a phone.'],
      ['The terminal joins the lines', 'ok', 'RULED OUT', 'Each item starts on its own line in Claude Code.'],
      ['Smallest check of the fix', 'warn', 'VERIFY', 'One [DECIDE] reply in each layout, on a phone.']
    ]},
  {group: 'pages', id: 'page-lang', title: 'LANG-SPEC', source: 'skills/lang/SKILL.md, templates/artifact-shell.html',
    what: 'A language or DSL spec. The pipeline, the grammar, the AST shapes, and valid and invalid examples.',
    type: 'page', mode: 'LANG-SPEC', repo: 'pskills', branch: 'main', status: 'DRAFT',
    h1: 'A grammar for an A2H chat reply',
    action: 'Pick A or B for the option line.',
    diagram: [
      'flowchart LR',
      '  S["Reply text"] --> P["Parse lines"]',
      '  P --> C["Check limits: 15 lines, 150 words"]',
      '  C --> D["Diagnostic: A2H001 to A2H004"]'
    ],
    contracts: [
      ['anchor', 'Line 1. At most 40 characters.', 'ok', 'A2H001'],
      ['turn', 'Line 2 starts with a bold turn type.', 'ok', 'A2H002'],
      ['action', 'One bold Action Needed line.', 'ok', 'A2H003'],
      ['option', 'Has a letter, a name, and a reason.', 'warn', 'A2H004']
    ],
    risks: [
      ['A long anchor with …', 'warn', 'AMBIGUOUS', 'Count … as one character.']
    ],
    options: [
      {k: 'A', name: 'Option is a list item', why: 'Same as today. The options merge with the details.'},
      {k: 'B', name: 'Option is its own block', rec: true, why: 'You asked for clearer separation. The grammar gets one more rule.'}
    ],
    code: [
      'reply   = anchor NL turn NL action { NL detail } ;',
      'anchor  = "[" repo [ " | " ctx ] " | " mode "]" ;',
      'turn    = "**[" TYPE "]** " sentence ;',
      'action  = "**Action Needed:** " sentence ;',
      'option  = letter name [ " [RECOMMENDED]" ] ": " reason ;',
      '',
      '// valid',
      '**[DECIDE]** The spec does not give the cache location.',
      '// invalid: A2H002 (no turn type)',
      'The spec does not give the cache location.'
    ]},
  {group: 'pages', id: 'page-learn', title: 'LEARN', source: 'skills/learn/SKILL.md, templates/artifact-shell.html',
    what: 'An explanation of a concept, compared to systems that you know.',
    type: 'page', mode: 'LEARN', repo: 'pskills', branch: 'main', status: 'EXPLAINER',
    h1: 'How the session start hook loads A2H',
    action: 'None. Read the diagram first.',
    diagram: [
      'stateDiagram-v2',
      '  [*] --> Start: Claude Code opens a session',
      '  Start --> Seed: ~/.a2h/overrides.md missing',
      '  Seed --> Load',
      '  Start --> Load: file exists',
      '  Load --> Context: PROTOCOL.md + overrides as additionalContext',
      '  Context --> [*]'
    ],
    contracts: [
      ['Invariant', 'The hook never changes an overrides file that exists.', 'ok', 'CORE'],
      ['Like', 'A .editorconfig: read at the start, and it shapes all later output.', 'ok', 'COMPARE']
    ],
    risks: [
      ['Shines', 'ok', 'WHEN', 'Every session gets the same rules with no prompt from you.'],
      ['Breaks', 'warn', 'WHEN', 'Cowork does not run the hook. Each skill then reads PROTOCOL.md itself.']
    ]},

  // ───────────────────────── Skills
  {group: 'skills', id: 'skill-quiz', title: '/quiz', source: 'skills/quiz/SKILL.md Steps 3 to 5',
    override: 'Gives 2 to 4 options (A2H gives 2 or 3).',
    what: 'One question in each message. The fallback layout, the echo lines, and the final confirm.',
    type: 'chat', blocks: [
      {md: '**Question 1 of 3 · Tone**\nWhat tone should the welcome email have?'},
      {options: [
        {k: 'A', name: 'Stoked', rec: true, why: 'matches how climbers talk, since this is a climbing gym, but it can read as try-hard.'},
        {k: 'B', name: 'Warm', why: 'friendly and personal, a safe fit for a mixed membership, but it has less energy.'},
        {k: 'C', name: 'Plain', why: 'gives the facts first, but it can feel like a receipt.'}
      ]},
      {md: 'Reply A, B, or C. You can add a note, for example `B, keep it short`.'}
    ]},
  {group: 'skills', id: 'skill-quiz-echo', title: '/quiz echo and confirm', source: 'skills/quiz/SKILL.md Steps 4 and 5',
    what: 'One echo line after each answer, then the full list and a confirm.',
    type: 'chat', blocks: [
      {md: '- ✓ 1/3 Tone → Stoked\n- ✓ 2/3 Focus → Getting started (note: mention the free intro belay class)\n- ✓ 3/3 Length → Short and scannable'},
      {md: '*I will start with these answers unless you say `wait` to change one.*'}
    ]},
  {group: 'skills', id: 'skill-quiz-plan', title: '/quiz-plan', source: 'skills/quiz-plan/references/questions.md, SKILL.md Outputs',
    what: 'Questions with no total, then a reply of five lines or fewer with an [AUTHORIZE] to run the plan.',
    type: 'chat', blocks: [
      {md: '**Question 3 · Location**\nWhere does the rate-limit middleware live?'},
      {options: [
        {k: 'A', name: 'internal/api/middleware/', rec: true, why: 'sits next to the logging middleware, so reviewers know the pattern, but it ties the limiter to that folder.'},
        {k: 'B', name: 'a new top-level package', why: 'good if the limiter becomes a module, but it adds an import path.'},
        {k: 'C', name: 'not sure', why: 'I read the code and tell you what I find, but this costs one more round.'}
      ]},
      {md: 'Reply A, B, or C. You can add a note.'}
    ]},
  {group: 'skills', id: 'skill-quiz-plan-done', title: '/quiz-plan result', source: 'skills/quiz-plan/SKILL.md Outputs',
    what: 'The path, the number of steps, the red-team result, and an [AUTHORIZE].',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | quiz-plan]'},
      {lead: 'AUTHORIZE', md: 'The plan has 6 steps. The red-team pass found 1 gap, now closed.'},
      {action: 'Reply yes to run it.'},
      {code: ['/quiz-plan-execute \\', '  plans/a2h-ids.plan.md']}
    ]},
  {group: 'skills', id: 'skill-qpe', title: '/quiz-plan-execute', source: 'skills/quiz-plan-execute/references/execution.md',
    what: 'The branch question, a status line after each AUTO step, and the finish: a [DECIDE] where each option is an [AUTHORIZE].',
    type: 'chat', blocks: [
      {anchor: '[pskills | a2h-ids | quiz-plan-execute:finish]'},
      {lead: 'DECIDE', md: 'All 6 steps are complete on a2h-ids.'},
      {action: 'Reply A or B.'},
      {md: '✓ Step 6: sync the 14 copies. ████████████ 6/6 (100%)'},
      {options: [
        {k: 'A', name: 'Squash-merge locally', why: 'one commit on main, then I delete a2h-ids.'},
        {k: 'B', name: 'Open a PR', rec: true, why: 'the remote takes pull requests. I push a2h-ids and open it with gh.'}
      ]}
    ]},
  {group: 'skills', id: 'skill-quiz-visual', title: '/quiz-visual', source: 'skills/quiz-visual/SKILL.md Step 5',
    override: 'Its page does not use the A2H template (rule G1).',
    what: 'All questions on one page. Each option shows its result. The chat gets two sentences.',
    type: 'qv', question: 'Which option layout is clearest?', options: [
      {k: 'A', name: 'Bullets', rec: false, sample: '- **A. Memory**: no new service.\n- **B. Redis**: one more service.'},
      {k: 'B', name: 'Quoted', rec: false, sample: '> **A · Memory**\n> no new service.\n\n> **B · Redis**\n> one more service.'}
    ], chat: [
      {md: 'Open the page, pick an answer for each question, then press **Send answers to the agent**. Tell me when you are done.'}
    ]},
  {group: 'skills', id: 'skill-argue', title: '/argue', source: 'skills/argue/SKILL.md Step 5',
    override: 'The layout can have more than 15 lines. C1 is a skill ID, not a trace ID (G4).',
    what: 'One [INFORM] sentence, then a monospace layout of claims and findings.',
    type: 'chat', blocks: [
      {lead: 'INFORM', md: '1 contradiction, 1 tension, 0 ambiguities. The 15-line limit conflicts with the full text of a gate.'},
      {code: [
        'ARGUE: A2H reply limits',
        '══════════════════════════════════════',
        'CLAIMS',
        '  [C1]  A chat reply has at most 15 lines.',
        '  [C2]  The vet gate is a chat reply.',
        '  [C3]  The vet gate shows each rubric row.',
        '──────────────────────────────────────',
        'CONTRADICTIONS  (proven UNSAT by Z3)',
        '  !! C1 × C3  a 20-row rubric is 20 lines',
        'TENSIONS',
        '  ~~ C1 × C2  limits pull against review',
        'AMBIGUITIES',
        '  none',
        '──────────────────────────────────────',
        'VERDICT   1 contradiction · 1 tension · 0 ambiguities'
      ]}
    ]},
  {group: 'skills', id: 'skill-blueprint', title: '/blueprint', source: 'skills/blueprint/SKILL.md steps 3 and 4',
    override: 'The next-step [DECIDE] has 4 options (A2H gives 2 or 3).',
    what: 'An [INFORM] of five lines or fewer (G1), then the next step as a [DECIDE].',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | blueprint]'},
      {lead: 'INFORM', md: 'PASS. notifications.blueprint.md has 9 invariants, 6 types, and 2 state machines.'},
      {action: 'Reply A, B, C, or D.'},
      {options: [
        {k: 'A', name: 'Review Decisions added', rec: true, why: 'I added 4 decisions that you did not state.'},
        {k: 'B', name: '/quiz-plan', why: 'steps from the blueprint.'},
        {k: 'C', name: '/quiz-plan-execute', why: 'build with the scenarios as failing tests.'},
        {k: 'D', name: '/pdlc:intake', why: 'the pdlc specs lead after intake.'}
      ]}
    ]},
  {group: 'skills', id: 'skill-decompose', title: '/decompose', source: 'skills/decompose/SKILL.md steps 3 and 4',
    what: 'An [INFORM] of five lines or fewer (G1), then the next step as a [DECIDE].',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | decompose]'},
      {lead: 'INFORM', md: 'Ready with 1 accepted leak. 5 volatilities contained, 7 components.'},
      {action: 'Reply A, B, or C.'},
      {code: ['notifications.design.md']},
      {options: [
        {k: 'A', name: '/blueprint', rec: true, why: 'an agent-ready spec, the usual next step.'},
        {k: 'B', name: '/argue', why: 'finds contradictions in the design.'},
        {k: 'C', name: '/quiz-plan', why: 'a change plan from the walls.'}
      ]}
    ]},
  {group: 'skills', id: 'skill-vet-gate', title: '/vet review gate', source: 'skills/vet/SKILL.md Phase 3',
    override: 'The tables can have more than 15 lines and more than two columns.',
    what: 'The suite for your review: the rubric and the prompts. Reply go, or an edit.',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | vet:gate]'},
      {lead: 'DECIDE', md: 'The suite for /quiz has 5 rubric items and 6 prompts.'},
      {action: 'Reply `go`, or an edit such as `drop R4`.'},
      {md: '| id | kind | weight | criterion |\n|---|---|---|---|\n| R1 | check | 3 | One question in each message |\n| R2 | judge | 2 | Each option ends in its cost |\n| R3 | check | 2 | Echo line after each answer |\n| R4 | judge | 1 | Recommends only on evidence |\n| R5 | check | 1 | Confirm before the work |'}
    ]},
  {group: 'skills', id: 'skill-vet-models', title: '/vet models', source: 'skills/vet/SKILL.md Phase 3b',
    override: 'Asks two questions in one message.',
    what: 'The model question before each run.',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | vet:models]'},
      {lead: 'DECIDE', md: 'Which models run this eval?'},
      {action: 'Reply with two letters, for example A A.'},
      {md: '**1. The skill\'s model**'},
      {options: [
        {k: 'A', name: 'Session model', rec: true, why: 'the skill usually runs on it.'},
        {k: 'B', name: 'Haiku', why: 'tests a smaller model. Results are not like your sessions.'}
      ]},
      {md: '**2. The judges\' model**'},
      {options: [
        {k: 'A', name: 'Same as the runs', rec: true, why: 'a weaker judge adds noise.'},
        {k: 'B', name: 'Opus', why: 'a stronger judge. Costs more.'}
      ]}
    ]},
  {group: 'skills', id: 'skill-vet-done', title: '/vet result', source: 'skills/vet/SKILL.md Phase 6',
    what: 'An [INFORM] of a few lines: the verdict, the scores, and the path of the report.',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | vet]'},
      {lead: 'INFORM', md: '/quiz passes. Grade B, settled at run 4.'},
      {action: 'None.'},
      {items: [
        {label: 'Scores', md: 'quality 0.86, stability 0.91, cost 0.72.'},
        {label: 'Weakest', md: 'the echo line after a typed answer.'},
        {label: 'Report', md: '`evals/quiz/report.md`'}
      ]}
    ]},
  {group: 'skills', id: 'skill-probe', title: '/probe', source: 'skills/probe/SKILL.md Phase 4 step 5',
    what: 'An [INFORM] of five lines or fewer (G1). Counts by severity, the worst finding, and the path.',
    type: 'chat', blocks: [
      {anchor: '[workshop-jj-portal | main | probe]'},
      {lead: 'INFORM', md: '7 findings: 1 high, 3 medium, 3 low. The verify pass removed 2.'},
      {action: 'None.'},
      {md: 'Worst: a member can book a class after the cut-off time.'},
      {code: ['probe-report.md']}
    ]},
  {group: 'skills', id: 'skill-improve-writing', title: '/improve-writing', source: 'skills/improve-writing/SKILL.md Phase 5',
    what: 'The report table of a rewrite. "not measured" when /vet did not run.',
    type: 'chat', blocks: [
      {anchor: '[pskills | main | improve-writing]'},
      {lead: 'INFORM', md: '/quiz is rewritten in the declarative form.'},
      {action: 'None.'},
      {md: '| Item | Value |\n|---|---|\n| Body words | 1549 → 212 (budget 200 + 12) |\n| Form check | PASS |\n| Vet | not measured |'}
    ]},
  {group: 'skills', id: 'skill-code-triage', title: '/code-triage', source: 'skills/code-triage/SKILL.md Outputs',
    what: 'Each new issue with its link, and each rejected function. A first run asks before it files.',
    type: 'chat', blocks: [
      {anchor: '[glmaccounting | main | code-triage]'},
      {lead: 'AUTHORIZE', md: 'First run here. I drafted 3 code-health issues.'},
      {action: 'Reply yes to file them.'},
      {items: [
        {label: 'PostJournal', md: 'nested branches for each tax type. Fix: one method for each case.'},
        {label: 'Reconcile', md: 'five exits from one loop. Fix: guard clauses.'},
        {label: 'Rejected', md: 'MapAccount, a flat lookup switch that reads with ease.'}
      ]}
    ]},
  {group: 'skills', id: 'skill-codescore', title: '/codescore', source: 'skills/codescore/SKILL.md Done when',
    what: 'The reply names the worst functions, each with its location and its cause.',
    type: 'chat', blocks: [
      {anchor: '[glmaccounting | feature/gst | codescore]'},
      {lead: 'INFORM', md: 'The branch made 2 functions harder to read.'},
      {action: 'None.'},
      {items: [
        {label: 'PostJournal', md: 'cognitive 14 → 31. A new branch for each GST rate.'},
        {label: 'ApplyRounding', md: 'nesting 3 → 5. Two loops inside a try.'}
      ]},
      {code: ['src/Ledger/Journal.cs:118', 'src/Ledger/Rounding.cs:40']}
    ]},
  {group: 'skills', id: 'skill-risk-review', title: '/risk-review', source: 'skills/risk-review/SKILL.md Outputs',
    what: 'The gate state, and each high-tier item in one line. The detail goes in the page and the PR comment.',
    type: 'chat', blocks: [
      {anchor: '[pskills | pr-212 | risk-review]'},
      {lead: 'INFORM', md: 'Gate: blocked. 1 high-tier change needs a person.'},
      {action: 'Read the high item, then release the gate.'},
      {items: [
        {label: 'High', md: 'sync_shared.py now rewrites paths in each copy of the protocol.'},
        {label: 'Page', md: '`review.html`'}
      ]}
    ]},
  {group: 'skills', id: 'skill-soft-ui', title: '/soft-ui', source: 'skills/soft-ui/SKILL.md Done when',
    what: 'An [INFORM] of five lines or fewer, with the page path or link.',
    type: 'chat', blocks: [
      {anchor: '[solargeek | main | soft-ui]'},
      {lead: 'INFORM', md: 'November export beat import by 212 kWh. The page shows each day.'},
      {action: 'None.'},
      {code: ['november-energy.html']}
    ]}
];
