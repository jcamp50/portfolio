"""Hooded down jacket, worn open over whatever top is on: python puffer.py

The shell is draped as one smooth layer that stands off the body by half its filling. The down is added afterwards: puff() swells the cloth
between the quilting lines, on the hanging jacket here and again on the raised-arm drapes in raise.py."""
import sys
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import brentq
from scipy.spatial import cKDTree
from cloth import *

NECK, SH, CH, LEN = .088, .252, .288, .655
OPEN, WIDE, DROP = .012, .040, .040  # what is left out at the front edge, since it never closes, at the neck and at the hem, and how much lower the front hem is cut
SL, CAP, CUFF, CW, CUFFH = .398, .100, .165, .126, .03  # sleeve below the cap, cap height, half opening, half elastic cuff and its height
LINES = (-.178, -.300, -.421, -.542)          # quilting, down the body
ARMS = (-.010, -.112, -.208, -.304)           # and down the sleeves
FULL = dict(front=.021, back=.022, sleeve=.019, cuff=.004)
OFF = .017  # how far the middle of the filling is from what is underneath


def rows(lines, x0, x1, h):
    n = max(2, round((x1 - x0) / h))
    at = np.linspace(x0, x1, n + 1)
    mid = (at[1:] + at[:-1]) / 2
    return np.array([(x, y + d) for y in lines for d, line in ((0, at), (.0072, mid), (-.0072, mid)) for x in line])


