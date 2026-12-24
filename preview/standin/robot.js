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
function loft({ rings, rows = 48, seg = 56, disp, weights, axis }) {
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
  return g;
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
const cyl = (r, h, m, axis, r2 = r) => { const g = new T.CylinderGeometry(r2, r, h, 40, 1); if (axis === 'x') g.rotateZ(Math.PI / 2); if (axis === 'z') g.rotateX(Math.PI / 2); return mesh(g, m); };
const at = (o, x, y, z) => { o.position.set(x, y, z); return o; };
const box = (w, h, d, r, m) => { const p = 5, g = loft({ rings: [R(-h / 2, .001, .001, 0, 0, p), R(-h / 2, w / 2 - r, d / 2 - r, 0, 0, p), R(-h / 2 + r, w / 2, d / 2, 0, 0, p), R(h / 2 - r, w / 2, d / 2, 0, 0, p), R(h / 2, w / 2 - r, d / 2 - r, 0, 0, p), R(h / 2, .001, .001, 0, 0, p)], rows: 20, seg: 40 }); return mesh(g, m); };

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
const skel = new T.Skeleton(list), SY = 1.41, HY = .92; // shoulder and hip heights in the bind pose
const skinned = (g, m) => { const s = new T.SkinnedMesh(g, m); s.bindMode = 'detached'; s.bind(skel, new T.Matrix4()); s.frustumCulled = false; s.castShadow = s.receiveShadow = true; return s; };

/* ---------- the machine itself ---------- */
const bare = { legs: [], arms: [], torso: [] };
{
  const put = (b, o, set) => { B[b].add(o); set && bare[set].push(o); return o; };
  // torso
  put('chest', mesh(loft({ rings: [R(-.17, .1, .085, 0, 0, 2.6), R(-.1, .135, .1, 0, 0, 2.8), R(.06, .165, .112, 0, 0, 3), R(.18, .165, .1, 0, 0, 3), R(.235, .12, .08, 0, 0, 2.6), R(.255, .02, .02)] }), MAT.shell), 'torso');
  put('waist', mesh(loft({ rings: [R(-.1, .095, .08), R(0, .085, .075), R(.1, .1, .08)] }), MAT.rubber), 'torso');
  put('hips', mesh(loft({ rings: [R(-.11, .03, .05), R(-.08, .1, .085, 0, 0, 2.6), R(.02, .13, .095, 0, 0, 2.8), R(.08, .1, .08), R(.09, .01, .01)] }), MAT.dark), 'torso');
  // neck
  put('neck', at(cyl(.036, .12, MAT.rubber), 0, .015, 0)); for (let i = 0; i < 4; i++) put('neck', at(mesh(new T.TorusGeometry(.038, .0055, 10, 40).rotateX(Math.PI / 2), MAT.dark), 0, -.02 + i * .021, 0));
  for (const k of [1, -1]) { const p = put('neck', at(cyl(.0065, .12, MAT.metal), .036 * k, .02, -.022)); p.rotation.z = -.12 * k; }
  // head: sculpted shell, black face plate, hinge discs
  put('head', mesh(loft({ rings: [R(-.012, .02, .03, 0, .01), R(-.002, .05, .062, 0, .012, 2.3), R(.05, .074, .088, 0, .004, 2.5), R(.12, .083, .1, 0, -.004, 2.5), R(.18, .08, .098, 0, -.008, 2.4), R(.22, .056, .072, 0, -.01, 2.2), R(.236, .004, .004, 0, -.01)], rows: 60 }), MAT.shell));
  put('head', mesh(loft({ rings: [R(.012, .03, .04, 0, .05), R(.03, .058, .05, 0, .046, 2.6), R(.11, .071, .055, 0, .046, 2.8), R(.175, .066, .052, 0, .042, 2.6), R(.2, .03, .04, 0, .04)], rows: 40 }), MAT.gloss));
  for (const k of [1, -1]) { put('head', at(cyl(.03, .014, MAT.dark, 'x'), .084 * k, .1, -.012)); put('head', at(cyl(.02, .02, MAT.metal, 'x'), .085 * k, .1, -.012)); put('head', at(cyl(.011, .023, MAT.dark, 'x'), .085 * k, .1, -.012)); }
  // limbs
  for (const [s, k] of [['L', 1], ['R', -1]]) {
    put('ua' + s, mesh(new T.SphereGeometry(.047, 40, 28), MAT.dark), 'arms');
    put('ua' + s, mesh(loft({ rings: [R(-.262, .03), R(-.24, .043), R(-.13, .052, .054, 0, 0, 2.4), R(-.04, .05, .052, 0, 0, 2.4), R(-.02, .03)] }), MAT.shell), 'arms');
    put('fa' + s, cyl(.043, .062, MAT.dark, 'x')); put('fa' + s, cyl(.03, .072, MAT.metal, 'x')); put('fa' + s, cyl(.017, .077, MAT.dark, 'x'));
    put('fa' + s, mesh(loft({ rings: [R(-.215, .02), R(-.21, .031, .028, 0, 0, 2.6), R(-.15, .037, .035, 0, .002, 2.6), R(-.07, .046, .044, 0, .004, 2.6), R(-.035, .042, .04, 0, .002, 2.6), R(-.028, .02)] }), MAT.shell));
    put('fa' + s, at(box(.05, .1, .006, .002, MAT.dark), 0, -.12, .044)).rotation.x = -.09;
    put('fa' + s, at(cyl(.0245, .05, MAT.rubber), 0, -.232, 0)); put('fa' + s, at(cyl(.03, .012, MAT.metal), 0, -.218, 0));
    // hand: palm plus five jointed fingers
    const h = B['ha' + s]; h.fingers = [];
    h.add(mesh(loft({ rings: [R(-.092, .02, .008, 0, 0, 3), R(-.086, .039, .015, 0, 0, 3.4), R(-.04, .038, .018, 0, 0, 3.2), R(-.005, .027, .019, 0, 0, 2.6), R(.004, .012, .01)], rows: 24, seg: 36 }), MAT.dark));
    h.add(at(box(.058, .056, .008, .003, MAT.shell), 0, -.05, -.017));
    const finger = (x, y, z, len, r, rz, ry) => { let p = new T.Group(); p.position.set(x, y, z); p.rotation.set(0, ry, rz); h.add(p); const j = []; for (let i = 0; i < 3; i++) { const l = len * [.44, .31, .25][i], g = new T.Group(); if (i) g.position.y = -len * [.44, .31][i - 1]; p.add(g); g.add(cyl(r * .8, r * 2.05, MAT.metal, 'x')); const c = mesh(new T.CapsuleGeometry(r * (1 - i * .07), l * .72, 6, 16), i === 2 ? MAT.rubber : MAT.dark, 0, -l * .54, 0); g.add(c); p = g; j.push(g); } h.fingers.push(j); };
    [-.03, -.01, .01, .03].forEach((x, i) => finger(x, -.09, 0, [.072, .084, .08, .064][k > 0 ? 3 - i : i] , .0085, x * 1.6, 0));
    finger(.036 * k, -.035, .006, .066, .0095, .75 * k, .9 * k);
    // legs, seen under shorts
    put('th' + s, mesh(new T.SphereGeometry(.07, 32, 24), MAT.dark), 'legs');
    put('th' + s, mesh(loft({ rings: [R(-.375, .035), R(-.36, .056, .06), R(-.2, .07, .076, 0, 0, 2.5), R(-.06, .074, .08, 0, 0, 2.5), R(-.03, .04)] }), MAT.shell), 'legs');
    put('sh' + s, cyl(.056, .084, MAT.dark, 'x'), 'legs'); put('sh' + s, cyl(.038, .096, MAT.metal, 'x'), 'legs'); put('sh' + s, cyl(.02, .101, MAT.dark, 'x'), 'legs');
    put('sh' + s, mesh(loft({ rings: [R(-.35, .02), R(-.345, .035, .036, 0, -.004), R(-.24, .044, .05, 0, -.008, 2.5), R(-.12, .053, .062, 0, -.008, 2.5), R(-.05, .048, .052, 0, 0, 2.5), R(-.04, .02)] }), MAT.shell), 'legs');
    put('sh' + s, at(cyl(.019, .12, MAT.metal), 0, -.37, 0), 'legs');
    for (const q of [1, -1]) put('sh' + s, at(cyl(.0075, .16, MAT.dark), .026 * q, -.33, -.03), 'legs');
  }
}

/* ---------- the face: one sheet of paper, red gaffer tape ---------- */
const PW = .172, PH = .216, face = new T.Group(); B.head.add(face); face.position.set(0, .108, .103); face.rotation.z = -.035;
B.head.scale.setScalar(1.1);
const paperGeo = new T.PlaneGeometry(PW, PH, 22, 26), base = paperGeo.attributes.position.array.slice();
const crease = canvas(256, 320, (g, w, h) => { g.fillStyle = '#888'; g.fillRect(0, 0, w, h); for (let i = 0; i < 26; i++) { let x = Math.random() * w, y = Math.random() * h; g.strokeStyle = Math.random() > .5 ? '#a4a4a4' : '#707070'; g.lineWidth = 1 + Math.random() * 2; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (Math.random() - .5) * 120, y + (Math.random() - .5) * 120); g.stroke(); } g.strokeStyle = '#4c4c4c'; g.lineWidth = 3; g.beginPath(); g.moveTo(0, h / 2); g.lineTo(w, h / 2 + 2); g.stroke(); speck(g, w, h, 4000, .12); });
const faceCanvas = canvas(700, 880, (g, w, h) => { g.fillStyle = '#f4f3ef'; g.fillRect(0, 0, w, h); }), faceTex = tex(faceCanvas);
const paperMat = new T.MeshStandardMaterial({ map: faceTex, roughness: .82, bumpMap: tex(crease, false), bumpScale: 1.2, envMapIntensity: .8, emissive: '#fff', emissiveMap: faceTex, emissiveIntensity: .13 }), backMat = new T.MeshStandardMaterial({ color: '#e9e7e1', roughness: .9, side: T.BackSide });
const paper = mesh(paperGeo, paperMat), paperB = mesh(paperGeo, backMat); paperB.castShadow = false; face.add(paper, paperB);
const img = new Image(); img.onload = () => { const g = faceCanvas.getContext('2d'); g.drawImage(img, 34, 34, 632, 790); g.fillStyle = 'rgba(0,0,0,.05)'; g.fillRect(0, 438, 700, 2); g.fillStyle = 'rgba(255,255,255,.16)'; g.fillRect(0, 440, 700, 3); faceTex.needsUpdate = true; }; img.src = window.FACE;
let tuck = 0;
const bend = (x, y, lift) => { const e = Math.abs(x) / (PW / 2), low = clamp((-y / PH + .12) / .62); return -x * x * 3.1 - Math.max(0, y - .05) ** 2 * 3 + low * low * (.007 + lift + .006 * e) - tuck * smooth(.035, .07, y) * (.016 + x * x * 7) + (noise(x * 40, y * 40, 3) - .5) * .003; };
const tapeMat = new T.MeshStandardMaterial({ color: '#cf1d16', roughness: .5, bumpMap: tex(WEAVE.mesh, false, [8, 3]), bumpScale: .5 });
function tape(x, y, w, h, rot) { const g = new T.PlaneGeometry(w, h, 14, 4), p = g.attributes.position, c = Math.cos(rot), s = Math.sin(rot); for (let i = 0; i < p.count; i++) { let u = p.getX(i), v = p.getY(i); if (Math.abs(u) > w / 2 - .0001) u += (noise(v * 900, w * 50, x * 90) - .5) * .004; const X = x + u * c - v * s, Y = y + u * s + v * c; p.setXYZ(i, X, Y, bend(clamp(X, -.093, .093), Math.min(Y, .118), 0) + .0036 - Math.max(0, Math.abs(X) - .083) * .8); } g.computeVertexNormals(); const m = mesh(g, tapeMat); m.material.side = T.DoubleSide; face.add(m); return m; }
const topTape = [tape(-.073, .098, .066, .023, .72), tape(.074, .099, .062, .023, -.66)]; tape(-.084, -.03, .046, .022, .06); tape(.085, -.022, .05, .022, -.1);
let lift = 0, liftV = 0;
function flutter(push, dt) { liftV += (-lift * 160 - liftV * 9 + push) * dt; lift = clamp(lift + liftV * dt, -.004, .05); const p = paperGeo.attributes.position; for (let i = 0; i < p.count; i++) p.setZ(i, bend(base[i * 3], base[i * 3 + 1], lift)); p.needsUpdate = true; paperGeo.computeVertexNormals(); }
flutter(0, .001);

