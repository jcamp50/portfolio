/* A read-out for testing on real devices. Add ?stats to the address to see it, nothing on the site links here.
   ?stats&sharp=1.75 also pins the sharpness, to see what a device does without the automatic adjustment. Nothing is sent anywhere. */
{
const t = window.__t, gl = t.r.getContext(), info = gl.getExtension('WEBGL_debug_renderer_info'), chip = String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER)).replace(/^ANGLE \((.*)\)$/, '$1');
const NAMES = { top: 'Hero', work: 'Desk', fit: 'Closet', sound: 'Music', gym: 'Gym', pitch: 'Pitch', court: 'Court', walk: 'Walking' }, seen = {}, wait = s => new Promise(r => setTimeout(r, s * 1000));
let on = '', since = 0;
const box = document.createElement('div'), pre = document.createElement('pre'), run = document.createElement('button'), copy = document.createElement('button');
box.style.cssText = 'position:fixed;left:8px;top:64px;z-index:99;background:#141414ee;color:#fff;padding:10px 12px;border-radius:8px;max-width:calc(100vw - 16px);box-sizing:border-box';
pre.style.cssText = 'font:12px/1.5 ui-monospace,Menlo,monospace;margin:0 0 8px;white-space:pre-wrap';
for (const [b, s] of [[run, 'Run the test'], [copy, 'Copy results']]) { b.textContent = s; b.style.cssText = 'font:600 13px system-ui;background:#fff;color:#141414;border:0;border-radius:6px;padding:8px 12px;margin-right:8px;cursor:pointer'; }
box.append(pre, run, copy); document.body.append(box); for (const e of ['pointerdown', 'pointerup', 'keydown']) box.addEventListener(e, x => x.stopPropagation());
/* a section counts from one second after arriving, walks are their own line */
t.pace.tap = (gap, mode, ratio, walking) => { if (mode !== on) { on = mode; since = 0; } since = walking ? 0 : since + gap; const k = walking ? 'walk' : since > 1000 ? mode : ''; if (!k) return; const s = seen[k] ??= { g: [] }; s.g.push(gap); if (s.g.length > 1800) s.g.shift(); s.sharp = ratio; };
const text = () => { const rows = Object.keys(NAMES).filter(k => seen[k]?.g.length > 20).map(k => { const g = [...seen[k].g].sort((a, b) => a - b), mean = g.reduce((a, b) => a + b) / g.length; return NAMES[k].padEnd(8) + String(Math.round(1000 / mean)).padStart(5) + String(Math.round(1000 / g[Math.floor(g.length * .99)])).padStart(7) + (Math.round(seen[k].sharp * 100) / 100 + 'x').padStart(8); });
  return [chip, `${innerWidth} x ${innerHeight}, screen ${Math.round(devicePixelRatio * 100) / 100}x`, '', 'Section   fps  worst   sharp', ...rows].join('\n'); };
setInterval(() => { pre.textContent = text(); }, 500);
run.onclick = async () => { run.disabled = true; for (const k in seen) delete seen[k];
  for (let i = 0; i < 5; i++) { run.textContent = `Testing, ${7 - i} to go`; t.glideTo(i); await wait(i === 3 ? 9 : 8); }
  for (let i = 0; i < 2; i++) { run.textContent = `Testing, ${2 - i} to go`; t.turn(1); await wait(8); }
  run.textContent = 'Done. Run again'; run.disabled = false; };
copy.onclick = async () => { try { await navigator.clipboard.writeText(text()); copy.textContent = 'Copied'; } catch { getSelection().selectAllChildren(pre); copy.textContent = 'Selected, now copy'; } setTimeout(() => { copy.textContent = 'Copy results'; }, 2000); };
}
