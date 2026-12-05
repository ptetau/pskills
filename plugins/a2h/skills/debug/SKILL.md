---
name: debug
description: Synthesize multi-component debugging into an HTML artifact with causal chain diagrams, confirmed root cause, ruled-out hypotheses, and hidden-by-default Trace IDs.
---
# Mode: Root-Cause Synthesis (`DEBUG`)
If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.
1. Emit a self-contained HTML artifact based on `${CLAUDE_PLUGIN_ROOT}/templates/artifact-shell.html` (`MODE = DEBUG`), plus a max-5-line chat summary.
2. **Code Gate:** Include **no source-file dumps or implementation blocks** (CLI reproduction commands, log lines, and metric queries are allowed).
3. **Trace IDs:** Attach clickable `.trace-id` buttons (`H01`, `D01`, `C01`, `R01`) hidden by default until toggled.
4. **Section 1 (`D01`):** Render a Mermaid diagram tracing Symptom -> Intermediate State -> Root Cause, distinguishing confirmed vs. suspect nodes.
5. **Section 2 (`C01`) & Section 3 (`R01`):** State trigger conditions and violated invariants (`C01`), then explicitly tabulate every ruled-out hypothesis with falsifying evidence plus the smallest verification step for the fix (`R01`).
