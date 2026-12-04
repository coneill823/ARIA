// The Brain: the notes of the Obsidian vault and what connects them, as a
// map you can move around in.
//
// The server reads the vault and says what is there (/api/brain/graph:
// nodes, links, groups, the numbers); this module lays it out and draws
// it. Where a note sits says which notes it belongs with: linked notes
// pull together, and each group towards its own middle. Colour repeats
// that for the three largest groups only — on a map any two groups can
// end up side by side, and three hues is as many as everyone can still
// tell apart there, the colour-blind included. Every other group is
// neutral; all of them are named in the panel and picked out from there.
// Shape says what a thing is (note, project hub, tag, unwritten note); a
// dashed line, that the connection is one she worked out rather than one
// somebody wrote.

import { $, $$, h, clear, api, bus, md, toast, modal, store } from './core.js';

let app = null;                       // { go }, from the shell
let data = null, loadedAt = 0, loading = false, stale = true;
let nodes = [], links = [], shown = [], shownLinks = [], byId = new Map();
let groups = new Map();               // group id -> { id, name, size, slot }
let sel = null, hover = null, spot = null, route = null, card = null;
let visible = false, want = null, auto = true;
let canvas = null, ctx = null, W = 0, H = 0, dpr = 1, INK = null;
let alpha = 0, raf = 0, dirty = true, drag = null, held = null, hushed = null;
const view = { x: 0, y: 0, k: 1 };
const drawn = Object.assign({ tags: true, missing: true, inferred: true },
                            store.get('aria.brain.show', {}));

const ALPHA_MIN = 0.004, COOL = 0.977, KEEP = 0.6;
const CHARGE = 120, THETA2 = 0.81, FAR2 = 900 * 900, GRAVITY = 0.035, GROUP = 0.07;
const GOLDEN = 2.399963229728653;
const DATE = /^\d{4}-\d{2}-\d{2}(?:[ T_-]\d{2,4})?\s*/;
const WHAT = { project: 'project hub', document: 'project paper', research: 'research she kept',
               journal: 'journal page', note: 'a note you dictated' };

// A note's name the way it is said: without the date it is filed under.
const name = n => n.label.replace(DATE, '') || n.label;
const clip = (s, n) => (s.length > n ? s.slice(0, n - 1) + '…' : s);
const plural = (n, one, many) => n + ' ' + (n === 1 ? one : many || one + 's');
const what = n => (n.kind === 'note' ? WHAT[n.type] || 'your note'
  : n.kind === 'outside' ? 'your note, outside her folder'
  : n.kind === 'missing' ? 'linked to, not written yet'
  : n.kind === 'tag' ? 'tag' : n.kind);
const groupOf = n => groups.get(n.c);
// How large a note is drawn, in the map's own units: zooming in spreads the
// notes apart faster than it grows them, and zoomed far out none vanishes.
const rad = n => (view.k > 1 ? n.r * Math.pow(view.k, -0.6) : Math.max(n.r, 1.7 / view.k));
const color = n => { const g = groupOf(n); return g && g.slot >= 0 ? INK.series[g.slot] : INK.other; };

// ----------------------------------------------------------------- data

async function load(fresh = false) {
  if (loading) return;
  loading = true;
  $('#brain-reread').disabled = true;
  try {
    const d = await api.get('/api/brain/graph' + (fresh ? '?fresh=1' : ''));
    loadedAt = Date.now();
    stale = false;
    take(d);
  } catch (e) {
    toast(e.message, 'bad', 8000);
  }
  loading = false;
  $('#brain-reread').disabled = false;
}

function take(d) {
  const keep = sel && sel.id;
  const first = !data || !data.ready || !d.ready
    || data.source !== d.source || data.scope !== d.scope;
  data = d;
  const empty = !d.ready || !d.nodes.length;
  $('#brain-layout').hidden = empty;
  $('#brain-empty').hidden = !empty;
  for (const el of $$('#brain-bar > *')) {
    if (el.id === 'brain-scope') el.hidden = !d.ready || d.source === 'graphify';
    else if (el.id === 'brain-source') el.hidden = !d.ready || !d.graphify;
    else if (el.id === 'brain-reread') el.hidden = !d.ready;
    else if (!el.classList.contains('grow')) el.hidden = empty;
  }
  for (const b of $$('#brain-show .tgl')) b.hidden = d.source === 'graphify' && b.dataset.show !== 'inferred';
  for (const b of $$('#brain-scope button')) b.classList.toggle('on', b.dataset.v === d.scope);
  for (const b of $$('#brain-source button')) b.classList.toggle('on', b.dataset.v === d.source);
  if (empty) { nothing(d); nodes = []; links = []; shown = []; sel = hover = route = null; return; }
  build(d, first);
  sel = keep ? byId.get(keep) || null : null;
  route = null; card = null; spot = groups.has(spot) ? spot : null;
  clear($('#brain-names'), nodes.map(n => h('option', { value: n.label })));
  canvas.setAttribute('aria-label', 'The map of the brain: ' + plural(d.summary.notes, 'note') + ', '
    + plural(d.summary.links, 'connection') + ', ' + plural(d.summary.communities.length, 'group')
    + '. The same is listed beside it.');
  foot();
  resize();
  if (want) go();
  else if (sel) select(sel.id);
  else side();
  dirty = true;
  wake();
}

