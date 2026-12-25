/* Set pieces: loads the modelled furniture and gear in set/, and gives it wood, steel, rubber and cloth.
   Props.node(scene, name) hands back a group at once; its parts drop in when the file arrives. Made by preview/tools/props. */
{
const T = THREE, Rb = window.Rb, SET = window.SET = window.SET || {}, SCENES = ['desk', 'music', 'closet', 'gym', 'court', 'pitch'];

/* ---------- small repeating surfaces: x and y tilt in red and green, smudges in blue ---------- */
const N = 256, HILLS = {
  grain: h => { layer(h, 2, .5); layer(h, 4, .8); layer(h, 8, .6); },
  knurl: h => { for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) h[y * N + x] = 2.6 * Math.min(Math.abs((x + y) % 32 / 16 - 1), Math.abs((x - y + N) % 32 / 16 - 1)) ** .8; },
  weave: h => { for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = x >> 3, j = y >> 3, over = (i + j) % 4 < 2, u = (x % 8) / 8 - .5, v = (y % 8) / 8 - .5; h[y * N + x] = (over ? 1.6 - u * u * 5 : .8 - v * v * 5) * 1.3; } layer(h, 4, .5); },
  pebble: h => { const p = Array.from({ length: 420 }, () => [Math.random() * N, Math.random() * N]); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { let a = 99, b = 99; for (const q of p) { let X = Math.abs(x - q[0]), Y = Math.abs(y - q[1]); if (X > N / 2) X = N - X; if (Y > N / 2) Y = N - Y; const d = X * X + Y * Y; if (d < a) { b = a; a = d; } else if (d < b) b = d; } h[y * N + x] = Math.min(1, (Math.sqrt(b) - Math.sqrt(a)) / 5) * 3; } }
};
function layer(h, cell, amp) { const n = N / cell, g = Float32Array.from({ length: n * n }, Math.random), f = v => v * v * (3 - 2 * v); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const i = x / cell | 0, j = y / cell | 0, u = f(x / cell - i), v = f(y / cell - j), q = (a, b) => g[(b % n) * n + a % n]; h[y * N + x] += amp * ((q(i, j) * (1 - u) + q(i + 1, j) * u) * (1 - v) + (q(i, j + 1) * (1 - u) + q(i + 1, j + 1) * u) * v); } }
const tiles = {};
function tile(kind, size) {
  if (tiles[kind]) return tiles[kind];
  const h = new Float32Array(N * N), s = new Float32Array(N * N), d = new Uint8Array(N * N * 4), at = (x, y) => h[(y + N) % N * N + (x + N) % N]; HILLS[kind](h); layer(s, 32, .6); layer(s, 8, .4);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const a = at(x - 1, y) - at(x + 1, y), b = at(x, y - 1) - at(x, y + 1), l = Math.hypot(a, b, 1), i = (y * N + x) * 4; d[i] = (a / l * .5 + .5) * 255; d[i + 1] = (b / l * .5 + .5) * 255; d[i + 2] = s[y * N + x] * 255; d[i + 3] = 255; }
  const t = new T.DataTexture(d, N, N); t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.repeat.set(1 / size, 1 / size); t.needsUpdate = true; return tiles[kind] = t;
}

/* ---------- materials: colour, roughness, metal and contact shading ride on the corners, so one material covers a whole scene ---------- */
const pics = {}; let waiting = 0;
function pic(file, srgb = true, wrap) { if (pics[file]) return pics[file]; const c = document.createElement('canvas'); c.width = c.height = 1; const g = c.getContext('2d'); g.fillStyle = srgb ? '#8b8b88' : '#8080ff'; g.fillRect(0, 0, 1, 1); const t = pics[file] = new T.Texture(c), img = new Image(); t.anisotropy = 8; if (srgb) t.colorSpace = T.SRGBColorSpace; if (wrap) t.wrapS = t.wrapT = wrap; t.needsUpdate = true; waiting++;
  img.onload = () => { t.dispose(); t.image = img; t.needsUpdate = true; URL.revokeObjectURL(img.src); finish(); }; img.onerror = finish; fetch('set/' + file).then(q => q.arrayBuffer()).then(b => { img.src = URL.createObjectURL(new Blob([b], { type: 'image/webp' })); }).catch(finish); return t; }
