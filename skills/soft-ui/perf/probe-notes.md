# Step 1 probe: can a static page be drawn in 80 ms at 4× CPU?

**Result: no.** The phone budget fails, also for the first screen only. The desktop budget passes.
Step 1 is blocked. This is the kill criterion of the plan.

## Method

- `make_probe.js` saved the drawn comparison report (`eval/report.yaml`) from Chromium. It changed
  each of the 4 canvas charts to an SVG with the same marks, removed all scripts, and set system fonts.
  The result is `static-probe.html` (79 KB, 701 elements).
- `time_load.js` loaded each page with no network, 1 warm-up run and then 5 runs. It reports the
  median "drawn" time: two animation frames after DOMContentLoaded.
- The phone is 390 px wide, with the CPU 4× slower (Chromium CPU throttling).

## Results (median of 5, in ms)

| Page | Desktop | Phone (4× CPU) |
|---|---|---|
| An empty page (`<p>hi`) | 24 | 78 |
| The current report (script draws it) | 161 | 661 |
| Static probe, full page | 46 | 216 to 239 |
| Static probe, `content-visibility: auto` after the first screen | not measured | 234 |
| Static probe, `contain: layout paint` on each node | not measured | 206 |
| Static probe, no CSS at all | not measured | 137 |
| Static probe, first screen only (119 elements) | 31 | 136 |

## What the numbers show

- **The floor:** an empty page needs 78 ms on the phone. Almost all of the 80 ms budget goes before
  the page has any content.
- **No CSS change can pass:** the probe with no CSS at all needs 137 ms. Pruning the CSS cannot do
  better than no CSS.
- **The first screen fails too:** 119 elements with the full CSS need 136 ms. Thus, the fallback that
  the plan offers ("budget for the first screen only") also fails.
- **What helps:** `contain: layout paint` saved about 25 ms. `content-visibility: auto` saved nothing
  that the noise does not hide. The CSS costs about 60 ms on the phone (46 KB of CSS).
- **The gain is still large:** the static page is 3 times faster than today on the phone (216 ms
  against 661 ms), and 3.5 times faster on the desktop (46 ms against 161 ms).

## Budgets that the data supports

- Desktop: drawn in 80 ms or less. The probe has 34 ms of margin.
- Phone at 4× CPU: drawn in 250 ms or less for the full page. Or: the page work, measured above the
  empty-page floor, is 160 ms or less.
