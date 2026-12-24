"""Paint the pattern sheets: colour taken from product photos, and normal maps for seams, stitches and folds.

python paint.py tee fairfax graph ...   ->  standin/wear/<id>.webp and <id>_n.webp
"""
import json
import os
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(__file__).resolve().parents[2] / 'standin' / 'wear'
REF = '/tmp/ref/'
TAG = '_full' if os.environ.get('FIT') == 'full' else ''  # see cloth.py


class Sheet:
    """Drawing surface addressed by (piece, pattern metres)."""

    def __init__(self, id, px=2048):
        id += TAG
        L = json.load(open(f'/tmp/g/{id}.layout.json'))
        self.id, self.px, self.size, self.names = id, px, L['size'], L['names']
        self.off = {n: np.array(o) for n, o in zip(L['names'], L['off'])}
        self.sides = {k: np.array(v) for k, v in L['sides'].items()}
        self.k = px / self.size
        self.h = np.zeros((px, px), np.float32)  # height, about millimetres
        self.rgb = None

    def p(self, piece, q):
        q = (np.atleast_2d(q) + self.off[piece]) * self.k
        return np.c_[q[:, 0], self.px - q[:, 1]]

    def loop(self, piece):
        return np.vstack([v[:-1] for k, v in self.sides.items() if k.startswith(piece + '.')])

    def mask(self, piece, grow=0):
        im = Image.new('L', (self.px, self.px))
        ImageDraw.Draw(im).polygon([tuple(q) for q in self.p(piece, self.loop(piece))], fill=255)
        if grow:
            im = im.filter(ImageFilter.MaxFilter(grow * 2 + 1))
        return np.asarray(im) > 0

    def grid(self, piece, pad=.01):
        """Pixel window of a piece and the pattern coordinates of its pixels."""
        lo, hi = self.loop(piece).min(0) - pad, self.loop(piece).max(0) + pad
        a, b = self.p(piece, lo)[0], self.p(piece, hi)[0]
        x = np.arange(max(0, int(a[0])), min(self.px, int(b[0]) + 1))
        y = np.arange(max(0, int(b[1])), min(self.px, int(a[1]) + 1))
        X, Y = np.meshgrid(x, y)
        return (slice(y[0], y[-1] + 1), slice(x[0], x[-1] + 1)), (X + .5) / self.k - self.off[piece][0], (self.px - Y - .5) / self.k - self.off[piece][1]

    def line(self, piece, pts, width=.8, height=-.5, dash=None, blur=.6, color=None, alpha=1.):
        """A groove or a row of stitches along pattern points. width and dash in millimetres."""
        s = 3
        P = self.p(piece, pts)
        lo = np.floor(P.min(0) - 12).astype(int)
        n = np.ceil(P.max(0) + 12).astype(int) - lo
        im = Image.new('L', tuple(n * s))
        d = ImageDraw.Draw(im)
        q = (P - lo) * s
        w = max(1, round(width / 1000 * self.k * s))
        if dash:
            L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
            on, off = (v / 1000 * self.k * s for v in dash)
            t = 0
            while t < L[-1]:
                u = np.linspace(t, min(t + on, L[-1]), 6)
                d.line([(np.interp(a, L, q[:, 0]), np.interp(a, L, q[:, 1])) for a in u], fill=255, width=w)
                t += on + off
        else:
            d.line([tuple(a) for a in q], fill=255, width=w, joint='curve')
        m = np.asarray(im.resize(tuple(n), Image.BOX), np.float32) / 255
        y0, x0 = max(0, lo[1]), max(0, lo[0])
        y1, x1 = min(self.px, lo[1] + n[1]), min(self.px, lo[0] + n[0])
        m = m[y0 - lo[1]:y1 - lo[1], x0 - lo[0]:x1 - lo[0]]
        self.h[y0:y1, x0:x1] += gaussian_filter(m, blur) * height
        if color is not None and self.rgb is not None:
            r = self.rgb[y0:y1, x0:x1]
            r += (np.array(color, np.float32) - r) * (m * alpha)[..., None]

    def inset(self, piece, side, d):
        """The seam line moved d metres into the piece."""
        p = self.sides[f'{piece}.{side}']
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        n = np.c_[-t[:, 1], t[:, 0]]
        c = self.loop(piece).mean(0) - p.mean(0)
        return p + (n if (n.mean(0) @ c) > 0 else -n) * d

    def seam(self, piece, side, fold=.006, depth=1.):
        """A sewn seam: the join sinks, the allowance underneath lifts a band beside it."""
        self.line(piece, self.inset(piece, side, 0), 1.6, -1.1 * depth, blur=1)
        self.line(piece, self.inset(piece, side, fold * .55), fold * 1000 * .9, .45 * depth, blur=2)

    def normals(self, strength=1., quality=88):
        g = self.h * strength
        dx, dy = np.gradient(g, axis=1), np.gradient(g, axis=0)
        s = self.k / 1000  # height is in mm, slope needs px per mm
        n = np.stack([-dx * s, dy * s, np.ones_like(g)], 2)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        Image.fromarray(((n * .5 + .5) * 255).round().astype(np.uint8)).save(OUT / f'{self.id}_n.webp', quality=quality, method=4)

    def color(self, quality=84):
        """Bleed colours past the piece edges so seams do not pick up the background, then save."""
        m = np.zeros((self.px, self.px), bool)
        for n in {k.split('.')[0] for k in self.sides}:
            m |= self.mask(n)
        for n in self.names:
            if f'{n}' in getattr(self, 'extra', {}):
                m |= self.extra[n]
        a, w = self.rgb * m[..., None], m.astype(np.float32)
        out = self.rgb.copy()
        fill, have = a, w
        res = np.where(m[..., None], self.rgb, 0)
        done = m.copy()
        for s in (1.5, 4, 12, 40):
            b = gaussian_filter(w, s)
            f = np.stack([gaussian_filter(a[..., c], s) for c in range(3)], 2) / np.maximum(b, 1e-5)[..., None]
            new = ~done & (b > .02)
            res[new] = f[new]
            done |= new
        res[~done] = (a.sum((0, 1)) / w.sum())
        Image.fromarray(res.clip(0, 255).astype(np.uint8)).save(OUT / f'{self.id}.webp', quality=quality, method=4)


