"""Small cloth simulator for draping sewn garments on the stand-in (XPBD, one iteration per substep).

A garment is a set of flat pattern pieces (metres). Matching seam edges are cut into the same number of
points and welded, so the rest shape of every triangle stays the flat pattern while the mesh is one skin.
"""
import json
import numpy as np
from numba import njit
from scipy.interpolate import PchipInterpolator
from scipy.spatial import Delaunay, cKDTree

POSE = '/tmp/g/pose.json'  # bone matrices written by dump.mjs

# ---------------------------------------------------------------- pattern pieces


def cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def curve(*pts, n=24):
    """Catmull-Rom curve through the points."""
    p = np.array(pts, float)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    for i in range(1, len(q) - 2):
        a, b, c, d = q[i - 1:i + 3]
        for u in np.linspace(0, 1, n, endpoint=False):
            out.append(b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a))))
    out.append(p[-1])
    return np.array(out)


def resample(line, n):
    line = np.asarray(line, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    t = np.linspace(0, s[-1], n + 1)
    return np.c_[np.interp(t, s, line[:, 0]), np.interp(t, s, line[:, 1])]


def length(line):
    return np.linalg.norm(np.diff(np.asarray(line), axis=0), axis=1).sum()


class Garment:
    def __init__(self, h):
        self.h, self.uv, self.x, self.tri, self.piece, self.edges = h, [], [], [], [], {}
        self.count, self.names, self.weld = 0, [], []

    def piece_(self, name, sides, place, flip=False, extra=None):
        """sides: ordered dict side name -> polyline (closed loop, counter-clockwise); place: uv -> 3D start; extra: points the mesh must have."""
        h, loop, idx = self.h, [], {}
        for k, (line, n) in sides.items():
            n = n or max(2, round(length(line) / h))
            p = resample(line, n)
            idx[k] = (len(loop), n)
            loop.extend(p[:-1])
        loop = np.array(loop)
        lo, hi = loop.min(0) - h, loop.max(0) + h
        gx, gy = np.meshgrid(np.arange(lo[0], hi[0], h), np.arange(lo[1], hi[1], h * .866))
        gx[1::2] += h / 2
        g = np.c_[gx.ravel(), gy.ravel()]
        g += np.random.default_rng(len(self.names)).uniform(-.12, .12, g.shape) * h
        g = g[inside(g, loop)]
        rim = cKDTree(resample(np.vstack([loop, loop[:1]]), len(loop) * 3))
        g = g[rim.query(g)[0] > h * .62]
        if extra is not None:
            extra = extra[inside(extra, loop) & (rim.query(extra)[0] > h * .4)]
            g = np.vstack([extra, g[cKDTree(extra).query(g)[0] > h * .7]])
        p = np.vstack([loop, g])
        t = Delaunay(p).simplices
        a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
        area = cross2(b - a, c - a) / 2
        t[area < 0] = t[area < 0][:, ::-1]
        t = t[inside((a + b + c) / 3, loop) & (abs(area) > h * h * .02)]
        o, m = self.count, len(loop)
        for k, (s, n) in idx.items():
            self.edges[name, k] = o + (s + np.arange(n + 1)) % m
        self.uv.append(p)
        self.tri.append((t[:, ::-1] if flip else t) + o)  # flip: the pattern is drawn from the inside
        self.x.append(np.array([place(q) for q in p], float))
        self.piece.append(np.full(len(p), len(self.names)))
        self.names.append(name)
        self.count += len(p)

    def sew(self, a, b, flip=False):
        i, j = self.edges[a], self.edges[b]
        assert len(i) == len(j), (a, b, len(i), len(j))
        self.weld += list(zip(i, j[::-1] if flip else j))

    def build(self):
        """Weld seams. self.map: pattern vertex -> skin vertex."""
        par = np.arange(self.count)

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for i, j in self.weld:
            par[find(i)] = find(j)
        r = np.array([find(i) for i in range(self.count)])
        _, self.map = np.unique(r, return_inverse=True)
        self.uv, self.x0, self.tri, self.piece = np.vstack(self.uv), np.vstack(self.x), np.vstack(self.tri), np.concatenate(self.piece)
        n = self.map.max() + 1
        w = np.bincount(self.map, minlength=n)
        self.X = np.stack([np.bincount(self.map, self.x0[:, k], n) / w for k in range(3)], 1)
        self.T = self.map[self.tri]
        ok = (self.T[:, 0] != self.T[:, 1]) & (self.T[:, 1] != self.T[:, 2]) & (self.T[:, 0] != self.T[:, 2])
        self.T, self.tri = self.T[ok], self.tri[ok]
        self.constraints()
        return self

    def constraints(self):
        T, uv = self.T, self.uv[self.tri]
        E, R = [], []
        adj = {}
        for f in range(len(T)):
            for k in range(3):
                i, j, o = T[f, k], T[f, (k + 1) % 3], T[f, (k + 2) % 3]
                a, b, c = uv[f, k], uv[f, (k + 1) % 3], uv[f, (k + 2) % 3]
                L = np.linalg.norm(b - a)
                d = (b - a) / L
                u, v = (c - a) @ d, abs(cross2(d, c - a))
                adj.setdefault((min(i, j), max(i, j)), []).append((L, o, u if i < j else L - u, v, abs(d[1])))
        bi, br = [], []
        seam = []
        for (i, j), q in adj.items():
            E.append((i, j))
            R.append(np.mean([s[0] for s in q]))
            if len(q) == 2 and q[0][1] != q[1][1]:
                bi.append((q[0][1], q[1][1]))
                br.append(np.hypot(q[0][2] - q[1][2], q[0][3] + q[1][3]))
        self.E, self.R = np.array(E), np.array(R)
        self.Bi, self.Br = np.array(bi), np.array(br)
        m = np.zeros(len(self.X))
        A = abs(cross2(uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0])) / 2
        for k in range(3):
            m += np.bincount(T[:, k], A / 3, len(m))
        self.area = m