def puffer(h):
    G = Garment(h)
    n = lambda l: max(2, round(length(l) / h))
    arm = curve((SH, -.058), (SH - .010, -.135), (SH - .001, -.225), (CH, -.292))
    nf = curve((OPEN, -.082), (NECK * .82, -.05), (NECK, 0), n=40)
    nb = curve((0, -.026), (NECK * .7, -.018), (NECK, 0), n=40)
    shl, side = np.array([(NECK, 0), (SH, -.058)]), np.array([(CH, -.292), (CH - .008, -LEN)])
    mir = lambda l: np.asarray(l)[::-1] * [-1, 1]
    na, ns, nd, nh, nnf, nnb = n(arm), n(shl), n(side), round((CH - WIDE) / h), n(nf), n(nb)
    Y0 = 1.516

    def place(q, z):
        x, y = q
        k = np.clip(-(y + .02) / .2, 0, 1)
        a = abs(x) / (CH + .004)
        if z > 0:  # the fronts start apart
            a = .1 + .9 * a
        return np.sign(x or 1) * a * (CH + .004) * (.86 + .14 * (1 - k)), Y0 + y, z * .19 * np.sqrt(max(0, 1 - a ** 2)) * (.25 + .75 * k)
    w = CH - .008
    zip_ = np.array([(WIDE, -LEN - DROP), (OPEN, -.082)])
    low = curve((w, -LEN), (w * .6, -LEN - DROP * .55), (WIDE, -LEN - DROP))
    L = {'neckL': (nf, nnf), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (side, nd), 'hem': (low, nh), 'zip': (zip_, None)}
    R = {'neckR': (mir(nf), nnf), 'zip': (mir(zip_), None), 'hem': (mir(low), nh), 'sideR': (mir(side), nd), 'armR': (mir(arm), na), 'shR': (mir(shl), ns)}
    q = rows(LINES, OPEN, CH, h)
    G.piece_('frontL', L, lambda p: place((max(p[0], 1e-6), p[1]), 1), extra=q)
    G.piece_('frontR', R, lambda p: place((min(p[0], -1e-6), p[1]), 1), extra=q * [-1, 1])
    nh = round(CH / h)
    G.piece_('back', {'neckR': (mir(nb), nnb), 'neckL': (nb, nnb), 'shL': (shl, ns), 'armL': (arm, na), 'sideL': (side, nd), 'hem': (np.array([(w, -LEN), (-w, -LEN)]), 2 * nh),
                      'sideR': (mir(side), nd), 'armR': (mir(arm), na), 'shR': (mir(shl), ns)}, lambda p: place(p, -1), flip=True, extra=rows(LINES, -CH, CH, h))
    A = length(arm)
    capf = lambda b: curve((-b, 0), (-b * .62, CAP * .3), (-b * .3, CAP * .84), (0, CAP), (b * .3, CAP * .84), (b * .62, CAP * .3), (b, 0))
    b = brentq(lambda b: length(capf(b)) - 2 * A, .1, .5)
    assert b > .21, b  # an arm has to fit
    c, m = capf(b), len(capf(b)) // 2
    sb, no = curve((b, 0), (b * .93, -SL * .45), (CUFF, -SL)), round(2 * CUFF / h)
    _, fr = poses()
    for sd, k in (('L', 1), ('R', -1)):
        M = fr[0]['ua' + sd]

        def put(q, half, k=k, M=M):
            a = q[0] / half * np.pi
            r = .086 if q[1] > -SL * .7 else .068
            return (M @ np.array([k * np.cos(a) * r, -(.17 - q[1]), -np.sin(a) * r, 1]))[:3]
        half = lambda y: np.interp(-y, -sb[:, 1], sb[:, 0])
        G.piece_('sleeve' + sd, {'capF': (c[:m + 1], na), 'capB': (c[m:], na), 'seamB': (sb, None), 'open': (np.array([(CUFF, -SL), (-CUFF, -SL)]), no), 'seamF': (mir(sb), None)},
                 lambda q: put(q, half(q[1])), flip=k < 0, extra=np.vstack([rows((y,), -half(min(y, 0)), half(min(y, 0)), h) for y in ARMS]))
        G.piece_('cuff' + sd, {'top': (np.array([(CW, 0), (-CW, 0)]), no), 'l': (np.array([(-CW, 0), (-CW, -CUFFH)]), None), 'edge': (np.array([(-CW, -CUFFH), (CW, -CUFFH)]), no), 'r': (np.array([(CW, -CUFFH), (CW, 0)]), None)},
                 lambda q: put((q[0], q[1] - SL), CW), flip=k < 0)
        G.sew(('sleeve' + sd, 'open'), ('cuff' + sd, 'top'))
        G.sew(('cuff' + sd, 'l'), ('cuff' + sd, 'r'), flip=True)
        G.sew(('sleeve' + sd, 'capF'), ('front' + sd, 'arm' + sd), flip=(sd == 'L'))
        G.sew(('sleeve' + sd, 'capB'), ('back', 'arm' + sd), flip=(sd == 'R'))
        G.sew(('sleeve' + sd, 'seamF'), ('sleeve' + sd, 'seamB'), flip=True)
        G.sew(('front' + sd, 'sh' + sd), ('back', 'sh' + sd))
        G.sew(('front' + sd, 'side' + sd), ('back', 'side' + sd))
    return G.build()


def bodyof(fr, grow=dict(torso=.012, build=.028, hip=.014, waist=.012, fore=.006)):
    def at(t):
        f = t * (len(fr) - 1)
        i = min(int(f), len(fr) - 2)
        m = {b: fr[i][b] + (fr[i + 1][b] - fr[i][b]) * (f - i) for b in fr[0]}
        A, S, c = over(body(m, **grow), '/tmp/g/fairfax.npz', slack=.004)
        A[[0, 1, 2, 8, 9, 10], 6:] -= .012  # the filling is thinner on the arms
        return A, S, c
    return at