function surface(kind, size, depth = 1, opts = {}) {
  const m = new T.MeshStandardMaterial({ normalMap: tile(kind, size), ...opts });
  m.onBeforeCompile = s => {
    s.vertexShader = 'attribute vec4 tint, ao; varying vec4 vTint; varying vec3 vAo;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvTint = vec4( pow( tint.rgb, vec3( 2.2 ) ), tint.a ); vAo = ao.xyz;');
    s.fragmentShader = 'varying vec4 vTint; varying vec3 vAo;\n' + s.fragmentShader
      .replace('#include <map_fragment>', '#include <map_fragment>\nvec3 skin = texture2D( normalMap, vNormalMapUv ).xyz; diffuseColor.rgb *= vTint.rgb;')
      .replace('#include <roughnessmap_fragment>', `float roughnessFactor = clamp( vTint.a * ( 1.0 + ( skin.b - .5 ) * .3 * ( .2 + vAo.y ) )${opts.map ? ' * ( 1.25 - .6 * sampledDiffuseColor.g )' : ''}, .04, 1.0 );`)
      .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = vAo.x;')
      .replace('#include <normal_fragment_maps>', `normal = normalize( tbn * vec3( ( skin.xy * 2.0 - 1.0 ) * vAo.y * ${depth.toFixed(2)}, 1.0 ) );`)
      .replace('#include <aomap_fragment>', 'reflectedLight.indirectDiffuse *= vAo.z; reflectedLight.indirectSpecular *= vAo.z; reflectedLight.directDiffuse *= mix( 1.0, vAo.z, .4 ); reflectedLight.directSpecular *= vAo.z;');
  };
  m.customProgramCacheKey = () => 'set' + kind + !!opts.map + depth; return m;
}
const make = {
  paint: () => surface('grain', .07, 1.5), knurl: () => surface('knurl', .02, 1), cushion: () => surface('weave', .045, 1.4), pebble: () => surface('pebble', .06, 1),
  wood: () => { const t = pic('oak.webp', true, T.MirroredRepeatWrapping); t.repeat.set(1 / 1.3, 1 / .65); return surface('grain', .05, .5, { map: t }); },
  label: () => surface('grain', .05, 1, { map: pic('labels.webp') }),
  glass: () => new T.MeshPhysicalMaterial({ color: '#e8f1ee', roughness: .06, transparent: true, opacity: .2, depthWrite: false, side: T.DoubleSide }),
  frost: () => surface('grain', .05, .6, { transparent: true, opacity: .46, depthWrite: false }), // milky plastic
  net: () => { const n = 128, w = 5, c = Rb.canvas(n, n, g => { g.fillStyle = 'rgba(240,240,234,0)'; g.clearRect(0, 0, n, n); const line = (c, w) => { g.strokeStyle = c; g.lineWidth = w; g.beginPath(); g.moveTo(n / 2, 0); g.lineTo(n / 2, n); g.moveTo(0, n / 2); g.lineTo(n, n / 2); g.stroke(); }; line('#b9bab2', w + 1.5); line('#f6f5ef', w - 1); g.fillStyle = '#f6f5ef'; g.beginPath(); g.arc(n / 2, n / 2, w * 1.05, 0, 7); g.fill(); }), t = Rb.tex(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(1 / .1, 1 / .1); t.premultiplyAlpha = false; return new T.MeshBasicMaterial({ map: t, color: '#c9ccc4', transparent: true, depthWrite: false, alphaTest: .03, side: T.DoubleSide }); }, // cord this thin needs no light of its own
  mesh: () => { const c = Rb.canvas(64, 64, g => { g.fillStyle = 'rgba(24,25,27,.55)'; g.fillRect(0, 0, 64, 64); g.strokeStyle = '#1d1e20'; g.lineWidth = 7; for (let i = 0; i <= 64; i += 16) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 64); g.moveTo(0, i); g.lineTo(64, i); g.stroke(); } }), t = Rb.tex(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(50, 50); return new T.MeshStandardMaterial({ map: t, transparent: true, roughness: .8, side: T.DoubleSide }); }
};
const mats = {}, material = k => mats[k] ??= make[k]();

