# Developer docs

Welcome, and mind the balls on the floor. These are the docs for anyone
knocking up on the Poures Club code, people and AI agents alike. The live site
is https://poures.club.

## New here?

1. Get it running with [setup.md](setup.md). It takes a few minutes and two
   commands.
2. Skim [conventions.md](conventions.md), so your first page looks like the
   others.
3. Read [workflow.md](workflow.md) when you're ready to open a pull request.

That's enough to start. Everything else is there for when you need it.

## Tennis first

Poures Club is a little thing for a bunch of tennis nuts who are also
mates for life and get up to plenty of other stuff together. Tennis stays
the main event until further notice: the ranking, matches, Elo,
head-to-heads, records and challenges are the heart of the code. The other
Poures clubs (Warcraft III, poker, chess and the rest) are part of the
banter. They're the undercard: fun, but they never steal centre court.

When in doubt about a new feature, ask: does it get the lads on court more
often, and does it make for better stories at the pub afterwards? If it's
neither, it's probably a moonball. Let it bounce.

## Find your page

| Doc | Read it when |
| --- | --- |
| [setup.md](setup.md) | you want to run the app or the tests on your computer |
| [conventions.md](conventions.md) | you change any page, style, text or icon |
| [workflow.md](workflow.md) | you open a pull request (agents: read this first) |
| [architecture.md](architecture.md) | you wonder where something lives, how pages load, how Elo is computed or who may do what |
| [tennis.md](tennis.md) | you touch the Slams, the Race, the Finals or the year in review |
| [poker.md](poker.md) | you touch the poker nights |
| [extras.md](extras.md) | you touch the tour, the summits, the share images, the logo or the old site |
| [deploy.md](deploy.md) | you touch CI, deploys, Google Cloud, exports or backups |
| [garmin.md](garmin.md) | you refresh the Marathon and Cycling records |
| [your-own-club.md](your-own-club.md) | you want to run this for your own tennis crew |

## In one minute

- Flask on Google App Engine, Python 3.14 with the App Engine bundled
  services (datastore, memcache, deferred tasks, mail). Based on
  [gae-init](https://lipis.dev/gae-init) 6.2.1.
- Front end: our own CSS base (what we used of Bootstrap 3 + Cosmo), plain CSS
  (nesting, custom properties) and TypeScript with no jQuery, built by Vite
  with Lightning CSS. htmx swaps pages in place (no full reloads).
- Greek is the source language, English is the only translation.
- Colours come only from Open Color. Icons come only from Bootstrap Icons.
- Phones first: most players use the site on their phone.
- Every push to `main` deploys to production. No lets, no second serve.
  `main` only changes through pull requests with a green `test` check.
