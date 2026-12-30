#!/usr/bin/env python3
"""Asks squint and numpy, scipy and Pillow the same about random pictures of awkward sizes, and stops at the first answer that differs.

  uv run --no-project --with numpy --with scipy --with pillow python tests/reference.py [out/squint] [seed]"""
import re, subprocess, sys, tempfile, os
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
from scipy.sparse import csgraph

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


PLACE = r"(?m)^(\d+),(\d+),(\d+),(\d+) (\d+) px by"


def part(what, got, n, all_):
    """`1.45%`, or `12 px` where that would be too little to say, or 0."""
    if got.endswith(" px"): same(what, got[:-3], n); assert n * 100 / all_ < .01
    elif got == "0": same(what, 0, n)
    else: same(what, got.rstrip("%"), n * 100 / all_, .00051 if n * 100 / all_ < .1 else .0051 if n * 100 / all_ < 10 else .051)


def solid_numbers(line, d, what, limit=8):
    if not d.any(): assert f"nothing {what}" in line, line; return
    m = re.search(rf"(nothing|[\d.]+(?:%| px)?) {what} by over {limit}, most (\d+)", line)
    part("solid", m[1].replace("nothing", "0"), (d > limit).sum(), d.size); same("most", m[2], d.max())


def numbers(line, d, what, limit=8):
    if not d.any(): assert ("the same" if what == "changed" else f"nothing {what}") in line, line; return
    m = re.search(rf"([\d.]+(?:%| px)?) {what}, ([\d.]+(?:%| px)?) over {limit}(?:, ([\d.]+(?:%| px)?) over {limit * 3})?, most (\d+), mean ([\d.]+)", line)
    part(what, m[1], (d > 0).sum(), d.size); part("over", m[2], (d > limit).sum(), d.size); part("over 3x", m[3] or "0", (d > limit * 3).sum(), d.size)
    same("most", m[4], d.max()); same("mean", m[5], d.mean(), .0051)


def places(out, d, limit=8):
    found = [tuple(map(int, g)) for g in re.findall(PLACE, out)]
    assert ("spread evenly" in out) == (not found and bool((d > limit).any())), out
    for x, y, w, h, n in found:
        p = d[y:y + h, x:x + w] > limit
        assert p.shape == (h, w) and p.sum() >= n, (x, y, w, h, n)
        assert p[0].any() and p[-1].any() and p[:, 0].any() and p[:, -1].any(), "a place has an edge where nothing is"
    high, wide = d.shape
    tiles = np.array([[(d[y:y + 16, x:x + 16] > limit).any() for x in range(0, wide, 16)] for y in range(0, high, 16)])
    if tiles.sum() * 2 < tiles.size:
        # Few tiles, so each place is what scipy finds when it joins them, to the pixel.
        name, n = ndimage.label(tiles, np.ones((3, 3)))
        want = set()
        for k in range(1, n + 1):
            ys, xs = np.nonzero((name == k).repeat(16, 0).repeat(16, 1)[:high, :wide] & (d > limit))
            want.add((xs.min(), ys.min(), xs.max() - xs.min() + 1, ys.max() - ys.min() + 1, len(xs)))
        assert set(found) <= want and len(found) == min(3, n), f"seed {SEED}: places {found}, scipy {want}"
        global local
        local += 1


def change(a, b, side, solid):
    if side == "changed": d = np.abs(a.astype(int) - b.astype(int)).max(2)
    else: d = np.maximum(luma(a) - luma(b) if side == "darker" else luma(b) - luma(a), 0)
    if solid > 1: d = np.asarray(Image.fromarray(d.astype(np.uint8)).filter(ImageFilter.MinFilter(solid))).astype(int)
    return d


def diff(a, b, where):
    for side, solid in (("changed", 1), ("darker", 1), ("brighter", int(R.choice([3, 5]))), ("changed", 3)):
        # Pillow has nothing to say about pictures smaller than its filter.
        if solid > min(a.shape[:2]): continue
        out = ask("diff", *where, *([] if side == "changed" else ["--" + side]), "--solid", solid)
        d = change(a, b, side, solid); (solid_numbers if solid > 1 else numbers)(out, d, side); places(out, d)
        if not d.any(): continue
        m = re.search(r"brightness ([\d.]+)(?: -> ([\d.]+))?(?:, red ([-+\d.]+) green ([-+\d.]+) blue ([-+\d.]+))?", out)
        same("brightness", m[1], luma(a).mean(), .051); same("brightness", m[2] or m[1], luma(b).mean(), .051)
        by = b.reshape(-1, 3).mean(0) - a.reshape(-1, 3).mean(0)
        assert (m[3] is not None) == (by.max() - by.min() >= 1), (by, out)
        for c in range(3):
            if m[3]: same("channel", m[3 + c], by[c], .051)