def strip(F, name, loops, rows, even=0):
    """Add a band along an opening (a turned-up cuff, a folded hem). loops: list of edge-key lists, each a closed
    or open run of (piece, side, reversed). rows: (distance in from the edge, offset along the normal).
    even: how many points to either side share one direction, so a filled edge does not come out ragged."""
    N = vertex_normals(F.X, F.T)
    for li, loop in enumerate(loops):
        cols = []
        for piece, side, rev in loop:
            e = F.edges[piece, side]
            p = F.uv[e]
            t = np.gradient(p, axis=0)
            t /= np.linalg.norm(t, axis=1, keepdims=True)
            k = F.names.index(piece)
            q = F.uv[F.piece == k].mean(0) - p.mean(0)
            nrm = np.c_[-t[:, 1], t[:, 0]]
            if (nrm.mean(0) @ q) < 0:
                nrm = -nrm
            o = slice(None, None, -1) if rev else slice(None)
            cols.append((k, p[o], nrm[o]))
        P, U, Q = [], [], []
        s0 = 0
        def level(v):
            w = np.pad(v, ((even, even), (0, 0)), 'edge')
            return sum(w[i:i + len(v)] for i in range(2 * even + 1)) / (2 * even + 1)
        for ci, (k, p, nrm) in enumerate(cols):
            s = s0 + np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            s0 = s[-1]
            rr, nn = [], []
            for d, off in rows:
                x, n = lookup(F, k, p + nrm * max(d, 0), N)
                n = level(n)
                if d < 0:
                    x1, _ = lookup(F, k, p + nrm * .006, N)
                    along = level(x - x1) / .006
                    if even:  # where the cloth is stretched the band does not stretch with it
                        along /= np.maximum(1, np.linalg.norm(along, axis=1, keepdims=True))
                    x = x + along * -d
                rr.append(x + n * off)
                nn.append(n)
            a = 0 if ci == 0 else 1
            P.append(np.array(rr)[:, a:])
            Q.append(np.array(nn)[:, a:])
            U.append(s[a:])
        P, U = np.concatenate(P, 1), np.concatenate(U)
        m, n = P.shape[:2]
        dv = np.r_[0, np.cumsum([max(.002, np.hypot(rows[i + 1][0] - rows[i][0], rows[i + 1][1] - rows[i][1])) for i in range(m - 1)])]
        i = np.arange(m * n).reshape(m, n)
        a, b, c_, d_ = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
        T = np.vstack([np.c_[a, b, d_], np.c_[a, d_, c_]])
        # face the band away from the cloth it sits on
        X, out = P.reshape(-1, 3), np.concatenate(Q, 1).reshape(-1, 3) * np.sign(rows[-2][1])
        band = T[T.min(1) >= n * (m - 3)]
        fn = np.cross(X[band[:, 1]] - X[band[:, 0]], X[band[:, 2]] - X[band[:, 0]])
        if (fn * out[band[:, 0]]).sum() < 0:
            T = T[:, ::-1]
        o, w = len(F.uv), len(F.X)
        wm = np.arange(m * n).reshape(m, n)
        if np.linalg.norm(P[0, 0] - P[0, -1]) < .004:
            wm[:, -1] = wm[:, 0]  # closed loop: share the last column
        F.uv = np.vstack([F.uv, np.stack(np.broadcast_arrays(U[None], dv[:, None]), 2).reshape(-1, 2)])
        F.X = np.vstack([F.X, P.reshape(-1, 3)])
        F.map = np.r_[F.map, w + wm.ravel()]
        F.tri = np.vstack([F.tri, T + o])
        F.T = np.vstack([F.T, F.map[T + o]])
        F.piece = np.r_[F.piece, np.full(m * n, len(F.names))]
        F.names.append(f'{name}{"LR"[li] if len(loops) > 1 else ""}')


