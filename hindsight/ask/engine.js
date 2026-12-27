// Hindsight's query language and backtester. No page code in here, so it also runs in Node.
//
//   get(growth) for(ceo.founder and cash / market_cap > 10%) with(from = 2010, rebalance = monthly)
//
// A bare condition works too. Every field holds what was public at that month's end,
// and the return belongs to the month after, so a query can't see the future.

// ---------- reading a query ----------

const SUFFIX = { '%': 0.01, bp: 0.0001, k: 1e3, K: 1e3, M: 1e6, B: 1e9, T: 1e12 };

export class QueryError extends Error {
  constructor(message, at) { super(message); this.at = at; }
}

export function tokenize(text) {
  const out = [];
  const rule = /\s+|#[^\n]*|(\d+\.?\d*|\.\d+)(%|bp\b|[kKMBT]\b)?|'([^']*)'|"([^"]*)"|([A-Za-z_][\w]*(?:\.[A-Za-z_]\w*)*)|(<=|>=|!=|<>|[-+*/(),<>=])/y;
  let at = 0;
  while (at < text.length) {
    rule.lastIndex = at;
    const m = rule.exec(text);
    if (!m) throw new QueryError(`I can't read "${text[at]}" here`, at);
    if (m[1] !== undefined) out.push({ t: 'num', v: Number(m[1]) * (SUFFIX[m[2]] ?? 1), raw: m[0], at });
    else if (m[3] !== undefined || m[4] !== undefined) out.push({ t: 'str', v: m[3] ?? m[4], at });
    else if (m[5] !== undefined) out.push({ t: 'word', v: m[5].toLowerCase(), at });
    else if (m[6] !== undefined) out.push({ t: 'op', v: m[6] === '<>' ? '!=' : m[6], at });
    at = rule.lastIndex;
  }
  out.push({ t: 'end', v: 'the end', at });
  return out;
}

const COMPARE = new Set(['=', '!=', '<', '<=', '>', '>=']);

export function parse(text) {
  const toks = tokenize(text);
  let i = 0;
  const peek = (v, k = 0) => toks[i + k] && toks[i + k].t !== 'str' && toks[i + k].v === v;
  const take = v => (peek(v) ? toks[i++] : null);
  const need = v => take(v) ?? fail(`Expected "${v}" but found "${toks[i].v}"`);
  const fail = msg => { throw new QueryError(msg, toks[i].at); };

  const or = () => { let a = and(); while (take('or')) a = { k: 'or', a, b: and() }; return a; };
  const and = () => { let a = not(); while (take('and')) a = { k: 'and', a, b: not() }; return a; };
  const not = () => (take('not') ? { k: 'not', a: not() } : compare());
  const compare = () => {
    let a = sum();
    if (take('between')) { const lo = sum(); need('and'); const hi = sum(); return { k: 'and', a: { k: 'cmp', op: '>=', a, b: lo }, b: { k: 'cmp', op: '<=', a, b: hi } }; }
    if (take('in')) {
      need('(');
      let out = null;
      do { const eq = { k: 'cmp', op: '=', a, b: sum() }; out = out ? { k: 'or', a: out, b: eq } : eq; } while (take(','));
      need(')');
      return out;
    }
    let out = null;
    while (toks[i].t === 'op' && COMPARE.has(toks[i].v)) {
      const op = toks[i++].v, b = sum(), one = { k: 'cmp', op, a, b };
      out = out ? { k: 'and', a: out, b: one } : one;
      a = b;
    }
    return out ?? a;
  };
  const sum = () => { let a = product(); while (peek('+') || peek('-')) a = { k: 'math', op: toks[i++].v, a, b: product() }; return a; };
  const product = () => { let a = unary(); while (peek('*') || peek('/')) a = { k: 'math', op: toks[i++].v, a, b: unary() }; return a; };
  const unary = () => (take('-') ? { k: 'math', op: '-', a: { k: 'num', v: 0 }, b: unary() } : atom());
  const atom = () => {
    const t = toks[i];
    if (t.t === 'num') { i++; return { k: 'num', v: t.v }; }
    if (t.t === 'str') { i++; return { k: 'str', v: t.v }; }
    if (take('(')) { const a = or(); need(')'); return a; }
    if (t.t === 'word') {
      i++;
      if (t.v === 'true' || t.v === 'false') return { k: 'num', v: t.v === 'true' ? 1 : 0 };
      if (!take('(')) return { k: 'field', v: t.v, at: t.at };
      const args = [];
      if (!peek(')')) do args.push(or()); while (take(','));
      need(')');
      return { k: 'call', v: t.v, args, at: t.at };
    }
    return fail(t.t === 'end' ? 'The query stops too early' : `Didn't expect "${t.v}" here`);
  };
  const settings = () => {
    const out = {};
    need('(');
    if (!peek(')')) do {
      const name = toks[i++];
      if (name.t !== 'word') fail('Expected a setting name, like from or rebalance');
      need('=');
      if (['by', 'universe'].includes(name.v)) { out[name.v] = or(); continue; }
      const a = toks[i++];
      let v = a.v;
      if (a.t === 'num' && peek('-')) { v = `${a.raw}`; while (take('-')) v += `-${toks[i++].raw}`; }
      out[name.v] = v;
    } while (take(','));
    need(')');
    return out;
  };

  const q = { get: ['growth'], where: null, with: {} };
  if (peek('get') && peek('(', 1)) {
    i += 2; q.get = [];
    do q.get.push(toks[i++].v); while (take(','));
    need(')');
  }
  if (peek('for') && peek('(', 1)) { i += 2; q.where = or(); need(')'); }
  else q.where = or();
  if (take('with')) q.with = settings();
  if (toks[i].t !== 'end') fail(`Didn't expect "${toks[i].v}" here. Join conditions with and / or`);
  return q;
}