def ref(name):
    return np.asarray(Image.open(REF + name).convert('RGB'), np.float32)


def sample(img, x, y):
    return np.stack([map_coordinates(img[..., c], [y, x], order=1, mode='nearest') for c in range(3)], -1)


# ---------------------------------------------------------------- Uniqlo U crew neck


def tee():
    S = Sheet('tee')
    for b in ('front', 'back'):
        for s in 'LR':
            S.seam(b, 'side' + s)
            S.seam(b, 'arm' + s, .007)
            S.seam(b, 'sh' + s)
            for d in (.0065, .0085):
                S.line(b, S.inset(b, 'sh' + s, d), .7, -.35, (2.2, .6))
        hems(S, b, 'hem', .022)
        S.seam(b, 'neck', .005)
        for d in (.003, .0065):
            S.line(b, S.inset(b, 'neck', d), .8, -.5, (2.4, .7))
        # rib collar
        w, X, Y = S.grid('rib' + b)
        m = S.mask('rib' + b, 3)[w]
        S.h[w] += m * np.sin(X / .0026 * 2 * np.pi) * .16
    for s in 'LR':
        for e in ('capF', 'capB', 'seamF', 'seamB'):
            S.seam('sleeve' + s, e)
        hems(S, 'sleeve' + s, 'open', .022)
    S.normals()


def hems(S, piece, side, d):
    """Twin-needle hem: two stitch rows with the doubled cloth standing a little proud below them."""
    S.line(piece, S.inset(piece, side, d * .5), d * 1000 * .95, .3, blur=2)
    for k in (d - .005, d):
        S.line(piece, S.inset(piece, side, k), 1., -.55, (2.4, .8))


