"""Trousers: four panels (front and back per leg), waist pinned to the hips, hems resting on the shoes.

python jeans.py fairfax | graph | sweats | cargo | shorts | camo | track [out.npz]"""
import sys
import numpy as np
from cloth import *

# rows: distance below the waist, outer edge, inner edge (0 = centre seam), all for the wearer's left leg
STYLES = {
    'fairfax': dict(rise=.315, outer=[(0, .204), (.04, .211), (.12, .246), (.2, .28), (.3, .313), (.45, .34), (.7, .362), (.95, .366), (1.07, .366)],
                    inner=[(.315, 0), (.42, .004), (.62, .012), (.85, .024), (1.07, .034)], bend=5e-8, waist=1.04),
    'graph': dict(rise=.295, outer=[(0, .202), (.04, .208), (.12, .236), (.2, .262), (.3, .284), (.45, .284), (.62, .277), (.8, .271), (.985, .268)],
                  inner=[(.295, 0), (.4, .004), (.6, .012), (.8, .022), (.985, .028)], bend=4e-8, waist=1.04),
    'sweats': dict(rise=.33, outer=[(0, .204), (.04, .214), (.12, .256), (.2, .294), (.3, .326), (.45, .348), (.7, .356), (.88, .352), (.98, .344)],
                   inner=[(.33, 0), (.44, .003), (.62, .008), (.85, .016), (.98, .019)], bend=2.2e-7, waist=1.035),
    'cargo': dict(rise=.3, outer=[(0, .202), (.04, .208), (.12, .236), (.2, .26), (.3, .28), (.45, .276), (.65, .266), (.82, .26), (.985, .258)],
                  inner=[(.3, 0), (.4, .004), (.6, .012), (.8, .022), (.985, .029)], bend=4e-8, waist=1.04),
    'shorts': dict(rise=.28, outer=[(0, .202), (.04, .21), (.12, .238), (.2, .26), (.28, .276), (.37, .283), (.462, .285)],
                   inner=[(.28, 0), (.33, .001), (.39, .002), (.484, .003)], bend=2.5e-7, waist=1.03, end=.555),
    'camo': dict(rise=.3, outer=[(0, .204), (.04, .211), (.12, .242), (.2, .27), (.3, .294), (.4, .304), (.522, .306)],
                 inner=[(.3, 0), (.36, .001), (.44, .003), (.54, .005)], bend=3e-8, waist=1.035, end=.5),
    'track': dict(rise=.315, outer=[(0, .204), (.04, .212), (.12, .248), (.2, .282), (.3, .314), (.45, .334), (.7, .345), (.9, .335), (1.045, .318)],
                  inner=[(.315, 0), (.42, .004), (.62, .012), (.85, .024), (1.045, .03)], bend=1.5e-7, waist=1.035)}


