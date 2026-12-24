/* Real garments: loads the draped meshes in wear/, binds them to the skeleton and gives them fabric. */
{
const T = THREE, WEAR = window.WEAR = window.WEAR || {};
const N = 256, tile = () => new Float32Array(N * N);

/* ---------- fabric close up: small repeating normal maps, drawn once ---------- */
let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
const grain = (cell, amp, h) => { const n = N / cell, g = Array.from({ length: n * n }, rnd), f = v => v * v * (3 - 2 * v); for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const X = x / cell, Y = y / cell, i = X | 0, j = Y | 0, u = f(X - i), v = f(Y - j), q = (a, b) => g[(b % n) * n + a % n]; h[y * N + x] += amp * ((q(i, j) * (1 - u) + q(i + 1, j) * u) * (1 - v) + (q(i, j + 1) * (1 - u) + q(i + 1, j + 1) * u) * v - .5); } return h; };
const each = (h, f) => { for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) h[y * N + x] += f(x, y); return h; };
const FABRIC = {
  // columns of interlocking V stitches
  knit: h => { each(h, (x, y) => { const u = x % 16 / 16, v = ((y + (u < .5 ? u : 1 - u) * 14) % 12.8) / 12.8, leg = Math.abs(u * 2 % 1 - .5) * 2; return (1 - leg ** 2.4) * (.5 + .5 * Math.sin(v * Math.PI)); }); return grain(4, .35, h); },
  rib: h => { each(h, x => Math.sin(x / N * Math.PI * 2 * 16) * 1.5); return grain(4, .3, h); },
  // steep diagonal cords crossed by the weft, with slubs
  twill: h => { each(h, (x, y) => { const q = ((x + y) % 16) / 16; return Math.sin(q * Math.PI) * .9 + ((y % 8) < 4 ? .12 : 0); }); grain(4, .5, h); return grain(32, .5, h); },
  fleece: h => { grain(2, .7, h); grain(4, .8, h); grain(16, .5, h); return h; }
};
const made = {};
function weave(kind) {
  if (made[kind]) return made[kind];
  const h = FABRIC[kind](tile()), c = document.createElement('canvas'); c.width = c.height = N; const g = c.getContext('2d'), d = g.createImageData(N, N), at = (x, y) => h[(y + N) % N * N + (x + N) % N];
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const a = at(x - 1, y) - at(x + 1, y), b = at(x, y + 1) - at(x, y - 1), l = Math.hypot(a, b, 1), i = (y * N + x) * 4; d.data[i] = (a / l * .5 + .5) * 255; d.data[i + 1] = (b / l * .5 + .5) * 255; d.data[i + 2] = (1 / l * .5 + .5) * 255; d.data[i + 3] = 255; }
  g.putImageData(d, 0, 0); const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.anisotropy = 8; return made[kind] = t;
}

/* ---------- material ---------- */
const flat = new T.DataTexture(new Uint8Array([128, 128, 255, 255]), 1, 1); flat.needsUpdate = true;
const loader = new T.TextureLoader(), pics = {};
const pic = (file, srgb) => pics[file] || (pics[file] = loader.load('wear/' + file, t => { t.anisotropy = 8; if (srgb) t.colorSpace = T.SRGBColorSpace; }));
// weave size is in metres per repeat; the garment file knows how many metres its pattern sheet covers
function fabric({ color = '#fff', map, seams, kind = 'knit', repeat = .02, depth = .5, rough = .9, sheen = .4, tint = '#ffffff', spec = .35, wear, inside = .4 }) {
  const m = new T.MeshPhysicalMaterial({ color, map: map ? pic(map, true) : null, normalMap: seams ? pic(seams) : flat, roughness: rough, sheen, sheenRoughness: .55, sheenColor: new T.Color(tint), specularIntensity: spec, side: T.DoubleSide });
  const u = { weaveMap: { value: weave(kind) }, weaveRep: { value: 50 }, weaveDepth: { value: depth }, inside: { value: inside } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = 'attribute float ao; varying float vShade;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvShade = ao;');
    s.fragmentShader = 'uniform sampler2D weaveMap; uniform float weaveRep, weaveDepth, inside; varying float vShade;\n' + s.fragmentShader
      // Judge inside from outside by the smooth normal: single triangles turning away at the outline would flicker dark.
      .replace('#include <normal_fragment_begin>', T.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', 'dot( vNormal, vViewPosition ) > - .25 * length( vViewPosition ) ? 1.0 : - 1.0'))
      .replace('#include <normal_fragment_maps>', `vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
        mapN.xy = mapN.xy * normalScale + ( texture2D( weaveMap, vNormalMapUv * weaveRep ).xy * 2.0 - 1.0 ) * weaveDepth;
        normal = normalize( tbn * mapN );`)
      .replace('#include <aomap_fragment>', `float shade = vShade * ( faceDirection > 0.0 ? 1.0 : inside );
        reflectedLight.indirectDiffuse *= shade; reflectedLight.indirectSpecular *= shade; reflectedLight.directDiffuse *= mix( 1.0, shade, .45 );`);
  };
  if (wear) whenReady(wear, () => { u.weaveRep.value = WEAR[wear].size / repeat; });
  m.customProgramCacheKey = () => 'fabric';
  return m;
}

/* ---------- geometry ---------- */
const geos = {}, waiting = {};
function fill(g, w) {
  const s = atob(w.data), b = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); w.data = null;
  const n = w.n; let o = 0; const take = (C, k) => { const a = new C(b.buffer, o, k); o += k * C.BYTES_PER_ELEMENT; return a; };
  const p = take(Uint16Array, n * 3), P = new Float32Array(n * 3), uv = take(Uint16Array, n * 2), q = take(Int8Array, n * 4), A = new Float32Array(n);
  for (let i = 0; i < n; i++) { for (let k = 0; k < 3; k++) P[i * 3 + k] = w.lo[k] + p[i * 3 + k] / 65535 * (w.hi[k] - w.lo[k]); A[i] = q[i * 4 + 3] / 127; }
  const set = (k, a, c, u) => g.setAttribute(k, new T.BufferAttribute(a, c, u)), nr = new Int8Array(n * 4); for (let i = 0; i < n; i++) for (let k = 0; k < 3; k++) nr[i * 4 + k] = q[i * 4 + k];
  set('position', P, 3); set('uv', uv, 2, true); set('normal', nr, 4, true); g.attributes.normal.itemSize = 4; set('ao', A, 1); set('skinIndex', take(Uint8Array, n * 4), 4); set('skinWeight', take(Uint8Array, n * 4), 4, true);
  g.setIndex(new T.BufferAttribute(take(Uint16Array, w.t * 3), 1)); g.computeBoundingSphere(); g.userData.ready = true;
}
// Returns a geometry straight away; it fills in when its file arrives.
function garment(id) {
  if (geos[id]) return geos[id];
  const g = geos[id] = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(9), 3)); g.boundingSphere = new T.Sphere(new T.Vector3(0, 1, 0), 1);
  const go = () => { fill(g, WEAR[id]); (waiting[id] || []).forEach(f => f()); delete waiting[id]; };
  if (WEAR[id]) go(); else { const s = document.createElement('script'); s.src = `wear/${id}.js`; s.onload = go; document.head.append(s); }
  return g;
}
const whenReady = (id, f) => garment(id).userData.ready ? f() : (waiting[id] = waiting[id] || []).push(f);
Object.assign(WEAR, { garment, fabric, whenReady, weave });
}
