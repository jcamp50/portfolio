"""Pictures for the set pieces: python textures.py [oak labels net balls]   ->  standin/set/*.webp"""
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

OUT = Path(__file__).resolve().parents[2] / 'standin' / 'set'
rng = np.random.default_rng(4)
FONT = '/usr/share/fonts/opentype/inter/InterDisplay-%s.otf'

# Where things sit on the shared label sheet, as (x, y, w, h) out of 1024 from the top left.
SHEET = dict(p45=(0, 0, 320, 320), p100=(320, 0, 320, 320), p25=(640, 0, 256, 256), p10=(640, 256, 192, 192), p5=(832, 256, 160, 160),
             spine0=(0, 330, 420, 44), spine1=(0, 378, 420, 44), spine2=(0, 426, 420, 44), pages=(0, 480, 512, 64), keys=(0, 560, 640, 260), badge=(440, 330, 180, 60), dial=(440, 400, 72, 72), cover=(660, 460, 300, 220), kb=(660, 700, 200, 110), ramp=(900, 0, 120, 250))


def cell(name, U):
    """uv 0..1 (v up) inside a named area of the label sheet."""
    x, y, w, h = SHEET[name]
    U = np.asarray(U, float)
    return np.stack([(x + 1 + U[..., 0] * (w - 2)) / 1024, 1 - (y + 1 + (1 - U[..., 1]) * (h - 2)) / 1024], -1)


def noise(shape, cells, seed=None):
    r = np.random.default_rng(seed) if seed is not None else rng
    g = r.random((cells[0] + 3, cells[1] + 3))
    y, x = np.linspace(1, cells[0] + 1, shape[0]), np.linspace(1, cells[1] + 1, shape[1])
    return map_coordinates(g, np.meshgrid(y, x, indexing='ij'), order=3)


def oak():
    """Three glued boards, grain along u: 1.3 m by 0.65 m."""
    W, H = 1536, 768
    out = np.zeros((H, W, 3))
    edges = [0, 250, 498, H]
    for b in range(3):
        a, e = edges[b], edges[b + 1]
        h = e - a
        sh = (h, W)
        y = np.linspace(0, h / H * .65, h)[:, None]
        x = np.linspace(0, 1.3, W)[None]
        # a board is a flat cut through rings that drift up and down along the trunk
        c = (.02, .115, .05)[b] + .05 * (noise(sh, (1, 3), b + 10) - .5) + .012 * (noise(sh, (3, 9), b + 20) - .5)
        d = (.05, .03, .09)[b] * (1 + .5 * (x - .5) * (1, -1, .6)[b]) + .02 * noise(sh, (1, 4), b + 30)
        r = np.sqrt((y - c) ** 2 + d ** 2) * 1000 + 1.1 * (noise(sh, (8, 12), b + 40) - .5)
        f = (r / 7.5) % 1
        late = np.clip((f - .35) / .55, 0, 1) ** 2 * np.clip((1 - f) / .1, 0, 1)
        fine = gaussian_filter(rng.standard_normal(sh), (.55, 26))
        fine /= fine.std()
        pore = gaussian_filter((rng.random(sh) < .02 * np.clip(1.15 - f, 0, 1) ** 2).astype(float), (.4, 4.5))
        pore = np.clip(pore / .05, 0, 1)
        fleck = np.clip(gaussian_filter(rng.standard_normal(sh), (1.1, 6)) * 9 - 1.7, 0, 1)
        tone = (noise(sh, (3, 5), b + 50) - .5)
        base = np.array([[186, 143, 98], [178, 134, 88], [192, 150, 105]][b], float)
        col = base[None, None] * (1 - .3 * late[..., None] * [.8, 1, 1.25]) * (1 + .03 * fine[..., None]) * (1 + .1 * tone[..., None])
        col = col * (1 - .2 * pore[..., None] * [.85, 1, 1.1]) + fleck[..., None] * [10, 9, 7]
        out[a:e] = col
    for e in edges[1:3]:
        out[e - 1:e + 1] *= .72
    save(out, 'oak.webp', 78)


