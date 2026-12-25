"""White oxford shirt, worn loose: curved hem, top button undone, sleeves rolled to the elbow.

python shirt.py        hanging free (on the rack, and with no trousers on)
python shirt.py tuck   my left front pushed into the waistband, the rest left out"""
import sys
import numpy as np
from scipy.optimize import brentq
from cloth import *
from tee import FOLD

NECK, SH, CH, LEN, DIP = .078, .262, .322, .70, .085  # LEN is at the side seam, DIP how much lower the tails hang
SL, CAP, CUFF, OPEN = .215, .085, .152, .256          # sleeve below the cap, cap height, half opening, depth of the open neck
TUCK, IN = -.565, 1.021  # where the tucked front enters the trousers: on the pattern, and its height


def shirt(h, tuck=False):
    G = Garment(h)
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((SH, -.05), (SH - .012, -.13), (SH - .002, -.2), (CH, -.262))
    nf = curve((0, -OPEN), (.012, -OPEN * .8), (.032, -OPEN * .45), (NECK * .8, -.05), (NECK, 0), n=40)
    nb = curve((0, -.024), (NECK * .7, -.017), (NECK, 0), n=40)
    shl, side = np.array([(NECK, 0), (SH, -.05)]), np.array([(CH, -.262), (CH, -LEN)])
    tail = curve((CH, -LEN), (CH * .86, -LEN - DIP * .28), (CH * .6, -LEN - DIP * .9), (0, -LEN - DIP), (-CH * .6, -LEN - DIP * .9), (-CH * .86, -LEN - DIP * .28), (-CH, -LEN), n=16)
    hem = {'hem': (tail, None)}
    if tuck:  # the part inside the trousers is left out; the button side hangs down from there by its own front edge
        hem = {'hemL': (curve((CH, -LEN), (CH * .94, -LEN - .006), (.262, -LEN + .004), (.222, -.645), (.185, -.585), (.165, TUCK)), None), 'tuck': (np.array([(.165, TUCK), (.018, TUCK)]), None),
               'hemR': (np.vstack([[(.018, TUCK)], curve((.0175, -LEN - .03), (.010, -LEN - DIP + .014), (-.02, -LEN - DIP + .001), (-CH * .3, -LEN - DIP * .99), (-CH * .6, -LEN - DIP * .9), (-CH * .86, -LEN - DIP * .28), (-CH, -LEN), n=16)]), None)}
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    na, ns, nd, Y0 = n(arm), n(shl), n(side), 1.507
    for name, z, neck in (('front', 1, nf), ('back', -1, nb)):
        def place(q, z=z):
            x, y = q
            k = np.clip(-(y + .02) / .2, 0, 1)
            return x * (.86 + .14 * (1 - k)), Y0 + y, z * .178 * np.sqrt(max(0, 1 - (x / (CH + .004)) ** 2)) * (.25 + .75 * k)
        G.piece_(name, {'neckR': (mir(neck), None), 'neckL': (neck, None), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (side, nd), **(hem if z > 0 else {'hem': (tail, None)}),
                        'sideR': (mir(side), nd), 'armR': (mir(arm), na), 'shR': (mir(shl), ns)}, place, flip=z < 0)
    L = length(arm)
    capf = lambda b: curve((-b, 0), (-b * .62, CAP * .3), (-b * .3, CAP * .84), (0, CAP), (b * .3, CAP * .84), (b * .62, CAP * .3), (b, 0))
    b = brentq(lambda b: length(capf(b)) - 2 * L, .1, .5)
    c, m = capf(b), len(capf(b)) // 2
    sb = curve((b, 0), (b * .5 + CUFF * .5, -SL * .5), (CUFF, -SL))
    _, fr = poses()
    for sd, k in (('L', 1), ('R', -1)):
        M = fr[0]['ua' + sd]

        def place(q, k=k, M=M):
            a = q[0] / np.interp(-q[1], -sb[:, 1], sb[:, 0]) * np.pi
            return (M @ np.array([k * np.cos(a) * .082, -(.17 - q[1]), -np.sin(a) * .082, 1]))[:3]
        G.piece_('sleeve' + sd, {'capF': (c[:m + 1], na), 'capB': (c[m:], na), 'seamB': (sb, None), 'open': (np.array([(CUFF, -SL), (-CUFF, -SL)]), None), 'seamF': (mir(sb), None)}, place, flip=k < 0)
        G.sew(('sleeve' + sd, 'capF'), ('front', 'arm' + sd), flip=(sd == 'L'))
        G.sew(('sleeve' + sd, 'capB'), ('back', 'arm' + sd), flip=(sd == 'R'))
        G.sew(('sleeve' + sd, 'seamF'), ('sleeve' + sd, 'seamB'), flip=True)
        G.sew(('front', 'sh' + sd), ('back', 'sh' + sd))
        G.sew(('front', 'side' + sd), ('back', 'side' + sd))
    return G.build()


