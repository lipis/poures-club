# Scripts

Run them from the top of the repository. Each one says on its first lines what it
does, what it needs and how to run it.

| Script | What it does |
| --- | --- |
| `dev.js` | runs the site on your computer: `pnpm dev` |
| `page_file.py` | leaves a new file for a page that is made of one, where it waits for a yes |
| `chess_update.py` | gets the members' new games from chess.com |
| `chess_evals.py` | lets Stockfish read every move of the new ones, for the chess page and the profiles |
| `garmin_snapshot.py` | saves the members' public Garmin records |
| `tour_scenes.py` | draws the backgrounds of the tour |
| `summits_map.mjs` | draws the map of the summits |
| `poker_chips.py` | draws the club's poker chips, for the site and for whoever makes the real ones |
| `poker_chips_scene.py` | takes the photos of them, in Blender |

GitHub runs the two chess ones every Monday. The rest are run by hand, when
something they draw or save has changed.