def many(frames, where):
    """Several pairs at once say the same as each alone, and the worst one has its places below."""
    n = len(frames) // 2; out = ask("diff", *where[:2 * n], "--over", 5)
    if n < 2: return
    ds = [np.abs(frames[2 * k].astype(int) - frames[2 * k + 1].astype(int)).max(2) for k in range(n)]
    lines = [l for l in out.splitlines() if re.match(r"\S+ -> \S+: ", l)]
    assert len(lines) == n, out
    for l, d in zip(lines, ds): numbers(l, d, "changed", 5)
    worst = max(range(n), key=lambda k: (ds[k] > 5).sum())
    if (ds[worst] > 5).any(): places(out, ds[worst], 5)


def group(frames, where):
    n = len(frames); allow = float(R.choice([0, 1, 5, 30])); out = ask("group", *where, "--allow", allow)
    far = np.array([[(np.abs(a.astype(int) - b.astype(int)).max(2) > 8).sum() for b in frames] for a in frames]); size = frames[0].shape[0] * frames[0].shape[1]
    k, of = csgraph.connected_components(far <= int(allow * size / 100), directed=False)
    if k == 1: assert "all the same" in out; return
    apart = min(far[i, j] for i in range(n) for j in range(n) if of[i] != of[j])
    if k == n: m = re.search(r"all different: from ([\d.]+(?:%| px)?) to ([\d.]+(?:%| px)?) over", out); part("least", m[1], apart, size); part("most", m[2], far.max(), size)
    else:
        letters = out.splitlines()[0].split()
        assert len(letters) == n and all((letters[i] == letters[j]) == (of[i] == of[j]) for i in range(n) for j in range(n)), (letters, of)
        m = re.search(r"at most ([\d.]+(?:%| px)?) over 8, between groups at least ([\d.]+(?:%| px)?)", out)
        part("within", m[1], max(far[i, j] for i in range(n) for j in range(n) if of[i] == of[j]), size); part("between", m[2], apart, size)
    first = [list(of).index(c) for c in dict.fromkeys(of)]
    if k == n: places(out, np.max([np.abs(frames[i].astype(int) - frames[first[0]].astype(int)).max(2) for i in first], 0)); return
    for i, line in zip(first, out.splitlines()[1:]):
        m = re.match(r"(\S+): (.*); ([\d.]+(?:%| px)?) from (\S+?)(?:, mostly at (\d+),(\d+),(\d+),(\d+))?$", line)
        assert m[1] == letters[i] and len(m[2].split()) == (of == of[i]).sum(), line
        near = first[[letters[j] for j in first].index(m[4])]; least = min(far[i, j] for j in first if j != i)
        assert far[i, near] == least, line
        part("nearest", m[3], least, size)
        if m[5]:
            x, y, w, h = (int(v) for v in m.groups()[4:]); p = np.abs(frames[i].astype(int) - frames[near].astype(int)).max(2)[y:y + h, x:x + w] > 8
            assert p[0].any() and p[-1].any() and p[:, 0].any() and p[:, -1].any()


def flicker(frames, where):
    out = ask("flicker", *where)
    f = np.stack([luma(a) for a in frames])
    lo, hi = np.minimum(f[2:], f[:-2]), np.maximum(f[2:], f[:-2])
    g = np.maximum(np.maximum(f[1:-1] - hi, lo - f[1:-1]), 0); top = g.max(0)
    m = re.search(r"(?:nothing|([\d.]+(?:%| px)?)) flickers over 8(?:, ([\d.]+(?:%| px)?) over 24)?, most (\d+), mean ([\d.]+)", out)
    part("flickers", m[1] or "0", (top > 8).sum(), top.size); part("over 24", m[2] or "0", (top > 24).sum(), top.size); same("most", m[3], top.max()); same("mean", m[4], g.mean(), .0051)
    if m[1]: part("worst", re.search(r"worst in \S+, (.*)", out)[1], (g > 8).sum((1, 2)).max(), top.size)
    places(out, top)