function build(d, first) {
  const was = first ? new Map() : new Map(nodes.map(n => [n.id, n]));
  groups = new Map();
  d.summary.communities.forEach((g, i) => groups.set(g.id, { ...g, slot: i < 3 ? i : -1 }));
  nodes = d.nodes.map((n, i) => ({ ...n, i, x: 0, y: 0, vx: 0, vy: 0, near: [], on: true, deg: 0,
    r: n.kind === 'tag' ? 4 + Math.min(5, Math.sqrt(n.d)) : 4.5 + Math.min(12, 1.9 * Math.sqrt(n.d)) }));
  byId = new Map(nodes.map(n => [n.id, n]));
  links = d.links.map(([a, b, rel, conf]) => ({ a: nodes[a], b: nodes[b], rel, soft: conf !== 'E', on: true }));
  for (const l of links) { l.a.near.push(l); l.b.near.push(l); }
  // On the map a project's paper goes by what it is — "research", not
  // "meal-planner-research": it sits beside its hub, and its whole name is
  // in the tooltip and the panel.
  const hubs = new Set(nodes.filter(n => n.type === 'project' && n.slug).map(n => n.slug));
  for (const n of nodes)
    n.said = n.type === 'document' && hubs.has(n.slug) && n.label.length > n.slug.length + 1
      && n.label.toLowerCase().startsWith(n.slug + '-') ? n.label.slice(n.slug.length + 1) : name(n);
  // The landmarks: the most connected notes and the note each group is
  // named after. Their names are written however far out the map is
  // zoomed, so there is always something to go by.
  const marks = new Set(d.summary.hubs.map(x => x.id));
  for (const g of d.summary.communities.slice(0, 14)) {
    const lead = nodes.find(n => n.c === g.id && n.kind !== 'tag' && name(n) === g.name)
      || byId.get(g.top.length ? g.top[0].id : '');
    if (lead) marks.add(lead.id);
  }
  for (const n of nodes) n.mark = marks.has(n.id);
  // Where everything starts: each group around a spot of its own, the
  // largest in the middle — worked out from the map alone, so the same
  // vault always opens as the same picture. A map that was already drawn
  // keeps its places; a new note starts beside one it is connected to.
  const packs = new Map();
  for (const n of nodes) (packs.get(n.c) || packs.set(n.c, []).get(n.c)).push(n);
  const order = [...packs.values()].sort((p, q) => q.length - p.length || p[0].c - q[0].c);
  const spread = 34 + 9 * Math.sqrt(nodes.length);
  order.forEach((pack, j) => {
    const cx = spread * Math.sqrt(j) * Math.cos(j * GOLDEN), cy = spread * Math.sqrt(j) * Math.sin(j * GOLDEN);
    pack.sort((p, q) => q.d - p.d || (p.id < q.id ? -1 : 1)).forEach((n, m) => {
      n.x = cx + 11 * Math.sqrt(m) * Math.cos(m * GOLDEN);
      n.y = cy + 11 * Math.sqrt(m) * Math.sin(m * GOLDEN);
    });
  });
  let kept = 0;
  for (const n of nodes) {
    const old = was.get(n.id);
    if (old) { n.x = old.x; n.y = old.y; kept++; }
  }
  if (kept && kept < nodes.length)
    for (const n of nodes) {
      if (was.has(n.id)) continue;
      const l = n.near.find(l => was.has((l.a === n ? l.b : l.a).id));
      if (l) { const o = l.a === n ? l.b : l.a; n.x = o.x + 14 * Math.cos(n.i); n.y = o.y + 14 * Math.sin(n.i); }
    }
  filter(false);
  auto = first || !kept;
  alpha = kept === nodes.length ? 0 : kept ? 0.3 : 1;
  settle(kept ? 120 : 420);
  if (auto) fit();
}

function filter(reheat = true) {
  for (const n of nodes) n.on = (n.kind !== 'tag' || drawn.tags) && (n.kind !== 'missing' || drawn.missing);
  for (const l of links) l.on = l.a.on && l.b.on && (drawn.inferred || !l.soft);
  for (const n of nodes) n.deg = 0;
  for (const l of links) if (l.on) { l.a.deg++; l.b.deg++; }
  shown = nodes.filter(n => n.on);
  shownLinks = links.filter(l => l.on);
  for (const b of $$('#brain-show .tgl')) b.classList.toggle('on', !!drawn[b.dataset.show]);
  if (hover && !hover.on) hover = null;
  if (reheat) { alpha = Math.max(alpha, 0.5); dirty = true; wake(); }
}

// --------------------------------------------------------------- layout
// A force layout: every link is a spring, every note pushes every other
// away (summed over a quadtree, so a large vault stays quick), everything
// leans towards the middle and towards the middle of its own group. It
// cools as it goes and then stands still.

function insert(q, p) {
  if (q.n === 0) { q.p = p; q.n = 1; q.cx = p.x; q.cy = p.y; return; }
  if (!q.kids) {                        // a leaf: one note, or several on one spot
    if (q.s < 0.01) { q.n++; return; }
    const old = q.p;
    q.p = null;
    q.kids = [null, null, null, null];
    put(q, old);
  }
  q.cx = (q.cx * q.n + p.x) / (q.n + 1);
  q.cy = (q.cy * q.n + p.y) / (q.n + 1);
  q.n++;
  put(q, p);
}

function put(q, p) {
  const half = q.s / 2, right = p.x >= q.x + half, down = p.y >= q.y + half;
  const i = (down ? 2 : 0) + (right ? 1 : 0);
  if (!q.kids[i])
    q.kids[i] = { x: q.x + (right ? half : 0), y: q.y + (down ? half : 0), s: half,
                  n: 0, cx: 0, cy: 0, kids: null, p: null };
  insert(q.kids[i], p);
}

function repel(q, a, k) {
  let dx = q.cx - a.x, dy = q.cy - a.y, d2 = dx * dx + dy * dy;
  if (q.kids && q.s * q.s / THETA2 >= d2) {         // too near to lump together
    for (const kid of q.kids) if (kid) repel(kid, a, k);
    return;
  }
  if (q.p === a || d2 > FAR2) return;
  if (d2 < 1) {                                     // on top of each other: part them
    dx = Math.cos(a.i * GOLDEN) * 0.5; dy = Math.sin(a.i * GOLDEN) * 0.5; d2 = 1;
  }
  const f = k * q.n / d2;
  a.vx -= dx * f;
  a.vy -= dy * f;
}

