// The page: a question goes in, and the answer is a chart, a table of periods, and reasons to doubt it.

import { open } from './data.js';
import { backtest, evaluate, fieldsIn, luckiest, parse, stats, yearly } from './engine.js';
import { chart } from './chart.js';

const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k != null)); return e; };
const pct = (v, digits = 1) => (v === v ? `${v < 0 ? '−' : ''}${Math.abs(v * 100).toFixed(digits)}%` : '–');
const signed = v => (v === v ? `${v < 0 ? '−' : '+'}${Math.abs(v * 100).toFixed(1)}%` : '–');
const nice = m => new Date(`${m}-15`).toLocaleDateString('en-US', { month: 'short', year: 'numeric' });

const START = "ceo.founder and ceo.gender = 'male' and ceo.age_at_founding < 24\nand tech and employees > 80 and cash / market_cap > 10%";
let store, last, span = 'all';

const ready = open().then(s => { store = s; $('about').textContent = s.manifest.about; showFields(); return s; });
ready.catch(e => { $('problem').textContent = `${e.message}. Reload to try again.`; });

// ---------- asking ----------

async function ask(text) {
  $('problem').textContent = '';
  $('busy').textContent = 'Working…';
  $('run').disabled = true;
  try {
    const q = parse(text);
    await ready;
    const need = new Set([...fieldsIn(q.where), ...fieldsIn(q.with.by), ...fieldsIn(q.with.universe)]);
    await store.load(need);
    await new Promise(r => setTimeout(r));
    const began = performance.now();
    const out = backtest(q, store.panel);
    out.took = performance.now() - began;
    out.text = text;
    out.tries = remember(text);
    out.now = matching(q);
    last = out; span = 'all';
    show();
    history.replaceState(null, '', `#${encodeURIComponent(text)}`);
  } catch (e) {
    $('problem').textContent = e.message;
    if (e.at !== undefined) { $('query').focus(); $('query').setSelectionRange(e.at, e.at + 1); }
  } finally { $('busy').textContent = ''; $('run').disabled = false; }
}

// Every different question counts, because the more you ask, the luckier the best one looks.
function remember(text) {
  const plain = text.toLowerCase().replace(/\s+/g, ' ').trim();
  let past = [];
  try { past = JSON.parse(localStorage.getItem('hindsight-tries') ?? '[]'); } catch { /* private window */ }
  if (!past.includes(plain)) past.push(plain);
  try { localStorage.setItem('hindsight-tries', JSON.stringify(past.slice(-2000))); } catch { /* private window */ }
  return past.length;
}

function matching(q) {
  const { panel } = store, m = panel.months.length - 1, hit = evaluate(q.where, panel), ok = q.with.universe ? evaluate(q.with.universe, panel) : panel.fields.tradable.data;
  const by = q.with.by ? evaluate(q.with.by, panel) : null;
  const fresh = panel.fields.fresh.data;
  let rows = [...panel.byMonth.subarray(panel.monthStart[m], panel.monthStart[m + 1])].filter(r => hit[r] > 0 && ok[r] > 0 && fresh[r] > 0);
  if (q.with.top) rows = rows.filter(r => by[r] === by[r]).sort((a, b) => by[b] - by[a]).slice(0, q.with.top);
  return rows;
}

// ---------- answering ----------

const SPANS = [['all', 'Whole period'], ['120', '10 years'], ['60', '5 years'], ['36', '3 years'], ['12', '1 year']];

const cut = (o, k) => {
  const from = k === 'all' ? 0 : Math.max(0, o.returns.length - Number(k)), s = { ...o };
  for (const key of ['months', 'returns', 'peers', 'market', 'counts', 'turnover']) s[key] = o[key].slice(from);
  s.stats = stats(s);
  return s;
};

