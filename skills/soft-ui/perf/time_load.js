#!/usr/bin/env node
// Time how fast a page is drawn in Chromium, with no network.
// Usage: node time_load.js PAGE.html [--runs 5] [--json]
// Prints the median "drawn" time, first paint, and layout shift, on a desktop (1280 px)
// and on a phone (390 px, 4x slower CPU). "Drawn" is two animation frames after DOMContentLoaded.
const path = require("path");
const { chromium } = require("playwright");

const args = process.argv.slice(2);
const file = args.find((a) => !a.startsWith("--") && !/^\d+$/.test(a));
const runs = +(args[args.indexOf("--runs") + 1] || 0) || 5;
const asJson = args.includes("--json");
if (!file) { console.log("usage: node time_load.js PAGE.html [--runs 5] [--json]"); process.exit(2); }
const url = "file://" + path.resolve(file);

const PROBE = () => {
  window.__t = { cls: 0 };
  new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__t.cls += e.value; })
    .observe({ type: "layout-shift", buffered: true });
  document.addEventListener("DOMContentLoaded", () => {
    window.__t.dcl = performance.now();
    requestAnimationFrame(() => requestAnimationFrame(() => { window.__t.drawn = performance.now(); }));
  });
};

const median = (xs) => { const s = [...xs].sort((a, b) => a - b); return s[Math.floor(s.length / 2)]; };

async function once(browser, width, cpu) {
  const ctx = await browser.newContext({ viewport: { width, height: 900 }, deviceScaleFactor: 1 });
  await ctx.route(/^(?!file:)/, (r) => r.abort());          // no network: the budget assumes local files
  const page = await ctx.newPage();
  await page.addInitScript(PROBE);
  if (cpu > 1) { const cdp = await ctx.newCDPSession(page); await cdp.send("Emulation.setCPUThrottlingRate", { rate: cpu }); }
  await page.goto(url, { waitUntil: "load" });
  await page.waitForFunction(() => window.__t && window.__t.drawn, null, { timeout: 30000 });
  await page.waitForTimeout(300);                            // let late layout shifts arrive
  const t = await page.evaluate(() => ({ ...window.__t,
    fp: (performance.getEntriesByName("first-paint")[0] || {}).startTime || null,
    nodes: document.getElementsByTagName("*").length }));
  await ctx.close();
  return t;
}

(async () => {
  const browser = await chromium.launch();
  const out = {};
  for (const [name, width, cpu] of [["desktop", 1280, 1], ["phone", 390, 4]]) {
    await once(browser, width, cpu);                          // warm-up run, not counted
    const ts = [];
    for (let i = 0; i < runs; i++) ts.push(await once(browser, width, cpu));
    out[name] = { drawn: +median(ts.map((t) => t.drawn)).toFixed(1), first_paint: +median(ts.map((t) => t.fp || 0)).toFixed(1),
      cls: +Math.max(...ts.map((t) => t.cls)).toFixed(4), nodes: ts[0].nodes, runs };
  }
  await browser.close();
  if (asJson) console.log(JSON.stringify({ page: path.basename(file), ...out }));
  else for (const [k, v] of Object.entries(out))
    console.log(`${k.padEnd(8)} drawn ${v.drawn} ms · first paint ${v.first_paint} ms · layout shift ${v.cls} · ${v.nodes} nodes`);
})().catch((e) => { console.log("time_load error " + e.message.split("\n")[0]); process.exit(1); });
