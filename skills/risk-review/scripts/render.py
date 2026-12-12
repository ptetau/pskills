#!/usr/bin/env python3
"""Render a review.json as an HTML page and as a pull request comment.

Usage: render.py REVIEW.json [--html PAGE.html] [--md COMMENT.md] [--page-url URL]
       render.py --failed REASON --md COMMENT.md [--page-url URL]

The two outputs come from the same data, so the page and the comment cannot disagree.
The page has no external file except the Mermaid loader. If the loader fails, the page shows
the source of each diagram. The comment starts with the line `<!-- risk-review -->`, so the
workflow can find the comment and update it in place.
--failed writes the comment for a review that did not finish. The gate is then "blocked".
Exit 0: done. Exit 2: usage error.
"""

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_review  # noqa: E402

MARKER = "<!-- risk-review -->"
MD_LIMIT = 60000          # GitHub refuses a comment of more than 65,536 characters
CATEGORY = {"architecture": "Architecture", "behaviour": "Behaviour",
            "refactoring": "Non-pure refactoring", "convention": "Convention"}
RELEASE = "To release the merge, approve this pull request, or comment `/human-merge`."


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def target_of(review):
    target = review.get("target") or {}
    return target if isinstance(target, dict) else {}


def link(target, cite):
    """A GitHub link for a citation, or None when the review does not name the repository."""
    sha = target.get("base") if cite.get("side") == "old" else target.get("head")
    if not (target.get("repo") and sha):
        return None
    return "https://github.com/%s/blob/%s/%s#L%s" % (target["repo"], sha, cite["file"], cite["line"])


def counts(review):
    tiers = [item["tier"] for item in review["items"]]
    return {tier: tiers.count(tier) for tier in ("high", "medium", "low")}


def ledger_files(review):
    return sum(len(row.get("files") or []) for row in review["ledger"])


# ---------------------------------------------------------------------------- HTML

