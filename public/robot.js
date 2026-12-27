/* The stand-in: a procedural humanoid with skinned clothes. Units are metres, it faces +z, its left side is +x. */
{
const T = THREE, V = (x = 0, y = 0, z = 0) => new T.Vector3(x, y, z);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t;
const smooth = (a, b, v) => { v = clamp((v - a) / (b - a)); return v * v * (3 - 2 * v); };

/* ---------- noise, used for cloth folds ---------- */
const hash = (x, y, z) => { const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453; return s - Math.floor(s); };
function noise(x, y, z) {
  const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z), f = v => v * v * (3 - 2 * v), u = f(x - X), v = f(y - Y), w = f(z - Z);
  const l = (a, b, t) => a + (b - a) * t, h = (i, j, k) => hash(X + i, Y + j, Z + k);
  return l(l(l(h(0, 0, 0), h(1, 0, 0), u), l(h(0, 1, 0), h(1, 1, 0), u), v), l(l(h(0, 0, 1), h(1, 0, 1), u), l(h(0, 1, 1), h(1, 1, 1), u), v), w);
}
const ridge = (x, y, z) => { const n = 1 - Math.abs(noise(x, y, z) * 2 - 1); return n * n; };

/* ---------- lofted surfaces ---------- */
const KEYS = ['y', 'rx', 'rz', 'x', 'z', 'p'];
function ringAt(rings, t) {
  const n = rings.length - 1, f = t * n, i = Math.min(n - 1, Math.floor(f)), u = f - i, g = k => rings[clamp(k, 0, n)], o = {};
  for (const k of KEYS) {
    const d = k === 'p' ? 2 : 0, a = g(i - 1)[k] ?? d, b = g(i)[k] ?? d, c = g(i + 1)[k] ?? d, e = g(i + 2)[k] ?? d;
    o[k] = b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - e + u * (3 * (b - c) + e - a)));
  }
  return o;
}
// Shapes are worked out finely, so the shading is right, and then built from every second row and column: a quarter of the triangles for the same look. 'full' keeps them all.
function loft({ rings, rows = 48, seg = 56, disp, weights, axis, full }) {
  const P = [], U = [], I = [], SI = [], SW = [], ys = rings.map(r => r.y), y0 = Math.min(...ys), y1 = Math.max(...ys);
  for (let i = 0; i <= rows; i++) {
    const r = ringAt(rings, i / rows);
    for (let j = 0; j <= seg; j++) {
      const a = j / seg * Math.PI * 2 - Math.PI, s = Math.sin(a), c = Math.cos(a), e = 2 / r.p;
      const sx = Math.sign(s) * Math.abs(s) ** e, cz = Math.sign(c) * Math.abs(c) ** e, d = disp ? disp(a, r.y, i / rows) : 0;
      const x = r.x + (r.rx + d) * sx, z = r.z + (r.rz + d) * cz;
      const q = .25 * Math.sign(sx || 1) * Math.abs(sx); P.push(x, r.y, z); U.push(c >= 0 ? .5 + q : j < seg / 2 ? -q : 1 - q, (r.y - y0) / (y1 - y0));
      if (weights) { const w = weights(x, r.y, z).filter(q => q[1] > .001).sort((p, q) => q[1] - p[1]).slice(0, 4), sum = w.reduce((p, q) => p + q[1], 0); for (let k = 0; k < 4; k++) { SI.push(w[k] ? w[k][0] : 0); SW.push(w[k] ? w[k][1] / sum : 0); } }
      if (i < rows && j < seg) { const q = i * (seg + 1) + j; I.push(q, q + 1, q + seg + 2, q, q + seg + 2, q + seg + 1); }
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(U, 2)); g.setIndex(I);
  if (weights) { g.setAttribute('skinIndex', new T.Uint16BufferAttribute(SI, 4)); g.setAttribute('skinWeight', new T.Float32BufferAttribute(SW, 4)); }
  if (axis === 'z') g.rotateX(Math.PI / 2);
  if (axis === 'x') g.rotateZ(-Math.PI / 2);
  g.computeVertexNormals();
  const N = g.attributes.normal;
  for (let i = 0; i <= rows; i++) { const a = i * (seg + 1), b = a + seg, v = V(N.getX(a) + N.getX(b), N.getY(a) + N.getY(b), N.getZ(a) + N.getZ(b)).normalize(); N.setXYZ(a, v.x, v.y, v.z); N.setXYZ(b, v.x, v.y, v.z); }
  return full || weights || rows % 2 || seg % 2 ? g : halved(g, rows, seg);
}
function halved(g, rows, seg) {
  const I = [], m = seg / 2 + 1, o = new T.BufferGeometry();
  for (const k in g.attributes) { const s = g.attributes[k], a = new Float32Array(m * (rows / 2 + 1) * s.itemSize); let n = 0; for (let i = 0; i <= rows; i += 2) for (let j = 0; j <= seg; j += 2) for (let d = 0; d < s.itemSize; d++) a[n++] = s.array[(i * (seg + 1) + j) * s.itemSize + d]; o.setAttribute(k, new T.BufferAttribute(a, s.itemSize)); }
  for (let i = 0; i < rows / 2; i++) for (let j = 0; j < seg / 2; j++) { const q = i * m + j; I.push(q, q + 1, q + m + 1, q, q + m + 1, q + m); }
  o.setIndex(I); return o;
}
const R = (y, rx, rz = rx, x = 0, z = 0, p = 2) => ({ y, rx, rz, x, z, p });

/* ---------- textures and materials ---------- */
function canvas(w, h, draw) { const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h); return c; }
function tex(c, srgb = true, rep) { const t = new T.CanvasTexture(c); if (srgb) t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; if (rep) { t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(...rep); } return t; }
const speck = (g, w, h, n, a) => { for (let i = 0; i < n; i++) { g.fillStyle = `rgba(${Math.random() > .5 ? '255,255,255' : '0,0,0'},${Math.random() * a})`; g.fillRect(Math.random() * w, Math.random() * h, 1 + Math.random() * 2, 1 + Math.random() * 2); } };
const WEAVE = {
  knit: canvas(128, 128, (g, w, h) => { g.fillStyle = '#777'; g.fillRect(0, 0, w, h); for (let x = 0; x < w; x += 8) for (let y = 0; y < h; y += 8) { g.strokeStyle = '#ddd'; g.lineWidth = 2.4; g.beginPath(); g.moveTo(x, y); g.lineTo(x + 4, y + 6); g.lineTo(x + 8, y); g.stroke(); } }),
  twill: canvas(128, 128, (g, w, h) => { g.fillStyle = '#666'; g.fillRect(0, 0, w, h); g.strokeStyle = '#d8d8d8'; g.lineWidth = 3; for (let i = -w; i < w * 2; i += 8) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + h, h); g.stroke(); } speck(g, w, h, 900, .3); }),
  mesh: canvas(128, 128, (g, w, h) => { g.fillStyle = '#ccc'; g.fillRect(0, 0, w, h); g.fillStyle = '#333'; for (let x = 0; x < w; x += 16) for (let y = 0; y < h; y += 16) { g.beginPath(); g.arc(x + 4 + (y / 16 % 2) * 8, y + 8, 3, 0, 7); g.fill(); } })
};
const cloth = (color, { map, weave = 'knit', rep = [26, 26], rough = .92, sheen = .35, bump = 1.2 } = {}) => new T.MeshPhysicalMaterial({
  color: map ? '#fff' : color, map: map || null, roughness: rough, metalness: 0, sheen, sheenRoughness: .6, sheenColor: new T.Color('#ffffff'), side: T.DoubleSide, bumpMap: tex(WEAVE[weave], false, rep), bumpScale: bump });