def save(a, name, q=82, **k):
    im = a if isinstance(a, Image.Image) else Image.fromarray(np.clip(a, 0, 255).astype('u1'))
    im.save(OUT / name, quality=q, method=6, **k)
    print(name, im.size, (OUT / name).stat().st_size // 1024, 'KB')


def labels():
    k = 2
    im = Image.new('RGB', (1024 * k, 1024 * k), '#808080')
    d = ImageDraw.Draw(im)
    font = lambda s, w='Bold': ImageFont.truetype(FONT % w, int(s * k))

    def spun(text, cx, cy, rad, size, fill, mid, w='Black', gap=1.):
        """Letters round a circle; mid is the angle of the middle, 90 at the top. The bottom line reads left to right too."""
        f, up = font(size, w), mid > 0
        ws = [f.getlength(c) / k * gap for c in text]
        a = math.radians(mid) + (sum(ws) / 2 / rad) * (1 if up else -1)
        for c, wd in zip(text, ws):
            a -= wd / 2 / rad * (1 if up else -1)
            t = Image.new('L', (int(size * k * 2),) * 2)
            ImageDraw.Draw(t).text((size * k, size * k), c, 255, f, anchor='mm')
            t = t.rotate(math.degrees(a) - (90 if up else 270), Image.BICUBIC)
            x, y = (cx + math.cos(a) * rad) * k, (cy - math.sin(a) * rad) * k
            im.paste(Image.new('RGB', t.size, fill), (int(x - t.width / 2), int(y - t.height / 2)), t)
            a -= wd / 2 / rad * (1 if up else -1)

    for key, bg, fg, n in (('p45', '#8c1a15', '#f1ece2', '45'), ('p100', '#1b1b1c', '#e6e2d8', '100'), ('p25', '#1b1b1c', '#e6e2d8', '25'), ('p10', '#1b1b1c', '#e6e2d8', '10'), ('p5', '#1b1b1c', '#e6e2d8', '5')):
        x, y, w, _ = SHEET[key]
        c, r = (x + w / 2, y + w / 2), w / 2
        d.rectangle([v * k for v in (x, y, x + w, y + w)], fill=bg)
        big = r * (.3 if len(n) < 3 else .27)
        spun(n + ' LB', *c, r * .62, big, fg, 90)
        spun(n + ' LB', *c, r * .62, big, fg, -90)
        for a in (0, 180):  # a plain bar either side, like moulded bumper plates have
            d.arc([(c[0] - r * .7) * k, (c[1] - r * .7) * k, (c[0] + r * .7) * k, (c[1] + r * .7) * k], a - 17, a + 17, fill=fg, width=int(r * .035 * k))
        a = np.asarray(im.crop([int(v * k) for v in (x, y, x + w, y + w)])).astype(float)
        a *= 1 + .05 * rng.standard_normal(a.shape[:2])[..., None]
        fleck = zoom(rng.random((a.shape[0] // 3, a.shape[1] // 3)), 3, order=0)
        fleck = np.pad(fleck, [(0, a.shape[0] - fleck.shape[0]), (0, a.shape[1] - fleck.shape[1])], mode='edge')
        a[fleck > .997] = (120, 118, 112)
        im.paste(Image.fromarray(a.clip(0, 255).astype('u1')), (x * k, y * k))
    for key, bg, fg, t, sub in (('spine0', '#2c4a35', '#e9e3d2', 'WEAK FOOT', 'vol. 1'), ('spine1', '#ddd8ca', '#22211f', 'HOW TO FOLD A HOODIE', 'field notes'), ('spine2', '#26304a', '#e2b24a', 'HANDS FOR ROBOTS', '2027')):
        x, y, w, h = SHEET[key]
        d.rectangle([v * k for v in (x, y, x + w, y + h)], fill=bg)
        d.text(((x + 22) * k, (y + h / 2) * k), t, fg, font(h * .52, 'Bold'), anchor='lm')
        d.text(((x + w - 22) * k, (y + h / 2) * k), sub, fg, font(h * .34, 'Medium'), anchor='rm')
        for q in (10, w - 10):
            d.line([(x + q) * k, y * k, (x + q) * k, (y + h) * k], fill=fg, width=k)
    x, y, w, h = SHEET['pages']
    a = 226 + 12 * rng.standard_normal((h * k, 1)) + 5 * rng.standard_normal((h * k, w * k))
    im.paste(Image.fromarray((a[..., None] * [1, .975, .92]).clip(0, 255).astype('u1')), (x * k, y * k))
    x, y, w, h = SHEET['badge']
    d.rectangle([v * k for v in (x, y, x + w, y + h)], fill='#b9bbbd')
    d.text(((x + w / 2) * k, (y + h / 2) * k), 'JC-01', '#17181a', font(34, 'Bold'), anchor='mm')
    x, y, w, h = SHEET['kb']
    d.rectangle([v * k for v in (x, y, x + w, y + h)], fill='#1b1c1e')
    d.text(((x + w / 2) * k, (y + h / 2) * k), '24 KG', '#e6e2d8', font(54, 'Black'), anchor='mm')
    x, y, w, h = SHEET['cover']
    d.rectangle([v * k for v in (x, y, x + w, y + h)], fill='#26304a')
    d.text(((x + 24) * k, (y + 30) * k), 'HANDS\nFOR\nROBOTS', '#e2b24a', font(42, 'Black'), spacing=2 * k)
    # keyboard, 14 columns by 6 rows, seen from the typing side
    x, y, w, h = SHEET['keys']
    d.rectangle([v * k for v in (x, y, x + w, y + h)], fill='#141516')
    rows = [['esc'] + [f'F{i}' for i in range(1, 13)] + [''], list('`1234567890-=') + ['delete'], ['tab'] + list('QWERTYUIOP[]\\'), ['caps'] + list("ASDFGHJKL;'") + ['return'], ['shift'] + list('ZXCVBNM,./') + ['shift'], ['fn', 'ctrl', 'opt', 'cmd', ' ', 'cmd', 'opt', '<', '^', '>']]
    for j, row in enumerate(rows):
        ws = [1.0] * len(row)
        if j == 1: ws[-1] = 1.5
        if j == 2: ws[0] = 1.5
        if j == 3: ws[0], ws[-1] = 1.75, 1.75
        if j == 4: ws[0], ws[-1] = 2.25, 2.25
        if j == 5: ws = [1, 1, 1, 1.25, 5, 1.25, 1, 1, 1, 1]
        kx, top, kh = x + 4, y + 4 + (0 if j == 0 else 28 + (j - 1) * 45), 24 if j == 0 else 41
        u = (w - 8) / sum(ws)
        for t, q in zip(row, ws):
            d.rounded_rectangle([(kx + 2) * k, (top + 2) * k, (kx + q * u - 2) * k, (top + kh - 2) * k], 5 * k, fill='#222325')
            if t.strip():
                d.text(((kx + q * u / 2) * k, (top + kh / 2) * k), t, '#d5d5d2', font(15 if len(t) == 1 else 9, 'Medium'), anchor='mm')
            kx += q * u
    save(im.resize((1024, 1024), Image.LANCZOS), 'labels.webp', 86)


def globe(W):
    """Unit directions for every pixel, laid out like three.js wraps a sphere."""
    a, b = np.meshgrid((np.arange(W) + .5) / W * 2 * np.pi, (np.arange(W // 2) + .5) / (W // 2) * np.pi)
    return np.stack([-np.cos(a) * np.sin(b), np.cos(b), np.sin(a) * np.sin(b)], -1), np.sin(b)


def bumps(h, sin, r, W):
    """Normal map of heights in metres on a ball of radius r."""
    e = 2 * np.pi * r / W
    x = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * e * sin.clip(.03))
    y = np.gradient(h, axis=0) / e
    n = np.stack([-x, y, np.ones_like(h)], -1)
    return (n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5) * 255


step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def cells(D, n, seed):
    """Evenly spread points on the ball: distance to the nearest and to the next one."""
    from scipy.spatial import cKDTree
    i = np.arange(n) + .5
    z, a = 1 - 2 * i / n, i * np.pi * (1 + 5 ** .5)
    p = np.c_[np.sqrt(1 - z * z) * np.cos(a), z, np.sqrt(1 - z * z) * np.sin(a)] + np.random.default_rng(seed).normal(0, .35 / n ** .5, (n, 3))
    d, _ = cKDTree(p).query(D.reshape(-1, 3), 2, workers=4)
    return d[:, 0].reshape(D.shape[:2]), d[:, 1].reshape(D.shape[:2])


def balls():
    W = 1024
    D, sin = globe(W)
    X, Y, Z = D[..., 0], D[..., 1], D[..., 2]
    soft = lambda c, s: noise((W // 2, W), c, s) - .5
    # basketball: pebbled leather, rubber channels
    s = np.minimum(np.minimum(np.abs(X), np.abs(Y)), np.abs(np.abs(Z) - .52 - .3 * X * X) * .9)
    ch = step(.016, .026, s)
    a, b = cells(D, 9000, 1)
    peb = np.clip((b - a) / .012, 0, 1)
    h = -.0016 * (1 - step(.006, .034, s)) + .00016 * peb * ch
    col = np.array([186, 84, 34.])[None, None] * (1 + .07 * soft((5, 9), 2) + .05 * soft((30, 60), 3))[..., None] * (.8 + .2 * peb)[..., None]
    col = col * (.55 + .45 * step(.02, .06, s))[..., None] ** .5
    save(col * ch[..., None] + np.array([24, 21, 20.]) * (1 - ch)[..., None], 'basketball.webp', 80)
    save(bumps(h, sin, .12, W), 'basketball_n.webp', 78)
    # football: twelve black and twenty white panels, puffed between stitched seams
    g = (1 + 5 ** .5) / 2
    ico = np.array([(0, i, j * g) for i in (-1, 1) for j in (-1, 1)] + [(i, j * g, 0) for i in (-1, 1) for j in (-1, 1)] + [(j * g, 0, i) for i in (-1, 1) for j in (-1, 1)]) / np.hypot(1, g)
    e = np.linalg.norm(ico[0] - ico, axis=1)
    e = e[e > .1].min()
    tri = [(i, j, k) for i in range(12) for j in range(i) for k in range(j) if all(abs(np.linalg.norm(ico[p] - ico[q]) - e) < .01 for p, q in ((i, j), (j, k), (i, k)))]
    hexa = np.array([ico[list(t)].sum(0) / np.linalg.norm(ico[list(t)].sum(0)) for t in tri])
    q = np.concatenate([D @ ico.T, D @ hexa.T / .9738], -1)
    o = np.sort(q, -1)
    gap, dark = o[..., -1] - o[..., -2], (q.argmax(-1) < 12).astype(float)
    dark = gaussian_filter(dark, .7, mode='wrap')
    a, b = cells(D, 16000, 5)
    h = -.0013 * (1 - step(0, .045, gap)) - .0007 * (1 - step(.004, .014, gap)) + .00003 * np.clip((b - a) / .01, 0, 1)
    st = step(.012, .02, gap) * (1 - step(.024, .032, gap))
    seam = step(.003, .011, gap)
    white = np.array([238, 237, 232.])[None, None] * (1 + .05 * soft((4, 8), 7) - .1 * np.clip(soft((9, 18), 8) * 3 - .5, 0, 1))[..., None]
    col = white * (1 - dark[..., None]) + np.array([27, 27, 29.]) * (1 + .25 * soft((9, 18), 9))[..., None] * dark[..., None]
    save(col * (.42 + .58 * seam)[..., None] * (1 - .05 * st)[..., None], 'soccer.webp', 84)
    save(bumps(h, sin, .11, W), 'soccer_n.webp', 78)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    for a in sys.argv[1:]:
        globals()[a]()
