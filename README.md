# squint

**Finds what is wrong in rendered frames, from the command line.** Made for coding agents that debug graphics, and just as handy for people.

A shadow map went from 2048 to 1024 texels. What did that do to the picture?

```
$ squint diff map-{2048,1024}.png -o
6.24% changed, 2.14% over 8, 0.15% over 24, most 78, mean 0.48
brightness 141.9 -> 141.7
11 places, worst:
405,145,335,287 7685 px by 14
121,225,293,260 6077 px by 14
769,286,511,317 2830 px by 13
/tmp/squint/1.png
```

![Two renders of the same spheres next to their difference, and below that the three worst places enlarged: rings of shadow acne on the spheres and jagged shadow edges](docs/diff.png)

Shadow acne where the spheres turn away from the sun, and rougher edges on every shadow. The text says how much and where, and the picture shows the worst places enlarged.

## Why not a Python script?

That is what agents write otherwise: Pillow, numpy and scipy, anew each time.

- **Less to write.** A command takes around 50 tokens, a typical script more than 300.
- **Less to read.** Answers are a few lines and repeat nothing that was in the question. Pictures are kept small, as they cost the most: about 1.3 tokens for 1000 pixels with Claude.
- **Faster.** [The same answer by hand](docs/by_hand.py), including the picture, on a Ryzen 7 7800X3D:

  | | Python | squint |
  |---|---|---|
  | 1280x720 | 260 ms | 8 ms |
  | 1920x1080 | 358 ms | 15 ms |
  | 3840x2160 | 1243 ms | 39 ms |

- **The same numbers.** The tests compare its answers with those of numpy, scipy and Pillow on random pictures.

## What it answers

| Question | Command |
|---|---|
| What did my change do? | `squint diff old.png new.png` |
| The same for a whole folder | `squint diff old/*.png new/*.png` |
| Does anything flicker? | `squint flicker frames/*.png` |
| Which frames are the same? Does it jump between states? | `squint group frames/*.png` |
| Are there fireflies, acne or pinholes? | `squint spots new.png` |
| Is it too dark, washed out or clipped? | `squint stats *.png` |
| What color is this pixel? | `squint px old.png new.png 640,360` |
| How do these look side by side, or this part up close? | `squint sheet old.png new.png --at 600,300,200,120` |

It reads PNG, JPEG, WebP, GIF, BMP, QOI and PPM. `squint help` has all options on one screen. The ones to know:

- `-o` draws the answer and says where the picture is. `-o out.png` puts it where you want it.
- `--at X,Y,W,H` looks at one region only. Every place it finds is printed that way, ready to paste.
- `--over N` sets how large a difference has to be to count, of 255. It is 8 if you say nothing.
- `--darker`, `--brighter` and `--solid 3` leave out what you are not looking for: the other direction, or thin edges and grain.
- `--allow 0.1` makes `diff` exit with 1 if more than 0.1% of the pixels are over the limit. That is a golden-image test.

### Frames that jump

Eight frames of one frozen moment. They should all be the same:

```
$ squint group frame-*.png --at 330,430,420,170
A B B A C A A B
A: 1 4 6 7; 4.92% from C, mostly at 429,430,220,149
B: 2 3 8; 4.97% from C, mostly at 429,432,231,147
C: 5; 4.92% from A, mostly at 429,430,220,149
in a group at most 0.021% over 8, between groups at least 4.92%
```

So this is no random flicker. The shadow has exactly three positions and jumps between them.

[`docs/scene.py`](docs/scene.py) renders all pictures used here, so you can try these commands yourself.

## Install

You need [Blood](https://blood-lang.org/) and Clang 16 or newer. There are no ready-made programs yet.

```sh
git clone https://github.com/piercegov/squint && cd squint
blood toolchain install 0.0.22      # the version it is pinned to
blood pkg fetch
mkdir -p ~/.local/bin && blood build squint.main -o ~/.local/bin/squint
```

It is built and tested on Linux x86-64 (with AVX2). Blood also runs on Apple silicon and Linux arm64, where nobody has tried squint yet.

### For your agent

[`skill/SKILL.md`](skill/SKILL.md) teaches an agent when to use squint and how to do it in few steps. Link it to where yours looks for skills:

```sh
mkdir -p ~/.claude/skills ~/.codex/skills
ln -s "$PWD/skill" ~/.claude/skills/squint      # Claude Code
ln -s "$PWD/skill" ~/.codex/skills/squint       # Codex
```

## What it cannot do

- **Tell flicker from motion.** Keep the camera still, and compare with the same frames from before your change.
- **Compare pictures of different sizes.** It refuses, as scaling would add differences of its own.
- **HDR and depth.** Pictures of 16 bits are read as 8, and alpha is ignored.
- **Video.** Take frames out first: `ffmpeg -i a.mp4 frames/%03d.png`.
- **Guess every pairing.** `{a,b}/{x,y}.png` could be paired both ways. It takes the folders as old and new, and says so in the first line of its answer.

## What the numbers mean

- **changed**: how much the channel that differs most has changed.
- **brightness**, and **darker** and **brighter** by it: the same as Pillow's `convert("L")`.
- **place**: 16x16 squares that touch and have something over the limit. If at least half of all squares do, only those with twice the average count, so that noise does not hide what is worse.
- **solid N**: the lowest value of the NxN pixels around each one, as Pillow's `MinFilter(N)`.
- **flickers**: how far a pixel is above both the frame before and the one after, or below both. A fade or a single step counts as 0.
- **spot**: a pixel brighter than all 16 on a circle of radius 3 around it, or darker than all of them. Edges, wires and blades of grass cross that circle, so they are none.
- **group**: frames are the same if few enough pixels differ. How few is where the numbers leap, as noise and real changes are usually far apart. `--allow` sets it by hand.
- **p1, p50, p99** in `stats`: the brightness that so many percent of the pixels do not exceed. **blown**: pixels with a channel at 255.

## How it is built

About 2,300 lines of Blood and one dependency, Blood's own `image` package. Every question becomes one number for each pixel, a `Field`, and `Field.look` counts them and finds the places. So a new question is mostly a new way to fill a field.

| File | What it does |
|---|---|
| `verbs.blood` | the commands, and what they say |
| `pixels.blood`, `motion.blood`, `spots.blood` | fill fields: differences, flicker, spots |
| `field.blood` | counts, and finds places |
| `states.blood`, `names.blood` | groups; pairs and labels from file names |
| `canvas.blood`, `letters.blood` | draw sheets and write on them |
| `png.blood`, `pack.blood` | write PNGs on all processors at once |

At 4K most of the time goes into decoding the two PNGs. Each is one stream that has to be read from its start, so that part does not get faster with more processors.

```sh
blood test
blood build squint.main -o out/squint
uv run --no-project --with numpy --with scipy --with pillow python tests/reference.py out/squint 1    # another number, other pictures
```

The last one asks squint and numpy, scipy and Pillow the same about random pictures, from 1x1 upward, and stops at the first answer that differs.

## License

[MIT](LICENSE)