CSS = """
:root{--bg:#f6f5f1;--card:#fff;--ink:#1c1b19;--soft:#5d5a53;--line:#e4e1d8;--chip:#f0eee7;
--high:#c2371f;--high-bg:#fdeeea;--medium:#a86a00;--medium-bg:#fdf4dc;--low:#4b6b88;--low-bg:#e9f0f6;
--ok:#1f7a45;--ok-bg:#e5f4ea;--accent:#2f5fd0;
--sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;
--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
@media (prefers-color-scheme:dark){:root{--bg:#141412;--card:#1d1d1a;--ink:#ecebe6;--soft:#a5a299;
--line:#33322d;--chip:#2a2925;--high:#ff8266;--high-bg:#3a1c15;--medium:#f0b648;--medium-bg:#352a10;
--low:#8fb4d6;--low-bg:#1a2733;--ok:#5fcf8a;--ok-bg:#15301f;--accent:#8aa9ff}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 var(--sans);-webkit-text-size-adjust:100%}
main{max-width:880px;margin:0 auto;padding:40px 20px 80px}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
code,.mono{font-family:var(--mono);font-size:.88em}
code{background:var(--chip);padding:1px 5px;border-radius:4px}
.eyebrow{font:600 12px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--soft);display:flex;gap:14px;flex-wrap:wrap;align-items:center}
h1{font-size:30px;line-height:1.2;margin:14px 0 18px;letter-spacing:-.01em}
.summary{font-size:18px;color:var(--ink);margin:0 0 22px;max-width:70ch}
.gate{border-radius:12px;padding:16px 20px;display:flex;gap:14px;align-items:baseline;flex-wrap:wrap;border:1px solid}
.gate b{font:700 13px/1 var(--mono);letter-spacing:.08em}
.gate.blocked{background:var(--high-bg);border-color:var(--high);color:var(--high)}
.gate.clear{background:var(--ok-bg);border-color:var(--ok);color:var(--ok)}
.gate span{color:var(--ink)}
.tally{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0 0}
.tally div{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 16px;min-width:108px}
.tally strong{display:block;font-size:24px;line-height:1.1}
.tally small{color:var(--soft);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.tally .high strong{color:var(--high)}.tally .medium strong{color:var(--medium)}.tally .low strong{color:var(--low)}
h2{font:600 13px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--soft);margin:44px 0 14px}
.toc{list-style:none;margin:0;padding:0;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.toc li{display:grid;grid-template-columns:34px 1fr auto;gap:10px;align-items:center;padding:10px 16px;border-top:1px solid var(--line)}
.toc li:first-child{border-top:0}.toc .n{color:var(--soft);font-family:var(--mono);font-size:13px}
.toc a{color:var(--ink);font-weight:500}
.item{background:var(--card);border:1px solid var(--line);border-left:6px solid var(--low);border-radius:12px;padding:24px 26px;margin:0 0 20px}
.item.high{border-left-color:var(--high)}.item.medium{border-left-color:var(--medium)}
.item header{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.rank{font:600 13px/1 var(--mono);color:var(--soft)}
.chip{font:600 11px/1 var(--mono);letter-spacing:.06em;text-transform:uppercase;padding:5px 8px;border-radius:5px;background:var(--chip);color:var(--soft);white-space:nowrap}
.chip.high{background:var(--high-bg);color:var(--high)}.chip.medium{background:var(--medium-bg);color:var(--medium)}
.chip.low{background:var(--low-bg);color:var(--low)}.chip.ok{background:var(--ok-bg);color:var(--ok)}
.item h3{font-size:21px;line-height:1.3;margin:12px 0 6px}
.why{color:var(--soft);margin:0 0 4px}.why b{color:var(--ink)}
.factors{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0 16px}
.item p{margin:0 0 12px;max-width:72ch}
.concern{border-left:3px solid var(--high);background:var(--high-bg);padding:12px 16px;border-radius:0 8px 8px 0;margin:16px 0}
.concern b{display:block;font:700 11px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--high);margin-bottom:6px}
h4{font:600 12px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:var(--soft);margin:22px 0 10px}
table{width:100%;border-collapse:collapse;font-size:14.5px}
th{font:600 11px/1 var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--soft);text-align:left;padding:8px 12px;border-bottom:1px solid var(--line)}
td{padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}
.ex td{font-family:var(--mono);font-size:13px;white-space:pre-wrap;word-break:break-word}
.ex td.before{background:var(--high-bg)}.ex td.after{background:var(--ok-bg)}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media (max-width:700px){.pair{grid-template-columns:1fr}.item{padding:18px 16px}h1{font-size:24px}}
.dia{background:#fff;color:#111;border:1px solid var(--line);border-radius:10px;padding:12px;overflow-x:auto}
.dia small{display:block;font:600 11px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;color:#666;margin-bottom:8px}
.dia pre{margin:0;font:12px/1.5 var(--mono);white-space:pre}
.strategy{background:var(--chip);border-radius:10px;padding:16px 18px}
.facts{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
.bar{height:8px;border-radius:4px;background:var(--line);overflow:hidden;max-width:260px;margin-top:6px}
.bar i{display:block;height:100%;background:var(--ok)}
.strategy ul{margin:6px 0 0;padding-left:20px}
.cites{font-size:13px;color:var(--soft);margin-top:18px;display:flex;flex-wrap:wrap;gap:4px 14px}.cites b{font-weight:400;flex-basis:100%}.cites a,.cites span{font-family:var(--mono);overflow-wrap:anywhere}
details summary{cursor:pointer;color:var(--soft);white-space:nowrap}details .mono{overflow-wrap:anywhere}.ex{table-layout:fixed}.ex th:last-child{width:110px}
.legend{color:var(--soft);font-size:14px}.legend dt{font-weight:600;color:var(--ink);float:left;clear:left;width:150px}.legend dd{margin:0 0 6px 160px}
.tid{display:none;font:700 11px/1 var(--mono);color:var(--accent);border:1px solid var(--accent);border-radius:4px;padding:3px 6px;background:none;cursor:pointer}
html.show-trace .tid{display:inline-block}
.tbtn{margin-left:auto;font:600 11px/1 var(--mono);color:var(--soft);background:none;border:1px solid var(--line);border-radius:6px;padding:5px 9px;cursor:pointer}
@media print{body{background:#fff}.item,.toc{break-inside:avoid}.tbtn{display:none}}
"""

SCRIPT = """
<script type="module">
try{const{default:m}=await import('https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs');
m.initialize({startOnLoad:false,theme:'neutral',securityLevel:'strict'});await m.run({querySelector:'pre.mermaid'});}catch(e){}
</script>
<script>
function tt(){const on=document.documentElement.classList.toggle('show-trace');document.getElementById('tbtn').textContent='Trace IDs: '+(on?'ON':'OFF');}
function cp(el){const id=el.dataset.id;const done=()=>{el.textContent='Copied';setTimeout(()=>el.textContent=id,900)};
if(navigator.clipboard)navigator.clipboard.writeText(id).then(done,done);else done();}
document.addEventListener('keydown',e=>{if(e.key.toLowerCase()==='i'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!['INPUT','TEXTAREA'].includes(document.activeElement.tagName))tt();});
</script>
"""


