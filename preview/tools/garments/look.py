"""Quick clay render of a draped garment: python look.py file.npz out.jpg"""
import sys
import numpy as np
from PIL import Image
from cloth import poses, body, sdf
from numba import njit


@njit(cache=True)
def raster(P, N, T, w, h, zb, nb):
    for f in range(len(T)):
        a, b, c = P[T[f, 0]], P[T[f, 1]], P[T[f, 2]]
        A = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(A) < 1e-9:
            continue
        for y in range(max(0, int(min(a[1], b[1], c[1]))), min(h, int(max(a[1], b[1], c[1])) + 2)):
            for x in range(max(0, int(min(a[0], b[0], c[0]))), min(w, int(max(a[0], b[0], c[0])) + 2)):
                u = ((x - a[0]) * (c[1] - a[1]) - (y - a[1]) * (c[0] - a[0])) / A
                v = ((b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])) / A
                if u < 0 or v < 0 or u + v > 1:
                    continue
                z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])
                if z > zb[y, x]:
                    zb[y, x] = z
                    for k in range(3):
                        nb[y, x, k] = N[T[f, 0], k] * (1 - u - v) + N[T[f, 1], k] * u + N[T[f, 2], k] * v


def normals(X, T):
    n = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
    N = np.zeros_like(X)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-12)


def view(X, T, yaw, box, w=640, h=800):
    c, s = np.cos(yaw), np.sin(yaw)
    R = np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
    Y, N = X @ R.T, normals(X, T) @ R.T
    cx, cy, H = box
    k = h / H
    P = np.c_[w / 2 + (Y[:, 0] - cx) * k, h / 2 - (Y[:, 1] - cy) * k, Y[:, 2]]
    zb, nb = np.full((h, w), -1e9), np.zeros((h, w, 3))
    raster(P, N, T, w, h, zb, nb)
    nb[nb[..., 2] < 0] *= -1
    L1, L2 = np.array([.55, .6, .58]), np.array([-.8, .2, .5])
    n = nb / (np.linalg.norm(nb, axis=2, keepdims=True) + 1e-9)
    s = .16 + .68 * np.clip(n @ L1, 0, 1) + .22 * np.clip(n @ L2, 0, 1)
    im = np.where(zb > -1e8, s, .93)
    return (np.clip(im, 0, 1) ** .7 * 255).astype(np.uint8)


if __name__ == '__main__':
    d = np.load(sys.argv[1])
    X, T = d['X'], d['T']
    lo, hi = X.min(0), X.max(0)
    H = (hi[1] - lo[1]) * 1.1
    b = (0, (lo[1] + hi[1]) / 2, H)
    Image.fromarray(np.hstack([view(X, T, a, b, int(800 * max(.8, (hi[0] - lo[0]) * 1.1 / H))) for a in (0, .7, np.pi)])).save(sys.argv[2], quality=90)