def add_grid(F, name, P, U, V, out=None):
    """Add a finished sheet (rows, cols, 3) with its own pattern coordinates: U along the columns, V along the rows (metres).
    out: outward direction per point, to face the sheet the right way."""
    m, n = P.shape[:2]
    i = np.arange(m * n).reshape(m, n)
    a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
    T, X = np.vstack([np.c_[a, b, d], np.c_[a, d, c]]), P.reshape(-1, 3)
    if out is not None:
        fn = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
        if (fn * np.asarray(out).reshape(-1, 3)[T[:, 0]]).sum() < 0:
            T = T[:, ::-1]
    o, w = len(F.uv), len(F.X)
    U, V = np.broadcast_arrays(U if np.ndim(U) == 2 else np.asarray(U)[None], V if np.ndim(V) == 2 else np.asarray(V)[:, None])
    wm = np.arange(m * n).reshape(m, n)
    if np.linalg.norm(P[:, 0] - P[:, -1], axis=1).max() < 1e-6:
        wm[:, -1] = wm[:, 0]
    F.uv = np.vstack([F.uv, np.stack([U, V], 2).reshape(-1, 2)])
    F.X = np.vstack([F.X, X])
    F.map = np.r_[F.map, w + wm.ravel()]
    F.tri = np.vstack([F.tri, T + o])
    F.T = np.vstack([F.T, F.map[T + o]])
    F.piece = np.r_[F.piece, np.full(m * n, len(F.names))]
    F.names.append(name)
    F.edges[name, 'box'] = None
    F.boxes = getattr(F, 'boxes', {})
    F.boxes[name] = [(float(U.min()), float(V.min())), (float(U.max()), float(V.min())), (float(U.max()), float(V.max())), (float(U.min()), float(V.max())), (float(U.min()), float(V.min()))]


def collar(F, run, stand=.03, fall=0., point=0., lean=.15, spread=.45, taper=.6, thick=.0025):
    """A collar along a neckline. run: edge keys (piece, side, reversed) in order from one front end round the back to the other,
    each with the share of the edge to use as (from, to). fall: how far it folds down again; point: extra length at the front corners."""
    C = []
    for piece, side, rev, (a, b) in run:
        p = F.X[F.map[F.edges[piece, side]]]
        p = p[::-1] if rev else p
        k = len(p) - 1
        C.append(p[round(a * k):round(b * k) + 1])
    C = np.vstack([c if i == 0 else c[1:] for i, c in enumerate(C)])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    n = max(24, round(s[-1] / .008))
    t = np.linspace(0, s[-1], n)
    C = np.stack([np.interp(t, s, C[:, k]) for k in range(3)], 1)
    k = np.array([1, 2, 3, 2, 1]) / 9
    for _ in range(3):
        C[2:-2] = np.stack([np.convolve(C[:, j], k, 'valid') for j in range(3)], 1)
    ctr = np.array([0, 0, C[:, 2].min() * .5 + C[:, 2].max() * .5 - .01])
    o = (C - ctr) * [1, 0, 1]
    o /= np.linalg.norm(o, axis=1, keepdims=True)
    e = np.clip(np.minimum(t, t[-1] - t) / .05, 0, 1)
    h = stand * (taper + (1 - taper) * e)
    up = np.array([0, 1, 0]) - o * lean
    up /= np.linalg.norm(up, axis=1, keepdims=True)
    rows = [C - up * .004 + o * .001] + [C + up * h[:, None] * f + o * .0015 for f in (.25, .5, .75, .95)]
    v = [-.004] + [stand * f for f in (.25, .5, .75, .95)]
    top = C + up * h[:, None]
    if fall:
        L = fall + point * np.exp(-(np.minimum(t, t[-1] - t) / .045) ** 2)
        d = o * spread - np.array([0, 1, 0])
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        # the corners reach forward and out
        side = np.gradient(C, axis=0)
        side /= np.linalg.norm(side, axis=1, keepdims=True)
        fwd = side * (np.exp(-(t[-1] - t) / .03) - np.exp(-t / .03))[:, None] * point * .5
        rows += [top + up * .002 + o * .0035, top + o * .0075]
        v += [stand + .002, stand + .008]
        for f in (.12, .3, .5, .7, .88, 1):
            q = d * (L * f)[:, None] + fwd * f + o * (.0075 + .004 * np.sin(f * np.pi))
            rows.append(top + q)
            v.append(stand + .008 + fall * f)
        rows += [rows[-1] - o * thick, rows[-2] - o * thick]
        v += [v[-1] + .003, v[-1] + .012]
    else:
        rows += [top + o * .0005, top - o * thick, top - up * .012 - o * thick * 1.2, C + up * .004 - o * thick]
        v += [stand, stand + .003, stand + .014, stand * 2]
    P = np.array(rows)
    out = np.broadcast_to(o, P.shape).copy()
    if fall:
        out[:4] = 0
    add_grid(F, 'collar', P, t, np.array(v), out)


