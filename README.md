# squint

Looks at pictures from a game and says what is wrong with them, how much and where. It is made for agents that debug graphics, and takes the place of the Python scripts with Pillow, numpy and scipy that they otherwise write anew each time. Written in [Blood](https://blood-lang.org/).

```
$ squint diff night-{1,2}-{should,is}.png --over 20 -o
should -> is
1: 77.1% changed, 0.11% over 20, 80 px over 60, most 145, mean 1.62, brightness 39.9 -> 39.8
2: 94.5% changed, 0.015% over 20, 1 px over 60, most 61, mean 2.52, brightness 36.2 -> 34.4
in 1:
101 places, worst:
820,653,28,96 483 px by 36
756,643,15,114 418 px by 33
1302,437,13,194 447 px by 27
/tmp/squint/8.png
```

`squint help` lists the verbs: `diff`, `flicker`, `group`, `spots`, `stats`, `px`, `sheet`.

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
- **darker, brighter**: by that same brightness, the new picture against the old one. **solid N**: the lowest number of the N x N around a pixel, as Pillow's `MinFilter(N)`. The answer then only says what is over the limit, as that filter leaves less of everything else too.
- **group**: two pictures are the same if few enough pixels are over the limit, and so is whoever is like one of them. How few is where the numbers leap: noise and real changes are usually far apart. If they do not leap to twice as much anywhere, all are the same (below 32 pixels) or all different. `--allow` sets it by hand, and the answer always says how far apart the pictures in a group and the groups are, and for each group which other one is most like it and where they differ.
- **p1, p50, p99**: the smallest brightness that so many percent of the pixels do not exceed. **blown**: a channel at 255.

## Few tokens

Whoever asks is mostly an agent, which pays for what it writes, reads and looks at. Measured in a session that debugged shadows in a game:

- A picture costs about 1.3 tokens for 1000 pixels, far more than any text. So they are 1200 wide, nothing is enlarged more than 8 times, and no place is drawn twice.
- Answers leave out what was in the question: file names if there are only two, the region, the path. Files are called by what their names do not share (`names.blood`).
- Without a name, `-o` writes to `/tmp/squint/N.png`, as whoever opens the picture has to write its path again. The last 100 stay.
- One command does what took a loop: pairs in `diff`, all with all in `group`.
- Short names for verbs and options would save nothing, `diff` is one token already.

## How it is built

Each verb fills a `Field`, one number for each pixel (`pixels.blood`, `motion.blood`, `spots.blood`). `states.blood` makes groups, `names.blood` pairs and labels. `Field.look` counts them and finds the places (`field.blood`). `canvas.blood` draws, `verbs.blood` puts it together. A new question is a new way to fill a field.

## Where the time goes

Two pictures in 4K compared and drawn take about 43 ms on a Ryzen 7 7800X3D, and about 27 of these are the decoding of two PNGs at once. A PNG is one stream that has to be read from its start, so that is the least it takes. All else runs on all processors: `png.blood` packs strips of rows on their own and `pack.blood` is the coder for that, which makes files 3 to 21% larger than one pass over the whole picture would. What was tried and gave nothing: LTO, PGO, QOI. `--opt=s` makes the program a quarter smaller and slower by about as much.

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
- Know which pairs are meant by `{a,b}/{x,y}.png`, which could be both. It takes folders as old and new, and the first line of the answer says how it paired them.
- HDR and depth: pictures of 16 bits are read as 8.
