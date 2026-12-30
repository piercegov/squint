---
name: squint
description: Compares, measures and enlarges screenshots and rendered frames with the `squint` command. Use it for graphics debugging in games and renderers, whenever you would otherwise write Python with Pillow, numpy, scipy or OpenCV, or call ImageMagick, to look at pictures. Covers before/after diffs of a rendering change, side-by-side and contact sheets, crops and zooms, flicker, shimmer and z-fighting across frames, fireflies, shadow acne and pinholes, brightness, contrast and clipping, single pixel colors, and golden-image checks in tests.
---

# squint

One command answers in a few lines of text. Add `-o FILE.png` to get one picture that shows the same thing.

| Question | Command |
|---|---|
| What did my change do to the picture? | `squint diff old.png new.png -o d.png` |
| Does anything flicker? | `squint flicker shots/*.png -o f.png` |
| Are there fireflies, acne or pinholes? | `squint spots new.png -o s.png` |
| Is it too dark, washed out or clipped? | `squint stats old.png new.png` |
| How do these look next to each other? | `squint sheet a.png b.png c.png -o s.png` |
| How does this part look up close? | `squint sheet old.png new.png --at 600,300,200,120 --zoom 4 -o s.png` |
| What color is this pixel? | `squint px old.png new.png 640,360` |

`squint help` lists every option. It reads PNG, JPEG, WebP, GIF, BMP, QOI and PPM.

## How to work with it

1. Run it without `-o` first. The numbers often settle the question, and then there is no picture to open.
2. Each place it finds is printed as `--at X,Y,W,H`. Paste that into the next command to look closer.
3. Add `-o` when the numbers leave a question, then open that picture. `diff`, `flicker` and `spots` already enlarge the worst places, so don't crop them by hand.

```
$ squint diff now.png soft.png
now.png -> soft.png, 1500x1100
changed 1162653 px (70.5%), over 8: 150089 (9.1%), over 24: 24888, most 99, mean 3.147
brightness 41.45 -> 42.00, red 54.7 -> 55.8, green 34.5 -> 34.9, blue 42.3 -> 42.4
where (over 8, worst first, 5 of 143 places):
  1  --at 944,512,240,304  20727 px, 13.8% of them, by 27 on average
```

All values are 0 to 255. "Over 8" counts the pixels in which some channel differs by more than 8. Change that limit with `--over N`.

`--at` takes pixels, or fractions of the picture if any of the numbers has a decimal point: `--at 0.5,0,0.5,0.5` is the top right quarter. `sheet` and `stats` take it more than once; in a sheet each region becomes a row and each picture a column.

Colors in difference pictures mean the same everywhere: black 0, blue 8, red 24, yellow 64, white 255.

## Before you draw a conclusion

- **diff**: renderers are rarely exact from run to run. Diff two shots of the same build first, and only trust changes well above that.
- **flicker**: needs three or more frames in the order they were taken, with the camera still. It counts what jumps away and comes back, not fades. Things that move through the picture also count, such as swaying leaves, so compare with the same shots from the old build.
- **spots**: also finds what belongs there, such as small flowers and stars. Compare the count with the old picture's.
- Pictures have to be the same size for `diff` and `flicker`. Take the shots again at one size, because scaling adds differences of its own.
- 16-bit pictures are read as 8-bit, and alpha is ignored. For HDR or depth values, read the buffer itself.

## Video and tests

Take frames out of a video first:

```sh
ffmpeg -v error -i clip.mp4 -ss 2 -frames:v 24 frames/%03d.png && squint flicker frames/*.png
```

In a test, `squint diff golden.png now.png --allow 0.1` exits with 1 if more than 0.1% of the pixels are over the limit. Exit 0 means fine, and 2 means the command itself was wrong; the message says how to fix it.

## When Python is still right

Use it for anything `squint` has no command for, such as fitting curves, reading raw buffers, or editing textures. If you keep writing the same script to look at pictures, tell the user: it may belong in `squint`, whose source is in `~/Documents/dev/squint`.
