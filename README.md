[![make.fun · u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115?utm_source=github&utm_medium=readme&utm_campaign=u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![rank](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/nguyenhuong74/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/rank.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)
[![reward](https://make.fun/badge/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/nguyenhuong74/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115/reward.svg)](https://make.fun/bounty/u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115?utm_source=github&utm_medium=readme&utm_campaign=u-rainaaprilia-cutest-kitten-picture-showdown-f4a97115)

# Heart-Paws Kitten

A tiny standard-library Python program that paints one endearing kitten
picture from scratch: a big-eyed ginger tabby with a pink bow, blushing
cheeks and sparkly amber eyes, holding a little heart over her belly,
with a ball of pink yarn beside her on a mint cushion.

The drawing is done by a small anti-aliased shape renderer (ellipses,
convex polygons, capsules, arcs, hearts and sparkles, all alpha-blended)
and written out by a hand-rolled PNG encoder. No dependencies, no
network, fully deterministic.

## Run it

```sh
python3 main.py
```

Writes a 1024x1024 PNG to `/output/entry.png` (creating `/output` if
needed). Pass a path argument, e.g. `python3 main.py /tmp/entry.png`,
to write somewhere else instead.
