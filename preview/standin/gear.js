/* Things worn over the clothes that are built here rather than draped: the santa hat and the backpack. */
window.Gear = ({ V, mix, clamp, smooth, noise, mesh, cloth, canvas, B, front, armBones }) => {
const T = THREE, PI = Math.PI;
// a grid of points becomes a smooth surface; loop: the columns meet
function sheet(rows, cols, at, { loop, flip, uv = (u, v) => [u, v] } = {}) {
  const P = [], U = [], I = []; for (let i = 0; i <= rows; i++) for (let j = 0; j <= cols; j++) { P.push(...at(j / cols, i / rows).toArray()); U.push(...uv(j / cols, i / rows)); if (i < rows && j < cols) { const a = i * (cols + 1) + j, b = a + 1, c = a + cols + 1, d = c + 1; I.push(...(flip ? [a, d, b, a, c, d] : [a, b, d, a, d, c])); } }
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(P, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(U, 2)); g.setIndex(I); g.computeVertexNormals();
  if (loop) { const N = g.attributes.normal; for (let i = 0; i <= rows; i++) { const a = i * (cols + 1), b = a + cols, v = V(N.getX(a) + N.getX(b), N.getY(a) + N.getY(b), N.getZ(a) + N.getZ(b)).normalize(); N.setXYZ(a, ...v); N.setXYZ(b, ...v); } } return g;
}
function merge(list) { const o = new T.BufferGeometry(), n = list.reduce((s, g) => s + g.attributes.position.count, 0), I = []; for (const [k, c] of [['position', 3], ['normal', 3], ['uv', 2]]) { const a = new Float32Array(n * c); let q = 0; for (const g of list) { a.set(g.attributes[k].array, q); q += g.attributes[k].array.length; } o.setAttribute(k, new T.BufferAttribute(a, c)); } let q = 0; for (const g of list) { const ix = g.index; for (let i = 0; i < (ix ? ix.count : g.attributes.position.count); i++) I.push(q + (ix ? ix.getX(i) : i)); q += g.attributes.position.count; } o.setIndex(I); return o; }
const tube = (pts, r, n = pts.length * 5, k = 7, closed = false) => new T.TubeGeometry(new T.CatmullRomCurve3(pts, closed, 'centripetal'), n, r, k, closed);

/* ---------- fur: the same surface drawn a dozen times, each a little further out and with fewer hairs left ---------- */
let hairs; function fur(g, long, color = '#fbfaf7', rep = [9, 3], layers = 12) {
  if (!hairs) { const N = 128, d = new Uint8Array(N * N * 4); let s = 11; const rnd = () => (s = s * 16807 % 2147483647) / 2147483647; for (let i = 0; i < N * N; i++) { const h = rnd() ** .8 * 255; d.set([h, rnd() * 255, rnd() * 255, 255], i * 4); } hairs = new T.DataTexture(d, N, N); hairs.wrapS = hairs.wrapT = T.RepeatWrapping; hairs.magFilter = T.LinearFilter; hairs.minFilter = T.LinearMipmapLinearFilter; hairs.generateMipmaps = true; hairs.needsUpdate = true; }
  const p = g.attributes.position, m = g.attributes.normal, u = g.attributes.uv, n = p.count, P = new Float32Array(n * layers * 3), M = new Float32Array(n * layers * 3), U = new Float32Array(n * layers * 2), L = new Float32Array(n * layers), I = [], v = V(), w = V();
  for (let l = 0; l < layers; l++) { const f = (l + 1) / layers; for (let i = 0; i < n; i++) { v.fromBufferAttribute(p, i); w.fromBufferAttribute(m, i); const k = noise(v.x * 60, v.y * 60, v.z * 60), a = noise(v.x * 45 + 9, v.y * 45, v.z * 45) - .5, b = noise(v.x * 45, v.y * 45 + 9, v.z * 45) - .5, q = l * n + i; const len = long * (.55 + .8 * k) * f; v.addScaledVector(w, len); v.x += a * long * 1.5 * f * f; v.y += (b * 1.5 - .35) * long * f * f; v.z += (a + b) * long * f * f; P.set([v.x, v.y, v.z], q * 3); M.set([w.x + a * f, w.y + b * f, w.z], q * 3); U.set([u.getX(i) * rep[0], u.getY(i) * rep[1]], q * 2); L[q] = f; } for (let i = 0; i < g.index.count; i++) I.push(g.index.getX(i) + l * n); }
  const o = new T.BufferGeometry(); for (const [k, a, c] of [['position', P, 3], ['normal', M, 3], ['uv', U, 2], ['tip', L, 1]]) o.setAttribute(k, new T.BufferAttribute(a, c)); o.setIndex(I);
  const mat = new T.MeshStandardMaterial({ color, roughness: 1, side: T.DoubleSide }); mat.onBeforeCompile = s => { s.uniforms.hairs = { value: hairs }; s.vertexShader = 'attribute float tip; varying float vTip; varying vec2 vHair;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvTip = tip; vHair = uv;'); s.fragmentShader = 'uniform sampler2D hairs; varying float vTip; varying vec2 vHair;\n' + s.fragmentShader.replace('#include <map_fragment>', 'if ( texture2D( hairs, vHair ).r < vTip * .92 ) discard;\n diffuseColor.rgb *= mix( .66, 1.04, sqrt( vTip ) );').replace('faceDirection = gl_FrontFacing ? 1.0 : - 1.0', 'faceDirection = 1.0'); }; mat.customProgramCacheKey = () => 'fur';
  const under = mesh(g, new T.MeshStandardMaterial({ color: '#dcd9d2', roughness: 1 })), shell = mesh(o, mat); shell.castShadow = false; const q = new T.Group(); q.add(under, shell); return q;
}