function show() {
  const box = $('answer'), o = last;
  box.hidden = false;
  box.replaceChildren();
  if (!o.stats.names) {
    box.append(el('h2', { textContent: 'No company ever matched' }), el('p', { className: 'lead', textContent: 'Loosen a condition and try again.' }));
    return;
  }
  const v = cut(o, span), s = v.stats, better = s.cagr - s.peers;
  box.append(
    el('h2', { textContent: `${s.cagr >= 0 ? 'Grew' : 'Lost'} ${pct(Math.abs(s.cagr))} a year` }),
    el('p', { className: 'lead', textContent: `That's ${pct(Math.abs(better))} a year ${better >= 0 ? 'more' : 'less'} than companies of the same size, and the whole market ${s.market >= 0 ? 'grew' : 'lost'} ${pct(Math.abs(s.market))}. It held about ${Math.round(s.names)} compan${Math.round(s.names) === 1 ? 'y' : 'ies'} at a time.` }),
  );
  const tabs = el('div', { className: 'tabs', role: 'group' });
  tabs.setAttribute('aria-label', 'Period');
  for (const [k, name] of SPANS) {
    if (k !== 'all' && Number(k) >= o.returns.length) continue;
    const b = el('button', { type: 'button', textContent: name, onclick: () => { span = k; show(); } });
    b.setAttribute('aria-pressed', String(k === span));
    tabs.append(b);
  }
  const plot = el('div', { className: 'plot' });
  box.append(tabs, plot);
  chart(plot, v.months, [
    { name: 'Your idea', color: 'var(--idea)', values: v.returns, width: 2.5 },
    { name: 'Same-size companies', color: 'var(--peers)', values: v.peers, width: 2 },
    { name: 'Whole market', color: 'var(--market)', values: v.market, width: 2 },
  ]);
  box.append(periods(o), doubts(o), companies(o));
}

function periods(o) {
  const t = el('table'), body = el('tbody');
  t.append(el('caption', { textContent: 'Growth a year' }), el('thead', {}, el('tr', {}, ...['Period', 'Your idea', 'Same size', 'Market', 'Difference', 'Worst fall'].map(x => el('th', { scope: 'col', textContent: x })))), body);
  const years = [...new Set(o.months.map(m => m.slice(0, 4)))];
  const row = (name, s) => body.append(el('tr', {}, el('th', { scope: 'row', textContent: name }), ...[pct(s.cagr), pct(s.peers), pct(s.market), signed(s.cagr - s.peers), pct(s.drawdown, 0)].map((x, i) => el('td', { textContent: x, className: i === 3 ? (s.cagr >= s.peers ? 'up' : 'down') : '' }))));
  for (const [k, name] of SPANS) if (k === 'all' || Number(k) < o.returns.length) row(k === 'all' ? `Since ${nice(o.months[0])}` : `Past ${name}`, cut(o, k).stats);
  const more = el('details', {}, el('summary', { textContent: 'Year by year' })), t2 = el('table'), b2 = el('tbody');
  t2.append(el('thead', {}, el('tr', {}, ...['Year', 'Your idea', 'Same size', 'Market', 'Companies'].map(x => el('th', { scope: 'col', textContent: x })))), b2);
  for (const y of years) {
    const i = o.months.findIndex(m => m.startsWith(y)), j = o.months.findLastIndex(m => m.startsWith(y)) + 1;
    const g = a => a.slice(i, j).reduce((p, x) => p * (1 + x), 1) - 1;
    b2.append(el('tr', {}, el('th', { scope: 'row', textContent: j - i < 12 ? `${y}, ${j - i} months` : y }), ...[pct(g(o.returns)), pct(g(o.peers)), pct(g(o.market)), Math.round(o.counts.slice(i, j).reduce((a, b) => a + b, 0) / (j - i))].map(x => el('td', { textContent: x }))));
  }
  more.append(el('div', { className: 'scroll' }, t2));
  return el('div', {}, el('div', { className: 'scroll' }, t), more);
}

