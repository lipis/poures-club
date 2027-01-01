The fonts that no package has. `typography.css` puts them on the pages; the rest come from
Fontsource, in `node_modules/`.

- `excalifont-latin.woff2`, `excalifont-greek.woff2`, `excalifont-cyrillic.woff2`: Excalifont by
  Excalidraw (https://plus.excalidraw.com/excalifont), SIL Open Font License 1.1 (`OFL.txt`), for
  the drawings of the guide. They are three of the files in `dist/prod/fonts/Excalifont/` of the
  package `@excalidraw/excalidraw` 0.18, as they are.
- `poures-hand.woff2`: Δ and Ω, which Excalifont doesn't have. `bin/guide_letters.py` writes them,
  in the same hand and under the same licence.
