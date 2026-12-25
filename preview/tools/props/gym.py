"""Rack, bar, plates, collars, kettlebell and shaker. The rack stands behind the bar, so the bar has room to travel."""
import numpy as np
from kit import *
from textures import cell

BLACK, STEEL = '#1b1c1e', '#b9bbbd'
BZ, UZ, UX, S = -.9, -1.135, .66, .06  # bar, uprights (z, x), tube size
rack = []
add = rack.append
PB = dict(rough=.5, metal=.2, grain=.3)

for k in (-1, 1):
    x = k * UX
    holes = [raw_rod(.0085, .2, 10, 'z', (x, y, UZ)) for y in np.arange(.2, 2.15, .1)]
    up = cut(*raw_box(S, 2.2, S, (x, 1.16, UZ)), holes, bevel(.004, 2, 60), 40)
    flat = np.cross(up.P[:, 1] - up.P[:, 0], up.P[:, 2] - up.P[:, 0])
    flat /= np.linalg.norm(flat, axis=1)[:, None].clip(1e-12)
    m = np.abs(flat).max(1) > .999
    m &= ~((np.abs(up.P[..., 0] - x).max(1) < .0095) & (np.abs(flat[:, 2]) < .5))
    up.N[m] = flat[m][:, None]
    add(split(up, .3).of(BLACK, **PB))
    add(box(S + .004, .012, S + .004, .003).move(x, 2.264, UZ).of('#0f1011', .7))
    # foot, its gusset plates, bolts and rubber caps
    add(split(box(.062, .05, .94, .004).move(x, .035, UZ + .11), .16).of(BLACK, **PB))
    for z in (-.36, .58):
        add(box(.066, .055, .012, .003).move(x, .035, UZ + z).of('#0f1011', .75, 0, .5))
    for z in (-.3, .5):
        add(rod(.03, .012, .002, 20).move(x, .006, UZ + z).of('#0f1011', .85, 0, .5))
    for s in (-1, 1):
        V = [(0, .058, -.15), (0, .058, .15), (0, .1, .15), (0, .24, .034), (0, .24, -.034), (0, .1, -.15)]
        n = len(V)
        t = .003
        pl = obj([(t * q, y, z) for q in (-1, 1) for _, y, z in V], [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], bevel(.0012, 1), 30)
        c = np.cross(pl.P[:, 1] - pl.P[:, 0], pl.P[:, 2] - pl.P[:, 0])
        if (c * (pl.P.mean(1) - pl.P.mean((0, 1)))).sum() < 0:
            pl = pl.face(at=tuple(pl.P.mean((0, 1))))
        add(pl.move(x + s * (S / 2 + .003), 0, UZ).of(BLACK, **PB))
        for y, z in ((.2, 0), (.13, 0), (.085, .11), (.085, -.11)):
            add(screw(.0085, .006).rz(-s * PI / 2).move(x + s * (S / 2 + .006), y, UZ + z).of('#a5a7aa', .3, 1))
    # arm the bar rests on: a steel channel with a plastic saddle and a raised lip
    y = 1.36 - .0135
    add(box(.05, .06, .29, .004).move(x, y - .042, UZ + S / 2 + .145).of(BLACK, **PB))
    add(box(.052, .012, .28, .003).move(x, y - .0063, UZ + S / 2 + .142).of('#b3211a', .55, 0, .6))
    add(box(.05, .1, .014, .004).move(x, y - .006, BZ + .036).of(BLACK, **PB))
    add(box(.052, .05, .006, .002).move(x, y + .018, BZ + .026).of('#b3211a', .55, 0, .6))
    for s in (-1, 1):  # bracket that wraps the upright, with its pin
        add(box(.005, .15, .11, .002).move(x + s * (S / 2 + .004), y - .06, UZ + .01).of('#2a2b2e', .45, .4, .3))
    add(rod(.0078, .1, .001, 14, axis='x').move(x, y - .11, UZ + .02).of(STEEL, .3, 1))
    add(lathe([(.013, 0), (.0145, .003), (.0145, .016), (.011, .02), (0, .02)], 18, angle=40).rz(-k * PI / 2).move(x + k * .04, y - .11, UZ + .02).of('#b3211a', .5, 0, .4))
    # plates that carry the pull-up bar out in front
    V = [(2.245, -.03), (2.245, .185), (2.175, .185), (2.11, .03), (2.11, -.03)]
    n = len(V)
    pl = obj([(q * .003, y_, z) for q in (-1, 1) for y_, z in V], [tuple(range(n)), tuple(range(n, 2 * n))[::-1]] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], bevel(.0012, 1), 30)
    add(pl.face(at=tuple(pl.P.mean((0, 1)))).move(x - k * (S / 2 + .003), 0, UZ).of(BLACK, **PB))
    for y_, z in ((2.22, 0), (2.135, 0)):
        add(screw(.0085, .006).rz(k * PI / 2).move(x - k * (S / 2 + .006), y_, UZ + z).of('#a5a7aa', .3, 1))