def guide(G, end, wide=(.060, .085), hold=0.):
    """Keep the neckline round the neck, as the weight of the hood does, and the two fronts apart. hold: what stays of the second to the end."""
    E = [(G.map[G.edges['front' + s, 'zip']], G.uv[G.edges['front' + s, 'zip']][:, 1], k) for s, k in (('L', 1), ('R', -1))]

    N = {}
    for p, k, (a, b) in (('frontL', 1, 'LL'), ('frontR', -1, 'RR'), ('back', 1, 'LL'), ('back', -1, 'RR')):
        e = G.edges[p, 'neck' + a]
        for i, (x, y) in zip(G.map[e], G.uv[e]):
            f = np.clip((abs(x) - OPEN) / (NECK - OPEN), 0, 1) if p != 'back' else abs(x) / NECK
            N[i] = (k * (.084 + (.096 - .084) * f), .104 * np.sqrt(1 - f ** 2)) if p != 'back' else (k * .094 * np.sin(f * np.pi / 2), -.088 * np.cos(f * np.pi / 2))
    ni, nt = np.array(list(N)), np.array(list(N.values()))

    def cb(q, X, V):
        if q > 8:
            X[ni[:, None], [0, 2]] += (nt - X[ni[:, None], [0, 2]]) * .4
            V[ni] *= .6
        for i, y, k in E:
            f = max(hold, .3 * min(1, max(0, end - q) / 30))
            x = k * np.interp(-y, (.082, LEN + DROP), wide)
            X[i, 0] += (x - X[i, 0]) * f
            V[i, 0] *= 1 - f
    return cb


BEND = 3e-9


def field(uv, piece, names, sides):
    """How far the filling lifts each pattern point, in metres."""
    H = np.zeros(len(uv))
    dist = lambda key, p: cKDTree(resample(np.array(sides[key]), 160)).query(p)[0]
    rise = lambda d, r: np.sqrt(np.clip(1 - (1 - np.clip(d / r, 0, 1)) ** 2, 0, 1))  # round, as if blown up
    rng = np.random.default_rng(3)
    for k, name in enumerate(names):
        i = np.flatnonzero(piece == k)
        kind = next((a for a in FULL if name.startswith(a)), None)
        if kind is None or not len(i):
            continue
        p = uv[i]
        y = p[:, 1]
        if kind in ('front', 'back', 'sleeve'):
            top, low = (.10, -SL) if kind == 'sleeve' else (.02, -LEN)
            L = np.array([top, *(ARMS if kind == 'sleeve' else LINES), low - DROP * (kind == 'front')])
            j = np.clip(np.searchsorted(-L, -y, side='right') - 1, 0, len(L) - 2)
            t = np.clip((L[j] - y) / (L[j] - L[j + 1]), 0, 1)  # 0 at the line above, 1 at the line below: the down settles low
            t = t ** 1.18
            h = np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0, 1)) ** .85
            if kind != 'sleeve':  # nothing is stitched across the shoulders
                h = np.where(j == 0, rise(y - L[1], .06) * (.8 - .4 * np.clip((y + .1) / .1, 0, 1)), h)
            else:
                h = np.where(j == 0, rise(y - L[1], .055), h)
            for ph, a, f in rng.uniform(size=(3, 3)):  # no two pockets hold quite the same
                h = h * (1 + .07 * np.sin(p[:, 0] * (12 + 22 * f) + j * 9 * a + ph * 6.3))
            ends = [e for e in ('armL', 'armR', 'capF', 'capB', 'zip', 'neckL', 'neckR', 'hem', 'open') if f'{name}.{e}' in sides]
            for e in ends:
                flat, wide = {'zip': (.008, .032), 'hem': (.004, .035)}.get(e, (0, .035))
                h = h * (.12 * (not flat) + (1 - .12 * (not flat)) * rise(dist(f'{name}.{e}', p) - flat, wide))
        else:
            h = np.sin(np.clip(-y / CUFFH, 0, 1) * np.pi) - 1.6 * np.clip(-y / CUFFH * 2.5, 0, 1)  # elastic: it closes round the wrist
        H[i] = h * FULL[kind]
    return H


