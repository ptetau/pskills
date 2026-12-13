# The questions of /quiz-plan

`/quiz-plan` asks each question in the form of [[quiz]]. It uses the picker when the session
has it, and plain markdown when it does not. It asks one question in each message, and writes
a `✓` echo of each answer before the next question. [[quiz]] gives the parts of a question,
the fallback layout, the echo forms, and how to read a reply. These five points are
different.

1. **No total.** You do not know how many questions the plan needs. The picker question ends
   with ` (question N)`. The fallback heading is `**Question N · Label**`. Each echo is
   `✓ N Label → Choice`.
2. **No fixed list and no maximum.** An answer can open a new question. Ask in the words of
   the user.
3. **Open questions.** Ask for a sentence, a command, or a path in plain prose, also when the
   session has the picker: the heading, the question, then `Reply with <what is needed>.` Use
   the picker only for 2 to 4 real options. Do not invent options.
4. **Recommendations.** The codebase counts as evidence. Mark an option `[RECOMMENDED]` only
   when a fact from the code, a constraint, or a risk points to it, and name that fact in the
   sentence of the option.
5. **The end.** When no question remains, show each answer as a bulleted echo line, with the
   numbers as `N/T`, and no code block. Then get the go-ahead. With the picker: one `Confirm`
   question with `Write the plan` and `Change one`, and no recommendation. In the fallback:
   *"I will write the plan unless you say `wait`."* If the user changes an answer, ask only
   the question that the change opens.

## What the plan needs

`plan-template.md` shows each field. Ask about a field only when the words of the user and the
code do not give it. These are the usual gaps:

- The outcome in one sentence, and the problem that the change solves.
- The files, and what is out of bounds.
- The riskiest part.
- The build, test, and lint commands, and the conventions.
- How the user will examine the result, and the rollback.
- The branch.
- The closest past change, and what broke then.
- The other approaches, only when two or more are possible.

An answer needs a follow-up in these conditions:

- The answer is hedged ("probably", "I think").
- The answer gives an outcome with no mechanism.
- The answer covers only the usual path.
- The answer assumes a fact about the code that you did not confirm.
 When the user is not sure about the code, read the
code and report what you find.

## Example of a fallback question

**Question 3 · Location**
Where does the rate-limit middleware live?

- **A · internal/api/middleware/ [RECOMMENDED]**: sits next to the existing logging
  middleware, so reviewers recognise the pattern and no new package is necessary, but it
  ties the limiter to that folder's conventions.
- **B · a new top-level package**: for example `pkg/ratelimit/`, which is good if the
  limiter becomes a reusable module, but it adds an import path for a first version.
- **C · not sure**: I will read the code and tell you what I find before I select a
  location, but this costs one more round.

Reply A, B, or C. You can add a note.
