# The format of /quiz-propose

`/quiz-propose` writes three kinds of reply: the list, the expansion, and the start. Each
reply is markdown, not a code block. The fences below show the layout only.

## The decisions

Plan the decisions in this order, and skip each decision that the request or the code
settles:

1. **Purpose and audience**: what the work is for, and who it is for.
2. **Style**: the tone, the look, or the conventions.
3. **Scope**: the size, and what is in or out.
4. **Focus**: what comes first.
5. **Next step**: the output format, or where the work goes.

A decision can split in two when both parts change the work. Name each line by its topic,
for example `Checkout`.

## The list

The first reply is the list. The list is a `[DECIDE]` turn whose default is each proposal.
The list shows no options, because the options come when the user expands a number. The
list obeys the A2H limits of a chat reply: 15 lines and 150 words.

```
[repo | context | quiz-propose:list]
**[DECIDE]** I propose 5 answers, most consequential first.
**Action Needed:** Reply `go`, or the numbers to expand, for example `2, 4`.
1. **Audience**: on-call engineers, not managers.
2. **Data source**: your existing metrics store. (guess)
3. **Refresh**: live, every 5 seconds.
```

- Each line is `N. **Label**: the answer.` The label has one or two words. The answer has at
  most 15 words, in the words of the user.
- If nothing that the user said or the code shows points to the answer, end the line with
  `(guess)`.
- Rank by the rework that a wrong answer causes. The answer that changes the most work
  comes first. Put at most 7 lines in the list. Drop the lowest-ranked decisions.
- Number the lines once. Do not renumber or re-rank them after a change.

## The expansion

When the user replies with numbers, write one block for each number, in the order that the
user wrote them.

```
[repo | context | quiz-propose:expand]
**[DECIDE]** Here are the reasons and options for 2.
**Action Needed:** Reply a letter for each number, for example `2B`, or `go`.
**2 · Data source**: I proposed your existing metrics store.
**Why:** A guess. You named no source, and a new pipeline doubles the work.
**Options**
- **A · Existing store**: needs no new service, but the charts show only what it records.
- **B · New pipeline**: records exactly what you need, but it adds a service to run.
- **C · Sample data**: gives a demo today, but it shows nothing real.
```

The anchor, the type line, and the **Action Needed** line come before the first block, in
the order of the A2H protocol. This format has priority over the A2H limits of length: each
block has at most 6 lines, and the reply has no other limit.

- Option A is the current answer of that number. Give 2 or 3 options, with a label of 1 to
  5 words. A letter belongs to the latest expansion of its number.
- Each option has one sentence that ends with its trade-off.
- **Why** names the evidence: a quote from the user, or a fact from the code. If there is
  none, **Why** starts with `A guess.` and no option has `[RECOMMENDED]`. Otherwise mark A
  with `[RECOMMENDED]` after its label.
- A block has at most 6 lines.

## The replies

| The user writes | Meaning |
|---|---|
| `go` | Start. A number that the user expanded and did not answer keeps its proposal. |
| `2, 4, 7` | Expand numbers 2, 4, and 7. |
| `2B 4A` | Use option B for number 2 and option A for number 4. |
| `3 = dry and funny` | Use these words as the answer to number 3. |
| `2B go` | Apply the change, then start without a second look. |

Accept the same replies in other forms, for example `Option B for 2`. If a reply is not
clear, ask one question in plain prose.

## After a change

When a reply changes an answer and does not say `go`, show the full list again. Use the
anchor mode `quiz-propose:list`. Make the type sentence name the changes, for example
`**[DECIDE]** I changed 1 and revised 4.` The **Action Needed** line stays the same.

- Write `(changed)` at the end of each line that the user changed. The mark replaces
  `(guess)`.
- If a change made another line wrong, correct that line and write `(revised)` at its end.
- If a change opens a new decision, add a line at the end of the list and write `(new)`.
- A number that the user expanded and did not answer keeps its proposal.

## The start

After `go`, write one sentence on what the answers mean, for example "So I will write X,
with Y, and without Z". Then start the work.
