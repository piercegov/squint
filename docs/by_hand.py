#!/usr/bin/env python3
"""What `squint diff OLD NEW -o OUT` answers, written by hand as one would for a single use. The README compares the time both take.

  uv run --no-project --with numpy --with scipy --with pillow python docs/by_hand.py OLD NEW OUT"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
a, b = (np.asarray(Image.open(p).convert("RGB")).astype(int) for p in sys.argv[1:3])
d = np.abs(a - b).max(2)
print(f"{(d > 0).mean():.2%} changed, {(d > 8).mean():.2%} over 8, {(d > 24).mean():.2%} over 24, most {d.max()}, mean {d.mean():.2f}")
h, w = d.shape
t = np.pad(d > 8, ((0, -h % 16), (0, -w % 16))).reshape(-(-h // 16), 16, -(-w // 16), 16).any((1, 3))
name, n = ndimage.label(t, np.ones((3, 3)))
sums = ndimage.sum(np.pad(d * (d > 8), ((0, -h % 16), (0, -w % 16))).reshape(t.shape[0], 16, t.shape[1], 16).sum((1, 3)), name, range(1, n + 1))
boxes = ndimage.find_objects(name)
out = Image.new("RGB", (1200, 1000)); y = 0
heat = np.clip(d * 4, 0, 255).astype(np.uint8)
parts = [a.astype(np.uint8), b.astype(np.uint8), heat]
for k, p in enumerate(parts): out.paste(Image.fromarray(p).resize((400, 400 * h // w)), (400 * k, 0))
y = 400 * h // w
for k in np.argsort(sums)[::-1][:3]:
    s = boxes[k]; cy, cx = (s[0].start + s[0].stop) * 8, (s[1].start + s[1].stop) * 8; print(s[1].start * 16, s[0].start * 16, (s[1].stop - s[1].start) * 16, (s[0].stop - s[0].start) * 16)
    x0, y0 = max(0, min(w - 400, cx - 200)), max(0, min(h - 220, cy - 110))
    for i, p in enumerate(parts): out.paste(Image.fromarray(p[y0:y0 + 220, x0:x0 + 400]), (400 * i, y))
    y += 220
out.save(sys.argv[3])
