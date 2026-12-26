"""The desk, everything on it, and the chair. Desk space: I sit at z = 0 and look along +z."""
import numpy as np
from kit import *
from textures import cell

BLACK, ALU, WHITE = '#1a1b1d', '#c6c8ca', '#e9e6de'
TOP = .73
STILL = []
add = STILL.append

# ---------------------------------------------------------------- table
top = slab(rounded(1.14, .62, .035, 6), .028, .0035, 3).move(0, TOP - .028, .56).grain_along('x')
add(split(top.uv(lambda P, N: top.U), .09).of('#ffffff', .52, 0, .35, 'wood'))
sq = rounded(.038, .038, .006, 2)
for k in (-1, 1):  # two closed loops of square tube
    x = k * .49
    loop = bent([(x, .031, .31), (x, .031, .81), (x, TOP - .048, .81), (x, TOP - .048, .31)], .03, 5, True)
    add(split(sweep(loop, sq, True, up=(1, 0, 0)), .16).of(BLACK, .55, .25, .3))
    add(box(.09, .005, .4, .001).move(x, TOP - .0305, .56).of(BLACK, .55, .25, .3))
    for z in (.33, .79):
        add(rod(.016, .012, .002, 18).move(x, .006, z).of('#0f1011', .8))
    for z in (.4, .56, .72):
        add(screw(.005, .003).rx(PI).move(x + k * -.032, TOP - .033, z).of('#8d8f91', .35, 1))
add(split(box(.96, .038, .02, .003).move(0, TOP - .06, .815), .16).of(BLACK, .55, .25, .3))
add(lathe([(.0255, 0), (.0255, .002), (.024, .003), (.021, .003), (.019, .001), (.019, -.02)], 28).move(.44, TOP, .79).of('#141516', .5))
add(lathe([(.019, -.012), (0, -.012)], 24).move(.44, TOP, .79).of('#050505', .9))

# ---------------------------------------------------------------- laptop: base here, lid hinged on its own node
LX, LZ, BW, BD = 0, .5, .314, .222
base = slab(rounded(BW, BD, .011, 5), .0115, .0022, 3).move(LX, TOP + .0022, LZ).of(ALU, .42, .85, .05)
add(base)
deck = TOP + .0138
kw, kd = .272, .105
add(slab(rounded(kw, kd, .003, 2), .0005, 0).move(LX, deck, LZ + .036).uv(lambda P, N: cell('keys', np.stack([.5 - (P[..., 0] - LX) / kw, (P[..., 2] - LZ - .036) / kd + .5], -1))).of('#ffffff', .6, 0, .3, 'label'))
pad = slab(rounded(.12, .07, .004, 3), .0004, 0).move(LX, deck, LZ - .062)
add(pad.of('#a9abad', .34, .85, .04))
add(tube(np.r_[np.c_[rounded(.121, .071, .0045, 3), np.zeros(16)]][:, [0, 2, 1]] * [1, 1, -1] + [LX, deck + .0002, LZ - .062], .0004, 4, True).of('#5d5f61', .5, .5))
add(rod(.0052, .24, .001, 16, axis='x').move(LX, TOP + .0125, LZ + .1125).of('#3a3b3d', .4, .8))
for x in (-.13, .13):
    for z in (-.09, .09):
        add(rod(.006, .003, .0008, 14).move(LX + x, TOP + .0015, LZ + z).of('#111213', .9))
for i, z in enumerate((.055, .036)):  # two ports on the left side
    add(box(.001, .0034, .009, .0004, 1).move(LX + BW / 2, TOP + .008, LZ + z).of('#0a0a0b', .6))
cable = smooth_path([(LX + BW / 2 + .02, TOP + .008, LZ + .055), (LX + BW / 2 + .06, TOP + .004, LZ + .058), (.3, TOP + .0025, .66), (.395, TOP + .0025, .73), (.436, TOP + .006, .782), (.44, TOP - .03, .79), (.445, .5, .8), (.45, .2, .79), (.42, .03, .76), (.36, .006, .7), (.27, .016, .66)], 60)
add(tube(cable, .0021, 7).of(WHITE, .55))
add(box(.058, .028, .058, .006, 3).move(.24, .0142, .66).of(WHITE, .35))
add(rod(.0046, .022, .001, 14, axis='x').move(LX + BW / 2 + .0105, TOP + .008, LZ + .055).of(WHITE, .4))

