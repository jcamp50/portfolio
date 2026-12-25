// Takes triangles out of finished set files where a surface is smooth enough not to need them.
// Run after build.py:  npm i --no-save meshoptimizer && node preview/tools/props/slim.mjs preview/standin/set/desk.js ...
// ERROR is the largest shift of a surface in metres; LEAN is how much a change of shine or shading counts.
import { readFileSync, writeFileSync } from 'node:fs';
import { MeshoptSimplifier as S, MeshoptEncoder as E } from 'meshoptimizer';

const error = Number(process.env.ERROR) || .0005, lean = Number(process.env.LEAN) || .006;
await S.ready; await E.ready;
for (const file of process.argv.slice(2)) {
  const src = readFileSync(file, 'utf8'), id = src.match(/\}\)\.(\w+) = /)[1]; if (src.includes('slim: 1')) { console.log(id, 'is slim already'); continue; }
  const parts = JSON.parse(src.match(/parts: (\[.*?\]), data:/s)[1]), all = new Uint8Array(Buffer.from(src.match(/data: "([^"]*)"/)[1], 'base64')), out = []; let size = 0, was = 0, now = 0;
  for (const h of parts) {
    const n = h.n; let o = h.at; const take = (C, k) => { const a = new C(all.slice(o, o + k * C.BYTES_PER_ELEMENT).buffer); o += k * C.BYTES_PER_ELEMENT; return a; };
    const pos = take(Uint16Array, n * 3), uv = take(Uint16Array, n * 2), nor = take(Int8Array, n * 4), tint = take(Uint8Array, n * 4), ao = take(Uint8Array, n * 4), tri = take(Uint16Array, h.t * 3);
    const P = Float32Array.from(pos, (v, i) => h.lo[i % 3] + v / 65535 * (h.hi[i % 3] - h.lo[i % 3])), A = new Float32Array(n * 6);
    for (let i = 0; i < n; i++) { for (let k = 0; k < 3; k++) A[i * 6 + k] = nor[i * 4 + k] / 127; A[i * 6 + 3] = ao[i * 4 + 2] / 255; for (let k = 0; k < 2; k++) A[i * 6 + 4 + k] = uv[i * 2 + k] / 65535 * (h.u1[k] - h.u0[k]); }
    const [F] = S.simplifyWithAttributes(Uint32Array.from(tri), P, 3, A, 6, [lean, lean, lean, lean * .6, .02, .02], null, 0, error, ['ErrorAbsolute']);
    const order = (() => { const f = F.slice(), [r] = E.reorderMesh(f, true, false), back = new Uint32Array(n); r.forEach((v, i) => { if (v !== 0xffffffff) back[v] = i; }); return f.map(v => back[v]); })();
    const used = new Uint8Array(n); for (const v of order) used[v] = 1; const at = new Uint32Array(n + 1); for (let i = 0; i < n; i++) at[i + 1] = at[i] + used[i]; const keep = (a, k) => a.filter((_, i) => used[i / k | 0]);
    const bytes = Buffer.concat([keep(pos, 3), keep(uv, 2), keep(nor, 4), keep(tint, 4), keep(ao, 4), Uint16Array.from(order, v => at[v])].map(a => Buffer.from(a.buffer, a.byteOffset, a.byteLength))), pad = Buffer.alloc((4 - bytes.length % 4) % 4);
    was += h.t; now += order.length / 3; Object.assign(h, { n: at[n], t: order.length / 3, at: size }); out.push(bytes, pad); size += bytes.length + pad.length;
  }
  writeFileSync(file, `(window.SET = window.SET || {}).${id} = { slim: 1, parts: ${JSON.stringify(parts)}, data: "${Buffer.concat(out).toString('base64')}" };\n`);
  console.log(id, was, '->', now, 'triangles', (size / 768).toFixed(0), 'KB', Object.fromEntries(parts.map(h => [h.node + '/' + h.mat, h.t])));
}
