#!/usr/bin/env python3
"""Asks squint and numpy, scipy and Pillow the same about random pictures of awkward sizes, and stops at the first answer that differs.

  uv run --no-project --with numpy --with scipy --with pillow python tests/reference.py [out/squint] [seed]"""
import re, subprocess, sys, tempfile, os
import numpy as np
from PIL import Image
from scipy import ndimage

BIN = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out/squint")
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
R = np.random.default_rng(SEED)
SIZES = [(1, 1), (3, 7), (7, 7), (8, 8), (31, 17), (32, 16), (33, 65), (39, 40), (100, 3), (257, 129), (640, 360), (333, 500)]
CIRCLE = [(0, -3), (1, -3), (2, -2), (3, -1), (3, 0), (3, 1), (2, 2), (1, 3), (0, 3), (-1, 3), (-2, 2), (-3, 1), (-3, 0), (-3, -1), (-2, -2), (-1, -3)]


def ask(*words):
    r = subprocess.run([BIN, *map(str, words)], capture_output=True, text=True)
    assert r.returncode == 0, (words, r.returncode, r.stderr)
    return r.stdout


def same(what, got, want, off=0.0):
    assert abs(float(got) - float(want)) <= off, f"seed {SEED}, {what}: squint says {got}, the reference {want}"


def picture(w, h, kind):
    if kind == 0: a = R.integers(0, 256, (h, w, 3))
    elif kind == 1: a = np.clip(np.linspace(0, 300, w)[None, :, None] + R.normal(0, 3, (h, w, 3)), 0, 255)
    else: a = np.clip(ndimage.gaussian_filter(R.normal(0, 1, (h, w, 3)), (4, 4, 0)) * 900 + 120, 0, 255)
    return a.astype(np.uint8)


def like(a, kind):
    """The same picture again with a few things changed."""
    b = a.astype(int)
    if kind == 0: b = b + (R.random(a.shape[:2]) < .02)[..., None] * R.integers(-90, 90, a.shape)
    elif kind == 1:
        h, w = a.shape[:2]; y, x = R.integers(0, h), R.integers(0, w); b[y:y + 40, x:x + 60] += R.integers(-50, 50)
    else: b = b + R.integers(-12, 13, a.shape)
    return np.clip(b, 0, 255).astype(np.uint8)


def luma(a): return np.asarray(Image.fromarray(a).convert("L")).astype(int)


def diff(a, b, where):
    out = ask("diff", *where)
    d = np.abs(a.astype(int) - b.astype(int)).max(2)
    if not d.any(): assert "the same, every pixel" in out; return
    m = re.search(r"changed (\d+) px .*over 8: (\d+) .*over 24: (\d+), most (\d+), mean ([\d.]+)", out)
    for name, got, want in zip(("changed", "over 8", "over 24", "most"), m.groups(), ((d > 0).sum(), (d > 8).sum(), (d > 24).sum(), d.max())): same(name, got, want)
    same("mean", m[5], d.mean(), .00051)
    m = re.search(r"brightness ([\d.]+) -> ([\d.]+), red ([\d.]+) -> ([\d.]+), green ([\d.]+) -> ([\d.]+), blue ([\d.]+) -> ([\d.]+)", out)
    same("brightness", m[1], luma(a).mean(), .0051); same("brightness", m[2], luma(b).mean(), .0051)
    for c in range(3): same("channel", m[3 + 2 * c], a[..., c].mean(), .051); same("channel", m[4 + 2 * c], b[..., c].mean(), .051)
    for x, y, w, h, n in (map(int, g) for g in re.findall(r"--at (\d+),(\d+),(\d+),(\d+)  (\d+) px", out)):
        part = d[y:y + h, x:x + w] > 8
        assert part.shape == (h, w) and part.sum() >= n, (x, y, w, h, n)
        assert part[0].any() and part[-1].any() and part[:, 0].any() and part[:, -1].any(), "a place has an edge where nothing is"
    high, wide = d.shape
    tiles = np.array([[(d[y:y + 16, x:x + 16] > 8).any() for x in range(0, wide, 16)] for y in range(0, high, 16)])
    if tiles.sum() * 2 < tiles.size:
        # Few tiles, so each place is what scipy finds when it joins them, to the pixel.
        name, n = ndimage.label(tiles, np.ones((3, 3)))
        want = set()
        for k in range(1, n + 1):
            ys, xs = np.nonzero((name == k).repeat(16, 0).repeat(16, 1)[:high, :wide] & (d > 8))
            want.add((xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1, len(xs)))
        got = {tuple(map(int, g)) for g in re.findall(r"--at (\d+),(\d+),(\d+),(\d+)  (\d+) px", out)}
        assert got <= want and len(got) == min(5, n), f"seed {SEED}: places {got}, scipy {want}"
        global local
        local += 1


