"""White oxford shirt, worn loose: untucked with a curved hem, top buttons open, sleeves rolled to the elbow."""
import numpy as np
from scipy.optimize import brentq
from cloth import *
from tee import FOLD

NECK, SH, CH, LEN, DIP = .078, .262, .322, .70, .085  # LEN is at the side seam, DIP how much lower the tails hang
SL, CAP, CUFF, OPEN = .215, .085, .152, .165          # sleeve below the cap, cap height, half opening, depth of the open neck


def shirt(h):
    G = Garment(h)
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((SH, -.05), (SH - .012, -.13), (SH - .002, -.2), (CH, -.262))
    nf = curve((0, -OPEN), (.014, -OPEN * .62), (NECK * .72, -.05), (NECK, 0), n=40)
    nb = curve((0, -.024), (NECK * .7, -.017), (NECK, 0), n=40)
    shl, side = np.array([(NECK, 0), (SH, -.05)]), np.array([(CH, -.262), (CH, -LEN)])
    tail = curve((CH, -LEN), (CH * .86, -LEN - DIP * .28), (CH * .6, -LEN - DIP * .9), (0, -LEN - DIP), (-CH * .6, -LEN - DIP * .9), (-CH * .86, -LEN - DIP * .28), (-CH, -LEN), n=16)
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    na, ns, nd, Y0 = n(arm), n(shl), n(side), 1.507
    for name, z, neck in (('front', 1, nf), ('back', -1, nb)):
        def place(q, z=z):
            x, y = q
            k = np.clip(-(y + .02) / .2, 0, 1)
            return x * (.86 + .14 * (1 - k)), Y0 + y, z * .178 * np.sqrt(max(0, 1 - (x / (CH + .004)) ** 2)) * (.25 + .75 * k)
        G.piece_(name, {'neckR': (mir(neck), None), 'neckL': (neck, None), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (side, nd), 'hem': (tail, None),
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


def run(h1=.0165, h2=.0088):
    _, fr = poses()

    def bodyof(t):
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        return over(body(m, build=.012, waist=.012, hip=.012, fore=.012), '/tmp/g/fairfax.npz')
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    kw = dict(bend=2.2e-7, stretch=8e-9, gap=.006, log=True)
    G = shirt(h1)
    X = simulate(G, [0] * 40 + ease(0, 1, 60) + [1] * 70, bodyof, **kw)
    F = shirt(h2)
    F.X = refine(G, F, X)
    F.X = simulate(F, [1] * 70, bodyof, relax=3, subs=30, damp=2.5, **kw)
    return F


if __name__ == '__main__':
    F = run()
    strip(F, 'foldhem', [[('front', 'hem', False), ('back', 'hem', True)]], FOLD)
    # the open front edge, turned back a little
    strip(F, 'foldneck', [[('front', 'neckR', False), ('front', 'neckL', False)]], FOLD[:4] + [(.02, -.003)])
    collar(F, [('front', 'neckL', False, (.55, 1)), ('back', 'neckL', True, (0, 1)), ('back', 'neckR', True, (0, 1)), ('front', 'neckR', False, (0, .45))], stand=.03, fall=.048, point=.026, taper=.55)
    # sleeves turned up over themselves, loosely
    strip(F, 'foldsleeve', [[('sleeveL', 'open', False)], [('sleeveR', 'open', False)]],
          [(0.05, 0.003), (0.0555, 0.004), (0.055, 0.008), (0.049, 0.0105), (0.034, 0.0115), (0.018, 0.012), (0.005, 0.0105), (-0.002, 0.007), (-0.003, 0.002), (0, -0.002), (0.012, -0.003), (0.03, -0.002)])
    save('/tmp/g/shirt.npz', F)
    print(len(F.X), len(F.T))
