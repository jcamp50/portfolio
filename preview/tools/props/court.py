"""The hoop. Its origin is the middle of the rim and +z points away from the shooter."""
import numpy as np
from kit import *

ORANGE, STEEL, BLACK = '#cf4a14', '#a9acaf', '#1a1b1d'
hoop, glass = [], []
add = hoop.append
BY, BW, BH, ZB = .22, .92, .58, .285  # board centre, width, height, front plane

ring = [(.2 * math.sin(a), 0, .2 * math.cos(a)) for a in np.arange(56) / 56 * 2 * PI]
add(tube(ring, .0088, 12, True).of('#cf1d16', .42, .1, .4))
for i in range(14):  # hooks for the net
    a = i / 14 * 2 * PI
    h = smooth_path([(.196, -.006, -.007), (.196, -.0165, -.0055), (.196, -.0195, 0), (.196, -.0165, .0055), (.196, -.006, .007)], 8)
    add(tube(h, .002, 6).ry(PI / 2 - a + PI / 2).of('#cf1d16', .42, .1))
# the breakaway neck: two rods that run into a folded plate, a spring housing under it
for k in (-1, 1):
    add(tube(smooth_path([(k * .112, -.004, .1645), (k * .085, -.012, .205), (k * .062, -.016, .238), (k * .056, -.016, .272)], 12), .0072, 10).of('#cf1d16', .42, .1, .4))
add(box(.15, .006, .062, .002).move(0, .0095, .246).of('#cf1d16', .42, .1, .4))
add(box(.15, .11, .008, .003).move(0, .004, ZB - .008).of('#cf1d16', .42, .1, .4))
add(box(.09, .034, .06, .006).move(0, -.012, .246).of('#b91812', .45, .1, .4))
for x in (-.058, .058):
    for y in (-.036, .044):
        add(screw(.0075, .006).rx(-PI / 2).move(x, y, ZB - .012).of('#c9cbcd', .28, 1))

glass.append(box(BW - .012, BH - .012, .01, .001, 1).move(0, BY, ZB + .003).of('#ffffff', .05, 0, 0, 'glass'))
def loop(w, h, y, t, z, col, **k):
    """A painted line round a rectangle, on the front of the glass."""
    out = []
    for s in (-1, 1):
        out += [box(w, t, .0008, 0).move(0, y + s * (h - t) / 2, z), box(t, h - 2 * t, .0008, 0).move(s * (w - t) / 2, y, z)]
    return [p.of(col, .5) for p in out]
add(loop(BW - .03, BH - .03, BY, .02, ZB - .0026, '#f5f4f0'))
add(loop(.32, .24, .14, .018, ZB - .0026, '#f5f4f0'))
# aluminium frame round the glass, a cross-brace behind
fr = bent([(-BW / 2, BY - BH / 2, ZB + .006), (BW / 2, BY - BH / 2, ZB + .006), (BW / 2, BY + BH / 2, ZB + .006), (-BW / 2, BY + BH / 2, ZB + .006)], .012, 4, True)
add(split(sweep(fr, rounded(.022, .03, .003, 2), True, up=(0, 0, 1)).of('#d3d5d6', .34, .9, .2), .16))
for x in (-.13, .13):
    add(box(.026, BH - .02, .026, .003).move(x, BY, ZB + .03).of('#d3d5d6', .34, .9, .2))
for y in (BY - .13, BY + .13):
    add(box(.34, .03, .026, .003).move(0, y, ZB + .052).of(BLACK, .5, .2, .7))
# foam along the bottom edge and up the corners
pad = bent([(-BW / 2 - .004, BY - BH / 2 + .15, ZB + .004), (-BW / 2 - .004, BY - BH / 2 - .008, ZB + .004), (BW / 2 + .004, BY - BH / 2 - .008, ZB + .004), (BW / 2 + .004, BY - BH / 2 + .15, ZB + .004)], .03, 6)
add(split(sweep(pad, rounded(.042, .046, .012, 4), up=(0, 0, 1)).of('#1d1e21', .75, 0, .9), .16))
# four-bar arm back to the post
PZ, FL = .66, -2.02
for x in (-.055, .055):
    for y0, y1 in ((BY + .13, .16), (BY - .13, -.1)):
        a, b = np.array((x, y0, ZB + .06)), np.array((x, y1, PZ))
        add(sweep([a, (a + b) / 2, b], rounded(.022, .034, .003, 2), up=(1, 0, 0)).of(BLACK, .5, .2, .7))
        for p in (a + [0, 0, .008], b):
            add(rod(.008, .15 if p is b else .034, .001, 14, axis='x').move(0 if p is b else x, p[1], p[2]).of('#a5a7aa', .3, 1))
# square post, its padding and a bolted base plate
add(split(box(.085, 2.235, .085, .006, 2).move(0, FL + .02 + 2.235 / 2, PZ), .2).of(BLACK, .5, .2, .7))
add(box(.09, .01, .09, .003).move(0, FL + 2.26, PZ).of('#0f1011', .6))
ph, pw = 1.22, .17
pad = slab(rounded(pw, pw, .035, 5), ph, .012, 3).move(0, FL + .1, PZ)
add(split(pad, .14).of('#a81c15', .55, 0, 1))
for y in (.3, .72, 1.14):  # straps that hold it on
    st = sweep(np.c_[rounded(pw + .004, pw + .004, .036, 5), np.zeros(24)][:, [0, 2, 1]] + [0, FL + .1 + y - .02, PZ], rounded(.026, .0025, .001, 1), True, up=(0, 1, 0))
    add(st.of('#161719', .8, 0, .6))
add(slab(rounded(.34, .34, .012, 3), .014, .002, 2).move(0, FL, PZ).of(BLACK, .5, .2, .7))
for i in range(4):
    a = i * PI / 2
    V = [(.042, .014), (.15, .014), (.15, .022), (.046, .1), (.042, .1)]
    n = len(V)
    g = obj([(x, y, q * .004) for q in (-1, 1) for x, y in V], [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], bevel(.001, 1), 30)
    add(g.face(at=tuple(g.P.mean((0, 1)))).ry(a).move(0, FL, PZ).of(BLACK, .5, .2, .7))
    b = a + PI / 4
    x, z = math.cos(b) * .19, math.sin(b) * .19
    add(rod(.014, .004, .001, 16).move(x, FL + .016, PZ + z).of('#a5a7aa', .35, 1))
    add(lathe([(.0105, 0), (.0105, .009), (.009, .0105), (0, .0105)], 6, angle=20).move(x, FL + .018, PZ + z).of('#a5a7aa', .3, 1))
    add(rod(.0055, .018, .001, 10).move(x, FL + .034, PZ + z).of('#a5a7aa', .35, 1))

NODES = {'hoop': hoop, 'glass': glass}
AT = {'hoop': (0, 2.02, 0), 'glass': (0, 2.02, 0)}
