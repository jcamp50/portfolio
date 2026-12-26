"""Modelling kit for the set pieces: small Blender operations that hand back plain triangles.

Units are metres and y is up, exactly as on the site. Every shape is a Part: corner positions, normals and uv (in
metres, so a texture has the same scale everywhere) plus what it is made of. build.py packs them for the browser.
"""
import math
import bpy
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree

import mathutils  # noqa: E402  (exists once bpy is loaded)

PI = math.pi


class Part:
    """Triangles as (n, 3, …) corner arrays."""

    def __init__(self, P, N, U=None):
        self.P, self.N = np.asarray(P, float), np.asarray(N, float)
        self.U = box_uv(self.P, self.N) if U is None else np.asarray(U, float)
        self.mat, self.tint, self.rough, self.metal, self.grain = 'paint', (200, 200, 200), .6, 0., 0.

    def copy(self):
        q = Part(self.P.copy(), self.N.copy(), self.U.copy())
        q.mat, q.tint, q.rough, q.metal, q.grain = self.mat, self.tint, self.rough, self.metal, self.grain
        return q

    # what it is made of
    def of(self, tint, rough=.6, metal=0., grain=0., mat='paint'):
        self.tint = tuple(int(tint[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(tint, str) else tint
        self.rough, self.metal, self.grain, self.mat = rough, metal, grain, mat
        return self

    # placing: each returns a new Part
    def move(self, x=0, y=0, z=0):
        q = self.copy()
        q.P += [x, y, z]
        return q

    def matrix(self, M):
        q, M = self.copy(), np.asarray(M, float)
        q.P = q.P @ M.T
        n = q.N @ np.linalg.inv(M)
        q.N = n / np.linalg.norm(n, axis=-1, keepdims=True).clip(1e-9)
        if np.linalg.det(M) < 0:
            q.P, q.N, q.U = q.P[:, ::-1], q.N[:, ::-1], q.U[:, ::-1]
        return q

    def rx(self, a):
        c, s = math.cos(a), math.sin(a)
        return self.matrix([[1, 0, 0], [0, c, -s], [0, s, c]])

    def ry(self, a):
        c, s = math.cos(a), math.sin(a)
        return self.matrix([[c, 0, s], [0, 1, 0], [-s, 0, c]])

    def rz(self, a):
        c, s = math.cos(a), math.sin(a)
        return self.matrix([[c, -s, 0], [s, c, 0], [0, 0, 1]])

    def scale(self, x, y=None, z=None):
        return self.matrix(np.diag([x, x if y is None else y, x if z is None else z]))

    def lit(self, ao):
        """One even contact shade, for big flat boards whose corners sit in holes."""
        q = self.copy()
        q.ao = ao
        return q

    def face(self, *d, at=None):
        """Turn an open surface so it is seen from direction d, or from outside a point."""
        c = np.cross(self.P[:, 1] - self.P[:, 0], self.P[:, 2] - self.P[:, 0])
        to = self.P.mean(1) - np.array(at) if at else np.array(d, float)
        if (c * to).sum() < 0:
            q = self.copy()
            q.P, q.N, q.U = q.P[:, ::-1], q.N[:, ::-1] * 1., q.U[:, ::-1]
            self = q
        c = np.cross(self.P[:, 1] - self.P[:, 0], self.P[:, 2] - self.P[:, 0])
        if (c * self.N.mean(1)).sum() < 0:
            self = self.copy()
            self.N = -self.N
        return self

    def flip(self):
        return self.scale(-1, 1, 1)

    def uv(self, f):
        """New uv from (positions, normals)."""
        self.U = np.asarray(f(self.P, self.N), float)
        return self

    def grain_along(self, axis):
        """Box projection with u running along one axis: wood grain, brushed metal."""
        a = 'xyz'.index(axis)
        n = np.abs(np.cross(self.P[:, 1] - self.P[:, 0], self.P[:, 2] - self.P[:, 0]))
        n[:, a] *= .2
        k = n.argmax(1)
        U = np.zeros(self.P.shape[:2] + (2,))
        for i in range(3):
            m = k == i
            if i == a:
                b, c = [j for j in range(3) if j != a]
                U[m] = np.stack([self.P[m][..., b] * .3, self.P[m][..., c]], -1)
            else:
                U[m] = np.stack([self.P[m][..., a], self.P[m][..., 3 - a - i] + .37 * i], -1)
        self.U = U
        return self


def join(*parts):
    parts = [p for q in parts for p in (q if isinstance(q, (list, tuple)) else [q])]
    q = Part(np.concatenate([p.P for p in parts]), np.concatenate([p.N for p in parts]), np.concatenate([p.U for p in parts]))
    p = parts[0]
    q.mat, q.tint, q.rough, q.metal, q.grain = p.mat, p.tint, p.rough, p.metal, p.grain
    return q


def box_uv(P, N):
    n = np.abs(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]))
    k = n.argmax(1)
    U = np.zeros(P.shape[:2] + (2,))
    for i, (a, b) in enumerate(((2, 1), (0, 2), (0, 1))):
        U[k == i] = P[k == i][..., [a, b]]
    return U


# ---------------------------------------------------------------- Blender round trip


def obj(V, F, mods=(), angle=38, crease=None):
    """Mesh data through a list of modifiers [(type, {settings})] and back as a Part."""
    me = bpy.data.meshes.new('m')
    me.from_pydata([tuple(map(float, v)) for v in V], [], [tuple(map(int, f)) for f in F])
    me.validate()
    o = bpy.data.objects.new('o', me)
    bpy.context.scene.collection.objects.link(o)
    for t, s in mods:
        m = o.modifiers.new(t, t)
        for k, v in s.items():
            setattr(m, k, v)
    ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    out = bpy.data.meshes.new_from_object(ev)
    p = part_of(out, angle)
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(out)
    return p


def part_of(me, angle):
    for f in me.polygons:
        f.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle))
    me.calc_loop_triangles()
    nl, nt, nv = len(me.loops), len(me.loop_triangles), len(me.vertices)
    co, lv, tl, cn = np.empty(nv * 3), np.empty(nl, int), np.empty(nt * 3, int), np.empty(nl * 3)
    me.vertices.foreach_get('co', co)
    me.loops.foreach_get('vertex_index', lv)
    me.loop_triangles.foreach_get('loops', tl)
    me.corner_normals.foreach_get('vector', cn)
    co, cn, tl = co.reshape(-1, 3), cn.reshape(-1, 3), tl.reshape(-1, 3)
    return Part(co[lv[tl]], cn[tl])