# ---------------------------------------------------------------- jeans


def warp(S, piece, img, rows, sgn, inset=4, white=233):
    """Fill a leg panel from a photo. rows: pattern depth, photo y at the inner edge, inner x, photo y at the outer edge, outer x."""
    r = np.array(rows, float)
    w, X, Y = S.grid(piece, .004)
    d = -Y
    o, i = S.sides[piece + '.out'], np.vstack([S.sides[piece + '.in'][::-1], S.sides[piece + '.rise'][::-1]])
    q = o[np.argsort(-o[:, 1])]
    xo = np.interp(d, -q[:, 1], q[:, 0])
    q = i[np.argsort(-i[:, 1])]
    xi = np.interp(d, -q[:, 1], q[:, 0])
    u = np.clip((X - xi) / (xo - xi), 0, 1)
    f = lambda k: np.interp(d, r[:, 0], r[:, k])
    a, b = f(2), f(4)
    t = np.sign(b - a) * inset
    x, y = (a + t) + (b - a - 2 * t) * u, f(1) + (f(3) - f(1)) * u
    c = sample(img, x, y)
    # photo background showing past the edge of the leg: fill it from the cloth beside it
    bad = gaussian_filter((c.min(2) > white).astype(np.float32), 3) > .3
    ok = ~bad & S.mask(piece)[w]
    for s_ in (3, 10, 30):
        k = gaussian_filter(ok.astype(np.float32), s_)
        f = np.stack([gaussian_filter(c[..., n] * ok, s_) for n in range(3)], 2) / np.maximum(k, 1e-5)[..., None]
        go = bad & (k > .02)
        c[go] = f[go]
        bad &= ~go
    S.rgb[w] = np.where(S.mask(piece, 4)[w][..., None], c, S.rgb[w])
    return w, X, Y, u


def photo_relief(S, w, amount=.02, fine=1.2, broad=7):
    """Weave, puckers and stitches in the photo read as small height changes."""
    l = S.rgb[w].mean(2)
    S.h[w] += (gaussian_filter(l, fine) - gaussian_filter(l, broad)).clip(-30, 30) * amount


def fairfax():
    S = Sheet('fairfax')
    img = ref('u09.png')
    k = 1.62
    S.rgb = np.zeros((S.px, S.px, 3), np.float32)
    H = 1.07 if TAG else 1.03
    R = [(0, 216, 655, 216, 380), (.04, 272, 655, 272, 373), (.13, 400, 658, 400, 352), (.2, 520, 659, 520, 337), (.30, 690, 659, 690, 325), (.42, 850, 650, 850, 317), (.62, 1200, 630, 1200, 301), (.85, 1500, 612, 1500, 288), (H, 1760, 598, 1756, 282)]
    Lf = [(0, 216, 657, 216, 953), (.04, 272, 657, 272, 961), (.13, 400, 660, 400, 984), (.2, 520, 661, 520, 999), (.30, 690, 665, 690, 1006), (.42, 850, 682, 850, 1013), (.62, 1200, 700, 1200, 1028), (.85, 1500, 716, 1500, 1040), (H, 1760, 733, 1756, 1046)]
    sc = lambda rows: [(r[0], *(v * k for v in r[1:])) for r in rows]
    for s, rows in (('R', R), ('L', Lf)):
        w, *_ = warp(S, 'front' + s, img, sc(rows), 1)
        # back: the same wash, with the seat taken from further down the thigh, then a yoke and pockets
        b = [(-.03, *rows[4][1:]), (.17, *rows[5][1:]), (.52, *rows[6][1:]), (.82, *rows[7][1:]), (H, *rows[8][1:])]
        wb, X, Y, u = warp(S, 'back' + s, img, sc(b), 1, 10)
        seat = np.exp(-(((X - .12) / .09) ** 2 + ((Y + .2) / .13) ** 2))[..., None]
        S.rgb[wb] = S.rgb[wb] * (1 + .06 * seat) - 6 * np.clip(1 + Y / .3, 0, 1)[..., None]
        # waistband from the front, away from the fly and loops
        band = (Y > -.036 + .03 * (1 - u)) & S.mask('back' + s, 4)[wb]
        x0 = (400, 545) if s == 'R' else (790, 940)
        S.rgb[wb] = np.where(band[..., None], sample(img, (x0[0] + (x0[1] - x0[0]) * (np.abs((u * 1.6) % 2 - 1))) * k, (270 - (Y + .036 - .03 * (1 - u)) / .0385 * 54) * k), S.rgb[wb])
        back_details(S, 'back' + s, thread=(176, 140, 98), pale=(166, 190, 208), dark=(82, 112, 146))
        for v in (w, wb):
            photo_relief(S, v)
        for p in ('front', 'back'):
            S.line(p + s, S.inset(p + s, 'rise', 0) if p == 'back' else S.inset(p + s, 'in', 0), 2, -1.2, blur=1.2)
            hem(S, p + s, (188, 150, 108), (150, 178, 202))
    S.color()
    S.normals()


