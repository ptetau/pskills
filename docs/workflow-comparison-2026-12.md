# Coding workflows for engineering teams: industry practice in December 2026, compared with pdlc and slice

Date: 4 December 2026.

## Summary

The industry now puts its effort into the harness around the agent, not into the prompt.
The harness has short instructions, deterministic gates, an independent reviewer, isolated
sessions, and review depth set by risk. Review and verification, not code, are now the
bottleneck.

pdlc and slice already do the core of this practice. In three areas they are ahead of most
teams:

- Hooks enforce the separation of roles. The test writer cannot see the code, and the
  builder cannot change the tests.
- Each reviewer gets a packet for one remit, fails a change only inside its scope, and
  re-reviews only the diff.
- A bench measures the cost of pdlc and its catch rate on planted defects.

Three gaps are important:

1. pdlc writes each set of checks before the code (red-first). The best 2026 study found
   that red-first adds token cost for agents, but no clear quality gain. The slice workflow already
   dropped red-first.
2. Neither workflow uses mutation testing. Thoughtworks put mutation testing in "Adopt" in
   November 2026, as the guard against weak AI-written tests.
3. Neither workflow sets human review by risk. The pdlc workflow asks a person to approve each merge,
   and the slice workflow asks for no approval after the spec. The industry moves to a middle path:
   people review risky changes, and low-risk changes merge on the gates alone.

pdlc is a heavy form of spec-driven development (SDD), and slice is a light form. The
industry trend favours the light form for most work. The heavy form fits regulated,
long-lived, or multi-team systems, where traceability pays for its cost.

## How reliable the research is

An agent did the web research on 4 December 2026. The agent read most key sources
directly. Some numbers come only from news reports or vendor studies. This report marks
those numbers "(secondary)" or "(vendor)".

Two facts change the usual evidence base:

- DORA published no 2026 "State of AI-assisted Software Development" report. DORA paused
  its annual survey in September 2026 (secondary).
- METR calls its own 2026 productivity result "very weak evidence". The confidence
  intervals cross zero.

Thus, most "best practice" in 2026 is practitioner consensus, not measured fact. The
"Sources" section at the end gives the links.

## 1. Industry practice in December 2026

### Harness engineering

The main 2026 idea is "harness engineering". Thoughtworks (Technology Radar Vol. 35,
November 2026) and Birgitta Böckeler (martinfowler.com) use this name. The harness is the
environment around the agent: guides that steer it, and sensors that check it. The
practices are these:

- Give the agent a check that it can run, and ask for evidence, for example the output of a
  command.
- Enforce each hard rule with a hook, a deny rule, or CI. Do not put the rule in an
  instruction file.
- Use a reviewer in a fresh context that did not write the code.
- Turn each repeated agent mistake into a harness change (the "feedback flywheel").

Anthropic, OpenAI, and Google all publish guidance in this form.

### Specs

Light SDD is now built into the agents:

- Claude Code: "Interview me until you could write the spec", then write `SPEC.md`. Build
  in a fresh session, and review the diff against `SPEC.md`.
- Codex: plan mode, and a `PLANS.md` file for long work.
- The GitHub Copilot app (October 2026) supports specs.

Heavy SDD tools exist too: GitHub Spec Kit (version 1.0 in 2026), AWS Kiro, and OpenSpec.
OpenSpec is the only SDD tool on the Radar ("Trial"). The criticism of heavy SDD has three
parts:

- A large spec before any code is waterfall (Scrum.org, May 2026).
- Agents drift away from a spec toward "the stronger signals in the codebase" (O'Reilly
  Radar, 2026).
- Generated documents mislead agents. The Radar puts "AI-driven documentation sprawl" in
  "Caution".

### Tests

The evidence on test-first for agents is mixed:

- Böckeler (August 2026) ran agents with and without strict test-driven development (TDD).
  She found "no clearly discernable difference" in quality or mutation score. TDD cost
  about three times the tokens. Agents often skipped or faked the red step. Her sample is
  small, and she says so.
- One 2026 paper (TDDev) reports large quality gains from TDD infrastructure, at up to 25
  times the cost (secondary).
- Böckeler now recommends three practices: mutation testing, outcome monitoring, and
  "Approved Scenarios" that a person freezes.