export function fieldsIn(node, out = new Set()) {
  if (!node || typeof node !== 'object') return out;
  if (node.k === 'field') out.add(node.v);
  for (const key of ['a', 'b']) if (node[key]) fieldsIn(node[key], out);
  for (const a of node.args ?? []) fieldsIn(a, out);
  return out;
}

// ---------- the table: one row per company per month ----------
//
// Rows sit company by company, and a company's months are consecutive, so "12 months ago"
// is just twelve rows up.

export class Panel {
  constructor({ months, starts, firstMonth, companies }) {
    Object.assign(this, { months, starts, firstMonth, companies });
    const n = starts[starts.length - 1];
    this.n = n;
    this.company = new Int32Array(n);
    this.month = new Int16Array(n);
    this.monthStart = new Int32Array(months.length + 1);
    for (let c = 0; c + 1 < starts.length; c++) {
      for (let r = starts[c], m = firstMonth[c]; r < starts[c + 1]; r++, m++) { this.company[r] = c; this.month[r] = m; this.monthStart[m + 1]++; }
    }
    for (let m = 0; m < months.length; m++) this.monthStart[m + 1] += this.monthStart[m];
    const next = this.monthStart.slice();
    this.byMonth = new Int32Array(n);
    for (let r = 0; r < n; r++) this.byMonth[next[this.month[r]]++] = r;
    this.fields = {};
  }
}

// ---------- working out a condition for every row at once ----------
//
// NaN means "not known". Unknown never counts as a match, and neither does "not unknown".

