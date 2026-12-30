# squint

Looks at pictures from a game and says what is wrong with them, how much and where. It is made for agents that debug graphics, and takes the place of the Python scripts with Pillow, numpy and scipy that they otherwise write anew each time. Written in [Blood](https://blood-lang.org/).

```
$ squint diff now.png soft.png -o out/d.png
now.png -> soft.png, 1500x1100
changed 1162653 px (70.5%), over 8: 150089 (9.1%), over 24: 24888, most 99, mean 3.147
brightness 41.45 -> 42.00, red 54.7 -> 55.8, green 34.5 -> 34.9, blue 42.3 -> 42.4
where (over 8, worst first, 5 of 143 places):
  1  --at 944,512,240,304  20727 px, 13.8% of them, by 27 on average
  ...
picture: out/d.png, 1800x1553
```

`squint help` lists the verbs: `diff`, `flicker`, `spots`, `stats`, `px`, `sheet`.

## Install

```sh
blood pkg fetch
blood build squint.main -o ~/.local/bin/squint       # again after each change
ln -s ~/Documents/dev/squint/skill ~/.claude/skills/squint
ln -s ~/Documents/dev/squint/skill ~/.codex/skills/squint
```

Both agents read the same `skill/SKILL.md`, so a change to it reaches both.

## What the numbers mean

- **changed**: the channel that differs most, of 255. Alpha never counts, as games leave junk in it.
- **brightness**: what Pillow's `convert("L")` gives, so numbers can be compared with those of older scripts.
- **to and fro**: how far a pixel is above both the picture before and the one after, or below both. A fade or a step is 0. Something that moves past is not.
- **spot**: a pixel brighter than all 16 on a circle of radius 3 around it, or darker than all. Edges, wires and blades of grass cross the circle and are none.
- **place**: squares of 16 pixels with something over the limit that touch. If at least half of all squares have something, only those with twice the average count, so that noise does not hide what is worse.
- **p1, p50, p99**: the smallest brightness that so many percent of the pixels do not exceed. **blown**: a channel at 255.

## How it is built

Each verb fills a `Field`, one number for each pixel (`pixels.blood`, `motion.blood`, `spots.blood`). `Field.look` counts them and finds the places (`field.blood`). `canvas.blood` draws, `verbs.blood` puts it together. A new question is a new way to fill a field.

## Where the time goes

Two pictures in 4K compared and drawn take about 43 ms on a Ryzen 7 7800X3D, and about 27 of these are the decoding of two PNGs at once. A PNG is one stream that has to be read from its start, so that is the least it takes. All else runs on all processors: `png.blood` packs strips of rows on their own and `pack.blood` is the coder for that, which makes files 3 to 13% larger than one pass over the whole picture would. What was tried and gave nothing: LTO, PGO, QOI. `--opt=s` makes the program a quarter smaller and slower by about as much.

## Tests

```sh
blood test
uv run --no-project --with numpy --with scipy --with pillow python tests/reference.py out/squint 1    # another number, other pictures
```

The second one asks squint and numpy, scipy and Pillow the same about random pictures, from 1x1 upward, and stops at the first answer that differs.

## What it cannot do

- Read video. Take pictures out first: `ffmpeg -i a.mp4 out/%03d.png`.
- Tell flicker from motion. Keep the camera still.
- Compare pictures of different size. It refuses, as scaling would add differences of its own.
- HDR and depth: pictures of 16 bits are read as 8.
