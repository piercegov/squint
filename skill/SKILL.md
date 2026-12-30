---
name: squint
description: Compares, groups, measures and enlarges screenshots and rendered frames with the `squint` command. Use it instead of Python (Pillow, numpy, scipy, OpenCV) or ImageMagick to look at pictures from a game or renderer - before/after diffs, contact sheets, crops, zooms, flicker, frames that jump between states, fireflies, shadow acne, brightness, pixel colors, golden-image tests.
---

# squint

```sh
squint diff shot-{old,new}.png        # what changed, how much, where
squint diff old/*.png new/*.png       # many pairs, also *-old.png *-new.png: a line for each, and where in the worst
squint flicker shots/*.png            # shimmer, z-fighting: 3 or more frames in order, camera still
squint group shots/*.png              # which are the same but for noise: A B B A. Jumps, settling
squint spots new.png                  # fireflies, acne, pinholes
squint stats shot-*.png               # brightness, contrast, color, black, blown out
squint px shot-{old,new}.png 640,360  # red green blue
squint sheet shot-{old,new}.png --at 600,300,200,120   # side by side, or a part up close
```

Ask without a picture first, the text often settles it. For one put `-o` at the end: the last line of the answer is its path, such as `/tmp/squint/7.png`. `sheet` always draws. Name a file, `-o out/a.png`, only if it has to stay.

```
$ squint diff night-{1,2}-{should,is}.png --over 20
should -> is                       how it paired them
1: 77.1% changed, 0.11% over 20, 80 px over 60, most 145, mean 1.62, brightness 39.9 -> 39.8
2: the same
in 1:
101 places, worst:
820,653,28,96 483 px by 36         X,Y,W,H, pixels over 20, by how much on average (of 255)
```

## Save yourself the trouble

- `sheet` enlarges to fit by itself, up to 8 times. `diff`, `flicker` and `group` enlarge the worst places. So no `--zoom` and no cropping first.
- No loops: every command takes many pictures. No sheet of sheets: name them row by row, with `--cols 4`.
- Write names with `{a,b}` and `*`. Labels are what the names don't share.
- Answers are short: no `head`, `tail` or `sed`.
- Places count from the corner of the whole picture, also after `--at`. Paste them behind the next `--at`.

## Options

- `--at X,Y,W,H`: only this region, or with a decimal point parts of the picture: `0.5,0,0.5,0.5` is the top right quarter. `sheet` and `stats` take several, or one for each picture: `a.png@10,20,200,200`.
- `--over N`: what counts as a change, 8 if not given.
- `diff`: `--darker` or `--brighter`: only where brightness fell or rose. `--solid 3` (or 5, 7): only where all of 3x3 pixels are over the limit, so no edges or grain. `--allow P`: exit 1 if more than P% are over it, for tests.
- `group` says for each group which one is most like it and where they differ. `--allow P`: up to P% over the limit is the same.
- `--gain 2`: every picture drawn twice as bright. In a dark scene use it the first time. `sheet --names now,new`: headings.

## Before you draw a conclusion

- Renderers are rarely exact: `diff` two shots of one build first.
- `flicker` also counts swaying leaves, `spots` also flowers and stars. Compare with the old build.
- All but `sheet`, `stats` and `px` need one size. Take pictures again rather than scale them.
- HDR and depth are read as 8 bits, alpha not at all.

If you write the same Python for pictures twice, tell the user: it may belong in `squint` (its source is the folder this skill is linked to, or github.com/piercegov/squint).