function tick() {
  const k = alpha;
  for (const l of shownLinks) {
    const a = l.a, b = l.b;
    let dx = b.x + b.vx - a.x - a.vx, dy = b.y + b.vy - a.y - a.vy;
    const d = Math.hypot(dx, dy) || 0.01;
    const loose = l.soft || l.rel === 'tagged';
    const pull = (d - (loose ? 66 : 44)) / d * k * (loose ? 0.3 : 0.75) / Math.min(a.deg, b.deg);
    const lean = a.deg / (a.deg + b.deg);
    dx *= pull; dy *= pull;
    b.vx -= dx * lean; b.vy -= dy * lean;
    a.vx += dx * (1 - lean); a.vy += dy * (1 - lean);
  }
  if (shown.length > 1) {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const n of shown) {
      if (n.x < x0) x0 = n.x;
      if (n.y < y0) y0 = n.y;
      if (n.x > x1) x1 = n.x;
      if (n.y > y1) y1 = n.y;
    }
    const root = { x: x0, y: y0, s: Math.max(x1 - x0, y1 - y0, 1) * 1.001, n: 0, cx: 0, cy: 0, kids: null, p: null };
    for (const n of shown) insert(root, n);
    for (const n of shown) repel(root, n, CHARGE * k);
  }
  const mid = new Map();
  for (const n of shown) {
    const m = mid.get(n.c) || mid.set(n.c, { x: 0, y: 0, n: 0 }).get(n.c);
    m.x += n.x; m.y += n.y; m.n++;
  }
  for (const n of shown) {
    n.vx -= n.x * GRAVITY * k;
    n.vy -= n.y * GRAVITY * k;
    const m = mid.get(n.c);
    if (m.n > 2) {
      n.vx += (m.x / m.n - n.x) * GROUP * k;
      n.vy += (m.y / m.n - n.y) * GROUP * k;
    }
    if (n === held) { n.vx = n.vy = 0; continue; }
    n.vx *= KEEP; n.vy *= KEEP;
    n.x += n.vx; n.y += n.vy;
  }
  alpha *= COOL;
}

// Work the layout out before it is shown, as far as `ms` allows: a small
// map appears already at rest, a large one finishes settling on screen.
function settle(ms) {
  const t0 = performance.now();
  while (alpha > ALPHA_MIN && performance.now() - t0 < ms) tick();
}

function fit() {
  if (!shown.length || !W) return;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const n of shown) {
    x0 = Math.min(x0, n.x - n.r); y0 = Math.min(y0, n.y - n.r);
    x1 = Math.max(x1, n.x + n.r); y1 = Math.max(y1, n.y + n.r);
  }
  // (room on the right for the names, which are written beside the notes)
  const k = Math.min(2.2, (W - 150) / Math.max(x1 - x0, 1), (H - 70) / Math.max(y1 - y0, 1));
  view.k = Math.max(0.05, k);
  view.x = (W - 90) / 2 - (x0 + x1) / 2 * view.k;
  view.y = H / 2 - (y0 + y1) / 2 * view.k;
  dirty = true;
}

function centre(n) {
  auto = false;
  view.k = Math.max(view.k, 1.1);
  view.x = W / 2 - n.x * view.k;
  view.y = H / 2 - n.y * view.k;
  dirty = true;
}

function frame() {
  raf = 0;
  if (!visible || !ctx) return;
  if (alpha > ALPHA_MIN) {
    const t0 = performance.now();
    do tick(); while (alpha > ALPHA_MIN && performance.now() - t0 < 9);
    if (auto) fit();
    dirty = true;
  }
  if (dirty) { dirty = false; draw(); }
  if (alpha > ALPHA_MIN) raf = requestAnimationFrame(frame);
}

function wake() {
  if (!raf && visible) raf = requestAnimationFrame(frame);
}

// -------------------------------------------------------------- drawing

function inks() {
  const s = getComputedStyle($('#view-brain'));
  const v = key => s.getPropertyValue(key).trim();
  INK = { series: [v('--series-1'), v('--series-2'), v('--series-3')], other: v('--series-other'),
          text: v('--ink-1'), dim: v('--ink-2'), link: v('--link'), lit: v('--link-lit'),
          surface: v('--surface') };
}

function resize() {
  if (!canvas) return;
  const box = $('#brain-stage').getBoundingClientRect();
  if (!box.width || !box.height) return;
  dpr = window.devicePixelRatio || 1;
  W = Math.floor(box.width);
  H = Math.floor(box.height);
  canvas.width = Math.round(W * dpr);
  canvas.height = Math.round(H * dpr);
  if (auto) fit();
  dirty = true;
  wake();
}

// What is picked out right now: null when nothing is (everything is drawn
// at full strength), else the notes that are.
function focus() {
  const around = n => {
    const set = new Set([n]);
    for (const l of n.near) if (l.on) { set.add(l.a); set.add(l.b); }
    return set;
  };
  if (route) return new Set(route.ids.map(id => byId.get(id)).filter(Boolean));
  if (sel) return around(sel);
  if (spot != null) return new Set(shown.filter(n => n.c === spot));
  if (hover) return around(hover);
  return null;
}

function lit(l) {
  if (route) return route.pairs.has(l.a.id + '|' + l.b.id);
  if (sel) return l.a === sel || l.b === sel;
  if (spot != null) return l.a.c === spot && l.b.c === spot;
  if (hover) return l.a === hover || l.b === hover;
  return false;
}

