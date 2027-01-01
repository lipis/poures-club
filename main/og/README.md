Assets for the share images drawn by `og_image.py` (served by `control/og.py`).

- `Inter-Medium.ttf`, `Inter-ExtraBold.ttf`: Inter by Rasmus Andersson,
  SIL Open Font License 1.1 (https://rsms.me/inter, https://openfontlicense.org).
- `Mansalva-Regular.ttf`: Mansalva by Carolina Short, SIL Open Font License 1.1
  (https://fonts.google.com/specimen/Mansalva), for what is written by hand. It has no
  Cyrillic, so those letters are of Shantell Sans Medium by the Shantell Sans Project Authors
  (https://github.com/arrowtype/shantell-sans), under the same licence, at 90% and put in it
  with `fonttools`.
- `SofiaSansExtraCondensed-Black.ttf`: Sofia Sans by the Sofia Sans Project Authors
  (https://github.com/lettersoup/Sofia-Sans), SIL Open Font License 1.1, for the headline
  on the story of a match (`match_story.py`).
- `JetBrainsMono-Bold.ttf`: JetBrains Mono by JetBrains, SIL Open Font License 1.1
  (https://github.com/JetBrains/JetBrainsMono), for what a machine has printed
  (`road_story.py`). It has only the Latin, the Greek and the Cyrillic letters, the
  punctuation and the euro, cut out of the whole font with `fonttools`.
- `EBGaramond-Medium.ttf`: EB Garamond by Georg Duffner and Octavio Pardo, SIL Open Font
  License 1.1 (https://github.com/octaviopardo/EBGaramond12), for the business cards
  (`business_card()` in `og_cards.py`). It is cut down to the same letters as JetBrains Mono.
- `logo.png`: `static/img/logo.svg` rendered at 512px. Static files are not
  readable by the app on App Engine, so the copy lives here.
- `clubs/*.png`: the club icons in `static/img/clubs/*.svg` rendered at
  160px, for the History, Agents and member share cards. Re-render a club's
  PNG whenever its SVG changes or a club is added (any headless browser
  screenshot of the SVG at 160x160 with a transparent background works).
- `camps/*.jpg`: the places in `static/img/camps/*.svg` at 640x360, for the share image of
  the Finals (`finals_card()` in `og_cards.py`). Take one again when its SVG changes.
- `courts/*.webp`: what is behind the court of each Slam and of the Finals on Poures TV, for the
  story of a live match (`live_story.py`): `static/img/courts/*.svg` at 1320x240, without the
  crown of `finals`, and for `new-york` the left 1320px of `static/img/nyc/manhattan.svg` over
  the sky of its court (`--ct-sky` in `courts.css`), as WebP pictures (quality 84). Take one
  again when its SVG changes.
- `chess/*.png`: the chess pieces in `static/img/chess/*.svg` at 288px, for
  the Chess scene (`og_scenes.py`); credits and licence in the README there.
- `gods/*.jpg`: the champions on the share picture of a chess player (`god_card()` in
  `og_cards.py`), the photos of `static/img/chess/gods/` in black and white; credits and
  licences in `static/img/chess/README.md`.
- `chips/*.png`: the club's own poker chips as they lie on a table, four turns of each, for
  the Poker scene (`og_scenes.py`). `bin/poker_chips.py` draws them.
- `founder-mark.png`: `static/img/founder-mark.svg` at 160px, drawn on
  founders' photos in their player card.
- `trophy.png`: Bootstrap Icons' `trophy-fill.svg` (MIT) in white at 320px,
  for the poster of a Slam's draw (`slam_poster.py`), which tints it.
- `races/*.png`: the Bootstrap Icons (MIT) of the four Warcraft III races in
  `races.py` (`shield-fill`, `hammer`, `snow2`, `moon-stars-fill`) in white
  at 160px, for the banners of the Warcraft III share image (`og_scenes.py`).
- `bet/*.png`: the drawings on the share images of the bets (`main/bet_places.py`).
- `legends/*.jpg`: the photos on the share images of the hidden tributes;
  credits and licences in `static/img/legends/README.md`.
- `academy/mark.png`: `static/img/academy/mark.svg` at 240px, for the picture of a diploma
  (`diploma_card()` in `og_cards.py`).
- `pages/*`: the drawings on the share images of `og_cards.py`, which says where
  each comes from. An SVG next to a PNG is its source: 660px wide for the teapot,
  500 for the TV, 400 for the egg and the padlock, 104 for the small eggs, 440 for the clipboard of
  the teams, 640 for the watermark of the business cards. The envelope and the lights say how they
  are taken in their own SVG, and so do the folder of the contracts and every drawing of `SCENES`:
  a 1200x630 browser screenshot of it, as a WebP picture (quality 92).
  `fans.webp` is `cheer()` and two rows of `fan()` of `templates/macro/fans.html`, a 1200x630
  browser screenshot with nothing behind it, as a WebP picture (quality 88).
  `station.webp` is `studio()` of `templates/macro/station.html` with the light of its sign on,
  690x630, and its left side fades. `static/img/poures-radio.png` is the same, for the locked screen
  of a phone.
  `guide.webp` is the drawing on top of the guide (`drawings/cover.excalidraw`) with its words in
  Greek, a browser screenshot of `.book-cover` 650px wide with nothing behind it, as a WebP
  picture without loss. Take it again when that drawing changes.
  `academy.png` is one of `logo(words=false)` in `templates/macro/academy.html`, 640px wide,
  `seal.png` is `static/img/seal.svg` at 220px, and `chips.jpg` is taken by
  `bin/poker_chips_scene.py`. `pass.webp` is `card()` of `templates/macro/mtv_pass.html` with no
  name on it, 860px wide and turned by 3 degrees to the left around the middle of the name, which is
  where `PASS` in `og_cards.py` says, over rays of `--oc-cyan-4` and `--oc-cyan-5` (WebP, quality
  90). Take it again when the pass changes.
  `box-icons.png` has the Bootstrap Icons (MIT) of a pass, for its story (`box_story.py`, `ICONS`):
  96px each, one next to the other, with only how much of every pixel they cover.
  `diploma.webp` is the paper of a diploma of the Academy with its frame,
  `static/img/academy/frame.svg`, at 1200x630, and `diploma-seal.png` is
  `static/img/academy/seal.svg` at 260px.
- `road/*.png`: the potato and its things on the stories of `road_story.py`. Each SVG is next
  to its PNG but for `fans`, `top` and `rider`, which are on the page too and so in
  `static/img/road/`. `bicycle` is the one of Bootstrap Icons (MIT) in white at 160px, the
  others are 300px wide for `cup`, 360 for `ring`, 400 for `top`, 420 for `shock`, 460 for
  `astro`, 480 for `station`, 640 for `rider` and 3040 for the eight `fans`, one next to the
  other, saved with 256 colours.
- `animals.zip`: whoever runs or rides as the animal that they are (`animals.py`), by its key,
  for the share image of each one (`animal_card()` in `og_cards.py`), and `herd` for all of them:
  1200x630 browser screenshots of `animal()` in `templates/macro/athlete_animal.html`, 68% as
  tall as the picture and 24% from its right end, over `scene()` in
  `templates/macro/athlete_scene.html`, as WebP pictures (quality 82), stored as they are. Take
  one again when its look changes, and raise `ANIMALS` in `og_cards.py`.
- `shirt/*`: the T-shirt of the tour (`tour_shirt.py`). `front.png` and `back.png` are what is
  printed on it, 300 dots to the inch, with nothing where the shirt shows. `worn.png` is where an
  old print has cracked. `wall.jpg` is the back on a wall with no nights on it yet, `light.jpg`
  how light a print is on each part of that, and `wall.json` which part of a print goes where.
  For a story `over.jpg` is the wall over that one, and `card.webp` what a shop would have there.
  The front on the same wall is `static/img/shirt/front.webp`. They were drawn with Python
  (`shapely`) and photographed in Blender, by scripts that aren't here. The name of the band is
  in New Rocker by Pablo Impallari, Brenda Gallo and Rodrigo Fuenzalida, SIL Open Font License
  1.1 (https://fonts.google.com/specimen/New+Rocker).
- `summit_shirts/*`: the T-shirts of `summit_shirts.py`. `rock.png`, `poker.png`, `tennis.png` and
  `first.png` are what is the same on every shirt of a style, as big as it is printed (28
  centimetres wide, 300 dots to the inch), and every pixel is the number of an ink (`INKS`).
  `black.webp`, `green.webp`, `cream.webp` and `navy.webp` are the empty shirts, `light.webp` how
  light a print is on each part of the chest, and `shirt.json` which part of a print goes where.
  They were drawn with Python (`shapely`) and photographed in Blender, by scripts that aren't
  here. The letters are New Rocker (see above), Rye by Nicole Fally for Sorkin Type
  (https://fonts.google.com/specimen/Rye) and Shrikhand by Jonny Pinhorn
  (https://fonts.google.com/specimen/Shrikhand), all three SIL Open Font License 1.1, and those
  of the posters and of `match_story.py`.
- `summit_posters/crew.png`: the potatoes on the posters of the summits (`summit_posters.py`),
  one next to the other with the twelve colours of `TONES`, and `crew.json` which one is where:
  its left, top, width and height, and the spot between its feet. They were drawn with Python
  (`shapely`) by scripts that aren't here. The letters of the posters are Big Shoulders by the
  Big Shoulders Project Authors (https://github.com/xotypeco/big_shoulders), SIL Open Font
  License 1.1, in `BigShoulders-Black.ttf` and `BigShoulders-Bold.ttf`.

  The mountains behind them come from the [Terrain Tiles](https://github.com/tilezen/joerd) of
  Mapzen, on AWS (`terrain.py`). ArcticDEM terrain data: DEM(s) were created from DigitalGlobe,
  Inc., imagery and funded under National Science Foundation awards 1043681, 1559691 and
  1542736. Australia © Commonwealth of Australia (Geoscience Australia) 2017. Austria © offene
  Daten Österreichs, Digitales Geländemodell (DGM) Österreich. Canada contains information
  licensed under the Open Government Licence, Canada. Europe produced using Copernicus data and
  information funded by the European Union, EU-DEM layers. Global ETOPO1: U.S. National Oceanic
  and Atmospheric Administration. Mexico: INEGI, Continental relief, 2016. New Zealand
  Copyright 2011 Crown copyright (c) Land Information New Zealand and the New Zealand
  Government (All rights reserved). Norway © Kartverket. United Kingdom © Environment Agency
  copyright and/or database right 2015, all rights reserved. United States 3DEP (formerly NED)
  and global GMTED2010 and SRTM courtesy of the U.S. Geological Survey.
- `band/*.webp`: what is behind the words on the stories of a band (`band_story.py`), 1080x1920
  browser screenshots of what Poures TV has already: the stages and the teacher in
  `templates/macro/gigs.html`, the show in `templates/tv/spot/halftime.html`, and the disc in
  `templates/macro/tracks.html` alone, 720px wide (`record`). The walls behind them are those of
  `gigs.css`, only taller, with a crowd in front, and a `-plan` is the same stage in white lines
  on blue. WebP pictures (quality 86, the plans without loss in 64 colours). Take one again when
  its drawing changes.
- `flags.zip`: every flag of `flag-icons` (MIT) for the names of the teams, the 4x3
  SVGs as 200x150 WebP pictures (quality 75), stored as they are. After a new version
  of `flag-icons` make it again, with any headless browser that draws an SVG.

`static/img/clubs/agents-invitation.jpg` is what the link of an invitation to the
Agents shows. It is not drawn here: it is a 1200x630 browser screenshot of `offer()` in
`templates/agents/art.html` over their green rain, saved as JPG. Take it again
whenever that drawing changes, and raise the `v` in `control/invite.py`.

`static/img/lounge/` has what the link of `/lobby/` shows, one for each season: a 1200x630 browser
screenshot of its room (`templates/lobby/room.html`) as a visitor finds it, without what hangs under
the TV, saved as JPG. Take all four again when the room changes, and raise the `v` in
`control/lobby.py`.

`static/img/tv/mtv.jpg` is what the link of Poures MTV shows: a 1200x630 browser screenshot of
`logo()` in `templates/macro/mtv.html`, with the name of the channel next to it, saved as JPG.
Take it again when the sign changes, and raise the `v` in `control/tv.py`.
