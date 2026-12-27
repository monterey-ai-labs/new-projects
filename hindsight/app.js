// Draws results.json. Every number on the page was worked out beforehand by python/report.py.

import { bars, columns, grid, lines } from './charts.js';

const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids.filter(k => k != null)); return e; };
const pct = (v, d = 1) => `${v < 0 ? '−' : ''}${Math.abs(v * 100).toFixed(d)}%`;
const signed = (v, d = 1) => `${v < 0 ? '−' : '+'}${Math.abs(v * 100).toFixed(d)}%`;
const month = m => new Date(`${m}-15`).toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
const money = v => (v >= 1e12 ? `$${(v / 1e12).toFixed(1)}T` : v >= 1e9 ? `$${(v / 1e9).toFixed(1)}B` : `$${Math.round(v / 1e6)}M`);

const data = await fetch('results.json').then(r => r.json());
let chosen = data.finalists[0], way = 0;

$('title').textContent = data.title;
$('lead').textContent = data.lead;

function tabs() {
  $('picks').replaceChildren(...data.finalists.map(f => {
    const b = el('button', { type: 'button', role: 'tab', onclick: () => { chosen = f; way = 0; tabs(); idea(); } }, el('span', { textContent: f.name }), el('b', { textContent: `${signed(f.runs[0].a_year - f.runs[0].index_a_year)} a year vs S&P` }));
    b.setAttribute('aria-selected', String(f === chosen));
    return b;
  }));
}

function idea() {
  const f = chosen, run = f.runs[way], box = $('idea');
  const switcher = el('div', { className: 'switch', role: 'group' }, ...f.runs.map((r, k) => {
    const b = el('button', { type: 'button', textContent: r.name, onclick: () => { way = k; idea(); } });
    b.setAttribute('aria-pressed', String(k === way));
    return b;
  }));
  switcher.setAttribute('aria-label', 'How it was tested');

  const growth = el('div', { className: 'plot' }), when = el('div', { className: 'plot' }), years = el('div', { className: 'plot' });
  const falls = el('li', {}, el('b', { textContent: pct(run.fall, 0) }), el('span', { textContent: `worst fall, against ${pct(run.index_fall, 0)}` }));
  const wins = Object.entries(run.wins).map(([k, w]) => el('li', {}, el('b', { textContent: pct(w.won, 0) }), el('span', { textContent: `of all ${{ 1: 'one', 3: 'three', 5: 'five', 10: 'ten' }[parseInt(k, 10)]}-year stretches` })));
  box.replaceChildren(
    el('div', { className: 'two' },
      el('div', {}, el('h2', { textContent: `${pct(run.a_year)} a year, against ${pct(run.index_a_year)} for the S&P 500` }), switcher, el('p', { className: 'note', textContent: run.about }), growth),
      el('aside', {}, el('h3', { textContent: 'The rule' }), el('ul', { className: 'rule' }, ...f.rule.map(r => el('li', { textContent: r }))), el('p', { textContent: f.why }), el('p', { className: 'note', textContent: f.held }))),
    el('div', { className: 'block' }, el('h2', { textContent: 'How often it won' }), el('ul', { className: 'wins' }, ...wins, falls), el('p', { className: 'lead', textContent: 'Pick the year you’d have started and how long you’d have held on. Blue beat the S&P 500, orange lost to it.' }), when),
    el('div', { className: 'block' }, el('h2', { textContent: 'Each year against the S&P 500' }), years),
    today(f),
  );
  lines(growth, run.months, [{ name: f.name, color: 'var(--idea)', values: run.mine, width: 2.5 }, { name: 'S&P 500', color: 'var(--index)', values: run.index, width: 2 }]);
  grid(when, run.months, run.mine, run.index);
  columns(years, Object.entries(run.years).map(([y, [a, b, n]]) => ({ label: y, value: a - b, tip: `${n < 12 ? `${y}, ${n} month${n === 1 ? '' : 's'}` : y}: ${signed(a)}, and the S&P 500 ${signed(b)}` })));
}

function today(f) {
  const list = el('ul', { className: 'stocks' }), more = el('button', { type: 'button' });
  const fill = all => {
    list.replaceChildren(...f.today.slice(0, all ? 1e9 : 15).map(s => el('li', {}, el('b', { textContent: s.ticker }), el('span', { textContent: s.name }), el('em', { textContent: money(s.cap) }), el('em', { textContent: pct(s.weight, 1) }))));
    more.hidden = all || f.today.length <= 15;
    more.textContent = `Show all ${f.today.length}`;
  };
  more.onclick = () => fill(true);
  fill(false);
  return el('div', { className: 'block' }, el('h2', { textContent: f.today.length ? `What it would hold today` : 'It wouldn’t hold anything today' }),
    el('p', { className: 'lead', textContent: f.today.length ? `${f.today.length} companies passed at the end of ${month(data.asof)}. Each one shows what it’s worth and its share of the portfolio.` : `No company passed at the end of ${month(data.asof)}.` }), list, more);
}

function everything() {
  const box = $('all'), plot = el('div', { className: 'plot' });
  box.className = 'block';
  box.append(el('h2', { textContent: 'All 20 ideas' }), el('p', { className: 'lead', textContent: data.all_lead }), plot);
  bars(plot, data.all.map(i => ({ label: i.name, value: i.edge, strong: i.verdict === 'held', tip: `${i.name}: ${signed(i.a_year)} a year, ${signed(i.edge)} against the S&P 500. ${i.says}` })));
}

tabs();
idea();
everything();
$('how').className = 'block how';
$('how').append(el('h2', { textContent: 'How it was tested' }), ...data.how.map(([head, text]) => el('p', {}, el('strong', { textContent: head }), ` ${text}`)), el('p', {}, el('a', { href: 'ask/', textContent: 'Test your own idea' })), el('p', { className: 'note', textContent: 'Research, not investment advice.' }));