export function evaluate(node, panel) {
  const { n } = panel;
  const run = x => {
    switch (x.k) {
      case 'num': return x.v;
      case 'str': return x;
      case 'field': {
        const f = panel.fields[x.v];
        if (!f) throw new QueryError(`There's no field called "${x.v}"`, x.at);
        return f;
      }
      case 'not': { const a = num(run(x.a), x.a); return each(a, a, p => (p !== p ? NaN : p ? 0 : 1)); }
      case 'and': return each(num(run(x.a)), num(run(x.b)), (p, q) => (p === 0 || q === 0 ? 0 : p !== p || q !== q ? NaN : 1));
      case 'or': return each(num(run(x.a)), num(run(x.b)), (p, q) => (p > 0 || p < 0 || q > 0 || q < 0 ? 1 : p !== p || q !== q ? NaN : 0));
      case 'math': {
        const a = num(run(x.a)), b = num(run(x.b));
        if (x.op === '+') return each(a, b, (p, q) => p + q);
        if (x.op === '-') return each(a, b, (p, q) => p - q);
        if (x.op === '*') return each(a, b, (p, q) => p * q);
        return each(a, b, (p, q) => (q === 0 ? NaN : p / q));
      }
      case 'cmp': return compare(x);
      case 'call': return call(x);
    }
  };
  const num = v => {
    if (v?.k === 'str') throw new QueryError(`"${v.v}" is text, so it needs = in front of it`);
    if (Array.isArray(v?.values)) throw new QueryError(`Compare ${v.name} with text, like ${v.name} = '${v.values[0]}'`);
    return v?.data ?? v;
  };
  const each = (a, b, f) => {
    const an = typeof a === 'number', bn = typeof b === 'number';
    if (an && bn) return f(a, b);
    const out = new Float32Array(n);
    if (an) for (let r = 0; r < n; r++) out[r] = f(a, b[r]);
    else if (bn) for (let r = 0; r < n; r++) out[r] = f(a[r], b);
    else for (let r = 0; r < n; r++) out[r] = f(a[r], b[r]);
    return out;
  };
  const compare = x => {
    let a = run(x.a), b = run(x.b), op = x.op;
    if (a?.k === 'str') { [a, b] = [b, a]; }
    if (b?.k === 'str') {
      if (!Array.isArray(a?.values)) throw new QueryError(`"${b.v}" is text, but it's being compared with a number`);
      if (op !== '=' && op !== '!=') throw new QueryError('Text can only be compared with = or !=');
      const code = a.values.findIndex(v => v.toLowerCase() === b.v.toLowerCase());
      if (code < 0) throw new QueryError(`${a.name} is never "${b.v}". It can be ${a.values.slice(0, 14).join(', ')}`);
      const want = op === '=' ? 1 : 0;
      return each(a.data, 0, p => (p !== p ? NaN : p === code ? want : 1 - want));
    }
    a = num(a); b = num(b);
    const f = { '=': (p, q) => p === q, '!=': (p, q) => p !== q, '<': (p, q) => p < q, '<=': (p, q) => p <= q, '>': (p, q) => p > q, '>=': (p, q) => p >= q }[op];
    // Fields are stored as 32-bit numbers, so round typed-in numbers the same way before comparing.
    if (typeof a === 'number') a = Math.fround(a);
    if (typeof b === 'number') b = Math.fround(b);
    return each(a, b, (p, q) => (p !== p || q !== q ? NaN : f(p, q) ? 1 : 0));
  };
  const shift = (a, k) => {
    const out = new Float32Array(n).fill(NaN);
    for (let r = k; r < n; r++) if (panel.company[r - k] === panel.company[r]) out[r] = a[r - k];
    return out;
  };
  const months = v => { if (!Number.isInteger(v) || v < 1 || v > 120) throw new QueryError('Give the number of months as a whole number from 1 to 120'); return v; };
  const call = x => {
    const raw = x.args.map(run), A = k => { if (raw[k] === undefined) throw new QueryError(`${x.v}() needs another value`, x.at); return num(raw[k]); };
    const full = a => (typeof a === 'number' ? new Float32Array(n).fill(a) : a);
    switch (x.v) {
      case 'abs': return each(A(0), 0, Math.abs);
      case 'log': return each(A(0), 0, p => (p > 0 ? Math.log(p) : NaN));
      case 'min': return each(A(0), A(1), (p, q) => (p !== p || q !== q ? NaN : Math.min(p, q)));
      case 'max': return each(A(0), A(1), (p, q) => (p !== p || q !== q ? NaN : Math.max(p, q)));
      case 'known': return each(raw[0]?.data ?? A(0), 0, p => (p !== p ? 0 : 1));
      case 'or_zero': return each(A(0), 0, p => (p !== p ? 0 : p));
      case 'lag': return shift(full(A(0)), months(A(1)));
      case 'change': { const a = full(A(0)); return each(a, shift(a, months(A(1))), (p, q) => (q === 0 ? NaN : p / q - 1)); }
      case 'rank': return rank(full(A(0)), raw[1], panel);
      case 'name_has': {
        if (raw[0]?.k !== 'str') throw new QueryError("name_has() takes text, like name_has('bank')", x.at);
        const hit = panel.companies.map(c => (c.name.toLowerCase().includes(raw[0].v.toLowerCase()) ? 1 : 0));
        const out = new Float32Array(n);
        for (let r = 0; r < n; r++) out[r] = hit[panel.company[r]];
        return out;
      }
      default: throw new QueryError(`There's no function called ${x.v}()`, x.at);
    }
  };
  const out = num(run(node));
  return typeof out === 'number' ? new Float32Array(n).fill(out) : out;
}

