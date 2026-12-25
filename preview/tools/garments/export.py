"""Turn a draped garment into what the page loads: quantised geometry, skin weights, baked shading.

python export.py id drape.npz kind   ->  standin/wear/<id>.js and /tmp/g/<id>.layout.json (for the texture painters)
"""
import base64
import json
import sys
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from cloth import poses, body
from look import normals, raster

OUT = Path(__file__).resolve().parents[2] / 'standin' / 'wear'
smooth = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(v) - a) / (b - a), 0, 1))


def pack(uv, piece, pad=.012):
    """Shelf-pack the pattern pieces on a square sheet. Returns per-piece offsets and the sheet size in metres."""
    n = piece.max() + 1
    lo = np.array([uv[piece == k].min(0) for k in range(n)]) - pad / 2
    size = np.array([uv[piece == k].max(0) for k in range(n)]) + pad / 2 - lo
    for S in np.arange(.4, 3, .01):
        off, x, y, row = np.zeros((n, 2)), 0, 0, 0
        for k in np.argsort(-size[:, 1]):
            if x + size[k, 0] > S:
                x, y, row = 0, y + row, 0
            off[k] = x, y
            x += size[k, 0]
            row = max(row, size[k, 1])
        if y + row <= S and size[:, 0].max() <= S:
            return off - lo, S
    raise ValueError


def occlusion(X, N, T, extra=(), n=96, res=360, bias=.006):
    """Share of the sky each point sees, from n depth maps. extra: spheres (centre, r) of the body."""
    V, F = [X], [T]
    o = len(X)
    for a, b, ra, rb in extra:  # rounded cones as point tubes
        a, b = np.array(a), np.array(b)
        d = b - a
        d = d / np.linalg.norm(d)
        s = np.cross(d, [1, 0, 0] if abs(d[0]) < .8 else [0, 0, 1])
        s /= np.linalg.norm(s)
        t = np.cross(d, s)
        m = 16
        an = np.arange(m) / m * 2 * np.pi
        ring = np.cos(an)[:, None] * s + np.sin(an)[:, None] * t
        q = np.vstack([a + ring * ra, b + ring * rb])
        i = np.arange(m)
        j = (i + 1) % m
        V.append(q)
        F.append(np.vstack([np.c_[i, j, i + m], np.c_[j, j + m, i + m]]) + o)
        o += len(q)
    P, F = np.vstack(V), np.vstack(F).astype(np.int64)
    c, R = (X.max(0) + X.min(0)) / 2, np.linalg.norm(X.max(0) - X.min(0)) / 2 * 1.02
    acc, tot = np.zeros(len(X)), np.zeros(len(X))
    for k in range(n):
        y = 1 - 2 * (k + .5) / n
        ph = k * 2.399963
        d = np.array([np.cos(ph) * np.sqrt(1 - y * y), y, np.sin(ph) * np.sqrt(1 - y * y)])
        s = np.cross(d, [0, 1, 0] if abs(y) < .9 else [1, 0, 0])
        s /= np.linalg.norm(s)
        t = np.cross(s, d)
        q = (P - c) @ np.c_[s, t, d]
        p = np.c_[(q[:, :2] / R + 1) * res / 2, q[:, 2]]
        z, nb = np.full((res, res), -1e9), np.zeros((res, res, 3))
        raster(p, np.zeros_like(P), F, res, res, z, nb)
        w = np.clip(N @ d, 0, 1) * (1 if y > 0 else .55)
        v = p[:len(X)] + np.c_[(N @ s) * bias / R * res / 2, (N @ t) * bias / R * res / 2, (N @ d) * bias]
        x_, y_ = np.clip(v[:, 0].round().astype(int), 0, res - 1), np.clip(v[:, 1].round().astype(int), 0, res - 1)
        acc += w * (v[:, 2] > z[y_, x_] - .004)
        tot += w
    return acc / np.maximum(tot, 1e-6)


