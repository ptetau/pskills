---
name: learn
description: Explain unfamiliar technical concepts or systems as an HTML mental-model artifact anchored to systems the user already knows, with hidden-by-default Trace IDs.
---
# Mode: Mental-Model & Concept Builder (`LEARN`)
If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.
1. Emit a self-contained HTML artifact based on `${CLAUDE_PLUGIN_ROOT}/templates/artifact-shell.html` (`MODE = LEARN`).
2. **Code Gate:** Include **no source-file dumps or implementation blocks** unless the concept is inherently syntactic.
3. **Trace IDs:** Attach clickable `.trace-id` buttons (`H01`, `D01`, `C01`, `R01`) hidden by default until toggled.
4. **Section 1 (`D01`):** Visualize the runtime loop, state machine, or data flow in one clear diagram.
5. **Section 2 (`C01`) & Section 3 (`R01`):** Explain the core invariant and compare it directly to familiar systems (`C01`), then tabulate when this design shines, when it breaks down, and what knobs govern it (`R01`).
