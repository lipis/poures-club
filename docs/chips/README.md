# Poures Chips

The club's own poker chips. They look the same on the site and on the table, because both
come out of one drawing. Nobody has made them yet: this page is for whoever does.

![A case with 300 of them](../../main/static/img/chips/case.webp)

## The four of them

| | 25 | 100 | 500 | 1000 |
| --- | --- | --- | --- | --- |
| Potato | <img src="../../main/static/img/chips/25.svg" width="110" alt=""> | <img src="../../main/static/img/chips/100.svg" width="110" alt=""> | <img src="../../main/static/img/chips/500.svg" width="110" alt=""> | <img src="../../main/static/img/chips/1000.svg" width="110" alt=""> |
| Purée | <img src="../../main/static/img/chips/25-puree.svg" width="110" alt=""> | <img src="../../main/static/img/chips/100-puree.svg" width="110" alt=""> | <img src="../../main/static/img/chips/500-puree.svg" width="110" alt=""> | <img src="../../main/static/img/chips/1000-puree.svg" width="110" alt=""> |
| Colour | red `#f03e3e` | white `#ffffff`, blue `#228be6` | green `#37b24d` | black `#212529` |

- **One side is the potato of the logo, the other is what becomes of it**, with its
  sunglasses still on. Toss one: potato or purée?
- **Fries go round the rim and down the edge**: one thick one on the 25, cut in two, three and
  four as the chip is worth more. So a stack can be counted from the side, also by somebody
  who can't tell the red from the green.
- They are **39 mm wide and 3.2 mm thick**, so 300 of them fit in any case that is sold for 300.

`uv run bin/poker_chips.py` draws all of it, in millimetres, for the site, the printer and
the maker. Change it there and run it again, never a file by hand. The photos are taken by
`bin/poker_chips_scene.py`, in Blender: with `--blend` it saves the scene to look round in.

## How many of each

**100 of the 25, 100 of the 100, 50 of the 500 and 50 of the 1000** (decided on 30 December
2026). Everybody starts with eight 25s, eight 100s and the rest in 500s and 1000s, so these
were the three ways to split 300:

| 25 / 100 / 500 / 1000 | Worth | Enough for |
| --- | --- | --- |
| **100 / 100 / 50 / 50** | 87,500 | 12 players. When all of them take a rebuy and the add-on: 12 with a stack of 1500 or 2000, 9 with 2500, 7 with 3000 |
| 80 / 80 / 80 / 60 | 110,000 | 10 players, with everything on top |
| 75 / 75 / 75 / 75 | 121,875 | 9 players, with everything on top |

The first one is enough for the most players, and the trays of a case come in fifties. It is
on the site and in the photos: for another one change `CASE` in `main/poures_chips.py`, and
take the photo of the case again.

## Print them

[`print/`](print) has a 3MF of each chip, for a printer that changes filament by itself. The
colours are parts of it already, with a filament each:

| Filament | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| | black | white | orange | red for the 25, blue for the 100, green for the 500, nothing for the 1000 |

1. Open one in the slicer of the printer and check that the four parts have their filaments.
2. PLA, a nozzle of 0.4, layers of 0.2 (the first one too), full infill, no supports, no brim.
   The potato is face down: a smooth plate makes it shine.
3. Fill the plate. The filament changes 28 times, for one chip as for 25 of them.

| | 25 chips | 300 chips |
| --- | --- | --- |
| Filament | 124 g | 1.5 kg: 520 g white, 340 red, 290 black, 180 green, 85 orange, 70 blue |
| A fast printer (Prusa XL) | 6 to 7 hours | 81 hours |
| A slow one (Prusa MK3S with an MMU3) | 14 to 15 hours | 174 hours |

**As heavy as a real one.** A plain chip is under 5 g, and one from a casino about 10. The
`-weighted` files have a pocket in the middle for a steel washer, M6 × 30 × 1.5 mm (DIN 522),
and end up at 11 g. Stop the print at a height of 2.4 mm, put a washer in each one with a
drop of glue, and let it go on.

## Or have them made

- **By a print shop**: send the 3MF files, and say how many of each.
- **By a maker of poker chips**: send [`artwork.pdf`](artwork.pdf). It has three pages for each
  chip, the potato, the purée and the edge, in real size with 0.8 mm to trim all round. The
  box to trim to is in the file, and nothing in it is a photo. Ask for 39 mm, printed on
  both sides and on the edge.

## What it costs

For 300, in December 2026. Nobody has asked for an offer yet.

| | About | What you get |
| --- | --- | --- |
| Ceramic, from [Cartes Production](https://www.cartes-production.com/en/6065-custom-ceramic-poker-chips-395mm) in France | €315, and tax and shipping on top | 10 g, as in a casino, in 5 to 6 weeks. €1.05 each from 300, €0.96 from 500 |
| At home, with the printer there already | €50 | 11 g: €25 to 30 of filament and €20 of washers. Six whole spools are about €100 |
| A print shop | €160 to 230 | our own guess, from the price list of [one in Greece](https://www.printaris.gr/el/pricing) |

What to play with until then, and where to buy it, is on the
[page of the chips](https://poures.club/chips/), for whoever is signed in.

## What nobody has tried

The files open in PrusaSlicer 2.7 with every part and filament in its place, and every letter
is wide enough for a nozzle of 0.4. No chip has come out of a printer yet, and nobody has
opened them in Bambu Studio or OrcaSlicer. So print one of each before you print 300.