def patch(F, name, at, u, v, height, turn=.004):
    """A pocket lying on the cloth. at(u, v) -> list of (piece, pattern point) ; height(u, v) metres off the cloth, falling to the cloth at the rim."""
    N = vertex_normals(F.X, F.T)
    uu, vv = np.meshgrid(u, v)
    where = [at(a, b) for a, b in zip(uu.ravel(), vv.ravel())]
    P, Q = np.zeros((uu.size, 3)), np.zeros((uu.size, 3))
    for piece in {w[0] for w in where}:
        i = [k for k, w in enumerate(where) if w[0] == piece]
        P[i], Q[i] = lookup(F, F.names.index(piece), np.array([where[k][1] for k in i]), N)
    P, Q = P.reshape(*uu.shape, 3), Q.reshape(*uu.shape, 3)
    from scipy.ndimage import gaussian_filter
    Q = np.stack([gaussian_filter(Q[..., k], 2, mode='nearest') for k in range(3)], 2)
    P2 = np.stack([gaussian_filter(P[..., k], 1.2, mode='nearest') for k in range(3)], 2)
    P2 = P + Q * np.maximum(((P2 - P) * Q).sum(2), 0)[..., None]
    H = height(uu, vv)
    P = P2 + Q * H[..., None]
    add_grid(F, name, P, u, v, Q)


def vertex_normals(X, T):
    n = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    N = np.zeros_like(X)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)


def lookup(F, k, q, N):
    """Surface position and normal at pattern points q of piece k."""
    t = F.tri[F.piece[F.tri[:, 0]] == k]
    uv = F.uv
    _, near = cKDTree(uv[t].mean(1)).query(q, k=8)
    best, pos, nor = np.full(len(q), -1e9), np.zeros((len(q), 3)), np.zeros((len(q), 3))
    for c in range(8):
        tr = t[near[:, c]]
        a, b, d = uv[tr[:, 0]], uv[tr[:, 1]], uv[tr[:, 2]]
        det = cross2(b - a, d - a)
        v, u = cross2(q - a, d - a) / det, cross2(b - a, q - a) / det
        m = np.minimum(np.minimum(u, v), 1 - u - v)
        ok = m > best
        best[ok] = m[ok]
        w = np.stack([1 - u - v, v, u], 1)[..., None]
        pos[ok] = (F.X[F.map[tr]] * w).sum(1)[ok]
        nor[ok] = (N[F.map[tr]] * w).sum(1)[ok]
    return pos, nor / (np.linalg.norm(nor, axis=1, keepdims=True) + 1e-9)


def save(path, F):
    sides = {f'{p}.{k}': (F.boxes[p] if i is None else F.uv[i].round(5).tolist()) for (p, k), i in F.edges.items()}
    np.savez(path, X=F.X, T=F.T, uv=F.uv, tri=F.tri, map=F.map, piece=F.piece, names=F.names, sides=json.dumps(sides))


