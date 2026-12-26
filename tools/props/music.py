"""Floor speakers and the headphones that wait on one of them. Speaker space: floor at y = 0, front towards +z."""
import numpy as np
from kit import *
from textures import cell

W, D, Y0, Y1, F = .4, .34, .045, 1.08, .17   # width, depth, bottom, top and the front plane
WALNUT = '#9a7657'
box_ = []
add = box_.append

# cabinet: veneered shell with soft vertical edges, and a black front board set into it
shell = slab(rounded(W, D - .02, .022, 6), Y1 - Y0, .004, 3).move(0, Y0, -.01)
def veneer(P, N):  # grain runs up the sides and front to back over the top
    top = (np.abs(N[..., 1]).mean(1) > .7)[:, None]
    round_ = np.arctan2(P[..., 0], P[..., 2] + .01) * .21
    return np.stack([np.where(top, P[..., 2], P[..., 1]), np.where(top, P[..., 0] + .3, round_)], -1)
keep = shell.N[..., 2].mean(1) < .95  # open at the front, where the board goes
shell.P, shell.N, shell.U = shell.P[keep], shell.N[keep], shell.U[keep]
add(split(shell.uv(veneer), .16).of(WALNUT, .42, 0, .3, 'wood'))
def disc(r, y, n=40):
    return raw_rod(r, .2, n, 'z', (0, y, F))
DR = [(.34, .145), (.72, .1), (.94, .036)]
front = cut(*raw_box(W - .044, Y1 - Y0 - .044, .024, (0, (Y0 + Y1) / 2, F - .012)), [disc(.1445, .34, 56), disc(.0995, .72, 48), disc(.05, .94, 36), raw_rod(.034, .2, 28, 'z', (-.075, .118, F)), raw_rod(.034, .2, 28, 'z', (.075, .118, F))], bevel(.0022, 2, 40))
flat = np.cross(front.P[:, 1] - front.P[:, 0], front.P[:, 2] - front.P[:, 0])
flat /= np.linalg.norm(flat, axis=1)[:, None].clip(1e-12)
front.N[flat[:, 2] > .99] = (0, 0, 1)
add(split(front, .3).of('#2b2c30', .62, 0, .8).lit(.96))
for k in (-1, 1):  # walnut lip round the board
    lip = box(.0215, Y1 - Y0 - .002, .036, .0035).move(k * (W / 2 - .0115), (Y0 + Y1) / 2, F - .0145)
    add(split(lip.uv(lambda P, N: np.stack([P[..., 1], P[..., 0] + P[..., 2]], -1)), .1).of(WALNUT, .42, 0, .3, 'wood'))
    lip = box(W - .044, .0215, .036, .0035).move(0, (Y0 + Y1) / 2 + k * ((Y1 - Y0) / 2 - .0117), F - .0145)
    add(split(lip.uv(lambda P, N: np.stack([P[..., 0], P[..., 1] + P[..., 2]], -1)), .1).of(WALNUT, .42, 0, .3, 'wood'))
for x in (-.075, .075):  # flared ports
    add(lathe([(.045, F + .0004), (.0385, F + .0008), (.034, F - .004), (.031, F - .016), (.031, F - .1)], 26, angle=60).rx(PI / 2).face(0, 0, 1).of('#141517', .5, 0, .5))
    add(lathe([(.031, F - .1), (0, F - .1)], 16).rx(PI / 2).face(0, 0, 1).of('#030303', 1))
box_[-4:] = [p.move(x, .118, 0) for p, x in zip(box_[-4:], (-.075, -.075, .075, .075))]


def driver(y, r, screws, metal):
    """Fixed parts: cast ring with bolts, rubber roll, and the dark basket behind."""
    out = [lathe([(r + .012, F), (r + .012, F + .003), (r + .009, F + .0052), (r - .004, F + .0052), (r - .008, F + .002), (r - .009, F - .006)], 52, angle=30).rx(PI / 2).of('#6e7175', .36, .85, .1)]
    a = np.linspace(0, PI, 9)
    roll = [(r - .009 - (1 - math.cos(t)) * r * .068, F - .003 + math.sin(t) * r * .055) for t in a]
    out.append(lathe(roll, 48, angle=180).rx(PI / 2).of('#0e0f10', .62, 0, .5))
    for i in range(screws):
        t = (i + .5) / screws * 2 * PI
        out.append(screw(.0042, .0022).rx(PI / 2).move(math.sin(t) * (r + .0035), math.cos(t) * (r + .0035), F + .005).of('#77797c', .3, 1))
    return [p.face(0, 0, 1).move(0, y, 0) for p in out]