def tucked(G, start, frames):
    """Moves the tucked edge from where it is to just inside the waistband, gathered a little."""
    e = G.edges['front', 'tuck']
    W = np.load('/tmp/g/fairfax.npz')['X']
    W = W[(abs(W[:, 1] - IN) < .012) & (W[:, 0] > -.02) & (W[:, 2] > -.02)] * [.945, 1, .945]  # as slim as export.py makes them
    a = np.arctan2(W[:, 0], W[:, 2])
    t = np.linspace(0, 1.4, 60)
    R = np.array([np.median(np.hypot(*W[abs(a - v) < .08][:, [0, 2]].T)) for v in t]) - .006
    ring = np.c_[R * np.sin(t), R * np.cos(t)]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
    s = .012 + (G.uv[e][:, 0] - .018) * .68
    to = np.c_[np.interp(s, L, ring[:, 0]), np.full(len(s), IN), np.interp(s, L, ring[:, 1])]
    n = [0]

    def at(_):
        k = min(1, n[0] / max(frames, 1))
        n[0] += 1
        k = k * k * (3 - 2 * k)
        return start[G.map[e]] * (1 - k) + to * k
    return [(G.map[e], at)]


def run(tuck=False, h1=.0165, h2=.0088):
    _, fr = poses()

    def bodyof(t):
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        return over(body(m, build=.012, waist=.012, hip=.012, fore=.012), '/tmp/g/fairfax.npz')
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    kw = dict(bend=2.2e-7, stretch=8e-9, gap=.006, log=True)
    G = shirt(h1, tuck)
    X = simulate(G, [0] * 40 + ease(0, 1, 60) + [1] * 70, bodyof, pins=tucked(G, G.X.copy(), 36) if tuck else None, **kw)
    F = shirt(h2, tuck)
    F.X = refine(G, F, X)
    F.X = simulate(F, [1] * 70, bodyof, pins=tucked(F, F.X.copy(), 0) if tuck else None, relax=3, subs=30, damp=2.5, **kw)
    return F


if __name__ == '__main__':
    tuck = 'tuck' in sys.argv
    F = run(tuck)
    strip(F, 'foldhem', [[('front', 'hemR', False), ('back', 'hem', True), ('front', 'hemL', False)] if tuck else [('front', 'hem', False), ('back', 'hem', True)]], FOLD)
    # the open front edge, turned back a little
    strip(F, 'foldneck', [[('front', 'neckR', False), ('front', 'neckL', False)]], FOLD[:4] + [(.02, -.003)])
    collar(F, [('front', 'neckL', False, (.69, 1)), ('back', 'neckL', True, (0, 1)), ('back', 'neckR', True, (0, 1)), ('front', 'neckR', False, (0, .31))], stand=.03, fall=.048, point=.026, taper=.55)
    # sleeves turned up over themselves, loosely
    strip(F, 'foldsleeve', [[('sleeveL', 'open', False)], [('sleeveR', 'open', False)]],
          [(0.05, 0.003), (0.0555, 0.004), (0.055, 0.008), (0.049, 0.0105), (0.034, 0.0115), (0.018, 0.012), (0.005, 0.0105), (-0.002, 0.007), (-0.003, 0.002), (0, -0.002), (0.012, -0.003), (0.03, -0.002)])
    save(f"/tmp/g/shirt{'tuck' * tuck}.npz", F)
    print(len(F.X), len(F.T))
