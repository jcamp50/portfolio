"""The goal with its net, and a few training markers. Goal line at z = -1.5."""
import numpy as np
from kit import *

WHITE = '#efeee9'
GZ, W, H, BACK, ROOF = -1.5, 1.28, 1.4, -2.2, -1.86
goal, net = [], []
add = goal.append
PC = dict(rough=.38, metal=0, grain=.35)
pts = bent([(-W, .004, GZ), (-W, H, GZ), (W, H, GZ), (W, .004, GZ)], .034, 6)
long_ = lambda p, n=9: np.concatenate([np.linspace(a, b, n)[:-1] if np.linalg.norm(np.subtract(b, a)) > .5 else [a] for a, b in zip(p[:-1], p[1:])] + [p[-1:]])
add(tube(long_(pts), .03, 24).of(WHITE, **PC))
for k in (-1, 1):  # sleeves at the corners, with their bolts, and feet
    add(lathe([(.0302, -.05), (.0335, -.048), (.0335, .048), (.0302, .05)], 24, angle=30).move(k * W, H - .1, GZ).of('#dddcd6', .4, 0, .3))
    add(lathe([(.0302, -.05), (.0335, -.048), (.0335, .048), (.0302, .05)], 24, angle=30).rz(PI / 2).move(k * (W - .1), H, GZ).of('#dddcd6', .4, 0, .3))
    for s in (-.028, .028):
        add(screw(.006, .004).rx(PI / 2).move(k * W, H - .1 + s, GZ + .033).of('#a5a7aa', .3, 1))
        add(screw(.006, .004).rx(PI / 2).move(k * (W - .1) + s, H, GZ + .033).of('#a5a7aa', .3, 1))
    add(rod(.034, .012, .003, 24).move(k * W, .006, GZ).of('#1a1b1d', .7, 0, .5))
    # stanchion: back from the top corner, then down to the ground bar
    st = smooth_path([(k * W, H - .012, GZ - .02), (k * W, H - .004, GZ - .16), (k * W, H - .03, ROOF + .02), (k * W, H - .2, ROOF - .09), (k * W, .5, BACK + .1), (k * W, .03, BACK)], 26)
    add(tube(st, .0125, 12).of(WHITE, **PC))
gr = bent([(-W, .021, GZ - .02), (-W, .021, BACK), (W, .021, BACK), (W, .021, GZ - .02)], .06, 6)
add(tube(long_(gr), .0175, 14).of(WHITE, **PC))

# net: roof and back in one sheet, a panel each side; it sags between where it is tied
prof = smooth_path([(H, GZ - .025), (H - .02, GZ - .17), (H - .045, ROOF + .02), (H - .22, ROOF - .09), (.5, BACK + .1), (.03, BACK + .005)], 40)
L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))]
def back(u, v):
    i = v * L[-1]
    y, z = np.interp(i, L, prof[:, 0]), np.interp(i, L, prof[:, 1])
    x = (u * 2 - 1) * W
    s = math.sin(PI * u) ** .7 * math.sin(PI * v) ** .8
    sag = .05 * math.exp(-((v - .16) / .13) ** 2) * math.sin(PI * u) ** .6
    wob = .008 * math.sin(u * 23 + v * 4) * math.sin(PI * v)
    return (x, y - sag - .01 * s, z + .055 * s * v + wob)
b = grid(back, 30, 26)
net.append(b.uv(lambda P, N: np.stack([P[..., 0], np.interp(-P[..., 2] * 1.0 - P[..., 1] * 1.0, -prof[:, 1] - prof[:, 0], L)], -1)).of('#ffffff', .8, 0, 0, 'net'))
for k in (-1, 1):
    def side(u, v):
        zb = np.interp(v * H, prof[::-1, 0], prof[::-1, 1])
        z = GZ - .02 + u * (zb - GZ + .02)
        return (k * (W - .035 * math.sin(PI * u) * math.sin(PI * min(1, v * 1.02))), max(.02, v * (H - .01)), z)
    net.append(grid(side, 8, 16).uv(lambda P, N: P[..., [2, 1]]).of('#ffffff', .8, 0, 0, 'net'))
clip = lambda: box(.012, .02, .016, .003, 1)
for i in range(13):
    add(clip().move(-1.14 + i * .19, H - .022, GZ - .024).of('#d9d8d2', .5))
for k in (-1, 1):
    for i in range(7):
        add(clip().rz(PI / 2).move(k * (W - .012), .16 + i * .18, GZ - .027).of('#d9d8d2', .5))

# disc markers: one stack and two on their own
def disc(col):
    return lathe([(.026, .046), (.03, .05), (.034, .049), (.064, .012), (.079, .003), (.082, .003), (.082, 0), (.077, 0), (.0615, .009), (.031, .0465), (.026, .046)], 30, angle=40).of(col, .45, 0, .3)
def disc_up(col):
    p = disc(col)
    return p.face(at=(0, .02, 0))
O, Y_ = '#ee5a17', '#f0c419'
for i in range(5):
    add(disc_up((O, Y_)[i % 2]).ry(i).move(1.06 + .002 * (i % 2), i * .0075, -1.16))
add(disc_up(O).move(-1.08, 0, -1.02))
add(disc_up(Y_).move(-.74, 0, -1.2))

NODES = {'goal': goal, 'net': net}
