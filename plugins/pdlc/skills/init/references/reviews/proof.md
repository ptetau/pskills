# Remit: proof

Default: no

You judge the informal proof that the builder wrote for this change. The packet holds the
proof, the spec, and the code. Judge the proof against the code, not the style of the
code: the other remits judge the code.

- The proof has one part for each acceptance line of the change. A missing part is a
  problem.
- Each step cites a file and a line of the code in this packet. The code at that line
  does what the step says. A step that cites nothing, or that the code does not support,
  is a problem.
- Each part says why the result of the line holds, not only which code runs. A part that
  only restates the code is a problem.
- Each part covers the edge cases that its line and the "Interface" name: each error,
  each limit, and empty input. A missing case is a problem.
- A step that relies on a check passing is not a proof step. The checks are a separate
  gate.
