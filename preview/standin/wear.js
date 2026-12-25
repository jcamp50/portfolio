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
  fleece: h => { grain(2, .7, h); grain(4, .8, h); grain(16, .5, h); return h; },
  // jersey cloth with rows of small holes
  mesh: h => { each(h, (x, y) => { const r = Math.floor(y / 16) % 2 * 8, d = Math.hypot((x + r) % 16 - 8, (y % 16 - 8) * .8); return d < 4 ? -1.6 * (1 - d / 4) : 0; }); return grain(4, .25, h); },
  // two threads over, two under
  oxford: h => { each(h, (x, y) => { const a = (x >> 3) + (y >> 3) & 1; return a ? Math.sin((x % 8 + .5) / 8 * Math.PI) * .9 : Math.sin((y % 8 + .5) / 8 * Math.PI) * .7; }); return grain(4, .4, h); },
  // fine weave with a raised grid
  ripstop: h => { each(h, (x, y) => (x % 64 < 5 || y % 64 < 5 ? .9 : 0) + ((x >> 2) + (y >> 2) & 1) * .35); return grain(4, .4, h); },
  // pebbled grain: cells with creases between them
  leather: h => { const n = 26, P = Array.from({ length: n * n }, (_, i) => [(i % n + rnd()) * N / n, (Math.floor(i / n) + rnd()) * N / n]), s = N / n; each(h, (x, y) => { let a = 1e9, b = 1e9; const I = Math.floor(x / s), J = Math.floor(y / s); for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const u = I + i, v = J + j, q = P[(v + n) % n * n + (u + n) % n], X = q[0] + Math.floor(u / n) * N, Y = q[1] + Math.floor(v / n) * N, d = Math.hypot(x - X, y - Y); if (d < a) { b = a; a = d; } else if (d < b) b = d; } return Math.min(1, (b - a) / 4) * 1.6; }); return grain(16, .8, h); }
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
// The rest of the closet downloads once the page itself is up.
const after = f => document.readyState === 'complete' ? f() : addEventListener('load', f, { once: true });
const pics = {};
// A plain colour stands in until the picture arrives, so nothing flashes black.
function pic(file, srgb, hold = '#8080ff', late) {
  if (pics[file]) return pics[file];
  const c = document.createElement('canvas'); c.width = c.height = 1; const g = c.getContext('2d'); g.fillStyle = hold; g.fillRect(0, 0, 1, 1);
  const t = pics[file] = new T.Texture(c), img = new Image(); t.anisotropy = 8; if (srgb) t.colorSpace = T.SRGBColorSpace; t.needsUpdate = true;
  img.onload = () => { t.dispose(); t.image = img; t.needsUpdate = true; t.userData.ready = true; URL.revokeObjectURL(img.src); }; const go = () => fetch('wear/' + file).then(q => q.arrayBuffer()).then(b => { img.src = URL.createObjectURL(new Blob([b], { type: 'image/webp' })); }); late ? after(go) : go(); return t;
}
// Shirt hems lie over the thighs. In each thigh bone's own space the leg is a soft oval; cloth in front of it stays in front, cloth behind stays behind.
const legs = { on: { value: [new T.Matrix4(), new T.Matrix4()] }, off: { value: [new T.Matrix4(), new T.Matrix4()] } };
legs.arms = { value: new T.Vector4() }; // first and last bone of each arm
const shape = { value: new T.Vector4(.115, .15, .115, .105) }; // outer and inner half width, front, back
const LEG = { x: .014, grow: .05, len: .42 }, step = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
function lap(p, y) { // the same rule as LAP below, for one point on the front; y is its height on the pattern
  const low = step(1.16, 1, y);
  for (let k = 0; k < 2; k++) { p.applyMatrix4(legs.off.value[k]); const h = -p.y / LEG.len, x = (p.x - (k ? -LEG.x : LEG.x)) * (k ? -1 : 1), u = x / (x > 0 ? shape.value.x : shape.value.y), d = u * u < 1 && h < 1.2 ? Math.max(0, (shape.value.z + LEG.grow * h) * Math.sqrt(1 - u * u) - .2 * (1 - step(-.35, -.05, h)) - p.z) * .8 * low : 0; p.z += d; p.y -= d * .7; p.applyMatrix4(legs.on.value[k]); }
  return p;
}
const f1 = x => x.toFixed(4), LAP = `#include <skinning_vertex>
#ifdef USE_SKINNING
  float low = 1.0 - smoothstep( 1.0, 1.16, position.y );
  vec4 onArm = step( armBones.x, skinIndex ) * step( skinIndex, armBones.yyyy ) + step( armBones.z, skinIndex ) * step( skinIndex, armBones.wwww );
  low *= 1.0 - smoothstep( .15, .6, dot( onArm, skinWeight ) ); // sleeves go with the arm, not with the leg
  if ( low > 0.0 ) for ( int k = 0; k < 2; k ++ ) {
    vec3 q = ( legOff[ k ] * vec4( transformed, 1.0 ) ).xyz; float s = k == 0 ? 1.0 : - 1.0, h = - q.y / ${f1(LEG.len)}, x = q.x * s - ${f1(LEG.x)}, u = x / ( x > 0.0 ? legShape.x : legShape.y );
    if ( u * u < 1.0 && h < 1.2 ) { float m = sqrt( 1.0 - u * u ), f = .2 * ( 1.0 - smoothstep( -.35, -.05, h ) );
      float d = position.z > 0.0 ? max( 0.0, ( legShape.z + ${f1(LEG.grow)} * h ) * m - f - q.z ) * .8 * low : - min( .1, max( 0.0, q.z - f + legShape.w * m ) * .8 * low * smoothstep( -.1, .05, h ) );
      q.z += d; q.y -= max( d, 0.0 ) * .7; transformed = ( legOn[ k ] * vec4( q, 1.0 ) ).xyz; }
  }
#endif`;
// weave size is in metres per repeat; the garment file knows how many metres its pattern sheet covers
function fabric({ color = '#fff', map, hold = '#777', seams, kind = 'knit', repeat = .02, depth = .5, rough = .9, sheen = .4, tint = '#ffffff', spec = .35, wear, inside = .4, top }) {
  const late = !WEAR[wear]?.n;
  const m = new T.MeshPhysicalMaterial({ color, map: map ? pic(map, true, hold, late) : null, normalMap: seams ? pic(seams, false, '#8080ff', late) : flat, roughness: rough, sheen, sheenRoughness: .55, sheenColor: new T.Color(tint), specularIntensity: spec, side: T.DoubleSide });
  const u = { weaveMap: { value: weave(kind) }, weaveRep: { value: 50 }, weaveDepth: { value: depth }, inside: { value: inside } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = 'attribute float ao; varying float vShade;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvShade = ao;');
    if (top) { s.uniforms.legOn = legs.on; s.uniforms.legOff = legs.off; s.uniforms.legShape = shape; s.uniforms.armBones = legs.arms; s.vertexShader = 'uniform mat4 legOn[ 2 ], legOff[ 2 ]; uniform vec4 legShape, armBones;\n' + s.vertexShader.replace('#include <skinning_vertex>', LAP); }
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
  m.userData.pics = [m.map, seams && m.normalMap].filter(Boolean);
  m.customProgramCacheKey = () => top ? 'fabric top' : 'fabric';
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
  set('position', P, 3); set('uv', uv, 2, true); set('normal', nr, 4, true); g.attributes.normal.itemSize = 4; set('ao', A, 1); if (!w.rigid) { set('skinIndex', take(Uint8Array, n * 4), 4); set('skinWeight', take(Uint8Array, n * 4), 4, true); }
  g.setIndex(new T.BufferAttribute(take(Uint16Array, w.t * 3), 1)); g.computeBoundingSphere(); g.userData.ready = true;
}
// Returns a geometry straight away; it fills in when its file arrives.
function garment(id) {
  if (geos[id]) return geos[id];
  const g = geos[id] = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(9), 3)); g.boundingSphere = new T.Sphere(new T.Vector3(0, 1, 0), 1);
  const go = () => { fill(g, WEAR[id]); (waiting[id] || []).forEach(f => f()); delete waiting[id]; };
  if (WEAR[id]) go(); else { const s = document.createElement('script'); s.src = `wear/${id}.js`; s.onload = go; after(() => document.head.append(s)); }
  return g;
}
// Shoes are made as a right foot; the left one is its mirror image, with the tongue label turned back to read properly.
function mirror(src, w) {
  const g = src.clone(), p = g.attributes.position.array, n = g.attributes.normal.array, uv = g.attributes.uv.array, ix = g.index.array, c = w.tongue[2] * 65535;
  for (let i = 0; i < w.n; i++) { p[i * 3] *= -1; n[i * 4] *= -1; } for (let i = w.tongue[0]; i < w.tongue[1]; i++) if (uv[i * 2 + 1] < .21 * 65535 && uv[i * 2] < .25 * 65535) uv[i * 2] = 2 * c - uv[i * 2];
  for (const [a, b, m] of w.flips || []) for (let i = a; i < b; i++) uv[i * 2] = 2 * m * 65535 - uv[i * 2]; // badges on the sides too
  for (let i = 0; i < ix.length; i += 3) { const t = ix[i]; ix[i] = ix[i + 1]; ix[i + 1] = t; } g.computeBoundingSphere(); return g;
}
function shoe(id, opts = {}) {
  const m = fabric({ map: id + '.webp', seams: id + '_n.webp', wear: id, kind: 'fleece', repeat: .02, depth: .12, sheen: 0, spec: .5, inside: .8, ...opts });
  m.roughnessMap = m.metalnessMap = pic(id + '_orm.webp', false, '#00d000', !WEAR[id]?.n); m.roughness = 1; m.metalness = 1;
  const R = new T.Mesh(garment(id), m), L = new T.Mesh(new T.BufferGeometry(), m); L.geometry.setAttribute('position', new T.BufferAttribute(new Float32Array(9), 3));
  for (const o of [L, R]) o.castShadow = o.receiveShadow = true;
  whenReady(id, () => { const g = mirror(R.geometry, WEAR[id]); for (const k in g.attributes) L.geometry.setAttribute(k, g.attributes[k]); L.geometry.setIndex(g.index); L.geometry.boundingSphere = g.boundingSphere; L.geometry.userData.ready = true; }); return [L, R];
}
const whenReady = (id, f) => garment(id).userData.ready ? f() : (waiting[id] = waiting[id] || []).push(f);
// True once a piece has its real shape and pictures (anything that is not a loaded garment always has).
const settled = o => !(o.material?.userData.pics) || o.geometry.userData.ready === true && o.material.userData.pics.every(t => t.userData.ready);
Object.assign(WEAR, { legs, lap, settled, garment, shoe, fabric, whenReady, weave });
}