// What a careful person would ask before believing it.
function doubts(o) {
  const s = o.stats, list = el('ul'), bar = Math.max(2, luckiest(o.tries)), say = (head, text) => list.append(el('li', {}, el('strong', { textContent: head }), ` ${text}`));
  const t = s.t;
  if (t !== t) say('Too short to judge.', 'It needs at least two years of holdings.');
  else if (Math.abs(t) >= Math.max(3, bar)) say(`Hard to put down to luck (t = ${t.toFixed(1)}).`, o.tries > 1 ? `You've asked ${o.tries} questions, and the luckiest of that many useless ideas would score about ${luckiest(o.tries).toFixed(1)}.` : 'That says the gap is real, not that it will last.');
  else if (Math.abs(t) >= bar) say(`Could be real, could be luck (t = ${t.toFixed(1)}).`, 'A new idea should score 3 or more before you trust it.');
  else say(`Looks like luck (t = ${t.toFixed(1)}).`, `A difference this size turns up by chance. A new idea should score 3 or more.`);

  const n = o.returns.length, half = Math.floor(n / 2), a = yearly(o.returns, 0, half) - yearly(o.peers, 0, half), b = yearly(o.returns, half) - yearly(o.peers, half);
  say(a > 0 === b > 0 ? 'Both halves agree.' : 'The two halves disagree.', `Against same-size companies it was ${signed(a)} a year up to ${nice(o.months[half - 1])} and ${signed(b)} after.`);

  const best = [...o.gains].sort((x, y) => y[1] - x[1]).slice(0, 3), names = best.map(([c]) => store.panel.companies[c].name);
  const without = backtest(o.text, store.panel, { skip: new Set(best.map(([c]) => c)) }).stats;
  say(`Without its three best companies it's ${pct(without.cagr)} a year.`, `Those were ${names.join(', ')}.`);
  if (s.names < 20) say('Few companies.', `With about ${Math.max(1, Math.round(s.names))} at a time, one of them can decide the result.`);
  if (s.empty) say(`Nothing matched in ${s.empty} month${s.empty === 1 ? '' : 's'}.`, 'Those count as holding cash that earns nothing.');
  if (o.unknown > 0.2) say(`Unknown for ${pct(o.unknown, 0)} of companies.`, 'Something you asked about isn’t recorded for them, so they were left out.');
  const used = fieldsIn(parse(o.text).where);
  if ([...used].some(f => /^ceo\.(founder|age|gender)/.test(f))) say('Founders of dead companies are easier to miss.', store.manifest.people);
  if (used.has('employees')) say('Headcount is estimated.', store.manifest.headcount);
  say(`Costs are included.`, `It swapped ${pct(s.turnover, 0)} of its holdings a year and paid ${pct(o.opt.cost, 2)} on every trade.`);
  return el('div', { className: 'doubts' }, el('h3', { textContent: 'How far to trust it' }), list);
}

function companies(o) {
  const { panel } = store, wrap = el('div', { className: 'who' }), picks = o.picks.filter(p => p.rows.length);
  const line = (r, value) => { const c = panel.companies[panel.company[r]]; return el('li', {}, el('b', { textContent: c.ticker }), el('span', { textContent: c.name }), el('em', { textContent: value })); };
  const cap = panel.fields.market_cap.data, ret = panel.fields.next_return.data, bySize = rows => [...rows].sort((a, b) => cap[b] - cap[a]);
  const money = v => (v >= 1e12 ? `$${(v / 1e12).toFixed(1)}T` : v >= 1e9 ? `$${(v / 1e9).toFixed(1)}B` : `$${Math.round(v / 1e6)}M`);
  const fill = (ul, rows, f, all) => { ul.replaceChildren(...bySize(rows).slice(0, all ? 1e9 : 12).map(r => line(r, f(r)))); if (!all && rows.length > 12) ul.append(el('li', {}, el('button', { type: 'button', className: 'quiet', textContent: `Show all ${rows.length}`, onclick: () => fill(ul, rows, f, true) }))); };
  const now = el('ul');
  if (o.now.length) fill(now, o.now, r => money(cap[r]));
  wrap.append(el('h3', { textContent: o.now.length ? `${o.now.length} match now` : 'Nothing matches now' }), el('p', { className: 'note', textContent: `As of ${nice(panel.months.at(-1))}, with what each is worth.` }), now);
  if (picks.length) {
    const title = el('h3'), old = el('ul'), pick = el('input', { type: 'range', min: 0, max: picks.length - 1, value: picks.length - 1 });
    pick.setAttribute('aria-label', 'Month');
    const draw = () => { const p = picks[pick.value]; title.textContent = `What it held after ${nice(panel.months[p.m])}`; pick.setAttribute('aria-valuetext', nice(panel.months[p.m])); fill(old, p.rows, r => (ret[r] === ret[r] ? signed(ret[r]) : 'gone')); };
    pick.oninput = draw;
    draw();
    wrap.append(title, el('p', { className: 'note', textContent: 'With each one’s return the month after. Slide to go back.' }), pick, old);
  }
  return wrap;
}

