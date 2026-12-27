// Four small charts drawn as SVG. Each redraws when its width changes and explains itself on hover or tap.

const NS = 'http://www.w3.org/2000/svg';
const S = (tag, at = {}, text) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (text !== undefined) e.textContent = text; return e; };
const H = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const dollars = v => (v >= 1000 ? `$${Math.round(v).toLocaleString('en-US')}` : v >= 100 ? `$${Math.round(v)}` : v >= 10 ? `$${v.toFixed(1)}` : `$${v.toFixed(2)}`);
const signed = (v, d = 0) => `${v < 0 ? '−' : '+'}${Math.abs(v * 100).toFixed(d)}%`;
const long = m => new Date(`${m}-15`).toLocaleDateString('en-US', { month: 'long', year: 'numeric' });

function live(box, draw) {
  const holder = H('div');
  box.append(holder);
  let was = 0;
  const go = () => { const w = holder.clientWidth; if (w && Math.abs(w - was) > 2) { was = w; holder.replaceChildren(draw(w)); } };
  go();
  new ResizeObserver(go).observe(holder);
}

// Growth of $1, on a scale where equal steps are equal percentages.
export function lines(box, months, series) {
  const all = series.map(s => { let g = 1; return { ...s, path: [1, ...s.values.map(x => (g *= 1 + x))] }; }), n = months.length;
  const when = H('p', 'note'), legend = H('ul', 'legend');
  const out = all.map(l => { const li = H('li'), key = H('i'), v = H('b'); key.style.background = l.color; li.append(key, H('span', '', l.name), v); legend.append(li); return v; });
  box.append(when, legend);
  live(box, W => {
    const tall = W < 520 ? 250 : 340, L = 48, R = 8, T = 10, B = 24, values = all.flatMap(l => l.path);
    const lo = Math.log(Math.min(...values)), hi = Math.log(Math.max(...values)), pad = (hi - lo) * 0.05;
    const x = i => L + (i / n) * (W - L - R), y = v => T + (1 - (Math.log(v) - lo + pad) / (hi - lo + 2 * pad)) * (tall - T - B);
    const svg = S('svg', { viewBox: `0 0 ${W} ${tall}`, role: 'img', 'aria-label': `Growth of $1. ${all.map(l => `${l.name}: ${dollars(l.path[n])}`).join('. ')}` });
    let lastY = 1e9;
    for (let p = -2; p < 6; p++) for (const k of hi - lo > 3.2 ? [1] : [1, 2, 5]) {
      const v = k * 10 ** p, at = y(v);
      if (Math.log(v) < lo - pad || Math.log(v) > hi + pad || lastY - at < 24) continue;
      lastY = at;
      svg.append(S('line', { x1: L, x2: W - R, y1: at, y2: at, class: v === 1 ? 'base' : 'line' }), S('text', { x: L - 8, y: at + 4, 'text-anchor': 'end' }, v >= 1 ? `$${v.toLocaleString('en-US')}` : `$${v.toFixed(2)}`));
    }
    let lastX = -99;
    const room = Math.max(50, (W - L - R) / 9);
    months.forEach((m, i) => { if (m.endsWith('-01') && x(i) - lastX > room && x(i) < W - 18) { lastX = x(i); svg.append(S('text', { x: x(i), y: tall - 6, 'text-anchor': 'middle' }, m.slice(0, 4))); } });
    for (const l of [...all].reverse()) svg.append(S('path', { d: l.path.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(''), fill: 'none', style: `stroke:${l.color}`, 'stroke-width': l.width, 'stroke-linejoin': 'round' }));
    const cursor = S('line', { y1: T, y2: tall - B, class: 'cursor' }), dots = all.map(l => S('circle', { r: 4.5, style: `fill:${l.color}`, class: 'dot' }));
    svg.append(cursor, ...dots);
    const at = i => {
      const k = i ?? n;
      out.forEach((v, j) => { v.textContent = dollars(all[j].path[k]); });
      when.textContent = i == null ? '$1 at the start became' : i === 0 ? 'At the start' : `$1 by ${long(months[i - 1])}`;
      for (const [j, d] of dots.entries()) { d.style.display = i == null ? 'none' : ''; d.setAttribute('cx', x(k)); d.setAttribute('cy', y(all[j].path[k])); }
      cursor.style.display = i == null ? 'none' : ''; cursor.setAttribute('x1', x(k)); cursor.setAttribute('x2', x(k));
    };
    const move = e => { const r = svg.getBoundingClientRect(); at(Math.max(0, Math.min(n, Math.round((e.clientX - r.left - L) / (W - L - R) * n)))); };
    svg.addEventListener('pointermove', move); svg.addEventListener('pointerdown', move); svg.addEventListener('pointerleave', () => at(null));
    at(null);
    return svg;
  });
}

