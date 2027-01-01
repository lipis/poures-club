# Running the site

Most days there is nothing to do.

## Two admins, always

The club goes on whoever is in charge. So there are **at least two admins and
never more than three**, and each of them can do everything on this page alone.
The site keeps the number: it won't let the second one go or a fourth one in.

Being an admin on the site isn't enough. The data lives in a Google Cloud
project, and at least two people need to get in there too, each with their own
Google account. Never share a password.

**A new admin**, from somebody who already is one:

1. **The site.** Admin > Members, open them, turn on **Admin**. They count once
   they have signed in.
2. **The data.** [Google Cloud > IAM](https://console.cloud.google.com/iam-admin/iam),
   pick the project, **Grant access**, their Google email, role **Owner**, Save.
   Google calls it "Owner (Legacy)" and keeps it under Basic > View additional
   roles; it works as always. They get an invitation by email and aren't in until
   they accept it.
3. **The bill.** An unpaid bill takes the site down, and being Owner isn't enough
   to fix it. [Google Cloud > Billing](https://console.cloud.google.com/billing),
   pick the account, **Account management**, **Add principal**, role **Billing
   Account Administrator**. That opens everything the account pays for, so the
   club should have one of its own.
4. **The code.** On GitHub, the repository's Settings > Collaborators > **Add
   people**. A repository in a personal account has one owner, so that owner also
   names a [successor](https://github.com/settings/admin).
5. **The address.** Whoever pays for the domain tells the other where it is
   registered and when it runs out.

**Then they try it, on their own:** open Admin, see the backups in Google Cloud
and find the last deploy on GitHub. Ten minutes now, instead of on a bad day.

On GitHub they can merge, deploy and close issues like you. The repository's
Settings stay with its owner.

**Somebody stops?** First the new one, all five steps, then take the old one off
the same places.

## Keep up on GitHub

You don't need to write code to know what is going on.

- **What changed?** The [merged pull requests](https://github.com/lipis/poures-club/pulls?q=is%3Apr+is%3Amerged)
  are the news: each one says in plain words what it does. Merged means live, half
  an hour later or so.
- **What is coming?** The [open pull requests](https://github.com/lipis/poures-club/pulls).
  A draft isn't ready, or waits for a yes.
- **What do we want?** The [issues](https://github.com/lipis/poures-club/issues),
  with a label for each club. Open one for an idea or something broken.
- **Did it go live?** [Actions > Deploy](https://github.com/lipis/poures-club/actions/workflows/deploy.yml):
  the top line is green.
- **Hear about it.** Watch > Custom > Pull requests and Issues, on top of the
  repository. GitHub's phone app has it too.

Everybody on the internet reads all this. No names, phones or anything personal in
an issue or a comment. A problem that is about a person goes to another admin, in
private.

To change something yourself, or with an AI agent: [code.md](code.md#send-a-change).

## Day to day

Everything is under **Admin** in the account menu.

| Page | What it is for |
| --- | --- |
| Admin | what the crew did lately, how many are watching Poures TV, and what waits for you |
| Members | add, edit, merge or delete a member; admins, founders, and who is in which club |
| Departments | who is who, as one tree: every club, Poures TV, Poures MTV, Stoixismash, the Academy, whoever has it and what it is for. The contract on every seat, blank while it is free, how far its owner is with the training, and one tap to give it, move it or take it back. Under it are the open positions |
| Notify | a message to the phones of whoever you pick, if they have notifications on |
| Support | whoever wrote to the support, in the order that they get an answer: what they said, who they are and what else they have asked |
| Players | who is on the tennis ranking |
| Slams & Finals | every tournament, and a new one |
| Forgotten matches | the live tennis matches that closed by themselves: what happened, and how they went. Under them are the deleted ones, to bring back |
| Poker | every night: fix the date and place, delete it, bring it back |
| TV | the ratings of Poures TV: how many are watching each channel now, each live match and the World Championship of chess, and how much the TV was watched by day, hour, show and ad |
| Sign-in | the Google keys |
| Elo check | whether the ranking adds up |
| The admins' letter | what only the admins need to know; you find it sealed the first time you open Admin, and any admin can change it |

- **Someone new signs up.** They are in the lobby and see what a visitor does, until a
  club that they ask for lets them in. Admin has them under **In the lobby**, with the
  clubs that they are at the door of.
- **Someone asks for the diploma of the Academy.** You hear of it, and Admin > Members > Academy
  has them with a **Walk-on** next to their name until its owner has signed. Only the members
  see them. You can read their paper, and everybody else's in `/academy/staff/`, but you can't
  sign one: ask the owner. If nobody knows who it is, tick them and delete them. A tap on
  anybody there opens their page, to write it for them.
- **"No diploma" next to a name** is somebody who was in a box before there was one. They stay
  there, and they are under **Academy** like everybody in a box, from outside or a member. What
  is missing is a signature, theirs or the owner's.
- **Someone wants to get into a club.** They ask with one tap, and its captain answers on
  the club's own page. You can answer in the captain's place, and while a club has no
  captain it rings on your phone: somebody has to open.
- **You want someone in a club.** Call them from the club's own page, or to Tennis with the
  button next to their name in Admin. They say yes or no, and after a yes the captain has
  the last word.
- **Someone is in the wrong club.** The ticks in Admin > Members put that right, and nobody
  is asked. They are also for whoever has never signed in.
- **Someone will never find the sign-up.** Add them with their Google email. Their
  first sign-in finds the account.
- **You can't find a member.** The search in Admin > Members always goes through everybody,
  whichever view is open, and a name is found in Greek, in English and in Greeklish.
- **They are in your phone already.** New member > **Contacts**, next to the username,
  fills in the form from your Google Contacts: name, phone, birthday and email. For more
  than one at once there is **Many from Google Contacts**. A member with something
  missing has a button on their page too, and it never changes what is there. Google asks
  you first, and nothing else from your contacts is kept.
- **A club needs a captain.** Open it in Admin > Departments and tap the face of whoever
  gets it, one of its members. That is their contract, ready to go on WhatsApp with one more
  tap, and its link opens for nobody else. The chat sees a closed folder, and not which job it
  is or for whom. Their phone tells them too, ten minutes later, so there is time to undo it.
  Captains can hand over to somebody else themselves, with the same ten minutes.
- **They have it, and it is still locked.** Whoever gets something to run does a few small
  steps first and signs their contract, and that opens it. Until then it stays with you, and
  the members don't see whose it is going to be. Admin > Departments says how far each of them
  is, and "See it as they do" is their page as it is for them. If they would rather not have
  it, it is nobody's again by itself.
- **You have a contract too,** the same for all the admins. The site asks you to sign it, and
  nothing waits for that. What the one who runs the site has is signed for the club by another
  admin: when one of those waits for you, a line on top of the site says so.
- **Something in a club needs you.** The back door on its page leads to the room that it is
  run from, whoever its captain is. The clubs without a page have theirs on the page of all
  the clubs.
- **What may they do there?** The same page has their contract, with everything that is in
  their hands and everything that isn't.
- **Somebody wrote to the support.** It rings on your phone, and the headset on top of the site
  says how many wait. Answer in simple words, and say that it's solved when it is. They hear it
  on their own phone. What you don't know, ask another admin. Is there somebody who likes to
  talk? Give them the Support in Admin > Departments, and from then on it rings for them. What
  is about Poker still comes to you, unless they are in it.
- **Somebody has a band.** The studio is one tap away from Poures MTV, for you and for whoever runs
  that channel. Write what the band is called and send it its pass, from its page there: with that
  it brings its MP3s and says its yes by itself, and whoever runs the channel hears of it on their
  phone. You can drop the MP3s yourself too. Nobody hears them before you write down that the band
  has said yes, so ask it first. When a pass got into the wrong hands, make a new one: the old one
  opens nothing any more.
- **Somebody has a band, and a few records.** That is for the Studio, `/clubs/studio/`: write what
  the band is called there, and send it the pass. It is the same pass and the same songs as on
  Poures MTV, so a band that is there already has nothing to upload. Whoever runs the club does
  this, and while nobody does it is you. When a band leaves and nobody puts it back in an hour, its
  MP3s are deleted, unless Poures MTV had them first.
- **Two players agreed on a bet.** It waits on your homepage until you or the Tennis
  captain sets it.
- **A match is wrong.** Open it and press Edit. The ranking follows by itself.
- **A live match shouldn't be there.** It was a test, or a mistake: Delete is right under its
  broadcast, for you and for whoever runs Tennis, also when it is over. The result, the Elo
  and the bets go with it. It can come back for 30 days, from Admin > Forgotten matches.
- **You want to see all of it work, and nobody plays.** Admin > Virtual match: two of the
  ranking play a final by themselves, for 5, 15 or 40 minutes, and everybody can bet on it.
  Phones ring as they do for a real one, and nothing of it counts.
- **Everybody forgot a live match.** It waits on the Admin home, with the time of the last
  tap and of everything after it. Ask the two on WhatsApp, then write down how it went, put
  the saved result right, or say **All good**. One that never started stays there for 30
  days.
- **A poker night was deleted.** It can come back for 30 days, from Admin > Poker. The captain
  of the club finds it in the back room too.
- **The Elo looks odd.** Look at Admin > Elo check, then run the recalibration from
  the Admin home. It takes a while and changes nothing that was right.

Turn on notifications on your phone, or you won't hear when someone signs up. An iPhone
has them only in the app: open poures.club/app on it, and send the same link to anybody
who can't find how.

## Deploys

Merging to `main` tests the code and puts it live, in half an hour or so. One deploy runs at a
time and only the newest of the others waits for it, so one that says cancelled goes live with
the next. So does one that GitHub holds until somebody approves it. All the
deploys of a week share one App Engine version, named like `2026-w52`. The code and the
templates go up ready to run (`bin/ready.py`), or whoever comes first after a deploy, or
after a quiet hour, waits for the server to make them.

**To go back:** GitHub > Actions > Deploy, open the last good run and pick
**Re-run all jobs**. GitHub allows it for 30 days after the run. Then revert the bad change on `main`, or the next merge
brings it back.

**To try a branch:** Actions > Deploy > Run workflow, without **promote**. It goes
to a version called `preview` that gets no visitors. It uses the live data, so
look but don't touch.

## By themselves

| When | What |
| --- | --- |
| Every day | ranking, reminders, clean-ups (`main/cron.yaml`) |
| Every hour | the games of the World Championship of chess, while nobody has its page open, and the bells of Poures TV |
| Every Monday | new chess games, through a pull request that merges itself |
| By hand | Garmin records: the steps are on top of `bin/garmin_snapshot.py`, and for the last twelve months on top of `bin/garmin_pages.js`. Those of an Apple Watch or of Strava come from the members themselves |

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
