// Loads the table, one field at a time, so a question only downloads what it uses.

import { Panel } from './engine.js';

const unzip = async url => {
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Couldn't load ${url}`);
  return new Response(res.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
};

// Numbers are stored as four stacks of bytes, which zip far smaller than the numbers themselves.
export function unpack(buffer, kind) {
  const bytes = new Uint8Array(buffer);
  if (kind !== 'num') {
    const out = new Float32Array(bytes.length);
    for (let i = 0; i < bytes.length; i++) out[i] = bytes[i] === 255 ? NaN : bytes[i];
    return out;
  }
  const n = bytes.length / 4, whole = new Uint8Array(bytes.length);
  for (let i = 0; i < n; i++) for (let b = 0; b < 4; b++) whole[i * 4 + b] = bytes[b * n + i];
  return new Float32Array(whole.buffer);
}

export async function open(base = 'data/') {
  const [manifest, companies] = await Promise.all([
    fetch(`${base}manifest.json`).then(r => r.json()),
    unzip(`${base}companies.bin`).then(b => JSON.parse(new TextDecoder().decode(b))),
  ]);
  const starts = Int32Array.from([0, ...companies.length]);
  for (let i = 1; i < starts.length; i++) starts[i] += starts[i - 1];
  const panel = new Panel({
    months: manifest.months, starts, firstMonth: Int16Array.from(companies.first),
    companies: companies.name.map((name, i) => ({ name, ticker: companies.ticker[i], gone: companies.gone[i] })),
  });
  const waiting = {};
  const load = names => Promise.all([...names].map(name => {
    const f = manifest.fields[name];
    if (!f || panel.fields[name]) return null;
    return (waiting[name] ??= unzip(`${base}${f.file}`)
      .then(b => { panel.fields[name] = { name, data: unpack(b, f.kind), values: f.values, yes: f.kind === 'bool' }; })
      .finally(() => { delete waiting[name]; }));
  }));
  await load(['next_return', 'market_cap', 'size_group', 'tradable', 'fresh']);
  return { manifest, panel, load };
}