- The Radar puts mutation testing in "Adopt", against "superficial AI-generated tests".
- Meta (October 2026) generates tests that must fail on risky diffs. Meta reports about
  60% true positives (vendor).

### Review

Each vendor now ships a fresh-context reviewer: Claude `/code-review`, Codex `/review`,
Cursor Bugbot, and Copilot code review. The Claude Code guidance warns that a reviewer
"will always find *something*". Thus, scope the review and skip style.

The data shows the review load:

- Faros (April 2026, about 22,000 developers): task throughput +34%, median time in review
  +442%, and incidents for each merged PR +243% (secondary).
- GitHub Octoverse (October 2026): agents started more than 40% of pull requests in
  September 2026 (secondary).

The Radar answers with three entries:

- "Human-in-the-loop theater" is in "Caution". A person who approves without real review
  adds delay but no safety.
- "Risk-tiered human oversight" is in "Trial". People review risky changes, and low-risk
  changes merge automatically.
- "Coding throughput as a measure of productivity" is in "Caution".

### Small changes, stacks, and parallel work

- GitHub made native stacked pull requests generally available in October 2026, with
  merge-queue support. The Radar puts stacked pull requests in "Caution", because a stack
  "can mask poor decomposition".
- Teams run many agents in parallel, each in its own git worktree or cloud sandbox. The
  Radar warns that review capacity limits this, and that worktrees can leave tangled
  branches.
- Practitioners agree that vertical slices are better than horizontal layers for agent
  tasks. This agreement comes from experience, not from a study.

### Traceability and provenance

- The usual record is git history plus requirement IDs that CI checks.
- The Linux kernel uses an `Assisted-by: AGENT:MODEL` trailer. Only a person can add
  `Signed-off-by`.
- Standards for the provenance of AI-written code are not mature. SLSA has no category for
  AI authorship.
- AI-written code still fails security tests often. Veracode (October 2026) reports a 62%
  pass rate.

### Context

- A 2026 study ("Evaluating AGENTS.md") found that generated instruction files did not
  help, and cost more than 20% extra. Human-written files helped only a little.
- The Radar puts "Agent instruction bloat" in "Caution", and "Progressive context
  disclosure" (skills that load on demand) in "Adopt".

## 2. The two pskills workflows

| Item | pdlc | slice |
|---|---|---|
| Purpose | A full lifecycle for a project, new or existing | A specification to committed code, one slice at a time |
| Unit of work | An intent, divided into changes. Each change covers one job, one capability, or one design spec | A vertical slice: one user story through each layer |
| Specs | Job, capability, and design specs that live with the code. Requirement IDs and statuses. Core rule 10: the specs can rebuild the project | One ratified `spec.md` with numbered requirements and decisions, then `slices.md` and `domain.md` |
| Human stops | Questions at `ready`, a contradiction, a file outside scope, a third failure, and the approval of each merge | The ratification of the spec, and a round limit that runs out |
| Test order | Red-first. Acceptance checks for the intent, then component checks for each change. Both are locked before code | Code first. Then a test writer that cannot see the code writes acceptance tests against the boundary |
| Separation of roles | Hooks: the test writer cannot read app code, and the builder cannot edit checks. The merge check fails if a check changed after its lock | Hooks: the implementer cannot read tests, and the test writer cannot read app code. Assertion messages stay hidden for two rounds |
| Review | Up to seven remits, each a fresh agent with one packet. Re-review covers only the diff and the earlier findings | One reviewer (Opus, high effort) for requirements, architecture, security, and tests. Findings go to their owner |
| Gate | `check_merge.py` in CI: checks pass, checks locked, interface in specs, review passed, requirements verified | `slice.py commit` refuses on a failed test, a regression, a failed security scan, or an open major finding |
| Proof | A GIF of each acceptance line in the real app, judged by a visual reviewer | Test results and review files |
| Delivery | Stacked branches and pull requests for each intent. The bottom of the stack merges first | One commit for each slice on the current branch. No pull request |
| Traceability | Commit trailers (`Intent`, `Change`, `Req`, `Ticket`), a commit hook, and `/pdlc:trace` in two directions | Test names `test_NNN_Sn_Rn_<what>` and a `Slice: Sn` trailer |
| Existing code | The recon agent maps the code into stub specs, and goes deep only where an intent needs it | Not designed for it |
| Measured cost | About $1.10 to $2.00, and 4.5 to 7.3 minutes, for one small intent on the `wordfreq` fixture. 5 of 5 planted defects caught | Not measured |

