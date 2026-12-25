"""White oxford shirt, worn easy: straight cut, top button undone, sleeves turned up below the elbow.

python shirt.py        hanging free (on the rack, and with no trousers on)
python shirt.py tuck   my left side pushed into the waistband, the button side left out with its corner swinging"""
import sys
import numpy as np
from scipy.optimize import brentq
from scipy.spatial import cKDTree
from cloth import *
from tee import FOLD

NECK, SH, CH, LEN, DIP = .068, .238, .292, .615, .07  # LEN is at the side seam, DIP how much lower the tails hang
SL, CAP, CUFF, OPEN = .30, .085, .148, .2            # sleeve below the cap, cap height, half opening, depth of the open neck
TUCK, IN, BACK = -.545, 1.021, .08  # where the tucked side enters the trousers: on the pattern, its height, and how far round the back it goes
SWING = .75  # how far the loose corner swings out for each metre it hangs


def swing(p):
    """The loose front below the tuck, as it hangs: sheared away from the tuck. unswing() is the way back, for the painted sheet."""
    a = SWING * np.clip(TUCK - p[:, 1], 0, None)
    return np.c_[p[:, 0] - a * (p[:, 0] + CH) / CH, p[:, 1]]


def unswing(p):
    a = SWING * np.clip(TUCK - p[:, 1], 0, None)
    return np.c_[(p[:, 0] + a) / (1 - a / CH), p[:, 1]]


def shirt(h, tuck=False):
    G = Garment(h)
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((SH, -.05), (SH - .012, -.13), (SH - .002, -.2), (CH, -.262))
    nf = curve((0, -OPEN), (.008, -OPEN + .034), (.0185, -.122), (.031, -.080), (.054, -.043), (NECK, 0), n=40)
    nb = curve((0, -.024), (NECK * .7, -.017), (NECK, 0), n=40)
    shl, side = np.array([(NECK, 0), (SH, -.05)]), np.array([(CH, -.262), (CH, -LEN)])
    tail = curve((CH, -LEN), (CH * .86, -LEN - DIP * .28), (CH * .6, -LEN - DIP * .9), (0, -LEN - DIP), (-CH * .6, -LEN - DIP * .9), (-CH * .86, -LEN - DIP * .28), (-CH, -LEN), n=16)
    hem = {1: {'hem': (tail, None)}, -1: {'hem': (tail, None)}}
    if tuck:  # what is inside the trousers is left out; the button side hangs down from there by its own front edge
        loose = np.vstack([[(.018, TUCK)], curve((.0175, -LEN - .02), (.0165, -LEN - DIP + .006), (.0105, -LEN - DIP), (-CH * .3, -LEN - DIP * .99), (-CH * .6, -LEN - DIP * .9), (-CH * .86, -LEN - DIP * .28), (-CH, -LEN), n=16)])
        b = CH - BACK
        hem = {1: {'tuck': (np.array([(CH, TUCK), (.018, TUCK)]), None), 'hem': (swing(loose), None)},
               -1: {'tuck': (np.array([(CH, TUCK), (b, TUCK)]), None), 'hem': (np.vstack([[(b, TUCK)], curve((b - .012, -LEN), (b - .05, -LEN - DIP * .75), (0, -LEN - DIP), (-CH * .6, -LEN - DIP * .9), (-CH * .86, -LEN - DIP * .28), (-CH, -LEN), n=16)]), None)}}
    left = np.array([(CH, -.262), (CH, TUCK)]) if tuck else side
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    na, ns, nd, Y0 = n(arm), n(shl), n(side), 1.507
    for name, z, neck in (('front', 1, nf), ('back', -1, nb)):
        def place(q, z=z):
            x, y = q
            k = np.clip(-(y + .02) / .2, 0, 1)
            return x * (.86 + .14 * (1 - k)), Y0 + y, z * .178 * np.sqrt(max(0, 1 - (x / (CH + .004)) ** 2)) * (.25 + .75 * k)
        G.piece_(name, {'neckR': (mir(neck), None), 'neckL': (neck, None), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (left, n(left)), **hem[z],
                        'sideR': (mir(side), nd), 'armR': (mir(arm), na), 'shR': (mir(shl), ns)}, place, flip=z < 0)
    L = length(arm)
    capf = lambda b: curve((-b, 0), (-b * .62, CAP * .3), (-b * .3, CAP * .84), (0, CAP), (b * .3, CAP * .84), (b * .62, CAP * .3), (b, 0))
    b = brentq(lambda b: length(capf(b)) - 2 * L, .06, .5)
    c, m = capf(b), len(capf(b)) // 2
    sb = curve((b, 0), (b * .5 + CUFF * .5, -SL * .5), (CUFF, -SL))
    _, fr = poses()
    for sd, k in (('L', 1), ('R', -1)):
        M = fr[0]['ua' + sd]

        def place(q, k=k, M=M):
            a = q[0] / np.interp(-q[1], -sb[:, 1], sb[:, 0]) * np.pi
            w = .08 if q[1] > -SL * .55 else .064
            return (M @ np.array([k * np.cos(a) * w, -(.17 - q[1]), -np.sin(a) * w, 1]))[:3]
        G.piece_('sleeve' + sd, {'capF': (c[:m + 1], na), 'capB': (c[m:], na), 'seamB': (sb, None), 'open': (np.array([(CUFF, -SL), (-CUFF, -SL)]), None), 'seamF': (mir(sb), None)}, place, flip=k < 0)
        G.sew(('sleeve' + sd, 'capF'), ('front', 'arm' + sd), flip=(sd == 'L'))
        G.sew(('sleeve' + sd, 'capB'), ('back', 'arm' + sd), flip=(sd == 'R'))
        G.sew(('sleeve' + sd, 'seamF'), ('sleeve' + sd, 'seamB'), flip=True)
        G.sew(('front', 'sh' + sd), ('back', 'sh' + sd))
        G.sew(('front', 'side' + sd), ('back', 'side' + sd))
    return G.build()


