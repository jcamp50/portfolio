/* Studio: renderer, soft boxes, floor shadow. */
{
const T = THREE, Rb = window.Rb;
function studio(canvas) {
  const r = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: false });
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.02;
  const scene = new T.Scene(), room = new T.Scene();
  const glow = (c, i) => { const m = new T.MeshBasicMaterial({ side: T.DoubleSide }); m.color.set(c).multiplyScalar(i); return m; }, panel = (w, h, x, y, z, c, i) => { const p = new T.Mesh(new T.PlaneGeometry(w, h), glow(c, i)); p.position.set(x, y, z); p.lookAt(0, 1, 0); room.add(p); };
  room.add(new T.Mesh(new T.BoxGeometry(12, 8, 12), glow('#8d8c89', .5))); panel(4, 3, 3.5, 5, 3.5, '#fff6ea', 7); panel(2, 5, -5, 2, 1, '#eaf1ff', 3.2); panel(1.2, 5, 4.5, 2, -4, '#ffffff', 6); panel(6, 1, 0, 3.8, -2, '#fff', 3); panel(8, 8, 0, -3.5, 0, '#6b6a67', .5);
  const pm = new T.PMREMGenerator(r); scene.environment = pm.fromScene(room, .035).texture; pm.dispose();
  const key = new T.DirectionalLight('#fff4e6', 2.1); key.position.set(1.15, 4.1, 2.3); key.target.position.set(0, .9, 0); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); Object.assign(key.shadow.camera, { left: -1.5, right: 1.5, top: 1.6, bottom: -1.5, near: .5, far: 9 }); key.shadow.bias = -.0006; key.shadow.normalBias = .012; key.shadow.radius = 5;
  const rim = new T.DirectionalLight('#dfe8ff', 1.1); rim.position.set(-2.4, 2.6, -2.6);
  const cA = new T.SpotLight('#ff2d1f', 0, 9, .7, .8, 1.2), cB = new T.SpotLight('#3b57ff', 0, 9, .7, .8, 1.2); cA.position.set(2.4, 3, .6); cB.position.set(-2.4, 2.8, .8); for (const c of [cA, cB]) { c.target.position.set(0, 1.1, 0); scene.add(c, c.target); }
  const floor = new T.Mesh(new T.PlaneGeometry(12, 12).rotateX(-Math.PI / 2), new T.ShadowMaterial({ opacity: .3 })); floor.receiveShadow = true;
  const blob = Rb.canvas(256, 256, g => { const q = g.createRadialGradient(128, 128, 8, 128, 128, 126); q.addColorStop(0, 'rgba(0,0,0,.5)'); q.addColorStop(.5, 'rgba(0,0,0,.16)'); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(0, 0, 256, 256); });
  const ao = new T.Mesh(new T.PlaneGeometry(1.25, .9).rotateX(-Math.PI / 2), new T.MeshBasicMaterial({ map: Rb.tex(blob), transparent: true, depthWrite: false })); ao.position.y = .002;
  scene.add(key, key.target, rim, floor, ao, Rb.root); Rb.scene = scene;
  const cam = new T.PerspectiveCamera(26, 1, .1, 30);
  return { r, scene, cam, key, rim, cA, cB, floor, ao };
}
window.studio = studio;
}