def moving(r, cap):
    """What jumps with the beat, about its own centre: a woven cone and its dust cap."""
    e = r * .858 - .009
    c = lathe([(e + .004, 0), (e, -.002), (e * .75, -.012 - r * .06), (e * .5, -.02 - r * .15), (cap, -.026 - r * .24)][::-1], 48, angle=60)
    q = [c.uv(lambda P, N: P[..., :1] * [1, 0] + P[..., 2:] * [0, 1]).rx(PI / 2).of('#4a4d53', .45, .25, 1, 'cushion')]
    t = np.linspace(0, PI / 2, 8)
    q.append(lathe([(cap * 1.04 * math.cos(s), -.026 - r * .24 + cap * .55 * math.sin(s)) for s in t], 30, angle=180).rx(PI / 2).of('#25262a', .28, 0, .1))
    q.append(lathe([(cap * 1.22, -.0245 - r * .23), (cap * 1.13, -.021 - r * .235), (cap * 1.02, -.0262 - r * .24)], 30, angle=180).rx(PI / 2).of('#b8bbbe', .25, 1))
    return [p.face(0, 0, 1) for p in q]


for (y, r), s in zip(DR[:2], (8, 6)):
    add(driver(y, r, s, True))
    add(lathe([(r, F - .11), (0, F - .11)], 24).rx(PI / 2).face(0, 0, 1).move(0, y, 0).of('#050506', 1))
    add(lathe([(r - .002, F - .004), (r - .002, F - .11)], 32).rx(PI / 2).move(0, y, 0).of('#0a0a0b', .9))
# tweeter: a shallow horn, a soft dome under three fine bars
y = .94
add(lathe([(.062, F), (.062, F + .0028), (.06, F + .004), (.05, F + .0036), (.034, F - .006), (.0205, F - .014), (.0195, F - .02)], 44, angle=40).rx(PI / 2).face(0, 0, 1).move(0, y, 0).of('#54575b', .4, .7, .1))
t = np.linspace(0, PI / 2, 8)
add(lathe([(.0195 * math.cos(s), F - .019 + .011 * math.sin(s)) for s in t], 28, angle=180).rx(PI / 2).move(0, y, 0).of('#3a3b3e', .5, 0, .5))
for i in range(4):
    t = (i + .5) / 4 * 2 * PI
    add(screw(.0036, .002).rx(PI / 2).move(math.sin(t) * .0555, y + math.cos(t) * .0555, F + .0036).of('#77797c', .3, 1))
# name plate, feet
add(slab(rounded(.045, .015, .002, 2), .0012, .0003, 1).rx(PI / 2).move(0, .845, F).uv(lambda P, N: cell('badge', np.stack([P[..., 0] / .045 + .5, (P[..., 1] - .845) / .015 + .5], -1).clip(0, 1))).of('#ffffff', .3, .85, 0, 'label'))
for x in (-1, 1):
    add(box(.05, .014, .4, .004).move(x * .165, .036, -.01).of('#1a1b1d', .5, .3, .6))
    for z in (-.18, .16):
        add(lathe([(0, 0), (.0025, .002), (.009, .018), (.009, .029), (.0135, .029), (.0135, .0385), (.0095, .0385), (.0095, .046), (.006, .05), (0, .05)], 18, angle=30).move(x * .165, 0, z).of('#c4c6c8', .22, 1))

# the button: a machined ring fixed to the top, and the cap that goes down
RING = [lathe([(.0225, 0), (.0225, .003), (.0212, .0042), (.0178, .0042), (.0168, .003), (.0168, -.004)], 36, angle=30).of('#9fa2a5', .3, 1), lathe([(.0168, -.001), (0, -.001)], 24).of('#0b0b0c', .8)]
CAP = [lathe([(.0158, -.008), (.0158, .0065), (.0148, .0078), (.011, .0078), (.0062, .0066), (0, .0062)], 36, angle=30).of('#c9cbcd', .28, 1, .1), box(.0016, .0006, .006, 0).move(0, .0079, -.0125).of('#c81f17', .5)]
LEDRIM = [lathe([(.0062, 0), (.0062, .0016), (.0054, .0022), (.0042, .0016), (.0042, -.001)], 20, angle=40).rx(PI / 2).of('#9fa2a5', .3, 1)]