// Every start year against every number of years held. Blue won, orange lost, and stronger means by more.
export function grid(box, months, mine, index) {
  const starts = months.map((m, i) => [m, i]).filter(([m]) => m.endsWith('-01')), n = months.length;
  if (!months[0].endsWith('-01')) starts.unshift([months[0], 0]);
  const cells = [], step = starts.length > 30 ? 2 : 1, rows = starts.filter(([, i], k) => k % step === 0 && i + 12 <= n), most = Math.min(20, Math.floor(n / 12));
  rows.forEach(([m, i], r) => {
    for (let y = 1; y <= most && i + y * 12 <= n; y++) {
      let a = 1, b = 1;
      for (let k = i; k < i + y * 12; k++) { a *= 1 + mine[k]; b *= 1 + index[k]; }
      cells.push({ r, y, m, a: a ** (1 / y) - 1, b: b ** (1 / y) - 1 });
    }
  });
  const say = H('p', 'note'), rest = `${Math.round(cells.filter(c => c.a > c.b).length / cells.length * 100)}% of these ${cells.length} squares are blue.`;
  say.textContent = rest;
  say.setAttribute('aria-live', 'polite');
  live(box, W => {
    const L = 48, T = 22, w = (W - L) / most, h = Math.max(15, Math.min(26, w * 0.8)), tall = T + rows.length * h + 4;
    const svg = S('svg', { viewBox: `0 0 ${W} ${tall}`, role: 'img', 'aria-label': `Start year by years held. ${rest}` });
    for (let y = 1; y <= most; y++) if (w > 26 || y === 1 || y % 5 === 0) svg.append(S('text', { x: L + (y - 0.5) * w, y: 13, 'text-anchor': 'middle' }, y === 1 && w > 44 ? '1 year' : y));
    rows.forEach(([m], r) => svg.append(S('text', { x: L - 8, y: T + (r + 0.5) * h + 4, 'text-anchor': 'end' }, m.slice(0, 4))));
    for (const c of cells) {
      const gap = c.a - c.b, much = Math.min(1, Math.abs(gap) / 0.1);
      const cell = S('rect', { x: L + (c.y - 1) * w + 1, y: T + c.r * h + 1, width: w - 2, height: h - 2, rx: 2, style: `fill:color-mix(in oklab, var(${gap > 0 ? '--idea' : '--index'}) ${Math.round(18 + much * 82)}%, var(--middle))` });
      const show = () => { svg.querySelector('.on')?.classList.remove('on'); cell.classList.add('on'); say.textContent = `Start ${long(c.m)}, hold ${c.y} year${c.y > 1 ? 's' : ''}: ${signed(c.a, 1)} a year, and the S&P 500 ${signed(c.b, 1)}.`; };
      cell.addEventListener('pointerenter', show); cell.addEventListener('pointerdown', show);
      svg.append(cell);
    }
    svg.addEventListener('pointerleave', () => { svg.querySelector('.on')?.classList.remove('on'); say.textContent = rest; });
    return svg;
  });
  box.append(say);
}