def tid(code):
    return '<button type="button" class="tid" data-id="%s" onclick="cp(this)" title="Copy the trace ID">%s</button>' % (code, code)


def paragraphs(text):
    return "".join("<p>%s</p>" % esc(part.strip()).replace("\n", "<br>") for part in str(text).split("\n\n") if part.strip())


def html_strategy(strategy):
    tests = "".join("<li>%s</li>" % esc(t) for t in strategy.get("tests") or []) or "<li>No test pins the old behaviour.</li>"
    cover = strategy.get("coverage", "not measured")
    bar = ""
    if cover.endswith("%") and cover[:-1].isdigit():
        bar = '<div class="bar"><i style="width:%d%%"></i></div>' % min(100, int(cover[:-1]))
    def pill(label, value):
        cls = {"pass": "ok", "fail": "high"}.get(value, "")
        return '<span class="chip %s">%s: %s</span>' % (cls, esc(label), esc(value))
    return ('<h4>How the refactoring stays correct</h4><div class="strategy">%s'
            '<div class="facts">%s%s<span class="chip">coverage of the changed lines, before: %s</span>'
            '<span class="chip">evidence: %s</span></div>%s'
            '<h4>Tests that pin the old behaviour</h4><ul>%s</ul>%s</div>') % (
        paragraphs(strategy.get("approach", "")), pill("tests before", strategy.get("base")),
        pill("tests after", strategy.get("head")), esc(cover), esc(strategy.get("evidence")), bar, tests,
        paragraphs(strategy.get("note", "")))


def html_item(n, item, target):
    tier = item["tier"]
    parts = ['<article class="item %s" id="c%d"><header><span class="rank">%d</span>'
             '<span class="chip %s">%s risk</span><span class="chip">%s</span>%s</header>' % (
                 tier, n, n, tier, tier, esc(CATEGORY.get(item["category"], item["category"])), tid("R%02d" % n))]
    parts.append("<h3>%s</h3>" % esc(item["title"]))
    parts.append('<p class="why"><b>Why %s:</b> %s</p>' % (tier, esc(item["reason"])))
    parts.append('<div class="factors">%s</div>' % "".join('<span class="chip">%s</span>' % esc(f) for f in item.get("factors") or []))
    parts.append(paragraphs(item["explanation"]))
    if item.get("concern"):
        parts.append('<div class="concern"><b>Concern</b>%s</div>' % esc(item["concern"]))
    examples = item.get("examples") or []
    if examples:
        rows = "".join('<tr><td>%s</td><td class="before">%s</td><td class="after">%s</td><td style="font-family:var(--sans)"><span class="chip">%s</span></td></tr>'
                       % (esc(e["input"]), esc(e["before"]), esc(e["after"]), esc(e.get("evidence"))) for e in examples)
        parts.append('<h4>What changes for a caller</h4><table class="ex"><thead><tr><th>Input</th><th>Before</th><th>After</th><th>Source</th></tr></thead><tbody>%s</tbody></table>' % rows)
    diagram = item.get("diagram") or {}
    if diagram.get("before") and diagram.get("after"):
        parts.append('<h4>Shape, before and after</h4><div class="pair">%s%s</div>' % tuple(
            '<div class="dia"><small>%s</small><pre class="mermaid">%s</pre></div>' % (label, esc(diagram[key]))
            for key, label in (("before", "Before"), ("after", "After"))))
    if item.get("strategy"):
        parts.append(html_strategy(item["strategy"]))
    cites = []
    for cite in item.get("citations") or []:
        label = "%s:%s%s" % (cite["file"], cite["line"], " (before)" if cite.get("side") == "old" else "")
        url = link(target, cite)
        cites.append('<a href="%s">%s</a>' % (esc(url), esc(label)) if url else "<span>%s</span>" % esc(label))
    parts.append('<div class="cites"><b>Read the code:</b>%s</div></article>' % "".join(cites))
    return "".join(parts)


