# The format of /quiz-pick

`/quiz-pick` writes two files, builds one page with `/soft-ui`, and reads the answers that
the page sends. `examples/` has a finished set of files.

## The rows

`<name>.proposals.json` is a JSON list with one row for each decision. Write at most 7 rows.

| Field | Content |
|---|---|
| `n` | The rank, from 1. Rank by the rework that a wrong answer causes. The answer that changes the most work is number 1. |
| `head` | The label of the decision, in one or two words. |
| `answer` | The proposal, in at most 15 words, in the words of the user. |
| `basis` | `evidence` or `guess`. Write `guess` when nothing that the user said or the code shows points to the answer. |
| `why` | The evidence in one or two sentences: a quote from the user, or a fact from the code. For a guess, start with `A guess.` |
| `options` | 2 or 3 options. Option A is the proposal. |

Each option has `id` (`A`, `B`, or `C`), `label` (1 to 5 words), and `text` (one sentence
that ends with the trade-off of the option). Add `recommended: true` to option A only when
`basis` is `evidence`.

- Check these topics for open decisions: purpose and audience, style, scope, focus, and next
  step. The list is a checklist, not the rank. A decision can be about any topic, for example
  a checkout or a build. Skip each decision that the request or the code settles.
- `evidence` means that the words of the user, or the code, state the answer or eliminate
  the options. An inference is a `guess`.
- A fact that only the user has, such as a price or an opening time, is also a decision.
  Propose a marked placeholder, and write `guess`.

## The page

`<name>.page.yaml` is the same for each quiz. Change only the title and the data file.

```yaml
title: <the request, in a few words>
subtitle: Tap a line to see why and its options. Press Send when you agree.
theme: android
width: narrow
data:
  p: <name>.proposals.json
layout:
- stats: {data: p, by: basis}
- pick: {data: p, head: head, answer: answer, options: options, why: why, basis: basis}
- send: {}
```

1. Run `python3 <soft-ui>/scripts/softui.py render <name>.page.yaml --shot <name>.png`. Make
   sure that the last line says `check ok` and `fits phone`. The screenshot has desktop width.
   Look at it one time.
2. With the Artifact tool, publish the page file with the icon `quiz`. Follow the rules of the
   tool:
   - The claude-artifacts server needs a full document with a doctype. Thus, render without
     `--artifact`.
   - Add its `claude:search` meta tag after the title.
   - Declare `db` for the page after you publish it, because **Send** needs it.
   - A tool that takes a page with no `html` element can take the `--artifact` form.
3. Without the Artifact tool, add `--inline` and `-o <name>.page.html`. Give the user the
   path of the file, in a fenced block. The page shows only **Copy**.

## The reply to the user

Write an A2H `[DECIDE]` turn of five lines or fewer. The options are on the page, so this
format has priority over the A2H rule that a `[DECIDE]` lists options. In the anchor, write
`none` for a project with no repository.

```
[repo | context | quiz-pick:page]
**[DECIDE]** I propose 7 answers on one page.
**Action Needed:** Tap the lines that you doubt, then press Send.
<the link of the Artifact, or the path of the file>
```

Without the Artifact tool, the action is: press **Copy**, then paste the reply here.

## Read the answers

1. If the user says that they sent the answers, read the document `answers` in the
   collection `quiz`. Use the `ArtifactData` tool, the action `get`, and the URL of the
   page. If the document is missing, ask the user to press **Send** again, or to paste the
   reply.
2. If the user pasted a reply such as `2B 4C go`, read it. A letter after a number picks that
   option of that row. A row with no letter keeps its proposal.
3. A reply with no `go` changes the answers and does not start the work. Show the full list
   in the chat, as the next section says, and ask for `go`.
4. After `go`, write one sentence on what the answers mean, for example "So I will write X,
   with Y, and without Z". Then start the work.

## Show the full list in the chat

Use the anchor mode `quiz-pick:list`. Write a `[DECIDE]` sentence that names the changes, for
example "I changed 1 and 3." Then write the **Action Needed** line. It says: reply `go`, or name
more rows.
Then write one line for each row, in the same rank: `N. **Label**: the answer.`

- Write `(changed)` at the end of each row that the user changed.
- If a change makes another row wrong, correct that row and write `(revised)` at its end.
  For example, a change of the audience can make a style row wrong.
- If a change opens a new decision, add a row at the end and write `(new)`.

## The fields of the answers document

The document has these fields:

```json
{
  "quiz": "Visual quiz-propose",
  "generatedAt": "2026-12-17T11:30:00.000Z",
  "answers": [
    { "id": 2, "label": "Reply path", "answer": "Buttons, Copy only",
      "choice": { "id": "B", "label": "Buttons, Copy only" }, "changed": true, "basis": "evidence" }
  ],
  "reply": "2B go",
  "summary": { "total": 7, "changed": 1 }
}
```