// ---------- fields and suggestions ----------

function showFields() {
  const all = store.manifest.fields, find = $('find').value.toLowerCase(), groups = {};
  for (const [name, f] of Object.entries(all)) if (f.about && `${name} ${f.about} ${f.group}`.toLowerCase().includes(find)) (groups[f.group] ??= []).push([name, f]);
  $('field-list').replaceChildren(...Object.entries(groups).map(([g, fs]) => el('div', {}, el('h3', { textContent: g }), el('ul', {}, ...fs.map(([name, f]) => el('li', {},
    el('button', { type: 'button', textContent: name, onclick: () => insert(f.kind === 'cat' ? `${name} = '${f.values[0]}'` : name) }), el('span', { textContent: f.values?.length > 2 ? `${f.about}: ${f.values.join(', ')}` : f.about })))))));
}

function insert(text) {
  const q = $('query'), at = q.selectionStart, before = q.value.slice(0, at);
  q.setRangeText(`${before && !/\s$/.test(before) ? ' ' : ''}${text}`, at, q.selectionEnd, 'end');
  q.focus();
}

let options = [], chosen = 0;
function suggest() {
  const q = $('query'), word = /[a-z_][\w.]*$/i.exec(q.value.slice(0, q.selectionStart))?.[0].toLowerCase();
  options = word?.length > 1 && store ? Object.entries(store.manifest.fields).filter(([n, f]) => f.about && n !== word && (n.startsWith(word) || n.split(/[._]/).some(p => p.startsWith(word)))).sort(([a], [b]) => b.startsWith(word) - a.startsWith(word)).slice(0, 6) : [];
  chosen = 0;
  drawOptions(word);
}
function drawOptions(word) {
  const ul = $('suggest');
  ul.hidden = !options.length;
  ul.replaceChildren(...options.map(([n, f], i) => { const li = el('li', { onmousedown: e => { e.preventDefault(); complete(i, word); } }, el('b', { textContent: n }), el('span', { textContent: f.about })); li.setAttribute('role', 'option'); li.setAttribute('aria-selected', String(i === chosen)); return li; }));
}
function complete(i) {
  const q = $('query'), end = q.selectionStart, word = /[a-z_][\w.]*$/i.exec(q.value.slice(0, end))[0];
  q.setRangeText(options[i][0], end - word.length, end, 'end');
  options = []; drawOptions();
}

$('ask').onsubmit = e => { e.preventDefault(); options = []; drawOptions(); ask($('query').value); };
$('query').oninput = suggest;
$('query').onblur = () => { options = []; drawOptions(); };
$('query').onkeydown = e => {
  if (options.length && ['ArrowDown', 'ArrowUp'].includes(e.key)) { e.preventDefault(); chosen = (chosen + (e.key === 'ArrowDown' ? 1 : -1) + options.length) % options.length; drawOptions(); }
  else if (options.length && (e.key === 'Tab' || (e.key === 'Enter' && !e.metaKey && !e.ctrlKey))) { e.preventDefault(); complete(chosen); }
  else if (e.key === 'Escape') { options = []; drawOptions(); }
  else if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask($('query').value); }
};
$('open-fields').onclick = () => { const f = $('fields'); f.hidden = !f.hidden; $('open-fields').setAttribute('aria-expanded', String(!f.hidden)); if (!f.hidden) $('find').focus(); };
$('find').oninput = () => store && showFields();

let first = START;
try { if (location.hash.length > 1) first = decodeURIComponent(location.hash.slice(1)); } catch { /* a broken link */ }
$('query').value = first;
ask(first);