def bevel(w, seg=2, angle=30):
    return [('BEVEL', dict(width=w, segments=seg, limit_method='ANGLE', angle_limit=math.radians(angle), harden_normals=False, use_clamp_overlap=True)), ('WEIGHTED_NORMAL', dict(keep_sharp=True, weight=80))]


CUBE = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def box(w, h, d, r=.003, seg=2, taper=(1, 1)):
    """Bevelled box about the origin; taper scales the top in x and z."""
    V = [(x * w / 2 * (taper[0] if y > 0 else 1), y * h / 2, z * d / 2 * (taper[1] if y > 0 else 1)) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    return obj(V, CUBE, bevel(r, seg) if r else (), 60 if r else 20)


def rounded(w, d, r, n=5, bow=0):
    """Outline of a rounded rectangle, counter-clockwise."""
    out = []
    for cx, cy, a in ((w / 2 - r, d / 2 - r, 0), (-w / 2 + r, d / 2 - r, PI / 2), (-w / 2 + r, -d / 2 + r, PI), (w / 2 - r, -d / 2 + r, 1.5 * PI)):
        out += [(cx + r * math.cos(a + t * PI / 2 / n), cy + r * math.sin(a + t * PI / 2 / n)) for t in range(n + 1)]
    return np.array(out)


def slab(outline, h, r=.003, seg=2, bottom=None):
    """Flat outline in x and z, h thick (y from 0 to h), its rims rounded."""
    q = np.asarray(outline)
    n = len(q)
    V = [(x, 0, -z) for x, z in q] + [(x, h, -z) for x, z in q]
    F = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return obj(V, F, bevel(r, seg, 60) if r else (), 50)


def lathe(prof, seg=48, sweep=2 * PI, start=0., angle=32):
    """Turn (radius, y) points about y. Corners sharper than angle stay sharp. uv: metres round and along."""
    p = np.asarray(prof, float)
    keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 1e-7]
    p = p[keep]
    e = np.diff(p, axis=0)
    n = np.c_[e[:, 1], -e[:, 0]] / np.linalg.norm(e, axis=1)[:, None]  # outward for profiles that run upward on the outside
    ln = np.linalg.norm(e, axis=1)
    vn = np.zeros((len(e), 2, 2))
    for i in range(len(e)):
        for j, k in ((0, i - 1), (1, i + 1)):
            m = n[i] * ln[i] if False else n[i].copy()
            if 0 <= k < len(e) and n[i] @ n[k] > math.cos(math.radians(angle)):
                m = n[i] / ln[i] + n[k] / ln[k]
            vn[i, j] = m / np.linalg.norm(m)
    a = start + np.linspace(0, sweep, seg + 1)
    c, s = np.cos(a), np.sin(a)
    along = np.r_[0, np.cumsum(ln)]
    rad = p[:, 0].max()
    at = lambda i, j: (p[i, 0] * s[j], p[i, 1], p[i, 0] * c[j])
    nr = lambda i, k, j: (vn[i, k, 0] * s[j], vn[i, k, 1], vn[i, k, 0] * c[j])
    P, N, U = [], [], []
    for i in range(len(e)):
        for j in range(seg):
            q = [(i, 0, j), (i, 0, j + 1), (i, 1, j + 1), (i, 1, j)]
            for t in ((0, 1, 2), (0, 2, 3)):
                pts = [at(q[k][0] + q[k][1], q[k][2]) for k in t]
                if any(p[q[k][0] + q[k][1], 0] < 1e-9 for k in t) and len({tuple(np.round(x, 9)) for x in pts}) < 3:
                    continue
                P.append(pts)
                N.append([nr(*q[k]) for k in t])
                U.append([(a[q[k][2]] * rad, along[q[k][0] + q[k][1]]) for k in t])
    return Part(P, N, U)


