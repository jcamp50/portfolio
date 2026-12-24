/* Songs (synthesised mocks) and the dance that goes with each. b is the beat position, as a float. */
{
const { sin, cos, PI, floor, abs, max } = Math, { mix, smooth } = Rb;
const pulse = b => Math.exp(-(b - floor(b)) * 5), ease = f => f * f * (3 - 2 * f), pick = (a, b) => a[((floor(b) % a.length) + a.length) % a.length];
const snapTo = (list, b, hold = .28) => { const f = ease(Math.min(1, (b - floor(b)) / hold)), A = pick(list, b - 1), B = pick(list, b), o = {}; for (const k of new Set([...Object.keys(A), ...Object.keys(B)])) o[k] = mix(A[k] ?? Rb.REST[k], B[k] ?? Rb.REST[k], f); return o; };
const DANCE = {
  step: b => { const s = sin(PI * b / 2), u = pulse(b), d = s > 0 ? 1 : -1, l = max(0, sin(PI * b)) * .07; // side to side, arms loose
    return { hx: s * .085, hy: -.055 - u * .03, hrz: -s * .07, hry: s * .14, wz: s * .06, cz: s * .07, cy: -s * .2, nx: .05 + u * .14, nz: -s * .1, Lx: -.45 - s * .5, Rx: -.45 + s * .5, Le: 1.35 + u * .2, Re: 1.35 + u * .2, Lz: .2, Rz: .2, flx: .15 + (d > 0 ? 0 : -.05), frx: -.15 + (d < 0 ? 0 : .05), fly: d < 0 ? abs(l) : 0, fry: d > 0 ? abs(l) : 0, curl: .7 }; },
  sway: b => { const s = sin(PI * b / 4), q = sin(PI * b / 4 - .7), r = sin(PI * b / 4 - 1.4); // slow, a wave passing through both arms
    return { hx: s * .075, hy: -.04 - cos(PI * b / 2) * .014, hrz: s * .08, wz: -q * .09, cz: -r * .1, cy: q * .16, nz: r * .16, nx: .1, Lx: -.35 - q * .3, Lz: .5 + s * .4, Le: .75 + r * .5, Rx: -.35 + q * .3, Rz: .5 - s * .4, Re: .75 - r * .5, curl: .18, wr: r * .4, flx: .13, frx: -.13 }; },
  bounce: b => { const u = pulse(b), k = floor(b / 2) % 2 ? 1 : -1, h = pulse(b / 2); // low, shoulders first
    return { hy: -.11 - u * .05, hx: k * .03, hrx: .16, wx: .14, cx: .06 + u * .08, cy: k * .22, cz: k * .05 * u, nx: -.18 + u * .24, ny: -k * .2, Lx: -1.15 - (k > 0 ? h * .55 : 0), Le: 1.5 - (k > 0 ? h * 1.1 : 0), Rx: -1.15 - (k < 0 ? h * .55 : 0), Re: 1.5 - (k < 0 ? h * 1.1 : 0), Lz: .32, Rz: .32, curl: 1.1, flx: .19, frx: -.19, fla: .4, fra: -.4, hz: -.03 }; },
  shuffle: b => { const f = b % 1, k = floor(b) % 2 ? 1 : -1, l = sin(PI * f), slide = mix(.13, -.13, ease(f)); // running man
    const up = { y: l * .13, z: mix(-.13, .13, ease(f)), p: .5 * l }, dn = { y: 0, z: slide, p: 0 }, a = k > 0 ? up : dn, c = k > 0 ? dn : up, s = sin(PI * b);
    return { hy: -.05 + l * .035, hz: .02, hrx: .1, wx: .06, cy: k * (f - .5) * .35, nx: .04 + pulse(b) * .1, Lx: s * .75 - .2, Rx: -s * .75 - .2, Le: 1.6, Re: 1.6, Lz: .16, Rz: .16, curl: 1.1, fly: a.y, flz: a.z, flp: a.p, fry: c.y, frz: c.z, frp: c.p }; },
  pop: b => { const u = pulse(b), P = [{ Lx: -1.5, Le: 1.55, Rx: .1, Re: 1.5, cy: .25, ny: -.35, hx: .04 }, { Lx: -1.5, Le: .05, Rx: -1.5, Re: 1.5, cy: 0, ny: .35, hx: 0 }, { Lx: 0, Lz: 1.5, Le: 1.55, Rx: 0, Rz: 1.5, Re: 1.55, hy: -.09 }, { Lx: 0, Lz: 1.5, Le: 0, Rx: 0, Rz: 1.5, Re: 0, hy: -.03, nz: .2 }, { Lx: .1, Le: 1.5, Rx: -1.5, Re: 1.55, cy: -.25, ny: .35, hx: -.04 }, { Lx: -2.6, Lz: .2, Le: .5, Rx: .3, Re: .4, cz: -.1, nx: -.2 }, { Lx: -.9, Le: 2, Rx: -.9, Re: 2, hy: -.12, wx: .2, nx: .3 }, { Lx: -.9, Lz: .6, Le: .6, Rx: -.9, Rz: .6, Re: .6, nx: -.15 }]; // hit, hold, hit
    const o = snapTo(P, b, .22); o.cx = (o.cx || 0) - u * .13; o.hy = (o.hy ?? 0) - .035; o.curl = .12; o.rate = 24; return o; },
  joy: b => { const u = pulse(b), s = sin(PI * b), k = floor(b / 4) % 2 ? 1 : -1; // for recommendations
    return { hy: -.07 + abs(s) * .05, hx: sin(PI * b / 2) * .05, hry: sin(PI * b / 4) * .3, cz: s * .07, nx: -.1 + u * .2, nz: s * .12, Lx: k > 0 ? -2.75 : -1.1, Le: k > 0 ? .35 + u * .6 : 1.7, Lz: .28, Rx: k > 0 ? -1.1 : -2.75, Re: k > 0 ? 1.7 : .35 + u * .6, Rz: .28, curl: .5, flx: .14, frx: -.14, fly: max(0, s) * .05, fry: max(0, -s) * .05 }; }
};
const m = n => 440 * 2 ** ((n - 69) / 12);
const SONGS = [
  { t: 'Late Checkout', a: 'Sample Artist', d: 'step', n: 'Two-step', bpm: 112, k: '1000100010001000', s: '0000001000000010', h: '0010001000100011', bass: [[0, 33], [3, 33], [6, 36], [10, 31], [13, 33]], ch: [[57, 60, 64, 67], [53, 57, 60, 64]], log: 1, col: ['#c9552f', '#f0c9a0'] },
  { t: 'Soft Launch', a: 'Sample Artist', d: 'sway', n: 'Slow sway', bpm: 76, k: '1000000100100000', s: '0000100000001000', h: '1010101010101011', bass: [[0, 29], [7, 29], [10, 36]], ch: [[53, 60, 64, 67], [52, 59, 62, 67], [50, 57, 60, 65], [55, 59, 62, 65]], long: 1, col: ['#27324f', '#a7b7d8'] },
  { t: 'Exit Row', a: 'Sample Artist', d: 'bounce', n: 'Low bounce', bpm: 142, half: 1, k: '1000000000100100', s: '0000000010000000', h: '1001001010010011', bass: [[0, 29], [6, 29], [11, 34], [14, 28]], slide: 1, ch: [[65, 68, 72], [63, 67, 70]], bell: 1, col: ['#1a1a1c', '#cf1d16'] },
  { t: 'Side Street', a: 'Sample Artist', d: 'pop', n: 'Hit and hold', bpm: 94, k: '1001000001100000', s: '0000100000001000', h: '1010101010101010', bass: [[0, 38], [3, 38], [7, 41], [9, 36], [14, 33]], ch: [[62, 65, 69, 72], [60, 65, 69, 74]], col: ['#d8c48b', '#3c4a34'] },
  { t: 'Return Window', a: 'Sample Artist', d: 'shuffle', n: 'Shuffle', bpm: 124, k: '1000100010001000', s: '0000100000001000', h: '0010001000100010', bass: [[2, 36], [3, 36], [6, 39], [10, 36], [11, 43], [14, 34]], ch: [[60, 63, 67, 70], [58, 62, 65, 70]], stab: 1, col: ['#e6e2d6', '#5b6fd6'] }];
const EXTRA = { t: '', a: '', d: 'joy', n: 'Yours', bpm: 118, k: '1000100010001000', s: '0000100000001001', h: '0110011001100111', bass: [[0, 36], [4, 40], [6, 43], [8, 41], [12, 43]], ch: [[60, 64, 67, 71], [57, 60, 65, 69]], stab: 1, col: ['#cf1d16', '#fff'] };
let ac, out, nz, timer, song = null, on = false, t0 = 0, next = 0, stepN = 0;
function boot() { if (ac) return; ac = new (window.AudioContext || window.webkitAudioContext)(); const c = ac.createDynamicsCompressor(); out = ac.createGain(); out.gain.value = .55; out.connect(c).connect(ac.destination); nz = ac.createBuffer(1, ac.sampleRate, ac.sampleRate); const d = nz.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; }
function env(t, a, dur, v) { const g = ac.createGain(); g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(v, t + a); g.gain.exponentialRampToValueAtTime(.0001, t + dur); g.connect(out); return g; }
function osc(type, f, t, dur, v, { a = .004, to, lp } = {}) { const o = ac.createOscillator(), g = env(t, a, dur, v); o.type = type; o.frequency.setValueAtTime(f, t); if (to) o.frequency.exponentialRampToValueAtTime(to[0], t + to[1]); if (lp) { const q = ac.createBiquadFilter(); q.frequency.value = lp; o.connect(q).connect(g); } else o.connect(g); o.start(t); o.stop(t + dur + .02); }
function hiss(t, dur, v, f, type = 'highpass') { const s = ac.createBufferSource(), q = ac.createBiquadFilter(); s.buffer = nz; q.type = type; q.frequency.value = f; s.connect(q).connect(env(t, .001, dur, v)); s.start(t, Math.random() * .5, dur + .02); }
function tick(s, i, t) { const x = i % 16, bar = floor(i / 16), len = 15 / s.bpm, C = s.ch[floor(bar / (s.long ? 1 : 2)) % s.ch.length];
  if (s.k[x] === '1') osc('sine', 150, t, .32, .95, { to: [42, .11] });
  if (s.s[x] === '1') { hiss(t, .17, .4, 1500, 'bandpass'); osc('triangle', 210, t, .09, .25, { to: [120, .08] }); }
  if (s.h[x] === '1') hiss(t, x % 4 === 2 ? .09 : .035, .12, 8200);
  for (const [p, n] of s.bass) if (p === x) s.log ? osc('sine', m(n + 12), t, .42, .5, { to: [m(n), .09] }) : osc('sawtooth', m(n), t, s.slide ? .55 : .3, .4, { lp: s.slide ? 260 : 420, to: s.slide && x === 11 ? [m(n + 5), .2] : null });
  if (s.stab ? x % 8 === 3 || x === 6 : s.bell ? [0, 3, 6, 10, 13].includes(x) : x === 0 || (s.log && x === 10)) { const D = s.stab ? .22 : s.bell ? .5 : len * (s.long ? 17 : 11); (s.bell ? [C[(x + bar) % C.length] + 12] : C).forEach(n => { osc(s.bell ? 'sine' : 'triangle', m(n), t, D, s.bell ? .2 : .085, { a: s.long ? .12 : .008, lp: 2400 }); if (!s.bell) osc('sawtooth', m(n) * 1.004, t, D, .028, { a: s.long ? .2 : .01, lp: 1100 }); }); } }
function play(s) { boot(); ac.resume(); stop(); song = s; on = true; t0 = next = ac.currentTime + .06; stepN = 0; out.gain.cancelScheduledValues(0); out.gain.setValueAtTime(.55, ac.currentTime); const go = () => { while (next < ac.currentTime + .2) { tick(s, stepN++, next); next += 15 / s.bpm; } }; go(); timer = setInterval(go, 50); }
function stop() { clearInterval(timer); if (song && ac) out.gain.setTargetAtTime(0, ac.currentTime, .03); song = null; on = false; }
const pause = () => { on = false; ac?.suspend(); }, resume = () => { if (song) { on = true; ac.resume(); } }, wake = () => { boot(); ac.resume(); };
const beat = () => song ? max(0, (ac.currentTime - t0) * song.bpm / 60 / (song.half ? 2 : 1)) : 0, secs = () => song ? max(0, ac.currentTime - t0) : 0;
window.Mv = { DANCE, SONGS, EXTRA, play, stop, pause, resume, wake, beat, secs, get on() { return on; }, get song() { return song; } };
}