# beams that tie the two sides together
add(split(box(2 * UX - .06, .05, .05, .004).move(0, .035, UZ - .32), .2).of(BLACK, **PB))
add(split(box(2 * UX - .06, .06, .05, .004).move(0, 2.2, UZ), .2).of(BLACK, **PB))
add(box(.24, .044, .003, .001, 1).move(0, 2.2, UZ + .0265).of('#c3c5c7', .35, .9, .1))

# pull-up bar, on its own so it can give a little
CROSS = [rod(.0165, 2 * UX - S - .006, .001, 20, axis='x').uv(lambda P, N: np.stack([P[..., 0], np.arctan2(P[..., 1], P[..., 2]) * .0165], -1)).of('#9da0a3', .4, 1, .9, 'knurl')]

# the bar: smooth shaft, knurled grips with a thin ring each side, sleeves with fine grooves
round_ = lambda r: (lambda P, N: np.stack([P[..., 0], np.arctan2(P[..., 1], P[..., 2]) * r], -1))
bar = []
def shaft(a, b, knurl):
    p = lathe([(.0136, a), (.0136, b)] if knurl else [(.0133, a), (.0133, b)], 20).rz(-PI / 2)
    p = p.uv(round_(.0136))
    big = np.ptp(p.U[..., 1], axis=1) > .04
    p.U[..., 1] = np.where(big[:, None] & (p.U[..., 1] < 0), p.U[..., 1] + 2 * PI * .0136, p.U[..., 1])
    return p.of('#a9acaf' if knurl else '#c6c8ca', .42 if knurl else .25, 1, 1 if knurl else .1, 'knurl' if knurl else 'paint')
marks = [(0, .06, True), (.06, .18, False), (.18, .4, True), (.4, .407, False), (.407, .66, True), (.66, .745, False)]
for a, b, k in marks:
    bar += [shaft(a, b, k), shaft(-b, -a, k)]
for k in (-1, 1):
    pr = [(.0135, .738), (.034, .738), (.0365, .7405), (.0365, .7675), (.034, .77), (.0245, .77)]
    for x in np.arange(.8, 1.13, .04):
        pr += [(.0245, x), (.0238, x + .0012), (.0238, x + .0032), (.0245, x + .0044)]
    pr += [(.0245, 1.146), (.023, 1.15), (.0175, 1.15), (.0165, 1.146), (0, 1.146)]
    s = lathe(pr, 20, angle=25).rz(-PI / 2)
    bar.append((s if k > 0 else s.ry(PI)).of('#c0c2c4', .24, 1, .1))
    bar.append((rod(.0162, .003, .0008, 20, axis='x').move(1.1475, 0, 0) if k > 0 else rod(.0162, .003, .0008, 20, axis='x').move(-1.1475, 0, 0)).of('#b3211a', .5))