const after = []; // run at the end of every pose
const MAT = {
  shell: new T.MeshPhysicalMaterial({ color: '#d5d4cf', roughness: .42, clearcoat: .35, clearcoatRoughness: .35 }),
  dark: new T.MeshStandardMaterial({ color: '#17181a', roughness: .55, metalness: .35 }),
  rubber: new T.MeshStandardMaterial({ color: '#101112', roughness: .88 }),
  metal: new T.MeshStandardMaterial({ color: '#b9bbbd', roughness: .28, metalness: 1 }),
  gloss: new T.MeshPhysicalMaterial({ color: '#0a0b0c', roughness: .12, clearcoat: 1, clearcoatRoughness: .08 }),
  gold: new T.MeshStandardMaterial({ color: '#d8b25c', roughness: .22, metalness: 1 }),
  red: new T.MeshStandardMaterial({ color: '#d5221a', roughness: .75 })
};
const mesh = (g, m, x = 0, y = 0, z = 0) => { const o = new T.Mesh(g, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; return o; };
const round = r => Math.min(40, Math.max(12, 2 * Math.ceil(Math.PI / Math.sqrt(.0004 / r) / 2))); // enough sides to stay within .2 mm of a true circle
const cyl = (r, h, m, axis, r2 = r) => { const g = new T.CylinderGeometry(r2, r, h, round(Math.max(r, r2)), 1); if (axis === 'x') g.rotateZ(Math.PI / 2); if (axis === 'z') g.rotateX(Math.PI / 2); return mesh(g, m); };
const at = (o, x, y, z) => { o.position.set(x, y, z); return o; };
const box = (w, h, d, r, m) => { const p = 5, g = loft({ rings: [R(-h / 2, .001, .001, 0, 0, p), R(-h / 2, w / 2 - r, d / 2 - r, 0, 0, p), R(-h / 2 + r, w / 2, d / 2, 0, 0, p), R(h / 2 - r, w / 2, d / 2, 0, 0, p), R(h / 2, w / 2 - r, d / 2 - r, 0, 0, p), R(h / 2, .001, .001, 0, 0, p)], rows: 20, seg: 40, full: true }); return mesh(g, m); };

/* ---------- skeleton ---------- */
const L = { ua: .285, fa: .255, th: .42, sh: .42 };
const root = new T.Group(), B = {}, list = [];
const bone = (n, parent, x, y, z) => { const b = new T.Bone(); b.position.set(x, y, z); (parent ? B[parent] : root).add(b); B[n] = b; b.i = list.push(b) - 1; b.name = n; };
bone('hips', null, 0, .95, 0); bone('waist', 'hips', 0, .09, 0); bone('chest', 'waist', 0, .16, 0); bone('neck', 'chest', 0, .3, -.005); bone('head', 'neck', 0, .075, .01);
for (const [s, k] of [['L', 1], ['R', -1]]) {
  bone('ua' + s, 'chest', .19 * k, .21, 0); bone('fa' + s, 'ua' + s, 0, -L.ua, 0); bone('ha' + s, 'fa' + s, 0, -L.fa, 0);
  bone('th' + s, 'hips', .098 * k, -.03, 0); bone('sh' + s, 'th' + s, 0, -L.th, 0); bone('ft' + s, 'sh' + s, 0, -L.sh, 0);
}
root.updateMatrixWorld(true);
let skel; const BENDS = 5; // made once the fingers exist
const skinned = (g, m) => { const s = new T.SkinnedMesh(g, m); s.bindMode = 'detached'; s.bind(skel, new T.Matrix4()); s.frustumCulled = false; s.castShadow = s.receiveShadow = true; return s; };

/* ---------- the machine itself ---------- */
// The shell is moulded in halves: panel gaps, countersunk screws, handling marks. u is .5 at the front, 0 and 1 at the back.
function moulded(lines, screws, squash) {
  const W = 1024, sheet = (bg, draw) => canvas(W, W, g => { g.fillStyle = bg; g.fillRect(0, 0, W, W); draw(g); }), path = (g, c, w) => { g.strokeStyle = c; g.lineWidth = w; g.lineJoin = 'round'; for (const l of lines) { g.beginPath(); l.forEach(([u, v], i) => g[i ? 'lineTo' : 'moveTo'](u * W, (1 - v) * W)); g.stroke(); } };
  const spot = (g, f) => { for (const [u, v] of screws) { g.save(); g.translate(u * W, (1 - v) * W); g.scale(squash, 1); f(g); g.restore(); } }, disc = (g, r, c) => { g.fillStyle = c; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); }, rnd = Math.random;
  const col = sheet('#fff', g => { path(g, 'rgba(90,86,78,.16)', 13); path(g, 'rgba(38,36,33,.85)', 4); spot(g, g => { disc(g, 12, 'rgba(60,57,52,.35)'); disc(g, 9, '#4b4a48'); g.fillStyle = '#161616'; g.fillRect(-6, -1.5, 12, 3); g.fillRect(-1.5, -6, 3, 12); }); for (let i = 0; i < 46; i++) { const x = rnd() * W, y = rnd() * W; g.strokeStyle = `rgba(80,76,70,${.05 + rnd() * .12})`; g.lineWidth = .6 + rnd(); g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd() - .5) * 46, y + (rnd() - .5) * 46); g.stroke(); } });
  const hgt = sheet('#aaa', g => { path(g, '#777', 9); path(g, '#111', 4); spot(g, g => { disc(g, 12, '#666'); disc(g, 9, '#8c8c8c'); }); });
  const rgh = sheet('#8a8a8a', g => { for (let i = 0; i < 170; i++) { const x = rnd() * W, y = rnd() * W, r = 24 + rnd() * 80, c = rnd() > .5 ? 235 : 60, q = g.createRadialGradient(x, y, 0, x, y, r); q.addColorStop(0, `rgba(${c},${c},${c},.16)`); q.addColorStop(1, `rgba(${c},${c},${c},0)`); g.fillStyle = q; g.fillRect(x - r, y - r, r * 2, r * 2); } for (let i = 0; i < 260; i++) { const x = rnd() * W, y = rnd() * W; g.strokeStyle = `rgba(255,255,255,${rnd() * .3})`; g.lineWidth = 1; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd() - .5) * 60, y + (rnd() - .5) * 60); g.stroke(); } });
  return new T.MeshPhysicalMaterial({ color: '#d9d8d3', map: tex(col), bumpMap: tex(hgt, false), bumpScale: 2.2, roughnessMap: tex(rgh, false), roughness: .74, clearcoat: .3, clearcoatRoughness: .3 });
}
const side = (u, v) => [[u, v], [1 - u, v]].map(([a, b]) => [a, b]);
MAT.head = moulded([[[.19, 0], [.19, .3], [.165, .36], [.165, .62], [.19, .68], [.19, .84], [0, .84]], [[.81, 0], [.81, .3], [.835, .36], [.835, .62], [.81, .68], [.81, .84], [1, .84]], [[.19, .84], [.3, .93], [.5, .955], [.7, .93], [.81, .84]]], [...side(.215, .2), ...side(.215, .74), ...side(.12, .74), ...side(.12, .14)], .46);
MAT.limb = moulded([[[.24, 0], [.24, 1]], [[.76, 0], [.76, 1]], [[0, .84], [.24, .84]], [[.76, .84], [1, .84]], [[0, .16], [1, .16]]], [...side(.28, .3), ...side(.28, .74), ...side(.16, .3), ...side(.16, .74)], .7);

