/* Studio: renderer, soft boxes, floor shadow. */
{
const T = THREE, Rb = window.Rb;
/* Same light, less arithmetic. Lights that cannot reach a pixel are skipped, and a pixel whose six spread-out shadow looks agree does not take the other eleven. */
{
  const C = T.ShaderChunk, swap = (k, a, b) => { if (!C[k].includes(a)) console.warn('three.js changed, not optimised:', k); C[k] = C[k].replace(a, b); };
  const facing = '( dot( geometryNormal, directLight.direction ) > 0.0 || dot( geometryClearcoatNormal, directLight.direction ) > 0.0 )', call = 'RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );';
  swap('lights_fragment_begin', 'getSpotLightInfo( spotLight, geometryPosition, directLight );', `if ( spotLight.color == vec3( 0.0 ) ) directLight.visible = false; else getSpotLightInfo( spotLight, geometryPosition, directLight );\n\t\tdirectLight.visible = directLight.visible && ${facing};`);
  swap('lights_fragment_begin', 'getDirectionalLightInfo( directionalLight, directLight );', `getDirectionalLightInfo( directionalLight, directLight );\n\t\tdirectLight.visible = ${facing};`);
  C.lights_fragment_begin = C.lights_fragment_begin.split(call).join('if ( directLight.visible ) ' + call);
  const pcf = C.shadowmap_pars_fragment, from = pcf.indexOf('shadow = (', pcf.indexOf('SHADOWMAP_TYPE_PCF )')), end = pcf.indexOf('( 1.0 / 17.0 );', from) + 15, look = (x, y) => `texture2DCompare( shadowMap, shadowCoord.xy + vec2( ${x}, ${y} ), shadowCoord.z )`;
  if (from < 0 || end < from) console.warn('three.js changed, shadow lookups not optimised'); else {
    const first = [['dx0', 'dy0'], ['dx1', 'dy0'], ['dx0', 'dy1'], ['dx1', 'dy1'], ['dx2', '0.0'], ['dx3', '0.0']], rest = [['0.0', 'dy0'], ['dx2', 'dy2'], ['0.0', 'dy2'], ['dx3', 'dy2'], ['dx0', '0.0'], ['0.0', '0.0'], ['dx1', '0.0'], ['dx2', 'dy3'], ['0.0', 'dy3'], ['dx3', 'dy3'], ['0.0', 'dy1']], sum = l => l.map(q => look(...q)).join(' + ');
    C.shadowmap_pars_fragment = pcf.slice(0, from) + `shadow = ${sum(first)};\n\t\t\tif ( shadow > 0.5 && shadow < 5.5 ) shadow = ( shadow + ${sum(rest)} ) * ( 1.0 / 17.0 ); else shadow *= ( 1.0 / 6.0 );` + pcf.slice(end);
  }
}
function studio(canvas) {
  const r = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: false });
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFShadowMap; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.1;
  const scene = new T.Scene(), room = new T.Scene();
  // a photo studio seen from inside: soft boxes that fade at the rim, dim walls between them so folds and edges read
  const soft = Rb.tex(Rb.canvas(128, 128, g => { const q = g.createRadialGradient(64, 64, 10, 64, 64, 74); q.addColorStop(0, '#fff'); q.addColorStop(.75, '#b5b5b5'); q.addColorStop(1, '#333'); g.fillStyle = q; g.fillRect(0, 0, 128, 128); }));
  const panel = (w, h, x, y, z, c, i) => { const m = new T.MeshBasicMaterial({ map: soft, side: T.DoubleSide }); m.color.set(c).multiplyScalar(i); const p = new T.Mesh(new T.PlaneGeometry(w, h), m); p.position.set(x, y, z); p.lookAt(0, 1, 0); room.add(p); };
  const wall = new T.MeshBasicMaterial({ side: T.BackSide }); wall.color.set('#6d6c69').multiplyScalar(.75); room.add(new T.Mesh(new T.BoxGeometry(12, 8, 12), wall));
  panel(4.4, 3.4, 3.6, 4.6, 3, '#fff3e2', 11); panel(1.6, 6, -5, 2.2, 1.6, '#dfe9ff', 5); panel(1, 6, 4.8, 2, -3.6, '#ffffff', 13); panel(1, 6, -4, 2, -4, '#e6eeff', 9); panel(9, 9, 0, -3.6, 0, '#8b8880', .5);
  const pm = new T.PMREMGenerator(r); scene.environment = pm.fromScene(room, .02).texture; pm.dispose();
  const key = new T.DirectionalLight('#fff4e6', 2.7); key.position.set(1.15, 4.1, 2.3); key.target.position.set(0, .9, 0); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); Object.assign(key.shadow.camera, { left: -2, right: 2, top: 2, bottom: -1.7, near: .5, far: 9 }); key.shadow.bias = -.001; key.shadow.normalBias = .02; key.shadow.radius = 2.5;
  const rim = new T.DirectionalLight('#dfe8ff', 1.6); rim.position.set(-2.4, 2.6, -2.6);
  const cA = new T.SpotLight('#ff2d1f', 0, 9, .7, .8, 1.2), cB = new T.SpotLight('#3b57ff', 0, 9, .7, .8, 1.2); cA.position.set(2.4, 3, .6); cB.position.set(-2.4, 2.8, .8); for (const c of [cA, cB]) { c.target.position.set(0, 1.1, 0); scene.add(c, c.target); }
  // The floor shadow is sharp at the soles and melts away with distance, like under a big soft box. Fully lit floor stops after eight looks.
  const fm = new T.ShadowMaterial({ opacity: .3 }); fm.onBeforeCompile = s => {
    s.fragmentShader = s.fragmentShader.replace('void main() {', `
#if NUM_DIR_LIGHT_SHADOWS > 0
float softFloor() {
  vec3 c = vDirectionalShadowCoord[ 0 ].xyz / vDirectionalShadowCoord[ 0 ].w; if ( c.x < .01 || c.x > .99 || c.y < .01 || c.y > .99 ) return 1.0;
  float turn = 6.2832 * fract( 52.9829189 * fract( dot( gl_FragCoord.xy, vec2( .06711056, .00583715 ) ) ) ), seen = 0.0, gap = 0.0, lit = 0.0; c.z -= .0012;
  for ( int i = 0; i < 8; i ++ ) { float a = float( i ) * 2.39996 + turn, d = unpackRGBAToDepth( texture2D( directionalShadowMap[ 0 ], c.xy + sqrt( ( float( i ) + .5 ) / 8.0 ) * .024 * vec2( cos( a ), sin( a ) ) ) ); if ( d < c.z ) { seen += 1.0; gap += c.z - d; } }
  if ( seen < .5 ) return 1.0; float wide = clamp( gap / seen * 8.5 * .02, .0011, .024 );
  for ( int i = 0; i < 18; i ++ ) { float a = float( i ) * 2.39996 + turn; lit += step( c.z, unpackRGBAToDepth( texture2D( directionalShadowMap[ 0 ], c.xy + sqrt( ( float( i ) + .5 ) / 18.0 ) * wide * vec2( cos( a ), sin( a ) ) ) ) ); }
  return lit / 18.0;
}
#else
float softFloor() { return 1.0; }
#endif
void main() {`).replace('getShadowMask()', 'softFloor()'); };
  const floor = new T.Mesh(new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), fm); floor.scale.set(6.4, 1, 6); floor.receiveShadow = true; // app.js shrinks it to where shadows fall
  // where the soles meet the floor
  const blob = Rb.canvas(128, 128, g => { const q = g.createRadialGradient(64, 64, 4, 64, 64, 63); q.addColorStop(0, 'rgba(0,0,0,.62)'); q.addColorStop(.45, 'rgba(0,0,0,.34)'); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(0, 0, 128, 128); });
  const ao = new T.Group(), up = new T.Vector3(); for (const f of ['ftL', 'ftR']) { const m = new T.Mesh(new T.PlaneGeometry(.23, .46).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ map: Rb.tex(blob), transparent: true, depthWrite: false })); m.position.y = .002; ao.add(m); m.foot = f; }
  Rb.after.push(() => { for (const m of ao.children) { const b = Rb.B[m.foot]; up.set(0, -.08, .06).applyMatrix4(b.matrixWorld); m.position.set(up.x, .002, up.z); const h = Math.max(0, up.y); m.material.opacity = Math.max(0, 1 - h * 5); m.scale.setScalar(1 + h * 2); const e = b.matrixWorld.elements; m.rotation.y = Math.atan2(e[8], e[10]); } });
  scene.add(key, key.target, rim, floor, ao, Rb.root, ...Rb.shell); Rb.scene = scene;
  const cam = new T.PerspectiveCamera(26, 1, .1, 30);
  return { r, scene, cam, key, rim, cA, cB, floor, ao };
}
window.studio = studio;
}