/* ---------- wardrobe ---------- */
const W = { // skin weights
  torso: (x, y) => { const c = smooth(1.06, 1.26, y), h = 1 - smooth(.95, 1.06, y), side = smooth(.13, .21, Math.abs(x)) * smooth(1.3, 1.41, y) * .45; return [[B.chest.i, c * (1 - side)], [B.waist.i, (1 - c) * (1 - h)], [B.hips.i, h], [(x > 0 ? B.uaL : B.uaR).i, side]]; },
  arm: s => (x, y) => { const e = smooth(SY - L.ua + .06, SY - L.ua - .06, y), t = smooth(SY - .03, SY + .06, y) * .5; return [[B['ua' + s].i, (1 - e) * (1 - t)], [B['fa' + s].i, e], [B.chest.i, t]]; },
  leg: s => (x, y) => { const k = smooth(HY - L.th + .09, HY - L.th - .09, y), h = smooth(HY - .1, HY + .06, y) * .75; return [[B['th' + s].i, (1 - k) * (1 - h)], [B['sh' + s].i, k], [B.hips.i, h]]; },
  hips: () => [[B.hips.i, 1]]
};
const fold = (seed, amp, fa, fy, hem) => (a, y, t) => { const c = Math.cos(a) * fa, s = Math.sin(a) * fa; return amp * .62 * ((ridge(c + seed + y * 3, y * fy * .8 + s * 1.4, s) - .4) + .5 * (ridge(c * 2.6 + y * 5, y * fy * 1.9 + c * 1.6, s * 2.6 + seed) - .4) + .16 * (noise(c * 7, y * 46, s * 7) - .5)) * (hem ? hem(t) : 1); };
const rib = (n, amp) => a => Math.sin(a * n) * amp;
function top({ body, map, sleeveMap, len = .2, fit = 1, hem = .845, ribbed, thick = 0, seed = 1, folds = .013 }) {
  const f = fit, t = thick, parts = [];
  const hemR = ribbed ? [R(hem, .152 * f, .112 * f, 0, 0, 2.4), R(hem + .05, .156 * f, .115 * f, 0, 0, 2.4), R(hem + .075, .176 * f, .13 * f, 0, 0, 2.5)] : [R(hem, .19 * f, .136 * f, 0, 0, 2.4), R(hem + .07, .182 * f, .131 * f, 0, 0, 2.4)];
  parts.push([loft({ rings: [...hemR, R(1.03, .166 * f + t, .122 * f + t, 0, 0, 2.5), R(1.15, .17 * f + t, .127 * f + t, 0, .002, 2.6), R(1.27, .184 * f + t, .132 * f + t, 0, .003, 2.6), R(1.36, .2 * f + t, .12 * f + t, 0, 0, 2.5), R(1.415, .2 * f + t, .095 * f + t, 0, -.004, 2.3), R(1.455, .15 + t, .079 + t, 0, -.006, 2.2), R(1.485, .085 + t, .069 + t, 0, -.004, 2), R(1.492, .064 + t, .06 + t, 0, -.002, 2)], rows: 90, seg: 96, disp: fold(seed, folds, 1.7, 9, q => mix(1, .25, smooth(.7, .95, q)) * (ribbed ? smooth(.03, .16, q) : 1)), weights: W.torso }), body]);
  for (const [s, k] of [['L', 1], ['R', -1]]) {
    const x = .194 * k, w = (y, r, dx = 0) => R(SY + y, r * f + t * .7, r * 1.08 * f + t * .7, x + dx * k, 0, 2.1), long = len > .4;
    const r = long ? [ribbed ? w(-len, .033) : w(-len, .05), ribbed ? w(-len + .045, .034) : w(-len + .05, .052), w(-len + .075, .056), w(-.4, .06), w(-.29, .064), w(-.17, .067)] : [w(-len, .083, .014), w(-len + .07, .08, .01)];
    parts.push([loft({ rings: [...r, w(-.07, .072), w(-.005, .067, -.01), w(.036, .05, -.026), w(.056, .01, -.048)], rows: long ? 90 : 48, seg: 56, disp: fold(seed + k * 3, long ? folds * .85 : folds * .7, 1.5, long ? 17 : 12, q => 1 - smooth(.8, 1, q)), weights: W.arm(s) }), sleeveMap || body]);
  }
  return parts;
}
const collar = (m, y = 1.49, r = .066, tube = .0085) => { const g = new T.TorusGeometry(r, tube, 14, 60).rotateX(Math.PI / 2 - .16); g.scale(1, 1, .94); g.translate(0, y, 0); return rigid(g, B.chest.i, m); };
function rigid(g, i, m) { const n = g.attributes.position.count, a = new Uint16Array(n * 4), w = new Float32Array(n * 4); for (let k = 0; k < n; k++) { a[k * 4] = i; w[k * 4] = 1; } g.setAttribute('skinIndex', new T.BufferAttribute(a, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(w, 4)); return [g, m]; }
function pants({ m, r = [.092, .088, .092, .1, .104], hem = .055, seed = 5, folds = .012, stack = 1 }) {
  const parts = [[loft({ rings: [R(.765, .01, .04), R(.785, .06, .085, 0, 0, 2.2), R(.84, .125, .105, 0, -.002, 2.4), R(.9, .156, .118, 0, -.004, 2.5), R(.97, .153, .115, 0, -.004, 2.5), R(1.045, .138, .102, 0, 0, 2.5)], rows: 40, seg: 72, disp: fold(seed, .007, 1.8, 12), weights: W.hips }), m]];
  for (const [s, k] of [['L', 1], ['R', -1]]) { const x = .092 * k, n = r.length, top = .872;
    parts.push([loft({ rings: [...r.map((q, i) => R(mix(hem, top - .1, i / (n - 1)), q, q * 1.05, x + (i < 2 ? .006 * k : 0), .002, 2.15)), R(top - .02, r[n - 1] * .93, r[n - 1] * 1.1, x * .92, -.004, 2.1), R(top + .03, r[n - 1] * .62, r[n - 1] * .8, x * .8, -.004)], rows: 100, seg: 60, disp: (a, y, t) => fold(seed + k * 2, folds, 1.5, 11)(a, y, t) + (stack ? smooth(.3, .06, y) * ridge(Math.cos(a) * 1.3 + k, y * 34, Math.sin(a) * 1.3) * .012 * stack : 0), weights: W.leg(s) }), m]); }
  return parts;
}
// shoes hang off the ankle bone, toes toward +z, sole at y = -.08
function shoe({ upper, sole, lace, high = 0, chunk = 1, panel, toe }) {
  const g = new T.Group(), prof = t => .034 + .014 * Math.sin(clamp(t * 1.15, 0, 1) * Math.PI * .72) + .004 * Math.sin(t * Math.PI * 2 - 1), h0 = .032 * chunk;
  const mk = (rows, seg, fn) => { const P = [], U = [], I = []; for (let i = 0; i <= rows; i++) for (let j = 0; j <= seg; j++) { P.push(...fn(i / rows, j / seg)); U.push(i / rows, j / seg); if (i < rows && j < seg) { const q = i * (seg + 1) + j; I.push(q, q + seg + 2, q + 1, q, q + seg + 1, q + seg + 2); } } const b = new T.BufferGeometry(); b.setAttribute('position', new T.Float32BufferAttribute(P, 3)); b.setAttribute('uv', new T.Float32BufferAttribute(U, 2)); b.setIndex(I); b.computeVertexNormals(); return b; };
  const LEN = .295, z0 = -.085, round = t => Math.sqrt(clamp(1 - Math.abs(t * 2 - 1) ** 5));
  const up = t => mix(.078 + high, .046, smooth(.3, .72, t)) * (1 - .35 * smooth(.86, 1, t)) - (t < .1 ? 0 : .012 * smooth(.08, .2, t) * (1 - smooth(.24, .4, t)));
  const U = mesh(mk(56, 40, (t, u) => { const a = u * Math.PI, w = prof(t) * round(t) * .97, c = Math.cos(a), s = Math.sin(a) ** .62; return [w * Math.sign(c) * Math.abs(c) ** .72 * (1 - .28 * s * smooth(.75, .2, t)), -.08 + h0 * .8 + up(t) * s * (.25 + .75 * round(t)), z0 + t * LEN]; }), upper); U.material.side = T.DoubleSide; g.add(U);
  g.add(mesh(mk(56, 36, (t, u) => { const a = u * Math.PI * 2, w = (prof(t) + .006 * chunk) * round(t), c = Math.cos(a), s = Math.sin(a), lift = .012 * smooth(.72, 1, t) + .005 * chunk * smooth(.2, 0, t); return [w * Math.sign(c) * Math.abs(c) ** .45, -.08 + h0 / 2 + lift + Math.sign(s) * h0 / 2 * Math.abs(s) ** .5, z0 - .003 + t * (LEN + .008)]; }), sole)); sole.side = T.DoubleSide;
  g.add(at(mesh(new T.TorusGeometry(.031, .0085, 14, 40).rotateX(Math.PI / 2).scale(1, 1, 1.28), panel || upper), 0, -.01 + high * .95 + (chunk - 1) * .02, -.03));
  if (panel) for (const k of [1, -1]) { const p = mesh(mk(20, 8, (t, u) => { const q = mix(.24, .62, t), w = prof(q) * round(q) * 1.0, y = mix(.2, .72, u) * (1 - t * .45); return [k * (w * (1 - .24 * y * y) + .0022), -.08 + h0 * .8 + up(q) * y, z0 + q * LEN - u * .02]; }), panel); p.material.side = T.DoubleSide; g.add(p); }
  if (toe) g.add(mesh(mk(16, 30, (t, u) => { const q = mix(.8, .995, t), a = u * Math.PI, w = prof(q) * round(q) * .99, c = Math.cos(a), s = Math.sin(a) ** .62; return [w * Math.sign(c) * Math.abs(c) ** .72, -.08 + h0 * .8 + (up(q) * .62) * s * (.25 + .75 * round(q)) + .0025, z0 + q * LEN + .002]; }), toe));
  for (let i = 0; i < 5; i++) { const t = .4 + i * .062, l = cyl(.0032, .036 - i * .0015, lace, 'x'); l.position.set(0, -.08 + h0 * .8 + up(t) + .002, z0 + t * LEN); l.rotation.y = i % 2 ? .16 : -.16; g.add(l); }
  return g;
}
const leather = (c, r = .5) => new T.MeshPhysicalMaterial({ color: c, roughness: r, clearcoat: .12, bumpMap: tex(WEAVE.twill, false, [20, 20]), bumpScale: .15 });
const foam = c => new T.MeshStandardMaterial({ color: c, roughness: .8 });
const print = (bg, draw) => tex(canvas(1024, 1024, (g, w, h) => { g.fillStyle = bg; g.fillRect(0, 0, w, h); draw && draw(g, w, h); speck(g, w, h, 9000, .035); }));
const type = (g, s, x, y, px, c, w = 700) => { g.save(); g.fillStyle = c; g.textAlign = 'center'; g.font = `${w} ${px}px Geist, Helvetica, Arial, sans-serif`; g.translate(x, y); g.scale(.62, 1); g.fillText(s, 0, 0); g.restore(); };

const ITEMS = {
  tops: [
    { id: 'tee', name: 'Boxy tee, washed black', make: () => { const b = cloth('#fff', { map: print('#26262a', (g) => { type(g, 'JORDAN-O1', 512, 420, 58, '#dcd9d0'); type(g, 'mostly me', 512, 462, 28, '#dcd9d0', 400); }) }), s = cloth('#26262a'); return [...top({ body: b, sleeveMap: s, len: .235, fit: 1.06, seed: 1, folds: .016 }), collar(cloth('#1f1f23'))]; } },
    { id: 'hoodie', name: 'Heavy hoodie, bone', make: () => { const m = cloth('#d9d3c4', { sheen: .6, bump: 1.6, rep: [20, 20] }), hood = loft({ rings: [R(1.44, .1, .085, 0, -.01, 2.2), R(1.478, .118, .104, 0, -.02, 2.2), R(1.52, .112, .1, 0, -.034, 2.1), R(1.545, .09, .078, 0, -.034, 2), R(1.535, .074, .062, 0, -.02, 2), R(1.49, .062, .054, 0, -.006, 2)], rows: 40, seg: 64, disp: (a, y) => (ridge(Math.cos(a) * 2, y * 20, Math.sin(a) * 2) - .4) * .012 - smooth(.6, 1, Math.cos(a)) * .018 }); const cord = k => new T.TubeGeometry(new T.CatmullRomCurve3([V(.034 * k, 1.49, .076), V(.044 * k, 1.44, .13), V(.046 * k, 1.36, .156), V(.05 * k, 1.27, .163)]), 24, .0032, 8); const w = foam('#f3f0e8'), pocket = loft({ rings: [R(.945, .118, .03, 0, .112, 3.4), R(.955, .12, .034, 0, .113, 3.4), R(.99, .119, .036, 0, .113, 3.4), R(1.075, .08, .034, 0, .113, 3), R(1.085, .076, .026, 0, .112, 3)], rows: 24, seg: 48, weights: W.torso }); return [...top({ body: m, len: .53, fit: 1.05, ribbed: true, thick: .005, seed: 7, folds: .019, hem: .86 }), rigid(hood, B.chest.i, m), [pocket, m], rigid(cord(1), B.chest.i, w), rigid(cord(-1), B.chest.i, w)]; } },
    { id: 'jersey', name: 'Match shirt, oxblood', make: () => { const pat = (g, w, h) => { for (let i = 0; i < 24; i++) { g.fillStyle = i % 2 ? '#641320' : '#741826'; g.fillRect(i * w / 24, 0, w / 24, h); } }; const b = cloth('#fff', { map: print('#6d1522', (g, w, h) => { pat(g, w, h); type(g, 'JORDAN-O1', 512, 470, 54, '#f0e3cf'); g.fillStyle = '#f0e3cf'; g.beginPath(); g.moveTo(578, 290); g.lineTo(610, 290); g.lineTo(610, 330); g.lineTo(594, 350); g.lineTo(578, 330); g.fill(); type(g, '27', 440, 338, 50, '#f0e3cf'); type(g, '27', 30, 560, 260, '#f0e3cf'); type(g, '27', 1010, 560, 260, '#f0e3cf'); }), weave: 'mesh', rep: [34, 34], rough: .62, sheen: .15, bump: .5 }), s = cloth('#fff', { map: print('#6d1522', (g, w, h) => { pat(g, w, h); g.fillStyle = '#f0e3cf'; g.fillRect(0, h - 90, w, 60); }), weave: 'mesh', rough: .62, sheen: .15, bump: .5 }); return [...top({ body: b, sleeveMap: s, len: .215, fit: 1, seed: 11, folds: .012 }), collar(cloth('#f0e3cf'), 1.49, .067, .0075)]; } },
    { id: 'jacket', name: 'Work jacket, olive', make: () => { const m = cloth('#fff', { map: print('#4d5140', (g, w, h) => { g.strokeStyle = '#2f3327'; g.lineWidth = 4; g.strokeRect(506, 0, 12, h); for (let i = 0; i < 6; i++) { g.fillStyle = '#c9c6ba'; g.beginPath(); g.arc(512, 250 + i * 130, 7, 0, 7); g.fill(); } for (const x of [372, 572]) { g.fillStyle = 'rgba(0,0,0,.12)'; g.fillRect(x, 300, 84, 120); g.strokeRect(x, 300, 84, 120); g.fillStyle = 'rgba(0,0,0,.15)'; g.fillRect(x, 300, 84, 26); } }), weave: 'twill', rep: [22, 22], sheen: .1, bump: .8 }), s = cloth('#4d5140', { weave: 'twill', sheen: .1, bump: .8 }), col = loft({ rings: [R(1.452, .108, .098, 0, .004, 2.2), R(1.462, .1, .092, 0, .002, 2.2), R(1.528, .072, .07, 0, -.006, 2), R(1.532, .068, .066, 0, -.006, 2), R(1.485, .064, .06, 0, -.002, 2)], rows: 30, seg: 64, disp: a => -smooth(.93, 1, Math.cos(a)) * .03 }); return [...top({ body: m, sleeveMap: s, len: .525, fit: 1.09, thick: .006, seed: 17, folds: .015, hem: .85 }), rigid(col, B.chest.i, s)]; } }
  ],
  pants: [
    { id: 'wide', name: 'Wide trouser, charcoal', make: () => pants({ m: cloth('#3b3c40', { weave: 'twill', rep: [18, 40], sheen: .15, bump: .5 }), r: [.112, .108, .104, .103, .104], hem: .03, folds: .013, stack: 1.3 }) },
    { id: 'denim', name: 'Straight denim, indigo', make: () => pants({ m: cloth('#fff', { map: print('#33435f', (g, w, h) => { const q = g.createRadialGradient(w / 2, h * .55, 20, w / 2, h * .55, 360); q.addColorStop(0, 'rgba(150,170,200,.55)'); q.addColorStop(1, 'rgba(150,170,200,0)'); g.fillStyle = q; g.fillRect(0, 0, w, h); }), weave: 'twill', rep: [30, 50], sheen: .05, bump: .9 }), r: [.082, .08, .082, .09, .1], hem: .05, seed: 9, folds: .009 }) },
    { id: 'cargo', name: 'Cargo, sand', make: () => { const m = cloth('#a99a7e', { weave: 'twill', rep: [20, 36], sheen: .12, bump: .7 }), P = pants({ m, r: [.074, .094, .1, .104, .105], hem: .06, seed: 13, folds: .015 }); for (const [s, k] of [['L', 1], ['R', -1]]) { const g = box(.03, .15, .12, .008, m).geometry.clone(); g.translate(.19 * k, .6, 0); P.push(rigid(g, B['th' + s].i, m)); const f = box(.034, .045, .126, .006, m).geometry.clone(); f.translate(.191 * k, .665, 0); P.push(rigid(f, B['th' + s].i, m)); } return P; } },
    { id: 'shorts', name: 'Mesh shorts, black', short: true, make: () => pants({ m: cloth('#1c1d20', { weave: 'mesh', rep: [30, 26], rough: .7, sheen: .3, bump: .8 }), r: [.122, .117, .111, .106, .104], hem: .5, seed: 21, folds: .014, stack: 0 }) }
  ],
  shoes: [
    { id: 'low', name: 'Low top, white and gum', rig: 1, make: () => shoe({ upper: leather('#eceae4'), sole: foam('#a9743f'), lace: foam('#f6f5f0'), panel: leather('#dedbd2'), toe: leather('#e3e0d8') }) },
    { id: 'run', name: 'Runner, grey', rig: 1, make: () => shoe({ upper: cloth('#8d9094', { weave: 'mesh', rep: [14, 14] }), sole: foam('#e6e4de'), lace: foam('#2a2b2d'), panel: leather('#c4262a', .4), chunk: 1.45 }) },
    { id: 'high', name: 'High top, black', rig: 1, make: () => shoe({ upper: cloth('#17181a', { weave: 'twill', rep: [12, 12] }), sole: foam('#efece4'), lace: foam('#f4f1ea'), toe: foam('#efece4'), high: .045 }) },
    { id: 'boot', name: 'Turf boot, red', rig: 1, make: () => shoe({ upper: leather('#b81f1c', .32), sole: foam('#141516'), lace: foam('#141516'), panel: leather('#f2efe8', .35), chunk: .8 }) }
  ],
  extras: [
    { id: 'cap', name: 'Cap, navy', head: true, bone: 'head', make: () => { const g = new T.Group(), m = cloth('#1d2740', { weave: 'twill', rep: [16, 10], bump: .6 }); g.add(mesh(loft({ rings: [R(.166, .093, .117, 0, -.003, 2.4), R(.19, .092, .115, 0, -.005, 2.3), R(.222, .083, .103, 0, -.01, 2.1), R(.25, .052, .064, 0, -.012), R(.262, .003, .003, 0, -.012)], rows: 40 }), m)); const s = new T.Shape(); s.absellipse(0, 0, .088, .092, 0, Math.PI); s.absellipse(0, -.004, .088, .03, Math.PI, 0, true); const b = new T.ExtrudeGeometry(s, { depth: .0035, bevelSize: .002, bevelThickness: .002, curveSegments: 40 }); b.rotateX(Math.PI / 2); const p = b.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, p.getY(i) - p.getX(i) ** 2 * 3.2 - Math.max(0, p.getZ(i)) * .16); b.computeVertexNormals(); const br = mesh(b, m, 0, .196, .1); br.castShadow = false; g.add(br); g.add(at(mesh(new T.SphereGeometry(.006, 16, 12), m), 0, .264, -.012)); return g; } },
    { id: 'beanie', name: 'Beanie, rust', head: true, bone: 'head', make: () => mesh(loft({ rings: [R(.165, .096, .12, 0, -.002, 2.4), R(.17, .099, .123, 0, -.002, 2.4), R(.21, .097, .118, 0, -.006, 2.3), R(.214, .089, .11, 0, -.008, 2.1), R(.245, .078, .096, 0, -.014), R(.278, .05, .062, 0, -.02), R(.294, .004, .004, 0, -.022)], rows: 70, seg: 160, disp: rib(44, .0016) }), cloth('#8e3a24', { rep: [30, 14], bump: 1.4, sheen: .6 })) },
    { id: 'chain', name: 'Chain, gold', bone: 'chest', make: () => { const g = new T.Group(), n = 104, geo = new T.TorusGeometry(.0056, .0017, 8, 16).scale(1.35, 1, 1); for (let i = 0; i < n; i++) g.add(mesh(geo, MAT.gold)); g.add(mesh(new T.CylinderGeometry(.0135, .0135, .003, 32).rotateX(Math.PI / 2), MAT.gold)); g.fit = () => { const pts = []; for (let i = 0; i < 28; i++) { const a = i / 28 * Math.PI * 2, f = (1 + Math.cos(a)) / 2, x = Math.sin(a) * mix(.082, .06, f), y = 1.488 - .16 * f ** 2.3; pts.push(V(x, y, skin(x, y, Math.cos(a) > -.15 ? 1 : -1) + (Math.cos(a) > -.15 ? .005 : -.005))); } const c = new T.CatmullRomCurve3(pts.map(p => p.sub(CH)), true); g.children.forEach((l, i) => { if (i === n) { const p = c.getPointAt(0); l.position.set(p.x, p.y - .019, skin(0, p.y - .019 + CH.y, 1) + .006); return; } l.position.copy(c.getPointAt(i / n)); l.quaternion.setFromUnitVectors(V(1, 0, 0), c.getTangentAt(i / n)); l.rotateX(i % 2 ? 1.2 : -.35); }); }; return g; } },
    { id: 'bag', name: 'Crossbody, black', bone: 'chest', make: () => { const g = new T.Group(), m = cloth('#141517', { weave: 'twill', rep: [10, 10], rough: .7 }), st = mesh(new T.BufferGeometry(), m), b = box(.17, .115, .05, .012, m); g.add(st, b); for (const [w, y] of [[.13, .028], [.1, -.012]]) { const z = box(w, .0035, .004, .001, MAT.metal); z.position.set(0, y, .026); b.add(z); } g.fit = () => { const pts = [], N = 15; for (const d of [1, -1]) for (let i = 0; i <= N; i++) { const t = d > 0 ? i / N : 1 - i / N, x = mix(.098, -.165, t), y = mix(1.468, 1.03, t ** .92); if (d < 0 && (i === 0 || i === N)) continue; pts.push(V(x, y, t === 0 ? -.004 : t === 1 ? .01 : skin(x, y, d) + d * .004)); } const c = new T.CatmullRomCurve3(pts.map(p => p.sub(CH)), true), P = [], I = [], M = 140; for (let i = 0; i <= M; i++) { const p = c.getPointAt(i / M % 1), t = c.getTangentAt(i / M % 1), o = V(p.x * .5, 0, p.z).normalize(), side = t.clone().cross(o).normalize().multiplyScalar(.014); P.push(...p.clone().add(side).toArray(), ...p.clone().sub(side).toArray()); if (i < M) I.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2); } const q = new T.BufferGeometry(); q.setAttribute('position', new T.Float32BufferAttribute(P, 3)); q.setAttribute('uv', new T.Float32BufferAttribute(P.map((_, i) => 0).slice(0, P.length / 3 * 2), 2)); q.setIndex(I); q.computeVertexNormals(); st.geometry = q; const y = 1.13, x = -.085; b.position.set(x, y - CH.y, skin(x, y, 1) + .03); b.rotation.set(0, -.2, .95); }; return g; } },
    { id: 'shades', name: 'Shades, over the paper', bone: 'head', make: () => { const g = new T.Group(); for (const k of [1, -1]) { const l = box(.058, .034, .007, .003, MAT.gloss); l.position.set(.034 * k, .118, .121); l.rotation.y = .2 * k; g.add(l); const a = box(.005, .009, .12, .001, MAT.dark); a.position.set(.09 * k, .124, .05); g.add(a); const h = box(.034, .009, .006, .001, MAT.dark); h.position.set(.076 * k, .124, .112); h.rotation.y = .42 * k; g.add(h); } g.add(at(box(.018, .006, .006, .001, MAT.dark), 0, .124, .125)); return g; } },
    ...[['cans', 'Headphones, black', '#17181a', '#2b2c2f'], ['bone', 'Headphones, bone', '#d9d3c4', '#a9743f'], ['redcans', 'Headphones, red', '#b81f1c', '#17181a']].map(([id, name, a, b]) => ({ id, name, bone: 'head', ear: true, make: () => { const g = new T.Group(), m = new T.MeshPhysicalMaterial({ color: a, roughness: .45, clearcoat: .3 }), pad = foam(b), band = mesh(new T.BufferGeometry(), m), inner = mesh(new T.BufferGeometry(), pad); g.add(band, inner);
      for (const k of [1, -1]) { const c = new T.Group(); c.position.set(.104 * k, .1, -.008); c.rotation.z = -.05 * k; c.add(at(cyl(.043, .02, m, 'x'), .017 * k, 0, 0), at(cyl(.034, .006, MAT.metal, 'x'), .029 * k, 0, 0), at(cyl(.029, .008, m, 'x'), .03 * k, 0, 0), mesh(new T.TorusGeometry(.031, .012, 16, 40).rotateY(Math.PI / 2), pad)); c.scale.z = .9; g.add(c); }
      g.fit = () => { const hat = worn.extras.has('beanie') ? .312 : worn.extras.has('cap') ? .28 : .25, arc = (rx, top) => new T.CatmullRomCurve3(Array.from({ length: 17 }, (_, i) => { const q = i / 16 * Math.PI; return V(Math.cos(q) * rx, .1 + Math.sin(q) ** .8 * (top - .1), -.01); })); band.geometry.dispose(); band.geometry = new T.TubeGeometry(arc(.119, hat), 60, .0075, 12).scale(1, 1, 1.5); inner.geometry.dispose(); inner.geometry = new T.TubeGeometry(arc(.113, hat - .009), 60, .006, 10).scale(1, 1, 1.7); }; return g; } }))
  ]
};
const CH = V(0, 1.2, 0); // chest bone in the bind pose
function skin(x, y, side) { // depth of the current top at a point, front or back
  const it = cache['tops' + worn.tops]; if (!it) return side * .12; const p = it[0].geometry.attributes.position; let best = 9, z = side * .1;
  for (let i = 0; i < p.count; i++) { const Z = p.getZ(i); if (Z * side < 0) continue; const d = (p.getX(i) - x) ** 2 + (p.getY(i) - y) ** 2; if (d < best) { best = d; z = Z; } } return z; }