const bare = { legs: [], arms: [], torso: [], upper: [], core: [], feet: [], ankles: [] }, HIP = .7, shell = []; // what clothes cover, drawn only while it shows
/* Many small parts of one material become a single mesh, so the graphics card is asked once instead of a hundred times. */
function fuse(list, place, bones) { // place(mesh) gives its matrix; bones(mesh), if given, the joint it rides on
  const by = new Map(), n3 = new T.Matrix3(), v = V(); for (const o of list) by.has(o.material) ? by.get(o.material).push(o) : by.set(o.material, [o]);
  return [...by].map(([m, parts]) => {
    let nv = 0, ni = 0; for (const { geometry: g } of parts) { nv += g.attributes.position.count; ni += g.index ? g.index.count : g.attributes.position.count; }
    const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), U = new Float32Array(nv * 2), I = nv > 65535 ? new Uint32Array(ni) : new Uint16Array(ni), S = bones && new Uint16Array(nv * 4), K = bones && new Float32Array(nv * 4); let a = 0, b = 0;
    for (const o of parts) { const { position: p, normal: q, uv } = o.geometry.attributes, ix = o.geometry.index, M = place(o), c = ix ? ix.count : p.count; n3.getNormalMatrix(M);
      for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).applyMatrix4(M).toArray(P, (a + i) * 3); v.fromBufferAttribute(q, i).applyMatrix3(n3).normalize().toArray(N, (a + i) * 3); if (uv) { U[(a + i) * 2] = uv.getX(i); U[(a + i) * 2 + 1] = uv.getY(i); } if (bones) { S[(a + i) * 4] = bones(o); K[(a + i) * 4] = 1; } }
      for (let i = 0; i < c; i++) I[b + i] = a + (ix ? ix.getX(i) : i); a += p.count; b += c; }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setAttribute('uv', new T.BufferAttribute(U, 2)); if (bones) { g.setAttribute('skinIndex', new T.BufferAttribute(S, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(K, 4)); } g.setIndex(new T.BufferAttribute(I, 1));
    const o = bones ? skinned(g, m) : mesh(g, m); if (!bones) { o.castShadow = parts[0].castShadow; o.receiveShadow = parts[0].receiveShadow; } return o; });
}
// The same for the parts of one prop that never move on their own. Anything in keep, and everything under it, is left alone.
function still(g, keep = []) {
  const list = [], stay = new Set(keep); g.updateMatrixWorld(true); const inv = g.matrixWorld.clone().invert(); (function look(o) { for (const c of o.children) { if (stay.has(c) || !c.visible) continue; if (c.isMesh && !c.isSkinnedMesh && !c.isInstancedMesh && c.geometry.attributes.normal && !c.geometry.attributes.ao && !c.material.transparent && c.castShadow && c.receiveShadow) list.push(c); look(c); } })(g);
  const all = new Set(list), free = list.filter(c => !c.children.some(k => !all.has(k))); if (free.length < 2) return g;
  const made = fuse(free, o => new T.Matrix4().multiplyMatrices(inv, o.matrixWorld)); for (const o of free) o.removeFromParent(); g.add(...made); return g;
}
{
  const put = (b, o, set) => { B[b].add(o); set && bare[set].push(o); return o; };
  // collar seat: what shows down the neck of a shirt
  put('chest', mesh(loft({ rings: [R(.14, .1, .07), R(.2, .1, .068), R(.24, .062, .056), R(.27, .042, .042)], rows: 24 }), MAT.dark));
  // neck
  put('neck', at(cyl(.036, .12, MAT.rubber), 0, .015, 0)); for (let i = 0; i < 4; i++) put('neck', at(mesh(new T.TorusGeometry(.038, .0055, 8, 28).rotateX(Math.PI / 2), MAT.dark), 0, -.02 + i * .021, 0));
  for (const k of [1, -1]) { const p = put('neck', at(cyl(.0065, .12, MAT.metal), .036 * k, .02, -.022)); p.rotation.z = -.12 * k; }
  // head: sculpted shell, black face plate, hinge discs
  put('head', mesh(loft({ rings: [R(-.012, .02, .03, 0, .01), R(-.002, .05, .062, 0, .012, 2.3), R(.05, .074, .088, 0, .004, 2.5), R(.12, .083, .1, 0, -.004, 2.5), R(.18, .08, .098, 0, -.008, 2.4), R(.22, .056, .072, 0, -.01, 2.2), R(.236, .004, .004, 0, -.01)], rows: 60 }), MAT.head));
  put('head', mesh(loft({ rings: [R(.012, .03, .04, 0, .05), R(.03, .058, .05, 0, .046, 2.6), R(.11, .071, .055, 0, .046, 2.8), R(.175, .066, .052, 0, .042, 2.6), R(.2, .03, .04, 0, .04)], rows: 40 }), MAT.gloss));
  for (const k of [1, -1]) { put('head', at(cyl(.03, .014, MAT.dark, 'x'), .084 * k, .1, -.012)); put('head', at(cyl(.02, .02, MAT.metal, 'x'), .085 * k, .1, -.012)); put('head', at(cyl(.011, .023, MAT.dark, 'x'), .085 * k, .1, -.012)); }
  // limbs
  for (const [s, k] of [['L', 1], ['R', -1]]) {
    put('ua' + s, mesh(new T.SphereGeometry(.026, 24, 16), MAT.dark), 'arms');
    put('ua' + s, mesh(loft({ rings: [R(-.262, .02, .02, 0, -.006), R(-.245, .027, .025, 0, -.008), R(-.2, .024, .021, 0, -.009), R(-.14, .019, .018, 0, -.006), R(-.04, .02), R(-.02, .012)] }), MAT.limb), 'arms');
    put('fa' + s, cyl(.043, .062, MAT.dark, 'x'), 'arms'); put('fa' + s, cyl(.03, .072, MAT.metal, 'x'), 'arms'); put('fa' + s, cyl(.017, .077, MAT.dark, 'x'), 'arms');
    put('fa' + s, mesh(loft({ rings: [R(-.215, .02), R(-.21, .031, .028, 0, 0, 2.6), R(-.15, .037, .035, 0, .002, 2.6), R(-.07, .046, .044, 0, .004, 2.6), R(-.035, .042, .04, 0, .002, 2.6), R(-.028, .02)] }), MAT.limb), 'arms');
    put('fa' + s, at(box(.05, .1, .006, .002, MAT.dark), 0, -.12, .044), 'arms').rotation.x = -.09;
    put('fa' + s, at(cyl(.0245, .05, MAT.rubber), 0, -.232, 0)); put('fa' + s, at(cyl(.03, .012, MAT.metal), 0, -.218, 0));
    // hand: palm plus five jointed fingers
    const h = B['ha' + s]; h.fingers = [];
    h.add(mesh(loft({ rings: [R(-.092, .02, .008, 0, 0, 3), R(-.086, .039, .015, 0, 0, 3.4), R(-.04, .038, .018, 0, 0, 3.2), R(-.005, .027, .019, 0, 0, 2.6), R(.004, .012, .01)], rows: 24, seg: 36 }), MAT.dark));
    h.add(at(box(.058, .056, .008, .003, MAT.shell), 0, -.05, -.017));
    const finger = (x, y, z, len, r, rz, ry) => { let p = new T.Group(); p.position.set(x, y, z); p.rotation.set(0, ry, rz); h.add(p); const j = []; for (let i = 0; i < 3; i++) { const l = len * [.44, .31, .25][i], g = new T.Bone(); g.i = list.push(g) - 1; g.name = 'fg' + g.i; if (i) g.position.y = -len * [.44, .31][i - 1]; p.add(g); g.add(cyl(r * .8, r * 2.05, MAT.metal, 'x')); const c = mesh(new T.CapsuleGeometry(r * (1 - i * .07), l * .72, 4, 12), i === 2 ? MAT.rubber : MAT.dark, 0, -l * .54, 0); g.add(c); p = g; j.push(g); } h.fingers.push(j); };
    [-.03, -.01, .01, .03].forEach((x, i) => finger(x, -.09, 0, [.072, .084, .08, .064][k > 0 ? 3 - i : i] , .0085, x * 1.6, 0));
    finger(.036 * k, -.035, .006, .066, .0095, .75 * k, .9 * k);
    // legs, seen under shorts
    put('th' + s, mesh(new T.SphereGeometry(.07, 28, 20), MAT.dark), 'legs');
    put('th' + s, mesh(loft({ rings: [R(-.375, .035), R(-.36, .056, .06), R(-.2, .07, .076, 0, 0, 2.5), R(-.06, .074, .08, 0, 0, 2.5), R(-.03, .04)] }), MAT.limb), 'legs');
    put('sh' + s, cyl(.056, .084, MAT.dark, 'x'), 'legs'); put('sh' + s, cyl(.038, .096, MAT.metal, 'x'), 'legs'); put('sh' + s, cyl(.02, .101, MAT.dark, 'x'), 'legs');
    put('sh' + s, mesh(loft({ rings: [R(-.35, .02), R(-.345, .035, .036, 0, -.004), R(-.24, .044, .05, 0, -.008, 2.5), R(-.12, .053, .062, 0, -.008, 2.5), R(-.05, .048, .052, 0, 0, 2.5), R(-.04, .02)] }), MAT.limb), 'legs');
    put('sh' + s, at(cyl(.019, .12, MAT.metal), 0, -.37, 0), 'legs');
    for (const q of [1, -1]) put('sh' + s, at(cyl(.0075, .16, MAT.dark), .026 * q, -.33, -.03), 'legs');
  }
  // chest: two moulded halves over a dark frame, with a vent and a charging port
  put('chest', mesh(loft({ rings: [R(-.075, .07, .055, 0, .002), R(-.07, .104, .078, 0, .002, 2.5), R(-.02, .124, .092, 0, .004, 2.6), R(.07, .146, .102, 0, .006, 2.7), R(.14, .155, .098, 0, .004, 2.7), R(.195, .144, .084, 0, 0, 2.6), R(.227, .09, .066), R(.236, .05, .05)], rows: 60, seg: 72 }), MAT.limb), 'torso');
  for (let i = 0; i < 4; i++) put('chest', at(box(.052 - i * .007, .0045, .01, .0015, MAT.dark), 0, .034 - i * .011, .099 - i * .0012), 'torso');
  put('chest', at(cyl(.0125, .008, MAT.metal, 'z'), .062, .125, .0985), 'torso'); put('chest', at(cyl(.0095, .01, MAT.gloss, 'z'), .062, .125, .0985), 'torso');
  // waist: a ribbed sleeve between chest and hips, so it can bend and twist
  put('waist', mesh(loft({ rings: [R(-.07, .07, .055), R(-.04, .088, .064), R(.03, .084, .062), R(.1, .088, .066), R(.13, .07, .055)], rows: 24 }), MAT.rubber), 'core');
  for (let i = 0; i < 6; i++) put('waist', at(mesh(new T.TorusGeometry(1, .075, 10, 56).rotateX(Math.PI / 2).scale(.087, .1, .065), MAT.dark), 0, -.018 + i * .0185, 0), 'core');
  // hips: a dark block the thighs turn in, under a moulded belt
  put('hips', mesh(loft({ rings: [R(-.105, .03, .035, 0, 0, 2.4), R(-.095, .046, .055, 0, 0, 2.4), R(-.05, .082, .08, 0, 0, 2.5), R(.01, .112, .084, 0, 0, 2.6), R(.03, .1, .07, 0, 0, 2.6)], rows: 48, seg: 72 }), MAT.dark), 'core');
  put('hips', mesh(loft({ rings: [R(-.022, .1, .075, 0, 0, 2.6), R(-.018, .12, .091, 0, 0, 2.6), R(.012, .127, .094, 0, 0, 2.6), R(.045, .122, .087, 0, 0, 2.6), R(.062, .105, .074, 0, 0, 2.5), R(.066, .07, .055)], rows: 40, seg: 72 }), MAT.limb), 'core');
  for (const [s, k] of [['L', 1], ['R', -1]]) {
    put('chest', at(cyl(.034, .07, MAT.dark, 'x'), .15 * k, .205, 0), 'torso');
    put('ua' + s, mesh(new T.SphereGeometry(.047, 32, 24), MAT.shell), 'upper'); put('ua' + s, at(cyl(.022, .008, MAT.metal, 'x'), .046 * k, 0, 0), 'upper');
    put('ua' + s, mesh(loft({ rings: [R(-.238, .02), R(-.234, .031, .03, 0, 0, 2.5), R(-.15, .037, .037, 0, .002, 2.5), R(-.06, .038, .039, 0, 0, 2.5), R(-.03, .028)] }), MAT.limb), 'upper');
    // foot: ankle joint, moulded top, hinged toe, rubber sole flat on the floor
    const along = (rings, m, o = {}) => { const g = mesh(loft({ rings, rows: 36, seg: 48, full: true, ...o }), m); g.geometry.rotateX(Math.PI / 2); return g; }; // rings run heel to toe; their last offset is down
    const foot = [cyl(.03, .07, MAT.dark, 'x'), cyl(.02, .082, MAT.metal, 'x'),
      along([R(-.066, .004, .004, 0, .045), R(-.06, .026, .02, 0, .043, 2.6), R(-.03, .035, .036, 0, .031, 2.6), R(.02, .037, .04, 0, .028, 2.6), R(.07, .041, .028, 0, .038, 2.6), R(.106, .043, .019, 0, .046, 2.8), R(.11, .035, .012, 0, .048)], MAT.shell),
      along([R(.112, .034, .01, 0, .05), R(.116, .043, .017, 0, .048, 2.8), R(.145, .041, .014, 0, .051, 2.6), R(.168, .028, .009, 0, .055, 2.4), R(.176, .004, .003, 0, .057)], MAT.shell),
      along([R(-.074, .004, .006, 0, .071, 4), R(-.068, .03, .008, 0, .071, 4), R(-.02, .038, .009, 0, .071, 4), R(.1, .047, .009, 0, .071, 4), R(.15, .043, .009, 0, .071, 4), R(.176, .026, .008, 0, .071, 4), R(.182, .004, .005, 0, .071, 4)], MAT.rubber)];
    for (const o of foot) { o.rotation.y = .09 * k; put('ft' + s, o, 'feet'); }
    // a slimmer foot for inside shoes, seen over the edge of clogs and loafers
    for (const o of [cyl(.0275, .052, MAT.dark, 'x'), cyl(.018, .059, MAT.metal, 'x'), along([R(-.06, .004, .004, 0, .034), R(-.055, .018, .019, 0, .033, 2.4), R(-.032, .0255, .034, 0, .022, 2.4), R(.01, .028, .037, 0, .02, 2.5), R(.045, .029, .03, 0, .028, 2.5), R(.08, .028, .018, 0, .04, 2.5), R(.086, .004, .004, 0, .042)], MAT.shell)]) { o.rotation.y = .09 * k; put('ft' + s, o, 'ankles'); }
  }
  // fuse the lot, each part riding on its own joint
  for (const s of 'LR') for (let i = 1; i <= BENDS; i++) bone('bend' + s + i, 'chest', ...B['ua' + s].position); // between chest and arm, see shrug()
  root.updateMatrixWorld(true); skel = new T.Skeleton(list); window.WEAR.legs.arms.value.set(B.uaL.i, B.haL.i, B.uaR.i, B.haR.i); window.WEAR.bend({ L: [B.uaL.i, B.faL.i, B.bendL1.i], R: [B.uaR.i, B.faR.i, B.bendR1.i] }); const parts = { base: [], legs: [], arms: [], torso: [], upper: [], core: [], feet: [], ankles: [] }, kind = new Map(Object.keys(bare).flatMap(k => bare[k].map(o => [o, k]))), joint = o => { while (!o.isBone) o = o.parent; return o; };
  root.traverse(o => { if (o.isMesh) parts[kind.get(o) || 'base'].push(o); });
  for (const k in parts) { const made = fuse(parts[k], o => o.matrixWorld, o => joint(o).i); for (const o of made) o.renderOrder = -1; if (bare[k]) bare[k] = made; shell.push(...made); } for (const k in parts) for (const o of parts[k]) o.removeFromParent();
  // the hip end of each leg comes first in the drawing order, so shorts can leave it out: in a deep squat it would push through them
  for (const o of bare.legs) { const g = o.geometry, y = g.attributes.position, from = [...(g.index?.array ?? Array(y.count).keys())], hip = [], rest = []; for (let i = 0; i < from.length; i += 3) (Math.min(y.getY(from[i]), y.getY(from[i + 1]), y.getY(from[i + 2])) > HIP ? hip : rest).push(from[i], from[i + 1], from[i + 2]); g.setIndex([...hip, ...rest]); o.userData.hip = hip.length; }
}

