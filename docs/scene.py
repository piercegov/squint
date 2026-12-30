#!/usr/bin/env python3
"""Renders the pictures of the README: a few spheres in low sun, with a shadow map as games have it.

  uv run --no-project --with numpy --with pillow python docs/scene.py FOLDER"""
import os, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
os.makedirs(OUT, exist_ok=True)
W, H, AA = 1280, 720, 2
unit = lambda v: v / np.linalg.norm(v, axis=-1, keepdims=True)
SPHERES = np.array([[-2.6, 1.0, 0.6, 1.0], [0.0, 1.35, 1.6, 1.35], [2.3, .8, .2, .8], [.55, .42, -1.1, .42], [-1.0, .32, -1.5, .32], [3.9, 1.15, 2.6, 1.15], [-4.6, .7, 2.4, .7], [1.6, .25, -1.9, .25]])
COLORS = np.array([[.62, .08, .05], [.72, .68, .60], [.03, .24, .34], [.80, .42, .04], [.08, .28, .07], [.20, .09, .30], [.70, .26, .13], [.62, .62, .66]])
SUN = unit(np.array([-.62, .42, -.38]))


def hit(o, d):
    """The nearest thing along each ray: how far, and which one. The ground is number 8."""
    far = np.where(d[..., 1] < -1e-6, -o[..., 1] / np.minimum(d[..., 1], -1e-6), np.inf); what = np.where(np.isfinite(far), 8, -1)
    for k, (x, y, z, r) in enumerate(SPHERES):
        c = o - (x, y, z); b = (c * d).sum(-1); q = b * b - (c * c).sum(-1) + r * r
        t = -b - np.sqrt(np.maximum(q, 0)); ok = (q > 0) & (t > 1e-4) & (t < far)
        far = np.where(ok, t, far); what = np.where(ok, k, what)
    return far, what


def shadow_map(n, turn=0.0):
    """Depths as the sun sees them, `n` by `n`, over 16 meters. `turn` moves the grid by a part of a texel."""
    side = unit(np.cross(SUN, (0, 1, 0))); up = np.cross(side, SUN); texel = 16 / n
    g = (np.arange(n) + .5 + turn) * texel - 8; u, v = np.meshgrid(g, g)
    far, _ = hit(u[..., None] * side + v[..., None] * up + SUN * 20, np.broadcast_to(-SUN, (n, n, 3)))
    def lit(p, bias):
        a, b, depth = p @ side, p @ up, 20 - p @ SUN; total = 0
        for i in (-.5, .5):
            for j in (-.5, .5):
                x = np.clip(np.floor((a + 8) / texel - turn + i).astype(int), 0, n - 1); y = np.clip(np.floor((b + 8) / texel - turn + j).astype(int), 0, n - 1)
                total = total + (depth <= far[y, x] + bias)
        return total / 4
    return lit


def render(lit, bias):
    y, x = np.mgrid[0:H * AA, 0:W * AA]; eye = np.array([.3, 2.3, -7.5]); ahead = unit(np.array([-.03, -.17, 1.0])); right = unit(np.cross((0, 1, 0), ahead)); top = np.cross(ahead, right)
    d = unit(ahead + ((x + .5) / (W * AA) - .5)[..., None] * right * 1.25 - ((y + .5) / (H * AA) - .5)[..., None] * top * 1.25 * H / W)
    far, what = hit(np.broadcast_to(eye, d.shape), d); p = eye + d * np.where(np.isfinite(far), far, 0)[..., None]
    n = np.broadcast_to((0., 1., 0.), p.shape).copy(); base = np.zeros(p.shape)
    tile = (np.floor(p[..., 0] / 1.2) + np.floor(p[..., 2] / 1.2)) % 2; base[:] = np.where(tile[..., None] > 0, (.36, .33, .31), (.22, .21, .21))
    for k in range(8): m = what == k; n[m] = (p[m] - SPHERES[k, :3]) / SPHERES[k, 3]; base[m] = COLORS[k]
    towards = np.maximum((n * SUN).sum(-1), 0); shine = np.maximum((n * unit(SUN - d)).sum(-1), 0) ** 60 * .35 * (what < 8)
    # How much of the sky the spheres hide, roughly.
    open_ = np.ones(far.shape)
    for k, (cx, cy, cz, r) in enumerate(SPHERES):
        v = np.array((cx, cy, cz)) - p; l = np.linalg.norm(v, axis=-1) + 1e-6; open_ *= np.where(what == k, 1, 1 - np.clip((n * v).sum(-1) / l, 0, 1) * np.minimum(r * r / (l * l), 1) * .85)
    seen = lit(p, bias)
    light = (towards * seen)[..., None] * np.array((1.25, .86, .50)); sky = (.5 + .5 * n[..., 1])[..., None] * open_[..., None] * np.array((.10, .14, .25))
    c = base * (light + sky) + (shine * seen)[..., None] * np.array((1.6, 1.2, .8))
    up = np.clip(d[..., 1] * 2.6, 0, 1)[..., None]; back = np.array((.50, .27, .14)) * (1 - up) + np.array((.06, .11, .22)) * up
    c = np.where(what[..., None] < 0, back, c * np.exp(-np.minimum(far, 80) / 45)[..., None] + back * (1 - np.exp(-np.minimum(far, 80) / 45))[..., None])
    c = c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14)
    return np.clip(c, 0, 1).reshape(H, AA, W, AA, 3).mean((1, 3)) ** (1 / 2.2)


# Eight frames of one frozen moment, in which the grid of a coarse shadow map does not stay where it is.
STATES = {"a": 0.0, "b": .5, "c": .25}


def make(job):
    if job in STATES: return render(shadow_map(256, STATES[job]), .12)
    return render(shadow_map(job), .03)


if __name__ == "__main__":
    save = lambda c, name: Image.fromarray((np.clip(c, 0, 1) * 255 + .5).astype(np.uint8)).save(f"{OUT}/{name}.png")
    with Pool(3) as pool: old, new, *states = pool.map(make, [2048, 1024, *STATES], 1)
    save(old, "map-2048"); save(new, "map-1024")
    # And with the noise that no two frames of a renderer are without.
    noise = np.random.default_rng(1)
    for k, w in enumerate("abbacaab"): save(dict(zip(STATES, states))[w] + noise.normal(0, .006, (H, W, 1)), f"frame-{k + 1}")
