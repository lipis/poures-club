# Scripts

Run them from the top of the repository. Each one says on its first lines what it
does, what it needs and how to run it.

| Script | What it does |
| --- | --- |
| `dev.js` | runs the site on your computer: `pnpm dev` |
| `chess_update.py` | gets the members' new games from chess.com |
| `chess_evals.py` | lets Stockfish read every move of the new ones, for the chess page and the profiles |
| `garmin_snapshot.py` | saves the members' public Garmin records |
| `tour_scenes.py` | draws the backgrounds of the tour |
| `summits_map.mjs` | draws the map of the summits |

GitHub runs the two chess ones every Monday. The rest are run by hand, when
something they draw or save has changed.