def rod(r, h, b=None, seg=24, r2=None, axis='y'):
    """Cylinder about the origin with rounded rims."""
    r2 = r if r2 is None else r2
    b = min(r, r2, h) * .12 if b is None else b
    k = b * .3
    q = lathe([(0, -h / 2), (r - b, -h / 2), (r - k, -h / 2 + k), (r, -h / 2 + b), (r2, h / 2 - b), (r2 - k, h / 2 - k), (r2 - b, h / 2), (0, h / 2)], seg, angle=50)
    return q.rz(-PI / 2) if axis == 'x' else q.rx(PI / 2) if axis == 'z' else q


def smooth_path(pts, n=40, closed=False):
    p = np.asarray(pts, float)
    if closed:
        p = np.vstack([p, p[:1]])
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** .5)]
    return CubicSpline(t, p, bc_type='periodic' if closed else 'natural')(np.linspace(0, t[-1], n + 1))[:-1 if closed else None]


def bent(pts, r, n=6, closed=False):
    """Straight runs with round corners of radius r, like bent pipe."""
    p, out, m = np.asarray(pts, float), [], len(pts)
    for i in range(m):
        if not closed and i in (0, m - 1):
            out.append(p[i])
            continue
        a, b, c = p[i - 1], p[i], p[(i + 1) % m]
        u, v = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        h = math.acos(np.clip(u @ v, -1, 1)) / 2
        d = min(r / math.tan(h), np.linalg.norm(a - b) * .49, np.linalg.norm(c - b) * .49)
        q = d * math.tan(h)
        mid = (u + v) / np.linalg.norm(u + v)
        o, x = b + mid * q / math.sin(h), None
        s, e = b + u * d - o, b + v * d - o
        w = math.acos(np.clip(s @ e / q / q, -1, 1))
        out += [o + (s * math.sin((1 - t) * w) + e * math.sin(t * w)) / math.sin(w) for t in np.linspace(0, 1, n + 1)]
    return np.array(out)


