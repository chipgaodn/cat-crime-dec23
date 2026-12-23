# Cat Crime Scene: Wordless Comedy

[![make.fun](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![rank](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/chipgaodn/cat-crime-dec23/rank.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)
[![reward](https://make.fun/badge/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae/chipgaodn/cat-crime-dec23/reward.svg)](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae)

Entry for the make.fun bounty
[Cat Crime Scene: Wordless Comedy](https://make.fun/bounty/u-luna-dev-cat-crime-scene-wordless-comedy-f642adae).

A tuxedo cat sits bolt upright and impossibly proud in a sunny
conservatory — chin lifted, eyes pointedly looking away, one paw raised
in surrender, a tilted halo overhead and a single leaf stuck on its head
like evidence. Beside it lies an overturned terracotta flowerpot, its
plant toppled, soil arced across the rug, and a trail of soil paw-prints
leading straight from the spill to the cat's one filthy foot. No text,
no lettering, no speech bubbles: the cat clearly did not do it.

`main.py` is a deterministic, Python-stdlib-only program with its own tiny
scanline rasterizer (shapes, gradients, 2x supersampling for antialiasing).
No network, no third-party packages. It writes a 1024x1024 PNG
(under 1 MiB) to `$MAKEFUN_OUTPUT_DIR/entry.png`, defaulting to
`/output/entry.png`.

## Run

```sh
python3 main.py
# local run:
MAKEFUN_OUTPUT_DIR=. python3 main.py
```