// One column a year, up for years it won and down for years it lost.
export function columns(box, items) {
  const say = H('p', 'note'), won = items.filter(i => i.value > 0).length, rest = `It won ${won} of ${items.length} years. Tap one to see it.`;
  say.textContent = rest;
  live(box, W => {
    const tall = 220, L = 48, T = 8, B = 22, hi = Math.max(0.05, ...items.map(i => i.value)), lo = Math.min(-0.05, ...items.map(i => i.value));
    const y = v => T + (hi - v) / (hi - lo) * (tall - T - B), w = (W - L) / items.length;
    const svg = S('svg', { viewBox: `0 0 ${W} ${tall}`, role: 'img', 'aria-label': `Difference from the S&P 500 each year. ${items.map(i => `${i.label} ${signed(i.value)}`).join(', ')}` });
    const step = [0.05, 0.1, 0.2, 0.5, 1].find(s => (hi - lo) / s <= 5) ?? 2;
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) svg.append(S('line', { x1: L, x2: W, y1: y(v), y2: y(v), class: Math.abs(v) < 1e-9 ? 'base' : 'line' }), S('text', { x: L - 8, y: y(v) + 4, 'text-anchor': 'end' }, Math.abs(v) < 1e-9 ? '0' : signed(v)));
    const each = Math.ceil(46 / w);
    items.forEach((i, k) => {
      const a = y(Math.max(0, i.value)), b = y(Math.min(0, i.value)), wide = Math.min(26, w - 2), x = L + (k + 0.5) * w - wide / 2, r = Math.min(3, (b - a) / 2, wide / 2);
      const up = i.value >= 0, d = up ? `M${x} ${b}V${a + r}Q${x} ${a} ${x + r} ${a}H${x + wide - r}Q${x + wide} ${a} ${x + wide} ${a + r}V${b}Z` : `M${x} ${a}V${b - r}Q${x} ${b} ${x + r} ${b}H${x + wide - r}Q${x + wide} ${b} ${x + wide} ${b - r}V${a}Z`;
      const hit = S('rect', { x: L + k * w, y: T, width: w, height: tall - T - B, fill: 'transparent' }), show = () => { say.textContent = `${i.tip}.`; };
      hit.addEventListener('pointerenter', show); hit.addEventListener('pointerdown', show);
      svg.append(S('path', { d, style: `fill:var(${up ? '--idea' : '--index'})` }), hit);
      if (k % each === 0) svg.append(S('text', { x: L + (k + 0.5) * w, y: tall - 5, 'text-anchor': 'middle' }, i.label));
    });
    svg.addEventListener('pointerleave', () => { say.textContent = rest; });
    return svg;
  });
  box.append(say);
}

// Every idea as a bar from zero, best first.
export function bars(box, items) {
  const say = H('p', 'note');
  say.textContent = 'Difference from the S&P 500 a year. The solid bars passed every test.';
  live(box, W => {
    const row = W < 560 ? 40 : 30, small = W < 560, L = small ? 0 : 232, tall = items.length * row, hi = Math.max(0.01, ...items.map(i => i.value)), lo = Math.min(-0.01, ...items.map(i => i.value)), R = 58;
    const x = v => L + (small ? 52 : R) + (v - lo) / (hi - lo) * (W - L - R - (small ? 52 : R));
    const svg = S('svg', { viewBox: `0 0 ${W} ${tall}`, role: 'img', 'aria-label': items.map(i => `${i.label} ${signed(i.value, 1)}`).join(', ') });
    svg.append(S('line', { x1: x(0), x2: x(0), y1: 0, y2: tall, class: 'base' }));
    items.forEach((i, k) => {
      const top = k * row + (small ? 20 : 8), a = Math.min(x(0), x(i.value)), b = Math.max(x(0), x(i.value)), up = i.value >= 0;
      svg.append(S('text', { x: small ? 0 : L - 4, y: small ? k * row + 13 : k * row + 19, 'text-anchor': small ? 'start' : 'end', class: i.strong ? 'strong' : '' }, i.label),
        S('rect', { x: a, y: top, width: Math.max(1.5, b - a), height: small ? 12 : 14, rx: 2, style: `fill:var(${up ? '--idea' : '--index'});opacity:${i.strong ? 1 : 0.42}` }),
        S('text', { x: up ? b + 7 : a - 7, y: top + (small ? 10 : 11), 'text-anchor': up ? 'start' : 'end' }, signed(i.value, 1)));
      const hit = S('rect', { x: 0, y: k * row, width: W, height: row, fill: 'transparent' }), show = () => { say.textContent = i.tip; };
      hit.addEventListener('pointerenter', show); hit.addEventListener('pointerdown', show);
      svg.append(hit);
    });
    return svg;
  });
  box.append(say);
}
