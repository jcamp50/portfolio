"""How each top hangs with the arms up, so the page can blend towards it.

python raise.py sim tee side     lift the arms of the finished drape and let the cloth follow  ->  /tmp/g/tee_side.npz, also front, upside and upfront
python raise.py out tee          the differences to the hanging shape, per page vertex         ->  public/wear/tee_up.js
Run it after export.py and before slim.mjs, which thins both files together. The joints between chest and arm must match shrug() in robot.js and spread() in wear.js.
"""
import base64
import json
import re
import sys
from types import SimpleNamespace
import numpy as np
from scipy.spatial import cKDTree
from cloth import Garment, body, over, poses, simulate, vertex_normals
from export import OUT, occlusion

FAR = {'puffer': .42}  # further than REACH
SHAPES = {'side': (1.45, 0.), 'front': (1.45, 1.4), 'upside': (2.6, 0.), 'upfront': (2.6, 1.4)}  # how far the arms go up, and how far round from sideways to the front
BENDS, REACH = 3, .26  # joints between chest and arm; the farthest a point may move, in metres (REACH in wear.js)
CLOTH = {  # thickness of the mesh, bend, stretch, gap to the body, extra body: as in the scripts that draped them
    'tee': (.008, 4e-7, 1e-8, .005, dict(build=.015, waist=.024, hip=.014, fore=.012)), 'bayern': (.008, 5e-7, 1e-8, .005, dict(build=.015, waist=.024, hip=.014, fore=.012)),
    'run': (.008, 7e-7, 1e-8, .005, dict(build=.015, waist=.024, hip=.014, fore=.012)), 'tank': (.008, 5e-7, 1e-8, .005, dict(build=.015, waist=.024, hip=.014, fore=.012)),
    'hoodie': (.0095, 1.2e-7, 1e-8, .008, dict(torso=.004, build=.016, hip=.006)), 'crop': (.0095, 1.4e-7, 1e-8, .008, dict(torso=.004, build=.016, hip=.006)),
    'moto': (.0095, 1.6e-8, 1e-8, .008, dict(torso=.004, build=.016, hip=.006)),
    'puffer': (.0098, 3e-9, 1e-8, .017, dict(torso=.012, build=.028, hip=.014, waist=.012, fore=.006)),
    'shirt': (.0088, 2.2e-7, 8e-9, .006, dict(build=.012, waist=.012, hip=.012, fore=.003)), 'shirttuck': (.0088, 2.2e-7, 8e-9, .006, dict(build=.012, waist=.012, hip=.012, fore=.003))}


def rot(axis, a):
    x, y, z = axis / np.linalg.norm(axis)
    K = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def about(p, R):
    M = np.eye(4)
    M[:3, :3], M[:3, 3] = R, p - R @ p
    return M


def lift(m, s, a, front):
    """The turn that takes arm s up by a, as a matrix in the space the clothes were draped in."""
    k = 1 if s == 'L' else -1
    out = np.array([k * np.cos(front), 0, np.sin(front)])
    return about(m['ua' + s][:3, 3], rot(np.cross(-m['ua' + s][:3, 1], out), a))


def raised(m, a, front):
    m = dict(m)
    for s in 'LR':
        M = lift(m, s, a, front)
        for b in ('ua', 'fa', 'ha'):
            m[b + s] = M @ m[b + s]
    return m


def soft(names, piece):  # the pieces that move; folds and collars follow them
    return np.isin(piece, [i for i, n in enumerate(names) if not n.startswith(('fold', 'collar'))])