def to_html(review):
    target = target_of(review)
    state, reason = check_review.gate(review, [])
    tally = counts(review)
    title = target.get("title") or "Risk review"
    where = " · ".join(esc(x) for x in (
        target.get("repo") and ("%s #%s" % (target["repo"], target["number"]) if target.get("number") else target["repo"]),
        target.get("head") and "commit %s" % str(target["head"])[:9]) if x)
    toc = "".join('<li><span class="n">%d</span><a href="#c%d">%s</a><span class="chip %s">%s</span></li>'
                  % (n, n, esc(i["title"]), i["tier"], i["tier"]) for n, i in enumerate(review["items"], 1))
    items = "".join(html_item(n, i, target) for n, i in enumerate(review["items"], 1))
    ledger = "".join(
        "<tr><td><b>%s</b></td><td>%s</td><td><details><summary>%d file%s</summary><span class='mono'>%s</span></details></td></tr>"
        % (esc(r["group"]), esc(r["why"]), len(r.get("files") or []), "" if len(r.get("files") or []) == 1 else "s",
           "<br>".join(esc(f) for f in r.get("files") or [])) for r in review["ledger"])
    ledger = ('<h2>Low-risk changes, not ranked %s</h2><div class="item" style="border-left-width:1px;padding:8px 14px">'
              '<table><thead><tr><th>Group</th><th>Why it is low risk</th><th>Files</th></tr></thead><tbody>%s</tbody></table></div>'
              % (tid("C01"), ledger)) if ledger else ""
    return ('<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            "<title>Risk review: %s</title><style>%s</style>%s</head><body><main>"
            '<div class="eyebrow"><span>Risk review</span><span>%s</span>%s<button type="button" id="tbtn" class="tbtn" onclick="tt()" title="Shortcut: i">Trace IDs: OFF</button></div>'
            "<h1>%s</h1><p class=\"summary\">%s</p>"
            '<div class="gate %s"><b>%s</b><span>%s</span></div>'
            '<div class="tally"><div class="high"><strong>%d</strong><small>high risk</small></div><div class="medium"><strong>%d</strong><small>medium</small></div>'
            '<div class="low"><strong>%d</strong><small>low</small></div><div><strong>%d</strong><small>files not ranked</small></div></div>'
            "<h2>Read in this order</h2><ol class=\"toc\">%s</ol><h2>The changes</h2>%s%s"
            '<h2>How to read this page</h2><dl class="legend">'
            "<dt>Risk tier</dt><dd>High: a mistake here damages data, security, or many callers, or the evidence that the change is correct is weak. A high tier blocks each automatic merge.</dd>"
            "<dt>measured</dt><dd>A script ran the tests and recorded the value.</dd>"
            "<dt>read, not run</dt><dd>The reviewer read the tests but did not run them.</dd>"
            "<dt>observed / derived</dt><dd>An example is observed when a run produced it, and derived when the reviewer worked it out from the code.</dd></dl>"
            "</main>%s</body></html>\n") % (
        esc(title), CSS, "", where, tid("H01"), esc(title), esc(review["summary"]),
        state, "MERGE BLOCKED" if state == "blocked" else "AUTO-MERGE ALLOWED", esc(reason[0].upper() + reason[1:] + "."),
        tally["high"], tally["medium"], tally["low"], ledger_files(review), toc, items, ledger, SCRIPT)


# ------------------------------------------------------------------------ markdown