# rubber plates. The lettered side looks along +x; the middle of the plate is the origin
def plate(name, rad, w, tint):
    h, R = w / 2, rad * .8
    q = []
    side = [(R, h - .006), (R + .004, h - .0045), (rad * .85, h - .0008), (rad * .87, h), (rad - .007, h), (rad - .002, h - .002), (rad, h - .007)]
    prof = [(r, -y) for r, y in side] + [(r, y) for r, y in side[::-1]]
    q.append(lathe(prof, 60, angle=40).of(tint, .72, 0, 1))
    face = lathe([(R, h - .006), (.052, h - .006)], 48, angle=40)
    q.append(face.uv(lambda P, N: cell(name, np.stack([P[..., 0] / R / 2 + .5, -P[..., 2] / R / 2 + .5], -1))).of('#ffffff', .72, 0, 1, 'label'))
    q.append(lathe([(.052, -h + .006), (R, -h + .006)], 48, angle=40).of(tint, .72, 0, 1))
    hub = [(.0255, h - .001), (.0265, h), (.045, h), (.0475, h - .002), (.049, h - .0062), (.053, h - .0062)]
    q.append(lathe([(r, -y) for r, y in hub[::-1]], 32, angle=30).face(0, -1, 0).of('#b5b7ba', .3, 1))
    q.append(lathe([(.0255, -h + .001), (.0255, h - .001)], 24).of('#b5b7ba', .3, 1))
    q.append(lathe(hub[::-1], 32, angle=30).of('#b5b7ba', .3, 1))
    # letters read upright when the plate hangs on the bar: up is +y, and seen from +x right is -z
    M = np.array([[0, 1., 0], [0, 0, -1.], [-1., 0, 0]])
    return [p.matrix(M) for p in q]
PL = {'p100': plate('p100', .225, .046, '#1b1b1c'), 'p45': plate('p45', .225, .036, '#8c1a15'), 'p25': plate('p25', .18, .03, '#1b1b1c'), 'p10': plate('p10', .13, .024, '#1b1b1c'), 'p5': plate('p5', .1, .02, '#1b1b1c')}

# a clamp collar, its inner face at x = 0
COL = [lathe([(.0252, .001), (.0265, 0), (.041, 0), (.0425, .0015), (.0425, .0245), (.041, .026), (.0265, .026), (.0252, .025)], 32, angle=30).rz(-PI / 2).of('#1d1e20', .5, 0, .6),
       box(.026, .02, .024, .004).move(.013, .046, 0).of('#1d1e20', .5, 0, .6), box(.02, .008, .056, .0035).rx(.25).move(.013, .057, .014).of('#b3211a', .45, 0, .4), rod(.003, .03, .0006, 10, axis='x').move(.013, .053, -.008).of(STEEL, .3, 1)]

# kettlebell: one casting, so ball, horns and handle flow into each other
H = np.array([(-.03, -.1, 0), (-.05, -.075, 0), (-.0605, -.045, 0), (-.058, -.018, 0), (-.041, .001, 0), (-.016, .008, 0)])
H = smooth_path(np.r_[H, H[::-1] * [-1, 1, 1]], 30)
def iron(x, y, z):
    p = np.stack([x, y, z], -1)
    d = np.full(x.shape, 9.)
    for a, b in zip(H[:-1], H[1:]):
        u = b - a
        t = np.clip(((p - a) @ u) / (u @ u), 0, 1)[..., None]
        d = np.minimum(d, np.linalg.norm(p - a - t * u, axis=-1))
    r = np.sqrt(x ** 2 + ((y + .166) / .985) ** 2 + z ** 2)
    g = melt(r - .1, d - .0162, .022)
    foot = np.maximum(np.sqrt(x ** 2 + z ** 2) - .057, y + .205)
    g = melt(g, foot, .03)
    return -melt(-g, y + .263, .012)  # cut flat, with a soft edge
bell = [field(iron, (-.112, -.27, -.112), (.112, .034, .112), .005, ratio=.7).of('#1b1c1e', .6, .35, 1.6)]
def patch(u, v):
    a, b = (u - .5) * .98, (v - .5) * .52
    r = .1009
    return (r * math.sin(a) * math.cos(b), -.166 + r * .985 * math.sin(b), r * math.cos(a) * math.cos(b))