def weights_top(G, X, m, idx):
    """Chest, waist, hips by height; upper arm by distance from the armhole seam; forearm past the elbow."""
    n = len(X)
    W = np.zeros((n, len(idx)))
    y = X[:, 1]
    c, h = smooth(1.06, 1.26, y), 1 - smooth(.93, 1.06, y)
    W[:, idx['chest']], W[:, idx['waist']], W[:, idx['hips']] = c, (1 - c) * (1 - h), h
    if not G['sleeveL']:  # no sleeves: the ends of the straps ride a little on the shoulders
        for s in 'LR':
            t = .4 * smooth(.1, .03, np.linalg.norm(X - m['ua' + s][:3, 3], axis=1))
            W *= (1 - t)[:, None]
            W[:, idx['ua' + s]] += t
        return W
    for s, k in (('L', 1), ('R', -1)):
        sl, bd = G['map'][np.isin(G['piece'], G['sleeve' + s])], G['map'][np.isin(G['piece'], G['bodyp'])]
        seam = np.intersect1d(sl, bd)
        d = cKDTree(X[seam]).query(X)[0]
        sd = -d
        sd[sl] = d[sl]
        sd[seam] = 0
        a = m['ua' + s][:3, 3]
        low = smooth(.02, .2, a[1] - y)  # the underarm follows the arm less, so it opens up when the arm lifts
        t = smooth(-.075, .05 + .05 * low, sd) * (X[:, 0] * k > .03)
        other = np.setdiff1d(sl, seam)
        t[other] = np.maximum(t[other], smooth(-.02, .09, d[other]))
        M = np.linalg.inv(m['fa' + s])
        q = (M[:3, :3] @ X.T).T + M[:3, 3]
        e = smooth(.05, -.05, q[:, 1]) * (t > .5)
        W *= (1 - t)[:, None]
        W[:, idx['ua' + s]] += t * (1 - e)
        W[:, idx['fa' + s]] += t * e
    return W


def over_pants(W, G, X, m, idx):
    # the hem lies on the seat, so it has to follow the thighs like the trousers do
    b = (.85 * smooth(.97, .84, X[:, 1]) * (W[:, [idx[k] for k in ('uaL', 'uaR', 'faL', 'faR')]].sum(1) < .05))[:, None]
    return W * (1 - b) + weights_pants(G, X, m, idx) * b


def weights_pants(G, X, m, idx):
    n = len(X)
    W = np.zeros((n, len(idx)))
    y, x = X[:, 1], X[:, 0]
    h = smooth(.76, .98, y)
    side = smooth(-.035, .035, x)
    leg = np.where(y < .7, (x > 0) * 1., side)
    for s, k in (('L', 1), ('R', -1)):
        t = (leg if k > 0 else 1 - leg) * (1 - h)
        M = np.linalg.inv(m['sh' + s])
        q = (M[:3, :3] @ X.T).T + M[:3, 3]
        e = smooth(.085, -.085, q[:, 1])
        W[:, idx['th' + s]] += t * (1 - e)
        W[:, idx['sh' + s]] += t * e
    W[:, idx['hips']] += h
    return W


def relax_weights(W, T, it=6):
    E = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    d = np.bincount(E.ravel(), minlength=len(W)) + 1.
    for _ in range(it):
        S = W.copy()
        np.add.at(S, E[:, 0], W[E[:, 1]])
        np.add.at(S, E[:, 1], W[E[:, 0]])
        W = S / d[:, None]
    return W


