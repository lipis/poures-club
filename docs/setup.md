# Setup

## Requirements

| Tool | Version | Used for |
| --- | --- | --- |
| uv | any recent | Python 3.14 (uv fetches it), packages, ruff |
| Node.js | 22 or newer | Vite and the front-end libraries |
| pnpm | 10 (`corepack enable` picks it up) | installing node modules |
| Google Cloud CLI | any recent | only for deploying by hand |

## Run it

    pnpm install          # node modules
    pnpm dev              # build assets on every change, serve http://127.0.0.1:8080/

`pnpm dev` runs Vite in watch mode (styles and scripts rebuild into
`main/static/dist/` on every save; reload the page to see them) next to
`python3 run.py -s`, which makes the Python venv with uv and starts
`devserver.py`: the Flask app with in-process App Engine API stubs. The
datastore is saved in `temp/storage/` and deferred tasks run in the
background.

Sign in with the "Είσοδος" link and type any email. Tick "administrator" to
get the admin pages. Delete `temp/storage/` to start with an empty datastore.

The local datastore starts empty, like the courts at 7 am on a Sunday. Add a
few users, make them players in Admin, and log some matches to see the
ranking move. Hand yourself a few bagels, nobody's watching.

## Tests

    python3 run.py -t     # all tests (tests/*_test.py)

CI runs exactly this, after `pnpm build`. The tests use the App Engine
testbed, so they need the venv from `python3 run.py -d`.

CI also runs ruff and Biome, so run them before you push:

    uv run ruff check --fix .   # Python lint
    uv run ruff format .        # Python format
    pnpm fix                    # TypeScript and JSON lint + format (Biome)
    pnpm check                  # Biome, plus the TypeScript type check (tsc)

Pure modules such as `main/rating.py`, `main/records.py` and
`main/match_split.py` are tested without App Engine.

## Other commands

    python3 run.py -d     # uv sync into temp/venv (pyproject.toml + uv.lock)
    python3 run.py -c     # check that the tools are installed
    pnpm build            # minified assets in main/static/dist/

Vite (`vite.config.js`) builds one entry, `main/static/src/main.ts`: the
styles (`style/style.css`) and the scripts, plus the fonts, icons and flags
they use, all with hashed file names. Templates link them with
`{{asset('main.ts')}}` (`main/assets.py` reads `main/vite-manifest.json`).
The CSS base (grid, forms, buttons...) is in `main/static/src/style/base/`,
the parts of Bootstrap 3 + Cosmo the site uses.

## Data

Never commit real player data. Admin JSON exports contain emails and phone
numbers: keep them under `data/`, which is git-ignored. The repository is
public.
