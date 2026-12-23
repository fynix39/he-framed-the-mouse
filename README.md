# He Framed the Mouse

[![bounty](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![rank](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/fynix39/he-framed-the-mouse/rank.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![reward](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/fynix39/he-framed-the-mouse/reward.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)

My entry for [Cat Crime Scene: Wordless Comedy](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae) on make.fun.

The pot is on its side, the soil is everywhere, and the cat is sitting up
very straight with its chin in the air, one paw raised to point at the
only other suspect in the room: a plush toy mouse sitting in the spill
with its little arms up. The muddy paw prints leading from the pot to
the cat, the soil on both its front paws, and the flower still stuck on
its head tell the rest of the story. No words anywhere, as required.

## How it is drawn

`main.py` is pure Python standard library. A small scanline rasteriser
(filled polygons, ellipses, thick strokes, sampled beziers) paints the
scene at twice the final size, box-downsamples it to 1024x1024 for
smooth edges, and a hand-written PNG encoder built on `zlib` and
`struct` writes the result. There are no image assets and no
third-party packages, so the picture is identical on every run.

## Running it

```sh
python3 main.py
```

That writes `entry.png` (1024x1024) into `$MAKEFUN_OUTPUT_DIR`, or
`/output` when the variable is not set.