/* ---------- the face: one sheet of paper, red gaffer tape ---------- */
const PW = .172, PH = .216, face = new T.Group(); B.head.add(face);
const spot = s => Float32Array.from(new Int16Array(Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer), v => v / 1e5); // paper.js: worked out so the photo curls without stretching
B.head.scale.setScalar(1.1);
const paperGeo = new T.PlaneGeometry(PW, PH, 22, 26), base = paperGeo.attributes.position.array.slice(), freeSheet = spot(PAPER.photo), hatSheet = spot(PAPER.hat);
const crease = canvas(256, 320, (g, w, h) => { g.fillStyle = '#888'; g.fillRect(0, 0, w, h); for (let i = 0; i < 26; i++) { let x = Math.random() * w, y = Math.random() * h; g.strokeStyle = Math.random() > .5 ? '#a4a4a4' : '#707070'; g.lineWidth = 1 + Math.random() * 2; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (Math.random() - .5) * 120, y + (Math.random() - .5) * 120); g.stroke(); } g.strokeStyle = '#4c4c4c'; g.lineWidth = 3; g.beginPath(); g.moveTo(0, h / 2); g.lineTo(w, h / 2 + 2); g.stroke(); speck(g, w, h, 4000, .12); });
const faceCanvas = canvas(700, 880, (g, w, h) => { g.fillStyle = '#f4f3ef'; g.fillRect(0, 0, w, h); }), faceTex = tex(faceCanvas);
const paperMat = new T.MeshStandardMaterial({ map: faceTex, roughness: .82, bumpMap: tex(crease, false), bumpScale: 1.2, envMapIntensity: .8, emissive: '#fff', emissiveMap: faceTex, emissiveIntensity: .13 }), backMat = new T.MeshStandardMaterial({ color: '#e9e7e1', roughness: .9, side: T.BackSide });
const paper = mesh(paperGeo, paperMat), paperB = mesh(paperGeo, backMat); paperB.castShadow = false; face.add(paper, paperB);
const img = new Image(); img.onload = () => { const g = faceCanvas.getContext('2d'); g.drawImage(img, 34, 34, 632, 790); g.fillStyle = 'rgba(0,0,0,.05)'; g.fillRect(0, 438, 700, 2); g.fillStyle = 'rgba(255,255,255,.16)'; g.fillRect(0, 440, 700, 3); faceTex.needsUpdate = true; }; img.src = window.FACE;
let tuck = 0;
const tapeMat = new T.MeshStandardMaterial({ color: '#cf1d16', roughness: .5, bumpMap: tex(WEAVE.mesh, false, [8, 3]), bumpScale: .5 });
const tapes = PAPER.tapes.map(s => { const g = new T.PlaneGeometry(1, 1, 24, 4); g.setAttribute('position', new T.BufferAttribute(spot(s), 3)); g.computeVertexNormals(); const m = mesh(g, tapeMat); m.material.side = T.DoubleSide; face.add(m); return m; });
const topTape = tapes.slice(0, 2);
let lift = 0, liftV = 0;
// only the loose bottom edge, below the tape, lifts when I move
function flutter(push, dt) { liftV += (-lift * 160 - liftV * 9 + push) * dt; lift = clamp(lift + liftV * dt, -.004, .05); const p = paperGeo.attributes.position, s = tuck ? hatSheet : freeSheet; for (let i = 0; i < p.count; i++) { const k = i * 3, low = clamp((-base[k + 1] - .045) / .063), out = low * low * Math.max(lift, 0) / Math.hypot(s[k], s[k + 2]); p.setXYZ(i, s[k] * (1 + out), s[k + 1], s[k + 2] * (1 + out)); } p.needsUpdate = true; paperGeo.computeVertexNormals(); }
flutter(0, .001);

/* ---------- wardrobe ---------- */

