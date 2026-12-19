# Your own little tennis club

This code was written for one crew of mates in Thessaloniki who play tennis
and have been thick as thieves for over twenty years. If you've got a gang
like that, the sort who'll argue about a line call for a week and still
turn up next Sunday, fork it and make it yours. Your own ranking, match log
and head-to-heads, so the bragging rights finally come with receipts. It's
MIT licensed.

## What you get

- Elo ranking that moves with every set, rebuilt day by day from the
  matches, so nobody can fudge their way up the ladder
- A quick, phone-first match form (players, sets, surface, court)
- Player pages, head-to-heads, records, achievements and a yearly review
- Challenges between players, email notifications, photos, share images
- An admin area to manage players, matches and courts

## What to change

1. **Google Cloud project.** Create an App Engine project and set the repo
   variable `GCP_PROJECT_ID` (the deploy defaults to `poures-tour`). Follow
   the one-time setup in [deploy.md](deploy.md).
2. **Name, logo and main activity.** After the first sign-in, set the
   brand name, the main activity and upload your logo in Admin > Config.
   The favicon, app icons, iPhone launch screens, emails and share images
   are all drawn from that logo, so there are no files to replace. Set the
   default description in `main/config.py`.
3. **Language.** Greek is the source text and English the translation (see
   [conventions.md](conventions.md)). For a crew that speaks another
   language, the simplest path is to keep English and swap the Greek.
4. **History.** The `/history/` pages tell the Poures story and its other
   clubs. Replace them with your own story, or drop them.
5. **Rules.** `main/templates/rules.html` has the club's house rules (best of
   five, line calls). Write your own.

Then sign in, make yourself admin, add your mates as players and log your
first match. Bonus points if it's a bagel.

Keep tennis on centre court and make the rest about your mates. The other
clubs here are one crew's story of a friendship for life; go and tell yours.
