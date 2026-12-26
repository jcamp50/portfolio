"""T-shirts and jerseys: python tee.py tee | bayern | run | tank

tee: Uniqlo U crew neck (heavy jersey, boxy, set-in sleeves, wide rib collar); bayern: 2017/18 home shirt; run: light running shirt; tank: basketball jersey."""
import sys
import numpy as np
from cloth import *

RIB = .022                     # collar height
NECK, SH = .074, .246          # half neck opening, half shoulder width
CH, LEN = .298, .70            # half chest width, body length from the neck point
SL, BI, CUFF = .192, .216, .2  # sleeve length (under the cap), half widths at the biceps and the opening


STYLES = {'tee': {}, 'bayern': dict(len_=.715, ch=.29, sh=.232, sl=.195, cuff=.176), 'run': dict(len_=.69, ch=.276, sh=.224, sl=.122, cuff=.166)}
BEND = {'tee': 4e-7, 'bayern': 5e-7, 'run': 7e-7, 'tank': 5e-7}


def tank(h):
    """Basketball jersey: wide straps, deep armholes, open sides below the hip."""
    G = Garment(h)
    N, S, C, L = .088, .17, .288, .735
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((S, -.034), (S - .022, -.12), (S - .008, -.2), (S + .04, -.262), (C, -.30))
    shl, side = np.array([(N, -.004), (S, -.034)]), np.array([(C, -.30), (C + .004, -L)])
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    for name, z, drop in (('front', 1, .135), ('back', -1, .05)):
        neck = curve((-N, -.004), (-N * .88, -drop * .55), (-N * .5, -drop * .93), (0, -drop), (N * .5, -drop * .93), (N * .88, -drop * .55), (N, -.004))

        def place(q, z=z):
            x, y = q
            k = np.clip(-(y + .02) / .2, 0, 1)
            return x * (.86 + .14 * (1 - k)), 1.505 + y, z * .165 * np.sqrt(max(0, 1 - (x / (C + .008)) ** 2)) * (.25 + .75 * k)
        G.piece_(name, {'neck': (neck, None), 'shL': (shl, n(shl)), 'armL': (arm, n(arm)), 'sideL': (side, n(side)), 'hem': (np.array([side[-1], side[-1] * [-1, 1]]), None),
                        'sideR': (mir(side), n(side)), 'armR': (mir(arm), n(arm)), 'shR': (mir(shl), n(shl))}, place, flip=z < 0)
    for s in 'LR':
        G.sew(('front', 'sh' + s), ('back', 'sh' + s))
        G.sew(('front', 'side' + s), ('back', 'side' + s))
    return G.build()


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


def run(style='tee', h1=.016, h2=.008):
    make = tank if style == 'tank' else lambda h: tee(h, **STYLES[style])
    bend = BEND[style]
    bones, fr = poses()

    def bodyof(t):
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        return over(body(m, build=.015, waist=.024, hip=.014, fore=.012), '/tmp/g/fairfax.npz')
    G = make(h1)
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    X = simulate(G, [0] * 40 + ease(0, 1, 60) + [1] * 60, bodyof, bend=bend, stretch=1e-8, log=True, gap=.005)
    F = make(h2)
    F.X = refine(G, F, X)
    X = simulate(F, [1] * 70, bodyof, bend=bend, stretch=1e-8, relax=3, log=True, gap=.005, subs=30, damp=2.5)
    F.X = X
    return F


FOLD = [(0, 0), (-.0012, -.001), (0, -.0026), (.012, -.003), (.022, -.003)]  # cloth turned in at an opening


def finish(F, hem=True):
    """Turned-in edges, so openings have thickness."""
    if 'sleeveL' not in F.names:
        strip(F, 'foldhem', [[('front', 'hem', False), ('back', 'hem', True)]], FOLD)
        strip(F, 'foldneck', [[('front', 'neck', False), ('back', 'neck', True)]], FOLD)
        strip(F, 'foldarm', [[('front', 'arm' + s, False), ('back', 'arm' + s, True)] for s in 'LR'], FOLD)
        return
    if hem:
        strip(F, 'foldhem', [[('front', 'hem', False), ('back', 'hem', True)]], FOLD)
        strip(F, 'foldsleeve', [[('sleeveL', 'open', False)], [('sleeveR', 'open', False)]], FOLD)
    strip(F, 'foldneck', [[('ribfront', 'top', False), ('ribback', 'top', True)]], FOLD[:4] + [(.018, -.003)])


if __name__ == '__main__':
    st = sys.argv[1] if len(sys.argv) > 1 else 'tee'
    F = run(st)
    finish(F)
    save(f'/tmp/g/{st}.npz', F)
    print(len(F.X), len(F.T))