function draw() {
  const k = view.k, px = 1 / k, seen = focus();
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);
  ctx.setTransform(dpr * k, 0, 0, dpr * k, dpr * view.x, dpr * view.y);
  // ---- the connections: written ones solid, worked-out ones dashed;
  // the ones that belong to what is picked out, on top and stronger
  const strokes = (pick, style, width, dash, strength) => {
    ctx.beginPath();
    let any = false;
    for (const l of shownLinks) {
      if (!pick(l)) continue;
      ctx.moveTo(l.a.x, l.a.y);
      ctx.lineTo(l.b.x, l.b.y);
      any = true;
    }
    if (!any) return;
    ctx.setLineDash(dash ? [4 * px, 4 * px] : []);
    ctx.strokeStyle = style;
    ctx.lineWidth = width * px;
    ctx.globalAlpha = strength;
    ctx.stroke();
  };
  const quiet = seen ? 0.25 : 1;
  strokes(l => !l.soft && !(seen && lit(l)), INK.link, 1, false, quiet);
  strokes(l => l.soft && !(seen && lit(l)), INK.link, 1, true, quiet * 0.8);
  if (seen) {
    strokes(l => !l.soft && lit(l), INK.lit, route ? 2.4 : 1.5, false, 1);
    strokes(l => l.soft && lit(l), INK.lit, route ? 2.4 : 1.5, true, 1);
  }
  ctx.setLineDash([]);
  // ---- the notes
  for (const n of shown) {
    const faded = seen && !seen.has(n), col = color(n), r = rad(n);
    ctx.globalAlpha = faded ? 0.16 : 1;
    ctx.beginPath();
    if (n.kind === 'tag') {
      ctx.moveTo(n.x, n.y - r); ctx.lineTo(n.x + r, n.y);
      ctx.lineTo(n.x, n.y + r); ctx.lineTo(n.x - r, n.y);
      ctx.closePath();
    } else ctx.arc(n.x, n.y, r, 0, 6.2832);
    if (n.kind === 'missing' || n.kind === 'outside') {
      // not written, or not hers to read: an outline, the surface inside
      ctx.fillStyle = INK.surface;
      ctx.fill();
      ctx.setLineDash(n.kind === 'missing' ? [3 * px, 3 * px] : []);
      ctx.strokeStyle = col;
      ctx.lineWidth = 1.8 * px;
      ctx.stroke();
      ctx.setLineDash([]);
    } else {
      ctx.fillStyle = col;
      ctx.fill();
      ctx.strokeStyle = INK.surface;         // a rim, so touching notes stay two
      ctx.lineWidth = 1.5 * px;
      ctx.stroke();
      if (n.type === 'project') {            // a project's hub wears a ring
        ctx.beginPath();
        ctx.arc(n.x, n.y, r + 3 * px, 0, 6.2832);
        ctx.strokeStyle = col;
        ctx.lineWidth = 1.5 * px;
        ctx.stroke();
      }
    }
  }
  ctx.globalAlpha = 1;
  for (const n of [sel, route && byId.get(route.ids[route.ids.length - 1]), hover]) {
    if (!n || !n.on) continue;
    ctx.beginPath();
    ctx.arc(n.x, n.y, rad(n) + (n.type === 'project' ? 6.5 : 4) * px, 0, 6.2832);
    ctx.strokeStyle = INK.text;
    ctx.lineWidth = (n === hover && n !== sel ? 1.2 : 2) * px;
    ctx.stroke();
  }
  names(seen);
}

// The names: of what is picked out always; otherwise of the landmarks and
// of the notes large enough at this zoom — the most connected first, none
// on top of another.
function names(seen) {
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.font = '11.5px system-ui, "Segoe UI", sans-serif';
  ctx.textBaseline = 'middle';
  ctx.lineJoin = 'round';
  const list = [];
  for (const n of shown) {
    const first = n === sel || n === hover;
    if (seen ? !seen.has(n) : rad(n) * view.k < 7.2 && !n.mark) continue;
    list.push([first ? 2 : seen ? 1 : 0, n]);
  }
  list.sort((p, q) => q[0] - p[0] || q[1].mark - p[1].mark || q[1].deg - p[1].deg || (p[1].id < q[1].id ? -1 : 1));
  // A name stands beside its note: to the right, or to the left when the
  // right would run across another name or another note. With no room on
  // either side it is left out (the pointer and the panel still say it) —
  // unless the note is a landmark or one of those picked out, which are
  // named wherever no other name stands.
  const discs = [];
  for (const n of shown) {
    if (seen && !seen.has(n)) continue;         // (the dimmed ones are background)
    const x = n.x * view.k + view.x, y = n.y * view.k + view.y, r = rad(n) * view.k + 2;
    if (x > -r && x < W + r && y > -r && y < H + r) discs.push([x - r, y - r, x + r, y + r, n]);
  }
  const over = (p, q) => p[0] < q[2] && p[2] > q[0] && p[1] < q[3] && p[3] > q[1];
  const taken = [];
  for (const [rank, n] of list) {
    if (taken.length >= 160) break;
    const text = clip(n.said, 36), w = ctx.measureText(text).width;
    const cx = n.x * view.k + view.x, off = rad(n) * view.k + (n.type === 'project' ? 9 : 6);
    const y = n.y * view.k + view.y;
    if (cx - off - w > W || cx + off + w < 0 || y < -8 || y > H + 8) continue;
    const right = [cx + off - 3, y - 8, cx + off + w + 3, y + 8];
    let box = right;
    if (rank < 2) {
      const sides = [right, [cx - off - w - 3, y - 8, cx - off + 3, y + 8]]
        .filter(b => !taken.some(t => over(b, t)));
      box = sides.find(b => b[0] >= 0 && b[2] <= W && !discs.some(d => d[4] !== n && over(b, d)))
        || (n.mark || rank ? sides[0] : null);
      if (!box) continue;
    }
    const x = box[0] + 3;
    taken.push(box);
    ctx.lineWidth = 3.5;
    ctx.strokeStyle = INK.surface;              // a halo: readable across lines
    ctx.strokeText(text, x, y);
    ctx.fillStyle = rank || !seen ? INK.text : INK.dim;
    ctx.globalAlpha = rank ? 1 : 0.86;
    ctx.fillText(text, x, y);
  }
  ctx.globalAlpha = 1;
}