def back_details(S, p, thread, pale, dark, pocket=True):
    st = dict(width=.8, dash=(3, 1), color=thread, height=-.5, alpha=.85)
    # yoke
    yo = np.array([(0, -.078), (.21, -.05)])
    S.line(p, yo, 3, 1.1, blur=2)
    S.line(p, yo - [0, .0022], 1.6, -1.4, color=dark, alpha=.55)
    S.line(p, yo + [0, .003], 1.6, 0, color=pale, alpha=.35, blur=1)
    for d in (.0045, .0105):
        S.line(p, yo + [0, d], **st)
    # seat seam
    r = S.sides[p + '.rise']
    r = r[np.argsort(-r[:, 1])]
    for d in (.003, .009):
        S.line(p, r + [d, 0], **st)
    S.line(p, r + [.0125, 0], 1.6, -1., color=dark, alpha=.4)
    # waistband join
    wb = np.array([(0, -.012), (.21, -.038)])
    S.line(p, wb - [0, .001], 1.5, -1.2, color=dark, alpha=.55)
    S.line(p, wb + [0, .0035], **st)
    # belt loops
    for x, y in ((.006, .004), (.135, -.014)):
        q = np.array([(x, y + .012), (x, y - .034)])
        S.line(p, q, 11, 1.6, blur=1, color=tuple(np.array(pale) * .6 + np.array(dark) * .4), alpha=.7)
        for e in (-.0035, .0035):
            S.line(p, q + [e, 0], .8, -.4, (3, 1), color=thread, alpha=.8)
    if not pocket:
        return
    a = np.array([(.045, -.098), (.180, -.080), (.181, -.205), (.121, -.232), (.052, -.219), (.045, -.098)])
    im = Image.new('L', (S.px, S.px))
    ImageDraw.Draw(im).polygon([tuple(q) for q in S.p(p, a)], fill=255)
    m = np.asarray(im, np.float32) / 255
    S.h += gaussian_filter(m, 1.3) * 1.3
    e = gaussian_filter(m, 5)
    rim = (m * (1 - e) * 2).clip(0, 1)
    S.rgb += (np.array(pale, np.float32) - S.rgb) * (rim * .45)[..., None]
    S.line(p, a, 1.6, -.8, color=dark, alpha=.6)
    c = a[:-1].mean(0)
    for d in (.0035, .0095):
        q = np.array([v + (c - v) / np.linalg.norm(c - v) * d * 1.3 for v in a[:-1]])
        S.line(p, q[[0, 4, 3, 2, 1]], **st)
    for d in (.012, .016):
        S.line(p, a[:2] - [0, d], **st)


