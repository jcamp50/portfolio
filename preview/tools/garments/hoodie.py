"""Sweatshirts and jackets: python hoodie.py hoodie | crop | moto

hoodie: Supreme x True Religion zip hoodie, heavy fleece, dropped shoulder, ribbed cuffs and hem, hood worn down; crop: Hours cropped
pullover hoodie; moto: brown leather cafe racer jacket. Pattern y = 0 is the neck point; the hoodie front matches the flat product photo at 1.33 mm per pixel."""
import sys
import numpy as np
from scipy.optimize import brentq
from cloth import *
from tee import FOLD

# neck and shoulder half widths, half chest, length to the hem band, band height, cuff height, sleeve length, cuff opening, how tightly bands gather, bend
STYLES = {'hoodie': dict(NECK=.08, SH=.258, CH=.312, LEN=.645, RIB=.062, CUFFH=.065, sl=.43, cuff=.125, cw=.098, gather=.86, bend=1.2e-7),
          'crop': dict(NECK=.082, SH=.288, CH=.332, LEN=.505, RIB=.066, CUFFH=.065, sl=.395, cuff=.128, cw=.096, gather=.84, bend=1.4e-7),
          'moto': dict(NECK=.076, SH=.244, CH=.302, LEN=.565, RIB=.046, CUFFH=.045, sl=.42, cuff=.124, cw=.12, gather=.975, bend=1.6e-8)}


