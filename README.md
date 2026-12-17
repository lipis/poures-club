# Poures Tennis Tour

For local tennis clubs with Elo ranking. Live at https://poures.club.

This project is based on [gae-init](https://github.com/gae-init/gae-init)
(6.2.1). It ran on the App Engine Python 2.7 runtime from 2021 until Google
blocked Python 2.7 deploys on 31 January 2026. It now runs on Python 3.12 with
the App Engine bundled services, so the datastore models, deferred tasks and
Google sign-in work exactly as before. The Python 2.7 setup is kept in
[`legacy/python27/`](legacy/python27/) for reference.

## Requirements

| Tool | Version | Used for |
| --- | --- | --- |
| Python | 3.12 | the app, tests and the local server |
| Node.js | 18 or newer | gulp, LESS and the front-end libraries |
| Google Cloud CLI | any recent | deploys only (`gcloud app deploy`) |

## Development

    yarn install          # node modules, front-end libraries, Python venv
    gulp                  # build assets and start http://127.0.0.1:8080/

`gulp` runs `python3 run.py -s`, which starts `devserver.py`: the Flask app with
in-process App Engine API stubs (datastore saved in `temp/storage/`, deferred
tasks run in the background). Sign in with the "Είσοδος" link and pick any
email; tick "administrator" to get the admin pages. `gulp flush` clears the
local datastore.

Other helpers:

    python3 run.py -d     # create temp/venv and install main/requirements.txt
    python3 run.py -t     # run the tests (tests/*_test.py)
    python3 run.py -c     # check that the tools are installed
    gulp build            # minified assets in main/static/min

Front-end libraries (Bootstrap 3, Bootswatch Cosmo, Font Awesome 4, jQuery,
Moment) used to come from bower. They now come from npm and are copied to
`main/static/ext/` with the same layout by `gulp copy_bower_files`.

## Deploy

    gulp deploy --project=poures-tour

This builds the minified assets and runs `gcloud app deploy main/*.yaml`.
After the first deploy of the Elo fixes, run the one-time **Elo
recalibration** from Admin > Actions. Its status (Not run yet, Running, Done)
is stored in the app Config and shown on the Admin and App Config pages.

## Elo

Matches are the source of truth. `Day` and `Elo` entities are rebuilt from
them, from the earliest changed date onwards, whenever a match is created,
edited, moved or deleted. The maths lives in `main/rating.py` and runs
without App Engine. `/progress/` shows every player's Elo over time.

## JSON links

- https://poures.club/api/v1/admin/match/?limit=-1
- https://poures.club/api/v1/admin/user/?limit=-1