def inside(p, loop):
    x, y = p[:, 0], p[:, 1]
    r = np.zeros(len(p), bool)
    a, b = loop, np.roll(loop, -1, 0)
    for (x0, y0), (x1, y1) in zip(a, b):
        c = (y0 > y) != (y1 > y)
        if c.any():
            r[c] ^= x[c] < (x1 - x0) * (y[c] - y0) / (y1 - y0) + x0
    return r


# ---------------------------------------------------------------- the body to drape on


def poses():
    d = json.load(open(POSE))
    return d['bones'], [{k: np.array(v).reshape(4, 4).T for k, v in f.items()} for f in d['frames']]


def body(m, legs=0., torso=0., hip=0., shoe=0., build=0., waist=0., fore=0., shod=False):
    """The hidden mannequin the clothes hang on: the robot's frame, grown at the chest, waist, seat, thighs and forearms.

    Rounded cones (a, b, ra, rb), ellipsoid-ish torso rows (centre, half sizes). Returns arrays for the SDF."""
    P = lambda b, *q: (m[b] @ np.r_[q, 1])[:3]
    cones = []
    for s in 'LR':
        k = 1 if s == 'L' else -1
        cones += [(P('ua' + s, 0, 0, 0), P('ua' + s, 0, -.27, 0), .05 + build * .6, .05 + build * .2), (P('fa' + s, 0, 0, 0), P('fa' + s, 0, -.22, 0), .046 + fore, .033 + fore),
                  (P('ha' + s, 0, .0, 0), P('ha' + s, 0, -.13, 0), .034, .036),
                  (P('chest', .05 * k, .24, -.005), P('ua' + s, -.01 * k, .004, 0), .052 + build * .5, .047 + build * .7),
                  (P('th' + s, 0, -.02, 0), P('th' + s, 0, -.4, 0), .082 + legs, .062 + legs * .6), (P('sh' + s, 0, 0, 0), P('sh' + s, 0, -.36, 0), .06 + legs * .6, .046 + legs * .4),
                  (P('ft' + s, 0, -.02, -.055), P('ft' + s, 0, -.028, .14), .046, .036), (P('ft' + s, 0, .03, -.03), P('ft' + s, 0, -.02, .04), .046, .044)]
        if shod:  # as big as the biggest shoe in the closet, turned out like the shoes are
            Q = lambda x, y, z, a=.09 * k: P('ft' + s, x * np.cos(a) + z * np.sin(a), y - .08, z * np.cos(a) - x * np.sin(a))
            cones += [(Q(x, .045, -.046), Q(x, .042, .168), .044, .041) for x in (-.02, .02)]
            cones += [(Q(0, .092, -.04), Q(0, .1, .045), .046, .048), (Q(0, .1, .045), Q(0, .045, .16), .048, .042)]
    cones += [(P('neck', 0, -.05, 0), P('neck', 0, .1, .005), .05, .046)]
    A = np.array([np.r_[a, b, ra, rb] for a, b, ra, rb in cones])
    # torso as a stack of superellipse slices, in the hips/chest frame (both upright here)
    c = m['chest'][:3, 3]
    ys = np.array([-.42, -.36, -.28, -.2, -.1, 0, .08, .16, .215, .25, .275]) + c[1]
    rx = np.array([.07, .122, .142, .138, .138, .15, .162, .165, .15, .1, .04]) + torso
    rz = np.array([.055, .096, .108, .103, .1, .106, .113, .108, .092, .07, .035]) + torso
    grow = np.array([0, 0, .1, .35, .6, .9, 1, 1, .8, .3, 0]) * build  # chest, back and belly
    grow = np.maximum(grow, np.array([0, 0, .3, .8, 1, 1, .6, 0, 0, 0, 0]) * waist)
    rx += grow
    rz += grow * 1.1
    rx[:4] += hip
    rz[:4] += hip
    f = np.linspace(ys[0], ys[-1], 60)
    return A, np.c_[f, PchipInterpolator(ys, rx)(f), PchipInterpolator(ys, rz)(f)], c


