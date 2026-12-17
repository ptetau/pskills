#!/usr/bin/env node
// Drive a pick + send page on an Android-size phone, with touch, and print what happened as JSON.
// Usage: node test_ask_browser.js PAGE.html
// The page needs 3 or more pick cards. A mock of the Artifact db makes the Send button appear.
const path = require("path");
let chromium;
try { ({ chromium } = require("playwright")); } catch (e) { console.log(JSON.stringify({ skipped: "playwright is not installed" })); process.exit(0); }

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 412, height: 915 }, hasTouch: true, isMobile: true, permissions: ["clipboard-read", "clipboard-write"] });
  const pg = await ctx.newPage();
  const errs = [];
  pg.on("pageerror", (e) => errs.push(String(e.message)));
  await pg.addInitScript(() => { window.__sent = null; window.claude = { use: async () => ({ doc: (p) => ({ set: async (v) => { window.__sent = { path: p, v }; } }) }) }; });
  await pg.goto("file://" + path.resolve(process.argv[2]));
  await pg.waitForFunction(() => document.documentElement.dataset.suDone === "1");
  const out = { errs };
  const card = (i) => pg.locator(".su-pk-c").nth(i);
  const status = () => pg.locator(".su-send-s").textContent();
  out.cards = await pg.locator(".su-pk-c").count();
  out.start = await status();
  out.sendShown = await pg.locator(".su-send .su-fab-p").isVisible();
  out.closed = await pg.locator(".su-pk-c[open]").count();
  await card(1).locator("summary").tap();
  out.opened = await pg.locator(".su-pk-c[open]").count();
  await card(1).locator(".su-pk-o").nth(1).tap();
  out.afterPick = await status();
  out.checked = await card(1).locator(".su-pk-o").evaluateAll((bs) => bs.map((b) => b.getAttribute("aria-checked")));
  await card(2).locator("summary").tap();
  await card(2).locator(".su-pk-o").nth(2).tap();
  out.afterTwo = await status();
  await card(1).locator(".su-pk-o").nth(0).tap();       // back to the proposal
  out.afterBack = await status();
  await card(1).locator(".su-pk-o").nth(1).tap();
  out.minTarget = await pg.evaluate(() => Math.min(...[...document.querySelectorAll(".su-pk-h, .su-pk-o, .su-fab")].filter((e) => e.offsetParent).map((e) => e.getBoundingClientRect().height)));
  await pg.locator(".su-send .su-fab").first().tap();
  await pg.waitForTimeout(100);
  out.clip = await pg.evaluate(() => navigator.clipboard.readText().catch(() => null));
  await pg.locator(".su-send .su-fab-p").tap();
  await pg.waitForTimeout(100);
  out.sent = await pg.evaluate(() => window.__sent && { path: window.__sent.path, reply: window.__sent.v.reply, summary: window.__sent.v.summary, quiz: window.__sent.v.quiz });
  await pg.reload();
  await pg.waitForFunction(() => document.documentElement.dataset.suDone === "1");
  out.afterReload = await status();
  out.hscroll = await pg.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  console.log(JSON.stringify(out));
  await browser.close();
})();
