// Works out how the photo and its four strips of tape sit on my head, and writes standin/paper.js.
// The photo is paper: it can bend, but the solver keeps every length, so the picture never stretches.
// skull.json is the measured distance from the head's middle to its surface, every 7.5 degrees
// round from the front and every 10 mm up. Run: node build.mjs
import { readFileSync, writeFileSync } from 'fs';
const here = new URL('.', import.meta.url), S = JSON.parse(readFileSync(new URL('skull.json', here)));
const { PI, hypot, min, max, sin, cos, atan2 } = Math, clamp = (x, a = 0, b = 1) => min(b, max(a, x)), smooth = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const skull = (a, y) => { const u = clamp(Math.abs(a) / (PI / 24), 0, 9.999), v = clamp(y * 100, 0, 22.999), i = u | 0, j = v | 0, f = u - i, g = v - j; return ((S[j][i] * (1 - f) + S[j][i + 1] * f) * (1 - g) + (S[j + 1][i] * (1 - f) + S[j + 1][i + 1] * f) * g) / 1000; };
const PW = .172, PH = .216, NX = 22, NY = 26, W = NX + 1, TILT = -.035, UP = .108, GAP = .002;
const base = []; for (let j = 0; j <= NY; j++) for (let i = 0; i <= NX; i++) base.push([(i / NX - .5) * PW, (.5 - j / NY) * PH]);

function sheet(hat, N = 1500) {
  const c = cos(TILT), s = sin(TILT), R = .106;
  const P = base.map(([x, y]) => { const a = (x * c - y * s) / R; return [sin(a) * R, x * s + y * c + UP, cos(a) * R]; }), C = [];
  const add = (i, j, di, dj, k) => { const I = i + di, J = j + dj; if (I < 0 || I > NX || J > NY) return; const a = j * W + i, b = J * W + I; C.push([a, b, hypot(base[a][0] - base[b][0], base[a][1] - base[b][1]), k]); };
  for (let j = 0; j <= NY; j++) for (let i = 0; i <= NX; i++) { for (const [di, dj] of [[1, 0], [0, 1], [1, 1], [-1, 1]]) add(i, j, di, dj, 1); add(i, j, 0, 3, .35); add(i, j, 0, 6, .35); add(i, j, 3, 0, .05); add(i, j, 6, 0, .05); }
  for (let n = 0; n < N; n++) {
    P.forEach((p, i) => { const [x, y] = base[i], r = hypot(p[0], p[2]), h = skull(atan2(p[0], p[2]), p[1]) + GAP, e = smooth(.45, 1, Math.abs(x) / (PW / 2)); let t = r;
      if (r < h) t = h; else if (n < N - 400) { t = r + (h - r) * .1 * e * smooth(-.07, -.03, y) * (1 - .93 * smooth(.06, .1, y)); if (hat) t += (h - t) * smooth(.035, .06, y); } p[0] *= t / r; p[2] *= t / r; });
    for (const [a, b, L, k] of C) { const p = P[a], q = P[b], d = hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]); if (k < 1 && d > L) continue; const m = (d - L) / d * .5 * k; for (let v = 0; v < 3; v++) { const w = (q[v] - p[v]) * m; p[v] += w; q[v] -= w; } }
  }
  if (hat) P.forEach((p, i) => { const r = hypot(p[0], p[2]), t = r + (skull(atan2(p[0], p[2]), p[1]) + GAP - r) * smooth(.045, .075, base[i][1]); p[0] *= t / r; p[2] *= t / r; }); // the part under the hat is out of sight, so it can crumple flat
  let worst = 0, face = 0; for (const [a, b, L, k] of C) if (k === 1) { const e = Math.abs(hypot(...P[a].map((v, i) => v - P[b][i])) / L - 1), [x, y] = base[a]; worst = max(worst, e); if (Math.abs(x) < .05 && y > -.075 && y < (hat ? .055 : .08)) face = max(face, e); }
  console.log(hat ? 'under a hat' : 'photo', 'stretch: most', (worst * 100).toFixed(1) + '%, on the face', (face * 100).toFixed(1) + '%'); return P;
}
const sub = (a, b) => a.map((v, i) => v - b[i]), plus = (a, b, k = 1) => a.map((v, i) => v + b[i] * k), len = a => hypot(...a), cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = a => a.map(v => v / len(a));
const at = (P, x, y) => { const u = clamp((x / PW + .5) * NX, 0, NX - .001), v = clamp((.5 - y / PH) * NY, 0, NY - .001), i = u | 0, j = v | 0, f = u - i, g = v - j, q = (a, b) => P[b * W + a]; return [0, 1, 2].map(k => (q(i, j)[k] * (1 - f) + q(i + 1, j)[k] * f) * (1 - g) + (q(i, j + 1)[k] * (1 - f) + q(i + 1, j + 1)[k] * f) * g); };
const onHead = (a, y, up = .0012) => { const r = skull(a, y) + up; return [sin(a) * r, y, cos(a) * r]; };

