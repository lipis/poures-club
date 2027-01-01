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
| `garmin_pages.js` | sends the site their last twelve months, from the console of a browser |
| `tour_scenes.py` | draws the backgrounds of the tour |
| `summits_map.mjs` | draws a map of Europe |
| `world_map.mjs` | draws the world that the last twelve months go around |
| `mountain.py` | gets the ground, the runs and the lifts of a mountain of Snow, for its map in 3D |
| `poker_chips.py` | draws the club's poker chips, for the site and for whoever makes the real ones |
| `poker_chips_scene.py` | takes the photos of them, in Blender |
| `guide_drawings.mjs` | makes the pictures of the guide out of their Excalidraw files |
| `radio_songs.mjs` | plays the songs of Poures Radio once, and keeps them as MP3s |
| `guide_letters.py` | writes Δ and Ω in the hand of Excalidraw, which doesn't have them |
| `ready.py` | makes the code and the templates ready for the server |

GitHub runs the two chess ones every Monday, and `ready.py` in every deploy. The rest are
run by hand, when something they draw or save has changed.