const rib = (n, amp) => a => Math.sin(a * n) * amp;
const foam = c => new T.MeshStandardMaterial({ color: c, roughness: .8 });
const { garment, fabric } = window.WEAR;
/* ---------- wired earphones: two buds on the head and a cable that follows the body ---------- */
const white = new T.MeshPhysicalMaterial({ color: '#f4f4f2', roughness: .32, clearcoat: .5, clearcoatRoughness: .2 });
function cord(n = 40, r = .0019, k = 6) { // a thin tube whose points can be moved every frame
  const g = new T.BufferGeometry(), P = new Float32Array(n * k * 3), N = new Float32Array(n * k * 3), I = [];
  for (let i = 0; i < n - 1; i++) for (let j = 0; j < k; j++) { const a = i * k + j, b = i * k + (j + 1) % k; I.push(a, b, a + k, b, b + k, a + k); }
  g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('normal', new T.BufferAttribute(N, 3)); g.setIndex(I);
  const m = mesh(g, white), t = V(), u = V(), w = V(), up = V(.31, .2, .93).normalize(); m.frustumCulled = false; m.receiveShadow = false;
  m.run = pts => { const c = new T.CatmullRomCurve3(pts, false, 'centripetal'); for (let i = 0; i < n; i++) { const q = i / (n - 1), p = c.getPoint(q); c.getTangent(q, t); u.crossVectors(t, up).normalize(); w.crossVectors(t, u); for (let j = 0; j < k; j++) { const a = j / k * Math.PI * 2, x = Math.cos(a), y = Math.sin(a), o = (i * k + j) * 3; for (let d = 0; d < 3; d++) { const e = u.getComponent(d) * x + w.getComponent(d) * y; N[o + d] = e; P[o + d] = p.getComponent(d) + e * r; } } } g.attributes.position.needsUpdate = g.attributes.normal.needsUpdate = true; };
  return m;
}
function pods() {
  const g = new T.Group(), ends = [], grille = MAT.dark;
  for (const k of [1, -1]) {
    const b = new T.Group(), body = new T.LatheGeometry([[0, -.0105], [.004, -.0102], [.0072, -.0082], [.0088, -.004], [.0088, 0], [.0072, .0045], [.0044, .0082], [.0018, .0098], [0, .01]].map(p => new T.Vector2(...p)), 28).rotateZ(Math.PI / 2 * k).scale(1, 1.05, 1);
    b.add(mesh(body, white), at(cyl(.0034, .03, white, 'y', .0044), .001 * k, -.0175, .0025), at(cyl(.0037, .0016, new T.MeshStandardMaterial({ color: '#c9c9c7', roughness: .5 })), .001 * k, -.0315, .0025));
    const s = mesh(new T.SphereGeometry(.0046, 16, 10).scale(.35, .5, 1), grille, .0072 * k, .002, .0048); b.add(s);
    b.position.set(.1 * k, .099, -.002); b.rotation.set(-.2, .3 * k, 0); b.scale.setScalar(1.3); g.add(b); const e = new T.Object3D(); e.position.set(.001 * k, -.0335, .0025); b.add(e); ends.push(e);
  }
  const lines = [cord(44), cord(44), cord(60, .0022)], split = at(cyl(.0042, .02, white), 0, 0, 0), remote = mesh(new T.CapsuleGeometry(.0042, .022, 4, 12), white), extra = [split, remote]; let spots = null, hung = 0;
  g.worn = g.children.map(b => ({ p: b.position.clone(), q: b.quaternion.clone() }));
  // 0 is in the ears, 1 is dangling from the stand by the cable
  g.hang = u => { hung = u; g.children.forEach((b, i) => { const k = i ? -1 : 1, w = g.worn[i]; b.position.lerpVectors(w.p, V(.03 * k, .06, .03), u); b.quaternion.slerpQuaternions(w.q, new T.Quaternion().setFromEuler(new T.Euler(.1, .5 * k, Math.PI * k)), u); }); };
  // Each point of the cable rides on the triangle of cloth under it, so it moves with the folds.
  g.fit = () => {
    spots = null; const top = front(), p = top?.geometry.attributes.position; if (!p || p.count < 9) return; const pants = worn.pants && cache['pants' + worn.pants][0].geometry.userData.ready ? cache['pants' + worn.pants][0] : skinOver();
    const under = (m, x, y) => { const p = m.geometry.attributes.position.array, ix = m.geometry.index.array; let best = null, z = 0; for (let i = 0; i < ix.length; i += 3) { const a = ix[i] * 3, b = ix[i + 1] * 3, c = ix[i + 2] * 3, ax = p[a] - x, bx = p[b] - x, cx = p[c] - x; if (ax > 0 && bx > 0 && cx > 0 || ax < 0 && bx < 0 && cx < 0) continue; const ay = p[a + 1] - y, by = p[b + 1] - y, cy = p[c + 1] - y, u = bx * cy - cx * by, v = cx * ay - ax * cy, w = ax * by - bx * ay, s = u + v + w; if (!s || u * s < 0 || v * s < 0 || w * s < 0) continue; const h = (u * p[a + 2] + v * p[b + 2] + w * p[c + 2]) / s; if (h > z) { z = h; best = { m, i: [ix[i], ix[i + 1], ix[i + 2]], w: [u / s, v / s, w / s], z, y, lap: m === top }; } } return best; };
    const lay = path => { const s = path.map(([x, y, on = top]) => under(on, x, y) || under(skinOver(), x, y)).filter(Boolean), h = s.map(q => q.z); for (let n = 0; n < 6; n++) for (let j = 1; j < h.length - 1; j++) h[j] = Math.max(h[j], (h[j - 1] + h[j + 1]) / 2); s.forEach((q, j) => { q.up = h[j] - q.z + .004; }); return s; };
    const line = [[0, 1.225], [.003, 1.18], [.002, 1.13], [-.004, 1.08], [-.014, 1.03], [-.03, .98], [-.052, .93], [-.076, .89], [-.092, .86], [-.1, .83], [-.102, .7]], xAt = y => { const i = Math.max(1, line.findIndex(q => q[1] <= y)), [a, b] = [line[i - 1], line[i]]; return mix(b[0], a[0], (y - b[1]) / (a[1] - b[1])); };
    let hem = .85; for (let k = 0; k < 3; k++) { const x = xAt(hem); hem = 9; for (let i = 0; i < p.count; i++) if (p.getZ(i) > 0 && Math.abs(p.getX(i) - x) < .02) hem = Math.min(hem, p.getY(i)); hem = clamp(hem, .72, 1.1); }
    const run = [...line.filter(q => q[1] > hem + .025), [xAt(hem), hem + .006]]; if (hem > .885) { const x = xAt(hem), y = Math.min(.925, hem - .02); for (const t of [.12, .4, .7, 1]) run.push([mix(x, -.156, t), mix(hem, y, t) - .014 * Math.sin(t * Math.PI), pants]); } // a short top ends above the pocket the phone is in
    spots = { pocket: hem > .885, L: lay([[.064, 1.405], [.052, 1.36], [.034, 1.31], [.014, 1.26], run[0]]), R: lay([[-.064, 1.405], [-.05, 1.36], [-.032, 1.31], [-.013, 1.26], run[0]]), D: lay(run) }; };
  const out = V(), tmp = V(), world = s => { out.set(0, 0, 1).transformDirection(B.chest.matrixWorld); return s.map(q => { const v = V(); for (let k = 0; k < 3; k++) v.addScaledVector(q.m.getVertexPosition(q.i[k], tmp), q.w[k]); return (q.lap ? window.WEAR.lap(v, q.y) : v).addScaledVector(out, q.up); }); };
  const shown = o => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
  const update = () => {
    const on = !!g.parent && shown(g); for (const m of [...lines, ...extra]) { if (!m.parent) Rb.scene?.add(m); m.visible = on; } if (!on) return;
    const e = ends.map(o => o.getWorldPosition(V())); let l, r, d;
    if (g.parent === B.head) { if (!spots) g.fit(); if (!spots) { for (const m of [...lines, ...extra]) m.visible = false; return; }
      const free = (a, b) => { const p = a.clone().lerp(b, .55); p.y -= .012; return p.addScaledVector(out, .016); }, a = world(spots.L), b = world(spots.R);
      d = world(spots.D); const y = d[0], z = d[d.length - 1]; a[a.length - 1] = b[b.length - 1] = y; l = [e[0], free(e[0], a[0]), ...a]; r = [e[1], free(e[1], b[0]), ...b];
      if (spots.pocket) { const side = V(1, 0, 0).transformDirection(B.hips.matrixWorld), into = (x, y, q) => d.push(z.clone().addScaledVector(side, x).addScaledVector(out, q).add(V(0, y, 0))); into(-.002, -.003, -.003); into(.006, -.008, -.016); into(.018, -.014, -.034); } // slips in behind the cloth
      else d.push(z.clone().add(V(0, -.009, 0)).addScaledVector(out, -.003), z.clone().add(V(-.001, -.005, 0)).addScaledVector(out, -.012), z.clone().add(V(-.002, .02, 0)).addScaledVector(out, -.018)); } // over the edge and out of sight
    else { // hanging on its stand, or carried in both hands
      const q = (a, b) => g.localToWorld(V(...a).lerp(V(...b), 1 - hung)), side = (k, end) => [end, q([.03 * k, .19, .03], [.085 * k, -.02, .01]), q([.018 * k, .254, .004], [.045 * k, -.11, .012]), q([.01 * k, .19, -.022], [.012 * k, -.17, .006]), q([0, .02, -.024], [0, -.2, 0])];
      l = side(1, e[0]); r = side(-1, e[1]); d = [q([0, .02, -.024], [0, -.2, 0]), q([.012, -.14, -.022], [.006, -.3, .004]), q([-.012, -.3, -.018], [-.01, -.42, 0]), q([.004, -.42, -.012], [.006, -.55, -.006])]; }
    [l, r, d].forEach((p, i) => lines[i].run(p)); split.position.copy(d[0]); split.quaternion.setFromUnitVectors(V(0, 1, 0), d[0].clone().sub(d[1]).normalize());
    const c = new T.CatmullRomCurve3(r, false, 'centripetal'); remote.position.copy(c.getPoint(.36)); remote.quaternion.setFromUnitVectors(V(0, 1, 0), c.getTangent(.36).negate());
  };
  after.push(update);
  // for the product shot: the buds with the cable looped under them
  g.card = () => { const c = new T.Group(), m = cord(80), n = cord(80), q = (k, a) => a.map(([x, y, z]) => V(x * k, y, z)); const side = k => [V(.1013 * k, .056, .0), ...q(k, [[.1, .0, .004], [.07, -.06, .008], [.02, -.1, .004], [-.05, -.075, 0], [-.045, -.02, 0], [.02, -.01, .003], [.045, -.06, .006], [0, -.13, 0], [0, -.17, 0]])]; m.run(side(1)); n.run(side(-1)); c.add(m, n); return c; };
  return g;
}

