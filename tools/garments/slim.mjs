// Takes triangles out of finished garment files where the cloth is smooth, keeping folds, edges, seams and shading.
// Run once after export.py:  npm i --no-save meshoptimizer && node tools/garments/slim.mjs public/wear/tee.js ...
// A top with a tee_up.js next to it (raise.py) keeps enough points for the folds it gets with the arms up, and that file is thinned along with it.
// SHARE is the smallest share of triangles to keep, ERROR the largest shift of the surface in metres.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as S, MeshoptEncoder as E } from 'meshoptimizer';

const share = Number(process.env.SHARE) || .3, error = Number(process.env.ERROR) || .0008, band = Number(process.env.BAND ?? .06), crisp = Number(process.env.CRISP) || .6;
await S.ready; await E.ready;
for (const file of process.argv.slice(2)) {
  const src = readFileSync(file, 'utf8'), id = src.match(/\}\)\.(\w+) = /)[1], head = JSON.parse(src.match(/\.\.\.(\{.*?\}), data:/s)[1]);
  if (head.slim) { console.log(id, 'is slim already'); continue; }
  const b = new Uint8Array(Buffer.from(src.match(/data: "([^"]*)"/)[1], 'base64')), n = head.n; let o = 0;
  const take = (C, k) => { const a = new C(b.slice(o, o + k * C.BYTES_PER_ELEMENT).buffer); o += k * C.BYTES_PER_ELEMENT; return a; };
  const pos = take(Uint16Array, n * 3), uv = take(Uint16Array, n * 2), nao = take(Int8Array, n * 4), skin = head.rigid ? null : [take(Uint8Array, n * 4), take(Uint8Array, n * 4)], tri = take(Uint16Array, head.t * 3);
  const P = Float32Array.from(pos, (v, i) => head.lo[i % 3] + v / 65535 * (head.hi[i % 3] - head.lo[i % 3])), A = Float32Array.from(nao, v => v / 127);
  // open edges and the bottom band stay exactly as cut: a hem is thin, folds back on itself and slides over the legs, so a missing point there shows as a hole
  const spot = new Map(), same = Uint32Array.from({ length: n }, (_, i) => { const k = pos.subarray(i * 3, i * 3 + 3).join(); if (!spot.has(k)) spot.set(k, i); return spot.get(k); }), edges = new Map();
  for (let i = 0; i < tri.length; i++) { const a = same[tri[i]], c = same[tri[i % 3 === 2 ? i - 2 : i + 1]], k = a < c ? a * 65536 + c : c * 65536 + a; edges.set(k, (edges.get(k) || 0) + 1); }
  const lock = new Uint8Array(n), rim = new Set(); for (const [k, c] of edges) if (c === 1) { rim.add(Math.floor(k / 65536)); rim.add(k % 65536); }
  if (!head.rigid) for (let i = 0; i < n; i++) lock[i] = +(rim.has(same[i]) || P[i * 3 + 1] < head.lo[1] + band);
  const upFile = file.replace(/\.js$/, '_up.js'), raised = existsSync(upFile) && readFileSync(upFile, 'utf8'), far = raised && raised.match(/ far: ([\d.]+)/)?.[1], REACH = +far || .26 /* as in raise.py */, up = raised && Buffer.from(raised.match(/data: "([^"]*)"/)[1], 'base64'), shapes = up ? up.length / n / 12 : 0, every = 4 + shapes * 7;
  if (shapes % 1) throw Error(id + ': run raise.py out first, on the garment as export.py left it');
  const all = new Float32Array(n * every); for (let i = 0; i < n; i++) { for (let k = 0; k < 4; k++) all[i * every + k] = A[i * 4 + k]; for (let s = 0; s < shapes; s++) for (let k = 0; k < 7; k++) all[i * every + 4 + s * 7 + k] = k < 4 ? up.readInt16LE(s * n * 12 + i * 8 + k * 2) / 32767 * (k < 3 ? REACH : 1) : up.readInt8(s * n * 12 + n * 8 + i * 4 + k - 4) / 127; }
  let [F, moved] = S.simplifyWithAttributes(Uint32Array.from(tri), P, 3, all, every, [...[crisp, crisp, crisp, .3].map(w => w * .02), ...Array(shapes).fill([.5, .5, .5, ...[.3, crisp / 2, crisp / 2, crisp / 2].map(w => w * .02)]).flat()], lock, Math.floor(head.t * share) * 3, error, ['ErrorAbsolute']);
  const order = (() => { const f = F.slice(), [r] = E.reorderMesh(f, true, false), back = new Uint32Array(n); r.forEach((v, i) => { if (v !== 0xffffffff) back[v] = i; }); return f.map(v => back[v]); })(); // triangles in an order the graphics card can reuse, vertices where they were
  const used = new Uint8Array(n); for (const v of order) used[v] = 1; const at = new Uint32Array(n + 1); for (let i = 0; i < n; i++) at[i + 1] = at[i] + used[i];
  const keep = (a, k) => a.filter((_, i) => used[i / k | 0]), out = [keep(pos, 3), keep(uv, 2), keep(nao, 4), ...(skin ? skin.map(a => keep(a, 4)) : []), Uint16Array.from(order, v => at[v])];
  const was = [n, head.t]; Object.assign(head, { n: at[n], t: order.length / 3, slim: 1 }); if (head.tongue) { head.tongue[0] = at[head.tongue[0]]; head.tongue[1] = at[head.tongue[1]]; } head.flips?.forEach(f => { f[0] = at[f[0]]; f[1] = at[f[1]]; });
  const blob = Buffer.concat(out.map(a => Buffer.from(a.buffer, a.byteOffset, a.byteLength)));
  writeFileSync(file, `(window.WEAR = window.WEAR || {}).${id} = { ...${JSON.stringify(head)}, data: "${blob.toString('base64')}" };\n`);
  if (up) { const thin = Buffer.concat([...Array(shapes).keys()].flatMap(s => [[0, 8], [8, 4]].map(([from, k]) => Buffer.from(keep(new Uint8Array(up.subarray(s * n * 12 + from * n, s * n * 12 + (from + k) * n)), k))))); writeFileSync(upFile, `(window.WEAR = window.WEAR || {}).${id}_up = { n: ${head.n}, ${far ? `far: ${far}, ` : ''}data: "${thin.toString('base64')}" };\n`); }
  console.log(id, lock.reduce((a, b) => a + b), 'locked,', was.join(' / '), '->', head.n, '/', head.t, `${(src.length / 1024).toFixed(0)} -> ${(blob.length * 4 / 3072).toFixed(0)} KB, moved ${(moved * 1000).toFixed(2)} mm`);
}