def hoodie(h, st='hoodie'):
    NECK, SH, CH, LEN, RIB, CUFFH, sl, cuff, cw, gather = (STYLES[st][k] for k in ('NECK', 'SH', 'CH', 'LEN', 'RIB', 'CUFFH', 'sl', 'cuff', 'cw', 'gather'))
    G = Garment(h)
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((SH, -.06), (SH - .008, -.14), (SH + .004, -.21), (CH, -.27))
    nf = curve((0, -.092), (NECK * .8, -.055), (NECK, 0), n=40)
    nb = curve((0, -.026), (NECK * .7, -.018), (NECK, 0), n=40)
    shl, side = np.array([(NECK, 0), (SH, -.06)]), np.array([(CH, -.27), (CH - .006, -LEN)])
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    na, ns, nd, nh, nnf, nnb = n(arm), n(shl), n(side), round(CH / h), n(nf), n(nb)
    Y0 = 1.508
    for name, z, neck, nn in (('front', 1, nf, nnf), ('back', -1, nb, nnb)):
        def place(q, z=z):
            x, y = q
            k = np.clip(-(y + .02) / .2, 0, 1)
            return x * (.86 + .14 * (1 - k)), Y0 + y, z * .175 * np.sqrt(max(0, 1 - (x / (CH + .004)) ** 2)) * (.25 + .75 * k)
        w = CH - .006
        G.piece_(name, {'neckR': (mir(neck), nn), 'neckL': (neck, nn), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (side, nd), 'hemL': (np.array([(w, -LEN), (0, -LEN)]), nh), 'hemR': (np.array([(0, -LEN), (-w, -LEN)]), nh),
                        'sideR': (mir(side), nd), 'armR': (mir(arm), na), 'shR': (mir(shl), ns)}, place, flip=z < 0)
        # ribbed hem, cut shorter than the body
        r = w * gather
        G.piece_('rib' + name, {'topL': (np.array([(r, 0), (0, 0)]), nh), 'topR': (np.array([(0, 0), (-r, 0)]), nh), 'r': (np.array([(-r, 0), (-r, -RIB)]), None), 'edge': (np.array([(-r, -RIB), (r, -RIB)]), 2 * nh), 'l': (np.array([(r, -RIB), (r, 0)]), None)},
                 lambda q, z=z, r=r: (q[0] * w / r, Y0 - LEN + q[1], z * .175 * np.sqrt(max(0, 1 - (q[0] / (r + .002)) ** 2))), flip=z < 0)
        G.sew((name, 'hemL'), ('rib' + name, 'topL'))
        G.sew((name, 'hemR'), ('rib' + name, 'topR'))
    G.sew(('ribfront', 'l'), ('ribback', 'l'))
    G.sew(('ribfront', 'r'), ('ribback', 'r'))
    cap = .085
    L = length(arm)
    capf = lambda b: curve((-b, 0), (-b * .62, cap * .3), (-b * .3, cap * .84), (0, cap), (b * .3, cap * .84), (b * .62, cap * .3), (b, 0))
    b = brentq(lambda b: length(capf(b)) - 2 * L, .1, .5)
    c, m = capf(b), len(capf(b)) // 2
    sb, no = curve((b, 0), (b * .86, -sl * .45), (cuff, -sl)), round(2 * cuff / h)
    _, fr = poses()
    for sd, k in (('L', 1), ('R', -1)):
        M = fr[0]['ua' + sd]

        def place(q, half, k=k, M=M):
            a = q[0] / half * np.pi
            r = .078 if q[1] > -sl * .7 else .062
            return (M @ np.array([k * np.cos(a) * r, -(.17 - q[1]), -np.sin(a) * r, 1]))[:3]
        G.piece_('sleeve' + sd, {'capF': (c[:m + 1], na), 'capB': (c[m:], na), 'seamB': (sb, None), 'open': (np.array([(cuff, -sl), (-cuff, -sl)]), no), 'seamF': (mir(sb), None)},
                 lambda q: place(q, np.interp(-q[1], -sb[:, 1], sb[:, 0])), flip=k < 0)
        G.piece_('cuff' + sd, {'top': (np.array([(cw, 0), (-cw, 0)]), no), 'l': (np.array([(-cw, 0), (-cw, -CUFFH)]), None), 'edge': (np.array([(-cw, -CUFFH), (cw, -CUFFH)]), no), 'r': (np.array([(cw, -CUFFH), (cw, 0)]), None)},
                 lambda q: place((q[0], q[1] - sl), cw), flip=k < 0)
        G.sew(('sleeve' + sd, 'open'), ('cuff' + sd, 'top'))
        G.sew(('cuff' + sd, 'l'), ('cuff' + sd, 'r'), flip=True)
        G.sew(('sleeve' + sd, 'capF'), ('front', 'arm' + sd), flip=(sd == 'L'))
        G.sew(('sleeve' + sd, 'capB'), ('back', 'arm' + sd), flip=(sd == 'R'))
        G.sew(('sleeve' + sd, 'seamF'), ('sleeve' + sd, 'seamB'), flip=True)
        G.sew(('front', 'sh' + sd), ('back', 'sh' + sd))
        G.sew(('front', 'side' + sd), ('back', 'side' + sd))
    if st == 'moto':
        return G.build()
    # hood: two halves joined over the top and down the back; 0 = face edge
    lf, lb = length(nf), length(nb)
    bot = curve((0, 0), (lf * .5, -.012), (lf, -.008), (lf + lb, .012), n=60)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(bot, axis=0), axis=1))]
    cut = np.argmin(abs(s / s[-1] - lf / (lf + lb)))
    W = bot[-1][0]
    back = curve((W, .012), (W + .035, .11), (W + .022, .22), (W - .05, .315), (W - .13, .345), (0, .345))
    nbk, nfe = n(back), round(.345 / h)
    ring = {}
    for sd, k in (('L', 1), ('R', -1)):
        def place(q, k=k):
            u, v = np.clip(q[0] / (W + .02), 0, 1), max(q[1], 0) / .345
            a = u * np.pi  # around the neck, front to back
            r = .075 + .05 * np.sin(np.clip(v, 0, 1) * np.pi)
            p = np.array([k * np.sin(a) * r * (1 - .75 * max(0, v - .6) / .4) + k * .004, 1.45 + .03 * u + v * .34, np.cos(a) * r * .95 - .005])
            t = 1.95 * smoothstep(v * 1.7) * (.55 + .45 * u)  # thrown back off the head
            o = np.array([0, 1.49, -.055])
            y, z = p[1] - o[1], p[2] - o[2]
            return p[0], o[1] + y * np.cos(t) + z * np.sin(t), o[2] - y * np.sin(t) + z * np.cos(t)
        G.piece_('hood' + sd, {'nF': (bot[:cut + 1], nnf), 'nB': (bot[cut:], nnb), 'back': (back, nbk), 'face': (np.array([(0, .345), (0, 0)]), nfe)}, place, flip=k < 0)
        # body neck halves: L runs centre -> shoulder, R (mirrored) shoulder -> centre
        G.sew(('hood' + sd, 'nF'), ('front', 'neck' + sd), flip=(sd == 'R'))
        G.sew(('hood' + sd, 'nB'), ('back', 'neck' + sd), flip=(sd == 'L'))
    G.sew(('hoodL', 'back'), ('hoodR', 'back'))
    return G.build()


