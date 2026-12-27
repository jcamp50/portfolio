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
  // football shirt: fine upright ribs, broken by a tuck stitch every few rows
  pique: h => { each(h, (x, y) => { const c = Math.floor(x / 8), t = (y + c % 2 * 8) % 16; return Math.sin((x % 8 + .5) / 8 * Math.PI) * 1.1 - (t < 4 ? .8 * Math.sin((t + .5) / 4 * Math.PI) : 0); }); return grain(4, .3, h); },
  // basketball mesh: staggered slots between rounded ridges
  slots: h => { each(h, (x, y) => { const r = Math.floor(y / 16) % 2 * 8, u = ((x + r) % 16 - 8) / 2.6, v = (y % 16 - 8) / 5.2, d = Math.hypot(u, v); return (d < 1 ? -2.6 * (1 - d * d) : 0) + .35 * Math.cos((x + r) / 16 * Math.PI * 2) + .12 * Math.sin((x * 2 + y) / 8 * Math.PI * 2); }); return grain(4, .2, h); },
  // two threads over, two under
  oxford: h => { each(h, (x, y) => { const a = (x >> 3) + (y >> 3) & 1; return a ? Math.sin((x % 8 + .5) / 8 * Math.PI) * .9 : Math.sin((y % 8 + .5) / 8 * Math.PI) * .7; }); return grain(4, .4, h); },
  // fine weave with a raised grid
  ripstop: h => { each(h, (x, y) => (x % 64 < 5 || y % 64 < 5 ? .9 : 0) + ((x >> 2) + (y >> 2) & 1) * .35); return grain(4, .4, h); },
  // pebbled grain: cells with creases between them
  leather: h => { const n = 26, P = Array.from({ length: n * n }, (_, i) => [(i % n + rnd()) * N / n, (Math.floor(i / n) + rnd()) * N / n]), s = N / n; each(h, (x, y) => { let a = 1e9, b = 1e9; const I = Math.floor(x / s), J = Math.floor(y / s); for (let j = -1; j < 2; j++) for (let i = -1; i < 2; i++) { const u = I + i, v = J + j, q = P[(v + n) % n * n + (u + n) % n], X = q[0] + Math.floor(u / n) * N, Y = q[1] + Math.floor(v / n) * N, d = Math.hypot(x - X, y - Y); if (d < a) { b = a; a = d; } else if (d < b) b = d; } return Math.min(1, (b - a) / 4) * 1.6; }); return grain(16, .8, h); }
};
const made = {};
function repeating(d, n) { const t = new T.DataTexture(d, n, n); t.wrapS = t.wrapT = T.RepeatWrapping; t.magFilter = T.LinearFilter; t.minFilter = T.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = 8; t.needsUpdate = true; return t; }
// slope in rgb, height in alpha (half is the average), so threads can be lit and shaded from one picture
function weave(kind) {
  if (made[kind]) return made[kind];
  const h = FABRIC[kind](tile()), d = new Uint8Array(N * N * 4), at = (x, y) => h[(y + N) % N * N + (x + N) % N]; let m = 0, v = 0; for (const a of h) m += a / h.length; for (const a of h) v += (a - m) ** 2 / h.length; v = 5 * Math.sqrt(v);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const a = at(x - 1, y) - at(x + 1, y), b = at(x, y + 1) - at(x, y - 1), l = Math.hypot(a, b, 1), i = ((N - 1 - y) * N + x) * 4; d[i] = (a / l * .5 + .5) * 255; d[i + 1] = (b / l * .5 + .5) * 255; d[i + 2] = (1 / l * .5 + .5) * 255; d[i + 3] = Math.min(255, Math.max(0, ((at(x, y) - m) / v + .5) * 255)); }
  return made[kind] = repeating(d, N);
}
// Yarn that is not all one colour. One wider picture per kind, grey: half leaves the dye as it is.
const YARN = {
  // heather: short light and dark fibres, spun together and knitted in
  heather: (g, S) => { for (let i = 0; i < 15000; i++) { const x = rnd() * S, y = rnd() * S, l = 5 + rnd() * 17, a = (rnd() - .5) * 1.1, c = rnd() < .5 ? 0 : 255; g.strokeStyle = `rgba(${c},${c},${c},${.1 + rnd() * .3})`; g.lineWidth = .8 + rnd() * 1.1; for (const [u, v] of [[0, 0], [S, 0], [-S, 0], [0, S], [0, -S]]) { g.beginPath(); g.moveTo(x + u, y + v); g.lineTo(x + u + Math.sin(a) * l, y + v + Math.cos(a) * l); g.stroke(); } } },
  // marl: pale and dark fibres in soft streaks that follow the rows of the knit
  marl: (g, S) => { g.lineCap = 'round'; for (let i = 0; i < 9000; i++) { const x = rnd() * S, y = rnd() * S, l = 2 + rnd() * 10, c = rnd() < .5 ? 0 : 255; g.strokeStyle = `rgba(${c},${c},${c},${.05 + rnd() * .17})`; g.lineWidth = 1.2 + rnd() * 2; for (const [u, v] of [[0, 0], [S, 0], [-S, 0], [0, S], [0, -S]]) { g.beginPath(); g.moveTo(x + u, y + v); g.lineTo(x + u + l, y + v + (rnd() - .5) * 1.5); g.stroke(); } } },
  // woven cotton: some threads thicker or paler than the next, both ways
  slub: (g, S) => { for (let i = 0; i < 1500; i++) { const x = Math.round(rnd() * S), y = Math.round(rnd() * S), l = 20 + rnd() ** 2 * 190, across = rnd() < .62, c = rnd() < .5 ? 0 : 255; g.fillStyle = `rgba(${c},${c},${c},${.05 + rnd() * .16})`; const w = rnd() < .85 ? 1 : 2; for (const o of [0, -S]) across ? g.fillRect(x + o, y, l, w) : g.fillRect(x, y + o, w, l); } }
};
function yarn(kind) {
  if (made['yarn' + kind]) return made['yarn' + kind]; if (!kind) return made.yarn = repeating(new Uint8Array([128, 128, 128, 255]), 1);
  const S = 512, c = document.createElement('canvas'); c.width = c.height = S; const g = c.getContext('2d', { willReadFrequently: true }); g.fillStyle = '#808080'; g.fillRect(0, 0, S, S); YARN[kind](g, S);
  const d = new Uint8Array(g.getImageData(0, 0, S, S).data.buffer); let m = 0; for (let i = 0; i < d.length; i += 4) m += d[i] / S / S; for (let i = 0; i < d.length; i += 4) d[i] = Math.min(255, Math.max(0, d[i] + 128 - m)); return made['yarn' + kind] = repeating(d, S);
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
legs.bends = { value: new T.Vector4(1e3, 1, 1, 1) }; // the first of the joints between chest and arm, on each side
const STEPS = 3; let sides = null; const bend = by => { sides = by; legs.bends.value.set(by.L[2], by.R[2], 0, STEPS + 1); };
const onArm = b => { const a = legs.arms.value, h = legs.bends.value; return b >= h.x ? Math.min(1, (b - (b >= h.y ? h.y : h.x) + 1) / h.w) : +((b >= a.x && b <= a.y) || (b >= a.z && b <= a.w)); }; // how much a bone counts as arm
// Files know only chest and arm. What is shared between those two moves to the joints in between: three round the shoulder, then one for the sleeve above the elbow and one below.
function spread(I, W) {
  const out = [];
  for (let i = 0; i < W.length; i += 4) for (const s of 'LR') {
    const [ua, fa, first] = sides[s]; let arm = 0, low = 0, all = 0; for (let k = 0; k < 4; k++) { const b = I[i + k], w = W[i + k]; all += w; if (b === ua || b === fa) arm += w; if (b === fa) low += w; }
    if (!arm) continue;
    const t = arm / all * (STEPS + 1), n = Math.min(STEPS, Math.floor(t)), f = t - n; out.length = 0;
    if (n) out.push([first + n - 1, 1 - f]); else for (let k = 0; k < 4; k++) if (W[i + k] && I[i + k] !== ua && I[i + k] !== fa) out.push([I[i + k], (1 - f) * W[i + k] / (all - arm)]);
    if (n < STEPS) out.push([first + n, f]);
    else out.push([first + STEPS, f * (1 - low / arm)], [first + STEPS + 1, f * low / arm]);
    let left = 255; out.sort((a, b) => b[1] - a[1]); for (let k = 3; k >= 0; k--) { const o = out[k], w = !o ? 0 : k ? Math.round(o[1] * 255) : left; I[i + k] = o ? o[0] : 0; W[i + k] = w; left -= w; }
    break;
  }
}
const shape = { value: new T.Vector4(.115, .15, .115, .105) }; // outer and inner half width, front, back
const LEG = { x: .014, grow: .05, len: .42 }, step = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
function lap(p, y) { // the same rule as LAP below, for one point on the front; y is its height on the pattern
  const low = step(1.16, 1, y);
  for (let k = 0; k < 2; k++) { p.applyMatrix4(legs.off.value[k]); const h = -p.y / LEG.len, x = (p.x - (k ? -LEG.x : LEG.x)) * (k ? -1 : 1), u = x / (x > 0 ? shape.value.x : shape.value.y), d = u * u < 1 && h < 1.2 ? Math.max(0, (shape.value.z + LEG.grow * h) * Math.sqrt(1 - u * u) - .2 * (1 - step(-.35, -.05, h)) - p.z) * .8 * low : 0; p.z += d; p.y -= d * .7; p.applyMatrix4(legs.on.value[k]); }
  return p;
}
// Each top was also draped with the arms out to the side, to the front, and up from each of those (raise.py). As an arm goes there, its half of the cloth moves over to those shapes.
const REACH = .26, RAISE = { head: `attribute vec4 up0, up1, up2, up3, upN0, upN1, upN2, upN3; uniform vec4 raised[ 2 ];
#ifdef USE_SKINNING
  vec4 lifted() { return mix( raised[ 1 ], raised[ 0 ], smoothstep( -.07, .07, position.x ) ) * step( .01, dot( upN0.xyz, upN0.xyz ) ); }
#else
  vec4 lifted() { return vec4( 0.0 ); } // on the rack
#endif
float rest( vec4 l ) { return 1.0 - l.x - l.y - l.z - l.w; }\n`, at: `\n{ vec4 l = lifted(); transformed += ( up0.xyz * l.x + up1.xyz * l.y + up2.xyz * l.z + up3.xyz * l.w ) * ${REACH}; }` };
legs.raised = { value: [new T.Vector4(), new T.Vector4()] }; // left and right arm; how much of each shape
const shadow = new T.MeshDepthMaterial({ depthPacking: T.RGBADepthPacking }); // so shadows match
shadow.onBeforeCompile = s => { s.uniforms.raised = legs.raised; s.vertexShader = RAISE.head + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>' + RAISE.at); };
const f1 = x => x.toFixed(4), LAP = `#include <skinning_vertex>
#ifdef USE_SKINNING
  float low = 1.0 - smoothstep( 1.0, 1.16, position.y );
  vec4 onArm = step( armBones.x, skinIndex ) * step( skinIndex, armBones.yyyy ) + step( armBones.z, skinIndex ) * step( skinIndex, armBones.wwww );
  onArm = mix( onArm, min( vec4( 1.0 ), ( skinIndex - mix( bends.xxxx, bends.yyyy, step( bends.y, skinIndex ) ) + 1.0 ) / bends.w ), step( bends.x, skinIndex ) );
  low *= 1.0 - smoothstep( .15, .6, dot( onArm, skinWeight ) ); // sleeves go with the arm, not with the leg
  if ( low > 0.0 ) for ( int k = 0; k < 2; k ++ ) {
    vec3 q = ( legOff[ k ] * vec4( transformed, 1.0 ) ).xyz; float s = k == 0 ? 1.0 : - 1.0, h = - q.y / ${f1(LEG.len)}, x = q.x * s - ${f1(LEG.x)}, u = x / ( x > 0.0 ? legShape.x : legShape.y );
    if ( u * u < 1.0 && h < 1.2 ) { float m = sqrt( 1.0 - u * u ), f = .2 * ( 1.0 - smoothstep( -.35, -.05, h ) );
      float d = position.z > 0.0 ? max( 0.0, ( legShape.z + ${f1(LEG.grow)} * h ) * m - f - q.z ) * .8 * low : - min( .1, max( 0.0, q.z - f + legShape.w * m ) * .8 * low * smoothstep( -.1, .05, h ) );
      d -= sign( d ) * min( abs( d ), .006 ) * smoothstep( .1, .5, - normal.z * sign( position.z ) ); // the turned-in side of a hem stays behind the outside
      q.z += d; q.y -= max( d, 0.0 ) * .7; transformed = ( legOn[ k ] * vec4( q, 1.0 ) ).xyz; }
  }
#endif`;
// weave size is in metres per repeat; the garment file knows how many metres its pattern sheet covers
function fabric({ color = '#fff', map, hold = '#777', seams, kind = 'knit', repeat = .02, depth = .5, rough = .9, sheen = .4, tint = '#ffffff', spec = .35, wear, inside = .4, top, thread = 0, mix = '', mixed = 0, mixRep = .09, print = 0, tile }) {
  const late = !WEAR[wear]?.n;
  const m = new T.MeshPhysicalMaterial({ color, map: map ? pic(map, true, hold, late) : null, normalMap: seams ? pic(seams, false, '#8080ff', late) : flat, roughness: rough, sheen, sheenRoughness: .55, sheenColor: new T.Color(tint), specularIntensity: spec, side: T.DoubleSide });
  const u = { weaveMap: { value: weave(kind) }, weaveRep: { value: 50 }, weaveDepth: { value: depth }, inside: { value: inside }, yarnMap: { value: yarn(mix) }, yarnRep: { value: 10 }, yarnLook: { value: new T.Vector3(thread, mixed, print) } };
  m.onBeforeCompile = s => {
    Object.assign(s.uniforms, u);
    s.vertexShader = 'attribute float ao; varying float vShade;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvShade = ao;');
    if (top) { s.uniforms.legOn = legs.on; s.uniforms.legOff = legs.off; s.uniforms.legShape = shape; s.uniforms.armBones = legs.arms; s.uniforms.bends = legs.bends; s.vertexShader = 'uniform mat4 legOn[ 2 ], legOff[ 2 ]; uniform vec4 legShape, armBones; uniform vec4 bends;\n' + s.vertexShader.replace('#include <skinning_vertex>', LAP);
      s.uniforms.raised = legs.raised; s.vertexShader = RAISE.head + s.vertexShader.replace('vShade = ao;', '{ vec4 l = lifted(); vShade = ao * rest( l ) + up0.w * l.x + up1.w * l.y + up2.w * l.z + up3.w * l.w; }' + RAISE.at).replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n{ vec4 l = lifted(); objectNormal = normalize( objectNormal * rest( l ) + upN0.xyz * l.x + upN1.xyz * l.y + upN2.xyz * l.z + upN3.xyz * l.w ); }'); }
    s.fragmentShader = 'uniform sampler2D weaveMap, yarnMap; uniform float weaveRep, weaveDepth, inside, yarnRep; uniform vec3 yarnLook; varying float vShade;\n' + s.fragmentShader
      // threads catch the dye unevenly and shade each other; a print lies flat on top and hides them
      .replace('#include <map_fragment>', `#include <map_fragment>
        vec4 threads = texture2D( weaveMap, vNormalMapUv * weaveRep ); float bare = 1.0 - yarnLook.z * smoothstep( .4, .6, min( diffuseColor.r, min( diffuseColor.g, diffuseColor.b ) ) );
        diffuseColor.rgb *= max( 0.0, 1.0 + bare * ( ( threads.a - .5 ) * 2.0 * yarnLook.x + ( texture2D( yarnMap, vNormalMapUv * yarnRep ).r - .5 ) * 2.0 * yarnLook.y ) );`)
      // Judge inside from outside by the smooth normal: single triangles turning away at the outline would flicker dark.
      .replace('#include <normal_fragment_begin>', T.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', 'dot( vNormal, vViewPosition ) > - .25 * length( vViewPosition ) ? 1.0 : - 1.0'))
      .replace('#include <normal_fragment_maps>', `vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
        mapN.xy = mapN.xy * normalScale + ( threads.xy * 2.0 - 1.0 ) * weaveDepth * bare;
        normal = normalize( tbn * mapN );`)
      .replace('#include <aomap_fragment>', `float shade = faceDirection > 0.0 ? vShade : max( vShade * inside, .4 ); // the inside shows in deep folds and must not look like a hole
        reflectedLight.indirectDiffuse *= shade; reflectedLight.indirectSpecular *= shade; reflectedLight.directDiffuse *= mix( 1.0, shade, .45 );`);
  };
  if (wear) whenReady(wear, () => { u.weaveRep.value = WEAR[wear].size / repeat; u.yarnRep.value = WEAR[wear].size / mixRep; }); else { u.weaveRep.value = (tile || 1) / repeat; u.yarnRep.value = (tile || 1) / mixRep; if (seams) m.normalMap.wrapS = m.normalMap.wrapT = T.RepeatWrapping; } // tile: metres covered by one repeat of the picture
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
  set('position', P, 3); set('uv', uv, 2, true); set('normal', nr, 4, true); g.attributes.normal.itemSize = 4; set('ao', A, 1); if (!w.rigid) { const I = take(Uint8Array, n * 4).slice(), W = take(Uint8Array, n * 4).slice(); if (sides) spread(I, W); set('skinIndex', I, 4); set('skinWeight', W, 4, true); }
  g.setIndex(new T.BufferAttribute(take(Uint16Array, w.t * 3), 1)); g.computeBoundingSphere(); g.userData.ready = true;
}
function fillUp(g, w) {
  const s = atob(w.data), b = new Uint8Array(s.length), n = w.n; for (let i = 0; i < s.length; i++) b[i] = s.charCodeAt(i); w.data = null;
  for (let i = 0; i < 4; i++) { const a = new Int16Array(b.buffer, i * n * 12, n * 4); g.setAttribute('up' + i, w.far ? new T.BufferAttribute(Float32Array.from(a, (v, k) => v / 32767 * (k % 4 < 3 ? w.far / REACH : 1)), 4) : new T.BufferAttribute(a, 4, true)); g.setAttribute('upN' + i, new T.BufferAttribute(new Int8Array(b.buffer, i * n * 12 + n * 8, n * 4), 4, true)); }
}
const script = (id, f) => { const s = document.createElement('script'); s.src = `wear/${id}.js`; s.onload = f; after(() => document.head.append(s)); };
// Returns a geometry straight away; it fills in when its file arrives.
function garment(id) {
  if (geos[id]) return geos[id];
  const g = geos[id] = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(9), 3)); g.boundingSphere = new T.Sphere(new T.Vector3(0, 1, 0), 1);
  const go = () => { fill(g, WEAR[id]); (waiting[id] || []).forEach(f => f()); delete waiting[id]; };
  WEAR[id] ? go() : script(id, go);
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
const settled = o => !(o.material?.userData.pics) || o.geometry.userData.ready === true && (!o.userData.tuck || o.userData.tuck.userData.ready) && o.material.userData.pics.every(t => t.userData.ready);
const raise = id => { const g = garment(id); if (!g.userData.raise) { g.userData.raise = 1; whenReady(id, () => script(id + '_up', () => { fillUp(g, WEAR[id + '_up']); g.userData.raise = 2; })); } return g; };
Object.assign(WEAR, { legs, shadow, raise, bend, onArm, lap, settled, garment, shoe, fabric, whenReady, weave });
}