def main(id, src, kind, **meta):
    d = np.load(src)
    X, T, uv, tri, mp, piece = (d[k] for k in ('X', 'T', 'uv', 'tri', 'map', 'piece'))
    bones, fr = poses()
    m, idx = fr[-1], {b: i for i, b in enumerate(bones)}
    N = normals(X, T)
    A, S, c = body(m, legs=-.02 if kind == 'pants' else 0)
    cones = [(a[:3], a[3:6], a[6], a[7]) for a in A] + [((0, S[i, 0], c[2]), (0, S[i + 6, 0], c[2]), S[i, 2], S[i + 6, 2]) for i in range(0, len(S) - 6, 6)]
    ao = occlusion(X, N, T, cones)
    names = [str(s) for s in d['names']]
    G = dict(map=mp, piece=piece, sleeveL=[i for i, s in enumerate(names) if s.startswith(('sleeve', 'cuff', 'foldsleeve')) and s.endswith('L')], sleeveR=[i for i, s in enumerate(names) if s.startswith(('sleeve', 'cuff', 'foldsleeve')) and s.endswith('R')], bodyp=[i for i, s in enumerate(names) if not s.startswith(('sleeve', 'cuff', 'foldsleeve'))])
    if kind == 'pants':  # tuck the seat in a little so shirts lie over it
        f = smooth(.80, .92, X[:, 1])[:, None] * .055
        X = X * (1 - f * [1, 0, 1])
    W = relax_weights(weights_pants(G, X, m, idx) if kind == 'pants' else over_pants(weights_top(G, X, m, idx), G, X, m, idx), T)
    off, size = pack(uv, piece)
    st = (uv + off[piece]) / size
    # page vertices are pattern vertices: seams share position, normal and weights but not uv
    P, NN, AO, WW = X[mp], N[mp], ao[mp], W[mp]
    order = np.argsort(-WW, 1)[:, :4]
    w = np.take_along_axis(WW, order, 1)
    w = np.round(w / w.sum(1, keepdims=True) * 255).astype(int)
    w[:, 0] += 255 - w.sum(1)
    # reorder for the vertex cache and for compression: sort by position along the garment
    key = np.lexsort((st[:, 0].round(2), st[:, 1].round(2), piece))
    inv = np.empty_like(key)
    inv[key] = np.arange(len(key))
    F = inv[tri]
    F = F[np.argsort(F.min(1))]
    lo, hi = P.min(0), P.max(0)
    q = np.round((P - lo) / (hi - lo) * 65535).astype('<u2')[key]
    nn = np.round(NN * 127).astype('i1')[key]
    blob = b''.join([q.tobytes(), np.round(st * 65535).clip(0, 65535).astype('<u2')[key].tobytes(), np.c_[nn, np.round(ao[mp] * 127).astype('i1')[key]].astype('i1').tobytes(),
                     order.astype('u1')[key].tobytes(), w.astype('u1')[key].tobytes(), F.astype('<u2').tobytes()])
    assert len(P) < 65536
    head = dict(n=len(P), t=len(F), lo=lo.round(5).tolist(), hi=hi.round(5).tolist(), size=round(float(size), 4), **meta)
    OUT.mkdir(exist_ok=True)
    (OUT / f'{id}.js').write_text(f'(window.WEAR = window.WEAR || {{}}).{id} = {{ ...{json.dumps(head)}, data: "{base64.b64encode(blob).decode()}" }};\n')
    if not (OUT / 'pose.js').exists() or id == 'tee':
        keys = {b: [round(float(v), 6) for v in np.linalg.inv(m[b]).T.ravel()] for b in bones}
        (OUT / 'pose.js').write_text('// inverse bone matrices of the pose the clothes were draped in\n(window.WEAR = window.WEAR || {}).pose = ' + json.dumps(keys) + ';\n')
    json.dump(dict(size=float(size), off=off.tolist(), names=names, sides=json.loads(str(d['sides']))), open(f'/tmp/g/{id}.layout.json', 'w'))
    print(id, len(P), 'verts', len(F), 'tris', len(blob) // 1024, 'KB', 'sheet', size, 'ao', ao.min().round(2), ao.mean().round(2))


if __name__ == '__main__':
    main(*sys.argv[1:4])