// ---------------------------------------------------------- interaction

const spotOf = e => {
  const box = canvas.getBoundingClientRect();
  return { x: e.clientX - box.left, y: e.clientY - box.top };
};

function at(p) {
  const x = (p.x - view.x) / view.k, y = (p.y - view.y) / view.k;
  let best = null, gap = 5 / view.k;
  for (const n of shown) {
    const d = Math.hypot(n.x - x, n.y - y) - rad(n);
    if (d < gap) { gap = d; best = n; }
  }
  return best;
}

function tip(n, p) {
  const el = $('#brain-tip');
  if (!n) { el.hidden = true; return; }
  const g = groupOf(n);
  clear(el,
    h('b', { text: n.label }),
    h('span', { text: what(n) + (g ? ' · in “' + g.name.replace(DATE, '') + '”' : '') }),
    h('span', { text: plural(n.deg, 'connection') + (sel && sel !== n ? ' · shift-click: the way from ' + clip(name(sel), 24) : '') }));
  el.hidden = false;
  const w = el.offsetWidth, ht = el.offsetHeight;
  el.style.left = Math.max(6, Math.min(W - w - 6, p.x + 14)) + 'px';
  el.style.top = Math.max(6, p.y + 16 + ht > H ? p.y - ht - 10 : p.y + 16) + 'px';
}

function zoom(factor, p) {
  const k = Math.max(0.05, Math.min(6, view.k * factor));
  view.x = p.x - (p.x - view.x) * k / view.k;
  view.y = p.y - (p.y - view.y) * k / view.k;
  view.k = k;
  auto = false;
  dirty = true;
  wake();
}

function listen() {
  canvas.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    const p = spotOf(e);
    drag = { n: at(p), x: p.x, y: p.y, vx: view.x, vy: view.y, moved: false, shift: e.shiftKey };
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener('pointermove', e => {
    const p = spotOf(e);
    if (drag) {
      if (!drag.moved && Math.hypot(p.x - drag.x, p.y - drag.y) < 4) return;
      drag.moved = true;
      auto = false;
      tip(null);
      if (drag.n) {                               // a note goes where it is put
        held = drag.n;
        held.x = (p.x - view.x) / view.k;
        held.y = (p.y - view.y) / view.k;
        alpha = Math.max(alpha, 0.2);
      } else {
        view.x = drag.vx + p.x - drag.x;
        view.y = drag.vy + p.y - drag.y;
      }
      dirty = true;
      wake();
      return;
    }
    const n = at(p);
    canvas.style.cursor = n ? 'pointer' : 'grab';
    if (n !== hover) { hover = n; dirty = true; wake(); }
    if (n !== hushed) hushed = null;
    tip(hushed ? null : n, p);
  });
  const up = e => {
    const d = drag;
    drag = held = null;
    if (!d || d.moved || e.type === 'pointercancel') return;
    hushed = d.n;
    tip(null);
    if (!d.n) unpick();
    else if (d.shift && sel && sel !== d.n) way(d.n.id);
    else select(d.n.id);
  };
  canvas.addEventListener('pointerup', up);
  canvas.addEventListener('pointercancel', up);
  canvas.addEventListener('pointerleave', () => {
    tip(null);
    if (hover) { hover = null; dirty = true; wake(); }
  });
  canvas.addEventListener('wheel', e => {
    e.preventDefault();
    zoom(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), spotOf(e));
  }, { passive: false });
  canvas.addEventListener('keydown', e => {
    const mid = { x: W / 2, y: H / 2 }, step = 60;
    if (e.key === 'Escape') unpick();
    else if (e.key === '+' || e.key === '=') zoom(1.25, mid);
    else if (e.key === '-') zoom(0.8, mid);
    else if (e.key === '0') { auto = true; fit(); wake(); }
    else if (e.key.startsWith('Arrow')) {
      auto = false;
      view.x += e.key === 'ArrowLeft' ? step : e.key === 'ArrowRight' ? -step : 0;
      view.y += e.key === 'ArrowUp' ? step : e.key === 'ArrowDown' ? -step : 0;
      dirty = true;
      wake();
    } else return;
    e.preventDefault();
  });
}

// ------------------------------------------------------------ selection

function address() {
  app.go({ view: 'brain', note: sel ? sel.id : '', to: route ? route.to : '' },
         { quiet: true, replace: true });
}

function unpick() {
  if (!sel && !route && spot == null) return;
  sel = route = card = null;
  spot = null;
  address();
  side();
  dirty = true;
  wake();
}

function reveal(n) {             // a note a filter hides is shown when asked for
  if (n.on) return;
  if (n.kind === 'tag') drawn.tags = true;
  if (n.kind === 'missing') drawn.missing = true;
  store.set('aria.brain.show', drawn);
  filter();
}

async function select(id, { centred = false } = {}) {
  const n = byId.get(id);
  if (!n) { toast('That note is not on the map any more.', 'bad'); return; }
  reveal(n);
  sel = n;
  route = null;
  spot = null;
  card = null;
  if (centred) centre(n);
  address();
  side();                                   // what is known already, at once
  dirty = true;
  wake();
  try {
    const info = await api.get('/api/brain/node?id=' + encodeURIComponent(id));
    if (sel !== n || route) return;
    card = info;
    side();
  } catch (e) {
    if (sel === n) toast(e.message, 'bad');
  }
}