## 3. Comparison, practice by practice

| Practice (industry status) | pdlc | slice |
|---|---|---|
| Deterministic gates, not instructions (consensus) | Strong: guard hook, commit hook, `check_merge.py` in CI | Strong: guard hook and `slice.py commit`. Not in CI |
| Fresh-context reviewer (consensus) | Strong. Packets limit what each reviewer sees | Strong. One reviewer at high effort |
| Scoped review that does not always find "something" (consensus) | Strong. Scope rule, follow-ups become new intents, diff-only re-review | Medium. "Do not ask for behaviour that the spec does not ask for" |
| Light spec by interview (consensus) | Heavy. Intake, ready, and change stages before code | Light. One interview and one ratification |
| Red-first TDD (contested) | Required for each change | Dropped in pull request #34 (tests after the slice) |
| Human-frozen scenarios (Böckeler) | Close: acceptance lines are reviewed and locked | Close: the user ratifies the requirements, and tests follow them |
| Mutation testing ("Adopt") | Absent. The tests reviewer judges "Wrong versions" by reading | Absent. The reviewer judges "a plausible wrong version" by reading |
| Risk-tiered human review ("Trial") | Partial. A person approves each merge. The compliance remit is skipped when it has nothing to judge | Absent. No human review after the spec |
| Small batches and stacks (contested) | Stacks for each intent. One job or capability for each change counters weak decomposition | Small: one commit for each slice |
| Vertical slices (consensus) | Not exactly: a job change is vertical, but capabilities come first as separate changes | Yes, by design |
| Parallel agents in worktrees (common) | Reviewers run in parallel. Changes run in order | Slices run in order |
| Traceability in CI (good practice) | Ahead of the norm | Basic |
| Provenance of the agent (immature) | No agent or model trailer | No agent or model trailer |
| Short instructions, progressive disclosure ("Adopt") | Yes. Skills target 200 words, and a script checks the budget | Yes. Same budget rule |
| Harness evaluation ("Assess") | Ahead: bench, planted defects, and a regression gate | `/vet` is available, but no bench |
| Outcome monitoring (Böckeler) | Absent. The trailers make it cheap to add | Absent |

## 4. Where pskills is ahead

- **Information barriers between roles.**
  Most teams use a fresh reviewer. Few teams stop
  the builder from reading the tests, or the test writer from reading the code. Both
  pskills workflows enforce these barriers with hooks. The slice workflow also hides assertion messages
  for two rounds. Thus, the implementer works from the spec, and does not fit the code to
  the test.
- **Review that converges.** The "always finds something" problem is the most common
  complaint about AI review. The pdlc workflow answers it with three rules. A reviewer fails a change only
  inside its scope. A new wish becomes a follow-up intent. A re-review judges only the diff
  and the earlier findings.
- **The harness is measured.** The Radar only "assesses" harness evaluation. The pdlc workflow already
  has a bench with cost, time, planted defects, and a gate that blocks a regression. The
  speed plan used the bench to reject a cheaper reviewer model that looked equal but stopped
  runs early.
- **Traceability.**
  The industry norm is a ticket link in the pull request. The pdlc workflow links
  ticket, intent, requirement, check, and commit, checks the trailers with a hook, and
  answers "why does this code exist?" with `/pdlc:trace`.
- **Visible proof.**
  Antigravity and the Claude Code guidance ask for evidence such as a
  browser recording. The pdlc workflow records each acceptance line as a GIF and has a reviewer judge
  the frames.
- **Short instructions.** The skill budget of 200 words matches the 2026 evidence against
  long instruction files.

## 5. Where pskills lags or carries risk

- **Red-first cost in pdlc.**
  pdlc writes and locks checks before code for each change. The
  2026 evidence says that agents fake the red step and that red-first costs about three
  times the tokens. The pdlc workflow reduces the faking, because a separate agent writes the checks and
  a script confirms the red state. But nobody measured the cost against a test-after form
  with the same barriers. The slice workflow made this change without a measurement. The slice pull
  request #34 (tests after the slice) has no bench result.
