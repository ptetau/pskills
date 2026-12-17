# `/quiz-pick`: approve proposed answers on a phone page

`/quiz-pick` is the visual twin of [`/quiz-propose`](../quiz-propose/README.md). It does
the same thinking, but it shows the proposals on one page that you tap. The page uses the
[`/soft-ui`](../soft-ui/README.md) `android` theme. This theme has Material 3 colours, system
fonts, and 48 dp touch targets. A Send bar at the bottom is in reach of your thumb.

## When to use it

- You use a phone, and you want to approve answers more than to type them.
- You expect to dispute only a few of the proposals.

For a text list in the chat, use `/quiz-propose`. For options that differ in how they look,
use [`/quiz-visual`](../quiz-visual/README.md).

## How to start

```
/quiz-pick a dashboard that shows real-time API health metrics
```

## What happens

1. **Page.** You get a link. The page lists at most 7 proposals, most consequential first.
   Each line has the proposed answer and a badge: `evidence` (green) or `guess` (amber).
   Look at the guesses first. `examples/` has the files of a finished page, and a phone
   screenshot of it with line 4 changed.
2. **Open.** Tap a line to see why the agent chose the answer, and the lettered options.
   Option A is the proposal.
3. **Pick.** Tap an option to change the answer. The line shows the new answer and a
   `changed` badge. The bar at the bottom counts your changes, for example
   `2 changed of 7: 2B 4C`. Tap the option A to go back.
4. **Send.** Press **Send**. Send is the `go`: the agent reads your answers and starts the
   work. A line that you did not change keeps its proposal.
5. **No Artifact?** The page is a file and shows only **Copy**. Copy puts `2B 4C go` in your
   clipboard. Paste it in the chat.

Your picks stay in the browser. A reload does not lose them.

## How it differs from the other quizzes

| Skill | You see | You answer by |
|---|---|---|
| `/quiz` | One question in each message | A letter for each question |
| `/quiz-propose` | One list of proposals in the chat | `go`, or the numbers to expand |
| `/quiz-pick` | One page of proposals | Taps, then Send |

`/quiz-pick` needs `/soft-ui`. The tap parts (`pick` and `send`) and the `android` theme are
part of `/soft-ui`.
