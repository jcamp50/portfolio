"""Paint the pattern sheets: colour taken from product photos, and normal maps for seams, stitches and folds.

python paint.py tee fairfax graph ...   ->  public/wear/<id>.webp and <id>_n.webp
"""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates

OUT = Path(__file__).resolve().parents[2] / 'public' / 'wear'
REF = '/tmp/ref/'


def small(a, to=None):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return im.resize((to, to), Image.LANCZOS) if to else im


class Sheet:
    """Drawing surface addressed by (piece, pattern metres)."""

    def __init__(self, id, px=2048):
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
            if np.ptp(q, axis=0).max() < s:  # too short for a line: a round dot
                d.ellipse([*(q[0] - w / 2), *(q[0] + w / 2)], fill=255)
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

    def fill(self, name, w, h, color):
        """Colour a turned edge, which has no outline of its own: w metres long, h wide."""
        a, b = self.p(name, (0, h))[0] - 3, self.p(name, (w, 0))[0] + 3
        y0, y1, x0, x1 = max(0, int(a[1])), int(b[1]), max(0, int(a[0])), int(b[0])
        self.rgb[y0:y1, x0:x1] = color
        self.extra = getattr(self, 'extra', {})
        m = np.zeros((self.px, self.px), bool)
        m[y0:y1, x0:x1] = True
        self.extra[name] = m

    def paste(self, piece, img, alpha, x0, y0, s, lift=.1):
        """Lay a picture on a piece: top left corner at (x0, y0), s metres per picture pixel."""
        w, X, Y = self.grid(piece)
        X = -X if piece == 'back' else X  # the back is drawn as seen from inside
        px, py = (X - x0) / s, (y0 - Y) / s
        ok = (px > 0) & (py > 0) & (px < img.shape[1] - 1) & (py < img.shape[0] - 1)
        k = max(0, 1 / (self.k * s) - 1) * .45  # the picture is finer than the sheet: soften first
        A = gaussian_filter(alpha.astype(np.float32), k)
        a = map_coordinates(A, [py, px], order=1, mode='constant') * ok
        c = sample(np.stack([gaussian_filter(img[..., n] * alpha, k) for n in range(3)], 2) / np.maximum(A, 1e-3)[..., None], px.clip(0, img.shape[1] - 1), py.clip(0, img.shape[0] - 1))
        self.rgb[w] += (c - self.rgb[w]) * a[..., None]
        self.h[w] += a * lift

    def seam(self, piece, side, fold=.006, depth=1.):
        """A sewn seam: the join sinks, the allowance underneath lifts a band beside it."""
        self.line(piece, self.inset(piece, side, 0), 1.6, -1.1 * depth, blur=1)
        self.line(piece, self.inset(piece, side, fold * .55), fold * 1000 * .9, .45 * depth, blur=2)

    def normals(self, strength=1., quality=88, to=None):
        g = self.h * strength
        dx, dy = np.gradient(g, axis=1), np.gradient(g, axis=0)
        s = self.k / 1000  # height is in mm, slope needs px per mm
        n = np.stack([-dx * s, dy * s, np.ones_like(g)], 2)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        small(((n * .5 + .5) * 255).round(), to).save(OUT / f'{self.id}_n.webp', quality=quality, method=4)

    def color(self, quality=84, to=None):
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
        small(res, to).save(OUT / f'{self.id}.webp', quality=quality, method=4)


def ref(name, wide=None):
    im = Image.open(REF + name).convert('RGB')
    return np.asarray(im.resize((wide, round(im.height * wide / im.width)), Image.LANCZOS) if wide else im, np.float32)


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
    H = 1.07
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
    H = .985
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


# ---------------------------------------------------------------- jerseys and running kit


def stitch_shirt(S, sleeves=True, hem_=.02, thread=None):
    kw = dict(color=thread, alpha=.8) if thread is not None else {}
    for b in ('front', 'back'):
        for z in 'LR':
            S.seam(b, 'side' + z, .005, .8)
            S.seam(b, 'sh' + z, .005, .8)
            if sleeves:
                S.seam(b, 'arm' + z, .006)
        for k in (hem_ - .004, hem_):
            S.line(b, S.inset(b, 'hem', k), .8, -.4, (2.2, .8), **kw)
    if sleeves:
        for z in 'LR':
            for e in ('capF', 'capB', 'seamF', 'seamB'):
                S.seam('sleeve' + z, e, .005, .8)