def sim(id, shape):
    UP, front = SHAPES[shape]
    h, bend, stretch, gap, grow = CLOTH[id]
    d = np.load(f'/tmp/g/{id}.npz')
    names, piece, mp, uv = [str(n) for n in d['names']], d['piece'], d['map'], d['uv']
    keep = soft(names, piece)
    use, inv = np.unique(mp[keep], return_inverse=True)
    G = SimpleNamespace(h=h, names=names, uv=uv[keep], piece=piece[keep], map=inv, X=d['bare' if id == 'puffer' else 'X'][use])  # a down jacket is filled again afterwards
    new = np.full(len(uv), -1)
    new[keep] = np.arange(keep.sum())
    G.tri = new[d['tri'][keep[d['tri']].all(1)]]
    G.T = G.map[G.tri]
    Garment.constraints(G)
    m = poses()[1][-1]
    hold = np.isin(G.piece, [i for i, n in enumerate(names) if n.startswith('hood')])
    for k, line in json.loads(str(d['sides'])).items():  # the neckline stays where it is, and what lies under a collar
        q, side = k.split('.')
        if q in ('front', 'frontL', 'frontR', 'back') and side.startswith('neck'):
            hold |= (G.piece == names.index(q)) & (cKDTree(line).query(G.uv)[0] < (.03 if id.startswith('shirt') else 1e-4))
    hold |= np.isin(G.piece, [i for i, n in enumerate(names) if n in ('ribfront', 'ribback')]) & (G.X[G.map][:, 1] > 1.3)
    if id == 'shirttuck':
        from shirt import BACK, CH, TUCK
        hold |= (abs(G.uv[:, 1] - TUCK) < 1e-4) & (((G.piece == 0) & (G.uv[:, 0] > .017)) | ((G.piece == 1) & (G.uv[:, 0] > CH - BACK - .001)))
    still = np.unique(G.map[hold])
    at = G.X[still].copy()
    n = round(20 + 24 * UP) * (2 if id == 'puffer' else 1)
    frames = [0] * 4 + [.5 - .5 * np.cos(np.pi * i / n) for i in range(n)] + [1] * 40
    bodyof = lambda t: over(body(raised(m, UP * t, front), **grow), '/tmp/g/fairfax.npz')
    if id == 'puffer':
        from puffer import bodyof as under
        bodyof = lambda t: under([raised(m, UP * t, front)] * 2)(0)
    pins = [(still, lambda t: at)] if len(still) else []
    cb = None
    if id == 'puffer':  # the elastic keeps the cuffs near the wrists, and its weight keeps the open front from swinging wide
        for s in 'LR':
            i = np.unique(G.map[G.piece == names.index('cuff' + s)])
            p, back = np.c_[G.X[i], np.ones(len(i))], np.r_[m['fa' + s][:3, 1] * .055 * UP / 2.6, 0]
            pins.append((i, lambda t, s=s, p=p, back=back: ((p + back * t) @ lift(m, s, UP * t, front).T)[:, :3]))
        S = json.loads(str(d['sides']))
        e = np.unique(np.concatenate([G.map[(G.piece == names.index(q)) & (cKDTree(S[q + '.zip']).query(G.uv)[0] < 1e-3)] for q in ('frontL', 'frontR')]))
        mid = np.unique(G.map[(G.piece == names.index('back')) & (abs(G.uv[:, 0]) < .006)])
        x0 = G.X[e, 0] * np.interp(G.X[e, 1], (.85, 1.35), (1.25, 1.05))

        def cb(q, X, V):
            X[e, 0] += (x0 - X[e, 0]) * .25
            V[e, 0] *= .75
            X[mid, 0] *= .8
    # layers are kept well apart: at the usual distance the folds at the shoulder cut through each other
    X = simulate(G, frames, bodyof, bend=bend, stretch=stretch, gap=gap, thick=1.3 * h, relax=3, subs=24, damp=2., mu=.08 if id == 'puffer' else .3, log=True, pins=pins or None, cb=cb)
    np.savez(f'/tmp/g/{id}_{shape}.npz', X=X, use=use)


def read(id):
    s = (OUT / f'{id}.js').read_text()
    w = json.loads(re.search(r'\{ \.\.\.(\{.*?\}), data', s).group(1))
    b = np.frombuffer(base64.b64decode(re.search(r'data: "([^"]+)"', s).group(1)), 'u1')
    o = 0

    def take(t, k, c):
        nonlocal o
        a = b[o:o + k * c * np.dtype(t).itemsize].view(t).reshape(k, c)
        o += a.nbytes
        return a
    n = w['n']
    lo, hi = np.array(w['lo']), np.array(w['hi'])
    P = lo + take('<u2', n, 3) / 65535 * (hi - lo)
    st, q = take('<u2', n, 2) / 65535, take('i1', n, 4) / 127
    return w, P, st, q[:, :3], q[:, 3], take('u1', n, 4), take('u1', n, 4) / 255, take('<u2', w['t'], 3).astype(int)