def over(b, path, lo=.72, hi=1.03, slack=-.004):
    """Widen the torso rows to the trousers that were draped before, so a shirt can lie over them."""
    A, S, c = b
    X = np.load(path)['X']
    y = np.linspace(lo, S[-1, 0], 70)
    R = np.c_[y, np.interp(y, S[:, 0], S[:, 1]), np.interp(y, S[:, 0], S[:, 2])]
    for r in R:
        if r[0] < hi:
            q = X[abs(X[:, 1] - r[0]) < .012]
            r[1:] = np.maximum(r[1:], [np.quantile(abs(q[:, 0]), .98) + slack, np.quantile(abs(q[:, 2] - c[2]), .97) + slack])
    k = np.ones(7) / 7
    for i in (1, 2):
        R[:, i] = np.convolve(np.pad(R[:, i], 3, 'edge'), k, 'valid')
    return A, R, c


@njit(cache=True, fastmath=True)
def sdf(p, A, S, cz, k):
    """Smooth union distance."""
    best = 1e9
    # torso: normalised superellipse radius (p = 2.5) times local size
    y = p[1]
    n = len(S)
    if y > S[0, 0] - .1 and y < S[n - 1, 0] + .1:
        yy = min(max(y, S[0, 0]), S[n - 1, 0])
        i = 0
        while i < n - 2 and S[i + 1, 0] < yy:
            i += 1
        u = (yy - S[i, 0]) / (S[i + 1, 0] - S[i, 0])
        rx = S[i, 1] + (S[i + 1, 1] - S[i, 1]) * u
        rz = S[i, 2] + (S[i + 1, 2] - S[i, 2]) * u
        ax, az = abs(p[0]) / rx, abs(p[2] - cz) / rz
        q = (ax ** 2.5 + az ** 2.5) ** .4
        r = np.sqrt(p[0] ** 2 + (p[2] - cz) ** 2)
        d = r - r / q if q > 1e-6 else -rz
        # correct for slope of the profile
        s = (S[i + 1, 1] - S[i, 1]) / (S[i + 1, 0] - S[i, 0])
        d = d / np.sqrt(1 + s * s)
        dy = max(y - S[n - 1, 0], S[0, 0] - y, 0.)
        d = np.sqrt(max(d, 0) ** 2 + dy * dy) if dy > 0 else d
        best = d
    for i in range(len(A)):
        a = A[i]
        ex, ey, ez = a[3] - a[0], a[4] - a[1], a[5] - a[2]
        px, py, pz = p[0] - a[0], p[1] - a[1], p[2] - a[2]
        t = (px * ex + py * ey + pz * ez) / (ex * ex + ey * ey + ez * ez)
        t = min(max(t, 0.), 1.)
        dx, dy, dz = px - t * ex, py - t * ey, pz - t * ez
        d = np.sqrt(dx * dx + dy * dy + dz * dz) - (a[6] + (a[7] - a[6]) * t)
        if d - best > k:
            continue
        if best - d > k:
            best = d
        else:
            h = .5 + .5 * (best - d) / k
            best = best * (1 - h) + d * h - k * h * (1 - h)
    return best