/* ---------- santa hat: a long plush cone that folds over to my right ---------- */
function santa() {
  const g = new T.Group(), S = [[0, .168, -.002, .0975, .121], [.001, .205, -.004, .0965, .119], [-.004, .25, -.008, .087, .106], [-.02, .287, -.012, .07, .084], [-.053, .309, -.014, .0545, .062], [-.09, .294, -.012, .047, .051], [-.12, .259, -.008, .039, .043], [-.143, .216, -.004, .032, .036], [-.153, .172, 0, .026, .029], [-.155, .128, .002, .017, .018]];
  const C = new T.CatmullRomCurve3(S.map(s => V(s[0], s[1], s[2])), false, 'centripetal'), rad = u => { const f = u * (S.length - 1), i = Math.min(S.length - 2, f | 0), t = f - i, h = t * t * (3 - 2 * t) * .4 + t * .6; return [mix(S[i][3], S[i + 1][3], h), mix(S[i][4], S[i + 1][4], h)]; }, Z = V(0, 0, 1), side = V(), t = V();
  const at = (a, u) => { const q = C.getPoint(u); C.getTangent(u, t); side.crossVectors(t, Z).normalize(); const [rx, rz] = rad(u), A = a * PI * 2 - PI / 2, c = Math.cos(A), s = Math.sin(A), inner = clamp(-c), bend = smooth(.22, .42, u) * smooth(.95, .6, u);
    // folds gather on the inside of the bend and run on down the tail
    const w = bend * (.006 * Math.sin(u * 62 + s * 2.2) * (inner * .9 + .2) + .0055 * Math.sin(A * 5 + u * 9)) + .004 * (noise(c * 2.2 + 4, u * 9, s * 2.2) - .5) * 2 * smooth(.08, .3, u) - .02 * bend * inner * smooth(.3, .45, u) * smooth(.7, .5, u);
    return q.addScaledVector(side, c * (rx + w)).addScaledVector(Z, s * (rz + w)); };
  const plush = cloth('#c4111f', { rep: [34, 40], bump: 1.5, sheen: 1, rough: .95 }); plush.sheenColor = new T.Color('#ff6a62'); plush.sheenRoughness = .35; plush.side = T.DoubleSide;
  g.add(mesh(sheet(70, 48, at, { loop: true }), plush));
  const band = sheet(10, 64, (u, v) => { const A = u * PI * 2, b = v * PI * 2, x = Math.sin(A), z = Math.cos(A), o = .0095 * Math.cos(b) + .004; return V(x * (.099 + o), .186 + .026 * Math.sin(b), z * (.1225 + o) - .002); }, { loop: true, flip: false });
  g.add(fur(band, .0165, '#fbfaf7', [10, 1.3], 11));
  const ball = new T.SphereGeometry(.0235, 22, 14), pom = fur(ball, .0165, '#fdfcf9', [2.6, 1.5], 11); pom.position.set(-.1555, .098, .002); g.add(pom); return g;
}