def md(value):
    """Plain text for a markdown body: no raw HTML, so no text can hide or forge a part of the comment."""
    return str(value if value is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").strip()


def cell(value):
    return md(value).replace("|", "\\|").replace("\n", "<br>")


def mermaid(source):
    return "```mermaid\n%s\n```" % str(source).replace("```", "'''").strip()


def md_item(n, item, target, brief):
    tier = item["tier"]
    out = ["### %d. %s" % (n, md(item["title"])), "",
           "**%s risk** · %s" % (tier.capitalize(), CATEGORY.get(item["category"], item["category"])), "",
           "**Why %s:** %s (%s)" % (tier, md(item["reason"]), ", ".join("`%s`" % md(f) for f in item.get("factors") or [])), ""]
    if brief:
        out += ["The page has the full explanation of this change.", ""]
        return out
    out += [md(item["explanation"]), ""]
    if item.get("concern"):
        out += ["> **Concern:** " + md(item["concern"]).replace("\n", " "), ""]
    examples = item.get("examples") or []
    if examples:
        out += ["| Input | Before | After | Source |", "|---|---|---|---|"]
        out += ["| %s | %s | %s | %s |" % (cell(e["input"]), cell(e["before"]), cell(e["after"]), cell(e.get("evidence"))) for e in examples]
        out.append("")
    diagram = item.get("diagram") or {}
    if diagram.get("before") and diagram.get("after"):
        out += ["**Before**", "", mermaid(diagram["before"]), "", "**After**", "", mermaid(diagram["after"]), ""]
    strategy = item.get("strategy")
    if strategy:
        out += ["**How the refactoring stays correct:** " + md(strategy.get("approach")), "",
                "| Tests before | Tests after | Coverage of the changed lines, before | Evidence |", "|---|---|---|---|",
                "| %s | %s | %s | %s |" % tuple(cell(strategy.get(k)) for k in ("base", "head", "coverage", "evidence")), ""]
        tests = strategy.get("tests") or []
        out += ["Tests that pin the old behaviour: " + (", ".join("`%s`" % md(t) for t in tests) if tests else "none."), ""]
        if strategy.get("note"):
            out += [md(strategy["note"]), ""]
    cites = []
    for cite in item.get("citations") or []:
        label = "%s:%s" % (cite["file"], cite["line"])
        url = link(target, cite)
        cites.append("[`%s`](%s)" % (label, url) if url else "`%s`" % label)
    out += ["Read the code: " + " · ".join(cites), ""]
    return out


def to_md(review, page_url=None, brief_from=None):
    target = target_of(review)
    state, reason = check_review.gate(review, [])
    tally = counts(review)
    out = [MARKER, "## Risk review: %s" % ("merge blocked" if state == "blocked" else "auto-merge allowed"), "",
           "**%s.** %s" % (reason[0].upper() + reason[1:], RELEASE if state == "blocked" else ""), "",
           md(review["summary"]), "",
           "%d high · %d medium · %d low · %d files not ranked" % (tally["high"], tally["medium"], tally["low"], ledger_files(review)), ""]
    if review["items"]:
        out += ["| # | Change | Type | Risk |", "|---|---|---|---|"]
        out += ["| %d | %s | %s | **%s** |" % (n, cell(i["title"]), CATEGORY.get(i["category"], i["category"]), i["tier"])
                for n, i in enumerate(review["items"], 1)]
        out.append("")
    for n, item in enumerate(review["items"], 1):
        brief = brief_from is not None and check_review.TIERS.index(item["tier"]) <= brief_from
        out += md_item(n, item, target, brief)
    if review["ledger"]:
        out += ["<details><summary>Low-risk changes, not ranked (%d files)</summary>" % ledger_files(review), "",
                "| Group | Why it is low risk | Files |", "|---|---|---|"]
        out += ["| %s | %s | %d |" % (cell(r["group"]), cell(r["why"]), len(r.get("files") or [])) for r in review["ledger"]]
        out += ["", "</details>", ""]
    foot = []
    if target.get("head"):
        foot.append("Reviewed commit `%s`." % str(target["head"])[:9])
    if page_url:
        foot.append("[Open the full page](%s)." % page_url)
    out += [" ".join(foot), "", "---", "_Generated by [Claude Code](https://claude.ai/code)_"]
    return "\n".join(out) + "\n"


def comment(review, page_url=None):
    """The comment, with less detail for the lower tiers when the full text is too long."""
    for brief_from in (None, 0, 1, 2):
        text = to_md(review, page_url, brief_from)
        if len(text) <= MD_LIMIT:
            return text
    return text[:MD_LIMIT]


def failed(reason, page_url=None):
    out = [MARKER, "## Risk review: merge blocked", "",
           "**The review did not finish.** %s" % md(reason), "",
           "No review means no evidence that an automatic merge is safe, so the gate stays closed. " + RELEASE, ""]
    if page_url:
        out += ["[Open the workflow run](%s)." % page_url, ""]
    out += ["---", "_Generated by [Claude Code](https://claude.ai/code)_"]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("review", nargs="?")
    parser.add_argument("--html")
    parser.add_argument("--md")
    parser.add_argument("--page-url")
    parser.add_argument("--failed")
    args = parser.parse_args(argv)
    if args.failed is not None:
        if not args.md:
            parser.error("--failed needs --md")
        Path(args.md).write_text(failed(args.failed, args.page_url), encoding="utf-8")
        return 0
    if not args.review or not (args.html or args.md):
        parser.error("give REVIEW.json and --html or --md")
    review = json.loads(Path(args.review).read_text(encoding="utf-8"))
    if args.html:
        Path(args.html).write_text(to_html(review), encoding="utf-8")
    if args.md:
        Path(args.md).write_text(comment(review, args.page_url), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
