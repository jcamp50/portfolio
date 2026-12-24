"""Uniqlo U crew neck: heavy jersey, boxy, set-in sleeves, wide rib collar."""
import sys
import numpy as np
from cloth import *

RIB = .022                     # collar height
NECK, SH = .074, .238          # half neck opening, half shoulder width
CH, LEN = .272, .70            # half chest width, body length from the neck point
SL, BI, CUFF = .215, .205, .178 # sleeve length (under the cap), half widths at the biceps and the opening

if FULL:
    CH, SH, BI, CUFF, LEN = .294, .246, .216, .19, .712


def tee(h, sl=SL, bi=BI, cuff=CUFF, len_=LEN, ch=CH, sh=SH, cap=.095, hemw=None):
    G = Garment(h)
    hemw = hemw or ch
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((sh, -.042), (sh - .012, -.12), (sh - .002, -.19), (ch, -.245))
    neckF = curve((-NECK, 0), (-NECK * .86, -.042), (0, -.076), (NECK * .86, -.042), (NECK, 0))
    neckB = curve((-NECK, 0), (-NECK * .7, -.02), (0, -.028), (NECK * .7, -.02), (NECK, 0))
    shl = np.array([(NECK, 0), (sh, -.042)])
    side = np.array([(ch, -.245), (hemw, -len_)])
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    na, ns, nd, nb = n(arm), n(shl), n(side), max(4, round(2 * hemw / h))
    for name, z, neck in (('front', 1, neckF), ('back', -1, neckB)):
        def place(q, z=z):
            x, y = q
            k = np.clip(-(y + .02) / .2, 0, 1)
            d = .165 * np.sqrt(max(0, 1 - (x / (ch + .004)) ** 2)) * (.25 + .75 * k) + .0
            w = x * (.86 + .14 * (1 - k))
            return w, 1.505 + y, z * d + (0 if z > 0 else 0)
        s = {'neck': (neck, None), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (side, nd), 'hem': (np.array([(hemw, -len_), (-hemw, -len_)]), nb),
             'sideR': (mir(side), nd), 'armR': (mir(arm), na), 'shR': (mir(shl), ns)}
        # clockwise loop: fine, triangles are re-wound to be counter-clockwise in the pattern
        G.piece_(name, s, place, flip=z < 0)
    # sleeve: v = 0 at the biceps line, cap above, opening below
    from scipy.optimize import brentq
    L = length(arm)
    capf = lambda b: curve((-b, 0), (-b * .62, cap * .3), (-b * .3, cap * .84), (0, cap), (b * .3, cap * .84), (b * .62, cap * .3), (b, 0))
    b = brentq(lambda b: length(capf(b)) - 2 * L * 1.0, .1, .4)
    c = capf(b)
    m = len(c) // 2
    s = {'capF': (c[:m + 1], na), 'capB': (c[m:], na), 'seamB': (np.array([(b, 0), (cuff, -sl + .0)]), None), 'open': (np.array([(cuff, -sl), (-cuff, -sl)]), max(4, round(2 * cuff / h))), 'seamF': (np.array([(-cuff, -sl), (-b, 0)]), None)}
    _, fr = poses()
    for sd, k in (('L', 1), ('R', -1)):
        M = fr[0]['ua' + sd]

        def place(q, k=k, M=M):
            u, v = q
            a = u / b * np.pi  # around the arm: 0 on top, front negative
            r = .075
            # local frame of the upper arm: -y runs down the arm, +z front, outward/top = +x*k
            p = np.array([k * np.cos(a) * r, -(.17 - v) , -np.sin(a) * r, 1])
            return (M @ p)[:3]
        G.piece_('sleeve' + sd, s, place, flip=k < 0)
        F, B = ('front', 'arm' + sd), ('back', 'arm' + sd)
        # arm runs shoulder -> underarm; capF runs underarm -> shoulder; capB shoulder -> underarm. (mirrored side reversed)
        G.sew(('sleeve' + sd, 'capF'), F, flip=(sd == 'L'))
        G.sew(('sleeve' + sd, 'capB'), B, flip=(sd == 'R'))
        G.sew(('sleeve' + sd, 'seamF'), ('sleeve' + sd, 'seamB'), flip=True)
        G.sew(('front', 'sh' + sd), ('back', 'sh' + sd))
        G.sew(('front', 'side' + sd), ('back', 'side' + sd))
    # rib collar: cut a little shorter than the neckline so it pulls in and stands up
    for name, z, neck in (('front', 1, neckF), ('back', -1, neckB)):
        l, m = length(neck), max(2, round(length(neck) / h))
        q = l * .9 / 2
        ring = resample(neck, 200)

        def place(p, z=z, ring=ring, q=q):
            r = ring[int(np.clip((p[0] / q + 1) * 100, 0, 200))]
            return r[0] * .9, 1.505 + r[1] * .8 + p[1], z * .05 * np.sqrt(max(0, 1 - (r[0] / NECK) ** 2))
        c = 'rib' + name
        G.piece_(c, {'seam': (np.array([(-q, 0), (q, 0)]), m), 'r': (np.array([(q, 0), (q * .97, RIB)]), None), 'top': (np.array([(q * .97, RIB), (-q * .97, RIB)]), m), 'l': (np.array([(-q * .97, RIB), (-q, 0)]), None)}, place, flip=z < 0)
        G.sew((c, 'seam'), (name, 'neck'))
    G.sew(('ribfront', 'r'), ('ribback', 'r'))
    G.sew(('ribfront', 'l'), ('ribback', 'l'))
    G.cap = b
    return G.build()


def run(h1=.016, h2=.008, **k):
    bones, fr = poses()

    def bodyof(t):
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        return over(body(m, build=.014, hip=.008) if FULL else body(m), f'/tmp/g/fairfax{TAG}.npz')
    G = tee(h1, **k)
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    X = simulate(G, [0] * 40 + ease(0, 1, 60) + [1] * 60, bodyof, bend=1.2e-6 if FULL else 3e-6, stretch=1e-8, log=True, gap=.005)
    F = tee(h2, **k)
    F.X = refine(G, F, X)
    X = simulate(F, [1] * 70, bodyof, bend=1.2e-6 if FULL else 3e-6, stretch=1e-8, relax=3, log=True, gap=.005, subs=30, damp=2.5)
    F.X = X
    return F


FOLD = [(0, 0), (-.0012, -.001), (0, -.0026), (.012, -.003), (.022, -.003)]  # cloth turned in at an opening


def finish(F, hem=True):
    """Turned-in edges, so openings have thickness."""
    if hem:
        strip(F, 'foldhem', [[('front', 'hem', False), ('back', 'hem', True)]], FOLD)
        strip(F, 'foldsleeve', [[('sleeveL', 'open', False)], [('sleeveR', 'open', False)]], FOLD)
    strip(F, 'foldneck', [[('ribfront', 'top', False), ('ribback', 'top', True)]], FOLD[:4] + [(.018, -.003)])


if __name__ == '__main__':
    import time
    t = time.time()
    F = run()
    finish(F)
    save(f'/tmp/g/tee{TAG}.npz', F)
    print(len(F.X), len(F.T), time.time() - t)
