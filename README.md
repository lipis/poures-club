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

### Deploy from GitHub

`.github/workflows/test.yml` runs the tests on every pull request.
`.github/workflows/deploy.yml` deploys `main/` to App Engine. Run it from
**Actions > Deploy > Run workflow**: by default the new version gets no
traffic, so you can open its URL first and then promote it (tick **promote**,
or use App Engine > Versions in the Cloud Console). To deploy and promote on
every push to `main`, set the repository variable `DEPLOY_ON_PUSH` to `true`.

One-time Google Cloud setup (keyless, Workload Identity Federation):

    PROJECT_ID=poures-tour
    REPO=lipis/poures-club
    SA=github-deploy@$PROJECT_ID.iam.gserviceaccount.com

    gcloud services enable iamcredentials.googleapis.com cloudbuild.googleapis.com \
      artifactregistry.googleapis.com appengine.googleapis.com --project=$PROJECT_ID

    gcloud iam service-accounts create github-deploy --project=$PROJECT_ID

    for ROLE in appengine.appAdmin storage.admin cloudbuild.builds.editor \
        artifactregistry.reader cloudscheduler.admin serviceusage.serviceUsageConsumer; do
      gcloud projects add-iam-policy-binding $PROJECT_ID \
        --member=serviceAccount:$SA --role=roles/$ROLE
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

## JSON links

- https://poures.club/api/v1/admin/match/?limit=-1
- https://poures.club/api/v1/admin/user/?limit=-1