lab = grid(patch, 14, 8).face(0, 0, 1)
bell.append(lab.uv(lambda P, N: cell('kb', np.stack([np.arctan2(P[..., 0], P[..., 2]) / .98 + .5, np.arcsin(((P[..., 1] + .166) / .985 / .1009).clip(-1, 1)) / .52 + .5], -1).clip(0, 1))).of('#ffffff', .6, .35, 1.6, 'label').lit(.97))
for k in (-1, 1):  # colour bands low on the horns
    i = 6 if k < 0 else len(H) - 7
    d = H[i + 1] - H[i - 1]
    pts = np.array([H[i] - d * .26, H[i], H[i] + d * .26])
    bell.append(tube(pts, .0168, 20).of('#b3211a', .5, 0, .8))

# a shaker, full: black screw lid with a flip cap over the spout, frosted cup, the drink seen through it
K, LID = 1.18, '#151618'
def cup(y):
    return .0345 + .0105 * y / .168
shake = [lathe([(0, .003), (.028, .003), (.0295, 0), (.0325, 0), (cup(.005), .005), (cup(.06), .06), (cup(.12), .12), (cup(.165), .165)], 48, angle=50).of('#c4c8cb', .42, 0, .5, 'frost'),
         lathe([(0, .005), (.031, .005), (cup(.01) - .0022, .01), (cup(.06) - .0022, .06), (cup(.128) - .0022, .128), (cup(.128) - .004, .1292), (0, .1288)], 40, angle=50).of('#b08a68', .55),
         lathe([(cup(.16), .16), (.0478, .16), (.049, .1615), (.049, .1845), (.0478, .1865), (.0462, .188), (.044, .192), (.036, .1985), (.022, .203), (0, .2045)], 48, angle=35).of(LID, .38, 0, .5)]
for i in range(48):  # grip ribs round the rim
    a = i / 48 * 2 * PI
    shake.append(rod(.0011, .019, .0004, 6).move(.049 * math.cos(a), .173, .049 * math.sin(a)).of(LID, .38, 0, .5))
shake.append(lathe([(.0148, .19), (.0132, .2), (.0126, .222), (.0118, .2235), (0, .2235)], 28, angle=40).move(.026, 0, 0).of(LID, .38, 0, .5))
for k in (-1, 1):  # ears that hold the hinge
    shake.append(slab(rounded(.017, .032, .006, 5), .0045, .0014, 2).rx(PI / 2).move(-.022, .206, k * .0125 + .00225).of(LID, .38, 0, .5))
shake.append(rod(.0024, .029, .0006, 12, axis='z').move(-.022, .2165, 0).of('#8f9295', .35, .8))
arm = smooth_path([(-.05, .238, 0), (-.038, .2275, 0), (-.024, .2175, 0), (-.008, .2195, 0), (.008, .2255, 0), (.026, .2272, 0), (.046, .2262, 0)], 30)
shake.append(sweep(arm, rounded(.019, .0042, .0018, 3), size=np.c_[np.interp(np.linspace(0, 1, 31), [0, .12, .5, .72, 1], [.72, .85, .95, 1.4, .8]), np.ones(31)], up=(0, 0, 1)).of('#0f1011', .34, 0, .5))
for i in range(6):  # measuring marks
    y, w = .04 + i * .018, .3 if i % 2 else .46
    ring = [((cup(y) + .0003) * math.sin(a), y, (cup(y) + .0003) * math.cos(a)) for a in np.linspace(-w / 2, w / 2, 7)]
    shake.append(tube(np.array(ring), .0007, 6).of('#2a2c2e', .6))
add([p.scale(K).ry(-.35).move(-.98, 0, -.42) for p in shake])

NODES = {'rack': rack, 'cross': CROSS, 'bar': bar, 'collar': COL, 'bell': bell, **PL}
AT = {'cross': (0, 2.2, -.98), 'bar': (0, 1.36, BZ), 'collar': (0, 9, 0), 'bell': (.92, .265, .2), **{k: (0, 12 + i, 0) for i, k in enumerate(PL)}}