smoothstep = lambda t: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, t)))


def run(st='hoodie', h1=.0175, h2=.0095):
    _, fr = poses()

    def bodyof(t):
        head = t > 1  # the head only joins in once the hood is off it
        t = min(t, 1)
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        A, S, c = over(body(m, torso=.004, build=.016, hip=.006), '/tmp/g/fairfax.npz', slack=.002)
        return np.vstack([A, [0, 1.655, -.005, 0, 1.72, 0, .098 if head else 1e-3, .1 if head else 1e-3]]), S, c

    def throw(G, end=110, start=6):
        if st == 'moto':
            return None
        """Guide the hood off the head and onto the back, then let go. Rows: pattern point -> where it should head."""
        C = np.array([(0, 0, .0, 1.44, .085), (0, .08, .085, 1.475, .05), (0, .17, .122, 1.478, -.05), (0, .26, .092, 1.458, -.15), (0, .345, .0, 1.435, -.205),
                      (.12, .10, .12, 1.45, -.05), (.12, .22, .10, 1.42, -.15), (.12, .345, .0, 1.40, -.215), (.2, .02, .03, 1.46, -.085), (.2, .1, .07, 1.42, -.13), (.24, .15, .0, 1.38, -.15), (.2, .25, .05, 1.34, -.17), (.17, .31, 0, 1.33, -.19)])
        tgt, on = np.zeros((len(G.X), 3)), np.zeros(len(G.X))
        for p, k in (('hoodL', 1), ('hoodR', -1)):
            i = np.where(G.piece == G.names.index(p))[0]
            w = 1 / (((G.uv[i][:, None] - C[None, :, :2]) ** 2).sum(2) + 2e-5) ** 1.5
            q = (w @ C[:, 2:]) / w.sum(1, keepdims=True)
            tgt[G.map[i]] = q * [k, 1, 1]
            on[G.map[i]] = np.clip((G.uv[i][:, 1] - .015) / .05, 0, 1)

        def cb(q, X, V):
            if start < q < end:
                f = .8 * min(1, (end - q) / 30)
                V += ((tgt - X) * 8 - V) * (on * f)[:, None]
        return cb
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    def bends(G):
        if st == 'moto':
            return STYLES[st]['bend']
        # the hood is folded over, so let it bend far more easily than the body
        h = np.isin(G.piece, [G.names.index(p) for p in ('hoodL', 'hoodR')])
        v = np.zeros(len(G.X), bool)
        v[G.map[h]] = True
        return np.where(v[G.Bi].any(1), 2.5e-5, STYLES[st]['bend'])
    kw = dict(stretch=1e-8, gap=.008, log=True)
    G = hoodie(h1, st)
    X = simulate(G, [0] * 45 + ease(0, 1, 60) + [1] * 5 + [2] * 90, bodyof, relax=14, mu=.5, cb=throw(G), bend=bends(G), **kw)
    F = hoodie(h2, st)
    F.X = refine(G, F, X)
    F.X = simulate(F, [2] * 80, bodyof, relax=3, subs=30, damp=2.5, mu=.5, bend=bends(F), cb=throw(F, 45, 0), **kw)
    return F


if __name__ == '__main__':
    st = sys.argv[1] if len(sys.argv) > 1 else 'hoodie'
    F = run(st)
    if st == 'moto':
        collar(F, [('front', 'neckL', False, (.04, 1)), ('back', 'neckL', True, (0, 1)), ('back', 'neckR', True, (0, 1)), ('front', 'neckR', False, (0, .96))], stand=.042, taper=.95, lean=.1)
    else:
        strip(F, 'foldhood', [[('hoodL', 'face', True), ('hoodR', 'face', False)]], FOLD)
    strip(F, 'foldhem', [[('ribfront', 'edge', True), ('ribback', 'edge', False)]], FOLD)
    strip(F, 'foldsleeve', [[('cuffL', 'edge', False)], [('cuffR', 'edge', False)]], FOLD)
    save(f'/tmp/g/{st}.npz', F)
    print(len(F.X), len(F.T))