// The nearest way from the selected note to another one.
async function way(id) {
  const from = sel, to = byId.get(id);
  if (!from || !to || from === to) return;
  reveal(to);
  try {
    const res = await api.get('/api/brain/path?from=' + encodeURIComponent(from.id)
                              + '&to=' + encodeURIComponent(id));
    if (sel !== from) return;
    const ids = res.steps.map(s => s.id), pairs = new Set();
    for (let i = 1; i < ids.length; i++) {
      pairs.add(ids[i - 1] + '|' + ids[i]);
      pairs.add(ids[i] + '|' + ids[i - 1]);
    }
    route = { ids: ids.length ? ids : [from.id, id], pairs, to: id, say: res.say, steps: res.steps };
    for (const s of res.steps) { const n = byId.get(s.id); if (n) reveal(n); }
    address();
    side();
    dirty = true;
    wake();
  } catch (e) {
    toast(e.message, 'bad');
  }
}

// Asked for from elsewhere — a link in the chat, the address bar.
function go() {
  const w = want;
  want = null;
  if (!w || !byId.has(w.note)) { side(); return; }
  select(w.note, { centred: true }).then(() => { if (w.to && byId.has(w.to)) way(w.to); });
}

function byName(text) {
  // "note#heading" and "folder/note" both mean the note; "#tag" is a tag
  const said = String(text).trim();
  const key = (said.startsWith('#') ? said : said.split('#')[0].split('/').pop()).trim().toLowerCase();
  if (!key) return null;
  return nodes.find(n => n.label.toLowerCase() === key)
    || nodes.find(n => name(n).toLowerCase() === key)
    || (key.length > 2 && nodes.find(n => n.label.toLowerCase().includes(key))) || null;
}

// ----------------------------------------------------------- side panel

const pickBtn = (n, extra) => h('button', { class: 'b-row', title: n.label,
  onclick: () => select(n.id, { centred: true }) },
  h('i', { class: 'b-dot' + (n.kind === 'tag' ? ' tag' : n.kind === 'missing' ? ' ring dashed' : n.kind === 'outside' ? ' ring' : ''),
           style: '--c:' + (color(n)) }),
  h('span', { class: 'b-name', text: name(n) }), extra || null);

function side() {
  const box = $('#brain-side');
  if (!data || !data.ready) { clear(box); return; }
  if (route) clear(box, wayCard());
  else if (sel) clear(box, noteCard());
  else clear(box, overview());
  box.scrollTop = 0;
}

function overview() {
  const s = data.summary, mine = data.source === 'aria';
  const stat = (n, label) => h('div', { class: 'b-stat' }, h('b', { text: String(n) }), h('span', { text: label }));
  const written = s.confidence.EXTRACTED || 0;
  const head = h('div', { class: 'b-head' },
    h('h2', { text: mine ? (data.scope === 'vault' ? 'Your whole vault' : 'Her notes') : 'graphify’s graph' }),
    h('div', { class: 'hint', text: data.name + (data.built ? ' · read ' + data.built.replace('T', ' ').slice(0, 16) : '') }));
  const stats = h('div', { class: 'b-stats' },
    mine ? stat(s.notes, s.notes === 1 ? 'note' : 'notes') : stat(s.nodes, s.nodes === 1 ? 'node' : 'nodes'),
    stat(s.links, s.links === 1 ? 'connection' : 'connections'),
    stat(s.communities.length, s.communities.length === 1 ? 'group' : 'groups'));
  const parts = [plural(written, 'written down', 'written down')];
  if (s.links > written) parts.push((s.links - written) + ' worked out');
  if (!mine && s.notes) parts.push(plural(s.notes, 'document'));
  if (s.tags) parts.push(plural(s.tags, 'tag'));
  if (s.missing) parts.push(s.missing + ' not written yet');
  if (s.outside) parts.push(s.outside + ' of your own notes');
  if (s.other) parts.push(s.other + ' other things');
  const kids = [head, stats, h('p', { class: 'hint b-sum', text: parts.join(' · ') })];
  if (data.note) kids.push(h('p', { class: 'b-warn', text: data.note }));
  const sect = (title, hint, rows) => rows.length && kids.push(
    h('h3', { class: 'section-h' }, title, hint ? h('span', { class: 'hint', text: hint }) : null),
    h('div', { class: 'b-list' }, rows));
  sect('Most connected', '', s.hubs.map(hub => byId.get(hub.id)).filter(Boolean).map(n =>
    pickBtn(n, h('span', { class: 'b-n', text: String(s.hubs.find(x => x.id === n.id).degree) }))));
  sect('Groups', 'notes that hang together', s.communities.slice(0, 14).map(g => {
    const info = groups.get(g.id);
    return h('button', { class: 'b-row' + (spot === g.id ? ' on' : ''),
      title: 'pick this group out on the map: ' + g.top.map(t => t.label).join(', '),
      onclick: () => { spot = spot === g.id ? null : g.id; sel = route = null; address(); side(); dirty = true; wake(); } },
      h('i', { class: 'b-dot', style: '--c:' + (info.slot >= 0 ? INK.series[info.slot] : INK.other) }),
      h('span', { class: 'b-name', text: g.name.replace(DATE, '') || g.name }),
      h('span', { class: 'b-n', text: String(g.size) }));
  }));
  if (s.communities.length > 3)
    kids.push(h('p', { class: 'hint', text: 'The three largest have a colour of their own on the map; pick any group here to see it on its own.' }));
  if (s.communities.length > 14)
    kids.push(h('p', { class: 'hint', text: 'and ' + (s.communities.length - 14) + ' smaller groups' }));
  sect('Between groups', 'what ties them together', s.bridges.map(b => {
    const a = byId.get(b.source.id), z = byId.get(b.target.id);
    if (!a || !z) return null;
    return h('button', { class: 'b-row two', title: b.source.label + ' ' + b.says + ' ' + b.target.label,
      onclick: () => select(a.id, { centred: true }).then(() => way(z.id)) },
      h('i', { class: 'b-dot', style: '--c:' + (color(a)) }),
      h('span', { class: 'b-name', text: name(a) }),
      h('i', { class: 'b-line' + (b.confidence === 'EXTRACTED' ? '' : ' soft') }),
      h('i', { class: 'b-dot', style: '--c:' + (color(z)) }),
      h('span', { class: 'b-name', text: name(z) }));
  }).filter(Boolean));
  sect('No link to or from', 'worth a link?', s.orphans.slice(0, 12).map(o => byId.get(o.id)).filter(Boolean).map(n => pickBtn(n)));
  if (s.orphan_count > 12)
    kids.push(h('p', { class: 'hint', text: 'and ' + (s.orphan_count - 12) + ' more' }));
  kids.push(h('h3', { class: 'section-h' }, 'How to read it'), key(mine));
  kids.push(h('p', { class: 'hint b-recall' },
    mine ? (data.recall
      ? 'When you ask her something these notes bear on, she is shown the ones that do and says which she went by. '
      : 'She does not draw on these notes when she answers — that is switched off. ')
      : 'This is the graph graphify made of the vault; her own answers still draw on her reading of the notes. ',
    h('a', { href: '/settings', dataset: { view: 'settings' }, text: 'Settings' })));
  return kids;
}