// a strip starts at (x, y) on the photo, heads off over the side edge at a slope, pulls straight across to the head and lies down on it for `stick`
const TX = 24, TY = 4;
function tape(P, x, y, w, slope, stick) {
  const side = Math.sign(x), c = cos(slope), s = sin(slope), V = []; let gap = 0;
  for (let j = 0; j <= TY; j++) { const v = (.5 - j / TY) * w, line = []; let X = x - side * s * v, Y = y + c * v; 
    for (; Math.abs(X) < PW / 2; X += side * c * .001, Y += s * .001) { const n = unit(cross(sub(at(P, X + .004, Y), at(P, X - .004, Y)), sub(at(P, X, Y + .004), at(P, X, Y - .004)))); line.push(plus(at(P, X, Y), n, .0014)); }
    const E = line.at(-1), a0 = atan2(E[0], E[2]), dir = da => onHead(a0 + side * da, E[1] + Math.tan(slope) * da * .09);
    // it comes down at a slant, about one and a half times as far along as it has to drop
    let land = max(.05, (hypot(E[0], E[2]) - skull(a0, E[1])) * 1.5 / .09);
    const L = dir(land); gap = max(gap, len(sub(L, E))); for (let t = .1; t < 1; t += .1) line.push(plus(E, sub(L, E), t)); let last = L, run = 0; line.push(L); while (run < stick) { land += .005; const p = dir(land); run += len(sub(p, last)); line.push(last = p); }
    const D = [0]; for (let i = 1; i < line.length; i++) D.push(D[i - 1] + len(sub(line[i], line[i - 1])));
    for (let i = 0; i <= TX; i++) { let t = i / TX * D.at(-1); if (i === 0 || i === TX) t += (i ? -1 : 1) * (sin(j * 7.3 + x * 900) * .5 + .5) * .003; let k = 1; while (k < D.length - 1 && D[k] < t) k++; V[j * (TX + 1) + (side > 0 ? i : TX - i)] = plus(line[k - 1], sub(line[k], line[k - 1]), (t - D[k - 1]) / (D[k] - D[k - 1])); }
  }
  console.log('tape crosses', (gap * 1100).toFixed(0), 'mm, end sits', ((hypot(V[side > 0 ? TX : 0][0], V[side > 0 ? TX : 0][2]) - skull(atan2(V[side > 0 ? TX : 0][0], V[side > 0 ? TX : 0][2]), V[side > 0 ? TX : 0][1])) * 1100).toFixed(1), 'mm off the head'); return V;
}
const pack = P => { const b = new Int16Array(P.length * 3); P.forEach((p, i) => p.forEach((v, k) => b[i * 3 + k] = Math.round(v * 1e5))); return Buffer.from(b.buffer).toString('base64'); };
const P = sheet(false), hat = sheet(true);
const tapes = [tape(P, -.049, .1, .023, -.42, .022), tape(P, .05, .1, .023, -.38, .022), tape(P, -.056, -.03, .022, .04, .02), tape(P, .058, -.022, .022, -.08, .02)];
writeFileSync(new URL('../../standin/paper.js', here), '// made by tools/face/build.mjs: where the photo and its tape sit on my head, in hundredths of a millimetre\nwindow.PAPER = ' + JSON.stringify({ photo: pack(P), hat: pack(hat), tapes: tapes.map(pack) }) + ';\n');