def tucked(G, start, frames):
    """Moves the tucked edge from where it is to just inside the waistband, gathered a little."""
    W = np.load('/tmp/g/fairfax.npz')['X']
    W = W[(abs(W[:, 1] - IN) < .012) & (W[:, 0] > -.02)] * [.945, 1, .945]  # as slim as export.py makes them
    a = np.arctan2(W[:, 0], W[:, 2])
    t = np.linspace(0, 2.6, 110)
    R = np.array([np.median(np.hypot(*W[abs(a - v) < .08][:, [0, 2]].T)) for v in t]) - .006
    ring = np.c_[R * np.sin(t), R * np.cos(t)]
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))]
    k = (np.interp(np.pi / 2, t, L) - .012) / (CH - .018)
    n = [0, 0]

    def pin(j, piece):
        e = G.edges[piece, 'tuck']
        x = G.uv[e][:, 0]
        s = .012 + ((x if piece == 'front' else 2 * CH - x) - .018) * k
        to = np.c_[np.interp(s, L, ring[:, 0]), np.full(len(s), IN), np.interp(s, L, ring[:, 1])]

        def at(_):
            f = min(1, n[j] / max(frames, 1))
            n[j] += 1
            f = f * f * (3 - 2 * f)
            return start[G.map[e]] * (1 - f) + to * f
        return G.map[e], at
    print('gather', round(k, 3))
    return [pin(0, 'front'), pin(1, 'back')]


def run(tuck=False, h1=.0165, h2=.0088):
    _, fr = poses()

    def bodyof(t):
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        return over(body(m, build=.012, waist=.012, hip=.012, fore=.003), '/tmp/g/fairfax.npz')
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    kw = dict(bend=2.2e-7, stretch=8e-9, gap=.006, log=True)
    G = shirt(h1, tuck)
    X = simulate(G, [0] * 40 + ease(0, 1, 60) + [1] * 70, bodyof, pins=tucked(G, G.X.copy(), 36) if tuck else None, **kw)
    F = shirt(h2, tuck)
    F.X = refine(G, F, X)
    F.X = simulate(F, [1] * 70, bodyof, pins=tucked(F, F.X.copy(), 0) if tuck else None, relax=3, subs=30, damp=2.5, **kw)
    return F