- **Only a reader finds weak tests.**
  Each reviewer reads a test and judges whether it fails on a wrong version. Mutation testing measures the same thing with a tool. The bench
  seed "tests-weak-check" shows that the reviewer catches one planted case. One case is a
  small sample.
- **Human approval for each merge (pdlc).** At volume, approval of each merge risks
  "human-in-the-loop theater". The GIF and the review packets help a person to judge fast.
  But pdlc has no rule to send a person only the risky changes.
- **No human or CI gate after the spec (slice).** slice commits to the current branch. A
  team needs a pull request and a CI gate. The `slice-build.js` workflow also names the
  paths of one project, so a team must copy and edit it.
- **Spec weight and drift (pdlc).** Core rule 10 says that the specs can rebuild the
  project. Böckeler doubts that any tool achieves "spec-as-source". The pdlc workflow tests the claim
  with the bench `rebuild` command, which is a strong answer. The risks are spec sprawl in a
  large project, and the time from idea to first code.
- **Stacks.** pdlc stacks the changes of an intent. The Radar warns that stacks can hide
  poor decomposition. The rule "one job or one capability for each change" is a good
  counter. GitHub native stacks and merge queues are now available, and the
  `delivery-github` adapter does not use them yet.
- **No outcome data.** Neither workflow reports reverts, fix commits, or incidents after
  merge. The industry data says that incidents rise with AI throughput.

## 6. Recommendations

Each recommendation is an experiment. Measure it with the bench or `/vet` before you keep
it.

Each "Status" note gives the state on 5 December 2026, after the plan
`plans/archive/workflow-schema.plan.md`. Each built item is a project override or a preset.

1. **Add mutation testing as an optional check.** Add a config line for a mutation tool
   (for example `mutmut`, Stryker, or `cargo-mutants`), as slice did for the security scan.
   Give its survivors to the tests reviewer. Add more weak-test seeds to the bench.

   Status: built, off by default. `{"policy": {"mutation": "on"}}` turns it on in pdlc and
   in slice. The tools are mutmut and Stryker. Not measured.
2. **Measure red-first against test-after in pdlc.** Keep the acceptance checks first,
   because they freeze the scenarios that a person approved. Try component checks after the
   build, written blind. Compare cost and planted-defect catch with the gate.

   Status: built, off by default. `{"policy": {"test_order": "blind-after"}}` moves the
   component checks after the build in pdlc. Not measured.
3. **Add risk tiers to the pdlc merge.** For example, a person approves a change that
   touches authentication, stored data, a dependency, or a migration. Other changes merge
   when every gate passes. Make the tiers a design spec, so that each project can set them.

   Status: built, off by default. The preset `risk-tiered` asks a person to approve only a
   high-risk merge. A reviewer can raise the tier. Not measured.
4. **Give slice a team mode.** Add an option for one pull request for each slice. Add a CI
   check that runs the refusals of `slice.py commit`. Remove the project-specific
   paths from `slice-build.js`.

   Status: built, off by default. The preset `team` gives each slice a branch and a pull
   request. `slice.py gate Sn` runs the refusals in CI. `slice-build.js` names no project
   path.
5. **Use the trailers for outcome data.** Count reverts and fix commits for each intent and
   each change, from the `Intent` and `Change` trailers. Show the counts on the pdlc board.

   Status: built. `pdlc.py outcomes` and `slice.py outcomes` give the counts, and the board
   shows them. The `outcomes` key of the workflow names the trailers.
6. **Add an agent provenance trailer.** For example, `Assisted-by: claude-code:<model>`, as
   in the Linux kernel rule. The cost is one line in the commit-trailer convention.

   Status: built, off by default. `{"policy": {"provenance": "on"}}` makes the commit hook
   refuse a commit without `Assisted-by`.
7. **Try native stacked pull requests in the `delivery-github` adapter.** Keep the rule of
   one job or one capability for each change.

   Status: built, off by default. `{"policy": {"delivery": "native-stack"}}` selects it.
   `native_stack.py` makes the stack and queues its top. Not tested on GitHub.
8. **Bench slice.** slice has no cost or catch-rate numbers. Run it on the same fixtures as
   pdlc, so that a team can choose between the two workflows on data.

   Status: built. `run_bench.py e2e --harness slice` runs slice, and `--dry-run` spends
   nothing. No paid run yet.

## 7. Which workflow to use

