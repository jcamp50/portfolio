"""Packs set pieces for the browser: python build.py desk gym ...   ->  standin/set/<name>.js

Each scene file here defines NODES = {node: [Part, ...]}. A node is something the site can move on its own; inside a
node everything of one material becomes one mesh. Soft contact shading is worked out here and stored per corner.
"""
import base64
import importlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

import kit
from mathutils.bvhtree import BVHTree

OUT = Path(__file__).resolve().parents[2] / 'standin' / 'set'


def rays(n):
    """Cosine-weighted directions about +z."""
    i = np.arange(n) + .5
    r, a = np.sqrt(i / n), i * math.pi * (3 - 5 ** .5)
    return np.c_[r * np.cos(a), r * np.sin(a), np.sqrt(1 - i / n)]


def occlusion(P, N, trees, floor, reach=.35, n=40):
    D, out = rays(n), np.ones(len(P))
    z = np.where(np.abs(N[:, 2:3]) < .9, [[0, 0, 1.]], [[1., 0, 0]])
    X = np.cross(z, N)
    X /= np.linalg.norm(X, axis=1, keepdims=True).clip(1e-9)
    Y = np.cross(N, X)
    for i in range(len(P)):
        o, lost = P[i] + N[i] * .0012, 0.
        for d in D @ np.stack([X[i], Y[i], N[i]]):
            hit = min((t for t in (tr.ray_cast(o, d, reach)[3] for tr in trees) if t is not None), default=None)
            if floor and d[1] < -1e-3 and 0 <= o[1] and -o[1] / d[1] < min(reach, hit or 9):
                hit = -o[1] / d[1]
            if hit is not None:
                lost += (1 - hit / reach) ** 1.5
        out[i] = 1 - lost / n
    return out


def unique(p):
    """Corners that share everything become one vertex."""
    P, N, U = p.P.reshape(-1, 3), p.N.reshape(-1, 3), p.U.reshape(-1, 2)
    k = np.c_[np.round(P * 2e4), np.round(N * 60), np.round(U * 5e3)].astype(np.int64)
    _, i, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    T = inv.reshape(-1, 3)
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    return P[i], N[i], U[i], T


def build(name):
    t0, S = time.time(), importlib.import_module(name)
    floor = getattr(S, 'FLOOR', True)
    solid, nodes = [], {}
    for node, parts in S.NODES.items():
        flat = []
        for p in parts:
            flat += p if isinstance(p, (list, tuple)) else [p]
        nodes[node] = flat
    rest = getattr(S, 'AT', {})  # where a moving node rests, for shading only: a point, and a lean about x

    def there(node, P, turn_only=False):
        x, y, z, a = (*rest.get(node, (0, 0, 0)), 0)[:4]
        c, s = math.cos(a), math.sin(a)
        return P @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]]) + (0 if turn_only else np.array([x, y, z]))
    for node, parts in nodes.items():
        P = np.concatenate([p.P for p in parts if p.mat not in ('net', 'glass', 'frost')] or [np.zeros((0, 3, 3))])
        if len(P):
            P = there(node, P)
            solid.append(BVHTree.FromPolygons(P.reshape(-1, 3).tolist(), np.arange(len(P) * 3).reshape(-1, 3).tolist()))
    head, blob, tv, tt = [], b'', 0, 0
    for node, parts in nodes.items():
        for mat in dict.fromkeys(p.mat for p in parts):
            V, NN, UU, TT, C, SS, even, n = [], [], [], [], [], [], [], 0
            for p in (p for p in parts if p.mat == mat):
                P, N, U, T = unique(p if hasattr(p, 'ao') else kit.split(p, .1))  # long pieces need corners along the way to carry shading
                V.append(P); NN.append(N); UU.append(U); TT.append(T + n)
                C.append(np.tile([*p.tint, round(p.rough * 255)], (len(P), 1)))
                SS.append(np.tile([round(p.metal * 255), round(p.grain * 255)], (len(P), 1)))
                even.append(np.full(len(P), getattr(p, 'ao', None) or np.nan))
                n += len(P)
            P, N, U, T, C, SS = (np.concatenate(a) for a in (V, NN, UU, TT, C, SS))
            assert len(P) < 65536, (node, mat, len(P))
            ao = occlusion(there(node, P), there(node, N, True), solid, floor, getattr(S, 'REACH', .35))
            even = np.concatenate(even)
            ao = np.where(np.isnan(even), ao, even)
            lo, hi, u0, u1 = P.min(0), P.max(0), U.min(0), U.max(0)
            hi, u1 = np.maximum(hi, lo + 1e-6), np.maximum(u1, u0 + 1e-6)
            T = T[np.argsort(T.min(1), kind='stable')]
            data = [np.round((P - lo) / (hi - lo) * 65535).astype('<u2'), np.round((U - u0) / (u1 - u0) * 65535).astype('<u2'), np.c_[np.round(N * 127), np.zeros(len(N))].astype('i1'),
                    C.astype('u1'), np.c_[SS, np.round(ao * 255), np.zeros(len(P))].astype('u1'), T.astype('<u2')]
            b = b''.join(a.tobytes() for a in data)
            b += b'\0' * (-len(b) % 4)
            r = lambda a: [round(float(x), 5) for x in a]
            head.append(dict(node=node, mat=mat, n=len(P), t=len(T), lo=r(lo), hi=r(hi), u0=r(u0), u1=r(u1), at=len(blob)))
            blob += b
            tv += len(P)
            tt += len(T)
    OUT.mkdir(exist_ok=True)
    (OUT / f'{name}.js').write_text(f'(window.SET = window.SET || {{}}).{name} = {{ parts: {json.dumps(head)}, data: "{base64.b64encode(blob).decode()}" }};\n')
    print(f'{name}: {tv} vertices, {tt} triangles, {len(blob) // 1024} KB, {len(head)} meshes, {time.time() - t0:.0f} s', {f"{h['node']}/{h['mat']}": h['t'] for h in head})


if __name__ == '__main__':
    for a in sys.argv[1:]:
        build(a)
