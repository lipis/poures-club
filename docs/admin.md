# Running the site

Most days there is nothing to do.

## Day to day

Everything is under **Admin** in the account menu.

- **Someone new signs up.** They start as a Prospect. Put them in Tennis if they
  play, or lift the Prospect tag on their page.
- **Someone will never find the sign-up.** Add them with their Google email. Their
  first sign-in finds the account.
- **A club needs a captain.** Pick one on the member's page. Captains can hand
  over to somebody else themselves.
- **A match is wrong.** Open it and press Edit. The ranking follows by itself.
- **A poker night was deleted.** It can come back for 30 days, from Admin > Poker.
- **The Elo looks odd.** Look at `/admin/check/`, then run the recalibration from
  the Admin home. It takes a while and changes nothing that was right.

Turn on notifications on your phone, or you won't hear when someone joins.

## Deploys

Merging to `main` tests the code and puts it live in a few minutes. All the
deploys of a week share one App Engine version, named like `2026-w52`.

**To go back:** GitHub > Actions > Deploy, open the last good run and pick
**Re-run all jobs**. Then revert the bad change on `main`, or the next merge
brings it back.

**To try a branch:** Actions > Deploy > Run workflow, without **promote**. It goes
to a version called `preview` that gets no visitors. It uses the live data, so
look but don't touch.

## By themselves

| When | What |
| --- | --- |
| Every day | ranking, reminders, clean-ups (`main/cron.yaml`) |
| Every Monday | new chess games, through a pull request that merges itself |
| By hand | Garmin records: the steps are on top of `bin/garmin_snapshot.py` |

The chess job needs one GitHub setting: Settings > Actions > General > "Allow
GitHub Actions to create and approve pull requests".

## Member data

The datastore holds emails, phone numbers and birthdays. Treat them the way
you'd want yours treated.

- Exports from the admin API (`/api/v1/admin/user/`) have all of it. Keep them in
  `data/`, which git ignores, and delete them when you're done.
- Someone asks what you have on them, or wants to leave? Show them, or delete
  them in Admin > Members. Their matches stay under "Former member". Deleted data
  is still in the backups until those run out.

## Backups

Google copies the whole datastore every day and keeps each copy for 14 weeks. To
see them (with your own project's name):

    gcloud firestore backups list --project=PROJECT

**To get something back**, restore next to the live data, never over it, and copy
only what was lost:

    # 1. the backup, into a new database (use its full name from the list)
    gcloud firestore databases restore --project=PROJECT \
      --source-backup=FULL_BACKUP_NAME --destination-database=restored

    # 2. what you need, into a private bucket in the backup's location
    gcloud storage buckets create gs://PROJECT-restore --project=PROJECT \
      --location=LOCATION --uniform-bucket-level-access --public-access-prevention
    gcloud firestore export gs://PROJECT-restore/export --project=PROJECT \
      --database=restored --collection-ids=Match

    # 3. and from there into the live site
    gcloud firestore import gs://PROJECT-restore/export --project=PROJECT \
      --database='(default)' --collection-ids=Match

Step 3 overwrites anything with the same key, so later edits to those are lost.
The names to copy are the classes in `main/model/`. After matches, run the
recalibration. Then delete the bucket and the `restored` database, reading the
name twice:

    gcloud storage rm --recursive gs://PROJECT-restore
    gcloud firestore databases delete --database=restored --project=PROJECT
