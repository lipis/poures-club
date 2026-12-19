# Developer docs

Docs for anyone working on the Poures Club code, people and AI agents alike.
The live site is https://poures.club.

## Tennis first

Poures Club is a little thing for tennis lovers who are also friends for
life and do plenty of other things together. Tennis stays the main thing
until further notice: the ranking, matches, Elo, head-to-heads, records and
challenges are the heart of the code. The other Poures clubs (Warcraft III,
poker, chess and the rest) are part of the friendship and live on the
history pages. They stay secondary and don't push tennis aside.

When in doubt about a new feature, ask: does it help a group of friends
play more tennis together, and remember the good times?

| Doc | Read it when |
| --- | --- |
| [setup.md](setup.md) | you want to run the app or the tests locally |
| [architecture.md](architecture.md) | you need to find where something lives or how Elo is computed |
| [conventions.md](conventions.md) | you change any page, style, text or icon |
| [deploy.md](deploy.md) | you touch CI, deploys, Google Cloud or exports |
| [workflow.md](workflow.md) | you open a pull request (agents: read this first) |
| [your-own-club.md](your-own-club.md) | you want to run this for your own tennis crew |

## In one minute

- Flask on Google App Engine, Python 3.12 with the App Engine bundled
  services (datastore, memcache, deferred tasks, mail). Based on
  [gae-init](https://lipis.dev/gae-init) 6.2.1.
- Front end: Bootstrap 3 with Bootswatch Cosmo, Less, jQuery, built by gulp.
- Greek is the source language, English is the only translation.
- Colours come only from Open Color. Icons come only from Bootstrap Icons.
- Phones first: most players use the site on their phone.
- Every push to `main` deploys to production. `main` only changes through
  pull requests with a green `test` check.