function drape() { for (const id of worn.extras) cache['extras' + id]?.forEach(o => o.fit?.()); }
const cache = {}, worn = { tops: null, pants: null, shoes: null, extras: new Set() };
function build(cat, id) { const key = cat + id; if (cache[key]) return cache[key]; const it = ITEMS[cat].find(i => i.id === id), made = it.make(); let o;
  if (cat === 'shoes') { const a = made, b = made.clone(); for (const s of [a, b]) s.scale.setScalar(1.04); B.ftL.add(a); B.ftR.add(b); a.rotation.y = .09; b.rotation.y = -.09; o = [a, b]; }
  else if (cat === 'extras') { B[it.bone].add(made); o = [made]; }
  else { o = made.map(([g, m]) => skinned(g, m)); o.forEach(m => Rb.scene.add(m)); }
  return cache[key] = o; }
function wear(cat, id) {
  if (cat === 'extras') { const it = ITEMS.extras.find(i => i.id === id), on = !worn.extras.has(id); for (const key of ['head', 'ear']) if (on && it[key]) for (const h of ITEMS.extras) if (h[key]) { worn.extras.delete(h.id); cache['extras' + h.id]?.forEach(o => o.visible = false); } worn.extras[on ? 'add' : 'delete'](id); build(cat, id).forEach(o => o.visible = on); const hat = ITEMS.extras.some(h => h.head && worn.extras.has(h.id)); topTape.forEach(t => t.visible = !hat); tuck = +hat; drape(); return; }
  if (worn[cat]) build(cat, worn[cat]).forEach(o => o.visible = false); worn[cat] = id; build(cat, id).forEach(o => o.visible = true);
  if (cat === 'pants') bare.legs.forEach(o => o.visible = !!ITEMS.pants.find(i => i.id === id).short);
  if (cat === 'tops') { bare.torso.forEach((o, i) => o.visible = false); bare.arms.forEach(o => o.visible = id === 'tee' || id === 'jersey'); drape(); }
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
const REST = { hx: 0, hy: -.012, hz: 0, hrx: 0, hry: 0, hrz: 0, wx: .02, wy: 0, wz: 0, cx: -.02, cy: 0, cz: 0, nx: .02, ny: 0, nz: 0, Lx: .04, Lz: .13, Ly: 0, Le: .28, Rx: .04, Rz: .13, Ry: 0, Re: .28, curl: .32, wr: 0, pron: 1.1, flx: .115, fly: 0, flz: 0, fla: .16, flp: 0, frx: -.115, fry: 0, frz: 0, fra: -.16, frp: 0 };
const now = { ...REST }, e3 = new T.Euler(), foot = V(), tipL = V(), tipR = V();
let prevHead = V(), prevVel = V();
function pose(p, dt, rate = 9) {
  const k = 1 - Math.exp(-rate * dt); for (const n in REST) now[n] += ((p[n] ?? REST[n]) - now[n]) * (p.plant && /^f[lr][xyz]$/.test(n) ? 1 : k); // planted feet do not lag, so they do not slide
  const n = now, set = (b, x, y, z, o = 'XYZ') => B[b].quaternion.setFromEuler(e3.set(x, y, z, o));
  B.hips.position.set(n.hx, .95 + n.hy, n.hz); set('hips', n.hrx, n.hry, n.hrz); set('waist', n.wx, n.wy, n.wz); set('chest', n.cx, n.cy, n.cz); set('neck', n.nx * .4, n.ny * .4, n.nz * .4); set('head', n.nx * .6, n.ny * .6, n.nz * .6);
  root.updateMatrixWorld(true);
  for (const [s, d] of [['L', 1], ['R', -1]]) {
    const tg = p['ik' + s];
    if (tg) ik(B['ua' + s], B['fa' + s], L.ua, L.fa, tg, p['pole' + s] || V(d * .7, -1, -.5), false, 1 - Math.exp(-(p.ikRate || 16) * dt));
    else { const kk = 1 - Math.exp(-rate * 1.4 * dt); B['ua' + s].quaternion.slerp(q2.setFromEuler(e3.set(n[s + 'x'], n[s + 'y'] * d, n[s + 'z'] * d, 'XYZ')), kk); B['fa' + s].quaternion.slerp(q2.setFromEuler(e3.set(-n[s + 'e'], 0, 0)), kk); }
    const h = B['ha' + s]; h.quaternion.setFromEuler(e3.set(n.wr, tg && p.grip ? 0 : -d * n.pron, 0)); const c = p.grip ? 1.25 : n.curl; h.fingers.forEach((j, i) => j.forEach((g, m) => g.rotation.x = -(i === 4 ? c * .5 : c * [.7, 1, .8][m] * (1 + (i - 1.5) * .06))));
    const a = s === 'L' ? 'fl' : 'fr'; foot.set(n[a + 'x'], .08 + n[a + 'y'], n[a + 'z']).applyMatrix4(root.matrixWorld);
    const fwd = V(d * .12 + n[a + 'a'] * .4, 0, 1).applyQuaternion(root.quaternion); ik(B['th' + s], B['sh' + s], L.th, L.sh, foot, fwd, true);
    B['ft' + s].parent.getWorldQuaternion(q1).invert(); B['ft' + s].quaternion.copy(q1.multiply(root.getWorldQuaternion(q2)).multiply(q2.setFromEuler(e3.set(n[a + 'p'], n[a + 'a'], 0, 'YXZ'))));
  }
  root.updateMatrixWorld(true);
  const hp = B.head.getWorldPosition(V()), v = hp.clone().sub(prevHead).divideScalar(Math.max(dt, .004)), acc = v.clone().sub(prevVel).divideScalar(Math.max(dt, .004)); prevHead = hp; prevVel = v; flutter(clamp(acc.length() * .1 + Math.abs(v.y) * .8, 0, 3), Math.min(dt, .03));
}
const palm = s => B['ha' + s].localToWorld((s === 'L' ? tipL : tipR).set(0, -.075, .012)).clone();

const Rb = { root, B, ITEMS, worn, wear, build, pose, palm, now, REST, MAT, L, cloth, leather, foam, mesh, cyl, at, box, loft, R, V, canvas, tex, noise, clamp, mix, smooth, scene: null };
window.Rb = Rb;
}