function key(mine) {
  const row = (mark, text) => h('div', { class: 'b-key' }, mark, h('span', { text }));
  const dot = cls => h('i', { class: 'b-dot ' + cls, style: '--c:' + (INK.other) });
  if (!mine) return h('div', { class: 'b-keys' },
    row(dot(''), 'something graphify found — the more it is connected, the larger'),
    row(h('i', { class: 'b-line' }), 'a connection found as written'),
    row(h('i', { class: 'b-line soft' }), 'one graphify inferred, or was not sure of'));
  return h('div', { class: 'b-keys' },
    row(dot(''), 'a note — the more it is connected, the larger'),
    row(dot('hub'), 'the hub of one of her projects'),
    row(dot('tag'), 'a tag'),
    row(dot('ring'), 'a note of yours she links to but does not read'),
    row(dot('ring dashed'), 'linked to, but not written yet'),
    row(h('i', { class: 'b-line' }), 'a link someone wrote, or a tag'),
    row(h('i', { class: 'b-line soft' }), 'worked out: named without a link, or about the same thing'));
}

function back(text, run) {
  return h('button', { class: 'b-back', text: '← ' + text, onclick: run });
}

// [[links]] inside a note's text lead to that note on the map.
function noteText(text) {
  const linked = text.replace(/!?\[\[([^\]|\n]+?)(?:\|([^\]\n]*))?\]\]/g, (m, target, label) =>
    '[' + (label || target).replace(/[[\]]/g, '') + ']('
    + encodeURIComponent(target.trim()).replace(/[()]/g, c => '%' + c.charCodeAt(0).toString(16)) + ')');
  return md(linked, {
    file: target => { const n = byName(target); return n ? n.label : null; },
    open: label => { const n = byName(label); if (n) select(n.id, { centred: true }); },
  });
}

function noteCard() {
  const n = sel, g = groupOf(n);
  const kids = [back('the map', unpick),
    h('h2', { class: 'b-title', text: n.label }),
    h('div', { class: 'hint', text: (card ? card.said : what(n)) + (n.file && n.kind !== 'tag' && n.kind !== 'missing' ? ' · ' + n.file : '') })];
  const acts = h('div', { class: 'row b-acts' });
  if (g) acts.append(h('button', { class: 'chipbtn', title: 'pick this group out on the map',
    onclick: () => { spot = g.id; sel = route = card = null; address(); side(); dirty = true; wake(); } },
    h('i', { class: 'b-dot', style: '--c:' + (color(n)) }), 'in “' + (g.name.replace(DATE, '') || g.name) + '”'));
  if (card && card.open) acts.append(h('a', { class: 'btn small', href: card.open,
    title: 'open this note in Obsidian on this machine', text: 'Open in Obsidian' }));
  kids.push(acts);
  const find = h('input', { list: 'brain-names', placeholder: 'How is it connected to…', autocomplete: 'off',
    spellcheck: 'false', title: 'name another note to see the nearest way between the two — or shift-click it on the map' });
  find.addEventListener('change', () => {
    const other = byName(find.value);
    if (other && other !== n) way(other.id);
    else if (find.value.trim()) toast('No note called “' + find.value.trim() + '” on the map.', 'bad');
  });
  kids.push(h('div', { class: 'b-way' }, find));
  if (!card) { kids.push(h('p', { class: 'hint', text: 'reading…' })); return kids; }
  if (card.text) kids.push(h('div', { class: 'b-text' }, noteText(card.text)));
  else if (n.kind === 'missing')
    kids.push(h('p', { class: 'hint', text: 'Nothing is written here yet: it exists only as a link from the note'
      + (card.groups.reduce((t, x) => t + x.items.length, 0) === 1 ? '' : 's') + ' below.' }));
  if (!card.groups.length)
    kids.push(h('p', { class: 'hint', text: 'It stands alone: nothing links to it and it links to nothing.' }));
  for (const grp of card.groups) {
    kids.push(h('h3', { class: 'section-h' }, grp.says, h('span', { class: 'hint', text: String(grp.items.length) })));
    kids.push(h('div', { class: 'b-list' }, grp.items.map(item => {
      const o = byId.get(item.id);
      if (!o) return h('div', { class: 'b-row gone', text: item.label });
      return pickBtn(o, item.confidence === 'EXTRACTED' ? null
        : h('i', { class: 'b-line soft', title: 'worked out by her, not a link someone wrote' }));
    })));
  }
  return kids;
}

function wayCard() {
  const a = sel, z = byId.get(route.to);
  const kids = [back(name(a), () => select(a.id)),
    h('h2', { class: 'b-title', text: 'From ' + name(a) + ' to ' + (z ? name(z) : '…') }),
    h('p', { class: 'b-say', text: route.say })];
  if (route.steps.length > 1) {
    const chain = h('div', { class: 'b-chain' });
    for (const step of route.steps) {
      if (step.via) chain.append(h('div', { class: 'b-via' },
        h('i', { class: 'b-line upright' + (step.via.confidence === 'EXTRACTED' ? '' : ' soft') }),
        h('span', { text: step.via.says })));
      const n = byId.get(step.id);
      chain.append(n ? pickBtn(n) : h('div', { class: 'b-row gone', text: step.label }));
    }
    kids.push(chain);
  }
  return kids;
}

