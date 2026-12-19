# Your own little tennis club

This code was written for one group of friends in Thessaloniki, but nothing
in it is really about them. If you play tennis with a handful of friends and
want your own ranking, match log and head-to-heads, fork it and make it
yours. It is MIT licensed.

## What you get

- Elo ranking that moves with every set, rebuilt day by day from the matches
- A quick, phone-first match form (players, sets, surface, court)
- Player pages, head-to-heads, records, achievements and a yearly review
- Challenges between players, email notifications, photos, share images
- An admin area to manage players, matches and courts

## What to change

1. **Google Cloud project.** Create an App Engine project and set the repo
   variable `GCP_PROJECT_ID` (the deploy defaults to `poures-tour`). Follow
   the one-time setup in [deploy.md](deploy.md).
2. **Name and logo.** Set the brand name in Admin > Config after the first
   sign-in, and the default description in `main/config.py`. Replace
   `main/static/img/logo.svg`, the icons made from it in the same folder,
   and `main/og/logo.png`.
3. **Language.** Greek is the source text and English the translation (see
   [conventions.md](conventions.md)). For a crew that speaks another
   language, the simplest path is to keep English and swap the Greek.
4. **History.** The `/history/` pages tell the Poures story and its other
   clubs. Replace them with your own story, or drop them.
5. **Rules.** `main/templates/rules.html` has the club's house rules (best of
   five, line calls). Write your own.

Then sign in, make yourself admin, add your friends as players and log
your first match.

Keep tennis at the centre. The extra clubs here are one group's nostalgia,
not a template to copy.