| Situation | Use |
|---|---|
| A new app or feature, one developer or a small team, speed is important | slice |
| An existing codebase with many contributors | pdlc |
| Audits, regulated work, or a need to trace each line to a ticket | pdlc |
| A team that wants pull requests and CI gates today | pdlc, or slice after recommendation 4 (team mode) |
| A quick, one-off change | Neither. Use the plain agent with a fresh reviewer |

## Words used here

- **Harness**: the hooks, checks, reviewers, and instructions around an agent.
- **SDD (spec-driven development)**: a spec is written first, and the code follows from it.
- **Red-first**: a test is written and must fail before any code exists.
- **Decomposition**: the division of the work into parts.
- **Deterministic**: gives the same result each time, because a script decides, not a model.
- **Throughput**: the amount of work that a team finishes in a period.
- **Mutation testing**: a tool makes small faults in the code, and counts the faults that
  the tests do not catch.
- **Remit**: one area of review in pdlc, for example security or privacy.
- **Vertical slice**: one user story built through each layer of the app.
- **Stacked pull requests**: a chain of small pull requests, each on top of the one before.
- **Risk-tiered review**: people review only the changes that are risky.
- **Trailer**: a `Key: value` line at the end of a commit message.
- **Worktree**: a second working folder of the same git repository.

## Sources

- Thoughtworks Technology Radar Vol. 35 (November 2026): <https://www.thoughtworks.com/radar>
- Böckeler, "TDD inside the agent loop – theater or actual value?" (August 2026):
  <https://martinfowler.com/articles/exploring-gen-ai/tdd-in-the-agent-loop.html>
- Böckeler, "Harness engineering for coding agent users" (2026):
  <https://martinfowler.com/articles/exploring-gen-ai/harness-engineering.html>
- Böckeler, SDD tools (October 2025):
  <https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html>
- Claude Code best practices: <https://code.claude.com/docs/en/best-practices>
- Claude Code changes in 2026: <https://code.claude.com/docs/en/whats-new>
- OpenAI, "Harness engineering" (February 2026): <https://openai.com/index/harness-engineering/>
- Codex best practices: <https://learn.chatgpt.com/guides/best-practices>
- GitHub Universe 2026:
  <https://github.blog/news-insights/company-news/github-universe-2026-evolving-every-layer-of-the-stack/>
- GitHub stacked pull requests (October 2026):
  <https://github.blog/changelog/2026-10-06-stacked-pull-requests-generally-available>
- OpenSpec on the Radar: <https://www.thoughtworks.com/radar/tools/openspec>
- O'Reilly Radar, specs and an exit strategy (2026):
  <https://www.oreilly.com/radar/when-ai-writes-the-code-specifications-need-an-exit-strategy/>
- Scrum.org, SDD and waterfall (May 2026):
  <https://www.scrum.org/resources/blog/spec-driven-development-isnt-waterfall-unless-youre-using-it-way>
- METR update (February 2026): <https://metr.org/blog/2026-02-24-uplift-update/>
- DORA ROI report (May 2026): <https://www.infoq.com/news/2026/05/dora-roi-ai-assisted-dev-report/>
- DORA survey pause (September 2026, secondary): <https://waydev.co/dora-pauses-the-annual-survey/>
- Octoverse 2026 (secondary):
  <https://visualstudiomagazine.com/articles/2026/10/29/github-octoverse-agents-started-more-than-40-percent-of-september-pull-requests.aspx>
- Meta JiTTests (October 2026):
  <https://engineering.fb.com/2026/10/29/security/catching-bugs-before-they-land-jittestings-human-on-the-loop-approach-at-full-scale/>
- Veracode (October 2026):
  <https://www.veracode.com/press-release/veracode-finds-first-meaningful-gain-in-ai-code-security-since-2025-as-average-pass-rate-hits-62>
- Linux kernel rules for coding assistants: <https://docs.kernel.org/process/coding-assistants.html>
- Willison, "Agentic Engineering Patterns": <https://simonwillison.net/guides/agentic-engineering-patterns/>
- Repository facts: `plugins/pdlc/OUTLINE.md`, `plugins/slice/README.md`,
  `plugins/slice/REFERENCE.md`, `bench/reference.json`, and
  `plans/archive/pdlc-speed.plan.md`.
