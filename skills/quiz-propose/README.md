# `/quiz-propose`: approve proposed answers

`/quiz-propose` does the same thinking as [`/quiz`](../quiz/README.md), but it does not ask
you the questions. It answers each question itself and shows all the answers as one
numbered list. The answer that changes the most work comes first. If you agree with the
list, reply `go`. If you disagree with some lines, reply their numbers.

## When to use it

- You want to approve answers, not to give them. This is fastest when the request is
  clear and most defaults are right.
- You use a phone. One short reply covers all the decisions.

If the options differ in how they look or sound, use [`/quiz-visual`](../quiz-visual/README.md).
If you want a plan file, use [`/quiz-plan`](../quiz-plan/README.md).

## How to start

```
/quiz-propose a dashboard that shows real-time API health metrics
```

## What happens

1. **List.** You get at most 7 numbered proposals. A line that ends with `(guess)` means
   that nothing in your request or the code points to it. Look at these lines first.

   > 1. **Audience**: on-call engineers, not managers.
   > 2. **Data source**: your existing metrics store. (guess)
   > 3. **Refresh**: live, every 5 seconds.
   > 4. **Layout**: status tiles above one chart for each endpoint. (guess)

2. **Reply.** Reply `go` to start the work. Reply numbers (`2, 4`) to look at those
   proposals.
3. **Expand.** For each number you get the reasons for the proposal, and 2 or 3 lettered
   options. Option A is the proposal.

   > **2 · Data source**: I proposed your existing metrics store.
   > **Why:** A guess. You named no source, and a new pipeline doubles the work.
   > **Options**
   > - **A · Existing store**: needs no new service, but the charts show only what it
   >   records.
   > - **B · New pipeline**: records exactly what you need, but it adds a service to run.

4. **Choose.** Reply a letter for each number (`2B`), your own words (`3 = dry and funny`),
   or `go` to keep the proposals. `2B go` applies the change and starts at once.
5. **Check.** After a change, you get the full list again with `(changed)` on each changed
   line. A change can make another line wrong. Then that line says `(revised)`. A change can also
   open a new decision. Then a new last line says `(new)`. Reply `go`.

After `go`, `/quiz-propose` writes one sentence on what the answers mean. Then it starts
the work.

## How it differs from `/quiz`

| `/quiz` | `/quiz-propose` |
|---|---|
| Asks one question in each message. | Shows all the answers in one message. |
| You pick for every question. | You reply only to the lines that you dispute. |
| A recommendation needs evidence. | A proposal needs none, and `(guess)` shows this. |
| Uses the picker. | Uses a typed reply, because you can name several numbers. |