def out(id):
    page = read(id)
    blob = b''.join(change(id, shape, *page) for shape in SHAPES)
    (OUT / f'{id}_up.js').write_text(f'(window.WEAR = window.WEAR || {{}}).{id}_up = {{ n: {len(page[1])}, {f'far: {FAR[id]}, ' if id in FAR else ''}data: "{base64.b64encode(blob).decode()}" }};\n')
    print(id, len(blob) // 1024, 'KB')


def ride(P, X0, X1, T, tell, of):
    """Points P that lie on the cloth X0, carried along to X1; also how far they were off it."""
    N0, N1 = vertex_normals(X0, T), vertex_normals(X1, T)
    _, q = cKDTree(np.c_[X0[T].mean(1), of[T].mean(1)]).query(np.c_[P, tell], k=24)
    a, b, c = (X0[T[q, i]] for i in range(3))
    u, v, w = b - a, c - a, P[:, None] - a
    dot = lambda x, y: (x * y).sum(-1)
    uu, uv, vv, wu, wv = dot(u, u), dot(u, v), dot(v, v), dot(w, u), dot(w, v)
    k = np.maximum(uu * vv - uv ** 2, 1e-16)
    B = np.stack([(vv * wu - uv * wv) / k, (uu * wv - uv * wu) / k], -1)
    B = np.concatenate([1 - B.sum(-1, keepdims=True), B], -1).clip(0, 1)
    B /= B.sum(-1, keepdims=True)
    far = np.linalg.norm(P[:, None] - (B[..., None] * X0[T[q]]).sum(2), axis=-1)
    i, best = np.arange(len(P)), (far + abs(of[T].mean(1)[q] - tell[:, None])).argmin(1)
    t, B = T[q[i, best]], B[i, best][..., None]

    def frame(X, N):
        n = (B * N[t]).sum(1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        e = X[t[:, 1]] - X[t[:, 0]]
        e -= dot(e, n)[:, None] * n
        e /= np.linalg.norm(e, axis=1, keepdims=True)
        return (B * X[t]).sum(1), np.stack([e, n, np.cross(e, n)], -1)
    (p0, F0), (p1, F1) = frame(X0, N0), frame(X1, N1)
    return p1 + np.einsum('nij,nkj,nk->ni', F1, F0, P - p0), far[i, best]


def change(id, shape, w, P, st, N0, ao0, I, W, T):
    UP, front = SHAPES[shape]
    d, u = np.load(f'/tmp/g/{id}.npz'), np.load(f'/tmp/g/{id}_{shape}.npz')
    names, piece, mp = [str(n) for n in d['names']], d['piece'], d['map']
    bones, fr = poses()
    m = fr[-1]
    # skin matrices of the raised pose, with the joints in between
    B = {b: np.eye(4) for b in range(len(bones))}
    near = {}
    for s in 'LR':
        i = [bones.index(b + s) for b in ('ua', 'fa', 'ha')]
        for b in i:
            B[b] = lift(m, s, UP, front)
        near[s] = i
    M = np.zeros((len(P), 4, 4))
    arm = {s: (W * np.isin(I, near[s])).sum(1) for s in 'LR'}
    total = W.sum(1)
    a = np.maximum(arm['L'], arm['R']) / total
    for s in 'LR':
        k = arm[s] >= arm['R' if s == 'L' else 'L']
        t = a[k] * (BENDS + 1)
        steps = np.array([lift(m, s, UP * i / (BENDS + 1), front) for i in range(BENDS + 2)])
        n = np.minimum(np.floor(t).astype(int), BENDS)
        f = (t - n)[:, None, None]
        M[k] = steps[n] * (1 - f) + steps[n + 1] * f
    # where each page vertex went
    pos = np.full((len(d['X']), 3), np.nan)
    pos[u['use']] = u['X']
    if id == 'puffer':
        from puffer import field, swell
        k = soft(names, piece)
        T1 = mp[d['tri'][k[d['tri']].all(1)]]
        H = field(d['uv'], piece, names, {a: np.array(b) for a, b in json.loads(str(d['sides'])).items()})
        Y = swell(np.nan_to_num(pos), T1, np.where(k, H, 0), np.where(k, mp, 0))
        pos[u['use']] = Y[u['use']]
    L = json.load(open(f"/tmp/g/{'shirt' if id == 'shirttuck' else id}.layout.json"))
    sheet = (d['uv'] + np.array(L['off'])[piece]) / L['size']
    dist, j = cKDTree(np.c_[d['X'][mp], sheet * .5]).query(np.c_[P, st * .5])
    assert dist.max() < .001
    to = pos[mp[j]]
    ok = ~np.isnan(to[:, 0])
    Mi = np.linalg.inv(M)
    D = np.zeros_like(P)
    D[ok] = np.einsum('nij,nj->ni', Mi[ok, :3, :3], to[ok]) + Mi[ok, :3, 3] - P[ok]
    tell = a[:, None] * .06  # a sleeve's hem hangs close to the side of the body, but belongs to the sleeve
    e, q = cKDTree(np.c_[P, tell][ok]).query(np.c_[P, tell][~ok], k=6)  # folds and collars go along with the cloth they are sewn to
    g = 1 / (e + .003) ** 2
    D[~ok] = (D[ok][q] * (g / g.sum(1, keepdims=True))[..., None]).sum(1)
    X = np.einsum('nij,nj->ni', M[:, :3, :3], P + D) + M[:, :3, 3]
    S0 = d['map'][d['tri'][soft(names, piece)[d['tri']].all(1)]]  # and where they lie close to it, they lie on it the same way as before
    of = np.zeros(len(pos))
    of[mp[j]] = tell[:, 0]
    Y, near = ride(P[~ok], d['X'], np.nan_to_num(pos), S0, tell[~ok, 0], of)
    k = np.flatnonzero(~ok)
    f = np.clip((.015 - near) / .008, 0, 1)[:, None]
    X[k] += (Y - X[k]) * f
    D[k] = np.einsum('nij,nj->ni', Mi[k, :3, :3], X[k]) + Mi[k, :3, 3] - P[k]
    _, one, inv = np.unique(P.round(5), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    F = inv[T]
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    was, now = vertex_normals(P[one], F)[inv], vertex_normals(X[one], F)[inv]
    now = np.einsum('nij,nj->ni', Mi[:, :3, :3], now)
    now /= np.linalg.norm(now, axis=1, keepdims=True)
    dN = np.where((was * N0).sum(1, keepdims=True) > .5, now, now * np.sign((was * N0).sum(1, keepdims=True)))
    r = raised(m, UP, front)
    A, S, c = body(r)
    cones = [(v[:3], v[3:6], v[6], v[7]) for v in A] + [((0, S[i, 0], c[2]), (0, S[i + 6, 0], c[2]), S[i, 2], S[i + 6, 2]) for i in range(0, len(S) - 6, 6)]
    ao = occlusion(X[one], vertex_normals(X[one], F), F, cones)[inv]
    print(id, shape, len(P), 'largest move', np.abs(D).max().round(3), 'ao', ao0.mean().round(2), ao.mean().round(2))
    far = FAR.get(id, REACH)
    assert np.abs(D).max() < far
    ao = ao.clip(.25, 1)  # deep in a fold the cloth may touch itself, which counts as fully dark
    D, ao, dN = np.round(D / .0003) * .0003, np.round(ao * 30) / 30, np.round(dN * 40) / 40  # no finer than anyone can see, so the file packs small
    return np.round(np.c_[D / far, ao] * 32767).astype('<i2').tobytes() + np.round(np.c_[dN, np.zeros(len(P))] * 127).astype('i1').tobytes()


if __name__ == '__main__':
    {'sim': sim, 'out': out}[sys.argv[1]](*sys.argv[2:])
