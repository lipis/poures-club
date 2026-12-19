# Developer docs

Docs for anyone working on the Poures Club code, people and AI agents alike.
The live site is https://poures.club.

| Doc | Read it when |
| --- | --- |
| [setup.md](setup.md) | you want to run the app or the tests locally |
| [architecture.md](architecture.md) | you need to find where something lives or how Elo is computed |
| [conventions.md](conventions.md) | you change any page, style, text or icon |
| [deploy.md](deploy.md) | you touch CI, deploys, Google Cloud or exports |
| [workflow.md](workflow.md) | you open a pull request (agents: read this first) |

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
