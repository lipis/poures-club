Assets for the share images drawn by `og_image.py` (served by `control/og.py`).

- `Inter-Medium.ttf`, `Inter-ExtraBold.ttf`: Inter by Rasmus Andersson,
  SIL Open Font License 1.1 (https://rsms.me/inter, https://openfontlicense.org).
- `logo.png`: `static/img/logo.svg` rendered at 512px. Static files are not
  readable by the app on App Engine, so the copy lives here.
- `clubs/*.png`: the club icons in `static/img/clubs/*.svg` rendered at
  160px, for the History, Agents and member share cards. Re-render a club's
  PNG whenever its SVG changes or a club is added (any headless browser
  screenshot of the SVG at 160x160 with a transparent background works).
- `founder-mark.png`: `static/img/founder-mark.svg` at 160px, drawn on
  founders' photos in their player card.
- `trophy.png`: Bootstrap Icons' `trophy-fill.svg` (MIT) in white at 320px,
  for the poster of a Slam's draw (`slam_poster.py`), which tints it.
- `races/*.png`: the Bootstrap Icons (MIT) of the four Warcraft III races in
  `races.py` (`shield-fill`, `hammer`, `snow2`, `moon-stars-fill`) in white
  at 160px, for the banners of the Warcraft III share image (`og_scenes.py`).
- `legends/rafa.jpg`: the photo on Rafa Nadal's share card, by Yann Caradec,
  CC BY-SA 2.0; see `static/img/legends/README.md`. Only made smaller.
