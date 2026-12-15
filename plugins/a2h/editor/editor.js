// A2H editor: renders surfaces.js, and keeps the notes that you write on each block.
{
const S = window.A2H_SURFACES, G = window.A2H_GROUPS;
const $ = (s, r = document) => r.querySelector(s);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const LAYOUTS = [
  {id: 'standalone', name: 'Letters (now)', help: 'Letters (now): each option is its own paragraph under Action Needed, apart from the list of details, as PROTOCOL.md §2 says.'},
  {id: 'current', name: 'Bullets (old)', help: 'Bullets (old): each option is an item of the details list, as in protocol v1.3.'},
  {id: 'quoted', name: 'Quoted', help: 'Quoted: each option is its own quote block, with the reason on a second line. A phone shows a bar at the left.'},
  {id: 'keyed', name: 'Letter keys', help: 'Letter keys: no bullet. Each option is a paragraph that starts with its letter as a code chip.'},
  {id: 'boxed', name: 'One box', help: 'One box: a bold "Options" line, then all options in one quote block, apart from the details.'}
];
const ANCHORS = [
  {id: 'path', name: 'Path ▸ mode (now)', f: (a, b, c) => a + '/' + b + ' ▸ ' + c},
  {id: 'chevrons', name: 'Chevrons', f: (a, b, c) => a + ' › ' + b + ' › ' + c},
  {id: 'icons', name: 'Icons', f: (a, b, c) => '⌂ ' + a + ' ⎇ ' + b + ' ▸ ' + c},
  {id: 'brackets', name: 'Brackets (old)', f: (a, b, c) => '[' + a + ' | ' + b + ' | ' + c + ']'}
];
const KINDS = ['Change', 'Remove', 'Keep', 'Question'];
const uid = () => (window.crypto && crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + Math.random().toString(36).slice(2));
const store = {
  get(k, d) { try { const v = localStorage.getItem('a2h-editor:' + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem('a2h-editor:' + k, JSON.stringify(v)); } catch (e) {} }
};
const st = {layout: store.get('layout2', 'standalone'), anchor: store.get('anchor', 'path'), pageIds: false, annotate: false, notes: [], db: null, mode: 'local'};
if (!LAYOUTS.some(l => l.id === st.layout)) st.layout = 'standalone';
if (!ANCHORS.some(a => a.id === st.anchor)) st.anchor = 'path';

// ───────── markdown from chat blocks
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);
const tag = (id, on) => (on && id ? ' [' + id + ']' : '');
function optMd(opts, ids) {
  const rec = o => (o.rec ? (st.layout === 'current' ? ' [RECOMMENDED]' : ' (recommended)') : '');
  if (st.layout === 'quoted') return opts.map(o => '> **' + o.k + ' · ' + o.name + '**' + rec(o) + '\n> ' + cap(o.why) + tag(o.id, ids)).join('\n\n');
  if (st.layout === 'keyed') return opts.map(o => '`' + o.k + '` **' + o.name + '**' + rec(o) + ': ' + o.why + tag(o.id, ids)).join('\n\n');
  if (st.layout === 'boxed') return '**Options**\n\n' + opts.map(o => '> **' + o.k + '. ' + o.name + '**' + rec(o) + ': ' + o.why + tag(o.id, ids)).join('\n>\n');
  if (st.layout === 'standalone') return opts.map(o => '**' + o.k + '. ' + o.name + '**' + rec(o) + ': ' + o.why).join('\n\n');
  return opts.map(o => '- **' + o.k + '. ' + o.name + '**' + rec(o) + ': ' + o.why + tag(o.id, ids)).join('\n');
}
function anchorMd(text) {
  const m = /^\[(.*)\]$/.exec(text); if (!m) return text;
  const p = m[1].split(' | ');
  return p.length === 3 ? ANCHORS.find(a => a.id === st.anchor).f(p[0], p[1], p[2]) : text;
}
// PROTOCOL.md §2: the details come before Action Needed, and the options after it.
function ordered(blocks) {
  const i = blocks.findIndex(b => b.action);
  if (i < 0 || st.layout === 'current') return blocks;
  const rest = blocks.filter((b, j) => j !== i), k = rest.findIndex(b => b.options);
  let last = -1; rest.forEach((b, j) => { if (b.items || b.code) last = j; });
  rest.splice(k >= 0 ? k : Math.max(i, last + 1), 0, blocks[i]);
  return rest;
}
function blocksMd(blocks, ids) {
  return ordered(blocks).map(b => {
    if (b.anchor) return anchorMd(b.anchor);
    if (b.lead) return '**' + b.lead + '** ' + b.md;
    if (b.action) return '**Action Needed:** ' + b.action;
    if (b.items) return b.items.map(i => '- **' + i.label + ':** ' + i.md + tag(i.id, ids)).join('\n');
    if (b.options && b.label && st.layout === 'standalone') return '- **' + b.label + '**\n\n' + optMd(b.options, ids).split('\n').map(x => (x ? '  ' + x : '')).join('\n');
    if (b.options) return (b.label ? '**' + b.label + '**\n\n' : '') + optMd(b.options, ids);
    if (b.code) return '```\n' + b.code.join('\n') + '\n```';
    return b.md;
  }).join('\n\n');
}
function limits(md) {
  let lines = 0, words = 0, code = false;
  for (const l of md.split('\n')) {
    if (l.startsWith('```')) { code = !code; continue; }
    if (!l.trim() || /^\|[-| ]+\|$/.test(l)) continue;
    lines++;
    if (!code) words += l.replace(/[*`>|-]/g, ' ').split(/\s+/).filter(Boolean).length;
  }
  return {lines, words};
}

// ───────── markdown to phone HTML and to terminal lines
function parse(md) {
  const L = md.split('\n'), out = [];
  let i = 0;
  const plain = l => l.trim() && !/^(```|\||>|- )/.test(l);
  while (i < L.length) {
    const l = L[i];
    if (!l.trim()) { i++; continue; }
    if (l.startsWith('```')) { const c = []; i++; while (i < L.length && !L[i].startsWith('```')) c.push(L[i++]); i++; out.push({t: 'pre', lines: c}); continue; }
    if (l.startsWith('|')) { const r = []; while (i < L.length && L[i].startsWith('|')) r.push(L[i++]); out.push({t: 'table', lines: r}); continue; }
    if (l.startsWith('>')) { const r = []; while (i < L.length && L[i].startsWith('>')) r.push(L[i++].replace(/^> ?/, '')); out.push({t: 'quote', lines: r}); continue; }
    if (l.startsWith('- ')) {
      const items = [];
      while (i < L.length) {
        if (L[i].startsWith('- ')) { items.push([L[i++].slice(2)]); continue; }
        const nested = L[i].startsWith('  ') || (!L[i].trim() && i + 1 < L.length && L[i + 1].startsWith('  '));
        if (items.length && nested) { items[items.length - 1].push(L[i].startsWith('  ') ? L[i].slice(2) : ''); i++; continue; }
        break;
      }
      out.push({t: 'ul', items}); continue;
    }
    const r = []; while (i < L.length && plain(L[i])) r.push(L[i++]); out.push({t: 'p', lines: r});
  }
  return out;
}
function inline(s, term) {
  return s.split('`').map((seg, i) => {
    if (i % 2) return term ? '<span class="c">' + esc(seg) + '</span>' : '<code>' + esc(seg) + '</code>';
    return esc(seg)
      .replace(/\*\*(.+?)\*\*/g, '<b>$1</b>')
      .replace(/(^|[^*])\*([^*]+)\*/g, '$1<i>$2</i>')
      .replace(/\[([HDCORXM]\d\d)\]/g, term ? '<span class="d">[$1]</span>' : '<span class="tid">[$1]</span>');
  }).join('');
}
function phoneHtml(md, prefix, inner) {
  return parse(md).map((b, n) => {
    const p = inner ? '' : ' data-part="' + prefix + 'B' + (n + 1) + '" data-view="phone"';
    if (b.t === 'pre') return '<pre' + p + '><code>' + esc(b.lines.join('\n')) + '</code></pre>';
    if (b.t === 'ul') return '<ul' + p + '>' + b.items.map(it => '<li>' + inline(it[0]) + (it.length > 1 ? '<div class="nest">' + phoneHtml(it.slice(1).join('\n'), '', true) + '</div>' : '') + '</li>').join('') + '</ul>';
    if (b.t === 'quote') return '<blockquote' + p + '>' + b.lines.join('\n').split(/\n\s*\n/).map(q => '<p>' + q.split('\n').map(x => inline(x)).join('<br>') + '</p>').join('') + '</blockquote>';
    if (b.t === 'table') {
      const rows = b.lines.filter(l => !/^\|[-| ]+\|$/.test(l)).map(l => l.slice(1, -1).split('|').map(c => c.trim()));
      return '<table' + p + '><thead><tr>' + rows[0].map(c => '<th>' + inline(c) + '</th>').join('') + '</tr></thead><tbody>' +
        rows.slice(1).map(r => '<tr>' + r.map(c => '<td>' + inline(c) + '</td>').join('') + '</tr>').join('') + '</tbody></table>';
    }
    return '<p' + p + '>' + b.lines.map(x => inline(x)).join('<br>') + '</p>';
  }).join('');
}
function termHtml(md, prefix, n0) {
  let n = n0 || 0, code = false;
  return md.split('\n').map(l => {
    if (l.startsWith('```')) { code = !code; return ''; }
    n++;
    const p = ' data-part="' + prefix + 'T' + n + '" data-view="term"';
    if (code) return '<div' + p + '><span class="box">' + esc(l || ' ') + '</span></div>';
    if (l.startsWith('>')) return '<div' + p + '><span class="q">▎ </span>' + inline(l.replace(/^> ?/, '')) + '</div>';
    return '<div' + p + '>' + inline(l) + '</div>';
  }).join('');
}

// ───────── surfaces
function pair(phone, term, md) {
  const c = limits(md), lw = c.lines > 15 ? '<b>' + c.lines + '</b>' : c.lines, ww = c.words > 150 ? '<b>' + c.words + '</b>' : c.words;
  return '<div class="pair"><figure class="phone"><figcaption>Phone, Claude app</figcaption><div class="ph">' + phone + '</div></figure>' +
    '<figure><figcaption>Terminal, Claude Code (close, not exact)</figcaption><div class="term">' + term + '</div></figure></div>' +
    (md ? '<p class="count">' + lw + ' of 15 lines · ' + ww + ' of 150 words</p>' : '');
}
function chatBody(s) {
  const md = blocksMd(s.blocks, false);
  return pair(phoneHtml(md, ''), termHtml(md, ''), md);
}
function convoBody(s) {
  let ph = '', tm = '', all = [];
  s.turns.forEach((t, i) => {
    const pre = 't' + (i + 1);
    if (t.who === 'user') {
      ph += '<div class="turn"><p class="ub" data-part="' + pre + '" data-view="phone">' + esc(t.md) + '</p></div>';
      tm += '<div data-part="' + pre + '" data-view="term"><span class="u">&gt; ' + esc(t.md) + '</span></div><div></div>';
    } else {
      const md = blocksMd(t.blocks, false);
      all.push(md);
      ph += '<div class="turn">' + phoneHtml(md, pre) + '</div>';
      tm += termHtml(md, pre) + '<div></div>';
    }
  });
  const c = all.map(limits).reduce((a, b) => (b.lines > a.lines ? b : a), {lines: 0, words: 0});
  return pair(ph, tm, '') + '<p class="count">Longest reply: ' + c.lines + ' of 15 lines · ' + c.words + ' of 150 words</p>';
}
function pickerBody(s) {
  return '<div class="pick"><span class="hd" data-part="P-header">' + esc(s.header) + '</span><p class="qq" data-part="P-question">' + esc(s.question) + '</p>' +
    s.options.map((o, i) => '<div class="op" data-part="P-option' + (i + 1) + '"><i></i><div><b>' + esc(o.label) + '</b><small>' + esc(o.desc) + '</small></div></div>').join('') +
    '<div class="op" data-part="P-other"><i></i><div><b>Other</b><small>Type your own answer.</small></div></div></div>';
}
function fileBody(s) {
  return '<pre class="file">' + s.text.map((l, i) => '<div data-part="L' + (i + 1) + '">' + inline(l, true).replace(/<span class="c">/g, '<span style="color:var(--acc-ink)">') + '</div>').join('') + '</pre>';
}
function pageBody(s) {
  const tid = id => '<button type="button" class="tid" data-copy="' + id + '">' + id + '</button>';
  const pill = (cls, t) => '<span class="pill ' + cls + '">' + esc(t) + '</span>';
  let h = '<div class="shell' + (st.pageIds ? ' show-trace' : '') + '">' +
    '<div class="sh-h" data-part="H01"><div class="top"><div class="meta">' + tid('H01') + '<span class="badge mode">' + esc(s.mode) + '</span><span class="badge">' + esc(s.repo) + '</span><span class="badge">' + esc(s.branch) + '</span><span class="badge">' + esc(s.status) + '</span></div>' +
    '<button type="button" class="tbtn">Trace IDs: ' + (st.pageIds ? 'ON' : 'OFF') + '</button></div><h4>' + esc(s.h1) + '</h4><div class="act"><strong>Action needed</strong>' + esc(s.action) + '</div></div>' +
    '<section data-part="D01"><div class="sec"><h5>1. System shape and flow</h5>' + tid('D01') + '</div><div class="dw"><div class="mermaid"></div></div></section>' +
    '<section data-part="C01"><div class="sec"><h5>2. Contracts and invariants</h5>' + tid('C01') + '</div><div class="scroll"><table><thead><tr><th>Boundary or component</th><th>Contract or invariant</th><th>Status</th></tr></thead><tbody>' +
    s.contracts.map(r => '<tr><td>' + esc(r[0]) + '</td><td>' + esc(r[1]) + '</td><td>' + pill(r[2], r[3]) + '</td></tr>').join('') + '</tbody></table></div></section>' +
    '<section data-part="R01"><div class="sec"><h5>3. Trade-offs, risks, and ruled-out paths</h5>' + tid('R01') + '</div><div class="scroll"><table><thead><tr><th>Item or hypothesis</th><th>Assessment</th><th>Rationale or mitigation</th></tr></thead><tbody>' +
    s.risks.map(r => '<tr><td>' + esc(r[0]) + '</td><td>' + pill(r[1], r[2]) + '</td><td>' + esc(r[3]) + '</td></tr>').join('') + '</tbody></table></div></section>';
  if (s.options) h += '<section data-part="O01"><div class="sec"><h5>4. Decision options</h5>' + tid('O01') + '</div>' +
    s.options.map(o => '<div class="oc' + (o.rec ? ' rec' : '') + '"><div class="ok2">' + o.k + '</div><div><strong>' + esc(o.name) + '</strong>' + (o.rec ? ' <span class="pill rec">Recommended</span>' : '') +
      '<p><strong>Rationale:</strong> ' + esc(o.why) + '</p></div></div>').join('') + '</section>';
  if (s.code) h += '<section data-part="X01"><div class="sec"><h5>5. Syntax, examples, and code slices</h5>' + tid('X01') + '</div><pre>' + esc(s.code.join('\n')) + '</pre></section>';
  return h + '</div>';
}
function qvBody(s) {
  const q = '<div class="qv"><b data-part="Q-question">' + esc(s.question) + '</b><div class="qopts">' +
    s.options.map((o, i) => '<div class="qo' + (o.rec ? ' rec' : '') + '" data-part="Q-option' + (i + 1) + '"><b>' + o.k + ' · ' + esc(o.name) + '</b>' + (o.rec ? ' <small>Recommended</small>' : '') +
      '<div class="ph">' + phoneHtml(o.sample, 'Q' + (i + 1)) + '</div></div>').join('') +
    '</div><div class="qbtns" data-part="Q-buttons"><span>Copy answers</span><span class="p">Send answers to the agent</span></div></div>';
  const md = blocksMd(s.chat, false);
  return '<figcaption>The page</figcaption>' + q + '<div style="height:14px"></div>' + pair(phoneHtml(md, 'chat'), termHtml(md, 'chat'), md);
}
const BODY = {chat: chatBody, convo: convoBody, picker: pickerBody, file: fileBody, page: pageBody, qv: qvBody};

function head(s) {
  return '<div class="shead"><h3 data-part="title">' + esc(s.title) + '</h3>' +
    (s.proposed ? '<span class="chip new">Proposed</span>' : '') + (s.override ? '<span class="chip">A2H override</span>' : '') +
    '<button class="addnote" data-addnote="' + s.id + '">Note on all of this</button></div>' +
    '<p class="src" data-part="source">' + esc(s.source) + '</p>' +
    '<p class="what" data-part="what">' + esc(s.what) + (s.override ? ' <b>Override:</b> ' + esc(s.override) : '') + '</p>';
}
function renderAll() {
  $('#nav').innerHTML = G.map(g => '<a href="#g-' + g.id + '">' + esc(g.title) + '</a>').join('');
  $('#main').innerHTML = G.map(g => '<section class="grp" id="g-' + g.id + '"><h2>' + esc(g.title) + '</h2><p>' + esc(g.blurb) + '</p>' +
    S.filter(s => s.group === g.id).map(s => '<article class="surf" id="s-' + s.id + '" data-sid="' + s.id + '">' + head(s) + '<div class="body">' + BODY[s.type](s) + '</div></article>').join('') +
    '</section>').join('');
  for (const s of S.filter(s => s.type === 'page')) $('#s-' + s.id + ' .mermaid').textContent = s.diagram.join('\n');
  marks();
}
function rerender(types) {
  for (const s of S.filter(s => types.includes(s.type))) $('#s-' + s.id + ' .body').innerHTML = BODY[s.type](s);
  marks(); placeCaps();
}
async function drawDiagrams() {
  try {
    const {default: m} = await import('https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.esm.min.mjs');
    m.initialize({startOnLoad: false, theme: 'neutral', securityLevel: 'loose'});
    await m.run({nodes: document.querySelectorAll('.shell .mermaid')});
  } catch (e) {
    document.documentElement.classList.add('offline');
  }
}

// ───────── settings
function controls() {
  $('#layout').innerHTML = LAYOUTS.map(l => '<button data-layout="' + l.id + '" aria-pressed="' + (l.id === st.layout) + '">' + esc(l.name) + '</button>').join('');
  $('#anchor').innerHTML = ANCHORS.map(a => '<button data-anchor="' + a.id + '" aria-pressed="' + (a.id === st.anchor) + '">' + esc(a.name) + '</button>').join('');
  $('#layoutHelp').textContent = LAYOUTS.find(l => l.id === st.layout).help + ' Anchor: ' + anchorMd('[pskills | a2h-editor | build]');
  const t = (id, on, a, b) => { const e = $(id); e.setAttribute('aria-pressed', on); e.textContent = on ? a : b; };
  t('#pageIds', st.pageIds, 'On', 'Off');
  t('#annot', st.annotate, 'Annotate: on', 'Annotate: off');
  document.body.classList.toggle('annot', st.annotate);
  const open = st.notes.filter(n => n.status !== 'done').length;
  $('#openNotes').textContent = 'Queue (' + open + ')';
  document.body.classList.toggle('dmode', dm.on);
  $('#dmode').setAttribute('aria-pressed', dm.on);
  $('#dmodeLabel').textContent = dm.on ? 'Dictation mode: on' : 'Dictation mode';
  $('#popMic').setAttribute('aria-pressed', dictFor === 'pop');
  $('#popMic').lastChild.textContent = dictFor === 'pop' ? 'Stop' : 'Dictate';
  $('#popMic').disabled = dm.on;
}

// ───────── notes: storage
function setNotes(list) {
  st.notes = list.slice().sort((a, b) => String(a.at).localeCompare(String(b.at)));
  controls(); marks(); if (!$('#drawer').hidden) drawList();
}
function stateLine() {
  $('#storeState').textContent = st.mode === 'db' ? 'Each note waits here, saved in this artifact. When you finish, say "done" in the chat one time. I read the whole queue and mark each note done.'
    : st.mode === 'wait' ? 'Connecting to the artifact store…'
    : 'Each note waits here, saved in this browser only. When you finish, press Copy as markdown and paste the whole queue into the chat.';
}
async function save(n) {
  const i = st.notes.findIndex(x => x.id === n.id);
  const list = st.notes.slice(); if (i < 0) list.push(n); else list[i] = n;
  setNotes(list);
  if (st.mode === 'db') { try { await st.db.doc('notes/' + n.id).set(n); } catch (e) { toLocal('The artifact store refused the write.'); } }
  else store.set('notes', st.notes);
}
async function drop(id) {
  setNotes(st.notes.filter(n => n.id !== id));
  if (st.mode === 'db') { try { await st.db.doc('notes/' + id).delete(); } catch (e) {} }
  else store.set('notes', st.notes);
}
function toLocal(why) { st.mode = 'local'; stateLine(); if (why) $('#storeState').textContent = why + ' ' + $('#storeState').textContent; store.set('notes', st.notes); }
async function connect() {
  setNotes(store.get('notes', []));
  st.mode = 'wait'; stateLine();
  const c = await getClaude();
  if (!c) { toLocal(); return; }
  const timer = setTimeout(() => { if (st.mode === 'wait') toLocal('The artifact store did not answer.'); }, 10000);
  let db = null;
  try { db = await c.use('db'); diag.store = db ? 'connected' : 'refused (null)'; } catch (e) { db = null; diag.store = 'error'; }
  if (!db) { clearTimeout(timer); toLocal(); return; }
  st.db = db;
  db.collection('notes').onSnapshot(snap => {
    clearTimeout(timer); st.mode = 'db'; stateLine();
    setNotes(snap.docs.map(d => Object.assign({}, d.data())));
  }, () => { clearTimeout(timer); toLocal('The artifact store gave an error.'); });
}

// ───────── notes: marks on the page
const keyOf = n => n.surface + '|' + (n.view || '') + '|' + n.part;
function partEl(n) {
  const a = document.getElementById('s-' + n.surface); if (!a) return null;
  if (n.part === 'whole') return a;
  return a.querySelector('[data-part="' + CSS.escape(n.part) + '"]' + (n.view ? '[data-view="' + n.view + '"]' : ':not([data-view])')) || a;
}
function marks() {
  document.querySelectorAll('.has-note').forEach(e => { e.classList.remove('has-note'); e.removeAttribute('data-n'); });
  const count = new Map();
  for (const n of st.notes) if (n.status !== 'done') { const e = partEl(n); if (e) count.set(e, (count.get(e) || 0) + 1); }
  count.forEach((c, e) => { e.classList.add('has-note'); e.dataset.n = c; });
}

// ───────── popover
let draft = null;
function snippetOf(el) { return (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 90); }
function openPop(n, x, y) {
  draft = n;
  const s = S.find(s => s.id === n.surface);
  $('#popCtx').textContent = s.title + ' · ' + (n.part === 'whole' ? 'whole surface' : (n.view ? n.view + ' ' : '') + n.part) + (n.snippet ? ' · "' + n.snippet + '"' : '');
  $('#popKinds').innerHTML = KINDS.map(k => '<button data-kind="' + k + '" aria-pressed="' + (k === n.kind) + '">' + k + '</button>').join('');
  $('#popText').value = n.text || '';
  $('#popPartial').textContent = '';
  const p = $('#pop'); p.hidden = false;
  const w = p.offsetWidth, h = p.offsetHeight;
  p.style.left = Math.max(12, Math.min(x - w / 2, innerWidth - w - 12)) + 'px';
  p.style.top = Math.max(12, Math.min(y + 14, innerHeight - h - 12)) + 'px';
  $('#popText').focus();
}
function closePop() { if (dictFor === 'pop') dict.stop().catch(() => {}); $('#pop').hidden = true; $('#popPartial').textContent = ''; draft = null; }
async function commitPop() {
  if (dictFor === 'pop') { try { await dict.stop(); } catch (e) {} }
  const text = $('#popText').value.trim();
  if (!draft || !text) { $('#popText').focus(); return; }
  save(Object.assign({}, draft, {text, at: draft.at || new Date().toISOString(), edited: draft.at ? new Date().toISOString() : undefined}));
  closePop();
}

// ───────── drawer
const LNAME = id => LAYOUTS.find(l => l.id === id)?.name || id;
const ANAME = id => ANCHORS.find(a => a.id === id)?.name || id;
function drawList() {
  if (!st.notes.length) { $('#noteList').innerHTML = '<p class="empty">The queue is empty. Turn on Annotate or Dictation mode, then click any block.</p>'; return; }
  $('#noteList').innerHTML = S.filter(s => st.notes.some(n => n.surface === s.id)).map(s => '<h3>' + esc(s.title) + ' <span class="src">' + esc(G.find(g => g.id === s.group).title) + '</span></h3>' +
    st.notes.filter(n => n.surface === s.id).map(n => '<div class="note' + (n.status === 'done' ? ' done' : '') + '"><div class="nm"><span class="kc">' + esc(n.kind) + '</span>' + (n.via === 'dictation' ? '<span class="via">dictated</span> ' : '') +
      esc((n.part === 'whole' ? 'whole surface' : (n.view ? n.view + ' ' : '') + n.part) + (n.snippet ? ' · "' + n.snippet + '"' : '')) + '</div>' +
      '<p class="nt">' + esc(n.text) + '</p><div class="nm">Layout ' + esc(LNAME(n.layout)) + (n.anchor ? ' · anchor ' + esc(ANAME(n.anchor)) : '') + (n.status === 'done' ? ' · done' : '') + '</div>' +
      '<div class="row"><button class="btn" data-go="' + n.id + '">Show</button><button class="btn" data-edit="' + n.id + '">Edit</button><button class="btn" data-done="' + n.id + '">' + (n.status === 'done' ? 'Reopen' : 'Done') + '</button><button class="btn" data-del="' + n.id + '">Delete</button></div></div>').join('')).join('');
}
function asMarkdown() {
  const open = st.notes.filter(n => n.status !== 'done');
  let out = '# A2H editor queue\n\n' + open.length + ' open notes. Settings now: option layout ' + LNAME(st.layout) + ', anchor ' + ANAME(st.anchor) + '.\n';
  for (const s of S) {
    const ns = open.filter(n => n.surface === s.id); if (!ns.length) continue;
    out += '\n## ' + s.title + ' (' + s.id + ')\nSource: ' + s.source + '\n\n';
    out += ns.map(n => '- **' + n.kind + '** on ' + (n.part === 'whole' ? 'the whole surface' : (n.view ? n.view + ' ' : '') + n.part + (n.snippet ? ' "' + n.snippet + '"' : '')) +
      ' (layout ' + LNAME(n.layout) + (n.anchor ? ', anchor ' + ANAME(n.anchor) : '') + ')\n  ' + n.text.replace(/\n/g, '\n  ')).join('\n') + '\n';
  }
  return out;
}

// ───────── dictation: a mic in the note box, and dictation mode
let dict = null, dictFor = null, dictNA = '';
const NA_VIEW = 'Dictation is not offered in this view. It works on claude.ai in Chrome or Edge, and in the main window of the Claude desktop app. It does not work in Safari, Firefox, or the mobile apps.';
async function getClaude() {
  for (let i = 0; i < 50; i++) { if (window.claude && window.claude.use) return window.claude; await new Promise(r => setTimeout(r, 200)); }
  return null;
}
const diag = {claude: 'waiting', store: 'waiting', dictation: 'waiting', t0: performance.now()};
function browserName() {
  const b = (navigator.userAgentData && navigator.userAgentData.brands || []).map(x => x.brand + ' ' + x.version).filter(x => !/Not.?A.?Brand/i.test(x));
  if (b.length) return b.join(', ');
  const u = navigator.userAgent;
  return /Firefox\//.test(u) ? 'Firefox' : /Safari\//.test(u) && !/Chrome\//.test(u) ? 'Safari' : u.slice(0, 60);
}
function diagLine() {
  return ' Details: Claude runtime ' + diag.claude + ', store ' + diag.store + ', dictation ' + diag.dictation + ', browser ' + browserName() + (window.top !== window ? ', in a frame' : '') + '.';
}
function tellNA(where) {
  const msg = (dictNA || 'Dictation is still starting. Try again in a moment.') + diagLine();
  if (where === 'pop') { $('#popPartial').textContent = msg; return; }
  const f = $('#floatcap'); f.hidden = false; f.textContent = msg; setTimeout(() => { if (!dm.on) f.hidden = true; }, 15000);
}
const dm = {on: false, note: null, el: null, buf: '', partial: '', timer: 0, caps: new Map()};
function dictMsg(code) {
  return code === 'not_granted' ? 'Dictation is off for this page. You can still type.'
    : code === 'dismissed' ? 'Dictation needs your yes. Click the mic again to be asked.'
    : code === 'rate_limited' ? 'Dictation is busy. Try again in a moment.'
    : code === 'unavailable' ? NA_VIEW
    : code === 'time_limit' ? 'Dictation stops after 60 minutes. Start it again to go on.'
    : !code || code === 'stopped' || code === 'viewer_stopped' || code === 'hidden' ? '' : 'Dictation stopped because of an error.';
}
async function initDictation() {
  const c = await getClaude();
  diag.claude = c ? 'found after ' + Math.round(performance.now() - diag.t0) + ' ms' : 'not found in 10 s';
  if (!c) { dictNA = 'This copy of the page runs outside Claude, so dictation is off. Open the published artifact to use it.'; markNA(); return; }
  try { dict = await c.use('dictation'); diag.dictation = dict ? 'ready' : 'refused by Claude (null)'; } catch (e) { dict = null; diag.dictation = 'error ' + (e && e.message || e); }
  if (!dict) { dictNA = NA_VIEW; markNA(); return; }
  dict.onPartial(({text}) => {
    if (dictFor === 'pop') $('#popPartial').textContent = text;
    else if (dictFor === 'mode') { dm.partial = text; drawCap(); }
  });
  dict.onFinal(({text}) => {
    if (dictFor === 'pop') { const ta = $('#popText'); ta.value = ta.value ? ta.value + text : text.trimStart(); $('#popPartial').textContent = ''; }
    else if (dictFor === 'mode') modeText(text);
  });
  dict.onState(({state, reason}) => {
    if (state !== 'idle') return;
    if (dictFor === 'mode' && dm.on) endMode(dictMsg(reason));
    if (dictFor === 'pop' && reason && reason !== 'stopped') $('#popPartial').textContent = dictMsg(reason);
    dictFor = null; controls();
  });
}
function markNA() { document.querySelectorAll('.dictate').forEach(b => { b.classList.add('na'); b.title = dictNA; }); }
function toggleMode() {
  if (!dict) { tellNA('bar'); return; }
  if (dm.on) { dict.stop().catch(() => {}).then(() => endMode('')); return; }
  if (dictFor === 'pop') dict.stop().catch(() => {});
  if (!$('#pop').hidden) closePop();
  dm.on = true; dictFor = 'mode'; dm.buf = ''; dm.partial = ''; dm.note = null; dm.el = null;
  controls(); drawCap();
  dict.start().catch(err => { endMode(dictMsg(err.code)); dictFor = null; controls(); });
}
function endMode(msg) {
  if (!dm.on) return;
  flushNote();
  if (dm.buf.trim()) msg = (msg ? msg + ' ' : '') + 'These words had no block, so they were not saved: "' + dm.buf.trim().slice(0, 80) + '"';
  dm.on = false; dm.note = null; dm.el = null; dm.buf = ''; dm.partial = '';
  dm.caps.forEach(c => c.remove()); dm.caps.clear();
  if (hov) { hov.classList.remove('hov'); hov = null; }
  controls();
  const f = $('#floatcap');
  if (msg) { f.hidden = false; f.textContent = msg; setTimeout(() => { if (!dm.on) f.hidden = true; }, 6000); } else f.hidden = true;
}
function anchorTo(el) {
  if (el === dm.el) return;
  flushNote();
  const surf = el.closest('.surf'), whole = el === surf;
  dm.el = el;
  dm.note = {id: uid(), surface: surf.dataset.sid, part: whole ? 'whole' : el.dataset.part, view: whole ? '' : (el.dataset.view || ''), snippet: whole ? '' : snippetOf(el),
    kind: 'Change', via: 'dictation', text: dm.buf.trim(), layout: st.layout, anchor: st.anchor, status: 'open', at: new Date().toISOString()};
  dm.buf = '';
  if (dm.note.text) saveSoon();
  drawCap();
}
function modeText(text) {
  dm.partial = '';
  if (dm.note) { dm.note.text = dm.note.text ? dm.note.text + text : text.trimStart(); saveSoon(); }
  else dm.buf += text;
  drawCap();
}
function saveSoon() { clearTimeout(dm.timer); const n = dm.note; dm.timer = setTimeout(() => { if (n.text.trim()) save(Object.assign({}, n)); }, 1200); }
function flushNote() { clearTimeout(dm.timer); if (dm.note && dm.note.text.trim()) save(Object.assign({}, dm.note)); }
function drawCap() {
  const f = $('#floatcap');
  if (!dm.on) return;
  f.hidden = false;
  if (!dm.note) {
    f.innerHTML = '<b>Dictation mode.</b> Talk, then click the block that your words are about. Press Esc to stop. ' + esc(dm.buf.trim()) + (dm.partial ? ' <i>' + esc(dm.partial) + '</i>' : '');
    return;
  }
  f.innerHTML = '<b>Listening.</b> Click a different block to start a new note. Press Esc to stop.';
  let c = dm.caps.get(dm.note.id);
  if (!c) { c = document.createElement('div'); c.className = 'cap'; document.body.appendChild(c); dm.caps.set(dm.note.id, c); }
  dm.caps.forEach((x, id) => x.classList.toggle('on', id === dm.note.id));
  c.innerHTML = '<b>Note ' + dm.caps.size + '</b>' + esc(dm.note.text) + (dm.partial ? ' <i>' + esc(dm.partial) + '</i>' : '') + (!dm.note.text && !dm.partial ? '<i>Talk now…</i>' : '');
  placeCaps();
}
function placeCaps() {
  dm.caps.forEach((c, id) => {
    const n = dm.note && id === dm.note.id ? dm.note : st.notes.find(x => x.id === id);
    const el = n && partEl(n);
    if (!el) { c.hidden = true; return; }
    c.hidden = false;
    const r = el.getBoundingClientRect();
    c.style.left = Math.max(scrollX + 12, Math.min(r.left + scrollX, scrollX + innerWidth - c.offsetWidth - 12)) + 'px';
    c.style.top = (r.bottom + scrollY + 6) + 'px';
  });
}

// ───────── events
let hov = null;
document.addEventListener('mouseover', e => {
  if (!st.annotate && !dm.on) return;
  const el = e.target.closest('.surf [data-part]');
  if (el === hov) return;
  if (hov) hov.classList.remove('hov');
  hov = el; if (el) el.classList.add('hov');
});
document.addEventListener('click', e => {
  const t = e.target;
  if (t.closest('#pop') || t.closest('#drawer') || t.closest('.bar') || t.closest('#floatcap')) return;
  if (dm.on) {
    const el = t.closest('.surf [data-part]') || t.closest('.surf');
    if (el) { e.preventDefault(); e.stopPropagation(); anchorTo(el); }
    return;
  }
  const add = t.closest('[data-addnote]');
  if (add) { openPop({id: uid(), surface: add.dataset.addnote, part: 'whole', kind: 'Change', layout: st.layout, anchor: st.anchor, status: 'open'}, e.clientX, e.clientY); return; }
  if (st.annotate) {
    const el = t.closest('.surf [data-part]');
    if (el) {
      e.preventDefault(); e.stopPropagation();
      openPop({id: uid(), surface: el.closest('.surf').dataset.sid, part: el.dataset.part, view: el.dataset.view || '', snippet: snippetOf(el),
        kind: 'Change', layout: st.layout, anchor: st.anchor, status: 'open'}, e.clientX, e.clientY);
      return;
    }
  }
  const tb = t.closest('.shell .tbtn');
  if (tb) { const sh = tb.closest('.shell'); const on = sh.classList.toggle('show-trace'); tb.textContent = 'Trace IDs: ' + (on ? 'ON' : 'OFF'); return; }
  const cp = t.closest('[data-copy]');
  if (cp) { const id = cp.dataset.copy; try { navigator.clipboard.writeText(id).catch(() => {}); } catch (x) {} cp.textContent = 'Copied!'; setTimeout(() => { cp.textContent = id; }, 900); return; }
  if (!$('#pop').hidden) closePop();
}, true);

$('.bar').addEventListener('click', e => {
  const l = e.target.closest('[data-layout]');
  if (l) { st.layout = l.dataset.layout; store.set('layout2', st.layout); controls(); rerender(['chat', 'convo', 'qv']); return; }
  const an = e.target.closest('[data-anchor]');
  if (an) { st.anchor = an.dataset.anchor; store.set('anchor', st.anchor); controls(); rerender(['chat', 'convo', 'qv']); return; }
  if (e.target.closest('#pageIds')) { st.pageIds = !st.pageIds; controls(); document.querySelectorAll('.shell').forEach(s => { s.classList.toggle('show-trace', st.pageIds); $('.tbtn', s).textContent = 'Trace IDs: ' + (st.pageIds ? 'ON' : 'OFF'); }); return; }
  if (e.target.closest('#annot')) { st.annotate = !st.annotate; if (!st.annotate && hov) { hov.classList.remove('hov'); hov = null; } controls(); return; }
  if (e.target.closest('#dmode')) { toggleMode(); return; }
  if (e.target.closest('#openNotes')) { $('#drawer').hidden = false; drawList(); $('#closeNotes').focus(); }
});
$('#popKinds').addEventListener('click', e => {
  const k = e.target.closest('[data-kind]'); if (!k || !draft) return;
  draft.kind = k.dataset.kind;
  $('#popKinds').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b === k));
});
$('#popSave').addEventListener('click', commitPop);
$('#popMic').addEventListener('click', () => {
  if (!dict) { tellNA('pop'); return; }
  if (dm.on) return;
  if (dictFor === 'pop') { dict.stop().catch(() => {}); return; }
  dictFor = 'pop'; controls();
  dict.start().catch(err => { dictFor = null; controls(); $('#popPartial').textContent = dictMsg(err.code); });
});
$('#popCancel').addEventListener('click', closePop);
$('#popText').addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) commitPop(); });
$('#closeNotes').addEventListener('click', () => { $('#drawer').hidden = true; });
$('#copyMd').addEventListener('click', () => {
  const md = asMarkdown(), box = $('#copyBox'), btn = $('#copyMd');
  const shown = () => { box.hidden = false; box.value = md; box.focus(); box.select(); btn.textContent = 'Select all and copy'; };
  try { navigator.clipboard.writeText(md).then(() => { btn.textContent = 'Copied'; setTimeout(() => { btn.textContent = 'Copy as markdown'; }, 1500); }, shown); } catch (x) { shown(); }
});
$('#noteList').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  const n = st.notes.find(n => n.id === (b.dataset.go || b.dataset.edit || b.dataset.done || b.dataset.del)); if (!n) return;
  if (b.dataset.del) drop(n.id);
  else if (b.dataset.done) save(Object.assign({}, n, {status: n.status === 'done' ? 'open' : 'done'}));
  else {
    const el = partEl(n);
    if (innerWidth < 900) $('#drawer').hidden = true;
    if (el) { el.scrollIntoView({block: 'center', behavior: 'smooth'}); el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); }
    if (b.dataset.edit) { const r = (el || b).getBoundingClientRect(); setTimeout(() => openPop(Object.assign({}, n), innerWidth / 2, Math.min(r.bottom, innerHeight / 2)), 300); }
  }
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { if (!$('#pop').hidden) closePop(); else if (dm.on) toggleMode(); else $('#drawer').hidden = true; }
});

addEventListener('resize', placeCaps);
renderAll();
controls();
initDictation();
stateLine();
connect();
drawDiagrams();
}
