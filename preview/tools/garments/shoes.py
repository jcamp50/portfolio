"""Right shoes built from two traced outlines (side and top view), with the product photos projected onto them.

python shoes.py tokuten gel gat nb penny clog   ->  standin/wear/<id>.js, <id>.webp, <id>_n.webp, <id>_orm.webp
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


def even(p):
    """A patch of material with its shading taken out."""
    b = np.stack([gaussian_filter(p[..., k], 14, mode='nearest') for k in range(3)], 2)
    return p / np.maximum(b, 1) * p.mean((0, 1))


def tile(p, h, w):
    """Fill an area with a patch, turned over at each join."""
    q = np.concatenate([np.concatenate([p, p[:, ::-1]], 1), np.concatenate([p[::-1], p[::-1, ::-1]], 1)], 0)
    return np.tile(q, (h // q.shape[0] + 1, w // q.shape[1] + 1, 1))[:h, :w].astype(np.float32)


def clean(im, white=246):
    """Push the shoe's colours out over the white background around it."""
    from scipy.ndimage import label
    lb, _ = label(im.min(2) > white)
    e = np.unique(np.r_[lb[2], lb[-3], lb[:, 2], lb[:, -3]])
    bg = np.isin(lb, e[e > 0])
    bg = np.asarray(Image.fromarray((bg * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
    w = (~bg).astype(np.float32)
    for s in (2, 6, 18, 60):
        k = gaussian_filter(w, s)
        b = np.stack([gaussian_filter(im[..., n] * w, s) for n in range(3)], 2) / np.maximum(k, 1e-4)[..., None]
        go = bg & (k > .03)
        im = np.where(go[..., None], b, im)
        bg = bg & ~go
    return im


def gat():
    d = dict(TOK, side=None, top=None, tongue=(268, 640, .02), lace=(236, 235, 230), lacew=(.0028, .0014), lining=(168, 158, 146), sole=(206, 142, 52), tong=(234, 232, 226), label=None, insole=None)
    d['open'] = [(x, y + 6) for x, y in d['open']]
    return d


# no straight-on top photo either: the suede and mesh are drawn there, on the outline of the other runner
NB = dict(GEL, side=('2/nb_out.jpg', '2/nb_in.jpg'), top=None, back='2/nb_back.jpg', bx=793, by=788, bk=.000272, sx=(18, 1194), sy=745, inx=(1082, 129), iny=776,
    bottom=[(18, 688), (60, 716), (110, 732), (200, 740), (420, 741), (470, 726), (530, 722), (600, 738), (720, 745), (850, 742), (950, 727), (1080, 688), (1194, 590)],
    joint=[(18, 580), (60, 577), (120, 581), (220, 590), (340, 604), (450, 624), (600, 649), (720, 654), (850, 653), (950, 650), (1040, 632), (1130, 602), (1194, 560)],
    open=[(100, 262), (150, 252), (185, 262), (230, 330), (275, 356), (315, 362), (360, 340), (400, 290), (435, 256), (480, 249), (560, 272), (640, 318), (760, 396), (900, 452)],
    tongue=(262, 604, .036), wide=.0285, laces=[(p, .8) for p in (384, 424, 464, 506, 548, 578)], lace=(136, 138, 142), lacew=(.0041, .0013), lining=(204, 204, 200), tong=(106, 114, 115), sole=(40, 39, 38), label=None, insole=None, bedc=(206, 178, 104), flare=.0035,
    # corners of the badges on the side photos: top left, top right, bottom right, bottom left; the left shoe turns them back to read properly
    decals=[(0, [(530, 362), (665, 406), (578, 521), (438, 476)], .07, (1624, 818, 206, 146)), (1, [(549, 502), (657, 464), (730, 559), (618, 595)], .07, (1836, 818, 206, 146)), (0, [(166, 414), (246, 426), (243, 449), (164, 437)], 0, (1624, 970, 206, 50))])
NB['pairs'] = [(a, (b[0], b[1] - max(0, b[1] - 440) * .11)) for a, b in GEL['pairs']]  # the lacing ends higher up than on the other runner
# J is the sole's edge and O the edge of the opening, both on the top photo, then how high the opening is on the side photo
ring = lambda rows: dict(pairs=[(a, b) for a, b, _ in rows], openy=[y for *_, y in rows])
PENNY = dict(ring([((476, 64), (476, 74), 392), ((430, 80), (441, 100), 396), ((395, 120), (422, 145), 408), ((376, 186), (408, 190), 420), ((367, 264), (391, 264), 443), ((353, 365), (376, 350), 471), ((332, 436), (370, 412), 487),
    ((320, 529), (376, 434), 455), ((322, 592), (392, 436), 420), ((336, 654), (410, 434), 396), ((355, 716), (430, 432), 378), ((390, 787), (450, 431), 367), ((430, 841), (462, 431), 363), ((472, 865), (474, 431), 361), ((515, 853), (488, 431), 363),
    ((554, 810), (502, 432), 368), ((582, 732), (520, 434), 378), ((597, 638), (540, 438), 398), ((593, 568), (558, 443), 425), ((582, 506), (570, 440), 458), ((576, 420), (571, 412), 487), ((574, 303), (566, 300), 456), ((575, 202), (555, 190), 420), ((562, 116), (533, 118), 402), ((523, 73), (502, 80), 393)]),
    side=('2/lo_out.jpg', '2/lo_out.jpg'), top='2/lo_top.jpg', sx=(93, 1120), sy=738, inx=(93, 1120), iny=738, ty=(60, 865), tx=473,
    bottom=[(93, 731), (200, 736), (392, 737), (402, 720), (412, 694), (500, 705), (600, 727), (700, 737), (800, 735), (900, 721), (1000, 700), (1060, 684), (1120, 664)],
    joint=[(93, 625), (200, 629), (300, 634), (400, 642), (500, 656), (600, 676), (700, 684), (800, 681), (900, 668), (1000, 648), (1090, 628), (1120, 624)],
    open=[(93, 392), (130, 392), (200, 405), (300, 432), (400, 455), (500, 478), (590, 492)],
    ridge=[(560, 340), (600, 361), (658, 414), (712, 456), (771, 496), (819, 525), (894, 542), (980, 549), (1081, 549), (1100, 580), (1120, 624)], box=2.7, inset=.0062, flare=.0005, pad=.0016,
    tongue=None, laces=[], eyelet=(383, 570), lace=(60, 20, 18), lacew=(.003, .001), lining=(66, 34, 28), sole=(26, 25, 25), tong=(58, 30, 26), label=None, insole=(384, 80, 566, 436), relief=.055)
up = lambda rows: [((ax, 1310 - ay), (bx, 1310 - by), y) for (ax, ay), (bx, by), y in rows]
CLOG = dict(ring(up([((480, 1243), (480, 1224), 490), ((400, 1228), (410, 1210), 490), ((345, 1150), (358, 1138), 490), ((310, 1050), (326, 1044), 489), ((262, 920), (290, 930), 447), ((225, 760), (270, 800), 356), ((205, 640), (272, 700), 342),
    ((190, 540), (285, 655), 328), ((175, 420), (310, 640), 316), ((190, 300), (335, 635), 306), ((235, 200), (365, 632), 300), ((300, 120), (390, 630), 297), ((390, 78), (408, 630), 296), ((480, 67), (425, 630), 296), ((540, 85), (440, 630), 297),
    ((590, 140), (460, 632), 300), ((612, 230), (485, 636), 306), ((620, 330), (505, 642), 316), ((622, 450), (525, 655), 330), ((625, 600), (545, 690), 344), ((632, 750), (568, 780), 356), ((634, 900), (585, 920), 440), ((630, 1040), (606, 1044), 489), ((612, 1130), (594, 1135), 490), ((560, 1212), (546, 1200), 490)])),
    side=('2/bk_out.jpg', '2/bk_out.jpg'), top='2/e00.png', sx=(60, 1149), sy=661, inx=(60, 1149), iny=661, ty=(65, 1244), tx=425,
    bottom=[(60, 622), (110, 640), (200, 646), (350, 653), (600, 661), (800, 657), (1000, 632), (1100, 614), (1149, 600)],
    joint=[(60, 584), (200, 600), (300, 611), (500, 617), (700, 617), (900, 608), (1000, 600), (1100, 580), (1149, 561)],
    open=[(60, 490), (250, 490), (286, 479), (350, 447), (436, 364), (479, 350), (600, 345)], bed=[(60, 512), (120, 520), (250, 528), (400, 520), (600, 545), (900, 572), (1149, 552)],
    ridge=[(560, 270), (619, 296), (665, 326), (722, 369), (765, 401), (808, 426), (865, 437), (965, 441), (1051, 446), (1108, 470), (1135, 505), (1149, 561)], box=2.5, inset=.003, flare=.0012, pad=.0016,
    tongue=None, laces=[], eyelet=(272, 545), lace=(92, 90, 96), lacew=(.003, .001), lining=(84, 81, 88), sole=(34, 34, 35), tong=(90, 88, 94), label=None, insole=(255, 70, 615, 640), relief=.012)
SV = (1836, 970, 100, 50)  # reflective silver
ST, ME = (1624, 816, 320, 208), (1952, 816, 90, 208)  # strap leather and bare metal


prof_ = lambda s, p: PchipInterpolator(s.zs([q[0] for q in p]), [(s.c['sy'] - q[1]) * s.k for q in p])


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
        if c.get('openy'):  # many outline points share few opening points, so go round the opening without overshooting
            around = lambda q: PchipInterpolator(np.arange(-3, len(q) + 4), np.concatenate([q[-3:], q, q[:4]]))(t)
            O = around(O2)
        ctr = np.array([0, 0])
        d = np.gradient(J, axis=0)
        N = np.c_[-d[:, 1], d[:, 0]]
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        if (N * (J - J.mean(0))).sum() < 0:
            N = -N
        self.J, self.O, self.N, self.t = J, O, N, L[-1] * np.linspace(0, 1, n + 1)
        yj, yo = self.clampz(self.joint, J[:, 1]), self.clampz(self.open, O[:, 1])
        if c.get('openy'):
            yo = around((c['sy'] - np.array(c['openy'], float)) * self.k)
        Ji = J - N * c.get('inset', .0022)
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
        if c.get('ridge'):  # the front of a slip-on is one domed piece: its height follows the side photo's outline, rounded off across the foot
            rd = PchipInterpolator(self.zs([q[0] for q in c['ridge']]), [(c['sy'] - q[1]) * self.k for q in c['ridge']])
            half = lambda q, z: np.interp(z, *q[np.argsort(q[:, 0])].T)
            i, j = int(np.argmin(J[:, 1])), int(np.argmax(J[:, 1]))
            i = 0 if i > n - 6 or i < 6 else i
            sa, sb = Ji[i:j + 1][:, ::-1], Ji[j:][:, ::-1]
            f = np.linspace(0, 1, m)[:, None]
            f = f ** 1.8
            px, pz = Ji[:, 0] - dxz[:, 0] * f, Ji[:, 1] - dxz[:, 1] * f
            ax, bx = half(sa, pz), half(sb, pz)
            cx, hw = (ax + bx) / 2, np.maximum(abs(bx - ax) / 2, .004)
            q = c['box']
            y0 = self.clampz(self.joint, pz)
            tall = np.maximum(self.clampz(rd, pz) - y0, 0)
            y = y0 + tall * (1 - np.clip(abs(px - cx) / hw, 0, 1) ** q) ** (1 / q)
            y[0] = yj - .003
            y += (yo - y[-1]) * np.clip((f - .45) / .55, 0, 1) ** 2
            w = np.clip((reach - .03) / .03, 0, 1)
            w = (w * w * (3 - 2 * w))[None, :, None]
            upper = upper * (1 - w) + np.stack([px, y, pz], 2) * w
        self.upper = upper
        self.grid(upper, UP)
        # collar roll and lining, down to the insole
        collar = 1 - np.clip((O[:, 1] - (Z0 + LEN * .36)) / (LEN * .06), 0, 1)
        inw = O.mean(0) - O
        inw = -N * 1.0
        pad = c['pad'] + collar * 0 if c.get('pad') else .0045 * collar + .0012
        rows = [p3]
        for dn, up in ((.25, .55), (1., .8), (1.8, .4), (2.1, -.6)):
            rows.append(np.c_[O[:, 0] + inw[:, 0] * pad * dn, yo + pad * up, O[:, 1] + inw[:, 1] * pad * dn])
        yi = self.clampz(prof_(self, c['bed']), O[:, 1]) if c.get('bed') else self.clampz(self.joint, O[:, 1]) + .004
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
        self.tongue_at = self.tongue_end = self.n
        lat, med = self.edge()
        if c['tongue']:
            ta, tb, rise = c['tongue']
            zz = np.linspace(tb, ta, 26)
            tg = []
            for i, py in enumerate(zz):
                z = Z0 + (py - c['ty'][0]) * self.kt
                f = i / 25
                a_, b_ = lat(z), med(z)
                g = np.clip((f - .72) / .28, 0, 1)
                w0, w1 = a_ - .006, b_ + .006
                mid, hw = (w0 + w1) / 2, (w1 - w0) / 2
                hw = min(hw, .026) * (1 - .12 * g) * (1 - .35 * max(0, g - .85) / .15) if not c.get('wide') else min(hw + g * .004, c['wide'])
                x = np.linspace(-1, 1, 13)
                y = self.clampz(self.open, z) - .0025 + (1 - x ** 2) * (.0045 + .002 * f) + rise * g ** 1.3 - .004 * (abs(x) ** 3)
                tg.append(np.c_[mid + x * hw, y, np.full(13, z) - g * .012 * 0 + (1 - x ** 2) * .003 * g])
            tg = np.array(tg)
            self.tongue_at = self.n
            if c.get('wide'):  # cut by hand from one flat piece of leather: ragged at the top, and drawn lengthwise on the sheet
                rng = np.random.default_rng(5)
                d = tg[-1] - tg[-2]
                tg[-1] += d / np.linalg.norm(d, axis=1, keepdims=True) * rng.uniform(-.0022, .0016, 13)[:, None]
                L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(tg[:, 6], axis=0), axis=1))]
                self.tl = L[-1]
                self.grid(tg, TO, uv=np.meshgrid(np.linspace(0, 1, 13), L / L[-1])[::-1])
            else:
                self.grid(tg, TO)
            back = tg - [0, .0045, .0035]
            self.grid(np.concatenate([tg[-1:], back[:9:-1]]), LA, uv=np.meshgrid(np.linspace(.4, .6, 13), np.linspace(.1, .9, 1 + len(back[:9:-1]))))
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
        if self.id == 'clog':
            self.strap()
        if self.id == 'nb':
            self.bow(lat, med)
            self.badges()
        self.V, self.UV, self.F = np.vstack(self.V), np.vstack(self.UV), np.vstack(self.F)

    def cord(self, C, w, th, U=None):
        """A flat braided cord along the points C."""
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        S = np.cross(T, [0, 1, 0] if U is None else U)
        S /= np.linalg.norm(S, axis=1, keepdims=True)
        N = np.cross(S, T)
        an = np.linspace(0, 2 * np.pi, 9)
        taper = np.r_[.3, np.ones(len(C) - 2), .3][:, None, None]
        self.grid(C[:, None] + (S[:, None] * (np.cos(an) * w)[None, :, None] + N[:, None] * (np.sin(an) * th)[None, :, None]) * taper, LA, uv=np.meshgrid(np.linspace(.85, .97, 9), np.linspace(.1, .9, len(C))), flip=True)

    def bow(self, lat, med):
        """The tied bow on the top lace, and the small silver clip on the lace below it."""
        c = self.c
        w, th = c['lacew']
        z0 = Z0 + (c['laces'][0][0] + 12 - c['ty'][0]) * self.kt
        x0 = (lat(z0) + med(z0)) / 2
        y = lambda z: self.clampz(self.open, z)
        from scipy.spatial import cKDTree
        A = self.upper.reshape(-1, 3)
        tr = cKDTree(A[:, [0, 2]])

        def lay(p, gap):  # (across, along, height above the shoe), resting on whatever is beneath
            q = CubicSpline(np.arange(len(p)), np.array(p, float))(np.linspace(0, len(p) - 1, 26))
            x, z = x0 + q[:, 0], z0 + q[:, 1]
            d, i = tr.query(np.c_[x, z], 4)
            i = np.where(d < .006, i, i[:, :1])
            under = np.where((x > lat(z)) & (x < med(z)), y(z) + .0035, A[i, 1].max(1))
            under = gaussian_filter(np.minimum(under, y(z) + .004), 2, mode='nearest')
            return np.c_[x, under + gap + q[:, 2], z]
        for g in (-1, 1):
            self.cord(lay([(0, 0, .004), (g * .013, -.005, .0075), (g * .027, -.001, .005), (g * .034, .008, .002), (g * .028, .013, .0015), (g * .014, .008, .003), (0, .001, .003)], .002), w * .85, th)
            self.cord(lay([(0, .001, .003), (g * .008, .012, .0035), (g * .017, .026, .002), (g * .021, .041, .0015)], .002), w * .85, th)
        k = np.linspace(-1, 1, 7)
        self.cord(np.c_[x0 + k * .0012, y(z0) + .0075 + .004 * (1 - k ** 2), z0 + k * .0062], w * 1.05, th * 1.5)
        z = Z0 + (c['laces'][2][0] + 15 - c['ty'][0]) * self.kt
        x = (lat(z) + med(z)) / 2 + np.linspace(-1, 1, 5)[None] * .0052
        zz = z + np.array([-1, -.94, .94, 1])[:, None] * .0058
        up_ = np.array([0, .0016, .0016, 0])[:, None]
        self.grid(np.stack(np.broadcast_arrays(x, y(zz) + .0066 + up_, zz), 2), SV, flip=True)

    def badges(self):
        """Raised badges: patches laid over the side of the shoe, with the photo's badge on them."""
        c = self.c
        from scipy.interpolate import LinearNDInterpolator
        N = np.cross(np.gradient(self.upper, axis=1), np.gradient(self.upper, axis=0))
        if (N[10, :, 0] * self.upper[10, :, 0]).sum() < 0:
            N = -N
        N = (N / (np.linalg.norm(N, axis=2, keepdims=True) + 1e-12)).reshape(-1, 3)
        A = self.upper.reshape(-1, 3)
        self.flips = []
        for v, q, m, rect in c['decals']:
            q = np.array(q, float)
            a, b = np.meshgrid(np.r_[-m, np.linspace(0, 1, 8), 1 + m], np.r_[-m, np.linspace(0, 1, 7), 1 + m])
            P = (q[0] * ((1 - a) * (1 - b))[..., None] + q[1] * (a * (1 - b))[..., None] + q[2] * (a * b)[..., None] + q[3] * ((1 - a) * b)[..., None])
            sx, sy, g = (c['sx'], c['sy'], -1) if v == 0 else (c['inx'], c['iny'], 1)
            k = LEN / abs(sx[1] - sx[0])
            z, h = Z0 + (P[..., 0] - sx[0]) / (sx[1] - sx[0]) * LEN, (sy - P[..., 1]) * k
            on = (A[:, 0] * g > .012) & (N[:, 0] * g > .1)
            f = LinearNDInterpolator(A[on][:, [2, 1]], np.c_[A[on][:, 0], N[on]])
            r = f(z, h)
            assert not np.isnan(r).any(), 'badge hangs off the shoe'
            edge = np.minimum(np.minimum(a + m, 1 + m - a), np.minimum(b + m, 1 + m - b)) > 1e-6
            X = np.stack([r[..., 0], h, z], 2) + r[..., 1:] * np.where(edge, .0011, .0002)[..., None]
            x, y, w, hh = rect
            at = self.n
            self.grid(X, rect, uv=((a + m) / (1 + 2 * m), (b + m) / (1 + 2 * m)), flip=True)
            self.flips.append((at, self.n, (x + w / 2) / AW))

    def slab(self, C, W, U, th, rect, uv, flip=False):
        """A strap with thickness: centre line C, half width vectors W, up vectors U."""
        k = np.array([(-1, 0), (-1, .75), (-.93, 1), (-.5, 1.04), (0, 1.06), (.5, 1.04), (.93, 1), (1, .75), (1, 0)])
        P = C[:, None] + W[:, None] * k[None, :, :1] + U[:, None] * th * k[None, :, 1:]
        P = np.concatenate([C[:1, None] + W[:1, None] * k[None, :, :1], P, C[-1:, None] + W[-1:, None] * k[None, :, :1]])
        v = np.r_[0, np.linspace(.02, .98, len(C)), 1]
        self.grid(P, rect, uv=np.meshgrid(uv[0] + (uv[1] - uv[0]) * (k[:, 0] + 1) / 2, uv[2] + (uv[3] - uv[2]) * v), flip=flip)

    def strap(self):
        """The clog's strap over the instep, its buckle and rivet, and the tab that lies on top."""
        c, A = self.c, self.upper.reshape(-1, 3)
        N = np.cross(np.gradient(self.upper, axis=1), np.gradient(self.upper, axis=0))
        if (N[10, :, 0] * self.upper[10, :, 0]).sum() < 0:
            N = -N
        N = (N / (np.linalg.norm(N, axis=2, keepdims=True) + 1e-12)).reshape(-1, 3)
        z = lambda x: Z0 + (x - c['sx'][0]) / (c['sx'][1] - c['sx'][0]) * LEN
        h = lambda y: (c['sy'] - y) * self.k
        side = lambda x, y, g: A[np.argmin(np.hypot(A[:, 2] - z(x), A[:, 1] - h(y)) + (A[:, 0] * g < 0) * 9)]
        ridge = prof_(self, c['ridge'])
        mid = lambda x: np.array([(480 - c['tx'] - 72) * self.kt, float(ridge(z(x))), z(x)])
        key = [side(372, 540, -1), side(430, 500, -1), side(500, 440, -1), side(590, 370, -1), mid(664), side(590, 372, 1), side(520, 420, 1), side(470, 462, 1)]
        key = np.array(key)
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(key, axis=0), axis=1))]
        C = CubicSpline(t, key)(np.linspace(0, t[-1], 90))
        from scipy.spatial import cKDTree
        tr = cKDTree(A)
        for _ in range(3):
            d, i = tr.query(C, 6)
            w = 1 / (d + 1e-4)
            w = (w / w.sum(1, keepdims=True))[..., None]
            C = (A[i] * w).sum(1)
            C[1:-1] = gaussian_filter(C, (3, 0), mode='nearest')[1:-1]
        U = gaussian_filter((N[i] * w).sum(1), (4, 0), mode='nearest')
        T = np.gradient(C, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        U -= T * (U * T).sum(1, keepdims=True)
        U /= np.linalg.norm(U, axis=1, keepdims=True)
        S = np.cross(U, T)
        # keep both edges clear of the domed leather
        lift = np.zeros(len(C))
        for g in (-1, -.5, 0, .5, 1):
            p = C + S * .0125 * g
            d, j = tr.query(p + U * .002)
            lift = np.maximum(lift, ((A[j] - p) * U).sum(1).clip(0, .005))
        C = C + U * (gaussian_filter(lift, 3)[:, None] + .0004)
        s = np.linspace(0, 1, len(C))
        wide = .0125 * np.minimum(1, np.sqrt(np.clip(1 - np.maximum(1 - np.minimum(s, 1 - s) * t[-1] / .012, 0) ** 2, .02, 1)))
        self.slab(C, S * wide[:, None], U, .0026, ST, (0, 1, 0, .7), flip=True)
        at = lambda f: int(f * (len(C) - 1))

        def bar(a, b, up, r=.0016):
            d = (b - a) / np.linalg.norm(b - a)
            v = np.cross(up, d)
            an = np.linspace(0, 2 * np.pi, 9)
            ring_ = v[None] * np.cos(an)[:, None] * r + up[None] * np.sin(an)[:, None] * r * .8
            self.grid(np.array([a - d * r * .6 + ring_ * .4, a + ring_, b + ring_, b + d * r * .6 + ring_ * .4]), ME, uv=np.meshgrid(np.linspace(.1, .9, 9), np.linspace(.1, .9, 4)), flip=False)
        i, j = np.searchsorted(t[-1] * s, [.0165, .0385])
        q = lambda i, g, e=0: C[i] + S[i] * .0162 * g + U[i] * (.0042 + e)
        um = U[(i + j) // 2]
        cs = [q(i, -1), q(i, 1), q(j, 1), q(j, -1)]
        for a, b in zip(cs, cs[1:] + cs[:1]):
            bar(a, b, um, .0021)
        bar((q(i, 0) + q(j, 0)) / 2 - S[i] * .0005 - T[i] * .003, q(j, 0, .001), um, .0011)
        # rivet on the inner side: a low dome
        k = at(1) - 11
        r = np.array([(.0066, 0), (.0066, .0012), (.0052, .0022), (.0028, .0026), (.0001, .0027)])
        an = np.linspace(0, 2 * np.pi, 25)
        base = C[k] + U[k] * .0026
        P = base + np.array([S[k] * np.cos(a) + T[k] * np.sin(a) for a in an])[None] * r[:, :1, None] + U[k] * r[:, 1:, None]
        self.grid(P, ME, uv=np.meshgrid(np.linspace(.1, .9, 25), np.linspace(.1, .9, 5)), flip=True)
        # the tab, open at the back
        pts = np.array([(760, 398), (722, 366), (690, 340), (655, 312), (622, 291), (592, 271), (562, 253), (540, 243)], float)
        P = np.c_[np.full(8, key[4][0]), h(pts[:, 1]), z(pts[:, 0])]
        P = CubicSpline(np.arange(8), P)(np.linspace(0, 7, 40))
        T = np.gradient(P, axis=0)
        T /= np.linalg.norm(T, axis=1, keepdims=True)
        U = np.cross(T, [1., 0, 0])
        U *= np.sign(U[:, 1:2])
        f = np.linspace(0, 1, 40)
        hw = .0215 + .0065 * np.clip((f - .35) / .4, 0, 1)
        hw *= np.sqrt(np.clip(1 - np.clip((f - .9) / .1, 0, 1) ** 2 * .45, 0, 1))
        P = P + U * (.0036 * np.clip(f / .3, 0, 1))[:, None]
        X = np.array([1., 0, 0]) * hw[:, None]
        k = np.linspace(-1, 1, 15)
        top = P[:, None] + X[:, None] * k[None, :, None] + U[:, None] * .0024 - np.array([0, 1., 0]) * (.009 * hw / .028)[:, None, None] * (abs(k) ** 2.4)[None, :, None]
        bot = top - U[:, None] * .003
        loop_ = np.concatenate([top, bot[:, ::-1], top[:, :1]], 1)
        self.grid(loop_, ST, uv=np.meshgrid(np.linspace(0, 1, loop_.shape[1]), np.linspace(.3, 1, 40)), flip=False)
        self.grid(np.stack([top[-1], bot[-1]]), ST, uv=np.meshgrid(np.linspace(0, 1, 15), [.5, .52]), flip=False)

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
            b = sample(inn, c['inx'][0] + f * (c['inx'][1] - c['inx'][0]), c['iny'] - p[..., 1] / (LEN / abs(c['inx'][1] - c['inx'][0])))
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
            rgb[y:y + hh, x:x + w] = c.get('bedc', (214, 208, 196))
        x, y, w, hh = LA
        L = rgb[y:y + hh, x:x + w]
        L[:] = np.array(c['lining'], np.float32) + gaussian_filter(rng.normal(size=(hh, w)), .8)[..., None] * 10
        L[:, int(w * .36):int(w * .64)] = np.array(c['tong'], np.float32) * .92
        L[:, int(w * .66):int(w * .83)] = c['sole']
        yy, xx = np.mgrid[:hh, :w - int(w * .84)]
        braid = np.sin((xx + yy) * .9) * np.sin((xx - yy) * .9)
        L[:, int(w * .84):] = np.array(c['lace'], np.float32) * (1 + .16 * braid[..., None])
        if self.id == 'nb':  # a wide flat braid: two rows of slanting strands
            braid = np.sin(yy * 1.5 + abs(xx - (w * .07)) * 1.1)
            L[:, int(w * .84):] = np.array(c['lace'], np.float32) * (1 + .13 * braid[..., None])
        h[y:y + hh, x + int(w * .84):x + w] = braid * .25
        if self.id == 'nb':
            self.nb_sheet(rgb, h, views)
        if self.id == 'gat':
            h[:] += self.gat_h
        if self.id == 'clog':
            x, y, w, hh = ST
            rgb[y:y + hh, x:x + w] = tile(self.suede, hh, w)
            x, y, w, hh = ME
            rgb[y:y + hh, x:x + w] = (196, 196, 198)
        self.rgb = rgb.clip(0, 255)
        self.h = h

    def views(self):
        if self.id == 'gat':
            return self.draw_gat()
        if self.id == 'nb':
            return self.nb_views()
        if self.id == 'penny':
            return self.penny_views()
        if self.id == 'clog':
            return self.clog_views()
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

    def nb_views(self):
        self.back = clean(ref(self.c['back']))
        a, b = clean(ref(self.c['side'][0])), clean(ref(self.c['side'][1]))
        self.photos = [a * .84, b * .84]
        a[414:447, 164:248] = tile(a[424:440, 152:162], 33, 84) * .6 + a[424:440, 152:162].mean((0, 1)) * .4  # the model name goes on its own badge
        mesh = even(a[480:520, 720:800])
        rng = np.random.default_rng(3)
        W, H = 860, 840
        su = np.array([163, 162, 159], np.float32) * (1 + gaussian_filter(rng.normal(size=(H, W)), 1) * .24 + gaussian_filter(rng.normal(size=(H, W)), 3) * .2)[..., None]
        hx = np.sin(np.arange(W) * 1.5)[None] * np.sin(np.arange(H) * 1.5)[:, None]
        me = mesh.mean((0, 1)).mean() * np.array([.985, 1., 1.02]) + hx[..., None] * 13
        rough = lambda p, n=6, a=2.6: [(x + rng.normal() * a, y + rng.normal() * a) for i in range(len(p) - 1) for x, y in np.linspace(p[i], p[i + 1], n, endpoint=False)]

        def mask(p):
            im = Image.new('L', (W, H))
            ImageDraw.Draw(im).polygon(rough(p), fill=255)
            return np.asarray(im, np.float32)[..., None] / 255
        x_, y_ = np.meshgrid(np.arange(W), np.arange(H))
        d = abs(x_ - 428.)
        noise = lambda n, k: gaussian_filter(rng.normal(size=(H, W)), n) * n * k
        frayed = noise(1.6, 3.4) + noise(6, 9)
        smooth = np.array([182, 183, 185], np.float32) * (1 + gaussian_filter(rng.normal(size=(H, W)), 1.4) * .06)[..., None]
        t = me * 1.

        def lay(t, dist, col, raw=1, stitch=None):
            """Put a layer on top: dist is how far inside its edge a point is, in pixels."""
            e = dist + frayed * raw
            m = np.clip(e / 1.6 + .5, 0, 1)[..., None]
            shadow = np.clip(1 + e / 6, 0, 1) * (e < 0)
            t = t * (1 - .5 * shadow)[..., None]
            c_ = col * (1 + .1 * raw * np.exp(-((e - 2) / 2.2) ** 2))[..., None]
            if stitch:
                c_ = c_ * (1 - .42 * np.exp(-((e - stitch) / .9) ** 2) * ((y_ + x_ // 2) % 8 < 5))[..., None]
            return t * (1 - m) + c_ * m
        # two smooth strips run from the lacing out to the toe, with mesh between and beside them
        inner = np.interp(y_, [600, 650, 700, 760], [72, 85, 92, 104])
        outer = np.interp(y_, [600, 650, 700, 760], [118, 117, 126, 150])
        t = lay(t, np.minimum(np.minimum(d - inner, outer - d), y_ - 585.), smooth, 0, 5)
        # hairy suede round the toe
        rim = np.interp(d, [0, 40, 80, 110, 140], [762, 754, 722, 672, 610])
        t = lay(t, (y_ - rim) * .8, su * 1.02, 1, None)
        t = t * (1 - .3 * np.exp(-((y_ - rim - 17) / 1.2) ** 2) * ((x_ + y_) % 9 < 6))[..., None]
        # reflective tag under the end of the lacing
        tag = np.minimum(np.minimum(23 - d + (y_ < 622) * 3, (636 - y_) - d * .35), y_ - 560.)
        t = lay(t, tag, np.array([176, 183, 190], np.float32) * np.ones((H, W, 1)), 0)
        # suede along the laces, ending in a torn edge
        t = lay(t, np.minimum(np.where(y_ > 588, d - 19 - (y_ - 588) * .35, 99.), np.interp(d, [0, 30, 60, 100, 140], [612, 624, 618, 600, 585]) - y_), su, 1)
        cool = np.array([.975, .995, 1.02]) * .84
        for im, jn in ((a, (self.c['sx'], self.c['sy'])), (b, (self.c['inx'], self.c['iny']))):  # everything above the sole a touch cooler
            x = np.arange(im.shape[1])
            f = Z0 + (x - jn[0][0]) / (jn[0][1] - jn[0][0]) * LEN
            jy = jn[1] - self.clampz(self.joint, f) / (LEN / abs(jn[0][1] - jn[0][0]))
            m = np.clip((jy[None] - 2 - np.arange(im.shape[0])[:, None]) / 3, 0, 1)[..., None]
            im *= m * cool + (1 - m) * .86
        self.back = self.back * .84
        return [a, b, t * cool]

    def nb_sheet(self, rgb, h, views):
        """Tongue leather with its oval badge, the badges on the sides and the silver parts."""
        x, y, w, hh = TO
        mm = w / (self.tl * 1000)  # pixels per millimetre along the tongue
        k = 4
        col, hi = Image.new('RGB', (w * k, hh * k), self.c['tong']), Image.new('L', (w * k, hh * k), 128)
        d, g = ImageDraw.Draw(col), ImageDraw.Draw(hi)
        wide = hh / 57.
        S = lambda p: [((w - u * mm) * k, (hh / 2 + v * wide) * k) for u, v in p]  # millimetres from the top edge and from the middle

        def stitch(p):
            q = np.array(S(p), float)
            L = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
            for t in np.arange(0, L[-1], 2.5 * mm * k):
                e = [(np.interp(o, L, q[:, 0]), np.interp(o, L, q[:, 1])) for o in (t, t + 1.5 * mm * k)]
                d.line(e, fill=(186, 192, 192), width=int(.62 * mm * k))
                g.line(e, fill=175, width=int(.62 * mm * k))
        from cloth import curve
        for o in (0, 2.2):
            stitch([(11 + o, -28), (11 + o, 28)])
        stitch([tuple(v) for v in curve(*np.array([(17, -26), (27, -21), (37, -11), (40, 0), (37, 11), (27, 21), (17, 26)], float), n=14)])
        an = np.linspace(0, 2 * np.pi, 60)
        oval = lambda s_: S([(24 + 5.6 * s_ * np.cos(t), 11.5 * (1 + (s_ - 1) * .5) * np.sin(t)) for t in an])
        stitch([(24 + 7.6 * np.cos(t), 13.6 * np.sin(t)) for t in an])
        d.polygon(oval(1), fill=(96, 102, 101))
        d.polygon(oval(.88), fill=(168, 175, 178))
        g.polygon(oval(1), fill=90)
        g.polygon(oval(.88), fill=150)
        for q, e in ((-1.5, 7), (0, 8.5), (1.5, 7)):
            d.line(S([(24 + q, -e), (24 + q, e)]), fill=(140, 147, 150), width=int(.5 * mm * k))
        rng = np.random.default_rng(4)
        t = np.asarray(col.resize((w, hh), Image.LANCZOS), np.float32) * (1 + gaussian_filter(rng.normal(size=(hh, w)), .9) * .045 + gaussian_filter(rng.normal(size=(hh, w)), 9) * .35)[..., None]
        low = np.clip((np.arange(w) - (w - 54 * mm)) / 8, 0, 1)[None, :, None]  # under the laces the tongue is mesh
        yy, xx = np.mgrid[:hh, :w]
        t = t * low + np.array([112, 115, 118], np.float32) * (1 + .1 * np.sin(xx * 1.4) * np.sin(yy * 1.4))[..., None] * (1 - low)
        rgb[y:y + hh, x:x + w] = t
        h[y:y + hh, x:x + w] = (np.asarray(hi.resize((w, hh), Image.LANCZOS), np.float32) - 128) / 60
        for v, q, m, (x, y, w, hh) in self.c['decals']:
            q = np.array(q, float)
            a, b = np.meshgrid(np.linspace(-m, 1 + m, w - 4), np.linspace(-m, 1 + m, hh - 4))
            P = q[0] * ((1 - a) * (1 - b))[..., None] + q[1] * (a * (1 - b))[..., None] + q[2] * (a * b)[..., None] + q[3] * ((1 - a) * b)[..., None]
            c_ = np.pad(sample(self.photos[v], P[..., 0], P[..., 1]), ((2, 2), (2, 2), (0, 0)), mode='edge')
            rgb[y:y + hh, x:x + w] = c_
            l = c_.mean(2)
            h[y:y + hh, x:x + w] = (gaussian_filter(l, .8) - gaussian_filter(l, 7)).clip(-40, 40) * .02
        x, y, w, hh = SV
        rgb[y:y + hh, x:x + w] = (138, 144, 150)

    def penny_views(self):
        """Polished leather: keep seams, creases and stitches, and leave the shine in the photos to the real light."""
        out = []
        for f in (self.c['side'][0], self.c['top']):
            im = clean(ref(f), 238)
            l = im.mean(2)
            d = l - gaussian_filter(l, 9)
            line = np.clip(d / 70, -.5, .45) * np.clip(1 - abs(gaussian_filter(d, 2.5)) / 60, .25, 1)
            col = np.array([56, 15, 14], np.float32) * np.exp(line * 1.35)[..., None]
            if f == self.c['top']:
                y, x = np.mgrid[:im.shape[0], :im.shape[1]]
                mid = np.exp(-(((x - 462) / 62) ** 2 + ((y - 700) / 130) ** 2)) + .5 * np.exp(-(((x - 476) / 70) ** 2 + ((y - 510) / 60) ** 2))
                col *= (.78 + .55 * mid)[..., None]
                from cloth import curve
                can, k = Image.new('RGB', (im.shape[1] * 4, im.shape[0] * 4), (128, 128, 128)), 4
                d_ = ImageDraw.Draw(can)

                def crease(p, w=1.6, stitch=0, up_=1):
                    q = curve(*np.array(p, float), n=14)
                    for off, col_, wd in ((1.6 * up_, 205, w * 1.2), (0, 14, w)):
                        d_.line([(a * k, (b + off) * k) for a, b in q], fill=(col_,) * 3, width=int(wd * k), joint='curve')
                    if stitch:
                        L = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
                        for t in np.arange(0, L[-1], stitch):
                            e = [(np.interp(v, L, q[:, 0]) * k, np.interp(v, L, q[:, 1]) * k) for v in (t, t + stitch * .55)]
                            d_.line(e, fill=(190, 168, 150), width=6)
                crease([(355, 556), (366, 646), (389, 752), (422, 812), (465, 839), (508, 820), (540, 755), (557, 654), (561, 570)], 2.6, 7.5)
                crease([(368, 455), (412, 497), (469, 508), (525, 497), (572, 452)], 1.5)
                crease([(372, 465), (412, 503), (469, 514), (525, 503), (570, 461)], .1, 4)
                for p in ([(361, 545), (404, 588), (438, 592), (458, 580)], [(458, 580), (478, 596), (512, 596), (554, 566)]):
                    crease(p, 1.8)
                for p in ([(393, 515), (403, 535), (436, 542), (461, 566)], [(461, 566), (485, 549), (526, 538), (534, 519)]):
                    crease(p, 2.4)
                q = (np.asarray(can.resize((im.shape[1], im.shape[0]), Image.LANCZOS), np.float32) - 128) / 114
                col = np.where(q > 0, col + (np.array([150, 96, 84]) - col) * q * .75, col * (1 + q * .9))
                foot = (y < 437) & (abs(x - 474) < 100)
                col = np.where(foot[..., None], im, col)
                self.top_keep = im
            else:
                y, x = np.mgrid[:im.shape[0], :im.shape[1]]
                jy = np.interp(x[0], [p[0] for p in self.c['joint']], [p[1] for p in self.c['joint']])
                k = np.clip((jy - 3 - y) / 5, 0, 1)[..., None]
                shade = .7 + .45 * np.exp(-((x - 300) / 190.) ** 2 - ((y - 560) / 70.) ** 2) + .35 * np.exp(-((x - 860) / 170.) ** 2 - ((y - 610) / 60.) ** 2)
                sole = np.array([25, 24, 24], np.float32) * np.exp(np.clip(d / 60, -.6, .7))[..., None]
                col = col * shade[..., None] * k + sole * (1 - k)
            out.append(col)
        return [out[0], out[0], out[1]]

    def clog_views(self):
        """Plain suede and cork, taken from clean spots in the photos."""
        side, top = ref(self.c['side'][0]), ref(self.c['top'])
        su, cork = even(top[170:470, 270:560]), even(side[508:578, 70:180])
        su = np.array([90, 87, 94], np.float32) * (1 + (su / su.mean((0, 1)) - 1) * .6)
        self.suede = su
        H, W = side.shape[:2]
        y, x = np.mgrid[:H, :W]
        a = tile(su, H, W)
        jy = np.interp(x[0], [p[0] for p in self.c['joint']], [p[1] for p in self.c['joint']])
        edge_ = np.interp(y[:, 0], [440, 490, 600, 640], [330, 287, 194, 160])[:, None]
        k = np.clip((edge_ - x) / 2.5, 0, 1)[..., None]
        lip = np.clip((497 - y) / 2, 0, 1)[..., None]  # the lining is turned over the rim of the footbed
        a = a * (1 - k) + (tile(cork, H, W) * (1 - lip) + a * lip) * k
        a *= (1 - .45 * np.exp(-((x - edge_ + 3) / 3.) ** 2) * (y > 480))[..., None]
        s = np.clip((y - jy + 1) / 2, 0, 1)[..., None]
        blk = np.array([33, 33, 34], np.float32) * (1 + .1 * np.sin(y * 1.1))[..., None]
        a = a * (1 - s) + blk * s
        # the right shoe, turned round so that its toe points down
        t = top[::-1, ::-1]
        t = t[:, 1310 - 1117 - 182:]
        im = tile(su, *t.shape[:2])
        bed = t * .92
        y, x = np.mgrid[:t.shape[0], :t.shape[1]]
        q = np.clip((640 - y) / 6, 0, 1)[..., None]
        return [a, a, bed * q + im * (1 - q)]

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
        if getattr(self, 'flips', None):
            head['flips'] = self.flips
            head['tongue'] = [0, 0, 0]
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
        if self.id == 'penny':
            rough[UP[1]:UP[1] + UP[3]] = .2
            rough[y] = .42
        if self.id == 'clog':
            rough[:] = .95
            rough[y] = .8
            rough[ME[1]:ME[1] + ME[3], ME[0]:ME[0] + ME[2]] = .34
            metal[ME[1]:ME[1] + ME[3], ME[0]:ME[0] + ME[2]] = 1
        Image.fromarray((np.stack([np.ones_like(l), rough, metal], 2) * 255).astype(np.uint8)).save(OUT / f'{self.id}_orm.webp', quality=80, method=4)
        np.savez(f'/tmp/g/{self.id}.npz', X=W, T=T)
        print(self.id, len(V), 'verts', len(F), 'tris', 'ao', ao.mean().round(2))


if __name__ == '__main__':
    for a in sys.argv[1:]:
        s = Shoe(a, {'tokuten': TOK, 'gel': GEL, 'gat': gat(), 'nb': NB, 'penny': PENNY, 'clog': CLOG}[a])
        s.bake()
        s.write()