# ---------------------------------------------------------------- over-ear headphones, in the head's own space
CX, CY, CZ = .113, .098, -.012
def cup(k):
    q = []
    oval = lambda g: circle(1, 44) * [.034 + g, .041 + g]
    def ring(rows, n=44, angle=180):  # rows: (grow, out)
        P = [[(out * k, CY + a[1], CZ + a[0]) for a in oval(g)] for g, out in rows]
        V, m = [v for r in P for v in r], n
        F = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(len(P) - 1) for j in range(m)]
        return V, F
    def surf(rows, close=False, angle=40, mid=.12):
        V, F = ring(rows)
        if close:
            F.append(tuple(range(len(V) - 44, len(V))))
        p = obj(V, F, (), angle)
        p = p.face(k * (1 if rows[-1][1] > .105 else -1), 0, 0) if close else p.face(at=(k * mid, CY, CZ))
        return p
    # leather cushion: a fat ring that gives a little where it meets the head
    t = np.linspace(-.15 * PI, 1.35 * PI, 13)
    pad_ = [(-.0055 + .0125 * math.cos(s), .1005 - .0125 * math.sin(s)) for s in t]
    q.append(surf(pad_, angle=180, mid=.1005).of('#8a5a34', .55, 0, .9))
    q.append(surf([(-.016, .104), (-.03, .104)], True).of('#1a1b1d', .9, 0, 1, 'cushion'))
    # shell: seam, body, a dished outer face
    q.append(surf([(.0035, .1125), (.0062, .114), (.0062, .1165)], angle=30).of('#b9bbbe', .25, 1))
    q.append(surf([(.0052, .1165), (.0052, .121), (.0035, .1275), (-.001, .1318), (-.007, .1335)], angle=60).of('#dcd6c8', .42, 0, .08))
    q.append(surf([(-.007, .1335), (-.0085, .1327), (-.016, .1322), (-.0335, .132)], True, angle=40).of('#d2ccbd', .5, 0, .2))
    q.append(rod(.0035, .012, .001, 14, axis='z').move(k * .12, CY - .036, CZ - .03).of('#b9bbbe', .25, 1))
    # yoke: a fork that holds the cup front and back, and a post into the band
    y_ = [(k * .1235, CY + .004, CZ - .0485), (k * .1265, CY + .03, CZ - .046), (k * .1255, CY + .056, CZ - .024), (k * .1235, CY + .062, CZ), (k * .1255, CY + .056, CZ + .024), (k * .1265, CY + .03, CZ + .046), (k * .1235, CY + .004, CZ + .0485)]
    q.append(sweep(smooth_path(y_, 26), rounded(.007, .0045, .0016, 2), up=(1, 0, 0)).of('#c6c8ca', .24, 1))
    for s in (-1, 1):
        q.append(rod(.0052, .011, .0012, 14, axis='z').move(k * .1225, CY + .003, CZ + s * .0455).of('#c6c8ca', .24, 1))
    q.append(tube(smooth_path([(k * .1235, CY + .06, CZ), (k * .1215, CY + .085, CZ), (k * .1155, CY + .11, CZ)], 8), .0034, 12).of('#c6c8ca', .2, 1))
    return q


CANS, BAND = cup(1) + cup(-1), []
a = np.linspace(-.93, .93, 33)
X = lambda r: np.c_[np.sin(a * 1.62) * (.114 + r), .19 + np.cos(a * 1.62) * (.0705 + r), np.full(33, CZ)]
w = .5 + .5 * np.cos(a / .93 * PI * .8) * .9
BAND.append(sweep(X(.0055), rounded(.026, .0052, .0022, 2), size=np.c_[.62 + .5 * w, np.ones(33)], up=(0, 0, 1)).of('#dcd6c8', .42, 0, .08))
m = slice(4, 29)
BAND.append(sweep(X(-.0028)[m], rounded(.03, .013, .0055, 4), size=np.c_[(.62 + .5 * w)[m], (.55 + .5 * w)[m]], up=(0, 0, 1)).of('#8a5a34', .55, 0, .9))

NODES = {'box': box_ , 'ring': RING, 'cap': CAP, 'ledrim': LEDRIM, 'woofer': moving(.145, .05), 'mid': moving(.1, .034), 'cans': CANS, 'band': [p.move(0, -.185, 0) for p in BAND]}
AT = {'ring': (.13, Y1, .11), 'cap': (.13, Y1, .11), 'ledrim': (.13, 1.045, F), 'woofer': (0, .34, F), 'mid': (0, .72, F), 'cans': (0, 5, 0), 'band': (0, 5.185, 0)}