def hem(S, p, thread, pale):
    S.line(p, S.inset(p, 'hem', .006), 11, .7, blur=1.5)
    S.line(p, S.inset(p, 'hem', .012), .9, -.7, (3, 1), color=thread, alpha=.7)


def graph():
    S = Sheet('graph')
    S.rgb = np.zeros((S.px, S.px, 3), np.float32)
    F, B = ref('u10.png'), ref('u11.png')
    kf, kb = F.shape[1] / 1200, B.shape[1] / 1000
    H = .985 if TAG else .965
    sc = lambda rows, k: [(r[0], *(v * k for v in r[1:])) for r in rows]
    f = {'R': [(0, 239, 574, 212, 372), (.04, 262, 568, 238, 368), (.13, 385, 556, 330, 353), (.2, 440, 540, 420, 338), (.285, 486, 526, 520, 322), (.4, 640, 572, 650, 300), (.6, 830, 556, 830, 276), (.8, 1000, 541, 1010, 258), (H, 1204, 528, 1204, 247)],
         'L': [(0, 239, 578, 200, 754), (.04, 262, 572, 230, 762), (.13, 385, 560, 330, 788), (.2, 440, 545, 430, 812), (.285, 486, 531, 530, 836), (.4, 640, 577, 650, 862), (.6, 830, 612, 830, 899), (.8, 1000, 637, 1010, 928), (H, 1204, 667, 1204, 949)]}
    b = {'L': [(-.022, 137, 511, 141, 303), (0, 160, 509, 150, 300), (.04, 212, 500, 190, 291), (.13, 330, 479, 330, 254), (.2, 395, 447, 430, 228), (.285, 445, 424, 520, 210), (.4, 640, 484, 640, 191), (.6, 850, 481, 850, 164), (.8, 1050, 456, 1050, 139), (H, 1285, 433, 1285, 117)],
         'R': [(-.022, 137, 517, 131, 712), (0, 160, 514, 145, 722), (.04, 212, 506, 190, 734), (.13, 330, 487, 330, 772), (.2, 395, 453, 430, 799), (.285, 445, 430, 520, 818), (.4, 640, 494, 640, 843), (.6, 850, 548, 850, 875), (.8, 1050, 584, 1050, 902), (H, 1250, 607, 1250, 926)]}
    for s in 'LR':
        w, *_ = warp(S, 'front' + s, F, sc(f[s], kf), 1, white=130)
        photo_relief(S, w, .03)
        w, X, Y, u = warp(S, 'back' + s, B, sc(b[s], kb), 1, white=145)
        if s == 'R':
            # the paper tag hides this pocket: borrow the other one, mirrored
            keep = S.rgb[w].copy()
            warp(S, 'backR', B, sc(b['L'], kb), 1, white=145)
            t = np.clip((-Y - .042) / .004, 0, 1) * np.clip((u - .16) / .05, 0, 1) * np.clip((.27 + Y) / .03, 0, 1)
            S.rgb[w] = keep * (1 - t[..., None]) + S.rgb[w] * t[..., None]
        photo_relief(S, w, .03)
    for s in 'LR':
        for p in ('front', 'back'):
            S.line(p + s, S.inset(p + s, 'in', 0), 2, -1.2, blur=1.2)
            S.line(p + s, S.inset(p + s, 'out', 0), 2, -1.2, blur=1.2)
    # cuffs: the grey inside of the denim, with the selvedge line beside the outseam
    rng = np.random.default_rng(3)
    S.extra = {}
    for n in ('turnupL', 'turnupR'):
        o = S.off[n]
        x0, y1 = S.p(n, (0, 0))[0]
        x1, y0 = S.p(n, (.45, .075))[0]
        x0, x1, y0, y1 = int(x0) - 3, int(x1) + 3, int(y0) - 3, int(y1) + 3
        h, wd = y1 - y0, x1 - x0
        gx, gy = np.meshgrid(np.arange(wd) / S.k * 1000, np.arange(h) / S.k * 1000)
        tw = np.sin((gx * 1.0 + gy * .8) * 2 * np.pi / 1.7)
        base = np.array([133, 134, 141], np.float32) + (tw * 13 + gaussian_filter(rng.normal(size=(h, wd)), (.5, 1.6)) * 38)[..., None]
        nep = gaussian_filter((rng.random((h, wd)) > .9985).astype(np.float32), (.7, 1.3)) * 5
        base = base * (1 - np.clip(nep, 0, .8)[..., None]) + np.array([38, 44, 66]) * np.clip(nep, 0, .8)[..., None]
        # u = 0 is the outseam: white selvedge tape edged with the orange line
        mm = gx - 3 / S.k * 1000
        L = .43 * 1000
        for c, a, z in (((28, 34, 54), 3.5, 11), ((214, 98, 40), 3, 4.6), ((214, 98, 40), 10.2, 11.6), ((206, 205, 200), 0, 3)):
            base[(mm > a) & (mm < z)] = c
        S.rgb[y0:y1, x0:x1] = base
        S.h[y0:y1, x0:x1] += tw * .05 + nep * .1
        m = np.zeros((S.px, S.px), bool)
        m[y0:y1, x0:x1] = True
        S.extra[n] = m
    S.color()
    S.normals()