def plump(X, T, rounds=30):
    """A filled pocket cannot hold a small fold: take them out without shrinking the jacket. Open edges stay where they are."""
    e, c = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0, return_counts=True)
    d = np.bincount(e.ravel(), minlength=len(X))[:, None]
    free = np.ones((len(X), 1))
    free[np.unique(e[c == 1])] = 0
    X = X.copy()
    for _ in range(rounds):
        for k in (.6, -.62):
            S = np.zeros_like(X)
            np.add.at(S, e[:, 0], X[e[:, 1]])
            np.add.at(S, e[:, 1], X[e[:, 0]])
            X += k * free * (S / np.maximum(d, 1) - X) * (d > 0)
    return X


def swell(X, T, H, mp):
    """X with the filling in it. T: only the shell. H per pattern point, averaged where pieces are sewn together."""
    X = plump(X, T)
    n = len(X)
    c = np.bincount(mp, minlength=n)
    h = np.bincount(mp, H, n) / np.maximum(c, 1)
    N = vertex_normals(X, T)
    E = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    for _ in range(12):  # the way out follows the body of the jacket, not its small folds
        S = N.copy()
        np.add.at(S, E[:, 0], N[E[:, 1]])
        np.add.at(S, E[:, 1], N[E[:, 0]])
        N = S / (np.linalg.norm(S, axis=1, keepdims=True) + 1e-12)
    return X + N * h[:, None]


THICK = [(0, 0), (-.0035, -.0015), (-.0055, -.005), (-.004, -.010), (.002, -.0145), (.022, -.016), (.05, -.0165)]  # a filled edge, faced with the same cloth
ZIP = [(0, 0), (-.006, -.0008), (-.0105, -.002), (-.0112, -.0045), (-.006, -.0075), (.002, -.0125), (.02, -.0155), (.055, -.016)]  # and one with a zip in it


def run(h1=.019, h2=.0098):
    _, fr = poses()
    at = bodyof(fr)
    ease = lambda a, b, n: [a + (b - a) * (.5 - .5 * np.cos(np.pi * i / n)) for i in range(n)]
    kw = dict(stretch=1e-8, gap=OFF, log=True)
    G = puffer(h1)
    X = simulate(G, [0] * 45 + ease(0, 1, 60) + [1] * 75, at, relax=14, mu=.5, cb=guide(G, 130, hold=.2), bend=BEND, **kw)
    F = puffer(h2)
    F.X = refine(G, F, X)
    F.X = simulate(F, [1] * 80, at, relax=3, subs=30, damp=2.5, mu=.5, bend=BEND, cb=guide(F, 45, hold=.2), **kw)
    return F


# the hood lies on the back, all of it from one cross-section that changes on the way round the neck: 0 at the zip, 1 at the middle of the back
ROUND = (0, .16, .38, .62, .82, 1)
SHAPE = dict(  # metres out from the neckline and up
    tip=((.026, .034, .052, .078, .106, .118), (.052, .066, .078, .070, .052, .044)),   # the edge that goes round the face
    low=((.004, .006, .014, .030, .050, .058), (.018, .012, -.004, -.024, -.040, -.044)),  # how deep one sees into it
    out=((.046, .056, .082, .122, .158, .170), (.022, .022, .014, -.012, -.036, -.046)),  # the fullest part
    end=((.034, .040, .058, .088, .110, .118), (-.012, -.020, -.040, -.084, -.128, -.142)))  # where it lies down on the jacket
PLY = .022  # thickness of the edge