# the lid's own space: hinge at the origin, screen towards me (-z)
LID = [slab(rounded(BW, .214, .011, 5), .0048, .0018, 3).rx(PI / 2).move(0, .1085, -.0024).of(ALU, .42, .85, .05),
       slab(rounded(BW - .006, .206, .008, 4), .0004, 0).rx(PI / 2).rx(PI).move(0, .1085, -.0026).of('#0a0b0c', .15)]
# a strip of red tape, torn at the ends and lifting a little
tw, th = .087, .027
tape = grid(lambda u, v: ((u - .5) * (tw + .0016 * math.sin(v * 21) + .001 * math.sin(v * 53)), (v - .5) * th, .0026 + .0011 * max(0, abs(u - .5) * 2 - .82) / .18 + .00016 * math.sin(u * 31 + v * 5)), 26, 6, thick=.0003, angle=60)
LID.append(tape.rz(-.18).move(.02, .13, 0).of('#c81f17', .62, 0, .5))

# ---------------------------------------------------------------- mug of black coffee
mx, mz = -.36, .5
cup = lathe([(0, .0025), (.026, .0025), (.028, 0), (.033, 0), (.0365, .004), (.0385, .012), (.0395, .03), (.0395, .088), (.0388, .0915), (.0372, .093), (.0356, .0915), (.035, .088), (.0346, .061), (0, .06)], 44, angle=60)
hp = smooth_path([(-.0375, .074, 0), (-.052, .0765, 0), (-.0655, .068, 0), (-.0685, .05, 0), (-.0625, .032, 0), (-.05, .0225, 0), (-.0375, .0195, 0)], 22)
thick = 1 + .22 * np.abs(np.linspace(-1, 1, 23)) ** 6
MUG = [join(cup, sweep(hp, circle(.0062, 12, .0042), size=np.c_[thick, thick], up=(0, 0, 1), angle=180)).of('#e7e2d6', .3, 0, .25)]
MUG.append(lathe([(.0349, .0655), (.034, .0648), (0, .0648)], 32).of('#1a0d07', .08))

# ---------------------------------------------------------------- books: boards, a rounded spine, pages set back
y = TOP
for i, (w, d, h, col, turn, dx) in enumerate(((.232, .168, .031, '#2c4a35', .1, 0), (.226, .16, .024, '#ddd8ca', -.05, .004), (.206, .146, .021, '#26304a', .19, -.006))):
    b = [slab(rounded(w, d, .002, 1), .0026, .0008, 1).of(col, .78, 0, .8), slab(rounded(w, d, .002, 1), .0026, .0008, 1).move(0, h - .0026, 0).of(col, .78, 0, .8)]
    pages = box(w - .008, h - .0054, d - .009, .0006, 1).move(0, h / 2, -.0035)
    b.append(pages.uv(lambda P, N, h=h: cell('pages', np.stack([(P[..., 0] + P[..., 2]) / .4 % 1 * .98 + .01, np.clip(P[..., 1] / h, 0, 1)], -1))).of('#ffffff', .9, 0, .4, 'label'))
    a = np.linspace(-PI / 2, PI / 2, 9)
    sec = np.r_[np.c_[np.cos(a) * .0042, np.sin(a) * h / 2], [(-.003, h / 2)], [(-.003, -h / 2)]]
    sp = sweep([(-w / 2, 0, 0), (w / 2, 0, 0)], sec, up=(0, 1, 0), angle=50)
    c = sp.P.reshape(-1, 3)
    if abs(c[:, 2]).max() < h / 2 + 1e-6 and np.ptp(c[:, 1]) < np.ptp(c[:, 2]):
        sp = sp.rx(PI / 2)
    if sp.P[..., 2].max() < .0035:
        sp = sp.scale(1, 1, -1)
    sp = sp.move(0, h / 2, d / 2)
    b.append(sp.uv(lambda P, N, i=i, w=w, h=h: cell(f'spine{i}', np.stack([.5 - P[..., 0] / w * -1, P[..., 1] / h], -1).clip(0, 1))).of('#ffffff', .75, 0, .7, 'label'))
    if i == 2:
        b.append(slab(rounded(w - .004, d - .004, .001, 1), .0002, 0).move(0, h, 0).uv(lambda P, N, w=w, d=d: cell('cover', np.stack([P[..., 0] / w + .5, .5 - P[..., 2] / d], -1).clip(0, 1))).of('#ffffff', .75, 0, .7, 'label'))
    add([p.ry(turn).move(.36 + dx, y, .52) for p in b])
    y += h + .0003