@njit(cache=True, fastmath=True)
def step(X, V, W, E, R, ae, Bi, Br, ab, A0, S0, c0, A1, S1, c1, pin, pinX0, pinX1, N, subs, g, damp, mu, gap, dt, floor, thick, seed, Lmin):
    n = len(X)
    P = X.copy()
    h = dt / subs
    cell = thick
    nb_i = np.empty(n * 24, np.int64)
    nb_j = np.empty(n * 24, np.int64)
    nn = 0
    for s in range(subs):
        f = (s + 1) / subs
        A = A0 + (A1 - A0) * f
        S = S0 + (S1 - S0) * f
        cz = c0 + (c1 - c0) * f
        for i in range(n):
            for k in range(3):
                P[i, k] = X[i, k]
            if W[i] == 0:
                continue
            V[i, 1] -= g * h
            sp = np.sqrt(V[i, 0] ** 2 + V[i, 1] ** 2 + V[i, 2] ** 2)
            lim = min(1., 1.5 / max(sp, 1e-9)) * (1 - damp * h)
            for k in range(3):
                V[i, k] *= lim
                X[i, k] += V[i, k] * h
        a = ae / (h * h)
        for e in range(len(E)):
            i, j = E[e, 0], E[e, 1]
            w = W[i] + W[j]
            if w == 0:
                continue
            dx, dy, dz = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1], X[i, 2] - X[j, 2]
            L = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12
            c = L - R[e]
            q = -c / (w + a * (1 if c > 0 else 4)) / L
            X[i, 0] += q * W[i] * dx; X[i, 1] += q * W[i] * dy; X[i, 2] += q * W[i] * dz
            X[j, 0] -= q * W[j] * dx; X[j, 1] -= q * W[j] * dy; X[j, 2] -= q * W[j] * dz
        for e in range(len(Bi)):
            i, j = Bi[e, 0], Bi[e, 1]
            w = W[i] + W[j]
            if w == 0:
                continue
            dx, dy, dz = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1], X[i, 2] - X[j, 2]
            L = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12
            q = -(L - Br[e]) / (w + ab[e] / (h * h)) / L
            X[i, 0] += q * W[i] * dx; X[i, 1] += q * W[i] * dy; X[i, 2] += q * W[i] * dz
            X[j, 0] -= q * W[j] * dx; X[j, 1] -= q * W[j] * dy; X[j, 2] -= q * W[j] * dz
        if thick > 0 and s % 5 == 0:  # neighbours for self collision
            nn = 0
            H = 2 * n + 1
            head = np.full(H, -1, np.int64)
            nxt = np.empty(n, np.int64)
            for i in range(n):
                q = (int(np.floor(X[i, 0] / cell)) * 73856093 ^ int(np.floor(X[i, 1] / cell)) * 19349663 ^ int(np.floor(X[i, 2] / cell)) * 83492791) % H
                nxt[i] = head[q]
                head[q] = i
            m2 = (thick * 1.0) ** 2
            for i in range(n):
                cx, cy, cc = int(np.floor(X[i, 0] / cell)), int(np.floor(X[i, 1] / cell)), int(np.floor(X[i, 2] / cell))
                for u in range(-1, 2):
                    for v in range(-1, 2):
                        for w_ in range(-1, 2):
                            q = ((cx + u) * 73856093 ^ (cy + v) * 19349663 ^ (cc + w_) * 83492791) % H
                            j = head[q]
                            while j >= 0:
                                if j > i and nn < len(nb_i):
                                    d2 = (X[i, 0] - X[j, 0]) ** 2 + (X[i, 1] - X[j, 1]) ** 2 + (X[i, 2] - X[j, 2]) ** 2
                                    if d2 < m2 * 1.3:
                                        r2 = (seed[i, 0] - seed[j, 0]) ** 2 + (seed[i, 1] - seed[j, 1]) ** 2 + (seed[i, 2] - seed[j, 2]) ** 2
                                        if r2 > m2 * 4:
                                            nb_i[nn] = i
                                            nb_j[nn] = j
                                            nn += 1
                                j = nxt[j]
        for e in range(nn):
            i, j = nb_i[e], nb_j[e]
            w = W[i] + W[j]
            dx, dy, dz = X[i, 0] - X[j, 0], X[i, 1] - X[j, 1], X[i, 2] - X[j, 2]
            d2 = dx * dx + dy * dy + dz * dz
            if w == 0 or d2 >= thick * thick or d2 < 1e-14:
                continue
            L = np.sqrt(d2)
            q = .5 * (thick - L) / L / w
            X[i, 0] += q * W[i] * dx; X[i, 1] += q * W[i] * dy; X[i, 2] += q * W[i] * dz
            X[j, 0] -= q * W[j] * dx; X[j, 1] -= q * W[j] * dy; X[j, 2] -= q * W[j] * dz
            for k in range(3):  # friction between layers
                vi, vj = X[i, k] - P[i, k], X[j, k] - P[j, k]
                av = (vi + vj) / 2
                X[i, k] += (av - vi) * .15 * (W[i] > 0)
                X[j, k] += (av - vj) * .15 * (W[j] > 0)
        for i in range(n):
            if pin[i]:
                for k in range(3):
                    X[i, k] = pinX0[i, k] + (pinX1[i, k] - pinX0[i, k]) * f
                continue
            if W[i] == 0:
                continue
            d = sdf(X[i], A, S, cz, .025) - gap
            if d < 0:
                e_ = 1e-3
                x = X[i].copy()
                g0 = np.zeros(3)
                for k in range(3):
                    x[k] += e_
                    b1 = sdf(x, A, S, cz, .025)
                    x[k] -= 2 * e_
                    b0 = sdf(x, A, S, cz, .025)
                    x[k] += e_
                    g0[k] = b1 - b0
                L = np.sqrt((g0 ** 2).sum()) + 1e-12
                g0 /= L
                dd = min(-d, .01)
                for k in range(3):
                    X[i, k] += g0[k] * dd
                t = X[i] - P[i]
                nd = t[0] * g0[0] + t[1] * g0[1] + t[2] * g0[2]
                t = t - nd * g0
                tl = np.sqrt((t ** 2).sum()) + 1e-12
                fr = min(1., mu * dd / tl)
                for k in range(3):
                    X[i, k] -= t[k] * fr
            if X[i, 1] < floor:
                X[i, 1] = floor
                X[i, 0] += (P[i, 0] - X[i, 0]) * .6
                X[i, 2] += (P[i, 2] - X[i, 2]) * .6
        for i in range(n):
            for k in range(3):
                V[i, k] = (X[i, k] - P[i, k]) / h


