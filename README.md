# Poures Club

Elo ranking, match log and head-to-heads for the Poures Club tennis crew.
Live at https://poures.club.

Poures started around 2001 in an internet cafe in Thessaloniki and has had
many "clubs" since: Warcraft III, beach volley, poker, chess, running, biking
and, since March 2021, tennis. This repo is the tennis app, plus a history of
the crew with a chess page built from our chess.com games.

Made by [Lipis](https://lipis.dev).

> **Still running on [gae-init](https://lipis.dev/gae-init)** (6.2.1), the
> Flask + Google App Engine starter. It ran on the App Engine Python 2.7
> runtime from 2021 until Google blocked Python 2.7 deploys on 31 January
> 2026, and now runs on Python 3.12 with the App Engine bundled services, so
> the datastore models, deferred tasks and Google sign-in work as before. The
> Python 2.7 setup lives in the git history if you ever need it.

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

### Deploy from GitHub

`.github/workflows/test.yml` runs the tests on every pull request.
`.github/workflows/deploy.yml` deploys `main/` to App Engine and promotes it
on every push to `main`. You can also run it from **Actions > Deploy > Run
workflow** for any branch: that version gets no traffic unless you tick
**promote**.

One-time Google Cloud setup (keyless, Workload Identity Federation):

    PROJECT_ID=poures-tour
    REPO=lipis/poures-club
    SA=github-deploy@$PROJECT_ID.iam.gserviceaccount.com

    gcloud services enable iamcredentials.googleapis.com cloudbuild.googleapis.com \
      artifactregistry.googleapis.com appengine.googleapis.com --project=$PROJECT_ID

    gcloud iam service-accounts create github-deploy --project=$PROJECT_ID

    for ROLE in appengine.appAdmin storage.admin cloudbuild.builds.editor \
        artifactregistry.reader cloudscheduler.admin datastore.indexAdmin \
        serviceusage.serviceUsageConsumer; do
      gcloud projects add-iam-policy-binding $PROJECT_ID \
        --member=serviceAccount:$SA --role=roles/$ROLE --condition=None
    done
    gcloud iam service-accounts add-iam-policy-binding \
      $PROJECT_ID@appspot.gserviceaccount.com --project=$PROJECT_ID \
      --member=serviceAccount:$SA --role=roles/iam.serviceAccountUser

    gcloud iam workload-identity-pools create github \
      --project=$PROJECT_ID --location=global --display-name="GitHub Actions"
    gcloud iam workload-identity-pools providers create-oidc poures-club \
      --project=$PROJECT_ID --location=global --workload-identity-pool=github \
      --issuer-uri=https://token.actions.githubusercontent.com \
      --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
      --attribute-condition="assertion.repository == '$REPO'"

    POOL=$(gcloud iam workload-identity-pools describe github \
      --project=$PROJECT_ID --location=global --format="value(name)")
    gcloud iam service-accounts add-iam-policy-binding $SA --project=$PROJECT_ID \
      --role=roles/iam.workloadIdentityUser \
      --member="principalSet://iam.googleapis.com/$POOL/attribute.repository/$REPO"

    gcloud iam workload-identity-pools providers describe poures-club \
      --project=$PROJECT_ID --location=global --workload-identity-pool=github \
      --format="value(name)"

Then in GitHub, Settings > Secrets and variables > Actions > Variables, add
`GCP_WORKLOAD_IDENTITY_PROVIDER` (the last command's output) and
`GCP_SERVICE_ACCOUNT` (`github-deploy@poures-tour.iam.gserviceaccount.com`).
The job runs in the `production` environment, so you can add required
reviewers there under Settings > Environments.

## Elo

Matches are the source of truth. `Day` and `Elo` entities are rebuilt from
them, from the earliest changed date onwards, whenever a match is created,
edited, moved or deleted. The maths lives in `main/rating.py` and runs
without App Engine. `/progress/` shows every player's Elo over time.

## Chess

Every finished [chess.com](https://www.chess.com) game played between two
Poures lives in the repo, so the history stays ours even if an account goes.

| File | What it is |
| --- | --- |
| `main/chess/games.pgn` | all the games, oldest first, exactly as chess.com exports them |
| `main/chess_club.py` | the players (chess.com username and name) and the head-to-head counts |
| `bin/chess_update.py` | downloads the games again from the chess.com public API |

`/history/chess/` (the chess tile on the History page) shows one
head-to-head table counted from the PGN when the app starts, and
`/history/chess/poures.pgn` downloads the whole file. Games still being
played are left out until they finish.

Players: Lipis (`lipis`), Stavros (`samanat`), Kostas (`trooper8`), Christos
(`chris-top`), Ioannis (`itsouk`) and Stefanos (`Dr_S_prime`).

To bring the games up to date (from time to time, no API key needed):

    python3 bin/chess_update.py      # rewrites main/chess/games.pgn
    python3 run.py -t                # checks the PGN still adds up
    git add main/chess/games.pgn && git commit -m "Chess: update games"

To add a player, add their chess.com username (in lower case) and name to
`PLAYERS` in `main/chess_club.py`, the English name to `main/i18n.py`, and run
the update.

## JSON export (admins only)

- https://poures.club/api/v1/admin/match/?limit=-1
- https://poures.club/api/v1/admin/user/?limit=-1

Exports contain players' emails and phone numbers. Save them under `data/`,
which is git-ignored, and never commit them.