def flicker(frames, where):
    out = ask("flicker", *where)
    f = np.stack([luma(a) for a in frames])
    lo, hi = np.minimum(f[2:], f[:-2]), np.maximum(f[2:], f[:-2])
    g = np.maximum(np.maximum(f[1:-1] - hi, lo - f[1:-1]), 0); top = g.max(0)
    m = re.search(r"to and fro ([\d.]+) on average; at some time over 8: (\d+) px .*over 24: (\d+) .*most (\d+)", out)
    same("to and fro", m[1], g.mean(), .00051); same("over 8", m[2], (top > 8).sum()); same("over 24", m[3], (top > 24).sum()); same("most", m[4], top.max())
    same("step", re.search(r"to the next ([\d.]+)", out)[1], np.abs(np.diff(f, axis=0)).mean(), .00051)


def spots(a, where):
    out = ask("spots", where)
    f = luma(a); ring = np.zeros((7, 7), bool)
    for x, y in CIRCLE: ring[y + 3, x + 3] = True
    up, down = f - ndimage.maximum_filter(f, footprint=ring), ndimage.minimum_filter(f, footprint=ring) - f
    s = np.maximum(np.maximum(up, down), 0); s[:3] = 0; s[-3:] = 0; s[:, :3] = 0; s[:, -3:] = 0
    n = ndimage.label(s > 48, np.ones((3, 3)))[1]
    m = re.search(r": (\d+) bright and (\d+) dark", out); same("spots", int(m[1]) + int(m[2]), n)
    first = re.search(r"1  (\w+) at (\d+),(\d+) .* by (\d+)", out)
    if n: x, y, by = map(int, first.groups()[1:]); same("strongest", by, s.max()); same("where", s[y, x], by); assert (up[y, x] > 0) == (first[1] == "bright")


def stats(a, where):
    row = ask("stats", where).splitlines()[1].split()[2:]
    f = luma(a)
    same("mean", row[0], f.mean(), .0051); same("spread", row[1], f.std(), .0051)
    for k, p in enumerate((1, 50, 99)): same(f"p{p}", row[2 + k], np.percentile(f, p, method="inverted_cdf"))
    for c in range(3): same("channel", row[5 + c], a[..., c].mean(), .051)
    for got, want in ((row[8], (a == 0).all(2).mean()), (row[9], (a == 255).any(2).mean())): same("share", 0 if "<" in got else got.rstrip("%"), want * 100, .051 if want >= .01 else .0011)


def sheet(a, where, folder):
    h, w = a.shape[:2]
    if w < 8 or h < 8: return
    out = f"{folder}/sheet.png"
    x, y, cw, ch = w // 4, h // 4, max(1, w // 3), max(1, h // 3)
    ask("sheet", where, "--at", f"{x},{y},{cw},{ch}", "--zoom", 3, "-o", out)
    got = np.asarray(Image.open(out).convert("RGB"))[24:24 + ch * 3, 6:6 + cw * 3]
    assert (got == a[y:y + ch, x:x + cw].repeat(3, 0).repeat(3, 1)).all(), "a zoomed cut is not the pixels of the picture"
    if w > 200:
        ask("sheet", where, "--width", 200, "-o", out)
        got = np.asarray(Image.open(out).convert("RGB")).astype(int); high = got.shape[0] - 30; wide = got.shape[1] - 12
        want = np.asarray(Image.fromarray(a).convert("RGBA").resize((wide, high), Image.LANCZOS).convert("RGB")).astype(int)
        assert np.abs(got[24:24 + high, 6:6 + wide] - want).max() <= 0, "made smaller in another way than Pillow does"


done = local = 0
with tempfile.TemporaryDirectory() as folder:
    for w, h in SIZES:
        for kind in range(3):
            a = picture(w, h, kind); frames = [a] + [like(a, int(R.integers(0, 3))) for _ in range(int(R.integers(2, 6)))]
            where = [f"{folder}/{k}.png" for k in range(len(frames))]
            for k, f in enumerate(frames):
                # Junk in alpha, as games leave it there, has to change nothing.
                Image.fromarray(np.dstack([f, R.integers(0, 256, f.shape[:2])]).astype(np.uint8) if k % 2 else f).save(where[k], compress_level=1)
            diff(frames[0], frames[1], where[:2]); flicker(frames, where); spots(frames[1], where[1]); stats(frames[1], where[1]); sheet(frames[1], where[1], folder)
            # And no size may make it stumble when it draws.
            ask("diff", *where[:2], "-o", f"{folder}/d.png"); ask("flicker", *where, "-o", f"{folder}/f.png"); ask("spots", where[1], "-o", f"{folder}/s.png")
            # Whoever reads only the first line has to get the picture as well.
            if os.path.exists(f"{folder}/h.png"): os.remove(f"{folder}/h.png")
            subprocess.run(f"{BIN} diff {where[0]} {where[1]} -o {folder}/h.png | head -1 >/dev/null", shell=True)
            assert os.path.exists(f"{folder}/h.png") or (frames[0] == frames[1]).all(), "no picture when the text goes to head -1"
            done += 1
print(f"ok: {done} sets of pictures ({local} with places checked against scipy.ndimage.label), all answers the same as those of numpy {np.__version__}, scipy and Pillow {Image.__version__}")