/* ---------- backpack ---------- */
function backpack() {
  const g = new T.Group(), bag = new T.Group(), SHOULDER = .235; g.add(bag); // bag space: 0 is the middle of the top edge against my back, -z is away from me
  const nylon = cloth('#19191d', { weave: 'twill', rep: [30, 40], rough: .58, bump: .35, sheen: .25 }), soft = cloth('#17171a', { rep: [18, 24], rough: .85, bump: .8, sheen: .3 }), plain = new T.MeshStandardMaterial({ color: '#0d0d0f', roughness: .55 }), hard = new T.MeshStandardMaterial({ color: '#26262a', roughness: .38 });
  for (const m of [nylon, soft]) m.side = T.DoubleSide;
  // half width and depth by height
  const OUT = [[0, .06, .05], [-.008, .083, .068], [-.03, .108, .086], [-.062, .127, .098], [-.115, .137, .108], [-.2, .144, .119], [-.28, .148, .126], [-.36, .146, .126], [-.44, .139, .12], [-.474, .13, .112], [-.488, .115, .1], [-.492, .09, .08]];
  const prof = y => { let i = 0; while (i < OUT.length - 2 && OUT[i + 1][0] > y) i++; const [a, b] = [OUT[i], OUT[i + 1]], t = clamp((a[0] - y) / (a[0] - b[0])); return [mix(a[1], b[1], t), mix(a[2], b[2], t)]; }, E = .62;
  const surf = (a, y, off = 0) => { const [w, d] = prof(y), s = Math.sin(a), c = Math.cos(a), hd = d / 2; return V(Math.sign(s) * Math.abs(s) ** E * (w + off), y, -hd * 1.04 - Math.sign(c) * Math.abs(c) ** E * (hd + off) - (y < -.06 ? .012 * Math.max(0, c) : 0)); }; // a = 0 looks away from my back
  const aOf = (x, y) => Math.sign(x) * Math.asin(clamp(Math.abs(x) / prof(y)[0], 0, .999) ** (1 / E));
  const crumple = (p, k) => (noise(p.x * 22 + 3, p.y * 26, p.z * 22) - .5) * k + (noise(p.x * 55, p.y * 60 + 7, p.z * 55) - .5) * k * .4;
  const parts = { nylon: [], soft: [], plain: [], hard: [] };
  parts.nylon.push(sheet(44, 56, (u, v) => { const y = -.492 * (v < .12 ? (v / .12) ** 2 * .06 : .06 + (v - .12) / .88 * .94), a = u * PI * 2 - PI, p = surf(a, y); return surf(a, y, crumple(p, .006) * (Math.cos(a) < -.5 ? .2 : 1)); }, { loop: true, flip: true }));
  parts.nylon.push(sheet(1, 40, (u, v) => { const p = surf(u * PI * 2, 0); return p.lerp(V(0, .004, -.026), v); }, { flip: false }), sheet(1, 40, (u, v) => surf(u * PI * 2, -.492).lerp(V(0, -.492, -.05), v), { flip: true }));
  // panels sewn on top: a patch of the surface lifted a little, its edges tucked back in
  const panel = (a0, a1, top, bot, off, k, n = [24, 32]) => sheet(...n, (u, v) => { const e = Math.min(u, 1 - u) * (n[1]) / 1.2, f = Math.min(v, 1 - v) * n[0] / 1.2, h = Math.min(1, e, f), a = mix(a0, a1, u), y = mix(top(u), bot(u), v), p = surf(a, y); return surf(a, y, mix(-.002, off + crumple(p, k), Math.sqrt(h))); }, { flip: true });
  const yoke = u => -.121 - .022 * (2 * u - 1) ** 2;
  parts.nylon.push(panel(-1.22, 1.22, u => -.004 - .012 * (2 * u - 1) ** 2, yoke, .0055, .003), panel(-1.08, 1.08, u => yoke(u) + .012, () => -.452, .004, .011, [32, 32]));
  for (const s of [1, -1]) parts.soft.push(panel(s > 0 ? 1.0 : -2.15, s > 0 ? 2.15 : -1.0, u => -.235 - .07 * (s > 0 ? 1 - u : u), () => -.462, .0045, .007, [20, 24]));
  parts.soft.push(panel(-1.3, 1.3, () => -.446, () => -.486, .0055, .002, [8, 40]), sheet(20, 12, (u, v) => { const x = mix(-.092, .092, u), y = mix(-.03, -.45, v); return V(x, y, .004 + .005 * Math.sin(v * PI * 5) ** 2 * (1 - (2 * u - 1) ** 4) + .002); }, { flip: true })); // padded back
  // zips over the top, with their pulls
  for (const [a, y0] of [[1.72, -.33], [1.36, -.2]]) { const P = []; for (let i = 0; i <= 14; i++) P.push(surf(-a, mix(y0, -.012, i / 14), .002)); for (let i = 1; i < 8; i++) P.push(surf(mix(-a, a, i / 8), -.006, .001).setY(.0035)); for (let i = 14; i >= 0; i--) P.push(surf(a, mix(y0, -.012, i / 14), .002)); parts.plain.push(tube(P, .0032, 150, 6)); for (const [k, q] of [[1, -.075], [1, -.1]]) { const p = surf(a * k, q, .006); parts.plain.push(tube([p, p.clone().add(V(.006, -.012, 0)), p.clone().add(V(.009, -.03, .002)), p.clone().add(V(.006, -.044, .001)), p.clone().add(V(.001, -.03, -.002)), p.clone().add(V(.001, -.01, -.001))], .0017, 26, 5)); parts.hard.push(new T.BoxGeometry(.005, .012, .004).translate(p.x + .002, p.y - .002, p.z)); } }
  // bungee cord, traced from the product photo in its own pixels
  const px = (x, y, o = .0085) => { const X = (x - 303) * .000817, Y = (166 - y) * .000817; return surf(aOf(X, Y), Y, o); };
  const cordTo = l => { const P = []; l.forEach(([x, y], i) => { if (i) { const [a, b] = l[i - 1]; for (const t of [.33, .66]) P.push(px(mix(a, x, t), mix(b, y, t), .0095)); } P.push(px(x, y)); }); parts.plain.push(tube(P, .0021, P.length * 4, 6)); };
  for (const s of [1, -1]) { const f = x => 303 + (x - 303) * s; cordTo([[f(148), 343], [f(275), 414], [f(296), 421], [f(275), 429], [f(158), 450], [f(153), 463], [f(160), 477], [f(280), 529], [f(297), 537], [f(280), 545], [f(184), 581], [f(178), 595], [f(186), 609], [f(280), 660], [f(298), 668], [f(280), 677], [f(205), 716], [f(214), 736]]); parts.hard.push(new T.CylinderGeometry(.004, .004, .004, 14).rotateX(PI / 2).translate(...px(f(148), 343, .008).toArray())); const p = px(f(179), 595, .0115); parts.hard.push(new T.BoxGeometry(.014, .022, .005).rotateY(-s * .5).translate(p.x, p.y, p.z)); const q = px(f(214), 742, .009); parts.hard.push(new T.BoxGeometry(.026, .02, .006).rotateX(.15).translate(q.x, q.y, q.z)); }
  for (const y of [421, 537, 668]) { const p = px(303, y, .0115); parts.hard.push(new T.BoxGeometry(.022, .009, .005).translate(p.x, p.y, p.z)); }
  { const p = px(303, 750, .01), q = (x, y, z) => p.clone().add(V(x, y, z)); parts.plain.push(tube([px(290, 677), px(300, 715, .01), p, q(.006, -.018, -.004), q(0, -.034, -.004), q(-.006, -.018, -.004), p], .0019, 40, 5)); }
  parts.soft.push(tube([V(-.062, -.012, -.03), V(-.05, .016, -.032), V(-.026, .034, -.034), V(0, .039, -.034), V(.026, .034, -.034), V(.05, .016, -.032), V(.062, -.012, -.03)], .0072, 40, 9)); // handle
  const M = { nylon, soft, plain, hard }; for (const k in parts) { const o = mesh(merge(parts[k]), M[k]); o.castShadow = k === 'nylon'; bag.add(o); }
  // the mark on the hood and the name along the bottom share one picture
  const c = canvas(512, 256, () => { }), art = new T.CanvasTexture(c), pen = c.getContext('2d'); art.colorSpace = T.SRGBColorSpace; art.anisotropy = 8; pen.fillStyle = '#c9c9cc'; pen.font = '600 30px Geist, Helvetica, Arial, sans-serif'; pen.letterSpacing = '9px'; pen.fillText('BOREALIS', 8, 240); const im = new Image(); im.onload = () => { pen.drawImage(im, 0, 0, 408, 200); art.needsUpdate = true; }; im.src = 'wear/bag.webp';
  const print = (x0, y0, x1, y1, u, v, o) => sheet(6, 14, (a, b) => px(mix(x0, x1, a), mix(y0, y1, b), o), { flip: true, uv: (a, b) => [mix(u[0], u[1], a) / 512, 1 - mix(v[0], v[1], b) / 256] });
  const mark = mesh(merge([print(352, 229, 254, 279, [0, 408], [0, 200], .0082), print(338, 735, 268, 744, [0, 250], [212, 248], .0075)]), new T.MeshStandardMaterial({ map: art, transparent: true, roughness: .8, polygonOffset: true, polygonOffsetFactor: -2 })); mark.castShadow = false; bag.add(mark);
  // shoulder straps: padded as far as the ribs, then webbing back to the bottom of the bag
  const strapMat = [soft, plain], straps = strapMat.map(m => mesh(new T.BufferGeometry(), m)), idle = strapMat.map(m => mesh(new T.BufferGeometry(), m)); g.add(...straps); bag.add(...idle);
  function ribbon(pts, outs, w, th, n = 46) { const c = new T.CatmullRomCurve3(pts, false, 'centripetal'), o = new T.CatmullRomCurve3(outs.map((q, i) => q.clone().normalize()), false, 'centripetal'), t = V(), s = V(), prof = [[-1, 0], [-1, .7], [-.88, 1], [0, 1.12], [.88, 1], [1, .7], [1, 0], [.88, -.1], [-.88, -.1], [-1, 0]];
    return sheet(n, 9, (u, v) => { const k = prof[Math.round(u * 9)], p = c.getPoint(v), q = o.getPoint(v); c.getTangent(v, t); s.crossVectors(q, t).normalize(); q.crossVectors(t, s).normalize(); const f = Math.min(1, v * n / 2 + .2, (1 - v) * n / 2 + .2); return p.addScaledVector(s, k[0] * w(v)).addScaledVector(q, k[1] * th * f); }, { flip: false }); }
  { const pad = [], web = []; for (const s of [1, -1]) { pad.push(ribbon([V(.058 * s, -.02, .008), V(.06 * s, -.1, .02), V(.068 * s, -.2, .022), V(.09 * s, -.3, .016), V(.118 * s, -.37, .004)], Array(5).fill(V(0, 0, 1)), () => .03, .011)); web.push(ribbon([V(.118 * s, -.365, .008), V(.135 * s, -.41, .004), V(.13 * s, -.455, -.02)], Array(3).fill(V(s * .3, 0, 1)), () => .011, .003, 16)); } [pad, web].forEach((l, i) => { idle[i].geometry = merge(l); }); }
  const home = { p: V(), q: new T.Quaternion() }; let down = 0, floor = null;
  // sit on whatever top I have on
  g.fit = () => {
    const m = front(), a = m.geometry.attributes, p = a.position; if (p.count < 9) return; const si = a.skinIndex, sw = a.skinWeight, arm = i => { let w = 0; for (let k = 0; k < 4; k++) { const b = si.getComponent(i, k); if (armBones.includes(b)) w += sw.getComponent(i, k); } return w; }, near = (x, y, z, r, f, best) => { for (let i = 0; i < p.count; i++) { const X = p.getX(i), Y = p.getY(i), Q = p.getZ(i); if ((x === null || Math.abs(X - x) < r) && (y === null || Math.abs(Y - y) < r) && (z === null || Math.abs(Q - z) < .035) && arm(i) < .5) best = f(best, X, Y, Q); } return best; };
    let back = 0, n = 0; for (let y = 1.1; y < 1.37; y += .06) for (const x of [-.09, 0, .09]) { back += near(x, y, null, .025, (b, X, Y, Q) => Math.min(b, Q), 0); n++; } back = Math.min(-.1, back / n) - .004;
    const hood = near(0, 1.42, null, .05, (b, X, Y, Q) => Math.min(b, Q), 0) < back - .035; home.p.set(0, (hood ? 1.405 : 1.445) - 1.2, back); home.q.setFromEuler(new T.Euler(hood ? .1 : .035, 0, 0)); place();
    const on = v => v.applyQuaternion(home.q).add(home.p), F = (x, y) => near(x, y, null, .016, (b, X, Y, Q) => Math.max(b, Q), .06), pad = [], web = [];
    for (const s of [1, -1]) { const top = x => near(x * s, null, 0, .014, (b, X, Y) => Math.max(b, Y), 1.4) - 1.2, f = (x, y) => V(x * s, y - 1.2, F(x * s, y) + .003), wide = y => near(null, y, 0, .02, (b, X) => Math.max(b, X * s), .1);
      const y1 = top(.082), a1 = f(.092, 1.385), a2 = f(.103, 1.32), a3 = f(.115, 1.25), a4 = f(.128, 1.185); const w = Math.max(wide(1.12), .13);
      pad.push(ribbon([on(V(.058 * s, -.03, -.004)), V(.068 * s, y1 + .001, -.07), V(.079 * s, y1 + .009, -.015), V(.086 * s, mix(y1, a1.y, .35) + .004, mix(-.015, a1.z, .72)), a1, a2, a3, a4], [V(0, .5, -.6), V(0, 1, -.35), V(0, 1, .1), V(0, .75, .65), V(0, .3, 1), V(.1 * s, 0, 1), V(.25 * s, 0, 1), V(.45 * s, 0, 1)], v => mix(.031, .025, smooth(.6, 1, v)), .0105));
      web.push(ribbon([a4.clone().add(V(-.001 * s, .012, .004)), V((w - .012) * s, 1.13 - 1.2, a4.z * .62), V((w + .005) * s, 1.09 - 1.2, 0), V((w - .008) * s, 1.05 - 1.2, back * .75), on(V(.128 * s, -.43, -.03))], [V(.5 * s, 0, 1), V(s, 0, .8), V(s, 0, 0), V(s, 0, -.5), V(s, 0, -.3)], () => .0115, .003, 30)); }
    [pad, web].forEach((l, i) => { straps[i].geometry.dispose(); straps[i].geometry = merge(l); });
  };
  const wp = V(), wq = new T.Quaternion(), fq = new T.Quaternion(), fp = V(), cq = new T.Quaternion();
  function place() { const off = down > .001 && floor; straps.forEach(s => s.visible = !off); idle.forEach(s => s.visible = !!off); if (!off) { bag.position.copy(home.p); bag.quaternion.copy(home.q); return; }
    B.chest.updateWorldMatrix(true, false); floor.updateWorldMatrix(true, false); B.chest.getWorldQuaternion(cq); wp.copy(home.p).applyMatrix4(B.chest.matrixWorld); wq.copy(cq).multiply(home.q); floor.getWorldPosition(fp); floor.getWorldQuaternion(fq); const u = smooth(0, 1, down); wp.lerp(fp, u); wp.y += Math.sin(u * PI) * .1; wq.slerp(fq, u); bag.position.copy(B.chest.worldToLocal(wp)); bag.quaternion.copy(cq.invert()).multiply(wq); }
  // put it on the floor (u = 1) while I sit; spot marks the middle of its top edge
  g.rest = (u, spot) => { if (u === down && !u) return; down = u; floor = spot; place(); };
  return g;
}
return { santa, backpack };
};
