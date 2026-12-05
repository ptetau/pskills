#!/usr/bin/env node
// Make a static copy of a drawn soft-ui page, to time a page that needs no script.
// Usage: node make_probe.js PAGE.html OUT.html
// Each canvas becomes an SVG with the same marks (bars, points, lines, arcs, ticks, legend).
// All scripts are removed, and the fonts are system fonts.
const path = require("path");
const fs = require("fs");
const { chromium } = require("playwright");
const [src, out] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 }, reducedMotion: "reduce" });
  await page.goto("file://" + path.resolve(src), { waitUntil: "load" });
  await page.waitForFunction(() => window.__softui && window.__softui.done, null, { timeout: 30000 });
  await page.evaluate(async () => {   // draw each chart: scroll each one into view
    for (const c of document.querySelectorAll("canvas")) c.scrollIntoView();
    await new Promise((r) => setTimeout(r, 1500));
  });
  const html = await page.evaluate(() => {
    const NS = "http://www.w3.org/2000/svg", esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
    let marks = 0;
    for (const cv of [...document.querySelectorAll("canvas")]) {
      const ch = window.Chart && Chart.getChart(cv); if (!ch) continue;
      const W = cv.clientWidth, H = cv.clientHeight; let g = "";
      for (const sc of Object.values(ch.scales)) {
        const hz = sc.isHorizontal();
        sc.ticks.forEach((t, i) => {
          const p = sc.getPixelForTick(i), lab = [].concat(t.label).join(" ");
          g += hz ? `<text x="${p.toFixed(1)}" y="${(sc.bottom - 4).toFixed(1)}" text-anchor="middle" class="tk">${esc(lab)}</text>`
                  : `<text x="${(sc.position === "right" ? sc.left + 6 : sc.right - 6).toFixed(1)}" y="${(p + 4).toFixed(1)}" text-anchor="${sc.position === "right" ? "start" : "end"}" class="tk">${esc(lab)}</text><line x1="${ch.chartArea.left}" x2="${ch.chartArea.right}" y1="${p.toFixed(1)}" y2="${p.toFixed(1)}" class="gr"/>`;
          marks++;
        });
      }
      if (ch.legend && ch.legend.legendItems) ch.legend.legendItems.forEach((it, i) => {
        const b = ch.legend.legendHitBoxes[i]; if (!b) return;
        g += `<rect x="${b.left}" y="${b.top + 2}" width="10" height="10" fill="${it.fillStyle}"/><text x="${b.left + 14}" y="${b.top + 11}" class="lg">${esc(it.text)}</text>`; marks++;
      });
      ch.data.datasets.forEach((ds, di) => {
        const meta = ch.getDatasetMeta(di); if (meta.hidden) return;
        const col = (i) => [].concat(ds.backgroundColor)[i % [].concat(ds.backgroundColor).length] || "#888";
        if (meta.type === "line") g += `<path d="M${meta.data.map((e) => `${e.x.toFixed(1)} ${e.y.toFixed(1)}`).join("L")}" fill="none" stroke="${ds.borderColor}" stroke-width="2"/>`;
        meta.data.forEach((e, i) => {
          const p = e.getProps(["x", "y", "base", "width", "height", "horizontal", "startAngle", "endAngle", "innerRadius", "outerRadius"], true);
          if (meta.type === "bar") {
            const r = p.horizontal ? [Math.min(p.x, p.base), p.y - p.height / 2, Math.abs(p.x - p.base), p.height] : [p.x - p.width / 2, Math.min(p.y, p.base), p.width, Math.abs(p.base - p.y)];
            g += `<rect x="${r[0].toFixed(1)}" y="${r[1].toFixed(1)}" width="${r[2].toFixed(1)}" height="${r[3].toFixed(1)}" fill="${col(i)}"><title>${esc(ch.data.labels[i])}</title></rect>`;
          } else if (meta.type === "doughnut") {
            const a0 = p.startAngle, a1 = p.endAngle, R = p.outerRadius, r = p.innerRadius, big = a1 - a0 > Math.PI ? 1 : 0, P = (a, rr) => `${(p.x + rr * Math.cos(a)).toFixed(1)} ${(p.y + rr * Math.sin(a)).toFixed(1)}`;
            g += `<path d="M${P(a0, R)}A${R} ${R} 0 ${big} 1 ${P(a1, R)}L${P(a1, r)}A${r} ${r} 0 ${big} 0 ${P(a0, r)}Z" fill="${col(i)}"/>`;
          } else g += `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="2.5" fill="${ds.borderColor}"/>`;
          marks++;
        });
      });
      const svg = document.createElementNS(NS, "svg");
      svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("width", "100%"); svg.setAttribute("height", H); svg.setAttribute("class", "su-probe");
      svg.innerHTML = g; cv.replaceWith(svg);
    }
    document.querySelectorAll("script, link[rel=stylesheet][href*='fonts.g'], link[rel=preconnect]").forEach((s) => s.remove());
    const st = document.createElement("style");
    st.textContent = `:root, :root[data-theme] { --font: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif !important; --mono: ui-monospace, Menlo, Consolas, monospace !important; --chart-font: var(--font) !important; }
.su-probe .tk, .su-probe .lg { font: 11px var(--font); fill: var(--muted); } .su-probe .lg { fill: var(--fg); } .su-probe .gr { stroke: var(--line); }`;
    document.head.append(st);
    document.querySelectorAll("[style*='font-family']").forEach((e) => (e.style.fontFamily = ""));
    console.log("marks", marks);
    return "<!doctype html>\n" + document.documentElement.outerHTML;
  });
  fs.writeFileSync(out, html);
  console.log(`wrote ${out} · ${(html.length / 1024).toFixed(0)} KB`);
  await browser.close();
})().catch((e) => { console.log("make_probe error " + e.message.split("\n")[0]); process.exit(1); });
