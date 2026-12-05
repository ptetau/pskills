---
name: lang
description: Present language design, DSL, static analyzer, or compiler add-on specifications as an HTML artifact with pipeline diagrams, formal grammar, AST/IR shapes, valid/invalid examples, and hidden-by-default Trace IDs.
---
# Mode: Language / DSL / Add-On Specification (`LANG-SPEC`)
If the A2H protocol is not in your context, read `${CLAUDE_PLUGIN_ROOT}/PROTOCOL.md` and `~/.a2h/overrides.md` first.
1. Emit a self-contained HTML artifact based on `${CLAUDE_PLUGIN_ROOT}/templates/artifact-shell.html` (`MODE = LANG-SPEC`).
2. **Code Gate (Syntax Required):** Syntax and examples are primary deliverables—include formal grammar/syntax rules, AST/IR representations, and canonical examples in `X01`.
3. **Trace IDs & Options:** Attach clickable `.trace-id` buttons (`H01`, `D01`, `C01`, `R01`, `O01`, `X01`) hidden by default until toggled; format any design decisions with lettered options (`A`, `B`, `C`) + rationale + `[RECOMMENDED]`.
4. **Section 1 (`D01`):** Diagram Source -> Parse -> Type/Semantic Check -> IR/Lowering -> Target/Diagnostic.
5. **Section 2 (`C01`) & Section 3 (`R01`):** Present typing/scoping invariants and diagnostic codes (`C01`), plus grammar ambiguities and decidability trade-offs (`R01`).
6. **Section 4 (`X01`):** Provide formal grammar (EBNF) and side-by-side **Valid** vs. **Invalid (with expected error/diagnostic)** examples.
