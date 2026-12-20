# Setup

## Requirements

| Tool | Version | Used for |
| --- | --- | --- |
| uv | any recent | Python 3.14 (uv fetches it), packages, ruff |
| Node.js | 18 or newer (CI uses 22) | gulp, Less and the front-end libraries |
| Yarn | 1.x | installing node modules |
| Google Cloud CLI | any recent | only for deploying by hand |

## Run it

    yarn install          # node modules, front-end libraries, Python venv
    gulp                  # build assets and start http://127.0.0.1:8080/

`gulp` runs `python3 run.py -s`, which starts `devserver.py`: the Flask app
with in-process App Engine API stubs. The datastore is saved in
`temp/storage/` and deferred tasks run in the background.

Sign in with the "Είσοδος" link and type any email. Tick "administrator" to
get the admin pages. `gulp flush` clears the local datastore.

The local datastore starts empty, like the courts at 7 am on a Sunday. Add a
few users, make them players in Admin, and log some matches to see the
ranking move. Hand yourself a few bagels, nobody's watching.

## Tests

    python3 run.py -t     # all tests (tests/*_test.py)

CI runs exactly this, after `yarn gulp build`. The tests use the App Engine
testbed, so they need the venv from `python3 run.py -d` (or `yarn install`).

CI also runs ruff, so run it before you push:

    uv run ruff check --fix .   # lint
    uv run ruff format .        # format
Pure modules such as `main/rating.py`, `main/records.py` and
`main/match_split.py` are tested without App Engine.

## Other commands

    python3 run.py -d     # uv sync into temp/venv (pyproject.toml + uv.lock)
    python3 run.py -c     # check that the tools are installed
    gulp build            # minified assets in main/static/min/
    gulp help             # list every gulp task

Front-end libraries come from npm (`package.json`) and are copied to
`main/static/ext/` by `gulp copy_bower_files`, keeping gae-init's old bower
layout.

## Data

Never commit real player data. Admin JSON exports contain emails and phone
numbers: keep them under `data/`, which is git-ignored. The repository is
public.