# ---------------------------------------------------------------- Supreme x True Religion hoodie


def hoodie():
    S = Sheet('hoodie')
    s = .00133  # metres per photo pixel
    at = lambda *q: (np.array(q, float) - [413, 228]) * [s, -s]
    base = np.array([25, 25, 27], np.float32)
    rng = np.random.default_rng(5)
    S.rgb = base + (gaussian_filter(rng.normal(size=(S.px, S.px)), 1) * 9 + gaussian_filter(rng.normal(size=(S.px, S.px)), 60) * 160)[..., None].astype(np.float32)
    # the print, lifted from the product photo and cleaned up to its own inks
    im = Image.open(REF + 'u05.png').convert('RGB').crop((280, 285, 552, 540))
    k = 6
    big = np.asarray(im.resize((im.width * k, im.height * k), Image.LANCZOS), np.float32)
    big = gaussian_filter(big, (1.6, 1.6, 0))
    inks = np.array([(22, 22, 24), (214, 52, 44), (240, 236, 230), (52, 68, 96), (244, 170, 158)], np.float32)
    d = ((big[:, :, None] - inks) ** 2).sum(3)
    w = np.exp(-(d - d.min(2, keepdims=True)) / 900)
    ink = (w[..., None] * inks).sum(2) / w.sum(2, keepdims=True)
    on = 1 - w[..., 0] / w.sum(2)
    win, X, Y = S.grid('front')
    px, py = (X / s + 413 - 280) * k, (-Y / s + 228 - 285) * k
    ok = (px > 2) & (py > 2) & (px < big.shape[1] - 3) & (py < big.shape[0] - 3)
    c = sample(ink, px.clip(0, big.shape[1] - 1), py.clip(0, big.shape[0] - 1))
    a = map_coordinates(on, [py.clip(0, big.shape[0] - 1), px.clip(0, big.shape[1] - 1)], order=1) * ok
    a = np.clip((a - .45) / .4, 0, 1) * np.clip(abs(X) / .0009 - 5.5, 0, 1)  # the zip splits the print
    S.rgb[win] += (c - S.rgb[win]) * (a * .94)[..., None]
    S.h[win] += a * .12
    # zip: tape, teeth, twin stitches
    for p, y0, y1 in (('front', -.094, -.632), ('ribfront', 0, -.062)):
        l = np.array([(0, y0), (0, y1)])
        S.line(p, l, 9, .5, color=(16, 16, 18), blur=1)
        S.line(p, l, 4.4, 1.2, color=(58, 58, 60), blur=.8)
        S.line(p, l, 4.0, .8, (1.5, 1.3), color=(168, 166, 160), blur=.5)
        for e in (-.012, .012):
            S.line(p, l + [e, 0], 1.5, .5, (4.2, 2.2), color=(232, 228, 216), alpha=.9)
        for e in (-.006, .006):
            S.line(p, l + [e, 0], 1.6, -1.4, blur=1)
    thread = dict(width=1.9, height=.7, dash=(6.5, 2.4), color=(236, 232, 220), blur=.6)
    for b in ('front', 'back'):
        for z in 'LR':
            S.seam(b, 'side' + z)
            S.seam(b, 'arm' + z, .012, 1.3)
            for d in (.004, .0115):
                S.line(b, S.inset(b, 'arm' + z, d), **thread)
            S.line(b, S.inset(b, 'neck' + z, .009), **thread)
            S.seam(b, 'sh' + z)
            S.seam(b, 'hem' + z, .008)
            S.line(b, S.inset(b, 'hem' + z, .007), **thread)
        ribs(S, 'rib' + b)
    for z in 'LR':
        for e in ('capF', 'capB', 'seamF', 'seamB'):
            S.seam('sleeve' + z, e)
        S.line('sleeve' + z, S.inset('sleeve' + z, 'open', .007), **thread)
        ribs(S, 'cuff' + z)
        for e in ('back', 'nF', 'nB'):
            S.seam('hood' + z, e, .009, 1.2)
        for d in (.022, .025):
            S.line('hood' + z, S.inset('hood' + z, 'face', d), 1.1, -.7, (2.4, .8))
        S.line('hood' + z, S.inset('hood' + z, 'face', .011), 18, .7, blur=2)
    # kangaroo pocket
    top = 548
    L = [(330, top), (322, 590), (305, 625), (277, 652), (286, 690), (293, 722)]
    for m in (1, -1):
        q = np.array([at(x, y) for x, y in L]) * [m, 1]
        c = curve_(q[:4])
        edge = np.vstack([c, q[4:]])
        S.line('front', c, 3, -2.2, blur=1.6, color=(10, 10, 11), alpha=.7)
        S.line('front', np.vstack([[q[0]], [[-.006 * m, q[0][1]]]]), 2.2, -1.6, blur=1.2)
        for d in (.004, .0105):
            S.line('front', c + [d * m, -d * .3], **thread)
            S.line('front', np.array([q[0] + [d * m, -d], (-.012 * m, q[0][1] - d)]), **thread)
            S.line('front', q[3:] + [d * m, 0], **thread)
        for j in (0, 3):  # copper rivets
            v = q[j] + [.007 * m, -.007]
            S.line('front', np.array([v, v + [1e-4, 0]]), 8.5, 1.6, color=(150, 92, 66), blur=.8)
            S.line('front', np.array([v, v + [1e-4, 0]]), 3.6, -1., color=(222, 170, 140), blur=.6)
    m = Image.new('L', (S.px, S.px))
    half = np.vstack([curve_(np.array([at(x, y) for x, y in L])[:4]), [at(*v) for v in L[4:]]])
    ImageDraw.Draw(m).polygon([tuple(v) for v in S.p('front', np.vstack([half, half[::-1] * [-1, 1]]))], fill=255)
    S.h += gaussian_filter(np.asarray(m, np.float32) / 255, 1.8) * 2.2
    S.rgb = S.rgb.clip(0, 255)
    S.color(88)
    S.normals()


def curve_(p):
    from cloth import curve
    return curve(*p, n=12)


def ribs(S, piece):
    w, X, Y = S.grid(piece)
    m = S.mask(piece, 3)[w]
    S.h[w] += m * np.sin(X / .0042 * 2 * np.pi) * .45
    S.rgb[w] *= (1 + m * np.sin(X / .0042 * 2 * np.pi) * .18)[..., None]


if __name__ == '__main__':
    for a in sys.argv[1:]:
        globals()[a]()
        print(a, 'painted', flush=True)