def jeans(h, st):
    G = Garment(h)
    s = STYLES[st]
    out = curve(*[(x, -y) for y, x in s['outer']])
    inn = curve(*[(x, -y) for y, x in s['inner']])
    H, rise = s['outer'][-1][0], s['rise']
    wx = s['outer'][0][1]
    n = lambda l: max(2, round(length(l) / h))
    no, ni, nr, nw, nh = n(out), n(inn), round(rise / h), round(wx / h), round((s['outer'][-1][1] - s['inner'][-1][1]) / h)
    ext = {1: .018, -1: .04}  # crotch curve, deeper at the back
    _, fr = poses()
    leg = {k: (fr[-1]['th' + b][:3, 3], fr[-1]['sh' + b][:3, 3], fr[-1]['ft' + b][:3, 3]) for b, k in (('L', 1), ('R', -1))}
    fo = lambda y: np.interp(-y, out[:, 1][::1] * -1, out[:, 0])
    fi = lambda y: 0. if -y < rise else np.interp(-y, -inn[:, 1], inn[:, 0])
    for z, side in ((1, 'front'), (-1, 'back')):
        up = .022 if z < 0 else 0.  # the back is cut higher
        e = ext[z]
        rl = curve((0, up), (.0, -rise * .55), (-e * .25, -rise * .8), (-e, -rise))
        il = np.vstack([[(-e, -rise)], curve((-e * .35, -rise - .06), *[(x, -y) for y, x in s['inner'][1:]])])
        top = np.array([(0, up), (wx, 0)])
        for sd, k in (('L', 1), ('R', -1)):
            hip, knee, ank = leg[k]

            def place(q, k=k, z=z):
                x, y = q
                low = s['waist'] - rise  # legs start bunched up above the shoes, then drop
                Y = s['waist'] + y * (1 if y < 0 else .6) if -y < rise else low - (-y - rise) / (H - rise) * (low - s.get('end', .15))
                o, i = fo(y), fi(y)
                u = np.clip((x - i) / (o - i), 0, 1)  # 0 centre or inseam, 1 outseam
                a = (1 - u) * np.pi / 2
                tp = np.array([k * np.cos(a) * .158, 0, z * np.sin(a) * .125])
                a = (1 - u) * np.pi
                c = np.interp(Y, [ank[1], knee[1], hip[1]], [0, 1, 2])
                C = ank + (knee - ank) * c if c < 1 else knee + (hip - knee) * (c - 1)
                r = (o - i) / np.pi
                lp = np.array([C[0] + k * np.cos(a) * r, 0, C[2] + z * np.sin(a) * r])
                m = np.clip((-y - rise + .1) / .14, 0, 1)
                p = tp * (1 - m) + lp * m
                p[1] = Y
                if u == 0 and -y <= rise:
                    p[0] = 0
                return p
            side_ = {'out': (out, no), 'hem': (np.array([out[-1], inn[-1]]), nh), 'in': (il[::-1], ni), 'rise': (rl[::-1], nr), 'top': (top, nw)}
            flip = (z > 0) == (k < 0)
            G.piece_(side + sd, side_, place, flip=flip)
        G.sew((side + 'L', 'rise'), (side + 'R', 'rise'))
    for sd in 'LR':
        G.sew(('front' + sd, 'out'), ('back' + sd, 'out'))
        G.sew(('front' + sd, 'in'), ('back' + sd, 'in'))
    return G.build()


def run(st, h1=.017, h2=.0085):
    s = STYLES[st]
    _, fr = poses()
    b = body(fr[-1], legs=.006, torso=-.004, hip=.006, shod=st in ('fairfax', 'track', 'sweats'))
    bodyof = lambda t: b
    out = []

    def pins(G):
        # belt line: an ellipse as long as the waistband
        P = 4 * s['outer'][0][1] * .995
        rx, rz = .15, .104
        for _ in range(20):
            q = np.pi * (3 * (rx + rz) - np.sqrt((3 * rx + rz) * (rx + 3 * rz)))
            rx, rz = rx * P / q, rz * P / q
        t = np.linspace(0, np.pi / 2, 400)
        L = np.r_[0, np.cumsum(np.hypot(np.diff(rx * np.sin(t)), np.diff(rz * np.cos(t))))]
        R = []
        for z, side in ((1, 'front'), (-1, 'back')):
            for sd, k in (('L', 1), ('R', -1)):
                e = G.edges[side + sd, 'top']
                u = G.uv[e][:, 0] / s['outer'][0][1]
                a = np.interp(u * L[-1], L, t)
                y = s['waist'] + (.018 * (1 - u) if z < 0 else -.004 * (1 - u))
                X = np.c_[k * rx * np.sin(a), y, z * rz * np.cos(a)]
                R.append((G.map[e], lambda _, X=X: X))
        return R
    G = jeans(h1, st)
    X = simulate(G, [1] * 190, bodyof, bend=s['bend'] * .5, stretch=5e-9, log=True, gap=.004, pins=pins(G), floor=.012, mu=.5, relax=20)
    F = jeans(h2, st)
    F.X = refine(G, F, X)
    F.X = simulate(F, [1] * 80, bodyof, bend=s['bend'] * .5, stretch=5e-9, log=True, gap=.004, pins=pins(F), floor=.012, mu=.5, relax=3, subs=30, damp=2.5)
    return F


