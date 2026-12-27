// Growth of $1 on a scale where equal steps are equal percentages, with a line you can drag along to read values.

const NS = 'http://www.w3.org/2000/svg';
const S = (tag, at, text) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (text !== undefined) e.textContent = text; return e; };
const dollars = v => (v >= 100 ? `$${Math.round(v)}` : v >= 10 ? `$${v.toFixed(1)}` : `$${v.toFixed(2)}`);

export function chart(box, months, series) {
  const lines = series.map(s => { let g = 1; return { ...s, path: [1, ...s.values.map(x => (g *= Math.max(0.0001, 1 + x)))] }; });
  const labels = [null, ...months], n = months.length;
  const legend = document.createElement('ul');
  legend.className = 'legend';
  const out = lines.map(l => { const li = document.createElement('li'), key = document.createElement('i'), name = document.createElement('span'), v = document.createElement('b'); key.style.background = l.color; name.textContent = l.name; li.append(key, name, v); legend.append(li); return v; });
  const when = document.createElement('p');
  when.className = 'note';
  const holder = document.createElement('div');
  box.append(when, legend, holder);

  const draw = () => {
    const W = Math.max(280, holder.clientWidth), H = W < 520 ? 240 : 320, L = 44, R = 8, T = 10, B = 24;
    const all = lines.flatMap(l => l.path), lo = Math.log(Math.min(...all)), hi = Math.log(Math.max(...all)), pad = Math.max(0.03, (hi - lo) * 0.05);
    const x = i => L + (i / n) * (W - L - R), y = v => T + (1 - (Math.log(v) - lo + pad) / (hi - lo + 2 * pad)) * (H - T - B);
    const svg = S('svg', { viewBox: `0 0 ${W} ${H}`, width: W, height: H, role: 'img', 'aria-label': `Growth of $1. ${lines.map(l => `${l.name} ${dollars(l.path[n])}`).join(', ')}.` });
    const wide = (hi - lo) / Math.LN2, steps = wide > 6 ? [1, 10] : wide > 3 ? [1, 2, 5] : wide > 1 ? [1, 1.5, 2, 3, 5, 7] : [1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.8, 2, 2.5, 3, 4, 5, 6, 7, 8, 9];
    let lastY = 1e9;
    for (let p = -4; p < 6; p++) for (const k of steps) {
      const v = k * 10 ** p, at = y(v);
      if (Math.log(v) < lo - pad || Math.log(v) > hi + pad || lastY - at < 26) continue;
      lastY = at;
      svg.append(S('line', { x1: L, x2: W - R, y1: at, y2: at, class: v === 1 ? 'base' : 'grid' }), S('text', { x: L - 8, y: at + 4, 'text-anchor': 'end' }, v >= 1 ? `$${+v.toFixed(2)}` : `$${v.toFixed(2)}`));
    }
    let lastX = -99;
    months.forEach((m, i) => {
      const jan = m.endsWith('-01');
      if ((n > 30 ? jan : i % 3 === 0) && x(i) - lastX > 52 && x(i) < W - 20) { lastX = x(i); svg.append(S('text', { x: x(i), y: H - 6 }, n > 30 ? m.slice(0, 4) : new Date(`${m}-15`).toLocaleDateString('en-US', { month: 'short' }))); }
    });
    for (const l of [...lines].reverse()) svg.append(S('path', { d: l.path.map((v, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join(''), fill: 'none', stroke: l.color, 'stroke-width': l.width, 'stroke-linejoin': 'round' }));
    const cursor = S('line', { y1: T, y2: H - B, class: 'cursor', visibility: 'hidden' }), dots = lines.map(l => S('circle', { r: 4.5, fill: l.color, class: 'dot', visibility: 'hidden' }));
    svg.append(cursor, ...dots);
    const at = i => {
      const shown = i ?? n;
      out.forEach((v, k) => { v.textContent = dollars(lines[k].path[shown]); });
      when.textContent = i == null ? '$1 at the start became' : `$1 by ${labels[i] ? new Date(`${labels[i]}-15`).toLocaleDateString('en-US', { month: 'long', year: 'numeric' }) : 'the start'}`;
      for (const [k, d] of dots.entries()) { d.setAttribute('visibility', i == null ? 'hidden' : 'visible'); d.setAttribute('cx', x(shown)); d.setAttribute('cy', y(lines[k].path[shown])); }
      cursor.setAttribute('visibility', i == null ? 'hidden' : 'visible'); cursor.setAttribute('x1', x(shown)); cursor.setAttribute('x2', x(shown));
    };
    const move = e => { const r = svg.getBoundingClientRect(); at(Math.max(0, Math.min(n, Math.round(((e.clientX - r.left) - L) / (W - L - R) * n)))); };
    svg.addEventListener('pointermove', move); svg.addEventListener('pointerdown', move); svg.addEventListener('pointerleave', () => at(null));
    at(null);
    holder.replaceChildren(svg);
  };
  draw();
  let was = holder.clientWidth;
  new ResizeObserver(() => { if (Math.abs(holder.clientWidth - was) > 2) { was = holder.clientWidth; draw(); } }).observe(holder);
}