const gear = window.Gear({ V, mix, clamp, smooth, noise, mesh, cloth, canvas, B, after, front: () => front(), outer: () => coat() || front(), collar: () => ITEMS.tops.find(i => i.id === worn.tops)?.collar, skin: (x, y, z) => skin(x, y, z), onArm: b => window.WEAR.onArm(b) });
// A new piece also needs its name in lib/stats-api.mjs, so that /stats can count it.
const ITEMS = {
  tops: [
    { id: 'tee', name: 'Crew neck T', short: true, wear: 'tee', make: w => fabric({ color: '#fdfcf9', kind: 'knit', repeat: .018, seams: w + '_n.webp', rough: .92, sheen: .25, wear: w, top: true }) },
    { id: 'teeblack', name: 'Crew neck T', short: true, wear: 'tee', make: w => fabric({ color: '#17171a', kind: 'knit', repeat: .018, seams: w + '_n.webp', rough: .9, sheen: .5, tint: '#8a8a92', wear: w, top: true }) },
    { id: 'hoodie', name: 'Zip hoodie', collar: true, wear: 'hoodie', make: w => fabric({ map: w + '.webp', seams: w + '_n.webp', kind: 'fleece', repeat: .03, depth: .35, rough: .95, sheen: .35, tint: '#77777d', hold: '#1a1a1c', wear: w, top: true }) },
    { id: 'crop', name: 'Cropped hoodie', crop: true, collar: true, wear: 'crop', make: w => fabric({ map: w + '.webp', hold: '#a03a36', seams: w + '_n.webp', kind: 'fleece', repeat: .03, depth: .35, rough: .95, sheen: .35, tint: '#e0a090', wear: w, top: true }) },
    { id: 'moto', name: 'Leather jacket', crop: true, collar: true, wear: 'moto', make: w => fabric({ map: w + '.webp', hold: '#3a2a1e', seams: w + '_n.webp', kind: 'leather', repeat: .05, depth: .5, rough: .37, sheen: 0, spec: .9, wear: w, top: true }) },
    { id: 'shirt', name: 'Oxford shirt', short: true, sleeves: true, open: true, collar: true, wear: 'shirt', tuck: 'shirttuck', make: w => fabric({ map: w + '.webp', hold: '#f8f8f7', seams: w + '_n.webp', kind: 'oxford', repeat: .02, depth: .55, thread: .22, mix: 'slub', mixed: .3, rough: .88, sheen: .15, wear: w, top: true }) },
    { id: 'bayern', name: 'Football jersey', short: true, wear: 'bayern', make: w => fabric({ map: w + '.webp', hold: '#c40e20', seams: w + '_n.webp', kind: 'pique', repeat: .026, depth: .5, thread: .42, print: .85, rough: .52, sheen: .3, tint: '#ff9a9a', spec: .55, wear: w, top: true }) },
    { id: 'tank', name: 'Basketball jersey', short: true, open: true, wear: 'tank', make: w => fabric({ map: w + '.webp', hold: '#0c7644', seams: w + '_n.webp', kind: 'slots', repeat: .044, depth: .7, thread: .75, print: .95, rough: .58, sheen: .25, tint: '#9adfb8', spec: .5, wear: w, top: true }) },
    { id: 'run', name: 'Training T', short: true, wear: 'run', make: w => fabric({ map: w + '.webp', hold: '#9e9fa3', seams: w + '_n.webp', kind: 'knit', repeat: .016, depth: .3, thread: .2, mix: 'heather', mixed: .55, mixRep: .1, rough: .72, sheen: .3, spec: .4, wear: w, top: true }) }
  ],
  pants: [
    { id: 'fairfax', name: 'Baggy jeans', wear: 'fairfax', make: w => fabric({ map: w + '.webp', hold: '#8fadc6', seams: w + '_n.webp', kind: 'twill', repeat: .014, depth: .45, rough: .88, sheen: .12, wear: w }) },
    { id: 'graph', name: 'Selvedge jeans', wear: 'graph', make: w => fabric({ map: w + '.webp', hold: '#1d2438', seams: w + '_n.webp', kind: 'twill', repeat: .014, depth: .6, rough: .85, sheen: .04, spec: .25, wear: w }) },
    { id: 'sweats', name: 'Wide sweats', wear: 'sweats', make: w => fabric({ map: w + '.webp', hold: '#b5b7bd', seams: w + '_n.webp', kind: 'fleece', repeat: .02, depth: .22, thread: .1, mix: 'marl', mixed: .42, mixRep: .13, rough: 1, sheen: .6, tint: '#e6e6ec', spec: .15, wear: w }) },
    { id: 'cargo', name: 'Cargo pants', wear: 'cargo', make: w => fabric({ map: w + '.webp', hold: '#48372c', seams: w + '_n.webp', kind: 'ripstop', repeat: .024, depth: .7, thread: .4, mix: 'slub', mixed: .7, rough: .9, sheen: .12, wear: w }) },
    { id: 'track', name: 'Track pants', wear: 'track', make: w => fabric({ map: w + '.webp', hold: '#19191c', seams: w + '_n.webp', kind: 'oxford', repeat: .009, depth: .15, thread: .12, rough: .54, sheen: .25, tint: '#8a8a94', spec: .45, wear: w }) },
    { id: 'camo', name: 'Camo shorts', short: true, wear: 'camo', make: w => fabric({ map: w + '.webp', hold: '#b09a84', seams: w + '_n.webp', kind: 'twill', repeat: .014, depth: .4, thread: .25, mix: 'slub', mixed: .35, rough: .92, sheen: .1, wear: w }) },
    { id: 'shorts', name: 'Training shorts', short: true, wear: 'shorts', make: w => fabric({ color: '#1a1a1d', seams: w + '_n.webp', kind: 'oxford', repeat: .008, depth: .2, thread: .15, rough: .62, sheen: .25, tint: '#70707a', spec: .55, wear: w }) }
  ],
  shoes: [
    { id: 'tokuten', name: 'Low sneakers', make: () => window.WEAR.shoe('tokuten', { hold: '#b9432f' }) },
    { id: 'gel', name: 'Mesh runners', make: () => window.WEAR.shoe('gel', { depth: .05, hold: '#d8d5cc' }) },
    { id: 'gat', name: 'Army trainers', make: () => window.WEAR.shoe('gat', { depth: .08, hold: '#e6e4df' }) },
    { id: 'nb', name: 'Suede runners', make: () => window.WEAR.shoe('nb', { depth: .12, hold: '#9c9b98' }) },
    { id: 'clog', name: 'Suede clogs', make: () => window.WEAR.shoe('clog', { depth: .2, sheen: .3, tint: '#8a8794', hold: '#57555c' }) },
    { id: 'penny', name: 'Penny loafers', make: () => window.WEAR.shoe('penny', { depth: 0, spec: 1, hold: '#431313' }) }
  ],
  extras: [
    { id: 'pods', name: 'Wired earpods', bone: 'head', ear: true, make: pods },
    { id: 'cans', name: 'Over-ears', bone: 'head', ear: true, make: () => Rb.cans() }, // the pair that waits on the speaker; app.js puts them on and takes them off
    { id: 'santa', name: 'Santa hat', head: true, bone: 'head', make: () => gear.santa() },
    { id: 'puffer', name: 'Puffer jacket', wear: 'puffer', make: w => fabric({ map: w + '.webp', hold: '#1b1b1e', seams: w + '_n.webp', kind: 'oxford', repeat: .008, depth: .16, thread: .1, rough: .6, sheen: .3, tint: '#8a8a94', spec: .42, inside: .55, wear: w, top: true }) }, // hangs open over any top
    { id: 'chain', name: 'Rope chain', bone: 'chest', make: () => gear.chain() },
    { id: 'backpack', name: 'Backpack', bone: 'chest', make: () => gear.backpack() },
    { id: 'shades', name: 'Square shades', bone: 'head', make: () => gear.shades() },
    { id: 'watch', name: 'Digital watch', bone: 'haL', make: () => gear.watch() }
  ]
};
const CH = V(0, 1.2, 0); // chest bone in the bind pose
// What cables, chains and straps lie on: the top I'm wearing, or with none, a smooth skin over the shell that is never drawn.
let body; const front = () => worn.tops ? cache['tops' + worn.tops][0] : skinOver(), skinOver = () => { if (body) return body;
  const g = loft({ rings: [R(.8, .12, .1), R(.9, .135, .108), R(.99, .135, .108), R(1.05, .11, .092), R(1.12, .108, .082), R(1.18, .124, .096, 0, .004, 2.6), R(1.27, .143, .102, 0, .006, 2.7), R(1.34, .147, .098, 0, .004, 2.7), R(1.39, .13, .084, 0, 0, 2.5), R(1.425, .085, .066), R(1.47, .044, .044)], rows: 90, seg: 96, full: true }), n = g.attributes.position.count, I = new Uint16Array(n * 4), W = new Float32Array(n * 4);
  for (let i = 0; i < n; i++) { const y = g.attributes.position.getY(i); I[i * 4] = (y > 1.13 ? B.chest : y > 1.01 ? B.waist : B.hips).i; W[i * 4] = 1; } g.setAttribute('skinIndex', new T.BufferAttribute(I, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(W, 4)); return body = skinned(g, MAT.dark); };
function skin(x, y, side) { // depth of the current top at a point, front or back
  const p = front().geometry.attributes.position; let best = 9, z = side * .1;
  for (let i = 0; i < p.count; i++) { const Z = p.getZ(i); if (Z * side < 0) continue; const d = (p.getX(i) - x) ** 2 + (p.getY(i) - y) ** 2; if (d < best) { best = d; z = Z; } } return z; }
function drape() { for (const id of worn.extras) cache['extras' + id]?.forEach(o => o.fit?.()); }
// clothes were draped with the arms a little out, so they bind to that pose
const draped = n => new T.Matrix4().fromArray(window.WEAR.pose[n]), drapeSkel = new T.Skeleton(list, list.map((b, i) => { if (window.WEAR.pose[b.name]) return draped(b.name); const s = /^bend(.)/.exec(b.name)?.[1]; if (!s) return skel.boneInverses[i]; const p = V().setFromMatrixPosition(draped((b.name.endsWith(BENDS) ? 'fa' : 'ua') + s).invert()); return new T.Matrix4().makeTranslation(-p.x, -p.y, -p.z); }));
/* A sleeve that hangs from two bones is pinched shut when the arm goes up. So the cloth round each shoulder rides on a few joints in between, each a step further round than the last,
   and the sleeve itself follows where the arm points but not how it turns about itself: cloth slides round an arm, it does not wring. OUT, UP: how high the arms were for the other drapes, ROUND: how far to the front, see raise.py. */
const OUT = 1.45, UP = 2.6, ROUND = 1.4, raised = window.WEAR.legs.raised.value, hung = Object.fromEntries(['L', 'R'].map(s => { const m = draped('ua' + s).extractRotation(draped('ua' + s)), q = new T.Quaternion().setFromRotationMatrix(m); return [s, { dir: V(0, -1, 0).applyQuaternion(q.clone().invert()), low: V(0, -1, 0).transformDirection(draped('fa' + s).invert()), k: s === 'L' ? 1 : -1 }]; }));
const first = new T.Quaternion(), rest = new T.Quaternion(), none = new T.Quaternion(), to = V(), half = V(), was = V();
function shrug() {
  for (const s of 'LR') {
    const h = hung[s], q = B['ua' + s].quaternion, low = B['fa' + s], on = i => B['bend' + s + i].quaternion; to.set(0, -1, 0).applyQuaternion(q); const a = to.angleTo(h.dir);
    // which way round it went: 0 by the side, 1 by the front. Straight up can be reached from anywhere and counts as by the side.
    // Halfway between two drapes the folds of both cancel out and gape, so it moves quickly from one to the next.
    const f = smooth(.2, .8, clamp(Math.atan2(to.z - h.dir.z * to.dot(h.dir), (to.x - h.dir.x * to.dot(h.dir)) * h.k) / ROUND) * smooth(Math.PI, 2.3, a)), t = clamp(a / OUT), u = smooth(OUT + .1, 2.35, a);
    raised[s === 'L' ? 0 : 1].set(t * (1 - f) * (1 - u), t * f * (1 - u), (1 - f) * u, f * u);
    half.set(Math.cos(f * ROUND) * h.k, 0, Math.sin(f * ROUND)).multiplyScalar(smooth(1.2, 2.8, a)).add(h.dir).add(to).normalize();
    first.setFromUnitVectors(h.dir, half); rest.setFromUnitVectors(half, to);
    on(1).copy(none).slerp(first, .5); on(2).copy(first); on(3).copy(none).slerp(rest, .5).multiply(first); on(4).copy(rest).multiply(first);
    was.copy(h.low).applyQuaternion(on(4)); to.set(0, -1, 0).applyQuaternion(low.quaternion).applyQuaternion(q); on(5).setFromUnitVectors(was, to).multiply(on(4)); // below the elbow
    B['bend' + s + 5].position.copy(low.position).applyQuaternion(q).add(B['ua' + s].position);
  }
}
const cache = {}, worn = { tops: null, pants: null, shoes: null, extras: new Set() };
function build(cat, id) { const it = ITEMS[cat].find(i => i.id === id), w = it.wear, key = cat + id; if (cache[key]) return cache[key]; const made = it.make(w); let o;
  if (cat === 'shoes') { const [a, b] = made; for (const s of [a, b]) s.scale.setScalar(1.04); B.ftL.add(a); B.ftR.add(b); a.rotation.y = .09; b.rotation.y = -.09; o = [a, b]; }
  else if (cat === 'extras' && !w) { B[it.bone].add(made); o = [made]; }
  else { const get = cat !== 'pants' && id !== 'tank' ? window.WEAR.raise : garment; // a tank has no sleeves to drape again
    o = [skinned(get(w), made)]; if (cat !== 'pants') o[0].customDepthMaterial = window.WEAR.shadow; o[0].bind(drapeSkel, new T.Matrix4()); o[0].renderOrder = -2; if (it.tuck) o[0].userData.tuck = get(it.tuck); Rb.scene.add(o[0]); }
  return cache[key] = o; }
// The open jacket goes on as soon as its shape is here. What it covers of the top is left out, or folds would come through it when I move.
const coat = () => worn.extras.has('puffer') && garment('puffer').userData.ready ? cache.extraspuffer[0] : null;
function inner(g) {
  if (g.userData.inner) return g.userData.inner; const u = g.userData.inner = new T.BufferGeometry(), p = g.attributes.position, I = g.attributes.skinIndex, W = g.attributes.skinWeight, hide = new Uint8Array(p.count), ix = g.index.array, keep = [], P = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) { const x = Math.abs(p.getX(i)), y = p.getY(i), z = p.getZ(i); let arm = 0; for (let k = 0; k < 4; k++) arm += window.WEAR.onArm(I.getComponent(i, k)) * W.getComponent(i, k); hide[i] = +(arm > .3 || y > 1.14 && (x > .165 || z < (y > 1.36 ? -.035 : 0)));
    const k = 1 - .13 * smooth(.8, .92, y) * Math.max(smooth(.08, .13, x), smooth(.03, -.03, z)) * smooth(1.44, 1.36, y); P[i * 3] = p.getX(i) * k; P[i * 3 + 1] = y; P[i * 3 + 2] = z * k; } // the rest is pressed flat under it, except where the front is open
  for (let i = 0; i < ix.length; i += 3) if (!(hide[ix[i]] && hide[ix[i + 1]] && hide[ix[i + 2]])) keep.push(ix[i], ix[i + 1], ix[i + 2]);
  u.attributes = Object.create(g.attributes); u.attributes.position = new T.BufferAttribute(P, 3); u.boundingSphere = g.boundingSphere; u.userData = g.userData; u.setIndex(keep); let off = false; for (const [a, b] of [[g, u], [u, g]]) a.addEventListener('dispose', () => { if (!off) { off = true; b.dispose(); off = false; } }); return u; } // they share their data, so they leave graphics memory together
