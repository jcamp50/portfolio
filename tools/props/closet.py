"""The clothing rack with a shelf for shoes, and two kinds of hanger. Rack space: rail at y 1.76, z -.8."""
import numpy as np
from kit import *

STEEL, BLACK = '#b9bbbd', '#17181a'
Z, Y = -.8, 1.76
frame, hanger, clips = [], [], []
add = frame.append

# one long bent tube, and a foot under each end with levelling pads
hoop = bent([(-1.02, .03, Z), (-1.02, Y, Z), (1.02, Y, Z), (1.02, .03, Z)], .07, 9)
hoop = np.concatenate([np.linspace(a, b, 5)[:-1] if np.linalg.norm(b - a) > .5 else [a] for a, b in zip(hoop[:-1], hoop[1:])] + [hoop[-1:]])
add(tube(hoop, .0145, 18).of(STEEL, .27, 1, .1))
for k in (-1, 1):
    x = k * 1.02
    add(rod(.0145, .56, .002, 18, axis='z').move(x, .03, Z + .02).of(STEEL, .27, 1, .1))
    add(lathe([(.0146, -.028), (.0195, -.026), (.0195, .026), (.0146, .028)], 20, angle=30).move(x, .072, Z).of('#8f9193', .35, 1))
    for z in (-.26, .3):
        add(rod(.0166, .014, .002, 18, axis='z').move(x, .03, Z + z).of(BLACK, .6, 0, .5))
    for z in (-.21, .25):
        add(lathe([(0, 0), (.015, 0), (.017, .003), (.015, .008), (.006, .01), (.006, .02)], 16).move(x, 0, Z + z).of(BLACK, .7, 0, .5))
    add(rod(.0145, .017, .002, 18).move(x, .036, Z).of(STEEL, .27, 1))
    for y in (.115,):  # brackets that carry the shelf
        add(box(.034, .03, .05, .004).move(x, y + .004, Z).of('#8f9193', .35, 1))
        add(rod(.007, .4, .001, 12, axis='z').move(x - k * .012, y - .001, Z + .05).of(STEEL, .27, 1))
        add(screw(.0045, .003).rz(-k * PI / 2).move(x + k * .017, y + .004, Z).of('#55575a', .3, 1))

# oak shelf for the shoes, held a little off the brackets
sh = slab(rounded(1.99, .36, .012, 4), .02, .003, 2).move(0, .121, Z + .06).grain_along('x')
add(split(sh, .12).of('#fbf4ea', .5, 0, .35, 'wood'))

# a shaped wooden hanger; its middle is where the hook meets the rail. The hook swivels, so it is on its own
def bar_(t):  # -1..1 along the shoulders
    a = abs(t)
    return np.array([t * .212, -.078 - .046 * a ** 1.35, .012 * a ** 2 - .004])
ts = np.linspace(-1, 1, 27)
w = np.c_[.55 + .45 * np.abs(ts) ** .7, 1 - .25 * np.abs(ts) ** 3]
w[0], w[-1] = w[0] * .55, w[-1] * .55
wood = sweep([bar_(t) for t in ts], rounded(.034, .013, .0055, 4), size=w, up=(0, 1, 0))
hanger.append(wood.of('#e9cfa8', .4, 0, .25, 'wood'))
hanger.append(rod(.0042, .37, .0015, 12, axis='x').move(0, -.205, .004).of('#e9cfa8', .4, 0, .25, 'wood'))
for k in (-1, 1):
    hanger.append(rod(.0022, .085, .0005, 8).move(k * .183, -.163, .005).of('#c9cbcd', .2, 1))

R = .0178  # inside of the hook, just larger than the rail
def hooked(y0):
    """A wire that comes up from y0, leans over and goes round the rail."""
    c = [(math.cos(t) * R, math.sin(t) * R, 0) for t in np.linspace(-.42 * PI, 1.08 * PI, 26)]
    p = smooth_path([(0, y0, 0), (0, -.05, 0), (.002, -.035, 0), *c[1:-3:5], c[-1]], 34)
    return [tube(p, .0019, 9).of('#d2d4d6', .16, 1), ball_(.0029).move(*c[-1]).of('#d2d4d6', .16, 1)]
def ball_(r, n=12):
    t = np.linspace(-PI / 2, PI / 2, 7)
    return lathe([(r * math.cos(i), r * math.sin(i)) for i in t], n, angle=180)
HOOK = hooked(-.078)
hanger.append(lathe([(.0062, -.074), (.0062, -.066), (.0045, -.063), (.002, -.062)], 14, angle=30).of('#d2d4d6', .3, 1))

# a steel bar with two sprung clips for trousers; they bite the waistband at z = 0
clips.append(rod(.0034, .32, .001, 12, axis='x').move(0, -.052, 0).of('#d2d4d6', .32, 1))
clips.append(ball_(.0062).move(0, -.052, 0).of('#d2d4d6', .3, 1))
for k in (-1, 1):
    clips.append(ball_(.0046).move(k * .16, -.052, 0).of(BLACK, .6))
    for s in (-1, 1):
        q = box(.03, .044, .0018, .0006, 1, (.62, 1)).rx(s * .13).move(k * .062, -.068, s * .0052)
        clips.append(q.of('#d2d4d6', .3, 1))
        clips.append(box(.026, .009, .0024, .0008, 1).move(k * .062, -.086, s * .0052).of(BLACK, .8, 0, .5))
    clips.append(rod(.0036, .02, .0006, 12, axis='x').move(k * .062, -.06, 0).of('#8f9193', .3, 1))

NODES = {'hook': HOOK, 'frame': frame, 'hanger': hanger, 'clips': clips}
AT = {'hook': (0, 5, 0), 'hanger': (0, 5, 0), 'clips': (0, 9, 0)}
