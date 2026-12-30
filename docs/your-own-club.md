# Your own club

Got friends who play something and argue about who's best? Take this and make it
yours. It's MIT licensed: change anything, ask nobody. If you make something the
rest of us would like, a pull request is welcome.

You need a GitHub account, a Google Cloud account with billing turned on, and
someone who isn't scared of a terminal, or an AI agent. A few friends won't use
much, but check Google's prices and set a budget alert.

## 1. Fork it and try it

Get it running on your computer first: [code.md](code.md#run-it).

## 2. Take us out

The repository has our story in it. Yours should have your own.

- `main/config.py`: name, founding date, address, description. Empty
  `ANALYTICS_ID`, or your visitors get counted as ours.
- `main/static/img/logo.svg`, the icons next to it and `main/og/logo.png`.
- **Our people's results.** Empty `main/chess/games.pgn` and
  `main/chess/evals.json` (to `{}`), and `main/garmin/records.json`. Delete
  `.github/workflows/chess.yml`, or point `bin/chess_update.py` at your site.
- **Our people in the code.** `main/mentors.py` and `main/bet.py` name members of
  ours, and a few more files have a username of ours in them. Take them all out,
  with what hangs from them.
- `main/bet_places.py` has the restaurants of our town, and `main/flags.py` a country of our
  own, for whoever hasn't picked another one. Put in yours.
- `main/templates/history.html`, the club pages and `rules.html`: write your own.
- The clubs you want, in `main/clubs.py`. Tennis is wired in deep, so if you don't
  play it, that is the big job.
- Greek is the original language; English, Spanish, Danish and Russian are the
  translations. If you don't need Greek, the easy way is to make English the
  default and leave the Greek alone.
- The photos have their own licences: see the README next to them.

Then search for `poures` and see what is left. Some tests check our words and
will want changing too.

## 3. Put it online

Make a Google Cloud project with an App Engine app and a Firestore database in
**Datastore mode**. Then run this once, in
[Cloud Shell](https://shell.cloud.google.com/), with your names on top. It lets
GitHub deploy without a password.

    PROJECT_ID=your-project
    REPO=you/your-club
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
    gcloud iam workload-identity-pools providers create-oidc club \
      --project=$PROJECT_ID --location=global --workload-identity-pool=github \
      --issuer-uri=https://token.actions.githubusercontent.com \
      --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
      --attribute-condition="assertion.repository == '$REPO'"

    POOL=$(gcloud iam workload-identity-pools describe github \
      --project=$PROJECT_ID --location=global --format="value(name)")
    gcloud iam service-accounts add-iam-policy-binding $SA --project=$PROJECT_ID \
      --role=roles/iam.workloadIdentityUser \
      --member="principalSet://iam.googleapis.com/$POOL/attribute.repository/$REPO"

    echo "GCP_PROJECT_ID=$PROJECT_ID"
    echo "GCP_SERVICE_ACCOUNT=$SA"
    echo "GCP_WORKLOAD_IDENTITY_PROVIDER=$POOL/providers/club"

On GitHub, add those last three under Settings > Secrets and variables > Actions >
**Variables**. Turn on Actions for your fork and push to `main`: it deploys. The
`deploy:gae` line in `package.json` still has our project's name; change it.

Turn on the daily backups too:

    gcloud firestore backups schedules create --database='(default)' \
      --recurrence=daily --retention=14w --project=$PROJECT_ID

## 4. Open the doors

1. Sign in with the Google account that owns the project. As long as step 2 isn't
   done, that makes you admin. After it, admins are made in Admin > Members.
2. Admin > Sign-in explains how to make the Google keys and takes them.
   Photos come from Google Photos, so also turn on the
   [Photos Picker API](https://console.cloud.google.com/apis/library/photospicker.googleapis.com).
   To add friends from your Google Contacts, the
   [People API](https://console.cloud.google.com/apis/library/people.googleapis.com) as well.
3. Pick a second admin and let them into the Google project too:
   [Two admins, always](admin.md#two-admins-always).
4. Add your friends, put them in Tennis and log the first match. Whoever signs up on their
   own asks for a club, and its captain says yes or no. Until a club has a captain, that is
   you. If nobody should ask for now, put the clubs in `LOCKED` in `main/clubs.py`.
5. Write what only the admins should know in Admin > The admins' letter, not in
   the repository. The next admin finds it sealed.
6. Write your own house rules before the first argument, not after.

## 5. Look after your friends' data

It's your site now, so their emails, phones and birthdays are your job. In Europe
that means GDPR. We're not lawyers, but this goes a long way:

- Ask people before you add them, and tell them what the site keeps.
- Collect only what you use. The phone and the birthday are optional.
- Show and delete someone's data when they ask ([admin.md](admin.md#member-data)).
- Never put real people in the code, the tests or a public issue.
- Results and names on the ranking are public. If your friends don't want that,
  you'd have to add a sign-in in front of them: the site has no switch for it.