function layer() {
  const it = c => ITEMS[c].find(i => i.id === worn[c]), top = it('tops'), pants = it('pants'), over = coat(), show = (k, v) => bare[k].forEach(o => o.visible = v);
  show('arms', !over && (!top || !!top.short)); show('torso', !top || !!top.open); show('upper', !over && (!top || !!top.open && !top.sleeves)); show('core', !top || !pants || !!top.open || !!top.crop); show('legs', !pants || !!pants.short); show('feet', !worn.shoes); show('ankles', !!worn.shoes);
  for (const o of bare.legs) o.geometry.setDrawRange(pants?.short ? o.userData.hip : 0, Infinity);
  if (over) over.visible = true;
  if (top) { const g = garment(pants && top.tuck || top.wear), o = build('tops', top.id)[0]; if (!over || g.userData.ready) o.geometry = over ? inner(g) : g; } // half tucked, when there is a waistband to tuck it into
  Object.assign(girth, over ? { x: .235, f: .19, b: .2 } : !top ? { x: .155, f: .115, b: .105 } : top.short ? { x: .19, f: .15, b: .135 } : { x: .2, f: .165, b: .15 }); // half my width, front and back
}
function wear(cat, id) {
  if (cat === 'extras') { const it = ITEMS.extras.find(i => i.id === id), on = !worn.extras.has(id); for (const key of ['head', 'ear']) if (on && it[key]) for (const h of ITEMS.extras) if (h[key] && worn.extras.delete(h.id)) cache['extras' + h.id].forEach(o => o.visible = false); worn.extras[on ? 'add' : 'delete'](id); build(cat, id).forEach(o => o.visible = on && (!it.wear || !!garment(it.wear).userData.ready)); const hat = ITEMS.extras.some(h => h.head && worn.extras.has(h.id)); topTape.forEach(t => t.visible = !hat); tuck = +hat; if (id === 'puffer') window.WEAR.whenReady('puffer', layer); drape(); return; }
  // id null takes it off
  if (worn[cat]) build(cat, worn[cat]).forEach(o => o.visible = false); worn[cat] = id; if (id) build(cat, id).forEach(o => o.visible = true);
  layer(); const top = worn.tops && ITEMS.tops.find(i => i.id === worn.tops);
  if (cat === 'tops') top ? window.WEAR.whenReady(top.wear, () => { layer(); drape(); }) : drape(); else if (top?.tuck) drape();
}