def hood(F, n=150, m=56):
    ring = [F.X[F.map[F.edges[p, k]]] for p, k in (('frontL', 'neckL'), ('back', 'neckL'), ('back', 'neckR'), ('frontR', 'neckR'))]
    C = ring[0] if ring[0][0][0] < ring[0][-1][0] else ring[0][::-1]
    for q in ring[1:]:
        q = q if np.linalg.norm(q[0] - C[-1]) < np.linalg.norm(q[-1] - C[-1]) else q[::-1]
        C = np.vstack([C, q[1:]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n)
    C = np.stack([np.interp(t, s, C[:, k]) for k in range(3)], 1)
    C = (C + C[::-1] * [-1, 1, 1]) / 2
    for _ in range(30):
        C[1:-1] = C[1:-1] * .5 + (C[2:] + C[:-2]) * .25
    a = 1 - abs(2 * t / t[-1] - 1)
    turn = PchipInterpolator((0, .3, .62, 1), (.62, 1.25, 2.2, np.pi))(a) * np.sign(t[-1] / 2 - t + 1e-9)  # which way is out, from straight ahead round to the back
    o = np.stack([np.sin(turn), 0 * t, np.cos(turn)], 1)
    g = {k: [PchipInterpolator(ROUND, v)(a) for v in q] for k, q in SHAPE.items()}
    rng = np.random.default_rng(5)
    for k, amp in (('tip', .004), ('out', .006), ('end', .004)):  # nobody lays a hood down evenly
        for q in g[k]:
            for f, ph in rng.uniform(size=(3, 2)):
                q += amp / 1.7 * np.sin(a * 0 + t / t[-1] * (6 + 16 * f) + ph * 6.3) * np.sin(a * np.pi / 2)
    P, V = np.zeros((m, n, 3)), np.zeros((m, n))
    seam = np.exp(-((a - .80) / .012) ** 2)  # two seams run from the edge to the back
    for i in range(n):
        tip, low, out, end = (np.array([g[k][0][i], g[k][1][i]]) for k in ('tip', 'low', 'out', 'end'))
        pl = PLY * np.sqrt(np.clip(1 - (1 - min(1, a[i] / .10)) ** 2, .06, 1))  # the front edges are closed flat, for the zip
        mid = (tip + low * [.6, 1]) / 2
        q = np.array([[0, -.004], low * [.6, .35], low + [0, 0] if low[1] < 0 else low, (low + tip) / 2 + [-.2 * pl, 0], tip + [-pl * .5, -pl * .45], tip, tip + [pl * .5, -pl * .5],
                      tip * .5 + out * .5 + [pl * .45, 0], out, out * .35 + end * .65 + [.010, -.004], end, end + [-.03, .012]])
        if a[i] < .10:  # and pinched together there
            f = 1 - np.sqrt(np.clip(1 - (1 - a[i] / .10) ** 2, 0, 1))
            c = tip[None] * np.array([0, .25, .45, .7, .92, 1, .92, .7, .45, .25, .05, 0])[:, None]
            q = q + (c - q) * f * .8
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1) ** .7)]
        fine = CubicSpline(L / L[-1], q)(np.linspace(0, 1, 400))
        l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
        v = np.linspace(0, 1, m) * l[-1]
        p = np.stack([np.interp(v, l, fine[:, k]) for k in (0, 1)], 1)
        d = np.gradient(p, axis=0)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        nr = np.stack([-d[:, 1], d[:, 0]], 1)
        lt = l[np.argmin(((fine - tip) ** 2).sum(1))]
        band = np.exp(-((v - lt - .030) / .0045) ** 2) + np.exp(-((v - lt + .026) / .0045) ** 2) * .6  # the tunnel for the cord
        dent = .0055 * band * min(1, a[i] / .1) + .006 * seam[i] * smooth_(lt + .02, lt + .05, v)
        p = p - nr * dent[:, None]
        P[:, i] = C[i] + o[i] * p[:, :1] + np.array([0, 1, 0]) * p[:, 1:]
        V[:, i] = v - lt
    U = (t - t[-1] / 2) * 1.6  # it is wider at the back than at the neck
    X = np.vstack([P[:, 0], P[:, -1]])
    assert np.isfinite(X).all()
    out = np.zeros_like(P)
    out[-20:-4] = o
    add_grid(F, 'collarhood', P, np.broadcast_to(U, V.shape), V, out)
    return P, V