# ---------------------------------------------------------------- notebook with an elastic band, and a pen
nb = [slab(rounded(.142, .206, .008, 4), .0135, .0016, 2).of('#1c1d1f', .72, 0, 1), slab(rounded(.139, .2, .006, 3), .0095, 0).move(.0018, .002, 0).of('#e9e4d6', .9),
      box(.0062, .0144, .207, .0005, 1).move(.052, .0068, 0).of('#a8201a', .85, 0, .8)]
add([p.ry(1.27).move(-.36, TOP, .72) for p in nb])
pen = [lathe([(0, -.071), (.0008, -.0705), (.0011, -.066), (.0031, -.056), (.0043, -.052), (.0044, .03), (.0044, .055), (.0036, .058), (.0036, .063), (.0022, .064), (.0022, .071), (0, .0715)], 16, angle=24).of('#c4c6c8', .24, 1), lathe([(.0045, -.05), (.0047, -.049), (.0047, -.022), (.0045, -.021)], 16).of('#151617', .7, 0, 1),
       box(.0022, .036, .0011, .0004, 1).move(0, .036, .0064).of('#c4c6c8', .24, 1), box(.0022, .002, .003, .0004, 1).move(0, .053, .005).of('#c4c6c8', .24, 1)]
add([p.rx(PI / 2).ry(.5).move(-.345, TOP + .0135 + .0047, .72) for p in pen])

# ---------------------------------------------------------------- task chair
CHAIR = []  # on its own node, because it rolls
add = CHAIR.append
SY = .46
u = np.linspace(-1, 1, 9)
def seat(a, b, up):  # a across, b front to back
    x, z = a * .245, b * .225 + .005
    edge = max(abs(a), abs(b))
    y = SY - .012 + .016 * abs(a) ** 2.4 + .01 * max(0, -b) ** 2 - .034 * max(0, b - .35) ** 1.7
    return x, y if up else y - .05 + .012 * edge ** 3, z
V, F, n = [], [], 9
for s in (1, 0):
    for b in u:
        for a in u:
            r = 1 - .13 * (abs(a) * abs(b)) ** 3  # round the corners
            V.append(seat(a * r, b * r, s))
for j in range(n - 1):
    for i in range(n - 1):
        q = j * n + i
        F += [(q, q + n, q + n + 1, q + 1), tuple(n * n + k for k in (q, q + 1, q + n + 1, q + n))]
rim = [(i, 0) for i in range(n)] + [(n - 1, j) for j in range(1, n)] + [(i, n - 1) for i in range(n - 2, -1, -1)] + [(0, j) for j in range(n - 2, 0, -1)]
rid = [j * n + i for i, j in rim]
F += [(rid[k], rid[(k + 1) % len(rid)], n * n + rid[(k + 1) % len(rid)], n * n + rid[k]) for k in range(len(rid))]
add(cage(V, F, 2).of('#232427', .92, 0, 1, 'cushion'))
piping = np.array([V[k] for k in rid]) * [1.0, 1, 1.0] + [0, -.004, 0]
c0 = piping.mean(0)
piping = c0 + (piping - c0) * [.985, 1, .985]
add(tube(smooth_path(piping, 72, True), .0032, 6, True).of('#17181a', .8))
pan = slab(rounded(.42, .39, .07, 6), .022, .008, 2).move(0, SY - .087, .003)
add(pan.of('#17181a', .6, 0, .8))

# back: a frame that curves round me, with mesh stretched across it
def back(a, h):  # a -1..1 across, h 0..1 up
    lumbar = .028 * math.exp(-((h - .3) / .2) ** 2)
    return np.array([a * (.225 - .03 * h ** 2), .54 + h * .5, -.222 - .052 * h ** 1.4 + lumbar + .045 * abs(a) ** 2.2])
fr = [(-1, .1), (-1, .3), (-1, .55), (-1, .8), (-.93, .95), (-.7, 1), (-.35, 1.012), (0, 1.015), (.35, 1.012), (.7, 1), (.93, .95), (1, .8), (1, .55), (1, .3), (1, .1), (.9, .02), (.6, 0), (0, 0), (-.6, 0), (-.9, .02)]
ring = smooth_path([back(*q) for q in fr], 72, True)
add(tube(ring, .0105, 10, True).of(BLACK, .5, 0, .8))
def panel(a, h):
    a, h = a * 2 - 1, h
    k = 1 - .075 * max(0, abs(a) * abs(h * 2 - 1)) ** 4
    return back(a * k * 1.005, .505 + (h - .5) * k * 1.01)