def cloth_noise(S, base, fine=5, broad=0, seed=3):
    rng = np.random.default_rng(seed)
    a = gaussian_filter(rng.normal(size=(S.px, S.px)), 1) * fine * 3.5
    if broad:
        a = a + np.asarray(Image.fromarray(gaussian_filter(rng.normal(size=(S.px // 8, S.px // 8)), 6).astype(np.float32)).resize((S.px, S.px), Image.BICUBIC)) * 21 * broad
    S.rgb = np.asarray(base, np.float32) + a[..., None].astype(np.float32)


def wrinkles(S, amt, length=70, count=900, seed=13, lean=0., spread=1.2, soft=1.):
    """Creases left by wearing and folding: single tapering ridges with a hollow beside them. length in mm; lean and spread say which way they run (0 is crosswise). Raises the sheet by amt mm and returns the relief."""
    rng = np.random.default_rng(seed)
    n, mm = S.px // 2, S.px / 2 / S.size / 1000
    r = np.zeros((n, n), np.float32)
    for _ in range(int(count * S.size ** 2 / 1.6)):
        L, w = rng.uniform(.35, 1.3) * length * mm, rng.uniform(1.6, 4.2) * mm * soft
        a, x, y, bow = lean + rng.normal(0, spread), rng.uniform(0, n), rng.uniform(0, n), rng.normal(0, .12)
        R = int(L / 2 + w * 4) + 1
        x0, x1, y0, y1 = max(0, int(x) - R), min(n, int(x) + R), max(0, int(y) - R), min(n, int(y) + R)
        X, Y = np.meshgrid(np.arange(x0, x1) - x, np.arange(y0, y1) - y)
        u = (X * np.cos(a) + Y * np.sin(a)) / (L / 2)
        v = (-X * np.sin(a) + Y * np.cos(a)) / w - bow * L / w * u ** 2
        t = np.clip(1 - u * u, 0, 1) ** 1.5
        r[y0:y1, x0:x1] += t * rng.uniform(.3, 1) * (np.exp(-v * v) - .7 * np.exp(-((v - 1.7) / 1.5) ** 2))
    r = np.asarray(Image.fromarray(np.clip(r, -1.3, 1.3)).resize((S.px, S.px), Image.BICUBIC))
    S.h += r * amt
    return r


def pucker(S, p, side, amt=.5, reach=.013, step=.0065, seed=5):
    """Sewing thread draws the cloth up into little ripples that run away from a seam."""
    rng = np.random.default_rng(seed)
    a, b = S.inset(p, side, .001), S.inset(p, side, .02)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]
    at = lambda t, q: np.array([np.interp(t, L, q[:, c]) for c in (0, 1)])
    t = step
    while t < L[-1] - step:
        u, v, k = at(t, a), at(t, b), rng.uniform(.4, 1.15) * reach / .019
        S.line(p, np.array([u, u + (v - u) * k * .55]), 2.2, amt * rng.uniform(.5, 1.1), blur=1.6)
        S.line(p, np.array([u, u + (v - u) * k]), 1.8, amt * .5, blur=1.8)
        t += step * rng.uniform(.6, 1.5)


def worn(S, pale, dark, up=.3, down=.4):
    """Raised edges lose their dye, grooves keep dirt and shadow."""
    d = gaussian_filter(S.h, .8) - gaussian_filter(S.h, 7)
    for c, k in ((pale, np.clip(d, 0, 1.2) * up), (dark, np.clip(-d, 0, 1.2) * down)):
        S.rgb += (np.asarray(c, np.float32) - S.rgb) * np.clip(k, 0, .85)[..., None]


def tick(S, piece, x, y, w, color=236., lift=.3):
    """A small embroidered check, w metres long."""
    from cloth import curve
    k = 8
    im = Image.new('L', (100 * k, 44 * k))
    up = curve((3, 25), (6, 38), (18, 42), (40, 34), (98, 4), n=20)
    dn = curve((98, 4), (45, 25), (22, 30), (13, 27), (16, 13), n=20)
    ImageDraw.Draw(im).polygon([tuple(v) for v in np.vstack([up, dn, [(9, 17)]]) * k], fill=255)
    m = np.asarray(im, np.float32) / 255
    S.paste(piece, np.full((*m.shape, 3), color, np.float32), m, x, y, w / m.shape[1], lift)


def sponsor(S):
    """Heat-pressed T and squares: white film with a dark rim. Traced from a close-up, .285 mm a unit."""
    from cloth import curve
    k, x0, y0 = 4, 180, 390
    im = Image.new('L', (1180 * k, 470 * k))
    d = ImageDraw.Draw(im)
    half = np.vstack([[(0, 418), (171, 418), (171, 574), (140, 584)], curve((140, 584), (128, 508), (88, 455), (38, 441), n=14), curve((38, 441), (38, 740), n=2), curve((38, 740), (44, 778), (68, 792), (110, 796), n=14), [(110, 832), (0, 832)]])
    T = np.vstack([half, half[::-1] * [-1, 1]]) + [391, 0]
    boxes = [T] + [np.array([(x, 608), (x + 87, 608), (x + 87, 696), (x, 696)]) for x in (226, 479, 699, 919)]
    for q in boxes:
        d.polygon([tuple(v) for v in (q - [x0, y0]) * k], fill=255)
    m = np.asarray(im.resize((1180 * 2, 470 * 2), Image.BOX), np.float32) / 255
    r = np.clip(gaussian_filter(np.asarray(im.filter(ImageFilter.MaxFilter(16 * 2 * 2 + 1)).filter(ImageFilter.MaxFilter(16 * 2 * 2 + 1)).resize((1180 * 2, 470 * 2), Image.BOX), np.float32) / 255, 1), 0, 1)
    c = np.array([44, 42, 42], np.float32) * (1 - m[..., None]) + np.array([244, 244, 243], np.float32) * m[..., None]
    S.paste('front', c, r, ((x0 * 1.14 + 560) / 2 - 620) * .0005, -((y0 * 1.14 + 400) / 2 - 50) * .0005, .000285 / 2, .3)


def bayern():
    S = Sheet('bayern')
    white = np.array([238, 238, 240], np.float32)
    cloth_noise(S, (192, 12, 30), 1.2)
    wrinkles(S, .55, 90, 420, 21, 1.2, .7, 1.5)
    for z in 'LR':  # three stripes over each shoulder, white cuffs
        for b in ('front', 'back'):
            for d in ((.007, .025, .043) if b == 'front' else (.008,)):
                S.line(b, S.inset(b, 'sh' + z, d), 9.5, .08, color=white)
        S.line('sleeve' + z, S.inset('sleeve' + z, 'open', .0125), 25.5, .15, color=white)
        S.line('sleeve' + z, S.inset('sleeve' + z, 'open', .0258), 1, -.7)
        S.fill('foldsleeve' + z, .4, .035, white)
        S.line('front', S.inset('front', 'sh' + z, .053), 1.2, -.7)
    for x0, x1, y in ((-.176, -.165, -.115), (-.058, -.056, -.03), (.056, .064, -.03), (.170, .168, -.115)):
        S.line('front', np.array([(x0, y), (x1, -.72)]), 12.5, .08, color=white)
    for b in ('front', 'back'):
        w, X, Y = S.grid('rib' + b, .002)
        m = S.mask('rib' + b, 3)[w]
        S.rgb[w] = np.where(m[..., None], white, S.rgb[w])
        S.h[w] += m * np.sin(X / .0022 * 2 * np.pi) * .1
        S.seam(b, 'neck', .005)
    S.fill('foldneck', .55, .03, white)
    # badge, maker's mark and sponsor from the front photo, .5 mm a pixel, neck point at (620, 50)
    f = ref('2/e06.png', 1920)
    red = np.array([205, 14, 34], np.float32)
    at = lambda x, y: ((x - 620) * .0005, -(y - 50) * .0005)

    def cut(x0, y0, x1, y1, gain=95., hold=None):
        c = f[y0:y1, x0:x1]
        a = np.clip((np.linalg.norm(c - red, axis=2) - 70) / gain, 0, 1)
        return c, a if hold is None else np.maximum(a, hold(*np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))))
    sponsor(S)
    c, a = cut(328, 298, 450, 378)
    S.paste('front', c, a, *at(328, 298), .0005)
    c, a = cut(762, 243, 918, 398, 60., lambda x, y: (np.hypot(x - 844, y - 338) < 60) * 1.)
    S.paste('front', c, a, *at(762, 243), .0005, .5)
    # name and number from the back photo, .41 mm a pixel
    f = ref('2/e07.png', 2000)
    at = lambda x, y: ((x - 1003) * .00041, -(y - 78) * .00041)
    c = f[130:1005, 560:1440]
    a = np.clip((c[..., 1:].min(2) - 75) / 110, 0, 1)
    yy, xx = np.mgrid[130:1005, 560:1440]
    a = np.maximum(a, np.hypot(xx - 986, yy - 934) < 27)
    S.paste('back', c, a, *at(560, 130), .00041, .15)
    c = f[1005:1175, 660:1390]
    S.paste('back', c, np.clip((c[..., 1:].min(2) - 75) / 110, 0, 1), -365 * .00036, at(0, 1010)[1], .00036, .15)
    c = f[1780:1818, 400:515]
    S.paste('back', c, np.clip((c[..., 1:].min(2) - 90) / 90, 0, 1), *at(400, 1780), .00041)
    stitch_shirt(S)
    for b in ('front', 'back'):
        for z in 'LR':
            for e in ('side', 'arm'):
                S.line(b, S.inset(b, e + z, 0), 2.2, 0, color=(92, 4, 14), alpha=.6, blur=1)
                pucker(S, b, e + z, .3, .009)
            for k in (.006, .0095):
                S.line(b, S.inset(b, 'arm' + z, k), .8, -.4, (2.2, .8), color=(150, 8, 22), alpha=.7)
        pucker(S, b, 'hem', .25, .012)
    S.color(88)
    S.normals(to=1024)


def block(text, h=400, w=210, t=62, c=48, gap=34):
    """Block capitals with cut corners, as a 0..1 mask."""
    im = Image.new('L', (len(text) * (w + gap) - gap, h))
    d = ImageDraw.Draw(im)
    for i, ch in enumerate(text):
        x = i * (w + gap)

        def oct_(x0, y0, x1, y1, k, fill, sq=''):
            p = []
            for n, (cx, cy, dx, dy) in zip('abcd', ((x0, y0, 1, 1), (x1, y0, -1, 1), (x1, y1, -1, -1), (x0, y1, 1, -1))):
                q = [(cx, cy + dy * k), (cx + dx * k, cy)] if n not in sq else [(cx, cy)] * 2
                p += q if n in 'ac' else q[::-1]
            d.polygon(p, fill=fill)
        r = x + w
        if ch in 'O0':
            oct_(x, 0, r, h, c, 255)
            oct_(x + t, t, r - t, h - t, 14, 0)
        elif ch == 'B':
            oct_(x, 0, r, h, c, 255, 'ad')
            oct_(x + t, t, r - t, h * .5 - t * .42, 12, 0, 'ad')
            oct_(x + t, h * .5 + t * .42, r - t, h - t, 12, 0, 'ad')
            d.polygon([(r + 1, h * .5 - 26), (r - 24, h * .5), (r + 1, h * .5 + 26)], fill=0)
        elif ch == 'S':
            oct_(x, 0, r, h, c, 255)
            oct_(x + t, t, r - t, h - t, 14, 0)
            d.polygon([(x + 12, h * .5 - t * .9), (x + t + 6, h * .5 - t * .62), (r - 12, h * .5 + t * .9 - t * .3), (r - 12, h * .5 + t * .9), (r - t - 6, h * .5 + t * .62), (x + 12, h * .5 - t * .5)], fill=255)
            d.rectangle([r - t, h * .33, r + 1, h * .5 - t * .1], fill=0)
            d.rectangle([x - 1, h * .5 + t * .1, x + t, h * .67], fill=0)
            d.polygon([(x, h * .36), (x + t, h * .36), (r, h * .56), (r, h * .64), (r - t, h * .64), (x, h * .44)], fill=255)
        elif ch == 'T':
            d.rectangle([x, 0, r, t], fill=255)
            d.rectangle([x + (w - t) // 2, 0, x + (w + t) // 2, h], fill=255)
        elif ch == 'N':
            d.rectangle([x, 0, x + t * .8, h], fill=255)
            d.rectangle([r - t * .8, 0, r, h], fill=255)
            d.polygon([(x, 0), (x + t * .85, 0), (r, h), (r - t * .85, h)], fill=255)
        elif ch == 'A':
            d.polygon([(x, h), (x + w * .5 - t * .62, 0), (x + w * .5 + t * .62, 0), (r, h), (r - t, h), (x + w * .5, h * .16), (x + t, h)], fill=255)
            d.rectangle([x + w * .24, h * .62, x + w * .76, h * .62 + t * .8], fill=255)
        elif ch == 'U':
            oct_(x, 0, r, h, c, 255, 'ab')
            oct_(x + t, -9, r - t, h - t, 14, 0, 'ab')
        elif ch == 'M':
            d.rectangle([x, 0, x + t * .8, h], fill=255)
            d.rectangle([r - t * .8, 0, r, h], fill=255)
            d.polygon([(x, 0), (x + t * .9, 0), (x + w * .5, h * .5), (r - t * .9, 0), (r, 0), (r, h * .06), (x + w * .5 + t * .3, h * .82), (x + w * .5 - t * .3, h * .82), (x, h * .06)], fill=255)
    return np.asarray(im, np.float32) / 255


def lettering(S, piece, text, width, top, bottom, color, arch=0., arch2=None, turn=None, lift=.35, rim=None, **k):
    """Put a word on a piece between two heights, both bowed; turn: radius for letters that fan out instead."""
    m = block(text, **k)
    w, X, Y = S.grid(piece)
    X = -X if piece == 'back' else X
    if turn:
        r = np.hypot(X, Y - (top - turn))
        u, v = np.arctan2(X, Y - (top - turn)) * turn / width + .5, (turn - r) / (top - bottom)
    else:
        a, b = top - arch * X ** 2, bottom - (arch if arch2 is None else arch2) * X ** 2
        u, v = X / width + .5, (a - Y) / (a - b)
    px, py = u * m.shape[1], v * m.shape[0]
    q = gaussian_filter(m, max(.6, m.shape[0] / ((top - bottom) * S.k) * .4))
    A = map_coordinates(q, [py, px], order=1, mode='constant')
    S.rgb[w] += (np.asarray(color, np.float32) - S.rgb[w]) * A[..., None]
    S.h[w] += A * lift
    if rim is not None:  # sewn on: a dense zigzag of thread all round the edge
        In = gaussian_filter(A, .0022 * S.k)
        e = A * np.clip((.93 - In) * 5, 0, 1)
        zig = np.sin((X + Y) / .0011 * 2 * np.pi) * .5 + .5
        S.rgb[w] += (np.asarray(rim, np.float32) - S.rgb[w]) * (e * (.35 + .5 * zig))[..., None]
        S.h[w] += e * (.35 + .25 * zig)


def tank():
    S = Sheet('tank')
    green, white = np.array([12, 118, 68], np.float32), (232, 234, 240)
    cloth_noise(S, green, 1.2)
    wrinkles(S, .5, 90, 380, 22, 1.2, .7, 1.5)
    rim = (176, 186, 190)
    for b in ('front', 'back'):
        for e in ('neck', 'armL', 'armR'):
            S.line(b, S.inset(b, e, .003), 7, .3, color=white)
            S.line(b, S.inset(b, e, .0125), 5, .3, color=white)
            S.line(b, S.inset(b, e, .0155), 1., -.8)
        stitch = S.inset(b, 'hem', .02)
        S.line(b, stitch, .8, -.4, (2.2, .8))
        for z in 'LR':
            S.seam(b, 'side' + z, .005, .8)
            S.seam(b, 'sh' + z, .005, .8)
            S.line(b, S.inset(b, 'side' + z, 0), 2.2, 0, color=(4, 52, 30), alpha=.7, blur=1)
            pucker(S, b, 'side' + z, .3, .01)
    for n, l in (('foldneck', .6), ('foldarmL', .7), ('foldarmR', .7)):
        S.fill(n, l, .035, white)
    lettering(S, 'front', 'BOSTON', .315, -.198, -.300, white, .28, .85, t=58, w=190, gap=30, rim=rim)
    lettering(S, 'front', '0', .104, -.345, -.500, white, h=560, w=380, t=112, c=74, rim=rim)
    lettering(S, 'back', 'TATUM', .225, -.105, -.165, white, turn=.17, h=300, w=205, t=56, c=40, gap=34, rim=rim)
    lettering(S, 'back', '0', .142, -.205, -.405, white, h=560, w=380, t=112, c=74, rim=rim)
    # small marks: tick, league badge on the back of the neck, tag at the hem
    tick(S, 'front', -.128, -.130, .05)
    im = Image.new('RGB', (120, 260), (240, 240, 242))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 8, 60, 252], fill=(28, 66, 140))
    d.rectangle([60, 8, 112, 252], fill=(200, 26, 44))
    d.polygon([(52, 30), (72, 26), (76, 48), (70, 70), (92, 110), (80, 128), (66, 112), (74, 160), (96, 240), (74, 244), (56, 180), (40, 232), (22, 222), (44, 150), (40, 90), (50, 62)], fill=(240, 240, 242))
    S.paste('back', np.asarray(im, np.float32), np.ones((260, 120), np.float32), -.0085, -.058, .017 / 120, .4)
    im = Image.new('RGB', (340, 120), (18, 19, 20))
    d = ImageDraw.Draw(im)
    d.rectangle([8, 10, 60, 110], fill=(236, 236, 238))
    d.rectangle([12, 14, 34, 106], fill=(28, 66, 140))
    d.rectangle([34, 14, 56, 106], fill=(200, 26, 44))
    d.ellipse([28, 30, 42, 90], fill=(236, 236, 238))
    for y in (22, 38, 54, 70):
        d.line([84, y, 230, y], fill=(150, 150, 152), width=4)
    d.rectangle([84, 88, 326, 108], fill=(222, 222, 224))
    d.line([262, 52, 276, 62, 322, 34], fill=(236, 236, 238), width=8)
    S.paste('front', np.asarray(im, np.float32), np.ones((120, 340), np.float32), .115, -.685, .085 / 340, .8)
    S.color(88)
    S.normals(to=1024)


def run():
    S = Sheet('run')
    grey, deep = np.array([158, 159, 163], np.float32), (96, 97, 102)
    cloth_noise(S, grey, .8, .5, 31)
    wrinkles(S, .4, 90, 350, 23, 1.2, .7, 1.5)
    stitch_shirt(S, hem_=.013)
    flat = dict(width=.8, height=-.45, dash=(1.6, .7), color=deep, alpha=.7)
    for b in ('front', 'back'):
        S.seam(b, 'neck', .004)
        # flat-locked panel lines from the armhole down the side: two rows of thread with a raised ladder between
        for m in (1, -1):
            q = curve_(np.array([(.198 * m, -.13), (.214 * m, -.26), (.236 * m, -.45), (.232 * m, -.69)]))
            S.line(b, q, 5, .5, blur=1.2, color=(176, 177, 181), alpha=.5)
            for d in (-.0024, .0024):
                S.line(b, q + [d, 0], **flat)
        for z in 'LR':
            for e in ('side', 'arm', 'sh'):
                S.line(b, S.inset(b, e + z, 0), 2, 0, color=deep, alpha=.6, blur=1)
            for d in (.005, .009):
                S.line(b, S.inset(b, 'arm' + z, d), **flat)
            pucker(S, b, 'arm' + z, .25, .009)
        for d in (.010, .013):
            S.line(b, S.inset(b, 'hem', d), **flat)
        for d in (.004, .007):
            S.line(b, S.inset(b, 'neck', d), **flat)
    for z in 'LR':
        for d in (.010, .013):
            S.line('sleeve' + z, S.inset('sleeve' + z, 'open', d), **flat)
    tick(S, 'front', .066, -.128, .042, 30.)
    S.color(88)
    S.normals(to=1024)


def shorts():
    S = Sheet('shorts', 1024)
    wrinkles(S, .7, 60, 700, 24, 0, .6, 1.2)
    for p in ('frontL', 'frontR', 'backL', 'backR'):
        S.seam(p, 'out', .005)
        S.seam(p, 'in', .005, .8)
        S.seam(p, 'rise', .005)
        for k in (.012, .015):
            S.line(p, S.inset(p, 'hem', k), .9, -.5, (2.4, .8))
        gathers(S, p, .035)
        for e in ('out', 'in', 'hem'):
            pucker(S, p, e, .45, .012)
    for z in 'LR':  # zipped hand pockets, a zip at the back right
        q = S.inset('front' + z, 'out', .012)
        q = q[(q[:, 1] < -.05) & (q[:, 1] > -.2)]
        S.line('front' + z, q, 4, 1., blur=.8)
        S.line('front' + z, q, 1.4, -1.6)
    S.line('backR', np.array([(.07, -.09), (.17, -.085)]), 4, 1., blur=.8)
    S.line('backR', np.array([(.07, -.09), (.17, -.085)]), 1.4, -1.6)
    for x in (.012, .02):  # drawcord ends
        S.line('frontL', np.array([(x, -.035), (x + .003, -.115)]), 4.5, 2.2, blur=1)
    S.normals()


def gathers(S, p, depth):
    """An elastic waistband."""
    w, X, Y = S.grid(p)
    m = S.mask(p, 3)[w]
    top = np.interp(X, *S.sides[p + '.top'][np.argsort(S.sides[p + '.top'][:, 0])].T)
    d = top - Y
    a = m * np.clip((depth + .012 - d) / .012, 0, 1)
    rng = np.random.default_rng(4)
    ph = np.interp(X, np.linspace(-.05, .35, 60), np.cumsum(rng.uniform(.6, 1.5, 60)))
    S.h[w] += a * np.sin(ph * 2 * np.pi * .9) * 1.1
    for k in (.002, depth):
        t = S.sides[p + '.top'] - [0, k]
        S.line(p, t, 1.2, -1.)


def marl(S, seed=11):
    """Grey sweatshirt yarn: pale and dark fibres spun together, which knit up as short soft streaks across the leg."""
    rng = np.random.default_rng(seed)
    n = S.px
    layer = lambda y, x: (lambda a: a / a.std())(gaussian_filter(rng.normal(size=(n, n)).astype(np.float32), (y, x)))
    streak = layer(.6, 3.2) + .4 * layer(.8, 8) + .6 * layer(1.1, 1.8)
    return streak / streak.std() * .8 + np.asarray(Image.fromarray(gaussian_filter(rng.normal(size=(n // 8, n // 8)), (2, 4)).astype(np.float32)).resize((n, n), Image.BICUBIC)) * .8


def sweats():
    """Thick brushed fleece: no topstitching down the leg, no creases, only soft rolls."""
    S = Sheet('sweats')
    a = marl(S)
    S.rgb = np.array([186, 188, 194], np.float32) + (a * 7)[..., None] * np.array([1, 1, 1.02], np.float32)
    seam, line = (148, 150, 157), (160, 162, 169)
    rng = np.random.default_rng(6)
    S.h += np.asarray(Image.fromarray(gaussian_filter(rng.normal(size=(S.px // 8, S.px // 8)), 5).astype(np.float32)).resize((S.px, S.px), Image.BICUBIC)) * 7
    st = dict(width=1., height=-.35, dash=(2.8, .9), color=line, alpha=.7)
    for p in ('frontL', 'frontR', 'backL', 'backR'):
        for e in ('out', 'in', 'rise'):  # plain seams, pressed open inside the thick cloth
            S.line(p, S.inset(p, e, 0), 2.4, -.9, blur=1.6, color=seam, alpha=.55)
            S.line(p, S.inset(p, e, .007), 11, .8, blur=5)
        S.line(p, S.inset(p, 'hem', .013), 24, .8, blur=4)
        S.line(p, S.inset(p, 'hem', .0265), 5, -.7, blur=2)
        for k in (.025, .028):
            S.line(p, S.inset(p, 'hem', k), **st)
        gathers(S, p, .042)
    for z in 'LR':
        q = curve_(np.array([(.150, -.046), (.172, -.12), (.232, -.222)]))  # slanted hand pockets
        S.line('front' + z, q - [.006, 0], 12, 1.3, blur=4)
        S.line('front' + z, q + [.002, 0], 2.6, -1.8, blur=1.4, color=(120, 122, 130), alpha=.7)
        S.line('front' + z, q - [.009, 0], **st)
        a = np.array([(.056, -.096), (.186, -.092), (.190, -.236), (.176, -.252), (.070, -.254), (.056, -.240), (.056, -.096)])
        im = Image.new('L', (S.px, S.px))
        ImageDraw.Draw(im).polygon([tuple(v) for v in S.p('back' + z, a)], fill=255)
        S.h += gaussian_filter(np.asarray(im, np.float32) / 255, 2.4) * 2.2
        c = a[:-1].mean(0)
        S.line('back' + z, a, 2, 0, blur=1.4, color=seam, alpha=.6)
        S.line('back' + z, c + (a[1:] - c) * .93, **st)
        S.line('back' + z, np.array([(.058, -.114), (.186, -.110)]), **st)
    S.color(90)
    S.normals()


def front_details(S, p, st, thread, pale, dark):
    """Slanted pocket, waistband and belt loops."""
    q = curve_(np.array([(.105, -.036), (.120, -.075), (.155, -.098), (.215, -.104)]))
    S.line(p, q, 4, -1.4, color=dark, alpha=.7, blur=1)
    S.line(p, q - [0, .003], 5, .8, color=pale, alpha=.4, blur=1.3)
    for d in (.004, .0105):
        S.line(p, q - [d * .4, d], **st)
    S.line(p, np.array([(0, -.038), (.21, -.038)]), 1.8, -1.2, color=dark, alpha=.6)
    for d in (.006, .034):
        S.line(p, np.array([(0, -d), (.21, -d)]), **st)
    for x in (.055, .15):
        l = np.array([(x, .002), (x, -.045)])
        S.line(p, l, 11, 1.6, blur=1, color=pale, alpha=.3)
        for e in (-.0035, .0035):
            S.line(p, l + [e, 0], .8, -.4, (3, 1), color=thread, alpha=.8)


def cargo_pockets(S, st, pale, dark, y0, y1):
    """Stitching of the side pockets and flaps, with a pleat between two heights."""
    for z in 'LR':
        for n in ('cargo', 'flap'):
            box = S.sides[n + z + '.box']
            (a, b), (c, e) = box.min(0), box.max(0)
            m = S.mask(n + z, 2)
            S.rgb[m] += (np.array(pale, np.float32) - S.rgb[m]) * .1
            rim = np.array([(a, b), (c, b), (c, e), (a, e), (a, b)])
            ctr = rim[:-1].mean(0)
            S.line(n + z, ctr + (rim - ctr) * .965, 6, 0, color=pale, alpha=.45, blur=2)
            for f in (.007, .013):
                q = np.array([(a + f, b + f), (c - f, b + f), (c - f, e - f), (a + f, e - f), (a + f, b + f)])
                S.line(n + z, q, **st)
        for x in (-.03, .02):  # the pleat down the middle of the pocket
            S.line('cargo' + z, np.array([(x, y0), (x, y1)]), 2.4, -1.8, color=dark, alpha=.6, blur=1)
            S.line('cargo' + z, np.array([(x + .004, y0), (x + .004, y1)]), **st)


def cargo():
    S = Sheet('cargo')
    base, pale, dark, thread = np.array([63, 52, 43], np.float32), (118, 102, 87), (30, 23, 18), (120, 98, 76)
    cloth_noise(S, base, 2.2, 2.6)
    r = np.clip(wrinkles(S, .85, 75, 950, 26, 0, .8), 0, 1)
    S.rgb += (np.array(pale, np.float32) - S.rgb) * (r * .2)[..., None]
    rng = np.random.default_rng(6)
    st = dict(width=.9, dash=(3, 1), color=thread, height=-.5, alpha=.85)
    for p in ('frontL', 'frontR', 'backL', 'backR'):
        w, X, Y = S.grid(p)
        x0, y0, sx, sy = (.13, -.46, .075, .24) if p[0] == 'f' else (.12, -.2, .09, .14)
        fade = np.exp(-(((X - x0) / sx) ** 2 + ((Y - y0) / sy) ** 2))
        knee = np.exp(-(((X - .14) / .08) ** 2 + ((Y + .60) / .09) ** 2)) if p[0] == 'f' else 0
        whisk = gaussian_filter(rng.normal(size=X.shape), (5, 40)) * 14 * np.exp(-((Y + .22) / .1) ** 2)
        S.rgb[w] += ((np.array(pale, np.float32) - S.rgb[w]) * np.clip(fade * .46 + knee * .3 + whisk * .12, 0, .8)[..., None])
        for e in ('out', 'in', 'rise'):
            S.line(p, S.inset(p, e, 0), 2.4, -1.4, color=dark, alpha=.5, blur=1.2)
            S.line(p, S.inset(p, e, .0035), 4, .5, color=pale, alpha=.32, blur=1.6)
            for d in ((.0025, .0095) if e != 'in' else (.003,)):
                S.line(p, S.inset(p, e, d), **st)
            pucker(S, p, e, .6, .015)
        pucker(S, p, 'hem', .5, .013)
        S.line(p, S.inset(p, 'hem', .006), 12, .7, blur=1.5, color=pale, alpha=.25)
        S.line(p, S.inset(p, 'hem', .002), 3, 0, color=pale, alpha=.55)
        S.line(p, S.inset(p, 'hem', .013), **st)
        if p[0] == 'f':
            for d in (0, .007):  # the seam of the doubled knee
                S.line(p, np.array([(-.02, -.79 - d), (.4, -.80 - d)]), **st)
            S.line(p, np.array([(-.02, -.795), (.4, -.805)]), 3, 1., color=pale, alpha=.25)
            front_details(S, p, st, thread, pale, dark)
        else:
            back_details(S, p, thread, pale, dark)
    q = curve_(np.array([(.034, -.05), (.035, -.13), (.026, -.175), (.0, -.205)]))  # fly
    for d in (0, .006):
        S.line('frontL', q - [d, 0], **st)
    lab = np.array([(.056, -.118), (.084, -.115)])
    S.line('backL', lab, 20, .8, color=(150, 26, 24), blur=.8)
    S.line('backL', lab + [[.007, 0], [-.007, 0]], 9, .2, color=(26, 22, 22), blur=.6)
    cargo_pockets(S, st, pale, dark, -.592, -.44)
    worn(S, pale, dark, .34, .42)
    S.rgb = S.rgb.clip(0, 255)
    S.color(86)
    S.normals()


def desert(S, seed=8):
    """Six-colour desert camouflage, cut from one length of cloth: waves of two browns on tan, with clusters of black and white chips."""
    rng = np.random.default_rng(seed)
    n, mm = 1024, 1024 / S.size / 1000
    soft = lambda a, b: (lambda q: q / q.std())(gaussian_filter(rng.normal(size=(n, n)), (a * mm, b * mm), mode='wrap'))
    f = soft(36, 60) + soft(15, 24) * .5
    g = soft(28, 48) + soft(14, 20) * .5
    up = lambda q: np.asarray(Image.fromarray(q.astype(np.float32)).resize((S.px, S.px), Image.BICUBIC))
    f, g = up(f), up(g)
    step = lambda v: np.clip(v * 28 + .5, 0, 1)[..., None]
    S.rgb = np.full((S.px, S.px, 3), (180, 165, 148), np.float32)
    for c, m in (((193, 180, 163), step(-f - .9)), ((160, 125, 107), step(f - .22)), ((120, 90, 75), step(np.minimum(f + .05, g - .3)))):
        S.rgb += (np.array(c, np.float32) - S.rgb) * m
    k = 2
    im = Image.fromarray(np.zeros((S.px * k, S.px * k), np.uint8))
    d = ImageDraw.Draw(im)
    u = S.k * k / 1000  # pixels a millimetre
    cells = int(S.size / .078)
    for i in range(cells):
        for j in range(cells):
            cx, cy = (np.array([i, j]) + rng.uniform(.15, .85, 2)) * S.px * k / cells
            for _ in range(rng.integers(4, 13)):
                a, r = rng.uniform(0, 2 * np.pi), rng.uniform(3, 34) * u
                x, y, t, w = cx + np.cos(a) * r * 1.15, cy + np.sin(a) * r * .8, rng.uniform(0, 2 * np.pi), rng.uniform(3.2, 5.2) * u
                q = [(x + np.cos(t + b) * w, y + np.sin(t + b) * w * .8) for b in np.linspace(-1.1, 1.3, 9)]
                for v in q:  # a dark bean curling round a pale chip
                    e = w * .46
                    d.ellipse([v[0] - e, v[1] - e, v[0] + e, v[1] + e], fill=1)
                if rng.random() < .62:
                    v, e = (x - np.cos(t) * w * .2, y - np.sin(t) * w * .2), w * .62
                    d.ellipse([v[0] - e, v[1] - e * .8, v[0] + e, v[1] + e * .8], fill=2)
    m = np.asarray(im)
    for v, c in ((1, (62, 48, 42)), (2, (226, 214, 196))):
        S.rgb += (np.array(c, np.float32) - S.rgb) * np.asarray(Image.fromarray(((m == v) * 255).astype(np.uint8)).resize((S.px, S.px), Image.BOX), np.float32)[..., None] / 255


def torn(S, p, x, y, w, h, rng, hole=None):
    """A worn-through spot, darned: loose threads across it, a ladder of stitches holding the edges."""
    pale, n = (232, 222, 206), max(2, round(h / .0032))
    if hole:
        e = np.array([(x + w * t, y - h * .5 + rng.normal(0, h * .06)) for t in np.linspace(.08, .92, 8)])
        S.line(p, e, h * 780, -1.2, color=hole, blur=1)
    for i in range(n):
        v = y - h * (i + .5) / n
        a, b = x + rng.normal(0, .004), x + w + rng.normal(0, .004)
        if not hole or i in (0, n - 1) or rng.random() < .5:
            q = np.array([(a + (b - a) * t, v + rng.normal(0, .0006)) for t in np.linspace(0, 1, 9)])
            S.line(p, q, rng.uniform(.9, 1.7), .8, color=pale, alpha=rng.uniform(.6, .95))
    for t in np.arange(x + .002, x + w, .0036):  # stitches up and down
        for v, l in ((y + .001, 1), (y - h - .001, -1)):
            if rng.random() < .85:
                S.line(p, np.array([(t, v - .003 * l), (t + rng.normal(0, .0004), v + l * rng.uniform(.003, .011))]), .75, .35, color=pale, alpha=.62)


def camo():
    S = Sheet('camo')
    pale, dark, thread = (222, 209, 190), (84, 66, 55), (142, 122, 104)
    desert(S)
    r = np.clip(wrinkles(S, .8, 70, 850, 27, 0, .8), 0, 1)
    S.rgb += (np.array(pale, np.float32) - S.rgb) * (r * .16)[..., None]
    rng = np.random.default_rng(9)
    st = dict(width=.9, dash=(3, 1), color=thread, height=-.5, alpha=.85)
    for p in ('frontL', 'frontR', 'backL', 'backR'):
        for e in ('out', 'in', 'rise'):
            S.line(p, S.inset(p, e, 0), 2.4, -1.4, color=dark, alpha=.6, blur=1.2)
            for d in ((.0025, .0095) if e != 'in' else (.003,)):
                S.line(p, S.inset(p, e, d), **st)
            pucker(S, p, e, .6, .015)
        if p[0] == 'f':
            front_details(S, p, st, thread, pale, dark)
        else:
            back_details(S, p, thread, pale, dark, False)
        # cut hem: the weave has come undone
        S.line(p, S.inset(p, 'hem', .002), 5, -.4, color=pale, alpha=.75, blur=1)
        e = S.inset(p, 'hem', 0)
        i = S.inset(p, 'hem', .016)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]
        for t in np.arange(0, L[-1], .0021):
            a, b = (np.array([np.interp(t, L, q[:, c]) for c in (0, 1)]) for q in (e, i))
            S.line(p, np.array([a, a + (b - a) * rng.uniform(.25, .75)]), .8, .3, color=pale, alpha=.7)
    for p, x, y, w, h, hole in (
            ('frontL', .10, -.205, .05, .005, 0), ('frontL', .07, -.262, .075, .010, 0), ('frontL', .10, -.288, .06, .006, 0), ('frontL', .055, -.345, .105, .026, (168, 164, 155)), ('frontL', .075, -.392, .07, .012, 0),
            ('frontL', .06, -.425, .085, .020, 0), ('frontL', .10, -.462, .055, .008, 0), ('frontR', .12, -.215, .055, .005, 0), ('frontR', .06, -.255, .07, .008, 0), ('frontR', .09, -.330, .09, .012, 0),
            ('frontR', .04, -.362, .10, .022, 0), ('frontR', .055, -.398, .12, .034, (150, 118, 98)), ('frontR', .045, -.444, .10, .024, 0), ('frontR', .08, -.480, .08, .010, 0), ('backL', .10, -.40, .06, .006, 0), ('backR', .13, -.35, .05, .006, 0),
            ('flapL', -.045, -.285, .045, .010, 0), ('flapR', .0, -.280, .04, .008, 0)):
        torn(S, p, x, y, w, h, rng, hole)
    q = curve_(np.array([(.034, -.05), (.035, -.13), (.026, -.175), (.0, -.205)]))  # fly
    for d in (0, .006):
        S.line('frontL', q - [d, 0], **st)
    cargo_pockets(S, st, pale, dark, -.482, -.317)
    worn(S, pale, dark, .2, .4)
    for z in 'LR':
        S.fill('fray' + z, .022, .02, pale)
    S.rgb = S.rgb.clip(0, 255)
    S.color(88)
    S.normals()


def track():
    S = Sheet('track')
    white, black = np.array([222, 223, 227], np.float32), np.array([25, 25, 28], np.float32)
    cloth_noise(S, black, .8, .4, 33)
    wrinkles(S, 1.7, 110, 620, 28, 0, .5, 1.5)
    wrinkles(S, .7, 45, 1500, 29, 0, .7, .8)
    st = dict(width=.9, dash=(2.6, .9), color=(58, 58, 63), height=-.5, alpha=.8)
    for p in ('frontL', 'frontR', 'backL', 'backR'):
        w = .030 if p[0] == 'f' else .024  # the wide stripe wraps round the outseam
        S.line(p, S.inset(p, 'out', w / 2 - .004), w * 1000 + 8, 0, color=white, blur=.6)
        S.line(p, S.inset(p, 'out', w), 1.8, -1.3, blur=1, color=(10, 10, 12), alpha=.9)
        S.line(p, S.inset(p, 'out', w - .003), .8, -.4, (2.6, .9), color=(170, 171, 176), alpha=.8)
        S.line(p, S.inset(p, 'out', 0), 1.6, -.8, blur=1, color=(140, 141, 147), alpha=.7)
        for e in ('in', 'rise', 'hem'):
            S.seam(p, e, .006)
        for e in ('in', 'rise', 'out', 'hem'):
            pucker(S, p, e, .8, .018)
        for d in (.018, .022):
            S.line(p, S.inset(p, 'hem', d), **st)
        gathers(S, p, .038)
    for z in 'LR':  # zipped pockets just in front of the stripe
        q = S.inset('front' + z, 'out', .036)
        q = q[(q[:, 1] < -.06) & (q[:, 1] > -.22)]
        S.line('front' + z, q, 5, .8, blur=1)
        S.line('front' + z, q, 1.6, -1.6, color=(8, 8, 9))
    tick(S, 'frontL', .135, -.215, .046, 232.)
    S.rgb = S.rgb.clip(0, 255)
    S.color(88)
    S.normals()


def puffer():
    from puffer import ARMS, CUFFH, CW, LINES
    S = Sheet('puffer')
    base, tape, metal = np.array([27, 27, 30], np.float32), (17, 17, 19), (66, 67, 71)
    cloth_noise(S, base, .8, .5, 41)
    wrinkles(S, .55, 60, 900, 42, 0, .8, 1.4)
    for n in S.names:
        if n + '.box' in S.sides or n.startswith('fold'):
            continue
        for e in {k.split('.')[1] for k in S.sides if k.startswith(n + '.')}:
            S.seam(n, e, .006)
    rng = np.random.default_rng(6)
    for n, lines in [(p, LINES) for p in ('frontL', 'frontR', 'back')] + [('sleeve' + z, ARMS) for z in 'LR']:
        w, X, Y = S.grid(n)
        for y in lines:  # the stitching gathers the cloth above and below it
            for side in (1, -1):
                r = np.interp(X, np.linspace(-.4, .4, 1600), gaussian_filter(rng.normal(size=1600), 3) * 5)
                d = (Y - y) * side
                S.h[w] += r * np.where(d > 0, np.exp(-(abs(d) / .014) ** 1.4), 0) * .55
            S.h[w] -= np.exp(-((Y - y) / .0016) ** 2) * .9
            S.rgb[w] *= (1 - .35 * np.exp(-((Y - y) / .0018) ** 2))[..., None]

    def zipper(p, l, w=1.):
        S.line(p, l, 15 * w, -.35, color=tape, blur=1)
        for g in (-1, 1):
            t = np.gradient(np.asarray(l, float), axis=0)
            t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
            S.line(p, l + np.c_[-t[:, 1], t[:, 0]] * .0075 * w * g, .8, -.6, (2.6, .9), color=(48, 48, 52), alpha=.8)
        S.line(p, l, 5.4 * w, 1.1, color=(34, 34, 37), blur=.7)
        S.line(p, l, 4.6 * w, .9, (1.5, 1.2), color=metal, blur=.5)

    def snap(p, x, y, rim, mid):
        l = np.array([(x, y), (x + 1e-4, y)])
        S.line(p, l, 10.5, 1.5, color=rim, blur=.8)
        S.line(p, l, 6, -.5, color=mid, blur=.6)

    def flag(d, x, y, w, h):  # x, y: top left; navy bars, white and red between them
        d.rectangle([x, y, x + w, y + h], fill=(20, 28, 58))
        d.rectangle([x, y + h * .2, x + w / 2, y + h * .8], fill=(226, 226, 226))
        d.rectangle([x + w / 2, y + h * .2, x + w, y + h * .8], fill=(178, 26, 38))

    def label(w, h, draw):
        im = Image.new('RGB', (w, h))
        draw(ImageDraw.Draw(im))
        return np.asarray(im, np.float32)
    font = lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', n)
    for z, g in (('L', 1), ('R', -1)):
        zipper('front' + z, S.inset('front' + z, 'zip', .011))
        S.line('front' + z, S.inset('front' + z, 'zip', .024), .8, -.5, (2.6, .9), color=(50, 50, 54), alpha=.8)
        S.line('front' + z, S.inset('front' + z, 'hem', .006), .8, -.5, (2.6, .9), color=(50, 50, 54), alpha=.7)
        q = np.array([(.160 * g, -.335), (.182 * g, -.528)])  # hand pockets
        S.line('front' + z, q, 26, 1.2, blur=2.5)
        zipper('front' + z, q, .8)
        S.line('front' + z, np.array([q[0], q[0] * .93 + q[1] * .07]), 8, 1.8, color=(58, 58, 62), blur=.8)
        S.line('front' + z, np.array([q[0] * .93 + q[1] * .07, q[0] * .82 + q[1] * .18]), 5, 1.4, color=(40, 40, 43), blur=.8)
        c = 'cuff' + z
        w, X, Y = S.grid(c)  # elastic, with a tab over it that closes with a snap
        S.h[w] += np.sin(X * 2 * np.pi / .0055 + .6 * np.sin(Y * 300)) * .4
        S.line(c, np.array([(-.052, -CUFFH / 2), (.030, -CUFFH / 2)]), 23, 1.8, color=base * 1.12, blur=1)
        S.line(c, np.array([(-.050, -CUFFH / 2 + .009), (.030, -CUFFH / 2 + .009)]), .8, -.5, (2.4, .9), color=(52, 52, 56))
        S.line(c, np.array([(-.050, -CUFFH / 2 - .009), (.030, -CUFFH / 2 - .009)]), .8, -.5, (2.4, .9), color=(52, 52, 56))
        snap(c, -.030, -CUFFH / 2, (44, 44, 48), (30, 30, 33))
        snap(c, -.057, -CUFFH / 2, (150, 152, 158), (90, 92, 97))

    def patch(d):
        d.rectangle([0, 0, 400, 340], fill=(15, 15, 17))
        flag(d, 145, 110, 110, 70)
        d.text((200, 222), 'TOMMY', font=font(30), fill=(66, 66, 71), anchor='mm')
        d.text((200, 258), 'HILFIGER', font=font(30), fill=(66, 66, 71), anchor='mm')
    im = label(400, 340, patch)
    S.paste('sleeveL', im, np.ones((340, 400), np.float32), -.040, -.026, .046 / 400, 1.)
    k = np.array([(-.040, -.026), (.006, -.026), (.006, -.0651), (-.040, -.0651), (-.040, -.026)])
    for a, b in zip(k[:-1], k[1:]):
        S.line('sleeveL', np.array([a, b]) * .96 + k[:-1].mean(0) * .04, .8, -.5, (2.4, .9), color=(48, 48, 52))
    # hood: 0 is the edge round the face, outside above it on the sheet
    lo, hi = S.sides['collarhood.box'].min(0), S.sides['collarhood.box'].max(0)
    n = 'collarhood'
    for g in (-1, 1):
        for d in (-.0025, .0025):
            S.line(n, np.array([(g * hi[0] * .2 + d, .035), (g * hi[0] * .2 + d, hi[1] - .03)]), .8, -.6, (2.6, .9), color=(50, 50, 54), alpha=.8)
        zipper(n, np.array([(g * (hi[0] - .009), -.03), (g * (hi[0] - .009), .056)]))
    for v in (.028, -.026):
        S.line(n, np.array([(lo[0] + .02, v), (hi[0] - .02, v)]), .9, -.7, (2.6, .9), color=(50, 50, 54), alpha=.8)

    def band(d):
        d.rectangle([0, 0, 1600, 220], fill=(14, 14, 16))
        flag(d, 772, 86, 56, 44)
        for x, t in ((560, 'T O M M Y'), (1040, 'H I L F I G E R')):
            d.text((x, 108), t, font=font(44), fill=(120, 121, 126), anchor='mm')
    im = label(1600, 220, band)[::-1]
    S.paste(n, im, np.ones(im.shape[:2], np.float32), -.085, .0265, .170 / 1600, .4)
    # turned edges and fittings
    for f in S.names:
        if f.startswith('fold'):
            S.fill(f, 3, .1, base * .8)
        elif f.startswith('collar') and f != n:
            u, v = S.sides[f + '.box'].max(0)
            S.fill(f, u, v, (50, 51, 55) if 'stop' in f or 'slide' in f else (22, 22, 24))
            if f == 'collarpull':
                for a, b, c in ((.034, .040, (24, 32, 62)), (.040, .046, (222, 222, 222)), (.046, .052, (176, 28, 40)), (.052, .056, (24, 32, 62))):
                    p, q = S.p(f, (0, b))[0] - [2, 0], S.p(f, (u, a))[0] + [2, 0]
                    S.rgb[int(p[1]):int(q[1]), int(p[0]):int(q[0])] = c
    S.rgb = S.rgb.clip(0, 255)
    S.color(90)
    S.normals()


# ---------------------------------------------------------------- pullover, leather jacket, oxford shirt


def sun(S, piece, t, deep, pale):
    """Sun fading: t = 0 keeps the dye, 1 has lost it."""
    w, X, Y = S.grid(piece)
    k = np.clip(t(X, Y), 0, 1)[..., None]
    m = S.mask(piece, 6)[w][..., None]
    S.rgb[w] = np.where(m, np.array(deep, np.float32) * (1 - k) + np.array(pale, np.float32) * k + (S.rgb[w] - 128), S.rgb[w])


def crop():
    S = Sheet('crop')
    cloth_noise(S, (128, 128, 128), 2.2, 2.4, 9)
    deep, pale, rub = (138, 40, 38), (201, 113, 101), (214, 146, 132)
    sm = lambda a, b, v: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))
    for b in ('front', 'back'):
        sun(S, b, lambda X, Y: .95 * sm(-.42, -.03, Y) * (.62 + .38 * sm(.02, .22, abs(X))) + .12 * np.exp(-((Y + .1) / .08) ** 2), deep, pale)
        sun(S, 'rib' + b, lambda X, Y: X * 0 + .06, deep, pale)
    for z in 'LR':
        sun(S, 'sleeve' + z, lambda X, Y: (.95 * sm(-.36, .03, Y) + .1) * (.35 + .65 * np.exp(-(X / .12) ** 2)), deep, pale)
        sun(S, 'cuff' + z, lambda X, Y: X * 0 + .06, deep, pale)
        sun(S, 'hood' + z, lambda X, Y: .42 + .3 * sm(.05, .3, Y) + .2 * sm(.12, 0, X), deep, pale)
    st = dict(width=1., dash=(2.6, .9), height=-.6, color=rub, alpha=.6)
    edge = lambda p, e, d=.004: S.line(p, S.inset(p, e, d), 5, .5, color=rub, alpha=.42, blur=2)
    for b in ('front', 'back'):
        for z in 'LR':
            for e in ('side', 'arm', 'sh', 'neck', 'hem'):
                S.seam(b, e + z, .009, 1.2)
            for e in ('arm', 'neck', 'hem'):
                edge(b, e + z)
                S.line(b, S.inset(b, e + z, .008), **st)
        ribs(S, 'rib' + b)
    for z in 'LR':
        for e in ('capF', 'capB', 'seamF', 'seamB', 'open'):
            S.seam('sleeve' + z, e, .008)
        ribs(S, 'cuff' + z)
        for e in ('back', 'nF', 'nB'):
            S.seam('hood' + z, e, .009, 1.2)
            edge('hood' + z, e)
        S.line('hood' + z, S.inset('hood' + z, 'face', .012), 20, .8, blur=2)
        for d in (.024, .028):
            S.line('hood' + z, S.inset('hood' + z, 'face', d), **st)
        edge('hood' + z, 'face', .002)
    # pouch pocket
    half = np.array([(.155, -.317), (.174, -.40), (.190, -.459), (.166, -.496)])
    m = Image.new('L', (S.px, S.px))
    ImageDraw.Draw(m).polygon([tuple(v) for v in S.p('front', np.vstack([half, half[::-1] * [-1, 1]]))], fill=255)
    m = np.asarray(m, np.float32) / 255
    S.h += gaussian_filter(m, 1.8) * 2.4
    S.rgb += ((np.array(deep, np.float32) * 1.06 - S.rgb) * (gaussian_filter(m, 3) * .28)[..., None])
    for g in (1, -1):
        q = half * [g, 1]
        S.line('front', q[:3], 3, -2.2, blur=1.6, color=(84, 22, 22), alpha=.55)
        S.line('front', q - [.005 * g, 0], 9, .4, color=rub, alpha=.5, blur=3)
        for d in (.006, .024):
            S.line('front', q - [d * g, 0], **st)
    top = half[:1] * [[1, 1], ] * 1.
    l = np.array([half[0], half[0] * [-1, 1]])
    S.line('front', l - [0, .004], 8, .4, color=rub, alpha=.55, blur=3)
    for d in (.006, .012):
        S.line('front', l - [0, d], **st)
    S.line('front', np.array([(.150, -.343), (.151, -.366)]), 9, 1., color=(20, 19, 20), blur=.6)
    for x in (.1465, .1535):
        S.line('front', np.array([(x, -.348), (x + .001, -.361)]), .9, .2, (1.6, 1.1), color=(225, 222, 216))
    S.rgb = S.rgb.clip(0, 255)
    S.color(86, 1024)
    S.normals()


def moto():
    S = Sheet('moto')
    base, rub, dark = np.array([57, 41, 28], np.float32), (128, 88, 50), (24, 16, 11)
    cloth_noise(S, base, 1.6, 2.2, 12)
    rng = np.random.default_rng(13)
    # creases: broad soft crumples, tighter at the elbows
    n = S.px // 4
    r = 0
    for s, a in ((7, 1.), (3.2, .5)):
        q = gaussian_filter(rng.normal(size=(n, n)), s) * s * 3.5
        r = r + a * (1 - np.minimum(abs(q), 1)) ** 3
    r = np.asarray(Image.fromarray(r.astype(np.float32)).resize((S.px, S.px), Image.BICUBIC))
    amt = np.full((S.px, S.px), .35, np.float32)
    for z in 'LR':
        w, X, Y = S.grid('sleeve' + z)
        amt[w] = np.maximum(amt[w], .35 + .9 * np.exp(-((Y + .16) / .09) ** 2))
    S.h -= gaussian_filter(r, 1.2) * amt * .9
    S.rgb += (np.array(rub, np.float32) - S.rgb) * (gaussian_filter(r, 1) * amt * .16)[..., None]

    def sewn(p, pts, d=(.003,), side=1):
        S.line(p, pts, 2, -1.5, color=dark, alpha=.7, blur=1)
        S.line(p, pts, 6, .7, color=rub, alpha=.2, blur=2.5)
        for k in d:
            t = np.gradient(np.asarray(pts, float), axis=0)
            t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
            S.line(p, pts + np.c_[-t[:, 1], t[:, 0]] * k * side, .9, -.7, (3, 1), color=rub, alpha=.6)

    def zipper(p, l, w=1.):
        S.line(p, l, 11 * w, -.6, color=(82, 47, 26), blur=1)
        S.line(p, l, 4.4 * w, 1.2, color=(84, 56, 30), blur=.7)
        S.line(p, l, 3.8 * w, .8, (1.4, 1.2), color=(158, 116, 68), blur=.5)

    def snap(p, x, y):
        l = np.array([(x, y), (x + 1e-4, y)])
        S.line(p, l, 11, 1.8, color=(150, 112, 56), blur=.9)
        S.line(p, l, 6.5, .5, color=(206, 166, 98), blur=.7)
    for b in ('front', 'back'):
        for z in 'LR':
            for e in ('side', 'arm', 'sh', 'neck', 'hem'):
                S.seam(b, e + z, .008, 1.1)
                S.line(b, S.inset(b, e + z, .0015), 3.5, 0, color=rub, alpha=.28, blur=1.6)
            for e in ('arm', 'sh', 'hem', 'neck'):
                S.line(b, S.inset(b, e + z, .005), .9, -.7, (3, 1), color=rub, alpha=.6)
        for v in S.sides['rib' + b + '.edge'], :
            S.line('rib' + b, S.inset('rib' + b, 'edge', .004), .9, -.7, (3, 1), color=rub, alpha=.6)
            S.line('rib' + b, S.inset('rib' + b, 'edge', .001), 3.5, 0, color=rub, alpha=.45, blur=1.4)
    zipper('front', np.array([(0, -.086), (0, -.565)]))
    zipper('ribfront', np.array([(0, 0), (0, -.045)]))
    for e in (-.011, .011):
        for p, a, b in (('front', -.088, -.565), ('ribfront', 0, -.045)):
            S.line(p, np.array([(e, a), (e, b)]), .9, -.7, (3, 1), color=rub, alpha=.6)
            S.line(p, np.array([(e * .75, a), (e * .75, b)]), 2.4, 0, color=rub, alpha=.4, blur=1.2)
    q = np.array([(.072, -.205), (.176, -.186)])  # chest pocket, wearer's left
    sewn('front', q - [0, .009], (0,))
    sewn('front', q + [0, .009], (0,))
    zipper('front', q, .8)
    S.line('front', np.array([q[1], q[1] + [.004, -.034]]), 6, 1.8, color=dark, blur=1)
    for g in (1, -1):
        q = np.array([(.185 * g, -.40), (.225 * g, -.52)])  # hand pockets
        sewn('front', q, (.009, -.009))
        sewn('back', np.array([(.19 * g, -.145), (.182 * g, -.565)]), (.004, -.004))
        sewn('back', curve_(np.array([(.187 * g, -.33), (.225 * g, -.30), (.262 * g, -.262), (.30 * g, -.245)])), (.004,))
        sewn('front', np.array([(.232 * g, -.03), (.226 * g, -.12)]) * [1, 1], (.004,))
    sewn('back', np.array([(-.24, -.142), (.24, -.142)]), (.004,))
    for x in (-.215, .215):
        snap('ribback', x, -.023)
        snap('ribback', x * .8, -.023)
    for z in 'LR':
        for e in ('capF', 'capB', 'seamF', 'seamB', 'open'):
            S.seam('sleeve' + z, e, .008)
        g = 1 if z == 'L' else -1
        sewn('sleeve' + z, curve_(np.array([(.075, .02), (.062, -.10), (.052, -.22), (.05, -.29)])), (.004,))
        zipper('sleeve' + z, np.array([(.05, -.29), (.05, -.42)]), .8)
        S.line('cuff' + z, S.inset('cuff' + z, 'edge', .004), .9, -.7, (3, 1), color=rub, alpha=.6)
        S.line('cuff' + z, S.inset('cuff' + z, 'edge', .001), 3.5, 0, color=rub, alpha=.45, blur=1.4)
        S.line('cuff' + z, np.array([(.02, -.023), (.066, -.023)]), 30, 1.6, color=base * 1.08, blur=1.2)
        snap('cuff' + z, .06, -.023)
    (a, b), (c, e) = S.sides['collar.box'].min(0), S.sides['collar.box'].max(0)
    for y in (.004, .038):
        S.line('collar', np.array([(a + .004, y), (c - .004, y)]), .9, -.7, (3, 1), color=rub, alpha=.6)
    S.line('collar', np.array([(a, .042), (c, .042)]), 4, 0, color=rub, alpha=.5, blur=1.6)
    snap('collar', a + .014, .021)
    snap('collar', c - .014, .021)
    S.rgb = S.rgb.clip(0, 255)
    S.color(86, 1024)
    S.normals()


def shirt():
    from shirt import OPEN, LEN, DIP
    S = Sheet('shirt')
    Y, E, U = -OPEN - .024, -LEN - DIP, -OPEN + .062  # first closed button, bottom edge, the undone button
    S.rgb = np.full((S.px, S.px, 3), 250., np.float32)
    shade = (178, 182, 192)
    wrinkles(S, .8, 110, 210, 30, .9, .8, 1.5)  # pressed, then worn for a while: a few soft ones
    st = dict(width=.9, dash=(2.2, .8), height=-.5, color=shade, alpha=.75)
    for b in ('front', 'back'):
        for z in 'LR':
            S.seam(b, 'side' + z, .007)
            S.seam(b, 'arm' + z, .009)
            S.line(b, S.inset(b, 'arm' + z, 0), 2.4, 0, color=shade, alpha=.9, blur=1)
            S.line(b, S.inset(b, 'arm' + z, .009), **st)
            S.line(b, S.inset(b, 'side' + z, .007), **st)
            for e in ('side', 'arm'):
                pucker(S, b, e + z, .5, .012)
        S.line(b, S.inset(b, 'hem', .003), 6, .5, blur=1.4)
        S.line(b, S.inset(b, 'hem', .007), **st)
        pucker(S, b, 'hem', .6, .016)
    for z in 'LR':
        for e in ('capF', 'capB', 'seamF', 'seamB'):
            S.seam('sleeve' + z, e, .007)
    # button stand
    for x, z in ((.0165, 'L'), (-.0165, 'R')):
        S.line('front', np.array([(x, Y + .012), (x, E)]), 1.8, -1.5, blur=1, color=shade, alpha=.9)
        S.line('front', np.array([(x * .72, Y + .012), (x * .72, E)]), **st)
        e = S.inset('front', 'neck' + z, .031)  # above the last closed button the two sides fall apart
        e = e[(e[:, 1] < -.06) & (e[:, 1] > Y + .05)]
        e = e[np.argsort(-e[:, 1])]
        e = curve_(np.vstack([e[::3], [(x, Y)]]))
        S.line('front', e, 1.8, -1.5, blur=1, color=shade, alpha=.9)
        S.line('front', S.inset('front', 'neck' + z, .004), **st)
    S.line('front', np.array([(0, Y + .012), (0, E)]), 32, .5, blur=1.6)
    e = S.inset('front', 'neckL', .0165)
    k = np.argmin(abs(e[:, 1] - U))
    d = (e[k + 1] - e[k - 1]) / np.linalg.norm(e[k + 1] - e[k - 1]) * .0085
    S.line('front', np.array([e[k] - d, e[k] + d]), 3, .5, blur=.8, color=(196, 199, 208), alpha=.9)  # the empty buttonhole
    S.line('front', np.array([e[k] - d * .85, e[k] + d * .85]), 1, -1.4, blur=.5, color=(120, 122, 132), alpha=.9)
    e = S.inset('front', 'neckR', .0165)
    for y in (U, *np.arange(Y, E + .03, -.088)):
        o = np.array([(0, y), (1e-4, y)]) if y < U else e[np.argmin(abs(e[:, 1] - y))] + np.array([(0, 0), (1e-4, 0)])
        S.line('front', o - [0, .0008], 13, 0, blur=1.2, color=(150, 152, 162), alpha=.9)
        S.line('front', o, 11, 1.7, blur=.6, color=(226, 222, 212), alpha=1)
        S.line('front', o, 7, -.5, blur=.6, color=(212, 207, 196), alpha=.8)
        for dx, dy in ((-.0012, .0012), (.0012, .0012), (-.0012, -.0012), (.0012, -.0012)):
            S.line('front', o + [dx, dy], 1.4, -1., blur=.4, color=(120, 118, 114), alpha=.9)
    a = np.array([(.066, -.2), (.164, -.2), (.164, -.3), (.115, -.317), (.066, -.3), (.066, -.2)])  # chest pocket
    im = Image.new('L', (S.px, S.px))
    ImageDraw.Draw(im).polygon([tuple(v) for v in S.p('front', a)], fill=255)
    S.h += gaussian_filter(np.asarray(im, np.float32) / 255, 1.2) * 1.2
    c = a[:-1].mean(0)
    S.line('front', c + (a[1:] - c) * .94, **st)
    S.line('front', a[:2] - [0, .022], **st)
    # yoke, box pleat and hanger loop
    yo = np.array([(-.26, -.085), (.26, -.085)])
    S.line('back', yo, 2, -1.4, blur=1, color=shade, alpha=.8)
    S.line('back', yo + [0, .003], **st)
    for x in (-.018, .018):
        S.line('back', np.array([(x, -.086), (x * 1.2, -.30)]), 2.2, -1.5, blur=1.2, color=shade, alpha=.8)
    S.line('back', np.array([(-.017, -.083), (-.012, -.098), (.012, -.098), (.017, -.083)]), 5, 1.6, blur=.8)
    (x0, _), (x1, y1) = S.sides['collar.box'].min(0), S.sides['collar.box'].max(0)
    for y in (.0755,):
        S.line('collar', np.array([(x0 + .006, y), (x1 - .006, y)]), **st)
    for x in (x0 + .006, x1 - .006):
        S.line('collar', np.array([(x, .038), (x, .078)]), **st)
    S.line('front', np.concatenate([a, a[:1]]), 2, -1, blur=1, color=shade, alpha=.7)
    for d in (-.0165, .0165):  # the placket is drawn up along its stitching
        for y in np.arange(Y - .003, E + .015, -.0075):
            S.line('front', np.array([(d * .8, y), (d * .35, y + .001)]), 2.2, .35, blur=1.6)
    worn(S, (255, 255, 255), (206, 209, 218), .2, .5)
    S.rgb = S.rgb.clip(0, 255)
    S.color(88, 1024)
    S.normals(quality=90)


def curve_(p):
    from cloth import curve
    return curve(*p, n=12)


def ribs(S, piece):
    w, X, Y = S.grid(piece)
    m = S.mask(piece, 3)[w]
    S.h[w] += m * np.sin(X / .0042 * 2 * np.pi) * .45
    S.rgb[w] *= (1 + m * np.sin(X / .0042 * 2 * np.pi) * .18)[..., None]


def nylon():
    """Wrinkled pack cloth that repeats every 30 cm, for the backpack."""
    n, mm = 1024, 1024 / 300
    rng = np.random.default_rng(41)
    h = np.zeros((n, n), np.float32)
    for amt, length, count, w0, w1 in ((1., 70, 60, 2.2, 5.5), (.45, 28, 220, 1.2, 2.6)):
        for _ in range(count):
            L, w, a = rng.uniform(.4, 1.3) * length * mm, rng.uniform(w0, w1) * mm, rng.normal(0, .9)
            R = int(L / 2 + w * 4)
            x, y = rng.uniform(0, n, 2)
            X, Y = np.meshgrid(np.arange(-R, R), np.arange(-R, R))
            u, v = (X * np.cos(a) + Y * np.sin(a)) / (L / 2), (-X * np.sin(a) + Y * np.cos(a)) / w
            r = amt * np.clip(1 - u * u, 0, 1) ** 1.5 * rng.uniform(.3, 1) * (np.exp(-v * v) - .7 * np.exp(-((v - 1.7) / 1.5) ** 2))
            np.add.at(h, ((Y + int(y)) % n, (X + int(x)) % n), r)
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2 * mm, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2 * mm
    q = np.stack([-dx, dy, np.ones_like(h)], 2)
    q /= np.linalg.norm(q, axis=2, keepdims=True)
    small(((q * .5 + .5) * 255).round(), 512).save(OUT / 'nylon_n.webp', quality=90, method=4)


if __name__ == '__main__':
    for a in sys.argv[1:]:
        globals()[a]()
        print(a, 'painted', flush=True)