function foot() {
  const d = data, bits = [];
  if (d.dropped) bits.push('showing the ' + d.nodes.length.toLocaleString() + ' most connected of '
    + (d.nodes.length + d.dropped).toLocaleString());
  if (d.truncated) bits.push('this vault is larger than she reads in one go: ' + d.truncated.toLocaleString() + ' notes left out');
  if (d.common_tags && d.common_tags.length)
    bits.push('#' + d.common_tags.join(', #') + ' left out — nearly every note carries it');
  bits.push('scroll to zoom · drag to move · click a note · shift-click a second for the way between them');
  $('#brain-foot').textContent = bits.join('   ·   ');
}

// ---------------------------------------------------------- empty, export

function nothing(d) {
  const box = $('#brain-empty');
  if (!d.ready) {
    clear(box, h('div', { class: 'empty' },
      h('div', { class: 'big', text: 'No brain to map yet' }),
      h('p', { text: d.why + ' Point her at your Obsidian vault and she keeps her notes there — a hub for every project, '
        + 'what you dictate, research with its sources, a daily journal — and this page shows how they connect.' }),
      h('p', {}, h('a', { class: 'btn primary', href: '/settings', dataset: { view: 'settings' }, text: 'Open Settings' }))));
    return;
  }
  const whole = d.scope === 'vault' || d.source === 'graphify';
  clear(box, h('div', { class: 'empty' },
    h('div', { class: 'big', text: whole ? 'Nothing to map' : 'She has written nothing here yet' }),
    h('p', { text: whole ? 'There are no notes in ' + d.name + '.'
      : 'Her folder in ' + d.name + ' (ARIA/) is empty. Say “note to brain: …”, approve a project, or let her research something — '
        + 'each becomes a note, and the map begins.' }),
    whole ? null : h('p', {}, h('button', { class: 'btn', text: 'Map the whole vault instead', onclick: () => setting('brain_scope', 'vault') }))));
}

async function setting(key, value) {
  try {
    await api.post('/api/config', { [key]: value });
    bus.emit('settings:changed');
    sel = route = card = null;
    spot = null;
    await load();
  } catch (e) {
    toast(e.message, 'bad');
  }
}

function exportBox() {
  const done = h('div', { class: 'b-done' });
  const write = async (what, button) => {
    button.disabled = true;
    try {
      const r = await api.post('/api/brain/export', { what });
      clear(done, h('p', {}, 'Written: ', h('code', { text: r.path })),
        r.open ? h('p', {}, h('a', { class: 'btn small', href: r.open, text: 'Open it in Obsidian' })) : null);
    } catch (e) {
      clear(done, h('p', { class: 'b-warn', text: e.message }));
    }
    button.disabled = false;
  };
  const choice = (what, file, text) => {
    const b = h('button', { class: 'btn', text: 'Write ' + file });
    b.onclick = () => write(what, b);
    return h('div', { class: 'b-choice' }, b, h('p', { class: 'hint', text }));
  };
  modal('Export the map', h('div', { class: 'b-export' },
    h('p', { text: 'Her map is not kept anywhere: it is read from your notes each time. These write it into the vault as a file, in her own folder (ARIA/) — nothing else in the vault is touched.' }),
    choice('json', 'brain-graph.json', 'Every note and connection as JSON, in the same form as graphify’s graph.json — for graphify’s own tools, or anything else that reads a graph.'),
    choice('canvas', 'Brain map.canvas', 'An Obsidian canvas: a card for every note, grouped the way the map groups them, an arrow for every written link.'),
    done));
}

// ------------------------------------------------------------ the shell

export function init(shell) {
  app = shell;
  canvas = $('#brain-canvas');
  ctx = canvas.getContext('2d');
  inks();
  listen();
  new ResizeObserver(() => { if (visible) resize(); }).observe($('#brain-stage'));
  $('#brain-find').addEventListener('change', e => {
    const n = byName(e.target.value);
    if (n) { select(n.id, { centred: true }); e.target.value = ''; }
    else if (e.target.value.trim()) toast('No note called “' + e.target.value.trim() + '” on the map.', 'bad');
  });
  for (const b of $$('#brain-scope button')) b.onclick = () => data && data.scope !== b.dataset.v && setting('brain_scope', b.dataset.v);
  for (const b of $$('#brain-source button')) b.onclick = () => data && data.source !== b.dataset.v && setting('brain_source', b.dataset.v);
  for (const b of $$('#brain-show .tgl')) b.onclick = () => {
    drawn[b.dataset.show] = !drawn[b.dataset.show];
    store.set('aria.brain.show', drawn);
    filter();
    if (sel && !sel.on) unpick();
  };
  $('#brain-fit').onclick = () => { auto = true; fit(); wake(); };
  $('#brain-reread').onclick = () => load(true);
  $('#brain-export').onclick = exportBox;
  bus.on('settings:changed', () => { stale = true; });
  // the chat answered a question about the map: show it, if the map is open
  bus.on('brain:show', t => {
    if (!visible || !data || !data.ready || !t.focus) return;
    want = { note: t.focus, to: t.path && t.path.length > 1 ? t.path[t.path.length - 1] : '' };
    go();
  });
}

export function show({ note = '', to = '' } = {}) {
  visible = true;
  if (note) want = { note, to };
  if (!data || stale || Date.now() - loadedAt > 60000) load();
  else {
    resize();
    if (want) go();
    wake();
  }
}

export function hide() {
  visible = false;
  tip(null);
}
