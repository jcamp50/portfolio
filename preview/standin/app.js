{
const T = THREE, { R, V, cloth, foam, mesh, cyl, at, clamp, mix, smooth } = Rb, $ = i => document.getElementById(i), calm = matchMedia('(prefers-reduced-motion: reduce)').matches, body = document.body, cv = $('c');
let S; try { S = studio(cv); } catch (e) { $('gl').hidden = false; throw e; }
const { r, scene, cam } = S, names = { tops: 'Tops', pants: 'Pants', shoes: 'Shoes', extras: 'Extras' };
Rb.wear('tops', 'tee'); Rb.wear('pants', 'wide'); Rb.wear('shoes', 'low'); Rb.wear('extras', 'chain');

/* sections drive the backdrop, the framing and what the robot is doing */
const MODES = { // sx, sy: shift in fractions of the screen, d: camera distance, h: look height
  top: { bg: '#bfbeba', sx: 0, d: 4.35, h: .95, m: { d: 5.2, sy: .07 } }, fit: { bg: '#cfcdc8', sx: .1, d: 4.55, h: .95, m: { d: 7.6, sy: .23 } },
  sound: { bg: '#131315', night: 1, sx: -.16, d: 4.9, h: .95, m: { d: 7.9, sy: .23 } }, carry: { bg: '#b0b1ae', sx: .17, d: 5.5, h: 1.12, m: { d: 9, sy: .23 } },
  balance: { bg: '#2f4a34', night: 1, sx: -.17, d: 5.4, h: 1.02, m: { d: 8.4, sy: .23 } }, learn: { bg: '#dbd9d3', sx: .15, d: 3.7, h: 1.12, m: { d: 6.2, sy: .22 } } };
let mode = 'top', W, H, phone, seen = true; const view = { sx: 0, sy: 0, d: 4.3, h: .93 };
const secs = [...document.querySelectorAll('[data-m]')], links = [...document.querySelectorAll('header a')];
function enter(m) { if (m === mode) return; mode = m; const c = MODES[m]; body.style.setProperty('--bg', c.bg); body.classList.toggle('night', !!c.night); body.classList.toggle('hero', m === 'top'); links.forEach(a => a.classList.toggle('on', a.hash === '#' + m)); if (m !== 'sound') quiet(); if (m !== 'learn') endRec(); $('word').style.opacity = m === 'top' ? 1 : 0; cv.classList.toggle('hot', m === 'top' || m === 'fit'); }
function onScroll() { const y = innerHeight * (phone ? .62 : .5); let m = 'top'; for (const s of secs) if (s.getBoundingClientRect().top < y) m = s.dataset.m; enter(m); seen = document.querySelector('.solid').getBoundingClientRect().top > 0; document.querySelector('header').classList.toggle('off', document.querySelector('.solid').getBoundingClientRect().top < 50); if (mode === 'top') $('word').style.transform = `translateY(${-scrollY * .35}px)`; }
addEventListener('scroll', onScroll, { passive: true });
function size() { W = innerWidth; H = cv.clientHeight; phone = W <= 820; r.setPixelRatio(Math.min(devicePixelRatio, phone ? 2 : 1.75)); r.setSize(W, H, false); cam.aspect = W / H; onScroll(); }
addEventListener('resize', size);

/* pointer: look at it, turn it, guide its hand */
const ptr = { x: 0, y: 0, on: false }; let spin = 0, spinT = 0, drag = null;
const ray = new T.Raycaster(), pl = new T.Plane(), hitP = V();
function onPlane(z) { ray.setFromCamera(new T.Vector2(ptr.x, ptr.y), cam); pl.set(V(0, 0, 1), -z); return ray.ray.intersectPlane(pl, hitP) ? hitP.clone() : null; }
addEventListener('pointermove', e => { ptr.x = e.clientX / W * 2 - 1; ptr.y = 1 - e.clientY / H * 2; ptr.on = e.pointerType === 'mouse' || !!drag; if (drag && (mode === 'top' || mode === 'fit')) { spinT = drag.s + (e.clientX - drag.x) * .009; } });
cv.addEventListener('pointerdown', e => { ptr.x = e.clientX / W * 2 - 1; ptr.y = 1 - e.clientY / H * 2; drag = { x: e.clientX, s: spinT }; ptr.on = true; if (mode === 'balance') shove(ptr.x > 0 ? -1 : 1); if (mode === 'learn') hold = true; });
for (const n of ['pointerup', 'pointercancel']) addEventListener(n, () => { drag = null; hold = false; });

/* ---------- fit ---------- */
let cat = 'tops', strike = 0, busy = false; const thumbs = {};
$('tabs').innerHTML = Object.keys(names).map(k => `<button role="tab" data-c="${k}" aria-selected="${k === cat}">${names[k]}</button>`).join('');
$('tabs').onclick = e => { const b = e.target.closest('button'); if (!b) return; cat = b.dataset.c;[...$('tabs').children].forEach(x => x.setAttribute('aria-selected', x === b)); rack(); };
const isOn = (c, id) => c === 'extras' ? Rb.worn.extras.has(id) : Rb.worn[c] === id;
function rack() { $('items').innerHTML = Rb.ITEMS[cat].map(i => `<button data-i="${i.id}" aria-pressed="${isOn(cat, i.id)}">${thumbs[i.id] ? `<img src="${thumbs[i.id]}" alt="">` : '<i></i>'}${i.name}</button>`).join(''); }
$('items').onclick = e => { const b = e.target.closest('button'); if (!b) return; Rb.wear(cat, b.dataset.i); strike = .6;[...$('items').children].forEach(x => x.setAttribute('aria-pressed', isOn(cat, x.dataset.i))); };
$('rand').onclick = () => { for (const c of ['tops', 'pants', 'shoes']) { const o = Rb.ITEMS[c].filter(i => i.id !== Rb.worn[c]); Rb.wear(c, o[Math.random() * o.length | 0].id); } for (const i of Rb.ITEMS.extras) if (Rb.worn.extras.has(i.id)) Rb.wear('extras', i.id); for (const i of Rb.ITEMS.extras) if (Math.random() < .34) Rb.wear('extras', i.id); strike = 1; spinT += Math.PI * 2; rack(); };
// product shots of each piece, taken one per frame
const TS = new T.Scene(), tc = new T.PerspectiveCamera(22, 1, .05, 20), queue = Object.keys(names).flatMap(c => Rb.ITEMS[c].map(i => [c, i])); TS.environment = scene.environment; { const k = new T.DirectionalLight('#fff', 1.6); k.position.set(1, 2, 2); TS.add(k); }
const TQ = 220, tcv = document.createElement('canvas'); tcv.width = tcv.height = TQ;
function thumb() { const [c, i] = queue.shift(), g = new T.Group();
  if (c === 'tops' || c === 'pants') Rb.build(c, i.id).forEach((o, n) => { if (Rb.worn[c] !== i.id) o.visible = false; g.add(new T.Mesh(o.geometry, o.material)); });
  else { const o = Rb.build(c, i.id); if (!isOn(c, i.id)) o.forEach(x => x.visible = false); o[0].fit?.(); const k = o[0].clone(); k.visible = true; k.position.set(0, 0, 0); if (c === 'shoes') { k.rotation.y = 1.15; const j = k.clone(); j.position.set(.09, 0, -.12); g.add(j); } g.add(k); }
  TS.add(g); g.rotation.y = c === 'shoes' ? 0 : i.id === 'cap' ? .7 : .28; g.updateMatrixWorld(true); const bx = new T.Box3().setFromObject(g), m = bx.getCenter(V()), s = bx.getSize(V()), q = Math.max(s.x, s.y) * .56 + s.z * .2; tc.position.set(m.x, m.y + q * (c === 'shoes' ? 1.6 : .35), m.z + q / Math.tan(.192)); tc.lookAt(m); tc.updateMatrixWorld();
  r.setRenderTarget(null); const pr = r.getPixelRatio(); r.setPixelRatio(1); r.setSize(TQ, TQ, false); r.render(TS, tc); const x = tcv.getContext('2d'); x.clearRect(0, 0, TQ, TQ); x.drawImage(cv, 0, 0); thumbs[i.id] = tcv.toDataURL(); r.setPixelRatio(pr); r.setSize(W, H, false); TS.remove(g); if (c === cat || !queue.length) rack(); }
// photo
const PIC = document.createElement('canvas'); PIC.width = 1080; PIC.height = 1350; let picURL = '', prev = null;
$('snap').onclick = () => { if (busy) return; busy = true; strike = 2.2; spinT = Math.round(spinT / (Math.PI * 2)) * Math.PI * 2 + .22; const b = $('snap'); let n = 3; b.textContent = n; const t = setInterval(() => { if (--n) return b.textContent = n; clearInterval(t); b.textContent = 'Take the photo'; shoot(); busy = false; }, 550); };
function shoot() { const pr = r.getPixelRatio(), g = PIC.getContext('2d'); r.setPixelRatio(1); r.setSize(1080, 1350, false); cam.clearViewOffset(); cam.aspect = .8; cam.position.set(0, 1.2, 4.75); cam.lookAt(0, .87, 0); cam.updateProjectionMatrix(); cam.updateMatrixWorld(); r.render(scene, cam);
  const k = g.createLinearGradient(0, 0, 0, 1350); k.addColorStop(0, '#d6d4cf'); k.addColorStop(1, '#b9b7b1'); g.fillStyle = k; g.fillRect(0, 0, 1080, 1350); g.fillStyle = '#f4f3ef'; g.font = '700 268px Geist, Helvetica, Arial, sans-serif'; g.textAlign = 'center'; g.letterSpacing = '-16px'; g.fillText('Stand-in', 532, 330); g.letterSpacing = '0px'; g.drawImage(cv, 0, 0);
  g.fillStyle = '#141414'; g.textAlign = 'left'; g.font = '500 25px Geist, Helvetica, Arial, sans-serif'; const L = wearing(); L.forEach((s, i) => g.fillText(s, 44, 1306 - (L.length - 1 - i) * 34)); g.textAlign = 'right'; g.fillText(new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' }), 1036, 1306);
  r.setPixelRatio(pr); size(); picURL = PIC.toDataURL('image/jpeg', .9); $('pic').src = picURL; $('wearing').textContent = 'Wearing: ' + L.join('. ') + '.'; $('sr').textContent = 'Preview version: nothing gets emailed yet.'; if (!calm) $('flash').animate([{ opacity: 1 }, { opacity: 0 }], 420); $('shot').showModal(); }
const wearing = () => [...['tops', 'pants', 'shoes'].map(c => Rb.ITEMS[c].find(i => i.id === Rb.worn[c]).name), ...Rb.ITEMS.extras.filter(i => Rb.worn.extras.has(i.id)).map(i => i.name)];
$('shx').onclick = () => $('shot').close(); $('shot').onclick = e => { if (e.target === $('shot')) $('shot').close(); };
$('send').onsubmit = e => { e.preventDefault(); $('sr').textContent = `Thanks, ${$('sn').value.trim()}. In the real version this lands in Jordan's inbox. Nothing was sent just now.`; $('send').reset(); };
window.claude?.use?.('downloads').then(d => { if (!d) return; $('save').hidden = false; $('save').onclick = async () => { try { const b = await new Promise(q => PIC.toBlob(q, 'image/jpeg', .92)); await d.save({ filename: 'stand-in-fit.jpg', data: b }); } catch { $('sr').textContent = 'The photo was not saved.'; } }; }).catch(() => { });

/* ---------- sound ---------- */
const ic = p => `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="${p ? 'M6 4h4v16H6zM14 4h4v16h-4z' : 'M6 3.5v17l14-8.5z'}"/></svg>`, esc = s => s.replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const art = (s, i) => { const [a, b] = s.col, q = [`<circle cx="23" cy="26" r="13" fill="${b}"/>`, `<path d="M0 30q12-10 23 0t23 0v16H0z" fill="${b}"/>`, `<path d="M10 46L30 0h9L19 46z" fill="${b}"/>`, `<path d="M8 8h13v30H8zM25 18h13v20H25z" fill="${b}"/>`, `<circle cx="16" cy="23" r="10" fill="${b}"/><circle cx="31" cy="23" r="10" fill="none" stroke="${b}" stroke-width="3"/>`, `<path d="M9 9l28 28M37 9L9 37" stroke="${b}" stroke-width="7"/>`]; return `<svg class="art" viewBox="0 0 46 46" aria-hidden="true"><path d="M0 0h46v46H0z" fill="${a}"/>${q[i % 6]}</svg>`; };
let list = [...Mv.SONGS];
function songs() { $('songs').innerHTML = list.map((s, i) => { const on = Mv.song === s; return `<li><button data-s="${i}" aria-label="${on ? 'Pause' : 'Play'} ${esc(s.t)} by ${esc(s.a)}">${art(s, s.d === 'joy' ? 5 : i % 5)}<span><b>${esc(s.t)}</b>${esc(s.a)}</span><span>${s.n}</span>${ic(on)}<em></em></button></li>`; }).join(''); }
$('songs').onclick = e => { const b = e.target.closest('button'); if (!b) return; const s = list[b.dataset.s]; Mv.song === s ? Mv.stop() : Mv.play(s); songs(); $('songs').children[b.dataset.s].firstChild.focus({ preventScroll: true }); };
function quiet() { if (Mv.song) { Mv.stop(); songs(); } }
$('rec').onsubmit = e => { e.preventDefault(); const t = $('rs').value.trim(), a = $('ra').value.trim() || 'Artist unknown'; if (!t) return; const s = { ...Mv.EXTRA, t, a, bpm: 104 + (t.length * 7 + a.length * 3) % 28 }; list = [...Mv.SONGS, s]; Mv.play(s); songs(); $('rm').textContent = 'It approves. Not saved in this preview.'; $('rec').reset(); };

/* ---------- carry ---------- */
const bar = new T.Group(); scene.add(bar); { bar.add(cyl(.0135, 1.5, Rb.MAT.metal, 'x')); for (const k of [1, -1]) { bar.add(at(cyl(.024, .4, Rb.MAT.metal, 'x'), .95 * k, 0, 0)); bar.add(at(cyl(.036, .03, Rb.MAT.metal, 'x'), .755 * k, 0, 0)); } }
const plates = new T.Group(); bar.add(plates); const PLT = [[100, .225, .046, '#1a1a1b'], [45, .225, .036, '#8d1a16'], [25, .18, .03, '#1a1a1b'], [10, .13, .024, '#1a1a1b'], [5, .1, .02, '#1a1a1b']], pmat = {};
const plateGeo = (rad, w) => { const p = [[.026, -w / 2], [.06, -w / 2], [.068, -w * .28], [rad * .8, -w * .28], [rad * .86, -w / 2], [rad - .006, -w / 2], [rad, -w / 2 + .006], [rad, w / 2 - .006], [rad - .006, w / 2], [rad * .86, w / 2], [rad * .8, w * .28], [.068, w * .28], [.06, w / 2], [.026, w / 2]]; return new T.LatheGeometry(p.map(q => new T.Vector2(...q)), 72).rotateZ(Math.PI / 2); };
let lbs = 135, phase = 0, reps = 0, failT = 0;
function load(v) { lbs = v; plates.clear(); let side = (v - 45) / 2, x = .775; for (const [w, rad, th, c] of PLT) while (side >= w - .01) { side -= w; pmat[c] ??= new T.MeshStandardMaterial({ color: c, roughness: .6, side: T.DoubleSide }); for (const k of [1, -1]) plates.add(mesh(PLT.g?.[w] ?? ((PLT.g ??= {})[w] = plateGeo(rad, th)), pmat[c], (x + th / 2) * k, 0, 0)); x += th + .002; } $('lb').textContent = v; reps = 0; failT = 0; phase = 0; $('reps').textContent = 0; }
$('w').oninput = e => load(+e.target.value); load(135);
let words = {}; const say = (id, t) => { if (words[id] !== t) { words[id] = t; $(id).textContent = t; } };
function carry(dt, t) { const h = clamp((lbs - 45) / 450), over = lbs > 495, sp = mix(.62, .17, h ** .8); let u;
  if (over) { failT += dt; const c = failT % 5; u = c < 3.2 ? .3 * smooth(0, 2.4, c) + Math.sin(t * 34) * .006 : mix(.3, 0, smooth(3.2, 3.9, c)); say('spd', 'Not really'); say('stat', c < 3.2 ? 'Trying' : 'Politely declining'); }
  else { const o = phase; if (!calm || true) phase += dt * sp; if (Math.floor(phase) > Math.floor(o)) $('reps').textContent = ++reps; const c = phase % 1, stick = h * .55; u = c < .62 ? (c < .08 ? 0 : smooth(.08, mix(.4, .6, h), c) - Math.sin(Math.PI * smooth(.2, .5, c)) * .14 * stick) : 1 - smooth(.66, .94, c); say('spd', (sp * 1.35).toFixed(2) + ' m/s'); say('stat', lbs < 100 ? 'Bored' : lbs < 230 ? 'Comfortable' : lbs < 370 ? 'Concentrating' : 'Sweating, somehow'); }
  const shake = Math.sin(t * 41) * .004 * h * (u > .1 && u < .95 ? 1 : 0), dip = Math.max(0, .16 - u) / .16, y = mix(1.36, 1.985, clamp(u)) + shake - dip * .02, z = mix(.2, .035, smooth(.05, .6, u));
  return { barY: y, barZ: z, ikL: V(.3, y - .012, z - .02), ikR: V(-.3, y - .012, z - .02), poleL: V(.55, -.75, .35), poleR: V(-.55, -.75, .35), grip: true, ikRate: 40, hy: -.015 - dip * .07 - h * .02, wx: -.05 - u * .02, cx: -.08 - .06 * (1 - u), nx: -.12 + .1 * u, hx: shake, flx: .17, frx: -.17, fla: .3, fra: -.3, hz: -.02 }; }

/* ---------- balance ---------- */
const ico = new T.IcosahedronGeometry(1, 0).attributes.position, FN = []; { const vs = []; for (let i = 0; i < ico.count; i++) { const v = V().fromBufferAttribute(ico, i); if (!vs.some(q => q.distanceTo(v) < .01)) vs.push(v); } vs.forEach(v => FN.push([v, 1.0, 1])); for (let i = 0; i < ico.count; i += 3) FN.push([V().fromBufferAttribute(ico, i).add(V().fromBufferAttribute(ico, i + 1)).add(V().fromBufferAttribute(ico, i + 2)).normalize(), .9738, 0]); }
const ballTex = Rb.tex(Rb.canvas(768, 384, (g, w, h) => { const d = g.createImageData(w, h), p = V(); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const a = x / w * Math.PI * 2, b = y / h * Math.PI; p.set(-Math.cos(a) * Math.sin(b), Math.cos(b), Math.sin(a) * Math.sin(b)); let m = -9, n = -9, k = 0; for (const [v, D, P] of FN) { const q = p.dot(v) / D; if (q > m) { n = m; m = q; k = P; } else if (q > n) n = q; } const s = smooth(.004, .016, m - n), c = (k ? 24 : 238) * (k ? 1 : mix(.42, 1, s)), i = (y * w + x) * 4; d.data[i] = c; d.data[i + 1] = c; d.data[i + 2] = c * (k ? 1.05 : .98); d.data[i + 3] = 255; } g.putImageData(d, 0, 0); }));
const ball = mesh(new T.SphereGeometry(.11, 48, 32), new T.MeshPhysicalMaterial({ map: ballTex, roughness: .4, clearcoat: .3 })); scene.add(ball);
const FLOOR = .11, G = 6.2, seg = { a: V(-.13, .36, .36), v: V(), t: 0, T: .9, side: -1, live: true }; let touches = 0, best = 0, off = 0, offV = 0, lean = 0, heat = 0, kick = 0, kside = -1;
function launch(from) { const wild = Math.min(1.6, Math.abs(off) * 7 + heat * .22), side = Math.random() < .3 + wild * .1 ? -seg.side : seg.side, to = V(side * .13 + off * .8 + (Math.random() - .5) * .16 * wild, .3 + Math.random() * .08, .37 + (Math.random() - .5) * .1 * wild), TT = .82 + Math.random() * .2 + wild * .12; seg.a.copy(from); seg.T = TT; seg.t = 0; seg.side = side; seg.to = to; seg.v.set((to.x - from.x) / TT, (to.y - from.y) / TT + G * TT / 2, (to.z - from.z) / TT); seg.live = true; }
launch(seg.a.clone());
function shove(d) { offV += d * (1.15 + Math.random() * .5); heat += 1.15; $('bst').textContent = heat > 3 ? 'Okay, that was a lot' : 'It noticed'; }
$('shove').onclick = () => shove(Math.random() < .5 ? -1 : 1);
let bounce = 0;
function balance(dt, t) { heat = Math.max(0, heat - dt * .55); offV += (-off * 34 - offV * 6.5) * dt; off += offV * dt; seg.t += dt; kick = Math.max(0, kick - dt * 3.4); const p = ball.position;
  if (seg.live) { p.set(seg.a.x + seg.v.x * seg.t, seg.a.y + seg.v.y * seg.t - G * seg.t * seg.t / 2, seg.a.z + seg.v.z * seg.t); ball.rotation.x += dt * 5; ball.rotation.z += dt * seg.v.x * 4;
    if (seg.t >= seg.T) { if (heat > 3.1) { seg.live = false; bounce = -2.4; best = Math.max(best, touches); touches = 0; $('tch').textContent = 0; $('bst').textContent = `Dropped it. Best ${best}`; } else { kick = 1; kside = seg.side; touches++; best = Math.max(best, touches); $('tch').textContent = touches; if (heat < .4) $('bst').textContent = `Best ${best}`; launch(p.clone()); } } }
  else { bounce -= 9 * dt; p.y += bounce * dt; p.z += dt * .35; ball.rotation.x += dt * 6; if (p.y < FLOOR) { p.y = FLOOR; bounce = Math.abs(bounce) * .62; } if (p.z > 1.15) { seg.side = -1; launch(V(-.1, 1.5, .5)); } }
  const left = seg.T - seg.t, s = kick > .35 ? kside : seg.side, want = seg.live ? smooth(.46, .05, left) : 0, up = Math.max(want, kick > .35 ? smooth(.35, 1, kick) : 0), tx = kick > .35 ? p.x : seg.to.x, ty = (seg.to?.y ?? .3) - .175, F = s > 0 ? 'fl' : 'fr', O = s > 0 ? 'fr' : 'fl', q = {};
  q[F + 'x'] = mix(s * .13, tx - s * .01, up); q[F + 'y'] = up * (ty + kick * .05); q[F + 'z'] = mix(-.02, .235, up); q[F + 'p'] = -up * .12; q[O + 'x'] = -s * .085 + off * .9; q[O + 'y'] = Math.min(.05, Math.abs(offV) * .035); 
  return { ...q, rate: 20, hx: -s * .05 * (.4 + up * .6) + off * .55, hy: -.05 - Math.abs(off) * .2, hz: -.03 * up, wz: -off * 1.5 + s * .05 * up, cz: -off * 1.3, wx: .06 + up * .04, cx: .05, nx: clamp((1.25 - p.y) * .42, -.25, .5), ny: clamp((p.x - off) * .7, -.4, .4), Lz: .62 + clamp(off * 3 + up * .12, -.3, 1), Rz: .62 + clamp(-off * 3 + up * .12, -.3, 1), Lx: -.2, Rx: -.2, Le: .75, Re: .75, curl: .25 }; }

/* ---------- learn ---------- */
const PZ = .36, wave = Array.from({ length: 150 }, (_, i) => { const a = i / 150 * Math.PI * 2; return V(-.42 + Math.sin(a * 3) * .13, 1.52 + Math.sin(a) * .06, .3); });
let clip = wave, head = 0, recd = null, hold = false, learnt = 1, aim = V(-.4, 1.3, PZ), hz = 0; const trailN = 420, trail = new T.Mesh(new T.BufferGeometry(), new T.MeshBasicMaterial({ color: '#cf1d16' })), puck = mesh(new T.SphereGeometry(.016, 24, 16), new T.MeshBasicMaterial({ color: '#cf1d16' })); puck.castShadow = false; scene.add(trail, puck);
const path = p => { trail.geometry.dispose(); const q = p.filter((v, i) => i % 5 === 0); trail.geometry = q.length > 3 ? new T.TubeGeometry(new T.CatmullRomCurve3(q, p === clip), Math.min(240, q.length * 5), .0035, 6, p === clip) : new T.BufferGeometry(); }; path(clip);
function endRec() { if (!recd) return; const p = recd; recd = null; cv.classList.remove('rec'); $('recb').textContent = 'Record a move'; if (p.length > 40) { const s = p.map((_, i) => { const m = V(); let n = 0; for (let k = -5; k <= 5; k++) { const q = p[i + k]; if (q) { m.add(q); n++; } } return m.divideScalar(n); }), a = s[0], z = s[s.length - 1]; for (let i = 1; i < 28; i++) s.push(z.clone().lerp(a, smooth(0, 28, i))); clip = s; head = 0; learnt++; $('mv').textContent = learnt; $('lst').textContent = 'Got it. That is your move now.'; } else $('lst').textContent = 'Too short to learn from. Try a longer move.'; path(clip); }
$('recb').onclick = () => { if (recd) return endRec(); recd = []; hz = 0; cv.classList.add('rec'); $('recb').textContent = 'Stop'; $('lst').textContent = phone ? 'Drag on the robot to move its hand.' : 'Move your cursor. It follows your hand for six seconds.'; };
$('clr').onclick = () => { recd = null; cv.classList.remove('rec'); $('recb').textContent = 'Record a move'; clip = wave; head = 0; path(clip); $('lst').textContent = 'Back to the wave it already knows.'; };
function learn(dt) { let g; if (recd) { const q = ptr.on && (hold || !phone) ? onPlane(PZ) : null; if (q) { q.x = clamp(q.x, -.75, .35); q.y = clamp(q.y, .75, 1.95); aim.lerp(q, 1 - Math.exp(-14 * dt)); hz += dt * 60; while (hz >= 1) { recd.push(aim.clone()); hz--; } if (recd.length % 6 < 2) path(recd); if (recd.length >= 360) endRec(); } g = aim; } else { head = (head + dt * (calm && clip === wave ? 0 : 60)) % clip.length; const i = Math.floor(head); g = clip[i].clone().lerp(clip[(i + 1) % clip.length], head - i); aim.lerp(g, 1 - Math.exp(-12 * dt)); g = aim; }
  puck.position.copy(g); const m = g.clone(); m.y -= .02; return { ikR: m, poleR: V(-.6, -1, -.3), ikRate: 22, cy: clamp((g.x + .3) * .3, -.2, .25), wy: clamp((g.x + .3) * .15, -.1, .12), cz: -clamp((g.y - 1.3) * .12, -.06, .1), nx: clamp((1.62 - g.y) * .5, -.25, .35), ny: clamp(g.x * .8, -.5, .3), curl: .3, Lx: .02 }; }

/* ---------- loop ---------- */
function idle(t) { const a = calm ? 0 : 1, s = Math.sin(t * .55) * a, q = smooth(-.3, .3, s) * 2 - 1, br = Math.sin(t * 1.5) * a; return { hx: q * .022, hrz: -q * .022, wz: q * .02, cx: -.02 - br * .008, hy: -.014, ny: ptr.on ? clamp((ptr.x - view.sx * 2) * .55, -.55, .55) - spin * .0 : q * .12, nx: ptr.on ? clamp(-(ptr.y - .45) * .3, -.2, .3) : .03, nz: q * .02, Lx: .04 + s * .03, Rx: .04 - s * .03, Le: .3 + br * .01, Re: .3 }; }
const POSES = [{ Lx: -.15, Lz: .55, Le: 1.75, Ly: -1.1, Rz: .1, cy: .12, ny: -.1, nz: .06 }, { Lx: -1.7, Lz: .25, Le: 2.1, Rx: .1, Re: .5, nz: -.1, nx: -.06, hx: .03 }, { Lx: -.7, Ly: -1.1, Le: 1.75, Rx: -.7, Ry: -1.1, Re: 1.7, Lz: .12, Rz: .12, nx: -.08, cy: .08 }]; let pz = 0, wasStrike = false;
const tone = { cA: 0, cB: 0, key: 2.1, env: 1 }; let last = 0, dancing = null;
function frame(ms) { requestAnimationFrame(frame); const t = ms / 1000, dt = clamp(t - last, .001, .05); last = t; if (!seen || document.hidden) return; step(t, dt); r.render(scene, cam); if (queue.length && t > .6) { thumb(); r.render(scene, cam); } }
function step(t, dt) {
  const c = MODES[mode]; let f = { sy: 0, ...c }; if (phone) { const free = H * (mode === 'top' ? .66 : .47), tall = { top: 2.02, fit: 2.02, sound: 2.2, carry: 2.42, balance: 2.12, learn: 1.42 }[mode], d = tall * .92 * H / (free - 60) / .4617; f = { sx: 0, d, h: mode === 'learn' ? 1.32 : mode === 'carry' ? 1.12 : mode === 'sound' ? 1 : .93, sy: (H / 2 - (50 + free) / 2) / H }; } const k = 1 - Math.exp(-4.5 * dt); for (const n of ['sx', 'sy', 'd', 'h']) view[n] += (f[n] - view[n]) * k;
  const fitD = phone ? view.d : view.d * Math.max(1, 1.25 / cam.aspect * .8);
  cam.position.set(0, view.h + .16, fitD); cam.lookAt(0, view.h, 0); cam.setViewOffset(W, H, -view.sx * W, view.sy * H, W, H); cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  let p; strike = Math.max(0, strike - dt); if (strike && !wasStrike) pz = (pz + 1) % POSES.length; wasStrike = !!strike;
  if (mode === 'sound' && Mv.song) { p = Mv.DANCE[Mv.song.d](Mv.beat()); p.rate ??= 16; } else if (mode === 'carry') p = carry(dt, t); else if (mode === 'balance') p = balance(dt, t); else if (mode === 'learn') p = learn(dt); else { p = idle(t); if (strike && mode === 'fit') Object.assign(p, POSES[pz]); if (mode === 'sound') p.nx = .1 + Math.sin(t * 2.4) * .05; }
  if (mode !== 'top' && mode !== 'fit') spinT = Math.round(spinT / (Math.PI * 2)) * Math.PI * 2; spin += (spinT + (mode === 'top' ? -.12 : mode === 'fit' ? .12 : mode === 'learn' ? .0 : 0) - spin) * (1 - Math.exp(-7 * dt)); Rb.root.rotation.y = spin; Rb.pose(p, dt, p.rate || 7);
  bar.visible = mode === 'carry'; ball.visible = mode === 'balance'; trail.visible = puck.visible = mode === 'learn';
  if (bar.visible) { const a = Rb.palm('L'), b = Rb.palm('R'); bar.position.set((a.x + b.x) / 2, (a.y + b.y) / 2, (a.z + b.z) / 2 + .012); bar.rotation.z = Math.atan2(a.y - b.y, a.x - b.x); }
  if (mode === 'learn') { const q = Rb.B.uaR.quaternion, e = Rb.B.faR.quaternion; say('j1', Math.round(2 * Math.acos(clamp(Math.abs(q.w))) * 57.3) + '°'); say('j2', Math.round(2 * Math.acos(clamp(Math.abs(e.w))) * 57.3) + '°'); }
  const night = mode === 'sound', b = Mv.song ? Math.exp(-(Mv.beat() % 1) * 3) : 0, m = Mv.song ? 1 : .35; const L = (o, n, v) => o[n] += (v - o[n]) * (1 - Math.exp(-(night ? 14 : 5) * dt)); L(tone, 'cA', night ? (16 + b * 42) * m : 0); L(tone, 'cB', night ? (34 + (1 - b) * 26) * m : 0); L(tone, 'key', night ? 1.15 : mode === 'balance' ? 1.9 : 2.1);
  S.cA.intensity = tone.cA; S.cB.intensity = tone.cB; S.key.intensity = tone.key; S.floor.material.opacity = night ? .5 : .3; r.toneMappingExposure += ((night ? .74 : mode === 'balance' ? .9 : 1.02) - r.toneMappingExposure) * k;
  if (Mv.song) { const i = list.indexOf(Mv.song), e = $('songs').children[i]?.querySelector('em'); if (e) e.style.width = Math.min(100, Mv.secs() / 30 * 100) + '%'; if (Mv.secs() > 30) quiet(); }
}
songs(); rack(); size(); enter('top'); document.fonts?.ready.then(() => rack()); requestAnimationFrame(frame);
window.__t = { step, render: () => r.render(scene, cam), get mode() { return mode; }, queue, spinTo: v => spinT = v, Mv, state: () => ({ touches, reps, learnt, clip: clip.length, worn: { ...Rb.worn, extras: [...Rb.worn.extras] } }) };
}
