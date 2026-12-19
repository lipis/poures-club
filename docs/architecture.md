# Architecture

## Layout

    main/                 the App Engine app (deployed as is)
      main.py             Flask app, blueprints, the /old/ dispatch
      app.yaml cron.yaml index.yaml
      config.py           constants; runtime settings live in model.Config
      model/              datastore models (User, Match, Day, Elo, Court, Config, ...)
      control/            views, one module per area (player, match, h2h, ...)
      api/v1/             JSON API (admin exports under /api/v1/admin/)
      templates/          Jinja templates; bit/ = shared partials, macro/ = macros
      static/src/         Less (style/) and JS/CoffeeScript (script/)
      static/min/         built assets (git-ignored)
      i18n.py             Greek/English strings, dates and numbers
      rating.py           Elo maths, no App Engine imports
      task.py             deferred tasks: day-by-day Elo, rank, mail
      match_cache.py      all matches cached in memory + memcache
      records.py achievements.py h2h_stats.py history.py review.py
      og_image.py og/     share images drawn with Pillow at request time
      old/                the 2023 site, read-only, served at /old/
      chess/ chess_club.py  chess.com games snapshot for /history/chess/
    tests/                unittest files, *_test.py
    gulp/ gulpfile.js     asset build
    run.py devserver.py   local tools and server

## Elo

Matches are the source of truth. `Day` and `Elo` entities are rebuilt from
them, from the earliest changed date onwards, whenever a match is created,
edited, moved or deleted:

1. A match save calls `task.task_calculate_day` with the earliest affected
   date.
2. `calculate_day` computes that day and defers the next day with matches,
   chaining to today.
3. Then player Elos are updated, then `calculate_rank` and the set counts.
   A daily cron (`/admin/cron/rank/`) also recomputes the rank.

The maths is in `main/rating.py` (Elo change per set won) and runs without
App Engine, so it is easy to test. `Match._pre_put_hook` stores the winner
as player 1. `/admin/check/` is a read-only check that the stored Elos match
a fresh replay.

## Reading matches

Use `match_cache` for anything that needs all matches
(`match_cache.matches()`, `match_cache.player_matches(key)`), and
`match_cache.cached(name, compute)` for data derived from them. The cache is
invalidated by the Match put/delete hooks. A plain full `Match` query on
every request made pages slow.

## Users and players

- A player is a `User` with the `player` permission: they are on the ranking.
- `User.clubs` are clubs a member picks for themselves (keys in
  `main/clubs.py`); `tennis` without `player` means "wants to play".
- New clubs are started by the admin in Admin > Clubs (`model.Club`,
  `control/club_start.py`), never added to code. `clubs.every()` is the
  built-in clubs plus those; use it, not `clubs.CLUBS`, and draw club icons
  with `club_icon(icon)` (a drawn SVG, or a Bootstrap Icon for new clubs).
  Starting one emails the founders (and whoever came up with the name) a
  welcome that asks them to join at `/club/<key>/join/`.
- `User.founder` is set only by the admin, or automatically on sign-in for
  emails listed in Admin > Config. Never put emails in code.
- Removing a player only takes them off the ranking. Their matches, Elo,
  achievements and records stay, and their page says "Retired".
- Usernames can't be a site route's first segment, `old`, `p` or digits only.

## The old site

`/old/` serves the 2023 version of the site from `main/old/` with the
current data, read-only, using prebuilt CSS in `main/static/old/`.