/* ---------- geometry ---------- */
const asked = {}, shapes = {};
function unpack(id) {
  const { parts, data } = SET[id], s = atob(data), b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); SET[id].data = null;
  for (const h of parts) { let o = h.at; const take = (C, k) => { const a = new C(b.buffer, o, k); o += k * C.BYTES_PER_ELEMENT; return a; }, n = h.n, p = take(Uint16Array, n * 3), u = take(Uint16Array, n * 2), P = new Float32Array(n * 3), U = new Float32Array(n * 2), g = new T.BufferGeometry();
    for (let i = 0; i < n; i++) { for (let k = 0; k < 3; k++) P[i * 3 + k] = h.lo[k] + p[i * 3 + k] / 65535 * (h.hi[k] - h.lo[k]); for (let k = 0; k < 2; k++) U[i * 2 + k] = h.u0[k] + u[i * 2 + k] / 65535 * (h.u1[k] - h.u0[k]); }
    g.setAttribute('position', new T.BufferAttribute(P, 3)); g.setAttribute('uv', new T.BufferAttribute(U, 2)); g.setAttribute('normal', new T.BufferAttribute(take(Int8Array, n * 4), 4, true)); g.setAttribute('tint', new T.BufferAttribute(take(Uint8Array, n * 4), 4, true)); g.setAttribute('ao', new T.BufferAttribute(take(Uint8Array, n * 4), 4, true)); g.setIndex(new T.BufferAttribute(take(Uint16Array, h.t * 3), 1)); g.computeBoundingSphere();
    ((shapes[id] ??= {})[h.node] ??= []).push([g, h.mat]); }
  for (const [name, into] of asked[id] || []) fill(id, name, into); delete asked[id];
}
function fill(id, name, into) { for (const [g, k] of shapes[id][name] || []) { const o = new T.Mesh(g, material(k)); o.castShadow = k !== 'glass' && k !== 'net'; o.receiveShadow = true; if (k === 'glass' || k === 'frost') o.renderOrder = 1; into.add(o); } }
function node(id, name, into = new T.Group()) { if (shapes[id]) fill(id, name, into); else (asked[id] ??= []).push([name, into]); return into; }
/* The headphones that live on the speaker. Origin at the head joint, cups at the ears; the band slides up for a cap or a beanie. */
Rb.cans = () => { const g = node('music', 'cans'), band = node('music', 'band'); band.position.y = .185; g.add(band); g.fit = () => band.scale.setScalar(1).setY(Rb.worn.extras.has('beanie') || Rb.worn.extras.has('santa') ? 1.62 : Rb.worn.extras.has('cap') ? 1.24 : 1); g.fit(); return g; };
const later = [], Props = window.Props = { node, material, pic, tile, done: false, ball: (name, o) => new T.MeshPhysicalMaterial({ map: pic(name + '.webp'), normalMap: pic(name + '_n.webp', false), ...o }), ready: f => Props.done ? f() : later.push(f) };
function finish() { if (--waiting) return; Props.done = true; later.forEach(f => f()); }
waiting += SCENES.length; for (const id of SCENES) { const s = document.createElement('script'); s.src = `set/${id}.js`; s.onload = () => { unpack(id); finish(); }; s.onerror = finish; document.head.append(s); }
}