// Where each company stands among all companies that month: 0 is lowest, 1 is highest. Ties share the average.
function rank(a, by, panel) {
  const out = new Float32Array(panel.n).fill(NaN);
  if (by !== undefined && !Array.isArray(by?.values)) throw new QueryError('rank(x, field) can only group by a text field, like sector');
  for (let m = 0; m < panel.months.length; m++) {
    const groups = new Map();
    for (let j = panel.monthStart[m]; j < panel.monthStart[m + 1]; j++) {
      const r = panel.byMonth[j], g = by ? by.data[r] : 0;
      if (a[r] !== a[r] || g !== g || !(panel.fields.tradable.data[r] > 0)) continue;
      if (!groups.has(g)) groups.set(g, []);
      groups.get(g).push(r);
    }
    for (const rows of groups.values()) {
      rows.sort((p, q) => a[p] - a[q]);
      const last = Math.max(1, rows.length - 1);
      for (let i = 0; i < rows.length;) {
        let j = i;
        while (j + 1 < rows.length && a[rows[j + 1]] === a[rows[i]]) j++;
        for (let k = i; k <= j; k++) out[rows[k]] = rows.length === 1 ? 0.5 : (i + j) / 2 / last;
        i = j + 1;
      }
    }
  }
  return out;
}

// ---------- the backtest ----------

const EVERY = { monthly: 1, quarterly: 3, yearly: 12, never: 1e9 };
export const DEFAULTS = { from: '2010', to: '', rebalance: 'monthly', weight: 'equal', cost: 0.002 };

function monthIndex(value, months, end) {
  if (!value) return end ? months.length - 1 : 0;
  const s = String(value), full = /^\d{4}$/.test(s) ? `${s}-${end ? '12' : '01'}` : s.replace(/-(\d)$/, '-0$1').slice(0, 7);
  if (!/^\d{4}-\d\d$/.test(full)) throw new QueryError(`"${s}" isn't a year or a month like 2015-06`);
  if (end) { let k = months.length - 1; while (k > 0 && months[k] > full) k--; return k; }
  const k = months.findIndex(m => m >= full);
  if (k < 0) throw new QueryError(`The data stops at ${months.at(-1)}`);
  return k;
}