def pockets(F, A=(-.098, .088), B=(-.60, -.385), lid=.06):
    """Cargo pockets over the outseam with a flap, and the cloth they are cut from standing off the leg."""
    o = {s: F.uv[F.edges['front' + s, 'out']] for s in 'LR'}
    for s in 'LR':
        x = lambda y, q=o[s]: np.interp(-y, -q[:, 1], q[:, 0])
        at = lambda a, y: (('front' if a < 0 else 'back') + s, (x(y) - abs(a) - 1e-4, y))
        rim = lambda a, y, a0, a1, y0, y1: np.clip(np.minimum(np.minimum(a - a0, a1 - a), np.minimum(y - y0, y1 - y)) / .006, 0, 1) ** .5
        g = lambda a, b, n: np.r_[a, a + .0015, a + .004, np.linspace(a + .008, b - .008, n), b - .004, b - .0015, b]
        patch(F, 'cargo' + s, at, g(*A, 22), g(*B, 24), lambda a, y: -.001 + rim(a, y, *A, *B) * (.007 + .008 * np.clip((y - B[0]) / .2, 0, 1)))
        A2, B2 = (A[0] - .004, A[1] + .004), (B[1] - lid, B[1] + .013)
        patch(F, 'flap' + s, at, g(*A2, 22), g(*B2, 8), lambda a, y: -.001 + rim(a, y, *A2, *B2) * (.012 + .012 * np.clip((B2[1] - y) / .06, 0, 1)))


def fray(F, n=230, seed=5):
    """Loose threads hanging from a cut edge: thin ribbons, longer ones here and there."""
    rng = np.random.default_rng(seed)
    N = vertex_normals(F.X, F.T)
    for s, k in (('L', 1), ('R', -1)):
        P, U, T = [], [], []
        for side in ('front', 'back'):
            e = F.map[F.edges[side + s, 'hem']]
            p, q = F.X[e], N[e]
            L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            for t in rng.uniform(0, L[-1], n):
                at = lambda a, v: np.array([np.interp(a, L, v[:, c]) for c in range(3)])
                b, o = at(t, p), at(t, q)
                along = at(min(t + .004, L[-1]), p) - at(max(t - .004, 0), p)
                along /= np.linalg.norm(along) + 1e-9
                l = rng.uniform(.004, .009) if rng.random() < .9 else rng.uniform(.014, .034)
                d = np.array([0, -1, 0]) + along * rng.normal(0, .5) + o * rng.normal(.05, .2)
                d /= np.linalg.norm(d)
                w = along * rng.uniform(.00035, .0006)
                m = b + d * l * .5 + along * rng.normal(0, .12) * l
                i = len(P)
                P += [b - o * .0004 + [0, .001, 0] - w, b - o * .0004 + [0, .001, 0] + w, m - w * .8, m + w * .8, b + d * l + along * rng.normal(0, .3) * l]
                c = rng.uniform(.002, .018)
                U += [(c, .018), (c + .0005, .018), (c, .01), (c + .0005, .01), (c, .002)]
                T += [(i, i + 1, i + 2), (i + 1, i + 3, i + 2), (i + 2, i + 3, i + 4)]
        a, b, T = len(F.uv), len(F.X), np.array(T)
        F.uv, F.X = np.vstack([F.uv, U]), np.vstack([F.X, P])
        F.map = np.r_[F.map, b + np.arange(len(P))]
        F.tri, F.T = np.vstack([F.tri, T + a]), np.vstack([F.T, T + b])
        F.piece = np.r_[F.piece, np.full(len(P), len(F.names))]
        F.names.append('fray' + s)


if __name__ == '__main__':
    st = sys.argv[1]
    F = run(st)
    hems = [[('front' + s, 'hem', False), ('back' + s, 'hem', True)] for s in 'LR']
    if st == 'graph':  # turned-up cuffs showing the grey side of the denim
        strip(F, 'turnup', hems, [(0, 0), (-.0035, .002), (-.002, .006), (.006, .0075)] + [(d, .0075) for d in np.linspace(.013, .05, 6)] + [(.0535, .006), (.054, .002)])
    else:
        if st == 'cargo':
            pockets(F)
        if st == 'camo':
            pockets(F, (-.092, .086), (-.485, -.262), .055)
        thick = 1.6 if st == 'sweats' else 1  # fleece folds over fatter
        strip(F, 'fold', hems, [(0, 0), (-.0015, -.001 * thick), (0, -.003 * thick), (.015, -.0035 * thick), (.028, -.0035 * thick)])
        if st == 'camo':
            fray(F)
    save(sys.argv[2] if len(sys.argv) > 2 else f'/tmp/g/{st}.npz', F)
    print(len(F.X), len(F.T))