add(grid(panel, 14, 14).of('#ffffff', .8, 0, 0, 'mesh'))
arc = np.array([back(a, .3) + [0, 0, -.016] for a in np.linspace(-1, 1, 13)])
add(sweep(arc, rounded(.05, .008, .003, 2), up=(0, 1, 0)).of('#1f2022', .55, 0, .8))
spine = smooth_path([(0, SY - .085, -.08), (0, SY - .085, -.2), (0, SY - .05, -.262), (0, .56, -.272), (0, .68, -.262), (0, .74, -.262)], 26)
add(sweep(spine, rounded(.062, .02, .007, 3), size=np.c_[np.linspace(1.15, .8, 27), np.linspace(1.25, .8, 27)], up=(1, 0, 0)).of('#191a1c', .5, 0, .8))
for k in (-1, 1):
    arm = smooth_path([(0, .69, -.264), (k * .08, .74, -.268), (k * .15, .83, -.27), back(k * .93, .72) + [0, 0, -.004]], 16)
    add(sweep(arm, rounded(.03, .014, .005, 2), size=np.linspace(1, .7, 17), up=(0, 0, 1)).of('#191a1c', .5, 0, .8))
# mechanism, lever, gas lift
add(slab(rounded(.16, .22, .03, 4), .042, .008, 2).move(0, SY - .128, -.03).of('#141517', .55, .2, .8))
lev = smooth_path([(-.07, SY - .11, .02), (-.17, SY - .112, .02), (-.24, SY - .122, .02)], 10)
add(tube(lev, .0045, 8).of('#8f9193', .3, 1))
add(box(.055, .009, .024, .003).move(-.255, SY - .124, .02).of('#141517', .6, 0, .8))
cz = -.02
add(lathe([(.0145, .19), (.0145, SY - .125)], 24).move(0, 0, cz).of('#c9cbcd', .12, 1))
add(lathe([(.0, .075), (.03, .075), (.03, .09), (.0265, .1), (.0265, .2), (.0275, .202), (.0275, .216), (.024, .219), (.0145, .219)], 28).move(0, 0, cz).of('#151618', .5, .2, .8))
# five arms with a rib down the middle, on twin-wheel casters
add(lathe([(.03, .062), (.048, .066), (.05, .075), (.05, .098), (.045, .106), (.028, .11)], 30, angle=50).move(0, 0, cz).of('#1b1c1e', .5, 0, .8))
for i in range(5):
    a = i / 5 * 2 * PI + .3
    arm = sweep([(.03, .087, 0), (.1, .089, 0), (.18, .082, 0), (.245, .068, 0), (.268, .064, 0)], rounded(.042, .03, .009, 3), size=np.c_[[1.05, .95, .8, .68, .55], [1.05, .95, .8, .7, .6]], up=(0, 0, 1)).of('#1b1c1e', .5, 0, .8)
    q = [arm]
    q.append(rod(.0055, .03, .001, 10).move(.255, .056, 0).of('#9b9da0', .3, 1))
    turn = .7 + i * 1.9
    w = []
    for s in (-1, 1):
        w.append(lathe([(0, -.0085), (.02, -.0085), (.0245, -.007), (.0265, -.003), (.0265, .003), (.0245, .007), (.02, .0085), (.012, .0065), (0, .0065)], 22, angle=40).rx(PI / 2).move(0, 0, s * .0135).of('#101112', .7, 0, .6))
    w.append(sweep([(.027 * math.cos(t) * 1.08, .027 * math.sin(t) * 1.08, 0) for t in np.linspace(-.15, PI * .92, 14)], rounded(.012, .004, .0015, 1), up=(0, 0, 1)).of('#1b1c1e', .5, 0, .8))
    q += [p.ry(turn).move(.262, .0285, 0) for p in w]
    add([p.ry(a).move(0, 0, cz) for p in q])

NODES = {'still': STILL, 'chair': CHAIR, 'lid': LID, 'mug': MUG}
AT = {'mug': (mx, TOP, mz), 'lid': (0, TOP + .0135, .615, .3)}