def simulate(G, frames, bodyof, stretch=2e-7, bend=2e-3, damp=1.5, mu=.4, gap=.004, g=9.81, thick=None, pins=None, floor=.004, subs=20, scaleE=None, log=False, relax=12, cb=None, gravity=None):
    """frames: list of pose parameters t (0..1) one per frame; bodyof(t) -> body arrays."""
    X, V = G.X.copy(), np.zeros_like(G.X)
    W = 1 / (G.area / G.area.mean()) ** .5
    W = np.clip(W, .5, 2.)
    pin = np.zeros(len(X), bool)
    pinX = X.copy()
    ab = np.broadcast_to(np.asarray(bend, float), (len(G.Bi),)).copy()
    ae = stretch
    R = G.R.copy()
    if scaleE is not None:
        R = R * scaleE
    thick = G.h * .72 if thick is None else thick
    rng = np.random.default_rng(1)
    oe, ob = rng.permutation(len(G.E)), rng.permutation(len(G.Bi))
    E, R, Bi, Br, ab = G.E[oe], R[oe], G.Bi[ob], G.Br[ob], ab[ob]
    A0, S0, c0 = bodyof(frames[0])
    if pins:
        for idx, fn in pins:
            pin[idx] = True
            W[idx] = 0
    seed = np.zeros_like(X)  # layout position: neighbours in the pattern never count as collisions
    seed[G.map] = np.c_[G.uv, G.piece * 10.]
    for q, t in enumerate(frames):
        A1, S1, c1 = bodyof(t)
        p0 = pinX.copy()
        if pins:
            for idx, fn in pins:
                pinX[idx] = fn(t)
            if q == 0:
                p0 = pinX.copy()
        gg = (0. if q < relax else g) if gravity is None else gravity(q)
        step(X, V, W, E, R, ae, Bi, Br, ab, A0, S0, c0[2], A1, S1, c1[2], pin, p0, pinX, 0, subs, gg, damp if q >= relax else 20., mu if q >= relax else .05, gap, 1 / 60, floor, thick if q >= relax // 2 else 0., seed, 0.)
        A0, S0, c0 = A1, S1, c1
        if cb:
            cb(q, X, V)
        if log and q % 20 == 0:
            L = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1) / R
            print(q, 'stretch p50 %.3f p99 %.3f' % (np.median(L), np.quantile(L, .99)), 'speed %.3f' % np.linalg.norm(V, axis=1).mean(), flush=True)
    return X


def refine(coarse, fine, X):
    """Carry a coarse result to a finer mesh of the same pattern."""
    out = np.zeros_like(fine.X)
    w = np.zeros(len(fine.X))
    for k in range(len(coarse.names)):
        ci, fi = np.where(coarse.piece == k)[0], np.where(fine.piece == k)[0]
        t = coarse.tri[coarse.piece[coarse.tri[:, 0]] == k]
        uv = coarse.uv
        tree = cKDTree(uv[t].mean(1))
        q = fine.uv[fi]
        _, near = tree.query(q, k=8)
        best = np.full(len(q), -1e9)
        val = np.zeros((len(q), 3))
        for c in range(8):
            tr = t[near[:, c]]
            a, b, d = uv[tr[:, 0]], uv[tr[:, 1]], uv[tr[:, 2]]
            det = cross2(b - a, d - a)
            v = cross2(q - a, d - a) / det
            u = cross2(b - a, q - a) / det
            m = np.minimum(np.minimum(u, v), 1 - u - v)
            ok = m > best
            best[ok] = m[ok]
            P = X[coarse.map[tr]]
            val[ok] = (P[:, 0] * (1 - u - v)[:, None] + P[:, 1] * v[:, None] + P[:, 2] * u[:, None])[ok]
        np.add.at(out, fine.map[fi], val)
        np.add.at(w, fine.map[fi], 1)
    return out / w[:, None]