export function backtest(query, panel, { skip = new Set() } = {}) {
  const q = typeof query === 'string' ? parse(query) : query;
  const opt = { ...DEFAULTS, ...q.with };
  for (const key of Object.keys(q.with)) if (!['from', 'to', 'rebalance', 'weight', 'cost', 'top', 'by', 'universe'].includes(key)) throw new QueryError(`There's no setting called "${key}"`);
  const every = EVERY[opt.rebalance];
  if (!every) throw new QueryError('rebalance can be monthly, quarterly, yearly or never');
  if (!['equal', 'market_cap'].includes(opt.weight)) throw new QueryError('weight can be equal or market_cap');
  if (opt.top && !opt.by) throw new QueryError('top needs by, like with(top = 50, by = cash / market_cap)');

  const match = evaluate(q.where, panel);
  const allowed = opt.universe ? evaluate(opt.universe, panel) : panel.fields.tradable.data;
  const order = opt.by ? evaluate(opt.by, panel) : null;
  const ret = panel.fields['next_return'].data, mcap = panel.fields.market_cap.data, peer = panel.fields.size_group.data, fresh = panel.fields.fresh.data;
  const first = monthIndex(opt.from, panel.months, false), last = Math.min(monthIndex(opt.to, panel.months, true), panel.months.length - 2);
  if (last <= first) throw new QueryError('That period is too short to test');

  // Buying needs a price from the last week of the month. Keeping something already held doesn't.
  const pick = (m, held) => {
    let rows = [];
    for (let j = panel.monthStart[m]; j < panel.monthStart[m + 1]; j++) {
      const r = panel.byMonth[j];
      if (match[r] === match[r] && match[r] !== 0 && allowed[r] > 0 && (fresh[r] > 0 || held.has(panel.company[r])) && !skip.has(panel.company[r]) && (opt.weight === 'equal' || mcap[r] > 0)) rows.push(r);
    }
    if (opt.top) rows = rows.filter(r => order[r] === order[r]).sort((a, b) => order[b] - order[a] || a - b).slice(0, opt.top);
    return rows;
  };

  let held = new Map(), cash = 1; // company -> { r: row, w: weight }
  const out = { months: [], returns: [], peers: [], counts: [], turnover: [], picks: [], gains: new Map() };
  const bench = benchmarks(panel);
  let unknown = 0, checked = 0;
  for (let m = first; m <= last; m++) {
    let traded = 0;
    if ((m - first) % every === 0) {
      const rows = pick(m, held), next = new Map();
      const total = opt.weight === 'equal' ? rows.length : rows.reduce((s, r) => s + mcap[r], 0);
      for (const r of rows) next.set(panel.company[r], { r, w: opt.weight === 'equal' ? 1 / total : mcap[r] / total });
      for (const [c, h] of next) traded += Math.abs(h.w - (held.get(c)?.w ?? 0));
      for (const [c, h] of held) if (!next.has(c)) traded += h.w;
      held = next; cash = rows.length ? 0 : 1;
      out.picks.push({ m, rows });
      for (let j = panel.monthStart[m]; j < panel.monthStart[m + 1]; j++) { const r = panel.byMonth[j]; if (allowed[r] > 0) { checked++; if (match[r] !== match[r]) unknown++; } }
    }
    let gross = 0, peers = 0;
    for (const [c, h] of held) {
      const x = ret[h.r] === ret[h.r] ? ret[h.r] : 0, g = peer[h.r];
      gross += h.w * x;
      peers += h.w * (g === g ? bench.size[g][m] : bench.market[m]);
      out.gains.set(c, (out.gains.get(c) ?? 0) + h.w * x);
    }
    out.months.push(panel.months[m + 1]);
    out.returns.push(gross - traded * opt.cost);
    out.peers.push(peers);
    out.counts.push(held.size);
    out.turnover.push(traded);
    const after = new Map();
    let left = cash;
    for (const [c, h] of held) {
      const x = ret[h.r] === ret[h.r] ? ret[h.r] : 0, w = h.w * (1 + x);
      if (h.r + 1 < panel.n && panel.company[h.r + 1] === c && w > 0) after.set(c, { r: h.r + 1, w }); else left += w;
    }
    const sum = 1 + gross;
    if (sum > 0) { for (const h of after.values()) h.w /= sum; left /= sum; }
    held = after; cash = left;
  }
  out.market = out.months.map((_, k) => bench.market[first + k]);
  out.unknown = checked ? unknown / checked : 0;
  out.opt = opt; out.first = first; out.every = every;
  out.stats = stats(out);
  return out;
}