def lay(F, gap=.0035):
    """Rests the turned down collar on the shirt instead of letting its points sink in."""
    k = F.piece == F.names.index('collar')
    i, g = F.map[k], F.uv[k]
    n = int((g[:, 1] == g[0, 1]).sum())
    P = F.X[i].reshape(-1, n, 3)
    on = np.isin(F.piece[F.tri[:, 0]], [F.names.index('front'), F.names.index('back')])
    T = F.T[on]
    N, v = vertex_normals(F.X, T), np.unique(T)
    tree = cKDTree(F.X[v])
    fall = range(len(P) - 8, len(P))  # from just under the fold to the edge, then the underside
    move = np.zeros(P.shape)
    for r in fall:
        d, j = tree.query(P[r], 6)
        w = 1 / (d + .002)
        w /= w.sum(1, keepdims=True)
        q, m = (F.X[v[j]] * w[..., None]).sum(1), (N[v[j]] * w[..., None]).sum(1)
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        h = ((P[r] - q) * m).sum(1)
        want = gap if r >= len(P) - 2 else gap * 2
        move[r] = np.clip(want - h, 0, .03)[:, None] * m * (d[:, :1] < .04)
    soft = move
    for _ in range(4):  # as one piece of cloth, not point by point
        a = np.pad(soft, ((0, 0), (1, 1), (0, 0)), 'edge')
        soft = (a[:, :-2] + 2 * soft + a[:, 2:]) / 4
    P += np.where(np.linalg.norm(soft, axis=2, keepdims=True) > np.linalg.norm(move, axis=2, keepdims=True), soft, move)
    P[-2:, [0, -1]] = P[[-3, -4]][:, [0, -1]]  # close the two short ends
    F.X[i] = P.reshape(-1, 3)


def elbows(F, room=.007):
    """Extra room round the elbows, so they stay covered when the arms bend."""
    m = poses()[1][-1]
    for sd in 'LR':
        i = np.unique(F.map[F.piece == F.names.index('sleeve' + sd)])
        o, ax = m['fa' + sd][:3, 3], m['fa' + sd][:3, 1]
        d = F.X[i] - o
        a = d @ ax
        r = d - a[:, None] * ax
        F.X[i] += r / np.linalg.norm(r, axis=1, keepdims=True) * (room * np.exp(-(a / .055) ** 2))[:, None]


def finish(F, tuck):
    elbows(F)
    if tuck:
        k = (F.piece == F.names.index('front')) & (F.uv[:, 1] < TUCK - 1e-5)
        F.uv[k] = unswing(F.uv[k])
    strip(F, 'foldhem', [[('front', 'hem', False), ('back', 'hem', True)]], FOLD)
    # the open front edge, turned back a little
    strip(F, 'foldneck', [[('front', 'neckR', False), ('front', 'neckL', False)]], FOLD[:4] + [(.02, -.003)])
    collar(F, [('front', 'neckL', False, (.57, 1)), ('back', 'neckL', True, (0, 1)), ('back', 'neckR', True, (0, 1)), ('front', 'neckR', False, (0, .43))], stand=.031, fall=.056, point=.042, spread=.5, taper=.6)
    lay(F)
    # sleeves turned up over themselves, loosely
    strip(F, 'foldsleeve', [[('sleeveL', 'open', False)], [('sleeveR', 'open', False)]],
          [(0.05, 0.003), (0.0555, 0.004), (0.055, 0.008), (0.049, 0.0105), (0.034, 0.0115), (0.018, 0.012), (0.005, 0.0105), (-0.002, 0.007), (-0.003, 0.002), (0, -0.002), (0.012, -0.003), (0.03, -0.002)])
    save(f"/tmp/g/shirt{'tuck' * tuck}.npz", F)


if __name__ == '__main__':
    tuck = 'tuck' in sys.argv
    finish(run(tuck), tuck)
