# Deploy

Good news: you'll probably never have to do any of this. Merge to `main` and
the site updates itself. The rest is here for the day something needs a replay.


## Automatic

- `.github/workflows/test.yml` builds the assets and runs the tests on every
  pull request and on `main`. Its `test` check must pass to merge.
- `.github/workflows/deploy.yml` deploys `main/` (with `app.yaml`,
  `cron.yaml` and `index.yaml`) to App Engine project `poures-tour` and
  promotes it on every push to `main`.
- You can also run Deploy from **Actions > Deploy > Run workflow** for any
  branch. Tick **promote** to send it live. Without it, it goes to the version
  `preview`, which gets no traffic and is replaced each time.

`main` is protected by a ruleset: no force pushes or deletion, changes only
through pull requests, and the `test` check must pass.

### One version a week

Every deploy of a week (Monday to Sunday, Athens time) goes into the same App
Engine version, named like `2026-w52`, and replaces what was there. Each deploy
still has its own stamp, `main/deployed.txt`, which busts the caches of static
files.

### Going back

- To an earlier deploy: **Actions > Deploy**, open the run that was fine and
  pick **Re-run all jobs**. It puts that code back in a few minutes. Then
  revert the bad change on `main`, or the next merge brings it back.
- To last week, at once: send all traffic to last week's version, under
  **Versions** in the Google Cloud console.

## By hand

    pnpm deploy:gae

This builds the minified assets and runs `gcloud app deploy` for
`main/app.yaml`, `main/cron.yaml` and `main/index.yaml` on `poures-tour`.

## One-time Google Cloud setup

Already done for `poures-tour`. Kept here in case it ever needs a replay.
Deploys are keyless, through Workload Identity Federation.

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
The job runs in the `production` environment.

## Weekly chess games

`.github/workflows/chess.yml` runs every Monday at 08:00 Athens time (or by
hand from the Actions tab). It runs `bin/chess_update.py --months 2`, which
adds the last two months of games of every member with a chess.com username
on their profile (from `/clubs/chess/usernames.json`; new names get their
whole history), and
updates the "As of" date. Then `bin/chess_evals.py` runs Stockfish on the
last position of each new game into `main/chess/evals.json`, the evaluation
bar next to the finished boards. The change goes through a pull request: the
workflow starts `test` on it, writes the result on the commit as the `test`
status when it passes (main's ruleset doesn't count a run started this way),
merges it, then starts a deploy.

It needs one repository setting: Settings > Actions > General > Workflow
permissions > "Allow GitHub Actions to create and approve pull requests".

## Admin actions after a deploy

Admin > Actions has one-off jobs, such as the Elo recalibration. Their
status is stored in the app Config and shown on the Admin pages.

## JSON exports (admins only)

- https://poures.club/api/v1/admin/match/?limit=-1
- https://poures.club/api/v1/admin/user/?limit=-1

Exports contain players' emails and phone numbers. Save them under `data/`,
which is git-ignored, and never commit them.

## Backups

Google backs up the whole datastore every day and keeps each copy for 14
weeks (Firestore scheduled backups, on since 22 December 2026). Nothing in
this repo runs them. Whoever owns `poures-tour` checks them from **Backups**
under Google Cloud on the Admin home (then **View backups** in the row of
`(default)`), or in
[Cloud Shell](https://shell.cloud.google.com/?project=poures-tour):

    gcloud firestore backups schedules list --database='(default)' --project=poures-tour
    gcloud firestore backups list --project=poures-tour

### Getting data back

Deep breath. Nobody has had to do this yet, so take it one step at a time. A backup goes
into a new database next to the live one, never over it. From there, only
what was lost is copied back.

1. Restore the backup from before the mistake. `backups list` prints its full
   name (`projects/poures-tour/locations/LOCATION/backups/BACKUP_ID`):

       gcloud firestore databases restore --project=poures-tour \
         --source-backup=FULL_BACKUP_NAME --destination-database=restored

2. Make a private bucket in the same `LOCATION` and export the kinds you need
   (`Match`, `User`, `Slam`, `PokerNight`...; the names are the classes in
   `main/model/`):

       gcloud storage buckets create gs://poures-tour-restore --project=poures-tour \
         --location=LOCATION --uniform-bucket-level-access --public-access-prevention
       gcloud firestore export gs://poures-tour-restore/export --project=poures-tour \
         --database=restored --collection-ids=Match

3. Import them into the live database. Entities with the same key are
   **overwritten** with the older copy, so anything edited since the backup
   goes back too. Entities added since then stay:

       gcloud firestore import gs://poures-tour-restore/export --project=poures-tour \
         --database='(default)' --collection-ids=Match

4. After importing matches, run the Elo recalibration from the Admin
   home, then look at `/admin/check/`.
5. Delete the bucket and the `restored` database. Both hold players' emails
   and phone numbers. Read the database name twice before you press Enter:

       gcloud storage rm --recursive gs://poures-tour-restore
       gcloud firestore databases delete --database=restored --project=poures-tour