def spots(a, where):
    out = ask("spots", where)
    f = luma(a); ring = np.zeros((7, 7), bool)
    for x, y in CIRCLE: ring[y + 3, x + 3] = True
    up, down = f - ndimage.maximum_filter(f, footprint=ring), ndimage.minimum_filter(f, footprint=ring) - f
    s = np.maximum(np.maximum(up, down), 0); s[:3] = 0; s[-3:] = 0; s[:, :3] = 0; s[:, -3:] = 0
    n = ndimage.label(s > 48, np.ones((3, 3)))[1]
    m = re.search(r"(\d+) bright and (\d+) dark", out); same("spots", int(m[1]) + int(m[2]), n)
    first = re.search(r"(?m)^(bright|dark) (\d+),(\d+) \d+ px by (\d+), color (\d+) (\d+) (\d+)", out)
    if n: x, y, by, *color = map(int, first.groups()[1:]); assert tuple(color) == tuple(a[y, x]); same("strongest", by, s.max()); same("where", s[y, x], by); assert (up[y, x] > 0) == (first[1] == "bright")


def stats(a, where):
    head, row = ask("stats", where).splitlines(); row = row.replace(" px", "px").split()[1:]
    assert head.split()[0] == f"{a.shape[1]}x{a.shape[0]}"
    f = luma(a)
    same("mean", row[0], f.mean(), .051); same("spread", row[1], f.std(), .051)
    for k, p in enumerate((1, 50, 99)): same(f"p{p}", row[2 + k], np.percentile(f, p, method="inverted_cdf"))
    for c in range(3): same("channel", row[5 + c], a[..., c].mean(), .051)
    for got, n in ((row[8], (a == 0).all(2).sum()), (row[9], (a == 255).any(2).sum())): part("share", got.replace("px", " px"), n, f.size)
    y, x = (int(R.integers(0, n)) for n in f.shape)
    assert ask("px", where, f"{x},{y}").split() == [str(v) for v in a[y, x]]


def sheet(a, where, folder):
    h, w = a.shape[:2]
    if w < 8 or h < 8: return
    out = f"{folder}/sheet.png"
    x, y, cw, ch = w // 4, h // 4, max(1, w // 3), max(1, h // 3)
    ask("sheet", where, "--at", f"{x},{y},{cw},{ch}", "--zoom", 3, "-o", out)
    got = np.asarray(Image.open(out).convert("RGB"))[24:24 + ch * 3, 6:6 + cw * 3]
    assert (got == a[y:y + ch, x:x + cw].repeat(3, 0).repeat(3, 1)).all(), "a zoomed cut is not the pixels of the picture"
    gain = float(R.choice([.5, 1.8, 3]))
    ask("sheet", f"{where}@{x},{y},{cw},{ch}", "--zoom", 1, "--gain", gain, "-o", out)
    got = np.asarray(Image.open(out).convert("RGB")).astype(int)[24:24 + ch, 6:6 + cw]
    assert np.abs(got - np.minimum(a[y:y + ch, x:x + cw] * gain, 255)).max() <= .5, "--gain is no plain factor"
    if w > 200:
        ask("sheet", where, "--width", 200, "-o", out)
        got = np.asarray(Image.open(out).convert("RGB")).astype(int); high = got.shape[0] - 30; wide = got.shape[1] - 12
        want = np.asarray(Image.fromarray(a).convert("RGBA").resize((wide, high), Image.HAMMING).convert("RGB")).astype(int)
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
            diff(frames[0], frames[1], where[:2]); many(frames, where); group(frames, where); flicker(frames, where); spots(frames[1], where[1]); stats(frames[1], where[1]); sheet(frames[1], where[1], folder)
            # And no size may make it stumble when it draws.
            ask("diff", *where[:2], "-o", f"{folder}/d.png"); ask("diff", *where[:len(where) // 2 * 2], "-o", f"{folder}/e.png"); ask("group", *where, "--allow", 1, "-o", f"{folder}/g.png"); ask("flicker", *where, "-o", f"{folder}/f.png"); ask("spots", where[1], "-o", f"{folder}/s.png")
            # Whoever reads only the first line has to get the picture as well.
            if os.path.exists(f"{folder}/h.png"): os.remove(f"{folder}/h.png")
            subprocess.run(f"{BIN} diff {where[0]} {where[1]} -o {folder}/h.png | head -1 >/dev/null", shell=True)
            assert os.path.exists(f"{folder}/h.png") or (frames[0] == frames[1]).all(), "no picture when the text goes to head -1"
            done += 1
print(f"ok: {done} sets of pictures ({local} with places checked against scipy.ndimage.label), all answers the same as those of numpy {np.__version__}, scipy and Pillow {Image.__version__}")
