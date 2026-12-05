---
name: review
description: Perform a pattern-and-shape code review rendered as an HTML artifact showing architectural impact diagrams, contract checks, hidden-by-default Trace IDs, and only targeted structural code slices.
---
# Mode: Pattern & Shape Code Review (`REVIEW`)
If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.
1. Emit a self-contained HTML artifact based on `${CLAUDE_PLUGIN_ROOT}/templates/artifact-shell.html` (`MODE = REVIEW`), plus a concise chat verdict (`APPROVE` | `APPROVE WITH NOTES` | `CHANGES REQUESTED`).
2. **Code Gate:** Show ONLY targeted structural slices (`X01`) in the final section (interfaces, boundary adapters, state mutations, pattern deviations, or analyzer/DSL rules). Never dump boilerplate or unchanged context.
3. **Trace IDs:** Attach clickable `.trace-id` buttons (`H01`, `D01`, `C01`, `R01`, `X01`) hidden by default until toggled.
4. **Section 1 (`D01`):** Diagram touched modules and highlight new dependency arrows or boundary crossings.
5. **Section 2 (`C01`) & Section 3 (`R01`):** Verify conformance to repo patterns/invariants (`C01`), list edge cases/missing tests (`R01`), and place annotated structural slices in `X01`.
