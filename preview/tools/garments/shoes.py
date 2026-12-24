"""Right shoes built from two traced outlines (side and top view), with the product photos projected onto them.

python shoes.py tokuten gel gat   ->  standin/wear/<id>.js, <id>.webp, <id>_n.webp, <id>_orm.webp
Space: metres, heel to toe along +z, sole at y = 0, the outer side of the right foot at -x.
"""
import base64
import json
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.interpolate import PchipInterpolator, CubicSpline
from scipy.ndimage import gaussian_filter, map_coordinates
from cloth import vertex_normals
from export import occlusion
from paint import OUT, REF, ref, sample

LEN, Z0 = .298, -.088
AW, AH = 2048, 1024
UP, SO, TO, IN, LA = (0, 0, 2048, 640), (0, 648, 2048, 160), (0, 816, 500, 208), (508, 816, 700, 208), (1216, 816, 400, 208)

TOK = dict(
    side=('tok_out.jpg', 'tok_in.jpg'), top='tok_top.jpg', sx=(58, 1165), sy=637, inx=(1155, 52), iny=634, ty=(33, 838), tx=450,
    bottom=[(58, 590), (75, 612), (110, 628), (300, 636), (600, 637), (850, 634), (1000, 612), (1100, 590), (1165, 568)],
    joint=[(58, 540), (200, 550), (400, 562), (600, 566), (800, 564), (1000, 548), (1100, 530), (1165, 512)],
    open=[(105, 268), (150, 283), (190, 328), (230, 350), (300, 358), (380, 350), (430, 332), (470, 300), (520, 300), (640, 335), (760, 375), (890, 412), (925, 418)],
    pairs=[((462, 36), (466, 66)), ((395, 48), (425, 84)), ((357, 100), (398, 140)), ((345, 180), (386, 200)), ((340, 260), (382, 285)), ((328, 350), (408, 352)), ((312, 450), (428, 440)), ((306, 540), (428, 540)), ((312, 640), (430, 612)),
           ((338, 735), (434, 640)), ((380, 803), (442, 652)), ((440, 836), (456, 656)), ((508, 818), (470, 652)), ((556, 760), (479, 640)), ((576, 690), (484, 612)), ((580, 600), (486, 540)), ((578, 500), (486, 440)), ((572, 400), (508, 352)), ((565, 280), (546, 280)), ((555, 150), (540, 185)), ((535, 82), (520, 105)), ((503, 45), (495, 72))],
    flare=.0015, tongue=(300, 640, .012), laces=[(380, .5), (418, .5), (460, .5), (500, .5), (545, .5), (590, .5), (632, .5)], eyelet=(402, 507), lace=(196, 52, 38), lacew=(.0036, .0014),
    lining=(206, 196, 178), sole=(196, 150, 96), tong=(190, 58, 44), label=(412, 328, 498, 384), insole=(372, 70, 552, 330))
GEL = dict(
    back='gel_back.jpg', bx=918, by=785, bk=.000187,
    side=('gel_out.jpg', 'gel_in.jpg'), top='gel_top.jpg', sx=(24, 1186), sy=704, inx=(1186, 26), iny=704, ty=(4, 816), tx=428,
    bottom=[(24, 640), (45, 672), (90, 694), (200, 700), (365, 704), (430, 672), (550, 668), (600, 704), (720, 704), (850, 698), (950, 688), (1080, 648), (1186, 580)],
    joint=[(24, 495), (100, 522), (200, 546), (300, 546), (450, 566), (600, 595), (800, 604), (900, 600), (1000, 585), (1100, 555), (1186, 515)],
    open=[(110, 236), (160, 240), (200, 292), (250, 336), (310, 352), (370, 332), (420, 285), (455, 245), (560, 262), (640, 305), (760, 360), (885, 402), (910, 410)],
    pairs=[((432, 8), (436, 40)), ((370, 28), (385, 62)), ((335, 90), (352, 125)), ((318, 180), (338, 195)), ((305, 270), (328, 285)), ((290, 380), (352, 360)), ((279, 500), (372, 450)), ((283, 600), (378, 530)), ((302, 680), (384, 585)),
           ((335, 750), (396, 606)), ((380, 795), (412, 614)), ((432, 814), (432, 618)), ((495, 798), (452, 614)), ((540, 750), (470, 606)), ((565, 680), (482, 585)), ((575, 590), (488, 530)), ((575, 480), (492, 450)), ((570, 370), (508, 360)), ((566, 250), (532, 280)), ((560, 150), (525, 180)), ((540, 80), (505, 105)), ((490, 25), (472, 55))],
    flare=.004, tongue=(262, 606, .02), laces=[(352, .8), (395, .8), (440, .8), (492, .8), (552, .8), (600, .8)], eyelet=(345, 508), lace=(236, 228, 208), lacew=(.003, .0022),
    lining=(222, 214, 198), sole=(226, 214, 190), tong=(226, 218, 200), label=(335, 290, 470, 384), insole=(330, 60, 535, 290))