// The whole market by size of company, and a plain average within each of ten size groups.
export function benchmarks(panel) {
  if (panel.bench) return panel.bench;
  const M = panel.months.length, ret = panel.fields['next_return'].data, mcap = panel.fields.market_cap.data, peer = panel.fields.size_group.data, ok = panel.fields.tradable.data;
  const market = new Float64Array(M), size = Array.from({ length: 10 }, () => new Float64Array(M));
  for (let m = 0; m < M; m++) {
    let top = 0, all = 0;
    const s = new Float64Array(10), k = new Float64Array(10);
    for (let j = panel.monthStart[m]; j < panel.monthStart[m + 1]; j++) {
      const r = panel.byMonth[j], x = ret[r], g = peer[r];
      if (x !== x) continue;
      if (mcap[r] > 0 && ok[r] > 0) { top += mcap[r] * x; all += mcap[r]; }
      if (g === g) { s[g] += x; k[g]++; }
    }
    market[m] = all ? top / all : 0;
    for (let g = 0; g < 10; g++) size[g][m] = k[g] ? s[g] / k[g] : market[m];
  }
  return (panel.bench = { market, size });
}

// ---------- summing up ----------

export const yearly = (returns, from = 0, to = returns.length) => {
  let g = 1;
  for (let i = from; i < to; i++) g *= 1 + returns[i];
  return g > 0 ? g ** (12 / (to - from)) - 1 : -1;
};

// How far an average is from zero, in standard errors, allowing for months that resemble their neighbours (Newey-West).
export function tStat(x, lags = 3) {
  const n = x.length;
  if (n < 24) return NaN;
  const mean = x.reduce((a, b) => a + b, 0) / n, d = x.map(v => v - mean);
  let s = d.reduce((a, b) => a + b * b, 0) / n;
  for (let l = 1; l <= lags; l++) { let c = 0; for (let i = l; i < n; i++) c += d[i] * d[i - l]; s += 2 * (1 - l / (lags + 1)) * c / n; }
  return s > 0 ? mean / Math.sqrt(s / n) : NaN;
}

export function stats(o) {
  const r = o.returns, n = r.length, mean = r.reduce((a, b) => a + b, 0) / n;
  const vol = Math.sqrt(r.reduce((a, b) => a + (b - mean) ** 2, 0) / Math.max(1, n - 1));
  let g = 1, peak = 1, worst = 0;
  for (const x of r) { g *= 1 + x; peak = Math.max(peak, g); worst = Math.min(worst, g / peak - 1); }
  // Months spent empty say nothing about the stocks, so they're left out of the comparison.
  const active = r.map((_, i) => i).filter(i => o.counts[i] > 0);
  const edge = active.map(i => r[i] - o.peers[i]);
  return {
    growth: g, cagr: yearly(r), market: yearly(o.market), peers: yearly(o.peers), vol: vol * Math.sqrt(12), sharpe: vol ? (mean / vol) * Math.sqrt(12) : NaN,
    drawdown: worst, edge: edge.length ? (edge.reduce((a, b) => a + b, 0) / edge.length) * 12 : NaN, t: tStat(edge),
    names: active.length ? active.reduce((s, i) => s + o.counts[i], 0) / active.length : 0, empty: n - active.length,
    turnover: (o.turnover.slice(1).reduce((a, b) => a + b, 0) / Math.max(1, n - 1)) * 12 / 2, months: n,
  };
}

// The t-stat you'd expect from the luckiest of n ideas that do nothing at all.
export function luckiest(n) {
  if (n < 2) return 0;
  const inv = p => { // normal quantile by bisection
    let lo = -8, hi = 8;
    for (let i = 0; i < 60; i++) { const mid = (lo + hi) / 2; if (0.5 * (1 + erf(mid / Math.SQRT2)) < p) lo = mid; else hi = mid; }
    return lo;
  };
  return (1 - 0.5772) * inv(1 - 1 / n) + 0.5772 * inv(1 - 1 / (n * Math.E));
}
function erf(x) {
  const t = 1 / (1 + 0.3275911 * Math.abs(x));
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-x * x);
  return x < 0 ? -y : y;
}