def tube(F, name, path, radii, sides=8, flat=1.):
    """A cord or a small fitting round a line of points. flat: how thick it is front to back, against its width."""
    path, k = np.array(path, float), np.linspace(0, 2 * np.pi, sides + 1)
    d = np.gradient(path, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    a = np.cross(d, np.where(abs(d[:, 2:]) > .9, [[1., 0, 0]], [[0, 0, 1.]]))
    a /= np.linalg.norm(a, axis=1, keepdims=True)
    b = np.cross(a, d)
    out = np.cos(k)[None, :, None] * a[:, None] + np.sin(k)[None, :, None] * b[:, None] * flat
    out[:, -1] = out[:, 0]
    P = path[:, None] + out * np.array(radii, float)[:, None, None]
    v = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    add_grid(F, name, P, k * max(radii), v, out)


def fittings(F, P):
    """Cord ends with their stoppers at the front of the hood, and the puller of the zip at the hem on the wearer's left."""
    m, n = P.shape[:2]
    for s, j in (('L', 9), ('R', n - 10)):
        if P[0, 9, 0] < 0:
            j = n - 1 - j
        row = np.argmax(P[:, j, 1]) + 9  # on the outside, just below the edge
        p = P[row, j]
        o = np.array([p[0], 0, p[2]]) / np.hypot(p[0], p[2])
        q = p + o * .004
        tube(F, 'collarstop' + s, [q + [0, y, 0] + o * .003 for y in (.0095, .009, .006, -.006, -.009, -.0095)], (1e-4, .004, .0062, .0062, .004, 1e-4), 10)
        for i, (w, l) in enumerate(((-.0035, .052), (.0035, .043))):
            side = np.array([o[2], 0, -o[0]])
            t = np.linspace(0, 1, 9)
            line = [q + side * w * (1 + 1.2 * x) + o * (.003 + .011 * np.sin(min(1, x * 1.3) * np.pi * .55)) - np.array([0, l * x, 0]) for x in t]
            tube(F, f'collarcord{s}{i}', line, [.0016] * 7 + [.0024, .0022], 6)
    e = F.X[F.map[F.edges['frontL', 'zip']]]
    p = e[np.argmin(e[:, 1])] + [-.004, .012, .006]
    tube(F, 'collarslide', [p + [0, y, 0] for y in (.0095, .009, -.009, -.0095)], (1e-4, .0055, .0055, 1e-4), 8, .6)
    tube(F, 'collarpull', [p + [0, -.008 - y, .003] for y in (0, .001, .03, .058, .059)], (1e-4, .0042, .0048, .0048, 1e-4), 8, .3)


smooth_ = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))


def finish(F):
    sides = {f'{p}.{k}': F.uv[i] for (p, k), i in F.edges.items()}
    bare = F.X.copy()
    F.X = swell(F.X, F.T, field(F.uv, F.piece, F.names, sides), F.map)
    strip(F, 'foldzip', [[('frontL', 'zip', False)], [('frontR', 'zip', True)]], ZIP, even=5)
    strip(F, 'foldhem', [[('frontR', 'hem', False), ('back', 'hem', False), ('frontL', 'hem', False)]], THICK, even=3)
    strip(F, 'foldsleeve', [[('cuffL', 'edge', False)], [('cuffR', 'edge', False)]], THICK[:5] + [(.012, -.0145)])
    fittings(F, hood(F)[0])
    F.bare = np.full_like(F.X, np.nan)
    F.bare[:len(bare)] = bare


if __name__ == '__main__':
    if 'dress' in sys.argv:  # only the filling and the trimmings again
        F = puffer(.0098)
        F.X = np.load('/tmp/g/puffer_raw.npz')['X']
    else:
        F = run()
        np.savez('/tmp/g/puffer_raw.npz', X=F.X)
    finish(F)
    save('/tmp/g/puffer.npz', F)
    d = dict(np.load('/tmp/g/puffer.npz'))
    np.savez('/tmp/g/puffer.npz', bare=F.bare, **d)
    print(len(F.X), len(F.T))
