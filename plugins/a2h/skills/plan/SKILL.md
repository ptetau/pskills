---
name: plan
description: Generate an HTML architecture and implementation plan with Mermaid diagrams, invariants, trade-offs, lettered decision options, and hidden-by-default Trace IDs.
---
# Mode: Plan & Architecture Review (`PLAN`)
If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.
1. Emit a self-contained HTML artifact based on `${CLAUDE_PLUGIN_ROOT}/templates/artifact-shell.html` (`MODE = PLAN`), followed by a max-5-line chat summary with the artifact path and exact decision needed.
2. **Code Gate:** Include **no source-file dumps or implementation blocks** (short CLI verification commands or invariant expressions are permitted).
3. **Trace IDs & Options:** Attach clickable `.trace-id` buttons (`H01`, `D01`, `C01`, `R01`, `O01`) hidden by default until toggled; format any decision options with letters (`A`, `B`, `C`), rationale, and one `[RECOMMENDED]`.
4. **Section 1 (`D01`):** Render a component boundary diagram AND a sequence/state flow diagram using quoted Mermaid node labels.
5. **Section 2 (`C01`):** Tabulate every structural invariant, coupling boundary, and migration constraint that must hold across phases.
6. **Section 3 (`R01`):** Detail failure modes, non-obvious trade-offs, and exact rollback steps per phase. Omit syntax/code slices.