/* ---------- inverse kinematics ---------- */
const m4 = new T.Matrix4(), q1 = new T.Quaternion(), q2 = new T.Quaternion();
function ik(up, low, l1, l2, target, pole, leg, k = 1) {
  const par = up.parent, t = par.worldToLocal(target.clone()).sub(up.position), d = clamp(t.length(), .08, l1 + l2 - .003), dir = t.clone().normalize();
  const p = pole.clone().applyQuaternion(par.getWorldQuaternion(q1).invert()); p.addScaledVector(dir, -p.dot(dir)).normalize();
  const c = clamp((l1 * l1 + d * d - l2 * l2) / (2 * l1 * d), -1, 1), u = dir.clone().multiplyScalar(c).addScaledVector(p, Math.sqrt(1 - c * c)), f = dir.clone().multiplyScalar(d).addScaledVector(u, -l1).normalize();
  const e = Math.acos(clamp(u.dot(f), -1, 1)), z = f.clone().addScaledVector(u, -f.dot(u)); if (z.lengthSq() < 1e-6) z.copy(p).negate(); z.normalize(); if (leg) z.negate();
  const y = u.clone().negate(), x = y.clone().cross(z); q2.setFromRotationMatrix(m4.makeBasis(x, y, z)); up.quaternion.slerp(q2, k);
  low.quaternion.slerp(q1.setFromAxisAngle(V(1, 0, 0), leg ? e : -e), k); up.updateMatrixWorld(true); return e;
}

/* ---------- posing: a mode returns only what differs from standing ---------- */
const REST = { hx: 0, hy: -.012, hz: 0, hrx: 0, hry: 0, hrz: 0, wx: .02, wy: 0, wz: 0, cx: -.02, cy: 0, cz: 0, nx: .02, ny: 0, nz: 0, Lx: .04, Lz: .13, Ly: 0, Le: .28, Rx: .04, Rz: .13, Ry: 0, Re: .28, curl: .32, wr: 0, pron: 1.1, curlL: 0, pronL: 0, /* extra for the left hand alone */ flx: .115, fly: 0, flz: 0, fla: .16, flp: 0, frx: -.115, fry: 0, frz: 0, fra: -.16, frp: 0 };
const now = { ...REST }, e3 = new T.Euler(), foot = V(), tipL = V(), tipR = V();
let prevHead = V(), prevVel = V(); const aimed = { L: 0, R: 0 }, girth = { x: .185, f: .15, b: .13 };
/* How far a point has to move, sideways or forward, to be out of my chest and stomach with the top I have on. */
function outOf(p) { const out = V(); for (const [b, lo, hi] of [['chest', -.14, .16], ['hips', -.06, .13]]) { const q = B[b].worldToLocal(p.clone()), w = smooth(lo - .05, lo, q.y) * smooth(hi + .05, hi, q.y); if (!w) continue; const D = q.z > 0 ? girth.f : girth.b, m = Math.hypot(q.x / girth.x, q.z / D); if (m >= 1) continue;
    const k = 1 / Math.max(m, .2), to = V(q.x * k, 0, q.z * k); out.add(to.sub(V(q.x, 0, q.z)).multiplyScalar(w).transformDirection(B[b].matrixWorld).multiplyScalar(Math.hypot(q.x, q.z) * (k - 1) * w)); break; } return out; }
// and what takes it off my head and the paper on it, which together are roughly an egg
function offFace(p) { const q = B.head.worldToLocal(p); q.y -= .1; q.z -= .008; const m = Math.hypot(q.x / .108, q.y / .14, q.z / .13); return m >= 1 ? V() : q.multiplyScalar(1 / Math.max(m, .3) - 1).applyQuaternion(B.head.getWorldQuaternion(q2)); }
function pose(p, dt, rate = 9) {
  const k = 1 - Math.exp(-rate * dt); for (const n in REST) now[n] += ((p[n] ?? REST[n]) - now[n]) * (p.plant && /^f[lr][xyz]$/.test(n) ? 1 : k); // planted feet do not lag, so they do not slide
  const n = now, set = (b, x, y, z, o = 'XYZ') => B[b].quaternion.setFromEuler(e3.set(x, y, z, o));
  B.hips.position.set(n.hx, .95 + n.hy, n.hz); set('hips', n.hrx, n.hry, n.hrz); set('waist', n.wx, n.wy, n.wz); set('chest', n.cx, n.cy, n.cz); set('neck', n.nx * .4, n.ny * .4, n.nz * .4); set('head', n.nx * .6, n.ny * .6, n.nz * .6);
  root.updateMatrixWorld(true);
  for (const [s, d] of [['L', 1], ['R', -1]]) {
    const tg = p['ik' + s];
    if (tg) ik(B['ua' + s], B['fa' + s], L.ua, L.fa, tg, p['pole' + s] || V(d * .7, -1, -.5), false, 1 - Math.exp(-(p.ikRate || 16) * dt));
    else { const kk = 1 - Math.exp(-rate * 1.4 * dt); B['ua' + s].quaternion.slerp(q2.setFromEuler(e3.set(n[s + 'x'], n[s + 'y'] * d, n[s + 'z'] * d, 'XYZ')), kk); B['fa' + s].quaternion.slerp(q2.setFromEuler(e3.set(-n[s + 'e'], 0, 0)), kk); }
    const h = B['ha' + s]; h.quaternion.setFromEuler(e3.set(n.wr, tg && p.grip ? 0 : -d * (n.pron + (d > 0 ? n.pronL : 0)), 0)); { // a hand can be told where its fingers point and which way its back faces
      const a = p['aim' + s], w = aimed[s] += ((a ? 1 : 0) - aimed[s]) * (1 - Math.exp(-12 * dt)); if (a) { const y = a[0].clone().normalize().negate(), z = a[1].clone().negate(); z.addScaledVector(y, -z.dot(y)).normalize(); (h.aim ??= new T.Quaternion()).setFromRotationMatrix(m4.makeBasis(y.clone().cross(z), y, z)); }
      if (w > .01 && h.aim) h.quaternion.slerp(q2.copy(h.parent.getWorldQuaternion(q1).invert()).multiply(h.aim), w); }
    const shift = push => { if (push.lengthSq() < 1e-6) return; const e = B['fa' + s].getWorldPosition(V()).sub(B['ua' + s].getWorldPosition(V())), keep = h.getWorldQuaternion(new T.Quaternion()); ik(B['ua' + s], B['fa' + s], L.ua, L.fa, h.getWorldPosition(V()).add(push), e, false); h.quaternion.copy(B['fa' + s].getWorldQuaternion(q1).invert()).multiply(keep); };
    if (!p.grip) for (const f of [V(0, -.01, 0), V(0, -.075, 0)]) { h.updateMatrixWorld(true); shift(outOf(h.localToWorld(f))); }
    const c = p.grip ? 1.25 : n.curl + (d > 0 ? n.curlL : 0); h.fingers.forEach((j, i) => j.forEach((g, m) => g.rotation.x = -(i === 4 ? c * .5 : c * [.7, 1, .8][m] * (1 + (i - 1.5) * .06))));
    if (!p.grip) for (const o of [h, h.fingers[1][0], h.fingers[0][2], h.fingers[3][2], h.fingers[1][2]]) { h.updateMatrixWorld(true); shift(offFace(V().setFromMatrixPosition(o.matrixWorld))); }
    const a = s === 'L' ? 'fl' : 'fr'; foot.set(n[a + 'x'], .08 + n[a + 'y'], n[a + 'z']).applyMatrix4(root.matrixWorld);
    const fwd = V(d * .12 + n[a + 'a'] * .4, 0, 1).applyQuaternion(root.quaternion); ik(B['th' + s], B['sh' + s], L.th, L.sh, foot, fwd, true);
    B['ft' + s].parent.getWorldQuaternion(q1).invert(); B['ft' + s].quaternion.copy(q1.multiply(root.getWorldQuaternion(q2)).multiply(q2.setFromEuler(e3.set(n[a + 'p'], n[a + 'a'], 0, 'YXZ'))));
  }
  shrug(); root.updateMatrixWorld(true); ['thL', 'thR'].forEach((b, k) => { window.WEAR.legs.on.value[k].copy(B[b].matrixWorld); window.WEAR.legs.off.value[k].copy(B[b].matrixWorld).invert(); }); for (const f of after) f();
  const hp = B.head.getWorldPosition(V()), v = hp.clone().sub(prevHead).divideScalar(Math.max(dt, .004)), acc = v.clone().sub(prevVel).divideScalar(Math.max(dt, .004)); prevHead = hp; prevVel = v; flutter(clamp(acc.length() * .1 + Math.abs(v.y) * .8, 0, 3), Math.min(dt, .03));
}
const palm = s => B['ha' + s].localToWorld((s === 'L' ? tipL : tipR).set(0, -.075, .012)).clone();

const Rb = { after, shell, fuse, still, root, B, ITEMS, worn, wear, build, pose, palm, now, REST, MAT, L, cloth, foam, mesh, cyl, at, box, loft, R, V, canvas, tex, noise, clamp, mix, smooth, scene: null };
window.Rb = Rb;
}