def sweep(path, section, closed=False, cap=True, up=None, size=None, angle=40):
    """Carry a cross-section (counter-clockwise 2D points) along a path without twisting. size scales it along the way."""
    p, s = np.asarray(path, float), np.asarray(section, float)
    n, m = len(p), len(s)
    T = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None]
    ref = np.array(up if up is not None else ([0, 1, 0] if abs(T[0][1]) < .9 else [0, 0, 1]), float)
    X = np.empty((n, 3))
    x = np.cross(ref, T[0])
    x /= np.linalg.norm(x)
    for i in range(n):
        if up is not None:
            x = np.cross(ref, T[i])
        x = x - T[i] * (x @ T[i])
        x /= np.linalg.norm(x)
        X[i] = x
    if closed and up is None:  # spread the leftover twist
        y0 = np.cross(T[0], X[0])
        xe = X[-1] - T[0] * (X[-1] @ T[0])
        w = math.atan2(xe @ y0, xe @ X[0])
        for i in range(n):
            a = -w * i / n
            X[i] = X[i] * math.cos(a) + np.cross(T[i], X[i]) * math.sin(a)
    Y = np.cross(T, X)
    k = np.ones(n) if size is None else np.asarray(size, float)
    k = k[:, None] if k.ndim == 1 else k
    R = p[:, None] + X[:, None] * (s[None, :, 0:1] * k[:, None, :1]) + Y[:, None] * (s[None, :, 1:2] * k[:, None, -1:])
    V = R.reshape(-1, 3)
    F = [(i * m + j, i * m + (j + 1) % m, ((i + 1) % n) * m + (j + 1) % m, ((i + 1) % n) * m + j) for i in range(n if closed else n - 1) for j in range(m)]
    if cap and not closed:
        F += [tuple(range(m))[::-1], tuple((n - 1) * m + j for j in range(m))]
    q = obj(V, F, (), angle)
    along, per = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))], np.r_[0, np.cumsum(np.linalg.norm(np.roll(s, -1, 0) - s, axis=1))]
    ids = cKDTree(V).query(q.P.reshape(-1, 3))[1].reshape(-1, 3)
    U = np.stack([along[ids // m], per[ids % m]], -1)
    for a, tot in ((0, along[-1] + (np.linalg.norm(p[0] - p[-1]) if closed else 0)), (1, per[-1])):
        big = U[..., a].max(1) - U[..., a].min(1) > tot * .6
        U[..., a] = np.where(big[:, None] & (U[..., a] < tot * .5), U[..., a] + tot, U[..., a])
    q.U = U
    return q


def circle(r, n=12, r2=None):
    a = np.arange(n) / n * 2 * PI
    return np.c_[np.cos(a) * r, np.sin(a) * (r2 or r)]


def tube(path, r, seg=12, closed=False, size=None, cap=True):
    return sweep(path, circle(r, seg), closed, cap, size=size)


def cage(V, F, levels=2, mods=(), angle=180):
    """Subdivision surface from a coarse cage: cushions, moulded plastic."""
    return obj(V, F, [*mods, ('SUBSURF', dict(levels=levels, render_levels=levels))], angle)


def grid(f, nu, nv, two=False, thick=0, angle=180):
    """Surface from f(u, v) with u and v in 0..1; thick gives it a back and a rim."""
    V = [f(i / nu, j / nv) for j in range(nv + 1) for i in range(nu + 1)]
    F = [(j * (nu + 1) + i, j * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i + 1, (j + 1) * (nu + 1) + i) for j in range(nv) for i in range(nu)]
    return obj(V, F, [('SOLIDIFY', dict(thickness=thick, offset=0))] if thick else (), angle)


def field(sdf, lo, hi, step, angle=180, ratio=None):
    """Surface of a signed distance function f(x, y, z): shapes that flow into each other, like cast iron."""
    from skimage.measure import marching_cubes
    lo, hi = np.array(lo, float), np.array(hi, float)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    ax = [lo[i] + np.arange(n[i]) * step for i in range(3)]
    D = sdf(*np.meshgrid(*ax, indexing='ij'))
    V, F, N, _ = marching_cubes(D, 0, spacing=(step,) * 3)
    V = V + lo
    e = step * .5
    g = lambda q: np.stack([sdf(*(q + e * np.eye(3)[i]).T) - sdf(*(q - e * np.eye(3)[i]).T) for i in range(3)], -1)
    for _ in range(2):  # settle exactly on the surface
        G = g(V) / (2 * e)
        V = V - G * (sdf(*V.T) / (G ** 2).sum(1).clip(.2))[:, None]
    q = obj(V, F[:, ::-1], [('DECIMATE', dict(ratio=ratio))] if ratio else (), angle)
    G = g(q.P.reshape(-1, 3))
    q.N = (G / np.linalg.norm(G, axis=1, keepdims=True).clip(1e-9)).reshape(q.P.shape)
    c = np.cross(q.P[:, 1] - q.P[:, 0], q.P[:, 2] - q.P[:, 0])
    b = (c * q.N.mean(1)).sum(1) < 0
    q.P[b], q.N[b], q.U[b] = q.P[b][:, ::-1], q.N[b][:, ::-1], q.U[b][:, ::-1]
    return q


def melt(a, b, k):
    """Smooth union of two distances."""
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def cut(V, F, holes, mods=(), angle=38):
    """Boolean difference: a solid minus a list of (V, F) solids."""
    def link(v, f):
        me = bpy.data.meshes.new('m')
        me.from_pydata([tuple(map(float, q)) for q in v], [], [tuple(map(int, q)) for q in f])
        me.validate()
        o = bpy.data.objects.new('o', me)
        bpy.context.scene.collection.objects.link(o)
        return o
    v, f = [], []
    for hv, hf in holes:
        f += [tuple(i + len(v) for i in q) for q in hf]
        v += list(hv)
    a, b = link(V, F), link(v, f)
    m = a.modifiers.new('b', 'BOOLEAN')
    m.object, m.operation, m.solver = b, 'DIFFERENCE', 'EXACT'
    for t, s in mods:
        q = a.modifiers.new(t, t)
        for k, w in s.items():
            setattr(q, k, w)
    out = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    p = part_of(out, angle)
    bpy.data.objects.remove(a)
    bpy.data.objects.remove(b)
    return p


def raw_rod(r, h, n=12, axis='z', at=(0, 0, 0)):
    a = np.arange(n) / n * 2 * PI
    c = np.c_[np.cos(a) * r, np.sin(a) * r]
    ax = {'x': (1, 2, 0), 'y': (2, 0, 1), 'z': (0, 1, 2)}[axis]
    V = np.zeros((2 * n, 3))
    for i, s in enumerate((-h / 2, h / 2)):
        V[i * n:(i + 1) * n, ax[0]], V[i * n:(i + 1) * n, ax[1]], V[i * n:(i + 1) * n, ax[2]] = c[:, 0], c[:, 1], s
    return V + at, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]


def raw_box(w, h, d, at=(0, 0, 0)):
    return np.array([(x * w / 2, y * h / 2, z * d / 2) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) + at, CUBE


def screw(r=.004, h=.0025, hexed=True):
    """Socket screw head, facing +y."""
    a = lathe([(r, 0), (r, h * .7), (r * .86, h), (r * .56, h)], 14, angle=20)
    b = lathe([(r * .56, h), (r * .5, h * .25), (0, h * .25)], 6 if hexed else 14, angle=20)
    return join(a, b)


def split(p, size):
    """Cut long triangles in half until they fit, so soft shading has somewhere to live on big flat faces."""
    P, N, U = p.P, p.N, p.U
    done = []
    while len(P):
        L = np.stack([np.linalg.norm(P[:, (i + 1) % 3] - P[:, i], axis=1) for i in range(3)], 1)
        ok = L.max(1) <= size
        done.append((P[ok], N[ok], U[ok]))
        P, N, U, k = P[~ok], N[~ok], U[~ok], L[~ok].argmax(1)
        r = np.arange(len(P))
        new = []
        for A in (P, N, U):
            a, b, c = A[r, k], A[r, (k + 1) % 3], A[r, (k + 2) % 3]
            m = (a + b) / 2
            new.append(np.concatenate([np.stack([a, m, c], 1), np.stack([m, b, c], 1)]))
        P, N, U = new
    q = p.copy()
    q.P, q.N, q.U = (np.concatenate([d[i] for d in done]) for i in range(3))
    return q
