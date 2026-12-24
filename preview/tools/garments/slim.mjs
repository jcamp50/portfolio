// Takes triangles out of finished garment files where the cloth is smooth, keeping folds, edges, seams and shading.
// Run once after export.py:  npm i --no-save meshoptimizer && node preview/tools/garments/slim.mjs preview/standin/wear/tee.js ...
// SHARE is the smallest share of triangles to keep, ERROR the largest shift of the surface in metres.
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as S, MeshoptEncoder as E } from 'meshoptimizer';

const share = Number(process.env.SHARE) || .3, error = Number(process.env.ERROR) || .0008, crisp = Number(process.env.CRISP) || .6;
await S.ready; await E.ready;
for (const file of process.argv.slice(2)) {
  const src = readFileSync(file, 'utf8'), id = src.match(/\}\)\.(\w+) = /)[1], head = JSON.parse(src.match(/\.\.\.(\{.*?\}), data:/s)[1]);
  if (head.slim) { console.log(id, 'is slim already'); continue; }
  const b = new Uint8Array(Buffer.from(src.match(/data: "([^"]*)"/)[1], 'base64')), n = head.n; let o = 0;
  const take = (C, k) => { const a = new C(b.slice(o, o + k * C.BYTES_PER_ELEMENT).buffer); o += k * C.BYTES_PER_ELEMENT; return a; };
  const pos = take(Uint16Array, n * 3), uv = take(Uint16Array, n * 2), nao = take(Int8Array, n * 4), skin = head.rigid ? null : [take(Uint8Array, n * 4), take(Uint8Array, n * 4)], tri = take(Uint16Array, head.t * 3);
  const P = Float32Array.from(pos, (v, i) => head.lo[i % 3] + v / 65535 * (head.hi[i % 3] - head.lo[i % 3])), A = Float32Array.from(nao, v => v / 127);
  let [F, moved] = S.simplifyWithAttributes(Uint32Array.from(tri), P, 3, A, 4, [crisp, crisp, crisp, .3].map(w => w * .02), null, Math.floor(head.t * share) * 3, error, ['ErrorAbsolute']);
  const order = (() => { const f = F.slice(), [r] = E.reorderMesh(f, true, false), back = new Uint32Array(n); r.forEach((v, i) => { if (v !== 0xffffffff) back[v] = i; }); return f.map(v => back[v]); })(); // triangles in an order the graphics card can reuse, vertices where they were
  const used = new Uint8Array(n); for (const v of order) used[v] = 1; const at = new Uint32Array(n + 1); for (let i = 0; i < n; i++) at[i + 1] = at[i] + used[i];
  const keep = (a, k) => a.filter((_, i) => used[i / k | 0]), out = [keep(pos, 3), keep(uv, 2), keep(nao, 4), ...(skin ? skin.map(a => keep(a, 4)) : []), Uint16Array.from(order, v => at[v])];
  const was = [n, head.t]; Object.assign(head, { n: at[n], t: order.length / 3, slim: 1 }); if (head.tongue) { head.tongue[0] = at[head.tongue[0]]; head.tongue[1] = at[head.tongue[1]]; }
  const blob = Buffer.concat(out.map(a => Buffer.from(a.buffer, a.byteOffset, a.byteLength)));
  writeFileSync(file, `(window.WEAR = window.WEAR || {}).${id} = { ...${JSON.stringify(head)}, data: "${blob.toString('base64')}" };\n`);
  console.log(id, was.join(' / '), '->', head.n, '/', head.t, `${(src.length / 1024).toFixed(0)} -> ${(blob.length * 4 / 3072).toFixed(0)} KB, moved ${(moved * 1000).toFixed(2)} mm`);
}
