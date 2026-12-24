/* Studio: renderer, soft boxes, floor shadow. */
{
const T = THREE, Rb = window.Rb;
function studio(canvas) {
  const r = new T.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: false });
  r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap; r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.1;
  const scene = new T.Scene(), room = new T.Scene();
  // a photo studio seen from inside: soft boxes that fade at the rim, dim walls between them so folds and edges read
  const soft = Rb.tex(Rb.canvas(128, 128, g => { const q = g.createRadialGradient(64, 64, 10, 64, 64, 74); q.addColorStop(0, '#fff'); q.addColorStop(.75, '#b5b5b5'); q.addColorStop(1, '#333'); g.fillStyle = q; g.fillRect(0, 0, 128, 128); }));
  const panel = (w, h, x, y, z, c, i) => { const m = new T.MeshBasicMaterial({ map: soft, side: T.DoubleSide }); m.color.set(c).multiplyScalar(i); const p = new T.Mesh(new T.PlaneGeometry(w, h), m); p.position.set(x, y, z); p.lookAt(0, 1, 0); room.add(p); };
  const wall = new T.MeshBasicMaterial({ side: T.BackSide }); wall.color.set('#6d6c69').multiplyScalar(.75); room.add(new T.Mesh(new T.BoxGeometry(12, 8, 12), wall));
  panel(4.4, 3.4, 3.6, 4.6, 3, '#fff3e2', 11); panel(1.6, 6, -5, 2.2, 1.6, '#dfe9ff', 5); panel(1, 6, 4.8, 2, -3.6, '#ffffff', 13); panel(1, 6, -4, 2, -4, '#e6eeff', 9); panel(9, 9, 0, -3.6, 0, '#8b8880', .5);
  const pm = new T.PMREMGenerator(r); scene.environment = pm.fromScene(room, .02).texture; pm.dispose();
  const key = new T.DirectionalLight('#fff4e6', 2.7); key.position.set(1.15, 4.1, 2.3); key.target.position.set(0, .9, 0); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); Object.assign(key.shadow.camera, { left: -2, right: 2, top: 2, bottom: -1.7, near: .5, far: 9 }); key.shadow.bias = -.0006; key.shadow.normalBias = .012; key.shadow.radius = 5;
  const rim = new T.DirectionalLight('#dfe8ff', 1.6); rim.position.set(-2.4, 2.6, -2.6);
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