def gat():
    d = dict(TOK, side=None, top=None, tongue=(268, 640, .02), lace=(236, 235, 230), lacew=(.0028, .0014), lining=(168, 158, 146), sole=(206, 142, 52), tong=(234, 232, 226), label=None, insole=None)
    d['open'] = [(x, y + 6) for x, y in d['open']]
    return d


class Shoe:
    def __init__(self, id, c):
        self.id, self.c = id, c
        a, b = c['sx']
        self.zs = lambda x: Z0 + (np.asarray(x, float) - a) / (b - a) * LEN
        self.k = LEN / (b - a)
        prof = lambda p: PchipInterpolator(self.zs([q[0] for q in p]), [(c['sy'] - q[1]) * self.k for q in p])
        self.bottom, self.joint, self.open = (prof(c[n]) for n in ('bottom', 'joint', 'open'))
        t0, t1 = c['ty']
        self.kt = LEN / (t1 - t0)
        self.top = lambda p: np.array([((q[0] - c['tx']) * self.kt, Z0 + (q[1] - t0) * self.kt) for q in np.asarray(p, float)])
        self.V, self.F, self.UV, self.n = [], [], [], 0
        self.build()

    def clampz(self, f, z):
        return f(np.clip(z, f.x[0], f.x[-1]))

    def grid(self, P, rect, wrap=False, flip=False, uv=None):
        """Add a grid of points (rows, cols, 3) mapped to a rectangle of the sheet."""
        m, n = P.shape[:2]
        if uv is None:
            u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, m))
        else:
            u, v = uv
        x, y, w, h = rect
        uv = np.stack([(x + 2 + u * (w - 4)) / AW, 1 - (y + 2 + v * (h - 4)) / AH], 2)
        i = np.arange(m * n).reshape(m, n)
        a, b, c, d = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
        T = np.vstack([np.c_[a, b, d], np.c_[a, d, c]])
        if flip:
            T = T[:, ::-1]
        self.V.append(P.reshape(-1, 3))
        self.UV.append(uv.reshape(-1, 2))
        self.F.append(T + self.n)
        self.n += m * n

    def build(self):
        c = self.c
        # both outlines run heel -> outer side -> toe -> inner side -> heel
        J2, O2 = self.top([p[0] for p in c['pairs']]), self.top([p[1] for p in c['pairs']])
        n, m = 132, 26
        s = np.arange(len(J2) + 1)
        loop = lambda q: CubicSpline(s, np.vstack([q, q[:1]]), bc_type='periodic')
        # even spacing along the sole edge
        fine = loop(J2)(np.linspace(0, len(J2), 2000))
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
        t = np.interp(np.linspace(0, L[-1], n + 1), L, np.linspace(0, len(J2), 2000))
        J, O = loop(J2)(t), loop(O2)(t)
        ctr = np.array([0, 0])
        d = np.gradient(J, axis=0)
        N = np.c_[-d[:, 1], d[:, 0]]
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        if (N * (J - J.mean(0))).sum() < 0:
            N = -N
        self.J, self.O, self.N, self.t = J, O, N, L[-1] * np.linspace(0, 1, n + 1)
        yj, yo = self.clampz(self.joint, J[:, 1]), self.clampz(self.open, O[:, 1])
        Ji = J - N * .0022
        h = yo - yj
        # walls: rise from the sole, then lean over to the opening
        dxz = Ji - O
        reach = np.linalg.norm(dxz, axis=1)
        toe = np.clip((J[:, 1] - (Z0 + LEN * .72)) / (LEN * .2), 0, 1)
        toe = toe * toe * (3 - 2 * toe)
        k1 = np.c_[Ji[:, 0], yj + h * (.62 * (1 - toe) + .95 * toe * np.clip(.02 / np.maximum(h, .02), 0, 1) + .25 * toe), Ji[:, 1]] + np.c_[N[:, 0], np.zeros(n + 1), N[:, 1]] * .003
        lean = np.clip(reach / .02, 0, 1)
        k2 = np.c_[O[:, 0] + dxz[:, 0] * .5 * lean, yo - h * .06 * lean - h * .28 * (1 - lean) + .001 * toe, O[:, 1] + dxz[:, 1] * .5 * lean]
        p0, p3 = np.c_[Ji[:, 0], yj - .003, Ji[:, 1]], np.c_[O[:, 0], yo, O[:, 1]]
        u = np.linspace(0, 1, m)[:, None, None]
        upper = (1 - u) ** 3 * p0 + 3 * (1 - u) ** 2 * u * k1 + 3 * (1 - u) * u * u * k2 + u ** 3 * p3
        self.upper = upper
        self.grid(upper, UP)
        # collar roll and lining, down to the insole
        collar = 1 - np.clip((O[:, 1] - (Z0 + LEN * .36)) / (LEN * .06), 0, 1)
        inw = O.mean(0) - O
        inw = -N * 1.0
        pad = .0045 * collar + .0012
        rows = [p3]
        for dn, up in ((.25, .55), (1., .8), (1.8, .4), (2.1, -.6)):
            rows.append(np.c_[O[:, 0] + inw[:, 0] * pad * dn, yo + pad * up, O[:, 1] + inw[:, 1] * pad * dn])
        yi = self.clampz(self.joint, O[:, 1]) + .004
        for f in (.3, .7, 1):
            q = O + inw * pad[:, None] * 1.9 * (1 - f) + (Ji - O) * .55 * f
            rows.append(np.c_[q[:, 0], (yo - pad) * (1 - f) + yi * f, q[:, 1]])
        lin = np.array(rows)
        uu, vv = np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, len(rows)))
        self.grid(lin, LA, uv=(uu * .3 + .02, vv * .8 + .1))
        # insole
        ins = np.array([lin[-1] * (1 - f) + np.c_[np.zeros(n + 1), yi, lin[-1][:, 2] * .8] * f for f in np.linspace(0, 1, 5)])
        ins[..., 1] += .001
        iu = (ins[..., 0] / self.kt + c['tx'])
        iv = (ins[..., 2] - Z0) / self.kt + c['ty'][0]
        x0, y0, x1, y1 = c['insole'] or TOK['insole']
        self.grid(ins, IN, uv=(((iv - y0) / (y1 - y0)).clip(0, 1), ((iu - x0) / (x1 - x0)).clip(0, 1)), flip=False)
        # tongue: a padded strip under the laces, standing a little above the collar
        ta, tb, rise = c['tongue']
        zz = np.linspace(tb, ta, 26)
        lat, med = self.edge()
        tg = []
        for i, py in enumerate(zz):
            z = Z0 + (py - c['ty'][0]) * self.kt
            f = i / 25
            a_, b_ = lat(z), med(z)
            g = np.clip((f - .72) / .28, 0, 1)
            w0, w1 = a_ - .006, b_ + .006
            mid, hw = (w0 + w1) / 2, (w1 - w0) / 2
            hw = min(hw, .026) * (1 - .12 * g) * (1 - .35 * max(0, g - .85) / .15)
            x = np.linspace(-1, 1, 13)
            y = self.clampz(self.open, z) - .0025 + (1 - x ** 2) * (.0045 + .002 * f) + rise * g ** 1.3 - .004 * (abs(x) ** 3)
            tg.append(np.c_[mid + x * hw, y, np.full(13, z) - g * .012 * 0 + (1 - x ** 2) * .003 * g])
        tg = np.array(tg)
        self.tongue_at = self.n
        self.grid(tg, TO, flip=True)
        back = tg - [0, .0045, .0035]
        self.grid(np.concatenate([tg[-1:], back[:9:-1]]), LA, uv=np.meshgrid(np.linspace(.4, .6, 13), np.linspace(.1, .9, 1 + len(back[:9:-1]))), flip=True)
        self.tongue_end = self.n
        # sole: side wall and bottom
        fl = c['flare']
        yb = self.clampz(self.bottom, J[:, 1])
        P = lambda off, y: np.c_[J[:, 0] + N[:, 0] * off, y, J[:, 1] + N[:, 1] * off]
        wall = [P(-.005, yj - .001), P(fl * .3, yj + .0004), P(fl, yj - .002)] + [P(fl + .0008 * np.sin(f * 3.1), yj * (1 - f) + yb * f) for f in (.3, .5, .7)] + [P(fl - .0005, yb + .0025), P(fl - .003, yb)]
        self.wall = np.array(wall)
        hh = np.array([0, .03, .1, .32, .52, .72, .92, 1])
        uu, vv = np.meshgrid(np.linspace(0, 1, n + 1), hh)
        self.grid(self.wall, SO, uv=(uu, vv), flip=True)
        base = np.array([self.wall[-1] * (1 - f) + np.c_[np.zeros(n + 1), self.wall[-1][:, 1] + .0005, self.wall[-1][:, 2] * .9 + .006] * f for f in (0, .4, 1)])
        self.grid(base, LA, uv=np.meshgrid(np.linspace(.7, .8, n + 1), np.linspace(.2, .8, 3)), flip=True)
        # laces: flat cords from eyelet to eyelet, bowed over the tongue
        ex = [(e - c['tx']) * self.kt for e in c['eyelet']]
        w, th = c['lacew']
        for i, (py, sl) in enumerate(c['laces']):
            z = Z0 + (py - c['ty'][0]) * self.kt
            for q in ((1, -1) if i < len(c['laces']) - 1 else (1,)):
                dz = (c['laces'][min(i + 1, len(c['laces']) - 1)][0] - py) * self.kt * (.75 if i < len(c['laces']) - 1 else 0)
                a_, b_ = lat(z), med(z)
                half = max(.017, (b_ - a_) / 2 + .0085)
                mid = (a_ + b_) / 2
                x = np.linspace(-1, 1, 17)
                zz_ = z + (dz * .5 * (1 + x * q) if q > 0 else dz * .5 * (1 + x * q))
                y0 = self.clampz(self.open, zz_)
                y = y0 + .0022 + (1 - x ** 2) * (.0022 + (.0016 if q > 0 else 0)) - .0052 * abs(x) ** 6
                C = np.c_[mid + x * half, y, zz_]
                T = np.gradient(C, axis=0)
                T /= np.linalg.norm(T, axis=1, keepdims=True)
                S = np.cross(T, [0, 1, 0])
                S /= np.linalg.norm(S, axis=1, keepdims=True)
                U = np.cross(S, T)
                an = np.linspace(0, 2 * np.pi, 9)
                R = C[:, None] + S[:, None] * (np.cos(an) * w)[None, :, None] + U[:, None] * (np.sin(an) * th)[None, :, None]
                self.grid(R, LA, uv=np.meshgrid(np.linspace(.85, .97, 9), np.linspace(.1, .9, 17)), flip=True)
        self.V, self.UV, self.F = np.vstack(self.V), np.vstack(self.UV), np.vstack(self.F)

    def edge(self):
        """Inner edges of the lace opening as functions of z (outer side, inner side)."""
        n = len(self.O) // 2
        i = int(np.argmax(self.O[:, 1]))
        a, b = self.O[4:i + 1], self.O[i:-4][::-1]
        f = lambda q: (lambda z, o=np.argsort(q[:, 1]): np.interp(z, q[o, 1], q[o, 0]))
        return f(a), f(b)

    # ------------------------------------------------------------ texture

    def bake(self):
        c = self.c
        rgb = np.zeros((AH, AW, 3), np.float32) + 128
        h = np.zeros((AH, AW), np.float32)
        views = self.views()

        def project(P, N, rect):
            x, y, w, hh = rect
            m, n = P.shape[:2]
            gy, gx = np.meshgrid(np.linspace(0, m - 1, hh), np.linspace(0, n - 1, w), indexing='ij')
            p = np.stack([map_coordinates(P[..., k], [gy, gx], order=1) for k in range(3)], 2)
            if rect is SO:  # stay clear of the contact shadow under the sole
                p[..., 1] = np.maximum(p[..., 1], self.clampz(self.bottom, p[..., 2]) + .0028)
            q = np.stack([map_coordinates(N[..., k], [gy, gx], order=1) for k in range(3)], 2)
            q /= np.linalg.norm(q, axis=2, keepdims=True) + 1e-9
            z = p[..., 2]
            f = (z - Z0) / LEN
            out, inn, top = views
            a = sample(out, c['sx'][0] + f * (c['sx'][1] - c['sx'][0]), c['sy'] - p[..., 1] / self.k)
            b = sample(inn, c['inx'][0] + f * (c['inx'][1] - c['inx'][0]), c['iny'] - p[..., 1] / self.k)
            d = sample(top, c['tx'] + p[..., 0] / self.kt, c['ty'][0] + (z - Z0) / self.kt)
            wo, wi, wt = np.clip(-q[..., 0], 0, 1) ** 2, np.clip(q[..., 0], 0, 1) ** 2, np.clip(q[..., 1] - .25, 0, 1) ** 2 * 1.4
            # the toe and heel ends face neither camera: lean on the side that sees them best
            wo, wi = wo + 1e-3 * (p[..., 0] < 0), wi + 1e-3 * (p[..., 0] >= 0)
            s = 3.
            bk = np.clip(-q[..., 2], 0, 1) ** 2 * (z < Z0 + .06)
            wo, wi, wt, bk = wo ** s, wi ** s, wt ** s, bk ** s
            if rect is SO:
                wt = wt * 0
            e = 0
            if c.get('back'):
                e = sample(self.back, c['bx'] - p[..., 0] / c['bk'], c['by'] - p[..., 1] / c['bk'])
            else:
                bk = bk * 0
            t = wo + wi + wt + bk
            return (a * wo[..., None] + b * wi[..., None] + d * wt[..., None] + e * bk[..., None]) / t[..., None], p, q
        U = self.upper
        G = lambda P, sgn: (lambda a, b: sgn * np.cross(a, b))(np.gradient(P, axis=1), np.gradient(P, axis=0))
        N = G(U, 1)
        if (N[10, :, 0] * U[10, :, 0]).sum() < 0:
            N = -N
        col, p, q = project(U, N, UP)
        x, y, w, hh = UP
        rgb[y:y + hh, x:x + w] = col
        self.up_pos = p
        lum = col.mean(2)
        h[y:y + hh, x:x + w] = (gaussian_filter(lum, 1) - gaussian_filter(lum, 9)).clip(-40, 40) * c.get('relief', .02)
        Wd = self.wall
        N = np.broadcast_to(np.c_[self.N[:, 0], np.zeros(len(self.N)), self.N[:, 1]], Wd.shape)
        # rows of the wall are not evenly spaced: resample to the uv spacing first
        hv = np.array([0, .03, .1, .32, .52, .72, .92, 1])
        W2 = np.stack([[np.interp(v, hv, Wd[:, j, k]) for j in range(Wd.shape[1])] for v in np.linspace(0, 1, 24) for k in range(3)]).reshape(24, 3, -1).transpose(0, 2, 1)
        N2 = np.broadcast_to(N[:1], W2.shape)
        col, _, _ = project(W2, N2, SO)
        x, y, w, hh = SO
        if self.id == 'gat':  # gum sole: smooth wall, a ribbed band along the top
            gy, gx = np.mgrid[:hh, :w].astype(np.float32)
            band = np.clip((hh * .4 - gy) / 6, 0, 1) * np.clip((gy - hh * .1) / 6, 0, 1)
            tooth = np.sin(gx / w * 2 * np.pi * 190 + np.where(gy > hh * .25, 1.6, 0))
            col = np.array([206, 141, 50], np.float32) * (1 + .13 * band * tooth + .02 * np.sin(gx / 90))[..., None]
            for q in (.1, .41):
                col *= 1 - .22 * np.exp(-((gy - hh * q) / 2.5) ** 2)[..., None]
        rgb[y:y + hh, x:x + w] = col
        lum = col.mean(2)
        h[y:y + hh, x:x + w] = (gaussian_filter(lum, 1) - gaussian_filter(lum, 9)).clip(-40, 40) * .02
        # tongue
        x, y, w, hh = TO
        t = np.array(c['tong'], np.float32)
        rng = np.random.default_rng(2)
        tx = t + gaussian_filter(rng.normal(size=(hh, w)), 1.2)[..., None] * 14
        if self.id == 'gel':
            yy, xx = np.mgrid[:hh, :w]
            hx = np.hypot((xx % 12) - 6, ((yy + (xx // 12 % 2) * 5) % 10) - 5)
            tx = tx * (1 - .22 * np.exp(-(hx / 2.6) ** 2))[..., None]
        if c['label']:
            a, b, d, e = c['label']
            top = views[2]
            im = top[b:e, a:d]
            lh = int(hh * .30)
            im = np.asarray(Image.fromarray(im.clip(0, 255).astype(np.uint8)).resize((int(w * .8), lh), Image.LANCZOS), np.float32)
            y1 = int(hh * .99) - lh
            # label sits at the free end, readable from the toe side (u runs outer -> inner)
            tx[y1:y1 + lh, int(w * .1):int(w * .1) + im.shape[1]] = im[::1]
            self.lab = (y1, lh)
        rgb[y:y + hh, x:x + w] = tx
        # insole, laces, lining, sole underside
        x, y, w, hh = IN
        if c['insole']:
            x0, y0, x1, y1 = c['insole']
            gy, gx = np.meshgrid(np.linspace(x0, x1, hh), np.linspace(y0, y1, w), indexing='ij')
            rgb[y:y + hh, x:x + w] = sample(views[2], gy, gx) * .9
        else:
            rgb[y:y + hh, x:x + w] = (214, 208, 196)
        x, y, w, hh = LA
        L = rgb[y:y + hh, x:x + w]
        L[:] = np.array(c['lining'], np.float32) + gaussian_filter(rng.normal(size=(hh, w)), .8)[..., None] * 10
        L[:, int(w * .36):int(w * .64)] = np.array(c['tong'], np.float32) * .92
        L[:, int(w * .66):int(w * .83)] = c['sole']
        yy, xx = np.mgrid[:hh, :w - int(w * .84)]
        braid = np.sin((xx + yy) * .9) * np.sin((xx - yy) * .9)
        L[:, int(w * .84):] = np.array(c['lace'], np.float32) * (1 + .16 * braid[..., None])
        h[y:y + hh, x + int(w * .84):x + w] = braid * .25
        if self.id == 'gat':
            h[:] += self.gat_h
        self.rgb = rgb.clip(0, 255)
        self.h = h

    def views(self):
        if self.id == 'gat':
            return self.draw_gat()
        o = []
        if self.c.get('back'):
            self.back = ref(self.c['back'])
        for i, f in enumerate((*self.c['side'], self.c['top'])):
            im = ref(f)
            # push the cloth colours out over the white background so edges stay clean
            bg = (im.min(2) > (247 if self.id == 'gel' else 236)) | (im.max(2) < 18)
            bg = np.asarray(Image.fromarray((bg * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5 if self.id == 'gel' else 3)).filter(ImageFilter.MaxFilter(7))) > 0
            if self.id == 'gel':  # the midsole is white too: only what touches the border counts as background
                from scipy.ndimage import label
                lb, _ = label(bg)
                e = np.unique(np.r_[lb[145 if i < 2 else 2], lb[-145 if i < 2 else -2], lb[:, 2], lb[:, -3], lb[450, [262, 600, 945]] if i == 2 else []])
                bg = np.isin(lb, e[e > 0]) | (im.max(2) < 18) * (np.arange(im.shape[0])[:, None] < 139)
            w = (~bg).astype(np.float32)
            for s in (2, 6, 18, 60):
                k = gaussian_filter(w, s)
                b = np.stack([gaussian_filter(im[..., n] * w, s) for n in range(3)], 2) / np.maximum(k, 1e-4)[..., None]
                go = bg & (k > .03)
                im = np.where(go[..., None], b, im)
                bg = bg & ~go
            o.append(im)
        return o

    def draw_gat(self):
        """The army trainer has no straight-on photo, so its panels are drawn in the same three views."""
        s = 2
        white, suede, seam = (238, 236, 231), (176, 176, 188), (205, 202, 196)
        imgs = []
        hs = []
        for v in range(3):
            W, H = 1211 * s, 908 * s
            im, hi = Image.new('RGB', (W, H), white), Image.new('L', (W, H), 128)
            d, g = ImageDraw.Draw(im), ImageDraw.Draw(hi)
            S = lambda p: [(x * s, y * s) for x, y in p]
            mx = (lambda p: p) if v == 0 else (lambda p: [(1155 - (x - 58) / 1107 * 1103, y - 3) for x, y in p])

            def stitch(p, two=0):
                from cloth import curve
                p = np.array(p, float)
                q = curve(*p, n=10) if len(p) > 2 else p
                for o in ([0] if not two else [0, two]):
                    r = q + [0, o]
                    L = np.r_[0, np.cumsum(np.hypot(*np.diff(r, axis=0).T))]
                    for t in np.arange(0, L[-1], 7.5):
                        a = [(np.interp(e, L, r[:, 0]) * s, np.interp(e, L, r[:, 1]) * s) for e in (t, t + 4.8)]
                        d.line(a, fill=(176, 173, 168), width=3)
                        g.line(a, fill=95, width=3)

            def panel(p, col, up=150):
                d.polygon(S(p), fill=col)
                g.polygon(S(p), fill=up)
                d.line(S(p + p[:1]), fill=tuple(int(k * .8) for k in col), width=3)
            if v < 2:
                panel(mx([(690, 352), (745, 372), (800, 470), (812, 570), (1175, 545), (1175, 470), (1075, 440), (1010, 505), (930, 520), (880, 480), (800, 400)]), suede, 138)
                panel(mx([(560, 280), (470, 285), (455, 330), (520, 352), (640, 385), (760, 420), (880, 448), (965, 440), (965, 400), (700, 300)]), white, 158)
                stitch(mx([(470, 340), (560, 368), (700, 408), (860, 446), (950, 440)]), -7)
                panel(mx([(560, 366), (648, 390), (560, 572), (450, 566)]), white, 160)
                for k in range(4):
                    stitch(mx([(566 + k * 24, 372 + k * 6), (462 + k * 28, 562)]))
                stitch(mx([(690, 400), (770, 470), (795, 565)]), 0)
                stitch(mx([(700, 396), (781, 470), (806, 565)]), 0)
                stitch(mx([(1010, 520), (1060, 480), (1130, 470)]), 7)
                stitch(mx([(440, 350), (400, 400), (330, 440), (318, 560)]))
                panel(mx([(60, 262), (160, 285), (215, 352), (150, 372), (60, 368)]), white, 150)
                stitch(mx([(70, 362), (150, 365), (205, 348)]), -6)
                # gum sole with its ribbed foxing
                yj = mx([(x, y) for x, y in TOK['joint']])
                d.polygon(S(yj + mx([(1200, 700), (30, 700)])), fill=(208, 143, 52))
                g.polygon(S(yj + mx([(1200, 700), (30, 700)])), fill=128)
                xs = np.arange(50, 1170, 9)
                jy = np.interp(xs, [p[0] for p in sorted(yj)], [p[1] for p in sorted(yj)])
                for i, (a, b) in enumerate(zip(xs, jy)):
                    q = [(a * s, (b + 4) * s), ((a + 6) * s, (b + 16) * s)]
                    d.line(q, fill=(176, 114, 34), width=4)
                    g.line(q, fill=90, width=4)
                for a in (20,):
                    d.line(S([(p[0], p[1] + a) for p in yj]), fill=(180, 118, 38), width=4)
            else:
                # toe: suede bumper with a strip running up to the laces, leather windows either side
                x0 = 450
                panel([(290, 560), (330, 545), (372, 640), (395, 700), (430, 725), (432, 690), (418, 660), (478, 660), (470, 690), (474, 725), (505, 700), (530, 640), (560, 545), (600, 560), (600, 860), (290, 860)], suede, 138)
                panel([(385, 300), (425, 320), (430, 650), (482, 650), (488, 320), (530, 300), (545, 380), (528, 560), (515, 640), (480, 682), (420, 682), (386, 640), (372, 560), (362, 380)], white, 158)
                stitch([(370, 390), (380, 560), (394, 634), (424, 674), (478, 674), (508, 634), (520, 560), (536, 390)])
                stitch([(345, 560), (382, 650), (405, 712), (432, 738)], 6)
                stitch([(555, 560), (520, 650), (497, 712), (472, 738)], 6)
            im = im.resize((1211, 908), Image.LANCZOS)
            imgs.append(np.asarray(im, np.float32))
            hs.append(np.asarray(hi.resize((1211, 908), Image.LANCZOS), np.float32))
        self.gat_views_h = hs
        rng = np.random.default_rng(8)
        out = []
        for im in imgs:
            su = np.exp(-((im - np.array(suede)) ** 2).sum(2) / 500)
            im = im + (gaussian_filter(rng.normal(size=im.shape[:2]), .9) * (26 * su + 3) + gaussian_filter(rng.normal(size=im.shape[:2]), 14) * 60 * (su * .8 + .3))[..., None]
            out.append(im)
        self.gat_h = 0
        return out

    # ------------------------------------------------------------ output

    def write(self):
        V, F = self.V.copy(), self.F
        # shared normals across the loop joins
        key = np.round(V, 6)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.ravel()
        W = np.zeros((inv.max() + 1, 3))
        W[inv] = V
        T = inv[F]
        ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])
        T, F = T[ok], F[ok]
        N = vertex_normals(W, T)
        ao = occlusion(W, N, T, n=80, bias=.003)[inv]
        N = N[inv]
        V[:, 1] -= .08
        lo, hi = V.min(0), V.max(0)
        q = np.round((V - lo) / (hi - lo) * 65535).astype('<u2')
        blob = b''.join([q.tobytes(), np.round(self.UV * 65535).clip(0, 65535).astype('<u2').tobytes(), np.c_[np.round(N * 127), np.round(ao * 127)].astype('i1').tobytes(), F.astype('<u2').tobytes()])
        head = dict(n=len(V), t=len(F), lo=lo.round(5).tolist(), hi=hi.round(5).tolist(), size=1, rigid=True, tongue=[self.tongue_at, self.tongue_end, (TO[0] + TO[2] / 2) / AW])
        (OUT / f'{self.id}.js').write_text(f'(window.WEAR = window.WEAR || {{}}).{self.id} = {{ ...{json.dumps(head)}, data: "{base64.b64encode(blob).decode()}" }};\n')
        Image.fromarray(self.rgb.astype(np.uint8)).save(OUT / f'{self.id}.webp', quality=88, method=4)
        g = self.h
        dx, dy = np.gradient(g, axis=1), np.gradient(g, axis=0)
        n = np.stack([-dx * 2, dy * 2, np.ones_like(g)], 2)
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        Image.fromarray(((n * .5 + .5) * 255).round().astype(np.uint8)).save(OUT / f'{self.id}_n.webp', quality=88, method=4)
        # packed occlusion / roughness / metalness
        c = self.rgb
        l, sat = c.mean(2), c.max(2) - c.min(2)
        rough, metal = np.full(l.shape, .88), np.zeros(l.shape)
        if self.id == 'gel':
            y = slice(UP[1], UP[1] + UP[3])
            cool = np.clip((14 - (c[..., 0] - c[..., 2])) / 8, 0, 1) * np.clip((228 - l) / 25, 0, 1)
            cool = gaussian_filter(cool, 1.2)
            m = np.zeros_like(l)
            m[y] = cool[y]
            rough, metal = .85 - .5 * m, m * .75
        if self.id == 'gat':
            y = slice(UP[1], UP[1] + UP[3])
            w = np.clip((l - 205) / 20, 0, 1)
            m = np.zeros_like(l)
            m[y] = gaussian_filter(w, 1)[y]
            rough = .92 - .42 * m
        y = slice(SO[1], SO[1] + SO[3])
        rough[y] = .6
        Image.fromarray((np.stack([np.ones_like(l), rough, metal], 2) * 255).astype(np.uint8)).save(OUT / f'{self.id}_orm.webp', quality=80, method=4)
        np.savez(f'/tmp/g/{self.id}.npz', X=W, T=T)
        print(self.id, len(V), 'verts', len(F), 'tris', 'ao', ao.mean().round(2))


if __name__ == '__main__':
    for a in sys.argv[1:]:
        s = Shoe(a, {'tokuten': TOK, 'gel': GEL, 'gat': gat()}[a])
        s.bake()
        s.write()
