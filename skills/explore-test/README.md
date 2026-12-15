# `/explore-test` — Exploratory Tester

`/explore-test` does autonomous, exploratory bug hunting in a running app. First, `explore-test` reads
the docs and specs, the commit history, and the code. From these sources, `explore-test` builds
an app map and derives the user-facing feature flows. Then `explore-test` starts a **flow ×
dimension** matrix of read-only probe agents (a fan-out, through a `Workflow`). Each agent
first examines the code statically. Then the agent drives the live app with no
destructive action, and records surprises and bugs with a repro and evidence.

An adversarial verify pass removes the false positives. Then `explore-test` writes a Markdown
report, ranked by severity, and a machine-readable JSON findings file.

Each probe agent is strictly read-only. A probe agent must not change the target app.

**Example**

```
/explore-test the staging checkout flow at https://staging.example.com
```

`explore-test` maps `checkout`, `sign-up`, and `apply-discount-code` as feature flows. Then
`explore-test` starts one read-only agent for each (flow, quality-dimension) cell. The quality
dimensions are functional, robustness, security, perf, a11y, and ux. Then `explore-test` runs the
adversarial verify pass on the raw findings, and writes these two files:

- `explore-test-report.md`: the ranked findings, with a repro and evidence for each finding.
- `explore-test-findings.json`: the findings, which validate against
  `explore-test/references/findings.schema.json`.
